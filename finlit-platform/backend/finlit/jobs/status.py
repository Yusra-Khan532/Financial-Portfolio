"""GET /api/jobs/status: public, read-only, no secrets. Is every background job and every dataset current, and if not, why."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional

from fastapi import APIRouter, Request
from fastapi.responses import Response

from .causes import CAUSE_TEXT, SYSTEM_CAUSES, cause_of, last_failure, public_reason
from .due import JobState, sla_status
from .pause import KEY as PAUSE_KEY, interpret
from .registry import JOBS_RULE, Job, build_jobs, disabled_reason, limit_policy
from .schedule import fmt_ist, ist
from .resources import WEIGHT_DAYS, WEIGHT_HEADROOM, WEIGHT_PERCENTILE, WEIGHT_RUNS, WEIGHTS_KEY, WEIGHTS_REFRESH_S, calibrate, recent_peaks
from .signals import BEAT_KEY, CANARY_KEY, FRESH_KEY
from .alerts import HEARTBEAT_STALE_S

router = APIRouter(prefix="/api/jobs")
log = logging.getLogger("finlit.jobs.status")
_cache: Dict[str, Any] = {"t": 0.0, "body": None}


def _iso(t: Optional[datetime]) -> Optional[str]:
    return t.isoformat(timespec="seconds") if t else None


def short(reason: Optional[str]) -> Optional[str]:
    """A public-safe reason: our own sentence, not a log line."""
    if not reason:
        return None
    return public_reason(reason.split(": ", 1)[0][:140] if reason.startswith(("failed", "exit code")) else reason[:200])


async def memory_weights(store: Any, redis: Any, jobs: list, cap: Optional[float]) -> Dict[str, Any]:
    """The memory weight the supervisor's gate counts for each job (11 Dec 2026): what the supervisor published at its last calibration
    (resources.WEIGHTS_KEY), or, when it has not published one (older jobs code, Redis emptied), the same calculation from job_runs here."""
    pub: Optional[Dict[str, Any]] = None
    try:
        raw = await redis.get(WEIGHTS_KEY)
        pub = json.loads(raw) if raw else None
    except Exception:   # nosec B110 - computed below instead
        pub = None
    base = {"percentile": WEIGHT_PERCENTILE, "headroom": WEIGHT_HEADROOM, "runs": WEIGHT_RUNS, "days": WEIGHT_DAYS, "refreshMinutes": int(WEIGHTS_REFRESH_S // 60),
            "note": "each job's weight is the larger of the one declared in registry.py and the 95th percentile of the peak memory of its recent good and "
                    "out-of-memory runs (plus 10%), at most the jobs container's size; a job bigger than the container has free with no job running "
                    "runs alone, never skipped"}
    if isinstance(pub, dict) and isinstance(pub.get("jobs"), dict):
        return {**base, "calibratedAt": pub.get("at"), "capMb": pub.get("capMb"), "idleFreeMb": pub.get("idleFreeMb"), "by": "supervisor", "jobs": pub["jobs"]}
    try:
        peaks = await recent_peaks(store.pool)
    except Exception:
        peaks = {}
    ws = calibrate({j.name: j.weight_mb for j in jobs if j.cls != "ondemand"}, peaks, int(cap) if cap else None)
    return {**base, "calibratedAt": None, "capMb": int(cap) if cap else None, "by": "status",
            "jobs": {n: w.public() for n, w in ws.items()}}


def job_row(job: Job, st: JobState, now: datetime, env: Mapping[str, str], paused: bool) -> Dict[str, Any]:
    off = disabled_reason(job, env)
    sla = sla_status(job, st, now)
    state, reason = (("disabled", off) if off else (st.state or "idle", st.state_reason))
    if job.external:
        state, reason = "idle", "always-on process kept alive by deploy/scheduler.sh"
    return {
        "name": job.name, "class": job.cls, "description": job.what, "priority": job.priority_at(now),
        **({"basePriority": job.priority, "raisedUntil": job.raised[1]} if job.raised else {}),      # task #773: a priority raised for a while
        "state": state, "reason": short(reason),
        "lastSuccessAt": _iso(st.last_success_at), "ageHours": round(sla.age_hours, 2) if sla.age_hours is not None else None,
        "slaHours": job.sla.hours or None, "slaKind": job.sla.kind, "slaDeadline": _iso(sla.deadline), "late": sla.breached and not off, "overdue": sla.overdue and not off and not job.external,
        "nextDueAt": _iso(st.next_due_at), "lastAttemptAt": _iso(st.last_attempt_at), "lastStatus": st.last_status,
        "consecutiveFailures": st.consecutive_failures, "retryAt": _iso(st.retry_at), "held": bool(st.held_until),
        "disabledByConfig": bool(off), "disabledReason": off, "honoursPause": job.honours_pause,
    }


CPU_TOP = 10
CPU_NOTE = ("CPU used by each job's own process: user plus system seconds, its threads and the child processes it waited for included, read every few "
            "seconds like the peak memory and once more as the run ends (counts.cpuS of each run, by the time the run finished). cpuMin24h and cpuMin7d are "
            "minutes of one CPU over 24 hours and 7 days (null: no run with a reading yet); cpuTop24h lists the jobs that used the most in 24 hours with "
            "each one's share of all the jobs' CPU. Database work a job asks for runs in the database container and is not counted here.")


def cpu_minutes(seconds: Any, runs: Any) -> Optional[float]:
    """task #743 (15 Dec 2026): CPU seconds as minutes with one decimal; None when no run carried a reading (not 0, which would claim a measurement)."""
    if not runs or seconds is None:
        return None
    return round(float(seconds) / 60.0, 1)


