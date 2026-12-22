"""What each background AI feature costs (12 Dec 2026): one row of ai_cost_log per paid model call that is not a FinLit AI answer.

Every provider sends back, with its reply, how many tokens the call used (Perplexity also sends the price). FinLit AI's answers already keep that
in ask_cost_log; the concall AI summary, the portfolio AI summary and the document search threw it away, so their cost could not be reported.
They now call `log()` with the reply's usage. The dollars are the provider's own figure when it gives one (`exact`), otherwise the tokens times
the price list FinLit AI uses (ask/engine.py), plus EMBED_PRICES for the embedding model.

`log()` never raises and never slows the feature down: a row that cannot be written is a warning in the log, nothing more.
Read: GET /api/admin/ai-costs (administrators): by day, feature and model, and per feature over the period.
"""
from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query, Request, Response

log = logging.getLogger("finlit.ai.costlog")

# The features that write here, and how the Console names them
FEATURES: Dict[str, str] = {
    "concall-summary": "Concall AI summary",
    "portfolio-summary": "Portfolio AI summary",
    "doc-embed": "Document search: documents embedded",
    "doc-query": "Document search: questions embedded",
    "doc-search-test": "Document search: weekly test questions",
    "mf-swot": "Mutual fund page: AI summary (SWOT)",
    # task #780 (plan F0): every other outside call, measured through ai/ledger.py
    "doc-articles": "Filing articles",
    "doc-kpis": "KPIs read from filings",
    "answer-check": "FinLit AI: answer check",
    "bank-check": "FinLit AI: bank figures check",
    "fact-check": "FinLit AI: fact check",
    "rerank": "Document search: re-ranker",
    "earnings-call": "Earnings calls (Gemini)",
    "company-brief": "Company briefs (Gemini)",
    "router": "AI router (Global Desk tasks)",
}
# $ per million input tokens for embedding models (the chat price lists are in ask/engine.py): Perplexity's published price
EMBED_PRICES: Dict[str, float] = {"pplx-embed-v2-context-0.6b": 0.02}


def anthropic_usage(msg: Any) -> Dict[str, int]:
    """The token counts of an Anthropic reply (msg.usage). Pure: tested."""
    u = getattr(msg, "usage", None)
    if u is None:
        return {}
    return {"input": int(getattr(u, "input_tokens", 0) or 0), "output": int(getattr(u, "output_tokens", 0) or 0),
            "cache_read": int(getattr(u, "cache_read_input_tokens", 0) or 0), "cache_write": int(getattr(u, "cache_creation_input_tokens", 0) or 0)}


def perplexity_usage(body: Any) -> Dict[str, int]:
    """The token counts of a Perplexity reply's `usage`, and its own price (usage.cost.total_cost, in dollars) when given. Pure: tested."""
    u = (body or {}).get("usage") if isinstance(body, dict) else None
    if not isinstance(u, dict):
        return {}
    out = {"input": int(u.get("prompt_tokens") or u.get("total_tokens") or 0), "output": int(u.get("completion_tokens") or 0)}
    c = u.get("cost")
    total = c.get("total_cost") if isinstance(c, dict) else c if isinstance(c, (int, float)) else None
    if isinstance(total, (int, float)) and total > 0:
        out["cost_micro"] = int(round(total * 1e6))
    return out


def price(model: str, usage: Dict[str, Any]) -> float:
    """US dollars for one call. Pure: tested."""
    from ..ask import engine
    if engine.exact(usage):
        return engine.cost(model, usage)
    if model in EMBED_PRICES:
        return round(int(usage.get("input", 0)) * EMBED_PRICES[model] / 1e6, 6)
    return engine.cost(model, usage)


def _pool(pool: Any) -> Any:
    if pool is not None:
        return pool
    from .. import dataplatform
    return dataplatform._POOL.get("pool")


async def log_call(feature: str, provider: str, model: str, usage: Dict[str, Any], pool: Any = None, seconds: Optional[float] = None) -> None:
    """One row of ai_cost_log. A reply without usage (a fault) is not written. Never raises."""
    try:
        if not usage or not (usage.get("input") or usage.get("output") or usage.get("cost_micro")):
            return
        p = _pool(pool)
        if p is None:
            return
        from ..ask import engine
        async with p.acquire() as conn:
            await conn.execute("INSERT INTO ai_cost_log (day, feature, provider, model, input, output, cache_read, cache_write, cost_usd, exact, seconds) "
                               "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)",
                               date.fromisoformat(engine.today_ist()), feature[:40], provider, (model or "")[:80], int(usage.get("input", 0)),
                               int(usage.get("output", 0)), int(usage.get("cache_read", 0)), int(usage.get("cache_write", 0)), price(model, usage),
                               engine.exact(usage), round(seconds, 2) if seconds is not None else None)
    except Exception:   # nosec B110 - the cost row must never break the feature
        log.warning("ai cost log: the row for %s could not be written", feature, exc_info=True)


