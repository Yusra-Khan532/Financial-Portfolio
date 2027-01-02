"""/api/me/portfolio-summary: the AI portfolio summary (SWOT) of the member's OWN holdings (task #551).

    GET   ""           ?kind=mf|eq|combined|etf&horizon=<years>&risk=low|medium|high
                       the summary: headline, snapshot, S/W/O/T points (each with "How we got this"), worth reviewing first, data notes, checks not
                       run, data dates and the disclaimer; `tabs` says which views the member has (Overall only when they hold both);
                       kind=etf (task #929) is the ETF portfolio page's own card and is not one of the `tabs`
    POST  "/feedback"  thumbs up / down or "Report a mistake" on one point, logged with that point's input metrics

Plan rules (the portfolio pages' own): the fund summary is for members with the mutual fund area (Mutual Fund + ETF, combined, Gold, Platinum), the
ETF summary for the same area, the
stock summary for the equity area (Equity Portfolio, combined, Gold, Platinum), the Overall view for both. A locked FinLit score is never read: the
Mutual Fund Score is open to every fund-area member; Prism (the stock score) is not used at all. Every read filters on the signed-in member's id;
there is no way to ask for another member's holdings.

Every figure is computed by swot/metrics.py and every point fired by swot/engine.py from swot_rules.json. The model (the FinLit AI engine and key the
site already uses: ask.api.client_for, ask.engine.claude_model_now) only rewords those points, in the background, through the guardrail of
swot/writer.py; until it has, and whenever it cannot, the rules' own sentences are shown. Cached per member and holdings fingerprint (holdings, the NAV
day, the date), so a change of holdings or a new day's NAVs and prices gives a fresh summary.

Information only, not investment advice.
"""

from __future__ import annotations

from ..ai_modes import feature as _ai_feature   # task #794 (F2)

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Literal, Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from ..auth.entitlements import in_area
from ..auth.routes import Ctx, fail, limit, secure_ctx
from ..background import spawn
from . import data, engine, etf, summary, writer

log = logging.getLogger("finlit.swot")
router = APIRouter(prefix="/api/me/portfolio-summary")
NO_STORE = {"Cache-Control": "private, no-store", "Vary": "Cookie"}
TTL = 26 * 3600
MODEL_TOKENS = 1600
DAILY_MODEL_WRITES = 12          # per member: the model rewords at most this many summaries a day; after that the rules' sentences stay
PLAN_WHY = {
    "mf": ("The mutual fund summary is part of the Mutual Fund + ETF, combined, Gold and Platinum plans.", "mfetf"),
    "etf": ("The ETF summary is part of the Mutual Fund + ETF, combined, Gold and Platinum plans.", "mfetf"),
    "eq": ("The stock summary is part of the Equity Portfolio, combined, Gold and Platinum plans.", "equity"),
    "combined": ("The overall summary of funds and stocks together is part of the combined, Gold and Platinum plans.", "combined"),
}


def allowed(ctx: Ctx, kind: str) -> bool:
    if kind in ("mf", "etf"):
        return in_area(ctx, "mf")
    if kind == "eq":
        return in_area(ctx, "eq")
    return in_area(ctx, "mf") and in_area(ctx, "eq")


def goal_of(horizon: Optional[int], risk: Optional[str]) -> Dict[str, Any]:
    return {"years": horizon, "risk": risk}


def cache_key(user_id: str, kind: str, goal: Dict[str, Any], fp: str) -> str:
    cfg = engine.load_rules()
    return f"swot:{summary.VERSION}:{cfg['version']}:{user_id}:{kind}:{goal.get('years')}:{goal.get('risk')}:{fp}"


async def _read(redis, key: str) -> Optional[Dict[str, Any]]:
    try:
        raw = await redis.get(key)
    except Exception:
        return None
    return json.loads(raw) if raw else None


async def _write(redis, key: str, value: Dict[str, Any]) -> None:
    try:
        await redis.set(key, json.dumps(value, default=str), ex=TTL)
    except Exception as e:
        log.warning("swot: cache write failed: %s", type(e).__name__)