def cpu_top(cpu: Mapping[str, Mapping[str, Any]], n: int = CPU_TOP) -> list:
    """task #743 (15 Dec 2026): the n jobs with the most CPU in 24 hours, each with its share of all the jobs' CPU in that time."""
    per = [(job, float(c["s24"]), int(c["n24"])) for job, c in cpu.items() if c.get("n24") and c.get("s24") is not None]
    total = sum(s for _, s, _ in per)
    per.sort(key=lambda x: (-x[1], x[0]))
    return [{"name": job, "cpuMin": round(s / 60.0, 1), "runs": k, "share": round(s / total, 3) if total > 0 else None} for job, s, k in per[:n]]


NEAR_LIMIT_SHARE = 0.70      # a run that used this share of the time limit is "close"
NEAR_LIMIT_RUNS = 6          # the last runs looked at
BY_DESIGN_RESERVE = 0.40     # a job that stops itself at --max-minutes ended "by design" while it used at most this share of the time from there to its limit


def own_deadline_min(job: Job) -> Optional[float]:
    """The minutes after which the job stops itself (--max-minutes), when that is its declared behaviour at the limit; None otherwise."""
    if not (limit_policy(job) or "").startswith("deadline") or "--max-minutes" not in job.args:
        return None
    return float(job.args[job.args.index("--max-minutes") + 1])


def own_deadline_facts(job: Job, heavy: list, timed_out: bool) -> Dict[str, Any]:
    """What the note says beside the warning for a job with its own shorter stop (27 Dec 2026: quotes stops itself at 7 of its 10 minutes, exactly 70%,
    so every full run is noted). It decides nothing about WHEN there is a note. byDesign: every run that raised it ended soon after the job's own
    deadline (the slice in hand is followed up); a run that hit the limit, or went far past its deadline, is never by design."""
    own = own_deadline_min(job)
    if own is None or not heavy:
        return {}
    longest = max(heavy) / 60.0
    by_design = not timed_out and longest <= own + BY_DESIGN_RESERVE * (job.max_runtime_min - own)
    return {"ownDeadlineMin": own, "byDesign": by_design, "longestMin": round(longest, 1), "leftMin": round(max(job.max_runtime_min - longest, 0.0), 1)}


