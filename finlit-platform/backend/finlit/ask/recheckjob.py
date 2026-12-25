"""Task #867: the owner's recheck set asked by the server itself after each deploy (job `ai-recheck`), so the scorecard's "Owner recheck" row and the
Answer check's run page never wait for an administrator's click (the coordinator, 23 Dec 2026).

The set ("recheck", ask/recheck867.py SET_ROWS) is the recheck questions that need no member's own data, each answer graded by code against the
recheck prompt's rule. This job asks it exactly as the head-to-head job asks its set (ask/irisjob.py: the site's own app in this process, never
reachable from outside, the first active administrator as the member, POST /api/ask with `check` on: no allowance used, nothing cached, nothing
kept in the question memory), with these rules:
  * no outside key, ever: FinLit's own path only (every outside engine's key empty in this process's app, the network guard refusing any AI host),
    as the nightly drill and the no-key launch (22 Dec 2026); kept as an engine "finlit-own" run;
  * at most five questions a minute (check.GAP_SECONDS, 12.5 s between questions);
  * only in the quiet hours outside market time (21:30 to 08:30 IST, irisjob.quiet_hours) and while no other Answer check is asking;
  * when it is due: the code this process runs (APP_VERSION, the commit the image was built from) differs from the note of the job's last finished
    run (a deploy), or that run is EVERY_DAYS old, or there is none; otherwise it ends at once. With no deploy for a week it still runs once a week,
    so its promise (registry: 8 days) never reads late on a day without a deploy;
  * a light job through the supervisor, ranked after the head-to-head (it waits behind it and behind every long job), with declared memory.
"""
from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Tuple

from . import irisjob

log = logging.getLogger("finlit.ask.recheckjob")

JOB = "ai-recheck"
STARTED_BY = "ai-recheck job"
EVERY_DAYS = 7
OWN_ENGINE = irisjob.OWN_ENGINE


def version() -> str:
    """The commit this process's image was built from (the same variable /api/health reports)."""
    return (os.getenv("APP_VERSION") or "").strip() or "unknown"


def note_of(v: str) -> str:
    return f"version {v}"


def quiet_hours(now: Optional[datetime] = None) -> bool:
    return irisjob.quiet_hours(now)


async def last_job_run(pool) -> Optional[Dict[str, Any]]:
    async with pool.acquire() as conn:
        r = await conn.fetchrow("SELECT id, status, started_at, finished_at, note FROM ask_check_runs WHERE qset = 'recheck' AND started_by = $1 "
                                "AND status = 'done' ORDER BY id DESC LIMIT 1", STARTED_BY)
    return dict(r) if r else None


async def due(pool, now: Optional[datetime] = None) -> Tuple[bool, str]:
    now = now or datetime.now(timezone.utc)
    last = await last_job_run(pool)
    if not last:
        return True, "no finished run by this job yet"
    v = version()
    if (last.get("note") or "") != note_of(v):
        return True, f"the code changed since run {last['id']} (now {v})"
    done = last.get("finished_at") or last["started_at"]
    if done < now - timedelta(days=EVERY_DAYS):
        return True, f"run {last['id']} is more than {EVERY_DAYS} days old"
    return False, f"run {last['id']} of {done.date().isoformat()} is current (the same code, under {EVERY_DAYS} days old)"


async def has_work(store) -> bool:
    """The supervisor's probe: due, in the quiet hours, and no other Answer check asking."""
    ok, _ = await due(store.pool)
    return ok and quiet_hours() and not await irisjob.busy(store.pool)


async def run(settings, store, force: bool = False, now: Optional[datetime] = None) -> Dict[str, Any]:
    """One job run: the set when it is due (or `force`), else nothing. Returns what /api/mf/status and the job's log keep."""
    from .. import ai_modes
    from . import check, recheck867
    from .drill import engines_off
    from .variant import answer_v2_on
    pool = store.pool
    ok, why = await due(pool, now)
    if not ok and not force:
        return {"status": "ok", "ran": False, "reason": why}
    if await irisjob.busy(pool):
        return {"status": "ok", "ran": False, "reason": "another Answer check is running; the set runs on the next try"}
    ctx = await irisjob.admin_ctx(pool)
    if ctx is None:
        return {"status": "failed", "ran": False, "reason": "no active administrator account to ask as"}
    own = engines_off(settings)             # no outside key, ever: every engine's key empty in this process's app
    ai_modes.install()
    saved = dict(ai_modes._state)
    ai_modes.force_local()                  # and the network guard refusing any AI host
    style = "v2" if await answer_v2_on(pool) else "v1"
    rows = recheck867.rows()
    v = version()
    async with pool.acquire() as conn:
        run_id = await conn.fetchval("INSERT INTO ask_check_runs (style, started_by, questions, engine, model, qset, note) "
                                     "VALUES ($1, $2, $3, $4, '', 'recheck', $5) RETURNING id", style, STARTED_BY, len(rows), OWN_ENGINE, note_of(v))
    log.info("%s: run %s, %s questions, own path, %s (%s)", JOB, run_id, len(rows), style, why if not force else "asked for")
    try:
        app = irisjob.private_app(own, store, ctx)
        await check.run(app, run_id, style, (JOB, ""), ctx.csrf, own.public_site_url, irisjob._host(own), None, "claude", "recheck", cards=True)
    finally:
        ai_modes._state.update(saved)
        from . import memory
        await memory.drain()
    async with pool.acquire() as conn:
        st = await conn.fetchval("SELECT status FROM ask_check_runs WHERE id = $1", run_id)
        answers = [dict(a) for a in await conn.fetch("SELECT qid, question, checks FROM ask_check_answers WHERE run_id = $1 ORDER BY at", run_id)]
    import json
    for a in answers:
        a["checks"] = json.loads(a["checks"]) if isinstance(a["checks"], str) else (a["checks"] or {})
    b = recheck867.breakdown(answers)
    return {"status": "ok" if st == "done" else "failed", "ran": True, "run": run_id, "engine": OWN_ENGINE, "version": v, "runStatus": st,
            "reason": why if not force else "asked for", "asked": b["asked"], "pass": b["pass"], "fail": b["fail"], "unmeasured": b["unmeasured"],
            "failedChecks": sorted({f["check"] for f in b["fails"]})}
