"""The offload-dispatch job (docs/WORLD.md, Part 24; decisions D21 and D22): sends each offloaded task to its free runner in the NIGHT window, expires
runs that miss their deadline, and runs the task's reduced version on the server when the runner had its chance and did not deliver.

Every 30 minutes, for each task in tasks.TASKS:
  1. a run still waiting after its deadline becomes 'expired';
  2. a run that is still inside its deadline is left alone;
  3. full results newer than the task's every_h (20 h): nothing to do;
  4. the runner was tried tonight (since the last 23:00 IST; expired, failed, refused, or could not be sent) and no results of any scope came
     since: the server computes the reduced version (world betas: the 100 largest companies), so the page never waits on a runner's queue;
  5. otherwise, inside the NIGHT window (23:00 to 05:00 IST) and when the runner was not tried tonight: workflow_dispatch on GitHub with a new
     run id, recorded first (one runner attempt a night, never a second dispatch after a miss). Without a key
     (OFFLOAD_GH_TOKEN, or OFFLOAD_SECRET, which the runner needs to answer) nothing is sent: the run is recorded 'not-sent' with the reason
     ("no-key: ..."), and step 4 runs at once.
Each task names the registry job that dispatches it (tasks.OffloadTask.job): offload-dispatch (every 30 minutes, NIGHT window) for world-betas;
impact-stats (Part 14a, D68) for factor-betas, whose registry time rule lets it start only on weekday nights (Monday to Friday, 23:00 to 03:30 IST).
Scheduled workflows in a public repository are switched off after 60 days without activity, so the server dispatches; each workflow keeps a cron
only as a backup, and that backup stops at once when the server already holds the night's results.
"""
from __future__ import annotations

import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Mapping, Optional

from . import contract, ledger
from .tasks import TASKS, OffloadTask

GITHUB_API = "https://api.github.com"
DEFAULT_REPO = "Yusra-Khan532/Financial-Portfolio"
TOKEN_ENV = "OFFLOAD_GH_TOKEN"


def token(env: Mapping[str, str]) -> str:
    return (env.get(TOKEN_ENV) or "").strip()


def new_run_id(prefix: str, now: datetime) -> str:
    return f"{prefix}-{now.strftime('%Y%m%d%H%M')}-{secrets.token_hex(3)}"


def night_start(now: datetime) -> datetime:
    """The 23:00 IST that began the current night: today's once it has passed, else yesterday's. The day after a night (05:00 to 23:00 IST)
    belongs to that night, so a run that expired at 02:00 IST is still tonight's at noon, and the next dispatch waits for 23:00."""
    from ...jobs.schedule import IST, WINDOWS, ist
    i, start = ist(now), WINDOWS["NIGHT"].start
    day = i.date() if i.time() >= start else i.date() - timedelta(days=1)
    return datetime.combine(day, start, IST)


def decide(spec: OffloadTask, f: Dict[str, Any], now: datetime, night: bool, force: Optional[str] = None) -> str:
    """dispatch | fallback | outstanding | fresh | wait. Pure, from the ledger facts (ledger.facts) and the job's own clock `now`: every time it
    compares was written with that same clock (ledger._clock), never the database's. One runner attempt a night (night_start): a run that
    failed, was refused, expired or could not be sent tonight is followed by the server's reduced version, never by a second dispatch."""
    if f.get("open") is not None and (f["open"]["deadline_at"] is None or f["open"]["deadline_at"] > now):
        return "outstanding"
    if force in ("dispatch", "fallback"):
        return force
    since = now - timedelta(hours=spec.every_h)
    full, ok = f.get("lastFull"), f.get("lastOk")
    if full and full["finished_at"] and full["finished_at"] >= since:
        return "fresh"
    tonight = night_start(now)
    tried = next((r for r in f.get("runs", []) if r["runner"] != "server" and r["status"] in ledger.FAILED and r["created_at"] >= tonight), None)
    if tried and not (ok and ok["finished_at"] and ok["finished_at"] >= tonight):
        return "fallback"
    attempted = any(r["runner"] != "server" and r["status"] != "skipped" and r["created_at"] >= tonight for r in f.get("runs", []))
    if night and not attempted and spec.runner == "github" and not before_dispatch_from(spec, now):
        return "dispatch"
    return "wait"