def near_limit(job: Job, runs: list) -> Optional[Dict[str, Any]]:
    """Early warning for a job that is not resumable: `runs` are the newest (status, duration_s) of its finished runs, newest first. It is close to its
    limit when it hit the limit in one of the last three runs, or at least two of the recent runs used 70% or more of it. Shown to the admin as a note
    BEFORE the job starts failing; never an alert by itself. Resumable jobs and the always-on lanes are not judged (running long is their design)."""
    if job.resumable or job.cls == "ondemand" or not job.max_runtime_min:
        return None
    limit_s = job.max_runtime_min * 60.0
    recent = [(st, float(d)) for st, d in runs[:NEAR_LIMIT_RUNS] if d is not None]
    timed_out = bool(recent) and recent[0][0] == "timeout"   # the NEWEST run hit the limit; a good run since then means whatever caused it is over
    heavy = [d for _, d in recent if d / limit_s >= NEAR_LIMIT_SHARE]
    newest_heavy = bool(recent) and recent[0][1] / limit_s >= NEAR_LIMIT_SHARE
    if not timed_out and not (newest_heavy and len(heavy) >= 2):   # two heavy runs count only while the newest one is still heavy
        return None
    use = max((d for _, d in recent), default=0.0) / limit_s
    return {"name": job.name, "usePct": int(round(min(use, 1.0) * 100)), "limitMin": job.max_runtime_min, "timedOut": timed_out,
            **own_deadline_facts(job, heavy, timed_out or any(s == "timeout" for s, _ in recent))}


STARVED_SHOWN = 5


def starved_summary(jobs, states: Dict[str, "JobState"], rows: List[Dict[str, Any]], now: datetime) -> Dict[str, Any]:
    """22 Dec 2026 (for #899, the coordinator): how many waiting jobs count as starved (supervisor.starved_h or no_promise_overdue: past their own
    rhythm plus the grace, or a day without a run), the longest wait, and the jobs waiting longest, so a job left behind shows on the status page.
    Pure: tested."""
    from .supervisor import Supervisor
    waiting = {r["name"] for r in rows if r.get("state") in ("waiting", "due")}
    hours: Dict[str, float] = {}
    for j in jobs:
        if j.name not in waiting:
            continue
        st = states.get(j.name)
        w = Supervisor.starved_h(j, st, now)
        n = Supervisor.no_promise_overdue(j, st, now)
        h = max([x for x in (w, n) if x is not None], default=None)
        if h is not None:
            hours[j.name] = h
    top = sorted(hours.items(), key=lambda kv: -kv[1])[:STARVED_SHOWN]
    over = sorted(((n, h) for n, h in hours.items() if h > STARVED_DEGRADED_H), key=lambda kv: -kv[1])
    return {"count": len(hours), "oldestWaitH": round(top[0][1], 1) if top else None,
            "oldest": [{"job": n, "waitedH": round(h, 1)} for n, h in top],
            "over24h": [{"job": n, "waitedH": round(h, 1)} for n, h in over],
            "rule": "a due job waiting longer than its own rhythm plus 3 hours, or a day without a run, takes the run-alone turn first, the longest wait first"}


# 23 Dec 2026 (for #899, the coordinator: finedge-export had not run for 62 hours before anyone saw it): a job starved for more than a day is listed
# under "degraded" on /api/jobs/status (and so reaches the same places a degraded job does), with how long it has waited
STARVED_DEGRADED_H = 24.0


def starved_degraded(summary: Dict[str, Any]) -> List[Dict[str, str]]:
    """The jobs starved more than STARVED_DEGRADED_H, as entries of the status page's `degraded` list. Pure: tested."""
    return [{"name": x["job"], "reason": f"starved {x['waitedH']} h: no run for more than a day (every job runs every day)"}
            for x in (summary or {}).get("over24h") or []]


