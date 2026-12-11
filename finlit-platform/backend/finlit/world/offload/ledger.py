"""The offload run ledger (table offload_runs, migration 181; docs/WORLD.md, Part 24). Every run, wherever it ran, is one row, and the rows make an
offloaded task look like any other job: a row in /api/jobs/status, a dataset in the freshness report, an alert in the admin bell.

Results are applied here, in one transaction with the run's ledger row locked: the same run id twice is one write; results that fail the task's
schema, or that cover too few of the companies the run was given (partial), are refused and change nothing; a write that fails half-way is rolled
back. In every one of those cases the previous results stay in place, and the run is recorded with its reason.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from .tasks import TASKS, OffloadTask, Rejected

log = logging.getLogger("finlit.world.offload")
OUTCOMES = ("ok", "failed", "rejected", "expired", "not-sent")
FAILED = ("failed", "rejected", "expired", "not-sent")
OPEN = ("dispatched", "running")
RUNNERS = ("github", "kaggle", "oracle", "manual")
RUNNER_LABEL = {"github": "GitHub Actions", "kaggle": "Kaggle", "oracle": "the Oracle helper", "manual": "a hand-started runner", "server": "the server (fallback)"}
STATUS_TEXT = {"dispatched": "sent to the runner", "running": "the runner fetched its inputs", "ok": "results stored", "failed": "failed",
               "rejected": "results refused", "expired": "no results by the deadline", "not-sent": "not sent", "skipped": "skipped (results already fresh)"}


def public(text: str) -> str:
    """A reason fit for the public /api/jobs/status: the setting's own name stays in the Console and the admin alert."""
    text = re.sub(r"no-key: [^;]*", "no-key: a key is not set on the server (Console > Data health names it)", text or "")
    return re.sub(r"\b\w*(token|TOKEN|secret|SECRET|Token|Secret)\w*\b", "key", text)


def _iso(t: Optional[datetime]) -> Optional[str]:
    return t.isoformat(timespec="seconds") if t else None


def runner_of(run_id: str) -> str:
    head = run_id.split("-", 1)[0]
    return head if head in RUNNERS else "manual"


async def runs(conn: Any, task: str, limit: int = 30) -> List[Dict[str, Any]]:
    # newest first; the job stamps a runner attempt and the server's reduced run that follows it with the same clock reading, so on a tie the
    # server's run is the later one
    return [dict(r) for r in await conn.fetch("SELECT * FROM offload_runs WHERE task = $1 ORDER BY created_at DESC, (runner = 'server') DESC, run_id DESC "
                                              "LIMIT $2", task, limit)]


def _clock(now: Optional[datetime]) -> datetime:
    """Every time the ledger writes comes from one clock, the caller's (the job passes its own `now`), never the database's now(): the
    decisions in dispatch.decide compare these times with that same `now`."""
    return now or datetime.now(timezone.utc)


async def record_export(conn: Any, spec: OffloadTask, run_id: str, inputs_n: int, now: Optional[datetime] = None) -> Optional[str]:
    """The runner fetched its inputs: the run is 'running' (a run the server never dispatched, such as the backup schedule or a Kaggle notebook, is
    entered now, with the task's deadline from now). Returns a reason when the run id belongs to another task."""
    row = await conn.fetchrow(
        "INSERT INTO offload_runs (run_id, task, runner, status, created_at, deadline_at, exported_at, inputs_n) VALUES ($1, $2, $3, 'running', $4, $5, $4, $6) "
        "ON CONFLICT (run_id) DO UPDATE SET exported_at = $4, inputs_n = EXCLUDED.inputs_n, "
        "status = CASE WHEN offload_runs.status = 'dispatched' THEN 'running' ELSE offload_runs.status END "
        "RETURNING task", run_id, spec.name, runner_of(run_id), _clock(now), _clock(now) + timedelta(minutes=spec.deadline_min), inputs_n)
    return None if row["task"] == spec.name else "this run id belongs to another task"