def before_dispatch_from(spec: OffloadTask, now: datetime) -> bool:
    """True while tonight's NIGHT window has not yet reached the task's dispatch_from (task #899: news-sentiment waits for 00:30 IST, the
    repository's quietest Actions hour). Measured from the night's start (23:00 IST), so 00:30 IST comes after 23:45 IST."""
    if spec.dispatch_from is None:
        return False
    from ...jobs.schedule import WINDOWS
    start = WINDOWS["NIGHT"].start
    h, m = spec.dispatch_from
    want = ((h * 60 + m) - (start.hour * 60 + start.minute)) % (24 * 60)
    return (now - night_start(now)).total_seconds() / 60 < want


async def send(spec: OffloadTask, run_id: str, env: Mapping[str, str], client: Any = None) -> Optional[str]:
    """workflow_dispatch: None when GitHub accepted it, else the reason it was not sent (no-key ..., or GitHub's answer)."""
    if not token(env):
        return f"no-key: {TOKEN_ENV} is not set in /opt/finlit/.env.aws (a GitHub token allowed to run this repository's Actions)"
    if contract.secret(env) is None:
        return f"no-key: {contract.SECRET_ENV} is not set in /opt/finlit/.env.aws (the runner could not fetch its inputs or send results)"
    import httpx
    repo = (env.get("OFFLOAD_GH_REPO") or DEFAULT_REPO).strip()
    url = f"{GITHUB_API}/repos/{repo}/actions/workflows/{spec.workflow}/dispatches"
    own = client is None
    client = client or httpx.AsyncClient(timeout=20.0)
    try:
        r = await client.post(url, json={"ref": env.get("OFFLOAD_GH_REF") or "main", "inputs": {"run_id": run_id}},
                              headers={"Authorization": f"Bearer {token(env)}", "Accept": "application/vnd.github+json",
                                       "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "FinLit-offload"})
        if r.status_code in (200, 204):
            return None
        return f"GitHub refused the dispatch (HTTP {r.status_code})" + (": check the token's Actions permission" if r.status_code in (401, 403, 404) else "")
    except Exception as e:
        return f"GitHub could not be reached ({type(e).__name__})"
    finally:
        if own:
            await client.aclose()


async def fallback(store: Any, spec: OffloadTask, now: datetime, why: str) -> Dict[str, Any]:
    """The task's reduced version, computed on the server with the runner's own arithmetic, applied through the same ledger path (schema check,
    atomic write) as a runner's results."""
    import gzip
    import json
    t0 = time.monotonic()
    async with store.pool.acquire() as conn:
        raw, meta = await spec.export(conn, limit=spec.fallback_limit, **({"store": store} if spec.needs_store else {}))
    export = json.loads(gzip.decompress(raw))
    t1 = time.monotonic()
    payload = spec.compute(export)
    payload.update(status="ok", computeSeconds=round(time.monotonic() - t1, 3))
    rid = new_run_id("server", now)
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO offload_runs (run_id, task, runner, scope, status, created_at, exported_at, inputs_n, note) "
                           "VALUES ($1, $2, 'server', 'reduced', 'running', $5, $5, $3, $4)", rid, spec.name, meta.get("symbols"), f"fallback: {why}"[:300], now)
        code, answer = await ledger.apply(conn, spec, rid, payload, runner="server", now=now)
    return {"runId": rid, "status": answer.get("status"), "rows": answer.get("rows"), "detail": answer.get("detail"), "seconds": round(time.monotonic() - t0, 2)}


async def run(store: Any, now: Optional[datetime] = None, env: Optional[Mapping[str, str]] = None, client: Any = None, max_minutes: float = 3.0,
              only: Optional[str] = None, force: Optional[str] = None, job: Optional[str] = None) -> Dict[str, Any]:
    """One pass over the offloaded tasks. `job`: only the tasks that registry job dispatches (offload-dispatch, or Part 14a's impact-stats, which
    starts only on weekday nights); `only`: that one task, whichever job it belongs to (the Console's buttons)."""
    from ...jobs.schedule import window_open
    now = now or datetime.now(timezone.utc)
    env = os.environ if env is None else env
    t_end = time.monotonic() + max_minutes * 60
    done: Dict[str, Any] = {}
    errors, fell_back = [], []
    # Every pass expires every task's open run past its deadline, whichever job sends the task (for #899, 26 Dec 2026): analog-stats is sent by
    # impact-stats, which starts on weekday nights only, so its run read "running ... results due by" all weekend long after its deadline.
    async with store.pool.acquire() as conn:
        gone = await conn.fetch("UPDATE offload_runs SET status = 'expired', finished_at = $1, error = 'no results by the deadline' "
                                "WHERE status IN ('dispatched', 'running') AND deadline_at < $1 RETURNING run_id, task", now)
    expired_by: Dict[str, List[str]] = {}
    for r in gone:
        expired_by.setdefault(r["task"], []).append(r["run_id"])
    for spec in TASKS.values():
        if only and spec.name != only:
            continue
        if job and not only and spec.job != job:
            continue
        if time.monotonic() > t_end:
            done[spec.name] = {"action": "not-reached"}
            continue
        expired = expired_by.pop(spec.name, [])
        async with store.pool.acquire() as conn:
            f = await ledger.facts(conn, spec)
        action = decide(spec, f, now, window_open("NIGHT", now), force)
        out: Dict[str, Any] = {"action": action, "expired": expired}
        if action == "dispatch":
            rid = new_run_id(spec.runner, now)
            async with store.pool.acquire() as conn:
                await conn.execute("INSERT INTO offload_runs (run_id, task, runner, status, created_at, dispatched_at, deadline_at) VALUES ($1, $2, $3, 'dispatched', $4, $4, $5)",
                                   rid, spec.name, spec.runner, now, now + timedelta(minutes=spec.deadline_min))
            if spec.precompute:
                out["precomputed"] = await ledger.precompute_export(store, spec, rid)    # the route then serves this file (for #899)
            why = await send(spec, rid, env, client)
            out["runId"] = rid
            if why is None:
                out["sent"] = True
            else:
                async with store.pool.acquire() as conn:
                    await conn.execute("UPDATE offload_runs SET status = 'not-sent', error = $2, finished_at = $3 WHERE run_id = $1", rid, why[:300], now)
                out.update(sent=False, why=why)
                action = "fallback"
        if action == "fallback":
            try:
                reason = out.get("why") or ("the run expired" if expired else "the runner did not deliver") if force != "fallback" else "started by an administrator"
                out["fallback"] = await fallback(store, spec, now, reason)
                fell_back.append(f"{spec.name}: {reason}; the server computed {spec.fallback_text}")
                if out["fallback"]["status"] != "stored":
                    errors.append(f"{spec.name}: the server's reduced run was not stored ({out['fallback'].get('detail')})")
            except Exception as e:
                errors.append(f"{spec.name}: the server's reduced run failed ({type(e).__name__}: {e})"[:300])
        done[spec.name] = out
    # a runner that did not deliver leaves the job degraded (the reduced results are in use), never failed; only the server's own run failing fails it
    status = "failed" if errors else "partial" if fell_back else "ok"
    res: Dict[str, Any] = {"status": status, "tasks": done}
    if expired_by:
        res["expiredOther"] = expired_by       # runs of tasks this pass does not send: now failed on the jobs page; their own job decides what follows
    if errors or fell_back:
        res["error"] = "; ".join(errors + fell_back)[:600]
    return res
