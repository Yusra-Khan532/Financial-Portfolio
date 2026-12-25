"""Deploys that wait for the jobs (founder, 13 Nov 2026: "jobs should never be affected by anything, whatever is going on").

Every deploy restarts the app container, and with it the job supervisor and the job it is running. On 12 and 13 Nov 2026 a run of merges restarted the
container again and again, so `ingest` (one capped run is up to 90 minutes) was killed every time and did not complete for 42 hours, and everything
behind it (score, prism, stress) waited too. The cure is not to make jobs survive a restart (a process cannot outlive its container) but to stop
restarting the container under a long job:

  1. auto-deploy.sh finds a new commit and asks this gate first (`python -m finlit.worker deploy-gate check SHA`, run inside the app container).
  2. While a long job (bulk or audit class) is running, the answer is "wait": the deploy is held, and a HOLD flag is written to Redis.
  3. While the flag is there the supervisor starts no NEW long job, so the running one finishes and a gap opens. Light jobs (results, quotes, calendars,
     alerts) keep running as normal: they are short, and they are retried a minute after any restart.
  4. At the next check (every few minutes) nothing long is running: "go", the deploy runs, and every commit merged meanwhile goes out in that one deploy.
  5. On "go" the flag stays, marked `deploying`, while the new version builds and starts (13 Nov 2026: the flag used to be removed at "go", the build
     took minutes, the supervisor started prism in that gap and the restart killed it). After the deploy, `deploy-gate release` removes it.

Two safety valves keep the rule "jobs never stop" true even if something goes wrong here:
  * the flag lives only HOLD_TTL_S (15 minutes) unless auto-deploy refreshes it on its next check, so a stopped auto-deploy can never hold the jobs;
  * a deploy is held at most DEPLOY_HOLD_MAX_MIN (default 150, longer than any job's own time cap), so a code fix always ships; the job that is
    stopped then resumes where it left off (every long job is resumable).
`auto-deploy.sh force` deploys at once, for an urgent fix.

BATCHED MOVES (11 Dec 2026). On 10 and 11 Dec about 33 merges a day changed the job code, so a move was pending almost all the time: the hold kept
the long-job lane empty for most of each day (technicals and the price charts "waiting for a deploy" all evening), and every 150 minutes the cap
moved the container under a running job. Now a pending move has two phases, timed from the first moment it was pending (deploy.sh keeps that in
$FINLIT_HOME/state/jobs_pending_since, so a Redis flag that expires while a website deploy runs cannot restart the clock):

  * BATCHING (the first JOBS_MOVE_BATCH_MIN, default 120 minutes): nothing is held, long jobs start as usual, and every merge meanwhile joins the
    same move. The move goes only in a real gap: no long job running and the supervisor up for at least JOBS_MOVE_SPACING_MIN (60) minutes.
  * DRAINING (after that): no NEW long job starts, and the running ones finish by themselves (each within its own time limit; a resumable job
    yields at its cap and continues after the move). The move goes as soon as none runs. A running job is never stopped for a move.
  * The hard bound: a move never waits longer than the batch plus the drain limit, max(DEPLOY_HOLD_MAX_MIN, the longest long-job limit + 15 min),
    about 5 hours with the defaults. Past it the move goes (a job that ran past its own limit plus 15 minutes is hung anyway), so the jobs' code is
    never more than that behind main.

MOVES AT MOST EVERY FEW HOURS, AND RUN-ALONE JOBS COUNT (21 Dec 2026, for #881). The night of 20 to 21 Dec the jobs container moved at 23:00, 00:54,
02:20 and 03:25 UTC (99 merges changed the job code on 20 Dec, so a move was pending almost all the time, and JOBS_MOVE_SPACING_MIN was 60 minutes).
Each move stopped what was running and started the supervisor's memory again: ai-h2h-check (a light job that runs alone, 650 MB) was stopped at
03:25 with every other job waiting behind it. Now:
  * JOBS_MOVE_SPACING_MIN is 240 by default, and it holds until the hard bound: a move goes at most once every four hours (a pending move waits,
    holding nothing, while the supervisor has run less than that), unless it is URGENT (a commit in the move marked [jobs-urgent], or the owner's
    `deploy.sh jobs force`, which skips the gate as before). The hard bound (batch plus drain) still caps how stale the job code gets.
  * A job that runs alone counts as a long job here (the supervisor names it in its heartbeat, `alone`): a move waits for it as for a bulk job,
    within the same bound. Only while it runs (22 Dec 2026, for #899): a name in `alone` that is not in `running` is ignored. The website keeps deploying as before; only the jobs container waits.

NO-PROMISE JOBS YIELD (12 Dec 2026). A job with no time promise (sla "none") never makes a move wait: at the drain point a resumable one running
then stops and continues after the move (yields_to_move; the supervisor stops it only when every long job still running is such a job, so it keeps
working while the move waits for another job anyway). The drain then lasts only as long as the jobs with a promise that are running need.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional

HOLD_KEY = "jobs:deploy_hold"
HOLD_TTL_S = 15 * 60
DEPLOYING_TTL_S = 30 * 60   # while the new version builds and starts (a build takes minutes): no new long job may start in that gap
# 12 Dec 2026: a draining flag lived HOLD_TTL_S (15 min) too, but auto-deploy refreshes it only at its next check, and a website deploy in between can
# take longer (deploy.sh says so): the flag lapsed mid-drain, the supervisor saw no hold and started new long jobs, and the move had to wait for them
# too. A draining flag now lives DRAINING_TTL_S. Still a safety valve: a stopped auto-deploy holds the long jobs at most this long.
DRAINING_TTL_S = 45 * 60
LONG_CLASSES = ("bulk", "audit")
DRAIN_MARGIN_MIN = 15.0     # beyond the longest long-job limit: a job still running then is hung (the watchdog stops it at its limit)


def _num(env: Optional[Mapping[str, str]], key: str, default: float, floor: float) -> float:
    try:
        return max(floor, float((env if env is not None else os.environ).get(key, default) or default))
    except ValueError:
        return default


def hold_max_min(env: Optional[Mapping[str, str]] = None) -> float:
    return _num(env, "DEPLOY_HOLD_MAX_MIN", 150, 30)


def batch_min(env: Optional[Mapping[str, str]] = None) -> float:
    return _num(env, "JOBS_MOVE_BATCH_MIN", 120, 0)


def spacing_min(env: Optional[Mapping[str, str]] = None) -> float:
    return _num(env, "JOBS_MOVE_SPACING_MIN", 240, 0)


def drain_max_min(env: Optional[Mapping[str, str]] = None, jobs: Optional[Iterable[Any]] = None) -> float:
    """How long the drain may last: the hold cap, but never shorter than the longest long job's own limit plus a margin, so the cap never stops a job
    that is still inside its own limit."""
    longest = max((float(j.max_runtime_min) for j in (jobs or []) if j.cls in LONG_CLASSES), default=0.0)
    return max(hold_max_min(env), longest + DRAIN_MARGIN_MIN)


@dataclass
class Policy:
    batch_min: float = 120.0
    spacing_min: float = 240.0
    drain_max_min: float = 175.0

    @property
    def bound_min(self) -> float:
        return self.batch_min + self.drain_max_min

    @staticmethod
    def from_env(env: Optional[Mapping[str, str]] = None, jobs: Optional[Iterable[Any]] = None) -> "Policy":
        return Policy(batch_min(env), spacing_min(env), drain_max_min(env, jobs))


@dataclass
class Decision:
    go: bool
    reason: str
    hold: Optional[Dict[str, Any]]      # the flag to keep in Redis, None = remove it


def _hm(ts: float) -> str:
    from .schedule import fmt_ist
    return fmt_ist(datetime.fromtimestamp(ts, timezone.utc))


def decide(long_running: Iterable[str], held: Optional[Dict[str, Any]], sha: str, now: float, policy: Any = None, supervisor_alive: bool = True,
           pending_since: Optional[float] = None, supervisor_started: Optional[float] = None, urgent: bool = False) -> Decision:
    """Pure: whether the jobs container may move to `sha` now. `pending_since` is when this move was first pending (deploy.sh's state file; else the
    flag's own `since`), `supervisor_started` when the running supervisor started (the last move or restart). `urgent`: a commit in the move is
    marked [jobs-urgent], so the spacing does not apply (the running long jobs are still waited for)."""
    if not isinstance(policy, Policy):        # an older caller passing the hold cap in minutes
        policy = Policy(drain_max_min=float(policy)) if policy else Policy()
    names = [n for n in long_running if n]
    going = {"sha": sha, "since": now, "deploying": True, "mode": "deploying", "waitingFor": [], "maxMinutes": policy.bound_min}
    if not supervisor_alive:
        return Decision(True, "the job supervisor is not answering: moving (the move restarts it)", None)
    since = pending_since or (float(held["since"]) if held and held.get("since") and not held.get("deploying") else now)
    waited = max(0.0, (now - since) / 60.0)
    drain_at = since + policy.batch_min * 60
    up = (now - supervisor_started) / 60.0 if supervisor_started else None
    if not urgent and up is not None and up < policy.spacing_min and waited < policy.bound_min:
        # 21 Dec 2026 (for #881): at most one move every spacing_min, whatever runs; nothing is held meanwhile, and every merge joins this move
        nxt = supervisor_started + policy.spacing_min * 60
        hold = {"sha": sha, "since": since, "mode": "batching", "waitingFor": names, "maxMinutes": policy.bound_min, "drainAt": max(drain_at, nxt)}
        return Decision(False, f"batching: the last move or restart was {up:.0f} min ago and the jobs container moves at most once every "
                               f"{policy.spacing_min / 60:.0f} h; this move goes from {_hm(nxt)} (pending {waited:.0f} min; no job is held)", hold)
    if not names:
        if waited >= policy.batch_min or up is None or up >= policy.spacing_min or urgent:
            return Decision(True, f"no long job is running (pending {waited:.0f} min)", going)
        nxt = max(supervisor_started + policy.spacing_min * 60, now) if supervisor_started else now
        hold = {"sha": sha, "since": since, "mode": "batching", "waitingFor": [], "maxMinutes": policy.bound_min, "drainAt": drain_at}
        return Decision(False, f"batching: the last move or restart was {up:.0f} min ago; the next move goes in a gap from {_hm(nxt)} "
                               f"(pending {waited:.0f} min; no job is held)", hold)
    if waited < policy.batch_min:
        hold = {"sha": sha, "since": since, "mode": "batching", "waitingFor": names, "maxMinutes": policy.bound_min, "drainAt": drain_at}
        return Decision(False, f"batching: {', '.join(names)} running; long jobs keep starting until {_hm(drain_at)}, then the running ones finish and "
                               f"the move goes in the gap (pending {waited:.0f} min)", hold)
    if waited < policy.bound_min:
        hold = {"sha": sha, "since": since, "mode": "draining", "waitingFor": names, "maxMinutes": policy.bound_min, "drainAt": drain_at}
        return Decision(False, f"waiting for {', '.join(names)} to finish (held {waited:.0f} of {policy.bound_min:.0f} min; no new long job starts meanwhile)", hold)
    return Decision(True, f"held {waited:.0f} min, the most a move waits: moving now; {', '.join(names)} ran past its own limit and resumes after the restart", going)


async def read_hold(redis: Any) -> Optional[Dict[str, Any]]:
    try:
        raw = await redis.get(HOLD_KEY)
        return json.loads(raw) if raw else None
    except Exception:   # nosec B110 - an unreadable flag means no hold: the jobs never wait on it
        return None


async def check(store: Any, sha: str, env: Optional[Mapping[str, str]] = None, now: Optional[float] = None, pending_since: Optional[float] = None,
                urgent: bool = False) -> Decision:
    """What auto-deploy asks before a deploy. Reads which jobs run from the supervisor's own heartbeat, writes or removes the flag."""
    from .alerts import HEARTBEAT_STALE_S
    from .registry import build_jobs
    from .signals import BEAT_KEY
    redis = store.redis
    now = now if now is not None else datetime.now(timezone.utc).timestamp()
    try:
        raw = await redis.get(BEAT_KEY)
        beat = json.loads(raw) if raw else {}
    except Exception:
        beat = {}
    alive = bool(beat.get("at")) and now - float(beat["at"]) <= HEARTBEAT_STALE_S
    jobs = build_jobs(env)
    cls = {j.name: j.cls for j in jobs}
    long_running = [n for n in (beat.get("running") or []) if cls.get(n) in LONG_CLASSES]
    # 21 Dec 2026 (for #881): a job that runs alone counts as long, whatever its class. 22 Dec 2026 (for #899): only while it is RUNNING. A jobs
    # container without #2271 also names the job only queued for the run-alone turn, and once the move drains that job cannot start (it is long),
    # so the move waited for it until the hard bound (17:01 to 21:56 UTC, "waiting for data-shadow", nothing running). This side runs in the app
    # container, which takes every website deploy, so the check holds whatever job code the jobs container still runs.
    running = set(beat.get("running") or [])
    long_running += [n for n in (beat.get("alone") or []) if n and n in running and n not in long_running]
    started = beat.get("startedAt")
    d = decide(long_running, await read_hold(redis), sha, now, Policy.from_env(env, jobs), alive, pending_since,
               float(started) if isinstance(started, (int, float)) else None, urgent)
    try:
        if d.hold:
            await redis.set(HOLD_KEY, json.dumps(d.hold), ex=hold_ttl_s(d.hold))
        else:
            await redis.delete(HOLD_KEY)
    except Exception:   # nosec B110 - without Redis there is no hold, and the deploy decision above still stands
        pass
    return d


def hold_ttl_s(hold: Dict[str, Any]) -> int:
    """How long the flag lives unless auto-deploy refreshes it: a draining or deploying flag outlives a website deploy between two checks."""
    if hold.get("deploying"):
        return DEPLOYING_TTL_S
    return DRAINING_TTL_S if hold.get("mode") == "draining" else HOLD_TTL_S


def draining(hold: Optional[Dict[str, Any]]) -> bool:
    """True while a move drains (or goes out): no new long job starts, and a resumable job with no time promise yields (supervisor.py)."""
    return bool(hold) and (bool(hold.get("deploying")) or hold.get("mode") == "draining")


def yields_to_move(job: Any) -> bool:
    """12 Dec 2026: a job with no time promise (sla "none": the audit lane's FinEdge capture, export and shadow comparison) is never the reason a move
    waits. If it is resumable it stops at the drain point (SIGTERM; each answer it stored stays, and it continues where it stopped after the move),
    exactly as a resumable job yields at its time cap. On 12 Dec finedge-capture (work always waiting, re-run 5 minutes after each run) started
    13 minutes before the drain point and the move, and with it sectors, rotation-sets and doc-history, waited for its whole 55-minute run."""
    return (getattr(job, "cls", None) in LONG_CLASSES and bool(getattr(job, "resumable", False)) and not getattr(job, "deploy_hold_exempt", False)
            and getattr(getattr(job, "sla", None), "kind", None) == "none")


async def release(store: Any) -> None:
    try:
        await store.redis.delete(HOLD_KEY)
    except Exception:   # nosec B110 - the flag expires by itself within HOLD_TTL_S
        pass


def hold_reason(hold: Optional[Dict[str, Any]], now: float) -> Optional[str]:
    """The supervisor's reason for not starting a new long job while a deploy waits (None when there is no hold)."""
    if not hold or hold.get("mode") == "batching":
        return None              # batching: the move waits for a natural gap; nothing is held
    if hold.get("deploying"):
        return "waiting for a deploy: a new version is going out now; the queue carries on as soon as it is running"
    waiting: List[str] = hold.get("waitingFor") or []
    mins = (now - float(hold.get("since") or now)) / 60.0
    return (f"waiting for a deploy: a new version waits for {', '.join(waiting) or 'the running job'} to finish, so no new long job starts "
            f"(held {mins:.0f} min, at most {float(hold.get('maxMinutes') or 150):.0f})")