async def apply(conn: Any, spec: OffloadTask, run_id: str, payload: Dict[str, Any], runner: Optional[str] = None,
                now: Optional[datetime] = None) -> Tuple[int, Dict[str, Any]]:
    """Applies one run's post (results, or a failure / skip report). (HTTP status, answer). Opens its own transaction."""
    st, now = payload.get("status", "ok"), _clock(now)
    runner = runner or (payload.get("runner") if payload.get("runner") in RUNNERS else runner_of(run_id))
    async with conn.transaction():
        await conn.execute("INSERT INTO offload_runs (run_id, task, runner, status, scope, created_at) VALUES ($1, $2, $3, 'running', $4, $5) ON CONFLICT (run_id) DO NOTHING",
                           run_id, spec.name, runner, payload.get("scope") if payload.get("scope") in ("full", "reduced") else "full", now)
        row = await conn.fetchrow("SELECT * FROM offload_runs WHERE run_id = $1 FOR UPDATE", run_id)
        if row["task"] != spec.name:
            return 409, {"status": "conflict", "detail": "this run id belongs to another task"}
        if row["status"] == "ok":
            return 200, {"status": "duplicate", "runId": run_id, "rows": row["rows"], "detail": "this run's results are already stored; nothing changed"}
        if st in ("failed", "skipped"):
            err = str(payload.get("error") or ("the runner reported a failure" if st == "failed" else ""))[:300]
            await conn.execute("UPDATE offload_runs SET status = $2, error = $3, finished_at = $5, runner = $4 WHERE run_id = $1", run_id, st, err, runner, now)
            return 200, {"status": "recorded", "runId": run_id, "outcome": st}
        if st != "ok":
            return 422, {"status": "rejected", "detail": "status must be ok, failed or skipped"}
        try:
            rows, as_of, scope = spec.validate(payload, row["inputs_n"])
        except Rejected as e:
            await conn.execute("UPDATE offload_runs SET status = 'rejected', error = $2, finished_at = $4, runner = $3 WHERE run_id = $1", run_id, str(e)[:300], runner, now)
            return 422, {"status": "rejected", "runId": run_id, "detail": str(e)[:300]}
        if scope == "full":
            newer = await conn.fetchval("SELECT run_id FROM offload_runs WHERE task = $1 AND status = 'ok' AND scope = 'full' AND created_at > $2 LIMIT 1",
                                        spec.name, row["created_at"])
            if newer:
                await conn.execute("UPDATE offload_runs SET status = 'rejected', error = $2, finished_at = $3 WHERE run_id = $1", run_id,
                                   "a newer run's results are already in place", now)
                return 409, {"status": "rejected", "runId": run_id, "detail": "a newer run's results are already in place"}
        try:
            async with conn.transaction():          # a savepoint: a write that fails half-way leaves every previous row as it was
                n = await spec.write(conn, rows, as_of, run_id, scope)
        except Exception as e:
            log.warning("offload write failed for %s (%s)", run_id, type(e).__name__)
            await conn.execute("UPDATE offload_runs SET status = 'failed', error = $2, finished_at = $4, runner = $3 WHERE run_id = $1", run_id,
                               f"the write failed ({type(e).__name__}); the previous results stay in place"[:300], runner, now)
            return 500, {"status": "failed", "runId": run_id, "detail": "the write failed; the previous results stay in place"}
        late = row["deadline_at"] is not None and row["status"] == "expired"
        cs = payload.get("computeSeconds")
        await conn.execute("UPDATE offload_runs SET status = 'ok', rows = $2, scope = $3, finished_at = $7, runner = $4, compute_s = $5, error = '', note = $6 "
                           "WHERE run_id = $1", run_id, n, scope, runner, float(cs) if isinstance(cs, (int, float)) and not isinstance(cs, bool) else None,
                           "arrived after the deadline" if late else row["note"], now)
    return 200, {"status": "stored", "runId": run_id, "rows": n, "scope": scope}


