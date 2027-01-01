"""POST /api/outlook/{symbol}: the Gold-only profit and revenue forecasting. Reads the stored report sections and the screener table only (no provider calls). Information only, not investment advice."""

from __future__ import annotations

import hashlib
import json
from typing import Dict, Literal, Optional

from .. import jsonx
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel

from ..auth.entitlements import has, is_platinum, sees_all
from ..auth.routes import SYMBOL, Ctx, fail, secure_ctx
from ..screener.data import get_table
from .inputs import build_inputs
from .model import HISTORY_YEARS, WeightError, default_weights, forecast, hist_from_inputs, sector_inputs, validate_values, validate_weights
from .sector import peer_values

router = APIRouter(prefix="/api/outlook")
CACHE_SECONDS = 600
DISCLAIMER = "Estimates from the company's own history and its sector, not a prediction or advice."
# Task #660 (O8; the owner, 27 Dec 2026): members do not see how FinLit's model weighs its inputs. Everyone but an administrator gets the answer without
# these fields (what an input adds goes too: the weight can be worked out from it). The rate, the forecast and every input's figure are the same for all.
MEMBER_DISCLAIMER = "Estimates from the company's own history and its sector, not a prediction or advice. FinLit's own model combines them; its settings are starting values and have not yet been validated."
HIDDEN_TOP, HIDDEN_RATE, HIDDEN_ROW = ("weights", "defaultWeights"), ("weightLeftPct",), ("weightPct", "effectiveWeightPct", "contributionPts")
SECTIONS = ("summary", "financials", "ratios", "segments")


class OutlookIn(BaseModel):
    kind: Literal["profit", "revenue"]
    horizon: Literal["short", "mid", "long"] = "short"
    weights: Optional[Dict[str, float]] = None
    values: Optional[Dict[str, float]] = None      # "Set your own model" (task #146): the user's expected growth rate per input, combined by the model's weights
    normalise: bool = False
    statement: Literal["consolidated", "standalone"] = "consolidated"


async def gold_ctx(request: Request, ctx: Ctx = Depends(secure_ctx)) -> Ctx:
    if not is_platinum(ctx):            # task #410: a Platinum tool (goliveData: Platinum, or the forecast add-on); old Gold accounts are Platinum now
        raise fail(403, "plan_required", "The profit and revenue forecasting is part of the Platinum plan.", plan="platinum")
    return ctx


def build_response(kind: str, horizon: str, weights: Dict[str, float], custom: bool, sections: Dict[str, dict], symbol: str, statement: str, table=None,
                   values: Optional[Dict[str, float]] = None) -> dict:
    inp = build_inputs(sections.get("summary"), sections.get("financials"), sections.get("ratios"), sections.get("segments"))
    hist = hist_from_inputs(inp)
    peers, groups, why = (None, {}, "The sector table is not available right now.")
    if table is not None:
        peers, groups, why = peer_values(kind, symbol, table.symbols, table.sector, table.industry, table.cols)
    result = forecast(kind, hist, horizon, weights, sector_inputs(kind, peers, groups, why), values)
    meta = (sections.get("summary") or {}).get("meta") or {}
    key = "revenue" if kind == "revenue" else "net_profit"
    reported = {p: (inp.pl.get(key) or {}).get(p) for p in inp.fy}
    used = hist.revenue if kind == "revenue" else hist.profit
    pts = [{"period": p, "valueCr": None if v is None else round(v, 2), "reportedCr": reported.get(p), "adjusted": kind == "profit" and p in hist.adjusted}
           for p, v in zip(hist.fy, used)][-HISTORY_YEARS:]
    return {
        "symbol": symbol, "statement": statement, "kind": kind, "mode": "custom" if custom else "model",
        "name": (((sections.get("summary") or {}).get("profile")) or {}).get("name"), "isLender": inp.lender,
        "asOf": {"yearly": inp.fy[-1] if inp.fy else None}, "reportGeneratedAt": meta.get("generatedAt"),
        "weights": weights, "values": values, "defaultWeights": default_weights(kind, horizon), "adjustedYears": hist.adjusted if kind == "profit" else [],
        "history": {"unit": "Rs crore", "points": pts}, **result, "disclaimer": DISCLAIMER,
    }


def member_view(full: dict) -> dict:
    """The answer for everyone but administrators: `full` without the model's weights or anything they can be worked out from. What an input adds
    over its figure is its weight, so only the biggest input's name is kept (task #961, fix 11)."""
    rate = full["rate"]
    top = max((r for r in rate["rows"] if r["contributionPts"] is not None), key=lambda r: abs(r["contributionPts"]), default=None)
    rows = [{k: v for k, v in r.items() if k not in HIDDEN_ROW} for r in rate["rows"]]
    return {**{k: v for k, v in full.items() if k not in HIDDEN_TOP}, "rate": {**{k: v for k, v in rate.items() if k not in HIDDEN_RATE}, "rows": rows, "biggest": top["label"] if top else None},
            "disclaimer": MEMBER_DISCLAIMER}


@router.post("/{symbol}")
async def outlook(request: Request, symbol: str, body: OutlookIn, ctx: Ctx = Depends(gold_ctx)):
    sym = symbol.strip().upper()
    if not SYMBOL.match(sym):
        raise fail(400, "invalid_symbol", "That is not a stock symbol.")
    try:
        weights = validate_weights(body.kind, body.weights, body.horizon, body.normalise)
        values = validate_values(body.kind, body.values)
    except WeightError as exc:
        raise fail(422, "invalid_weights", str(exc))
    store = request.app.state.store
    for st in ([body.statement, "standalone"] if body.statement == "consolidated" else [body.statement]):
        hits = {n: await store.get_section(sym, st, n) for n in SECTIONS}
        if hits["summary"] and hits["financials"]:
            break
    else:
        raise fail(404, "not_ready", "This company's report is not stored yet. Open its page once (it is prepared in about a minute), then try again.")
    version = hashlib.sha1("|".join(f"{n}:{hits[n][1] if hits[n] else '-'}" for n in SECTIONS).encode()).hexdigest()[:16]  # nosec B324 - cache key
    whash = hashlib.sha1(json.dumps(sorted(weights.items())).encode()).hexdigest()[:12]  # nosec B324 - cache key
    vhash = hashlib.sha1(json.dumps(sorted((values or {}).items())).encode()).hexdigest()[:12] if values else "-"  # nosec B324 - cache key
    full = sees_all(ctx)                # an administrator, not one previewing a plan; the two answers are kept apart in the cache
    key = f"outlook5:{'admin' if full else 'member'}:{sym}:{st}:{body.kind}:{body.horizon}:{whash if body.weights is not None else 'model'}:{vhash}:{version}"
    redis = store.redis
    payload = None
    try:
        payload = await redis.get(key)
    except Exception:
        payload = None
    if payload is None:
        sections = {n: (jsonx.loads(hits[n][0]) if hits[n] else None) for n in SECTIONS}
        table = None
        try:
            table = await get_table(store)
        except Exception:   # the sector table is optional: the sector inputs then say why they are blank
            table = None
        built = build_response(body.kind, body.horizon, weights, body.weights is not None or values is not None, sections, sym, st, table, values)
        payload = jsonx.dumps(built if full else member_view(built))
        try:
            await redis.set(key, payload, ex=CACHE_SECONDS)
        except Exception:
            pass
    return Response(content=payload, media_type="application/json", headers={"Cache-Control": "private, no-store", "Vary": "Cookie"})