def not_running_code(rows: List[Dict[str, Any]], jobs: list, gate: Dict[str, Any], version: Optional[str]) -> List[str]:
    """22 Dec 2026 (for #899, the coordinator: company-mix showed no reason at all): a job in this code's registry that the running supervisor does
    not have (its published weights name every job it runs) waits for the jobs container to move to newer code. Its row says so when it has no other
    reason. Only when the weights are the supervisor's own (not worked out here). Returns the names. Pure: tested."""
    if gate.get("by") != "supervisor" or not isinstance(gate.get("jobs"), dict) or not gate["jobs"]:
        return []
    known = set(gate["jobs"])
    ours = {j.name for j in jobs if not j.external}
    out = []
    for r in rows:
        if r["name"] in ours and r["name"] not in known and not r.get("reason") and r.get("state") not in ("running", "disabled"):
            r["reason"] = (f"not in the jobs container's code yet (it runs {version or 'an older version'}): it starts once the jobs container "
                           "moves to the code that has this job (deploy gate)")
            r["notInRunningCode"] = True
            out.append(r["name"])
    return out


def alone_turn(turn: Any, rows: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """22 Dec 2026 (for #899): the run-alone turn the supervisor published (its heartbeat's aloneTurn: the job, the memory it needs, the most this
    container has had free with nothing running, what is free now, what it still waits for) and the jobs queued behind it. None when no job holds
    the turn. Pure: tested."""
    if not isinstance(turn, dict) or not turn.get("job"):
        return None
    lead = f"waiting: {turn['job']} needs the memory to itself"
    queued = sorted(r["name"] for r in rows if str(r.get("reason") or "").startswith(lead))
    return {**turn, "queued": queued,
            "note": "a job heavier than this container has free with nothing running runs alone, never skipped: the running jobs finish, nothing new "
                    "starts beside it except a light job that fits now and is done before they are expected to end"}


async def build(store: Any, redis: Any, now: Optional[datetime] = None, env: Optional[Mapping[str, str]] = None, admin: bool = False) -> Dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    env = os.environ if env is None else env
    jobs = build_jobs(env)
    out: Dict[str, Any] = {"asOf": _iso(now), "asOfIST": fmt_ist(now), "rule": JOBS_RULE}
    states: Dict[str, JobState] = {}
    db_ok, pause = True, None
    try:
        from .state import PgState
        states = await PgState(store.pool).load_all()
        async with store.pool.acquire() as conn:
            raw = await conn.fetchval("SELECT value FROM mf_meta WHERE key = $1", PAUSE_KEY)
        pause, _ = interpret(raw, now)
    except Exception:
        db_ok = False
    failures: Dict[str, Any] = {}
    causes24: Dict[str, Dict[str, int]] = {}
    try:   # 11 Dec 2026: WHY each job last failed or was killed (job_runs), and what stopped runs in the last 24 hours, so a red check is never a guess
        async with store.pool.acquire() as conn:
            for r in await conn.fetch(
                    "SELECT DISTINCT ON (job) job, started_at, finished_at, status, reason, counts FROM job_runs "
                    "WHERE status IN ('failed', 'killed', 'timeout') AND started_at > now() - interval '7 days' ORDER BY job, id DESC"):
                failures[r["job"]] = dict(r)
            for r in await conn.fetch(
                    "SELECT job, status, reason, counts->>'cause' AS cause FROM job_runs "
                    "WHERE status IN ('failed', 'killed', 'timeout') AND finished_at > now() - interval '24 hours'"):
                c = cause_of(r["status"], r["reason"], {"cause": r["cause"]} if r["cause"] else {})
                if c:
                    causes24.setdefault(r["job"], {}).setdefault(c, 0)
                    causes24[r["job"]][c] += 1
    except Exception:   # nosec B110 - the rows simply carry no lastFailure
        pass
    recent_runs: Dict[str, list] = {}
    try:   # the newest finished runs of every job, for the early warning (a failed read just means no warning)
        async with store.pool.acquire() as conn:
            for r in await conn.fetch(
                    "SELECT job, status, duration_s FROM (SELECT job, status, duration_s, row_number() OVER (PARTITION BY job ORDER BY started_at DESC) AS rn "
                    "FROM job_runs WHERE status IN ('ok', 'timeout') AND started_at > now() - interval '14 days') t WHERE rn <= $1", NEAR_LIMIT_RUNS):
                recent_runs.setdefault(r["job"], []).append((r["status"], r["duration_s"]))
    except Exception:   # nosec B110
        pass
    cpu: Dict[str, Dict[str, Any]] = {}
    try:   # task #743 (15 Dec 2026): the CPU seconds each job's runs used (counts.cpuS), by the time the run finished; a failed read leaves the figures null
        async with store.pool.acquire() as conn:
            for r in await conn.fetch(
                    "SELECT job, sum(v) FILTER (WHERE finished_at > now() - interval '24 hours') AS s24, count(v) FILTER (WHERE finished_at > now() - interval '24 hours') AS n24, "
                    "sum(v) AS s7, count(v) AS n7 FROM (SELECT job, finished_at, CASE WHEN jsonb_typeof(counts->'cpuS') = 'number' THEN (counts->>'cpuS')::float END AS v "
                    "FROM job_runs WHERE finished_at > now() - interval '7 days' AND counts ? 'cpuS') t GROUP BY job"):
                cpu[r["job"]] = dict(r)
    except Exception:   # nosec B110
        cpu = {}
    beat: Dict[str, Any] = {}
    try:
        raw = await redis.get(BEAT_KEY)
        beat = json.loads(raw) if raw else {}
    except Exception:   # nosec B110
        pass
    cap = beat.get("capacityMb")
    if isinstance(cap, (int, float)) and cap > 0 and "JOBS_CAPACITY_MB" not in env:
        # judge "can never start here" by the memory of the container the supervisor runs in (the jobs container), not this website container's (14 Nov 2026)
        env = {**env, "JOBS_CAPACITY_MB": str(int(cap))}
    age = (now.timestamp() - float(beat["at"])) if beat.get("at") else None
    alive = age is not None and age <= HEARTBEAT_STALE_S
    out["supervisor"] = {"alive": alive, "heartbeatAgeSeconds": int(age) if age is not None else None, "heartbeatAt": _iso(datetime.fromtimestamp(beat["at"], timezone.utc)) if beat.get("at") else None,
                         "running": beat.get("running", []), "dbOk": beat.get("dbOk"), "startedAt": _iso(datetime.fromtimestamp(beat["startedAt"], timezone.utc)) if beat.get("startedAt") else None,
                         "version": beat.get("version")}   # the commit the jobs container runs (11 Dec 2026: is a fix already running there?)
    rows = [job_row(j, states.get(j.name) or JobState(job=j.name), now, env, bool(pause)) for j in jobs]
    out["starved"] = starved_summary(jobs, states, rows, now)
    gate = await memory_weights(store, redis, jobs, cap if isinstance(cap, (int, float)) and cap > 0 else None)
    for r in rows:
        w = gate["jobs"].get(r["name"])
        if w:
            r.update(w)
    out["memoryGate"] = {k: v for k, v in gate.items() if k != "jobs"}
    not_running_code(rows, jobs, gate, out["supervisor"].get("version"))
    out["aloneTurn"] = alone_turn(beat.get("aloneTurn"), rows)
    if out["aloneTurn"]:
        out["starved"]["heldBehindAlone"] = len(out["aloneTurn"]["queued"])
    try:   # Global Desk Part 24: each offloaded task is a row like any other (class "offload"), from the run ledger; a failed read only leaves them out
        from ..world.offload.ledger import status_rows
        rows += await status_rows(store.pool, now)
    except Exception:   # nosec B110
        pass
    for r in rows:
        lf = last_failure(failures.get(r["name"]))
        if lf is not None:
            r["lastFailure"] = lf
        if causes24.get(r["name"]):
            r["stops24h"] = causes24[r["name"]]
        c = cpu.get(r["name"]) or {}
        r["cpuMin24h"] = cpu_minutes(c.get("s24"), c.get("n24"))
        r["cpuMin7d"] = cpu_minutes(c.get("s7"), c.get("n7"))
    out["jobs"] = rows
    out["cpuTop24h"] = cpu_top(cpu)
    out["cpuNote"] = CPU_NOTE
    totals: Dict[str, int] = {}
    for per in causes24.values():
        for c, k in per.items():
            totals[c] = totals.get(c, 0) + k
    out["stops24h"] = {"byCause": dict(sorted(totals.items(), key=lambda kv: -kv[1])), "system": sum(k for c, k in totals.items() if c in SYSTEM_CAUSES),
                       "causes": {c: CAUSE_TEXT[c] for c in totals if c in CAUSE_TEXT},
                       "note": "runs that failed, were killed or ran out of time in the last 24 hours, by cause; 'system' counts those the job did not cause "
                               "(out of memory, a supervisor restart or stop, a move of the jobs container to new code)"}
    out["offloaded"] = [r["name"] for r in rows if r.get("offloaded")]
    overdue = [r["name"] for r in rows if r["overdue"]]
    failing = [r["name"] for r in rows if r["consecutiveFailures"] >= 3]
    out["overdue"] = overdue
    out["failing"] = failing
    out["degraded"] = [{"name": r["name"], "reason": r["reason"]} for r in rows if r["state"] == "degraded"]   # finished with the essential step done; an optional step did not work (not a failure)
    out["degraded"] += starved_degraded(out["starved"])   # 23 Dec 2026 (for #899): a job starved more than a day is degraded too
    out["nearLimit"] = [w for w in (near_limit(j, recent_runs.get(j.name, [])) for j in jobs if not disabled_reason(j, env)) if w]
    external = {j.name for j in jobs if j.external}
    out["disabledByConfig"] = [{"name": r["name"], "reason": r["disabledReason"]} for r in rows if r["disabledByConfig"] and r["name"] not in external]
    try:   # a deploy waiting for a long job to finish (deploy_gate.py): shown so a held deploy is never a mystery
        from .deploy_gate import read_hold
        hold = await read_hold(redis)
    except Exception:
        hold = None
    mode = (hold or {}).get("mode") or ("deploying" if (hold or {}).get("deploying") else "draining")
    out["deployHold"] = ({"sha": hold.get("sha"), "mode": mode, "waitingFor": hold.get("waitingFor"),
                          "since": _iso(datetime.fromtimestamp(float(hold["since"]), timezone.utc)) if hold.get("since") else None,
                          "drainAt": _iso(datetime.fromtimestamp(float(hold["drainAt"]), timezone.utc)) if hold.get("drainAt") else None,
                          "holdsLongJobs": mode != "batching", "maxMinutes": hold.get("maxMinutes"),
                          "note": {"batching": "New job code is waiting; nothing is held: long jobs keep starting and the move goes in a gap (deploy_gate.py).",
                                   "deploying": "The jobs container is moving to the new code now; long jobs start again as soon as it runs."}.get(
                              mode, "The move waits for the running long jobs to finish by themselves; no new long job starts meanwhile, and a resumable job with no "
                                         "time promise pauses and continues after the move. It moves by itself.")}
                         if hold else None)
    out["pause"] = {"paused": bool(pause), "until": _iso(pause.until) if pause else None, "untilIST": fmt_ist(pause.until) if pause else None,
                    "resumesAutomatically": True, "setBy": "admin" if pause else None, "legacy": bool(pause and pause.legacy),
                    "note": "Only the heavy bulk loads pause. Results, calendars, quotes, alerts and on-demand builds ignore the switch."}
    # task #916: the company report queue, so a queue filling up is seen before visitors meet "Many reports are being prepared right now"
    try:
        rq = await store.queue_counts() if hasattr(store, "queue_counts") else None
    except Exception:
        rq = None
    out["reportQueue"] = ({**rq, "cap": int((env if env is not None else os.environ).get("QUEUE_MAX_PENDING", "500")),   # config.Settings.queue_max_pending
                           "note": "companies visitors wait for (their first build; the 'busy' answer starts at the cap) and background refreshes of stored "
                                   "reports (served after every visitor, at most refreshMax); oldestVisitorSeconds is the longest current wait"}
                          if rq is not None else {"note": "the report queue could not be read"})
    fresh: Optional[Dict[str, Any]] = None
    canary: Optional[Dict[str, Any]] = None
    try:
        raw = await redis.get(FRESH_KEY)
        fresh = json.loads(raw) if raw else None
        raw = await redis.get(CANARY_KEY)
        canary = json.loads(raw) if raw else None
    except Exception:   # nosec B110
        pass
    out["data"] = fresh or {"checkedAt": None, "dataFresh": None, "datasets": [], "note": "the freshness check has not run yet"}
    out["dataFresh"] = out["data"].get("dataFresh")
    out["canary"] = canary or {"checkedAt": None, "ok": None, "mismatches": [], "note": "the canary has not run yet"}
    out["system"] = (fresh or {}).get("system", {})
    # task #542 rework (18 Dec 2026): the server's memory, swap, CPU and disk waits of the last hour, one sample a minute (finlit/hostwatch.py), numbers
    # only, like the disk figures above, so a slow minute can be told apart from the website's own holds by anyone checking the site's health
    from .. import hostwatch
    out["host"] = hostwatch.public(await hostwatch.recent(redis, 60))
    # 24 Dec 2026 (for #899): captured shareholding answers the batch read could not use (finlit/holdings_screen.py), counted, never silent
    try:
        from ..holdings_screen import capture_unreadable
        out["ownershipCapture"] = capture_unreadable()
    except Exception:   # noqa: BLE001 - a count for the status page never breaks the status page
        log.warning("ownership capture count not read", exc_info=True)
    # 18 Dec 2026: what in the website holds the most, hourly (finlit/webmem.py): code names and estimated MB only, to see which one grows
    from .. import webmem
    out["webMemory"] = {"snapshots": await webmem.recent(redis, 12),
                        "note": "hourly, newest first: the website's biggest in-memory holders (module.name, estimated MB by sampling, entries); "
                                "lru caches show entries only (finlit/webmem.py)"}
    cred = [c for c in (fresh or {}).get("credentials", [])]
    out["credentials"] = cred
    resultsLate = [r["name"] for r in rows if r["name"] in ("results", "results-light", "calendars") and (r["late"] or r["overdue"]) and not r["disabledByConfig"]]
    out["resultsDelayed"] = bool(resultsLate)
    # 21 Dec 2026 (the owner's permanent fix): how many of the top 1,000 and 2,500 have their report stored, measured by the jobs in the database after
    # each ingest and prune run (finlit/stored_coverage.py) and judged here against COVERAGE_MIN_TOP1000_PCT / COVERAGE_MIN_TOP2500_PCT: 484 of the top
    # 2,500 had gone (a prune keeping only 500) while every job stayed green
    from .. import stored_coverage
    out["storedCoverage"] = stored_coverage.judge(await stored_coverage.load(store), env, now)
    # 26 Dec 2026 (task #923, the coordinator): how far the results reader has got through the kept results filings, from its last run's record
    # (mf_meta "run:results-reader", worker.record_run), numbers only, so its progress needs no query on the server
    try:
        from ..resultsread import store as rstore
        async with store.pool.acquire() as conn:
            raw = await conn.fetchval("SELECT value FROM mf_meta WHERE key = 'run:results-reader'")
        out["resultsReader"] = rstore.public_progress(json.loads(raw) if isinstance(raw, str) else (dict(raw) if raw else None))
    except Exception:   # noqa: BLE001 - a count for the status page never breaks the status page
        log.warning("results reader progress not read", exc_info=True)
        out["resultsReader"] = {"at": None, "note": "the results reader's last run could not be read"}
    covered = out["storedCoverage"]["ok"] is not False
    # Task #660 S3 (1 Jan 2027): the jobs on their own. "healthy" also asks for fresh data, and two sets wait for a person (files uploaded by hand), so the
    # one uptime check on it stayed red and a job that really failed sent no new mail. Gatus now asks jobsHealthy and dataFresh in two checks.
    out["jobsHealthy"] = bool(alive and db_ok and not overdue and not cred and out["canary"].get("ok") is not False and covered)
    out["dataFresh"] = out["data"].get("dataFresh") is not False
    out["healthy"] = out["jobsHealthy"] and out["dataFresh"]
    out["healthNote"] = ("healthy" if out["healthy"] else "; ".join(x for x in (
        None if alive else "supervisor not reporting", None if db_ok else "database unreadable", f"overdue: {', '.join(overdue)}" if overdue else None,
        "credentials refused" if cred else None, "canary mismatch" if out["canary"].get("ok") is False else None,
        "stale data" if out["data"].get("dataFresh") is False else None, None if covered else out["storedCoverage"]["reason"]) if x))
    try:   # Global Desk Part 16: the release switches (world_desk, world_company_stats, world_alerts, world_public_metrics), state only
        from ..world.flags import states as world_flag_states
        out["worldFlags"] = await world_flag_states(store.pool)
    except Exception:
        out["worldFlags"] = []
    try:   # Global Desk Part 19 (task #648): the world-alerts job's last run, also while it is held ("held: world_alerts off"); counts for administrators
        async with store.pool.acquire() as conn:
            r = await conn.fetchrow("SELECT started_at, finished_at, status, reason, counts FROM world_alert_runs ORDER BY id DESC LIMIT 1")
        out["worldAlerts"] = ({"at": _iso(r["started_at"]), "finishedAt": _iso(r["finished_at"]), "status": r["status"], "reason": r["reason"],
                               **({"counts": json.loads(r["counts"]) if isinstance(r["counts"], str) else r["counts"]} if admin else {})} if r else None)
    except Exception:
        out["worldAlerts"] = None
    if not admin:
        pass
    return out


# Task #728 (14 Dec 2026): the status is the same for every visitor (build() is called without `admin`). It was kept STATUS_TTL seconds, but each visitor
# who came after those seconds built it again, several at once when they came together (up to 2.3 s measured). Now ONE build runs at a time and the
# others wait for it; an answer up to STATUS_STALE seconds past its ttl is served at once while that one build runs, so nobody waits on the database
# for it. Older than that (or emptied: `_cache.update(t=0.0, body=None)`), it is built while the visitor waits, as before.
STATUS_TTL = 10.0
STATUS_STALE = 20.0
_lock: Dict[str, Any] = {}


async def _rebuild(store) -> None:
    loop = asyncio.get_running_loop()
    if _lock.get("loop") is not loop:                       # a lock belongs to one event loop (each test has its own)
        _lock.update(loop=loop, lock=asyncio.Lock(), task=None)
    lock = _lock["lock"]
    async with lock:
        if time.time() - _cache["t"] <= STATUS_TTL and _cache["body"] is not None:
            return                                          # built by the caller this one waited for
        body = await build(store, store.redis)
        _cache.update(t=time.time(), body=json.dumps(body, default=str))


def _refresh_later(store) -> None:
    task = _lock.get("task")
    if task is not None and not task.done() and _lock.get("loop") is asyncio.get_running_loop():
        return

    async def run() -> None:
        try:
            await _rebuild(store)
        except Exception:   # nosec B110 - the old answer stays until it is too old; the next visit then builds it and sees the error
            pass
    _lock["task"] = asyncio.get_running_loop().create_task(run())


@router.get("/status")
async def jobs_status(request: Request) -> Response:
    store = request.app.state.store
    age = time.time() - _cache["t"]
    if _cache["body"] is None or age > STATUS_TTL + STATUS_STALE:
        await _rebuild(store)
    elif age > STATUS_TTL:
        _refresh_later(store)
    return Response(content=_cache["body"], media_type="application/json", headers={"Cache-Control": "no-store"})