# ------------------------------------------------------------------------------------------------ what the jobs page, freshness and alerts read
async def facts(conn: Any, spec: OffloadTask) -> Dict[str, Any]:
    rs = await runs(conn, spec.name, 40)
    ok = [r for r in rs if r["status"] == "ok"]
    full = [r for r in ok if r["scope"] == "full"]
    outcome = next((r for r in rs if r["status"] in OUTCOMES and r["runner"] != "server"), None)
    return {"runs": rs, "lastOk": ok[0] if ok else None, "lastFull": full[0] if full else None, "outcome": outcome,
            "firstSeen": rs[-1]["created_at"] if rs else None, "open": next((r for r in rs if r["status"] in OPEN), None)}


def _when(t: Optional[datetime]) -> str:
    from ...jobs.schedule import fmt_ist
    return fmt_ist(t) if t else "never"


def no_key(run: Any) -> bool:
    """A run that was not sent because a key is not set on the server: an owner step (the job row's reason and the admin alert name it, and the
    server's reduced run fills in), not a runner failing, so it never counts towards `failing` (found live on 10 Dec 2026: world-betas showed as
    failing after four nights without the GitHub key, while every night's reduced results were stored)."""
    return run["status"] == "not-sent" and str(run["error"] or "").startswith("no-key")


def job_row(spec: OffloadTask, f: Dict[str, Any], now: datetime, public_view: bool = False) -> Dict[str, Any]:
    """The task as a row of /api/jobs/status, with the same fields and the same late / overdue rules as every registry job (its SLA is fresh_h)."""
    from ...jobs.due import JobState, sla_status
    from ...jobs.registry import Job, Sla
    last = f["lastOk"]
    st = JobState(job=spec.name, first_seen_at=f["firstSeen"], last_success_at=(last["finished_at"] if last else None))
    sla_h = spec.sla_h or spec.fresh_h
    sla = sla_status(Job(spec.name, sla=Sla(spec.sla_kind, sla_h)), st, now)
    newest = f["runs"][0] if f["runs"] else None
    where = RUNNER_LABEL.get(spec.runner, spec.runner)
    if newest is None:
        state, reason = "idle", f"waiting for its first run: the {spec.job} job sends it to {where} in the NIGHT window (from 23:00 IST)"
    elif newest["status"] in OPEN:
        state, reason = "running", f"on {RUNNER_LABEL.get(newest['runner'], newest['runner'])}: {STATUS_TEXT[newest['status']]}, results due by {_when(newest['deadline_at'])}"
    elif newest["status"] == "ok" and newest["scope"] == "reduced":
        why = f["outcome"]["error"] if f["outcome"] and f["outcome"]["status"] in FAILED else "the runner did not deliver"
        state, reason = "degraded", f"{why}; the server computed {spec.fallback_text} ({newest['rows']} rows)"
    elif newest["status"] == "ok" or newest["status"] == "skipped":
        state, reason = "idle", f"last results from {RUNNER_LABEL.get(last['runner'], last['runner']) if last else where}: {last['rows'] if last else 0} rows"
    else:
        state, reason = "failed", f"{STATUS_TEXT.get(newest['status'], newest['status'])}: {newest['error'] or 'no reason given'}; the previous results stay in place"
    fails = 0
    for r in f["runs"]:
        if r["status"] == "ok" and r["scope"] == "full":
            break
        if r["status"] in FAILED and r["runner"] != "server" and not no_key(r):
            fails += 1
    return {"name": spec.name, "class": "offload", "runner": spec.runner, "workflow": spec.workflow, "offloaded": True,
            "description": f"{spec.title}: {spec.what}. Offloaded to {where}; results come back through the guarded upload route",
            "priority": None, "state": state, "reason": (public(reason) if public_view else reason)[:200],
            "lastSuccessAt": _iso(st.last_success_at), "ageHours": round(sla.age_hours, 2) if sla.age_hours is not None else None,
            "slaHours": sla_h, "slaKind": spec.sla_kind, "slaDeadline": _iso(sla.deadline), "late": sla.breached, "overdue": sla.overdue,
            "nextDueAt": None, "lastAttemptAt": _iso(newest["created_at"]) if newest else None, "lastStatus": newest["status"] if newest else None,
            "consecutiveFailures": fails, "retryAt": None, "held": False, "disabledByConfig": False, "disabledReason": None, "honoursPause": False,
            "lastScope": last["scope"] if last else None, "rows": last["rows"] if last else None}


