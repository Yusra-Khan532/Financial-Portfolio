"""Task #566: the head-to-head set re-run by the server itself (job `ai-h2h-check`), so the re-run never waits for an administrator's click.

The Answer check's head-to-head set (ask/iris_h2h.json, ask/irischeck.py) was a Console button: an administrator signed in with an authenticator code
presses it and the server asks every prompt as that administrator. The re-run after each round of fixes waited on that press. This job does the
same run on its own:

  * when it is due: the set changed since the job's last finished run (its hash is kept in the run's note), or that run is 7 days old, or there is
    none; otherwise it ends at once ("current");
  * how: exactly the Console's path. It builds the site's own app in this process (never reachable from outside) and asks each prompt through the
    real POST /api/ask with `check` on (no allowance used, nothing cached, nothing kept in the question memory), as the first administrator account,
    in the answer style and engine members get today; then the same scoring (bankcheck + irischeck). Only the sign-in step is skipped: inside this
    private app the request is that administrator's, as the Console run's is;
  * where it shows: Console > FinLit AI > Answer check (the run, its answers and notes, started by "ai-h2h-check job"), and GET
    /api/jobs/ai-h2h-check: each prompt's verdict and score next to FinLit's 6 Dec grade, and the totals. Never an answer's text, never who
    started a Console run.
"""
from __future__ import annotations

from ..ai_modes import feature as _ai_feature   # task #794 (F2)

import asyncio
import hashlib
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import Request

from . import irischeck

log = logging.getLogger("finlit.ask.irisjob")

JOB = "ai-h2h-check"
STARTED_BY = "ai-h2h-check job"
EVERY_DAYS = 7


def set_hash() -> str:
    """The set's fingerprint: a new or changed prompt, check or rule makes the job due at once."""
    return hashlib.sha256(irischeck._FILE.read_bytes()).hexdigest()[:12]


def note_of(h: str) -> str:
    return f"set {h}"


async def last_job_run(pool) -> Optional[Dict[str, Any]]:
    async with pool.acquire() as conn:
        r = await conn.fetchrow("SELECT id, status, started_at, finished_at, note FROM ask_check_runs WHERE qset = 'iris' AND started_by = $1 "
                                "AND status = 'done' ORDER BY id DESC LIMIT 1", STARTED_BY)
    return dict(r) if r else None


async def due(pool, now: Optional[datetime] = None) -> Tuple[bool, str]:
    now = now or datetime.now(timezone.utc)
    last = await last_job_run(pool)
    if not last:
        return True, "no finished run by this job yet"
    if (last.get("note") or "") != note_of(set_hash()):
        return True, "the set changed since run %s" % last["id"]
    done = last.get("finished_at") or last["started_at"]
    if done < now - timedelta(days=EVERY_DAYS):
        return True, "run %s is more than %s days old" % (last["id"], EVERY_DAYS)
    return False, "run %s of %s is current (the set is unchanged and it is under %s days old)" % (last["id"], done.date().isoformat(), EVERY_DAYS)


# A live Answer check writes an answer at least every QUESTION_SECONDS + GAP_SECONDS (about 90 s). A run marked running with nothing new for this long was
# cut short (a deploy restarts the web process and ends a Console run where it stood; 11 Dec 2026: such a row kept this job from asking at all)
LIVE_MIN = 10


async def busy(pool) -> bool:
    """True while another Answer check is really asking: marked running, started in the last 2 hours, with an answer or its start in the last
    LIVE_MIN minutes."""
    async with pool.acquire() as conn:
        return bool(await conn.fetchval(
            "SELECT count(*) FROM ask_check_runs r WHERE r.status = 'running' AND r.started_at > now() - interval '2 hours' "
            "AND GREATEST(r.started_at, COALESCE((SELECT max(a.at) FROM ask_check_answers a WHERE a.run_id = r.id), r.started_at)) "
            "> now() - make_interval(mins => $1)", LIVE_MIN))


async def has_work(store) -> bool:
    """The supervisor's probe: the set is due and nothing else is asking. The job then starts within the probe's gap, at any hour, so a changed set
    is asked again the same day (the clock alone gave it one try a night, and a try that found the Console busy counted as that night's run)."""
    ok, _ = await due(store.pool)
    # B8 (task #799): the set is 100 prompts (about an hour of answers through the site's own question path), so a run starts only in the quiet
    # hours, 21:30 to 08:30 IST (the 2 GB rule: nothing heavy in market hours); a changed set waits for the evening, not for a week
    return ok and quiet_hours() and not await busy(store.pool)