async def tabs_for(app, ctx: Ctx) -> Dict[str, Any]:
    """Which views the member has: the fund and stock views their plan allows, and Overall only when they hold both."""
    n = await data.counts(app, ctx.user_id)
    tabs = []
    if in_area(ctx, "mf") and in_area(ctx, "eq") and n["mf"] and n["eq"]:
        tabs.append("combined")
    if in_area(ctx, "mf"):
        tabs.append("mf")
    if in_area(ctx, "eq"):
        tabs.append("eq")
    return {"tabs": tabs, "counts": n}


async def model_call(app):
    """The FinLit AI model call (the site's own key and model), or None when the site has no model key."""
    st = app.state.settings
    if not getattr(st, "anthropic_api_key", None):
        return None
    # 23 Dec 2026 (memory headroom, task #912): the switch first. With outside AI off (the default since 22 Dec, migration 334) or this feature in
    # local mode, the call would only be refused at the network (ai_modes), and the summary keeps the rules' sentences either way (writer.reword
    # returns the same result for no call and for a refused one). Building the client loaded the Anthropic SDK and FinLit AI's modules into the
    # website for nothing (about 49 MB, named by webmem heavyBy: GET /api/me/portfolio-summary, 23 Dec 03:35 UTC).
    from .. import ai_modes
    if not ai_modes.outside("swot_wording"):
        return None
    from ..ask.api import client_for
    from ..ask.engine import claude_model
    from ..ask.engine import setting as engine_setting
    try:
        model = claude_model(st, await engine_setting(app.state.store.pool))
    except Exception:
        model = st.ask_model

    async def call(system: str, user: str) -> str:
        msg = await client_for(st.anthropic_api_key).messages.create(
            model=model, max_tokens=MODEL_TOKENS, system=system, output_config={"effort": "medium"},
            messages=[{"role": "user", "content": user}])
        from ..ai import costlog   # 12 Dec 2026: what the wording cost, from the tokens the reply reports (it was not kept anywhere)
        await costlog.log_call("portfolio-summary", "claude", model, costlog.anthropic_usage(msg), getattr(getattr(app.state, "store", None), "pool", None))
        return "".join(getattr(b, "text", "") for b in msg.content)
    call.model = model          # type: ignore[attr-defined]   # named in the summary, so the page says which model wrote it
    return call


@_ai_feature("swot_wording")   # task #794 (F2): its outside AI calls follow this feature's mode
async def _reword(app, key: str, kind: str, shown: Dict[str, Any], hidden: Dict[str, Any], goal: Dict[str, Any]) -> None:
    """Background: the model words the points; the checked sentences replace the rules' ones in the cached summary."""
    try:
        call = await model_call(app)
        worded = await writer.reword(call, kind, hidden["summary"], hidden["metrics"], hidden["holdings"], goal)
        out = writer.apply(shown, worded)
        out["wording"] = worded["wording"]
        if worded["wording"] == "model":
            out["model"] = getattr(call, "model", None)
        out["rejected"] = len(worded.get("rejected") or [])
    except Exception as e:
        log.warning("swot: wording failed: %s", type(e).__name__)
        out = {**shown, "wording": "rules"}
    await _write(app.state.store.redis, key, out)