async def status_rows(pool: Any, now: datetime) -> List[Dict[str, Any]]:
    out = []
    async with pool.acquire() as conn:
        for spec in TASKS.values():
            out.append(job_row(spec, await facts(conn, spec), now, public_view=True))
    return out


async def freshness_facts(conn: Any) -> Dict[str, Any]:
    out = {}
    for spec in TASKS.values():
        f = await facts(conn, spec)
        out[spec.name] = {k: f[k] for k in ("lastOk", "lastFull", "outcome")}
    return out


def _weekday_hours(start: datetime, end: datetime) -> float:
    """Hours between two moments that fall on Monday to Friday (IST): the age of results from a task that runs on weekday nights only."""
    from ..register import weekday_hours
    ist = timedelta(hours=5, minutes=30)
    return weekday_hours(start + ist, end + ist)


def judge(all_facts: Dict[str, Any], now: datetime) -> list:
    """One freshness dataset per task: fresh while its results are newer than fresh_h, stale after stale_h (the supervisor then forces the
    offload-dispatch job, which runs the server's reduced fallback). A failed last run, or results from the reduced fallback, make it at least late,
    with the reason and the date of the results still in place."""
    from ...jobs.freshness import judge_age
    out = []
    for name, f in all_facts.items():
        spec = TASKS.get(name)
        if spec is None:
            continue
        last, full, outcome = f.get("lastOk"), f.get("lastFull"), f.get("outcome")
        key, label = "offload_" + name.replace("-", "_"), f"{spec.title} (offloaded)"
        if last is None:
            detail = ("no results yet: the last run " + STATUS_TEXT.get(outcome["status"], outcome["status"]) + f" ({outcome['error'] or 'no reason given'})"
                      if outcome and outcome["status"] in FAILED else "no results yet: the first run is sent in the NIGHT window (from 23:00 IST)")
            ds = judge_age(key, label, [spec.job], None, now, spec.fresh_h, spec.stale_h, detail)
            # Part 12 (D79): never "unknown". A run that failed with nothing to keep is stale (the supervisor then forces the job, whose server
            # fallback computes the reduced results); before the first run it is late, with the reason
            ds.status = "stale" if outcome and outcome["status"] in FAILED else "late"
            ds.detail = public(ds.detail)
            out.append(ds)
            continue
        ds = judge_age(key, label, [spec.job], last["finished_at"], now, spec.fresh_h, spec.stale_h,
                       f"{last['rows']} rows from {RUNNER_LABEL.get(last['runner'], last['runner'])} ({last['scope']} scope)")
        if spec.weekday_age and last["finished_at"]:     # weekday nights only: Saturday and Sunday hours do not count towards the age
            age = round(_weekday_hours(last["finished_at"], now), 1)
            ds.lag, ds.status = age, "fresh" if age <= spec.fresh_h else "late" if age <= spec.stale_h else "stale"
            ds.expected = f"newer than {spec.fresh_h:g} weekday hours"
        failed_since = outcome is not None and outcome["status"] in FAILED and (full is None or outcome["created_at"] > full["created_at"])
        if failed_since:
            ds.detail = (f"the last run on {RUNNER_LABEL.get(outcome['runner'], outcome['runner'])} {STATUS_TEXT.get(outcome['status'], outcome['status'])} "
                         f"({outcome['error'] or 'no reason given'}); the previous results from {_when(last['finished_at'])} stay in place")
        if last["scope"] == "reduced":
            ds.detail += f"; reduced scope ({spec.fallback_text})" + (f", full results from {_when(full['finished_at'])}" if full else "")
        if ds.status == "fresh" and (failed_since or last["scope"] == "reduced"):
            ds.status = "late"
        ds.detail = public(ds.detail)
        out.append(ds)
    return out