def quiet_hours(now: Optional[datetime] = None) -> bool:
    from .service import IST
    t = (now or datetime.now(timezone.utc)).astimezone(IST)
    m = t.hour * 60 + t.minute
    return m >= 21 * 60 + 30 or m < 8 * 60 + 30


async def admin_ctx(pool):
    """The first administrator account, as the request's member (the Console's run is an administrator's too). None when there is none."""
    from ..auth.service import Ctx
    async with pool.acquire() as conn:
        r = await conn.fetchrow("SELECT id, email, name, plan FROM users WHERE role = 'admin' AND status = 'active' ORDER BY created_at, id LIMIT 1")
    if not r:
        return None
    return Ctx(user_id=str(r["id"]), session_id=None, email=r["email"], name=r["name"], role="admin", plan="gold", plan_key=r["plan"] or "gold",
               verified=True, mfa_ok=True, totp=True, csrf="ai-h2h-check")


class _AsMember:
    """Every request into the private app carries the check's member as request.state.ctx, the place auth.service.current() reads first (task
    #873, OWN-AI's finding on dev, 23 Dec 2026). The dependency overrides below answer the routes that ask for secure_ctx or user_ctx; FinLit
    Learn's routes (/api/learn/doc, /pieces, /ai) call current(request), which knew only the session cookie the private app never has, so a
    Gold check read Learn as a signed-out visitor (free sections only). A plain ASGI wrapper: the streamed answer passes through untouched.
    Each request gets its own state dict, so nothing is shared between requests or checks."""

    def __init__(self, app: Any, ctx: Any) -> None:
        self.app, self.ctx = app, ctx

    async def __call__(self, scope: Dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") in ("http", "websocket"):
            scope = dict(scope, state={**(scope.get("state") or {}), "ctx": self.ctx})
        await self.app(scope, receive, send)


def private_app(settings, store, ctx):
    """The site's own app in this process, with its state set as the web process sets it (store, settings, limiter) but none of its warm-ups, and the
    sign-in step answered with `ctx`, for every route (the dependency overrides) and for every read of the member (`_AsMember`: FinLit Learn's
    routes read it with current()). Nothing outside this process can reach it."""
    from .. import dataplatform
    from ..api import create_app
    from ..auth import routes as auth_routes
    from ..auth.mailer import ConsoleMailer
    from ..security import RateLimiter
    app = create_app(settings, store=store)
    app.state.store, app.state.settings = store, settings
    app.state.limiter = RateLimiter(store.redis)
    app.state.mailer = ConsoleMailer(store.pool)
    dataplatform.set_pool(store.pool)

    async def as_admin() -> Any:
        return ctx
    app.dependency_overrides[auth_routes.secure_ctx] = as_admin
    app.dependency_overrides[auth_routes.user_ctx] = as_admin
    app.add_middleware(_AsMember, ctx=ctx)
    return app


async def _progress(pool, run_id: int, total: int, every_s: float = 180.0) -> None:
    """A line every few minutes while the prompts are asked (each takes a minute or two): the job's log moves, so the supervisor never takes a
    long run for a hung one."""
    while True:
        await asyncio.sleep(every_s)
        try:
            async with pool.acquire() as conn:
                n = await conn.fetchval("SELECT done FROM ask_check_runs WHERE id = $1", run_id)
            print(f"{JOB}: run {run_id}, {n or 0} of {total} prompts asked", flush=True)
        except Exception as e:          # a progress line is never worth failing the run for
            print(f"{JOB}: run {run_id} still running ({type(e).__name__})", flush=True)


def _host(settings) -> str:
    hosts = [h for h in (settings.allowed_hosts or []) if h and h != "*" and not h.startswith("*")]
    return hosts[0] if hosts else "localhost"


OWN_ENGINE = "finlit-own"      # a run asked on FinLit's own path (no model): kept apart from a model's run
RESUME_HOURS = 24              # a job run cut short within this long continues where it stopped
# 22 Dec 2026 (for #899): a prompt NOT MEASURED (check.unmeasured: the call timed out or the server was busy; run 6 of 22 Dec ran while the host
# swapped) is asked again at the end of the run, only those, after the memory settles: a pause, then until the container has REASK_FREE_MB free
# (at most REASK_WAIT_MAX_S), at most REASK_PASSES times. One still not measured stays "unmeasured" (counted apart, never a fail) and a run cut
# short asks it again with the prompts it had not asked.
REASK_PASSES = 2
REASK_PAUSE_S = 120.0
REASK_FREE_MB = 300
REASK_WAIT_MAX_S = 600.0
REASK_POLL_S = 15.0


async def resumable(pool, note: str) -> Optional[Dict[str, Any]]:
    """The newest job run of this set that was cut short (still marked running with nothing new for LIVE_MIN minutes, or failed) within
    RESUME_HOURS, with prompts left, and the prompts it already kept; None when there is none."""
    async with pool.acquire() as conn:
        r = await conn.fetchrow(
            "SELECT r.id, r.engine, r.questions FROM ask_check_runs r WHERE r.qset = 'iris' AND r.started_by = $1 AND r.note = $2 "
            "AND r.status IN ('running', 'failed') AND r.started_at > now() - make_interval(hours => $3) "
            "AND GREATEST(r.started_at, COALESCE((SELECT max(a.at) FROM ask_check_answers a WHERE a.run_id = r.id), r.started_at)) "
            "< now() - make_interval(mins => $4) ORDER BY r.id DESC LIMIT 1", STARTED_BY, note, RESUME_HOURS, LIVE_MIN)
        if not r:
            return None
        kept = [x["qid"] for x in await conn.fetch("SELECT qid FROM ask_check_answers WHERE run_id = $1 "      # one not measured is asked again
                                                   "AND coalesce(checks->>'verdict', '') <> 'unmeasured'", r["id"])]
    return {"id": r["id"], "engine": r["engine"], "kept": kept}


async def unmeasured_qids(pool, run_id: int) -> List[str]:
    """The prompts of a run kept as not measured (check.unmeasured), in the order they were asked."""
    async with pool.acquire() as conn:
        return [r["qid"] for r in await conn.fetch("SELECT qid FROM ask_check_answers WHERE run_id = $1 AND checks->>'verdict' = 'unmeasured' "
                                                    "ORDER BY at", run_id)]


async def stopped(pool, run_id: int) -> bool:
    async with pool.acquire() as conn:
        return await conn.fetchval("SELECT status FROM ask_check_runs WHERE id = $1", run_id) == "stopped"


def free_mb() -> int:
    from ..jobs.resources import free_memory_mb
    return int(free_memory_mb()[0])


async def settle() -> None:
    """Before asking again: REASK_PAUSE_S, then until the container has REASK_FREE_MB free, at most REASK_WAIT_MAX_S more (then it asks anyway;
    an answer that times out again stays not measured, never a fail)."""
    await asyncio.sleep(REASK_PAUSE_S)
    waited = 0.0
    while waited < REASK_WAIT_MAX_S:
        try:
            if free_mb() >= REASK_FREE_MB:
                return
        except Exception:   # nosec B110 - the reading failed: ask anyway after the pause (bounded, the answer can only be unmeasured again)
            return
        await asyncio.sleep(REASK_POLL_S)
        waited += REASK_POLL_S


@_ai_feature("h2h")   # task #794 (F2): its outside AI calls follow this feature's mode
async def run(settings, store, force: bool = False, now: Optional[datetime] = None, own_fallback: bool = False) -> Dict[str, Any]:
    """One job run: the set when it is due (or `force`), else nothing. Returns what /api/mf/status and the job's log keep.
    `own_fallback` (the job's --own-when-no-key; the no-key launch, 22 Dec 2026): with no model key, or outside AI off for the head-to-head, the
    set is asked on FinLit's own path (every outside engine off, as the nightly drill; graded by code) instead of skipped. A job run cut short
    (a deploy moving the jobs container) continues with the prompts it had not asked."""
    from . import check
    from . import engine as engines
    from .variant import answer_v2_on
    pool = store.pool
    ok, why = await due(pool, now)
    if not ok and not force:
        return {"status": "ok", "ran": False, "reason": why}
    if await busy(pool):
        return {"status": "ok", "ran": False, "reason": "another Answer check is running; the set runs on the next try"}
    ctx = await admin_ctx(pool)
    if ctx is None:
        return {"status": "failed", "ran": False, "reason": "no active administrator account to ask as"}
    keys = engines.keys(settings)
    eng = "claude" if keys.get("claude") else "openai" if keys.get("openai") else None
    # Task #794 (F2, NO-API.md row 15): no model key, or outside AI switched off for the head-to-head, is not a failure (jobs never fail for a
    # switch): the run is skipped with its reason, and stays due, so it runs on the first night a key and the mode allow it
    from .. import ai_modes
    own = False
    if not eng:
        if not own_fallback:
            return {"status": "skipped", "ran": False, "reason": "FinLit AI has no Claude or ChatGPT key on this server; the set waits for one"}
        own = True
    else:
        await ai_modes.load(pool)
        if not ai_modes.outside("h2h"):
            if not own_fallback:
                return {"status": "skipped", "ran": False, "reason": f"outside AI is {ai_modes.mode_of('h2h')} for the head-to-head (Console > AI modes); "
                                                                   "the no-model answers are drilled nightly by ai-never-dead-end"}
            own = True
    saved_modes = None
    if own:      # FinLit's own path: every outside engine's key empty in this process's app, and the network guard refusing any AI host
        from .drill import engines_off
        settings = engines_off(settings)
        ai_modes.install()
        saved_modes = dict(ai_modes._state)
        ai_modes.force_local()
        eng, model = OWN_ENGINE, ""
    else:
        model = engines.model_of(eng, settings, await engines.setting(pool))
    style = "v2" if await answer_v2_on(pool) else "v1"
    rows = irischeck.rows()
    note = note_of(set_hash())
    back = await resumable(pool, note)
    only: Optional[List[str]] = None
    if back is not None and back["engine"] == eng:        # cut short (a deploy, a kill): the same run, the prompts it had not asked
        run_id = back["id"]
        only = [r["id"] for r in rows if r["id"] not in set(back["kept"])]
        async with pool.acquire() as conn:
            await conn.execute("UPDATE ask_check_runs SET status = 'running', finished_at = NULL WHERE id = $1", run_id)
    else:
        async with pool.acquire() as conn:
            run_id = await conn.fetchval("INSERT INTO ask_check_runs (style, started_by, questions, engine, model, qset, note) "
                                         "VALUES ($1, $2, $3, $4, $5, 'iris', $6) RETURNING id", style, STARTED_BY, len(rows), eng, model, note)
    app = private_app(settings, store, ctx)
    log.info("%s: run %s, %s prompts%s, %s %s (%s)", JOB, run_id, len(only) if only is not None else len(rows), " left" if only is not None else "",
             eng, style, why if not force else "asked for")
    beat = asyncio.create_task(_progress(pool, run_id, len(rows)))
    reasked: List[str] = []
    try:
        if only != []:
            await check.run(app, run_id, style, ("ai-h2h-check", ""), ctx.csrf, settings.public_site_url, _host(settings), only,
                            "claude" if own else eng, "iris", cards=own)     # 22 Dec 2026: own path = what a member gets, card first
        for _ in range(REASK_PASSES):                     # #899: the prompts not measured, asked again once the memory settles
            left = await unmeasured_qids(pool, run_id)
            if not left or await stopped(pool, run_id):
                break
            await settle()
            reasked += [q for q in left if q not in reasked]
            log.info("%s: run %s, asking again %s prompt(s) not measured (%s)", JOB, run_id, len(left), ", ".join(left[:10]))
            await check.run(app, run_id, style, ("ai-h2h-check", ""), ctx.csrf, settings.public_site_url, _host(settings), left,
                            "claude" if own else eng, "iris", cards=own)
    finally:
        beat.cancel()
        if saved_modes is not None:
            ai_modes._state.update(saved_modes)
    async with pool.acquire() as conn:
        if only is not None or reasked:      # a resumed run, or one with prompts asked again: its score over every answer kept, not one pass's
            await conn.execute("UPDATE ask_check_runs SET status = CASE WHEN status = 'stopped' THEN 'stopped' ELSE 'done' END, finished_at = now(), "
                               "score = (SELECT round(avg(score)::numeric, 1) FROM ask_check_answers WHERE run_id = $1) WHERE id = $1", run_id)
        st = await conn.fetchval("SELECT status FROM ask_check_runs WHERE id = $1", run_id)
    body = await public(pool)
    still = await unmeasured_qids(pool, run_id)
    return {"status": "ok" if st == "done" else "failed", "ran": True, "run": run_id, "engine": eng, "reason": why if not force else "asked for",
            "runStatus": st, **({"resumed": len(only)} if only is not None else {}),
            **({"askedAgain": len(reasked)} if reasked else {}), **({"unmeasured": len(still)} if still else {}),
            "now": (body.get("totals") or {}).get("now"), "baselineSame": (body.get("totals") or {}).get("baselineSame")}


async def public(pool) -> Dict[str, Any]:
    """GET /api/jobs/ai-h2h-check: the newest finished head-to-head run (the job's or a Console run), prompt by prompt; never an answer's text or who
    pressed the button."""
    async with pool.acquire() as conn:
        r = await conn.fetchrow("SELECT id, style, engine, model, started_by, started_at, finished_at, questions, done, score, status FROM ask_check_runs "
                                "WHERE qset = 'iris' AND status IN ('done', 'stopped') AND done > 0 ORDER BY id DESC LIMIT 1")
        answers: List[Dict[str, Any]] = []
        prior: Optional[List[Dict[str, Any]]] = None
        prior_id: Optional[int] = None
        if r:
            answers = [dict(a) for a in await conn.fetch("SELECT qid, question, answer, score, checks, error FROM ask_check_answers WHERE run_id = $1 "
                                                          "ORDER BY at", r["id"])]
            if r["engine"] == OWN_ENGINE:     # task #873: an own-path run is compared with the earlier own-path run of the set, never a model's
                prior_id = await conn.fetchval("SELECT id FROM ask_check_runs WHERE qset = 'iris' AND engine = $1 AND status IN ('done', 'stopped') "
                                               "AND done > 0 AND id < $2 ORDER BY id DESC LIMIT 1", OWN_ENGINE, r["id"])
                if prior_id is not None:
                    prior = [dict(a) for a in await conn.fetch("SELECT qid, question, answer, score, checks, error FROM ask_check_answers "
                                                                "WHERE run_id = $1", prior_id)]
    ok, why = await due(pool)
    out: Dict[str, Any] = {"job": JOB, "task": "#566", "set": {"hash": set_hash(), "prompts": len(irischeck.rows()),
                                                                "inHeadToHead": irischeck.data()["baseline"]["prompts"]},
                           "due": ok, "dueReason": why, "everyDays": EVERY_DAYS, "runs": irischeck.data().get("runs") or []}
    if not r:
        out["run"] = None
        return out
    for a in answers + (prior or []):
        a["checks"] = json.loads(a["checks"]) if isinstance(a["checks"], str) else (a["checks"] or {})
    from .service import glossary_term_of
    if any(glossary_term_of(a["checks"]) for a in answers + (prior or [])):
        from . import companies
        await companies.ensure(pool)        # a regrade judges a Glossary definition with the company list loaded (B3's read of #2540)
    b = irischeck.breakdown(answers, engine=r["engine"], prior=prior, prior_run=prior_id)
    out["run"] = {"id": r["id"], "by": "job" if r["started_by"] == STARTED_BY else "Console", "style": r["style"], "engine": r["engine"],
                  "model": r["model"], "startedAt": r["started_at"], "finishedAt": r["finished_at"], "asked": r["done"], "of": r["questions"],
                  "score": r["score"], "status": r["status"]}
    out["prompts"] = [{k: p[k] for k in ("qid", "question", "group", "task", "wording", "baseline", "verdict", "score", "change", "notes", "card")}
                      for p in b["prompts"]]
    out["totals"] = {"now": b["now"], "baselineSame": b["baselineSame"], "better": b["better"], "worse": b["worse"], "groups": b["groups"],
                     "rule": {k: b["rule"][k] for k in ("pass", "partial")}, "bank": b["bank"], "m6": b["m6"], "m9": b["m9"], "gaps": b["gaps"], "cards": b["cards"],
                     "unmeasured": {k: b["unmeasured"][k] for k in ("now", "bank", "m6")},
                     "handRead": {k: b["handRead"][k] for k in ("size", "sample", "read", "agree", "rate", "local", "disagree")}, "comparison": b["comparison"]}
    return out


# ------------------------------------------------------------------------------------------------ GET /api/jobs/ai-h2h-check (public verdicts)
def _router() -> Any:
    from fastapi import APIRouter
    from fastapi.responses import Response

    from ..auth.routes import NO_STORE
    r = APIRouter(prefix="/api")

    @r.get("/jobs/" + JOB)
    async def public_status(request: Request) -> Response:
        try:
            body = await public(request.app.state.store.pool)
        except Exception as e:          # a database fault: said plainly, never a 500 page
            log.warning("%s status not read: %s", JOB, type(e).__name__)
            body = {"job": JOB, "error": f"the head-to-head status could not be read just now ({type(e).__name__})"}
        return Response(content=json.dumps(body, default=str), media_type="application/json", headers=NO_STORE)

    return r


router = _router()