async def summary_for(app, user_id: str, kind: str, goal: Dict[str, Any], model: bool = True) -> Dict[str, Any]:
    """The member's summary of one kind: from the cache when the holdings fingerprint matches, else computed (and the model's wording started)."""
    redis = app.state.store.redis
    fp = await etf.fingerprint(app, user_id) if kind == "etf" else await data.fingerprint(app, user_id)
    key = cache_key(user_id, kind, goal, fp)
    hit = await _read(redis, key)
    if hit is not None:
        return hit
    mf_in = await data.mf_inputs(app, user_id, goal) if kind in ("mf", "combined") else None
    eq_in = await data.eq_inputs(app, user_id, goal) if kind in ("eq", "combined") else None
    etf_in = await etf.etf_inputs(app, user_id, goal) if kind == "etf" else None
    s = summary.build(kind, mf_in=mf_in, eq_in=eq_in, goal=goal, etf_in=etf_in)
    hidden = s.pop("_model", None)
    s["id"] = fp
    s["updatedAt"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if hidden and model and s["status"] != "empty" and await _budget(app, user_id):
        s["wording"] = "pending"
        await _write(redis, key, s)
        spawn(_reword(app, key, kind, dict(s), hidden, goal))
    else:
        await _write(redis, key, s)
    return s


async def _budget(app, user_id: str) -> bool:
    if not getattr(app.state.settings, "anthropic_api_key", None):
        return False
    redis = app.state.store.redis
    k = f"swot:budget:{user_id}:{data.today().isoformat()}"
    try:
        n = await redis.incr(k)
        if n == 1:
            await redis.expire(k, 26 * 3600)
        return n <= DAILY_MODEL_WRITES
    except Exception:
        return False


@router.get("")
async def get_summary(request: Request, ctx: Ctx = Depends(secure_ctx), kind: Literal["mf", "eq", "combined", "etf"] = Query("mf"),
                      horizon: Optional[int] = Query(None, ge=0, le=40), risk: Optional[Literal["low", "medium", "high"]] = Query(None)):
    if not allowed(ctx, kind):
        why, plan = PLAN_WHY[kind]
        raise fail(403, "plan_required", why, plan=plan)
    await limit(request, "swot:get", ctx.user_id, 40, 60, fail_open=True)
    goal = goal_of(horizon, risk)
    s = await summary_for(request.app, ctx.user_id, kind, goal)
    s = {**s, **await tabs_for(request.app, ctx)}
    return JSONResponse(s, headers=NO_STORE)


class FeedbackIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["mf", "eq", "combined", "etf"]
    id: str = Field(min_length=4, max_length=40, pattern=r"^[0-9a-f]+$")       # the summary's id (its holdings fingerprint)
    pointId: str = Field(min_length=3, max_length=60, pattern=r"^[a-z]+\.[A-Z]\.[a-z_.0-9]+$")
    vote: Literal["up", "down", "report"]
    note: Optional[str] = Field(default=None, max_length=500)
    horizon: Optional[int] = Field(default=None, ge=0, le=40)
    risk: Optional[Literal["low", "medium", "high"]] = None


@router.post("/feedback")
async def feedback(request: Request, body: FeedbackIn, ctx: Ctx = Depends(secure_ctx)):
    if not allowed(ctx, body.kind):
        why, plan = PLAN_WHY[body.kind]
        raise fail(403, "plan_required", why, plan=plan)
    await limit(request, "swot:fb", ctx.user_id, 30, 60)
    goal = goal_of(body.horizon, body.risk)
    s = await _read(request.app.state.store.redis, cache_key(ctx.user_id, body.kind, goal, body.id))
    if s is None:
        raise fail(409, "summary_changed", "This summary has been refreshed. Reload it and try again.")
    point = next((p for q in "SWOT" for p in s["points"][q] if p["id"] == body.pointId), None)
    if point is None:
        raise fail(404, "not_found", "No such point in your summary.")
    m = (s.get("metrics") or {}).get(point.get("metric")) or {}
    keep = {k: point.get(k) for k in ("text", "holding", "metric", "valueText", "yard", "share", "severity", "source", "asOf", "how")}
    async with request.app.state.store.pool.acquire() as conn:
        if body.vote == "report":
            await conn.execute("INSERT INTO swot_feedback (user_id, kind, point_id, vote, note, point, metrics, rules_version) VALUES ($1, $2, $3, 'report', $4, $5::jsonb, $6::jsonb, $7)",
                               ctx.user_id, body.kind, body.pointId, (body.note or "").strip() or None, json.dumps(keep, default=str), json.dumps(m, default=str), s.get("rulesVersion"))
        else:
            await conn.execute(
                "INSERT INTO swot_feedback (user_id, kind, point_id, vote, point, metrics, rules_version) VALUES ($1, $2, $3, $4, $5::jsonb, $6::jsonb, $7) "
                "ON CONFLICT (user_id, kind, point_id, summary_day) WHERE vote <> 'report' DO UPDATE SET vote = EXCLUDED.vote, point = EXCLUDED.point, "
                "metrics = EXCLUDED.metrics, created_at = now()",
                ctx.user_id, body.kind, body.pointId, body.vote, json.dumps(keep, default=str), json.dumps(m, default=str), s.get("rulesVersion"))
    return JSONResponse({"status": "saved"}, headers=NO_STORE)