async def alerts(pool: Any, now: datetime) -> List[tuple]:
    """The admin bell: an offloaded run that failed, was refused, expired or could not be sent, while no full results have come since."""
    out = []
    async with pool.acquire() as conn:
        for spec in TASKS.values():
            f = await facts(conn, spec)
            o, full, last = f["outcome"], f["lastFull"], f["lastOk"]
            if not o or o["status"] not in FAILED or (full and full["created_at"] > o["created_at"]):
                continue
            kept = (f"The previous results from {_when(last['finished_at'])} ({last['rows']} rows, {last['scope']} scope) stay in place."
                    if last else "There are no earlier results to keep.")
            out.append((f"offload:{spec.name}", f"FinLit offloaded run {STATUS_TEXT.get(o['status'], o['status'])}: {spec.name}",
                        f"{spec.title}: run {o['run_id']} on {RUNNER_LABEL.get(o['runner'], o['runner'])} {STATUS_TEXT.get(o['status'], o['status'])} "
                        f"({o['error'] or 'no reason given'}). {kept} The server computes {spec.fallback_text} when the runner misses its deadline, and the next "
                        f"run is sent in the NIGHT window. Console > Data health > Offloaded work has every run (docs/WORLD.md, Part 24)."))
    return out


def run_json(r: Dict[str, Any]) -> Dict[str, Any]:
    return {"runId": r["run_id"], "runner": r["runner"], "runnerLabel": RUNNER_LABEL.get(r["runner"], r["runner"]), "scope": r["scope"],
            "status": r["status"], "statusText": STATUS_TEXT.get(r["status"], r["status"]), "createdAt": _iso(r["created_at"]),
            "dispatchedAt": _iso(r["dispatched_at"]), "deadlineAt": _iso(r["deadline_at"]), "exportedAt": _iso(r["exported_at"]),
            "inputs": r["inputs_n"], "finishedAt": _iso(r["finished_at"]), "rows": r["rows"],
            "computeSeconds": round(r["compute_s"], 2) if r["compute_s"] is not None else None, "error": r["error"], "note": r["note"]}


async def admin_view(pool: Any, now: datetime, env: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    import os
    from . import contract
    from .dispatch import token
    env = os.environ if env is None else env
    tasks = []
    async with pool.acquire() as conn:
        for spec in TASKS.values():
            f = await facts(conn, spec)
            try:
                summary = await spec.summary(conn)
            except Exception as e:   # the panel never breaks on one task
                summary = {"error": type(e).__name__}
            tasks.append({"name": spec.name, "title": spec.title, "what": spec.what, "when": spec.when, "dispatchJob": spec.job,
                          "runner": spec.runner, "runnerLabel": RUNNER_LABEL.get(spec.runner),
                          "workflow": spec.workflow, "deadlineMin": spec.deadline_min, "everyH": spec.every_h, "freshH": spec.fresh_h, "staleH": spec.stale_h,
                          "fallback": spec.fallback_text, "job": job_row(spec, f, now), "runs": [run_json(r) for r in f["runs"][:15]], "results": summary})
    return {"asOf": _iso(now), "tasks": tasks,
            "setup": {"secret": contract.secret(env) is not None, "dispatchKey": bool(token(env)), "repo": env.get("OFFLOAD_GH_REPO") or "Yusra-Khan532/Financial-Portfolio",
                      "ref": env.get("OFFLOAD_GH_REF") or "main"}}