async def costs(pool: Any, days: int) -> Dict[str, Any]:
    """What the background AI features cost over the last `days` days (India time)."""
    from ..ask import engine
    today = date.fromisoformat(engine.today_ist())
    since = today - timedelta(days=days - 1)
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT day, feature, provider, model, count(*) AS calls, sum(input) AS input, sum(output) AS output, "
                                "sum(cache_read) AS cache_read, sum(cache_write) AS cache_write, sum(cost_usd) AS cost, count(*) FILTER (WHERE exact) AS exact "
                                "FROM ai_cost_log WHERE day >= $1 GROUP BY day, feature, provider, model ORDER BY day DESC, feature, model", since)
    by_day = [{"day": r["day"].isoformat(), "feature": r["feature"], "label": FEATURES.get(r["feature"], r["feature"]), "provider": r["provider"],
               "model": r["model"], "calls": int(r["calls"]), "input": int(r["input"] or 0), "output": int(r["output"] or 0),
               "cacheRead": int(r["cache_read"] or 0), "cacheWrite": int(r["cache_write"] or 0), "cost": round(float(r["cost"] or 0), 6),
               "exactCalls": int(r["exact"])} for r in rows]
    per: Dict[str, Dict[str, Any]] = {}
    for x in by_day:
        f = per.setdefault(x["feature"], {"feature": x["feature"], "label": x["label"], "calls": 0, "cost": 0.0, "models": []})
        f["calls"] += x["calls"]
        f["cost"] = round(f["cost"] + x["cost"], 6)
        if x["model"] not in f["models"]:
            f["models"].append(x["model"])
    for f in per.values():
        f["perCall"] = round(f["cost"] / f["calls"], 6) if f["calls"] else None
    return {"since": since.isoformat(), "days": days, "features": sorted(per.values(), key=lambda f: -f["cost"]), "byDay": by_day,
            "total": round(sum(f["cost"] for f in per.values()), 6),
            "note": "FinLit AI's own answers are in /api/admin/ask-engine/costs (ask_cost_log); document articles keep theirs in their job's run record."}


def _router() -> APIRouter:
    from ..auth.routes import NO_STORE, Ctx, admin_ctx
    from .. import jsonx
    r = APIRouter(prefix="/api/admin/ai-costs")

    @r.get("")
    async def get_costs(request: Request, days: int = Query(30, ge=1, le=366), ctx: Ctx = Depends(admin_ctx)) -> Response:
        return Response(content=jsonx.dumps(await costs(request.app.state.store.pool, days)), media_type="application/json", headers=NO_STORE)

    @r.get("/by-feature")
    async def get_by_feature(request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
        """Task #780 (plan F0): outside AI by feature, today, 7 and 30 days, from the daily rollup (ai_cost_daily)."""
        from . import ledger
        try:
            body = await ledger.by_feature(request.app.state.store.pool)
        except Exception as e:      # before migration 284: said plainly
            body = {"features": [], "error": f"not read just now ({type(e).__name__})"}
        return Response(content=jsonx.dumps(body), media_type="application/json", headers=NO_STORE)

    @r.get("/pairs")
    async def get_pairs(request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
        """Task #782 (plan F1): the training pairs kept, per feature and verdict, their stored size and the last 14 days' growth."""
        from . import pairs
        try:
            body = await pairs.counts(request.app.state.store.pool)
        except Exception as e:      # before migration 285: said plainly
            body = {"features": [], "error": f"not read just now ({type(e).__name__})"}
        return Response(content=jsonx.dumps(body), media_type="application/json", headers=NO_STORE)

    @r.get("/models")
    async def get_models(request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
        """Task #848 (plan F7): FinLit's own trained models, each named by its SHA-256, with its eval and the features it may serve."""
        from . import own_model
        try:
            async with request.app.state.store.pool.acquire() as conn:
                body = {"models": await own_model.models(conn)}
        except Exception as e:      # before migration 320
            body = {"models": [], "error": f"not read just now ({type(e).__name__})"}
        return Response(content=jsonx.dumps(body), media_type="application/json", headers=NO_STORE)

    @r.get("/pairs/export")
    async def export_pairs(request: Request, feature: str = Query("", max_length=40), verdict: str = Query("", max_length=12),
                           since: Optional[date] = None, ctx: Ctx = Depends(admin_ctx)):
        """The pairs as JSON lines, streamed (for F7: FinLit's own models). Administrators only; public inputs only, no member data."""
        from fastapi.responses import StreamingResponse
        from . import pairs
        return StreamingResponse(pairs.export(request.app.state.store.pool, feature, verdict, since.isoformat() if since else None),
                                 media_type="application/x-ndjson", headers={**NO_STORE, "Content-Disposition": 'attachment; filename="finlit-training-pairs.jsonl"'})

    return r


router = _router()
