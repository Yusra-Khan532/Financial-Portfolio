"""GET /api/forecast/{symbol}: the tested statistical estimates of revenue and profit (years and quarters) with measured ranges and accuracy, for the
Platinum forecasting page. Reads the stored report sections, the screener table (size) and forecast_calibration only: no provider calls. The estimates
are worked out on request (pure, finlit/forecast/service.py) and kept 10 minutes in Redis. Information only, not investment advice (docs/forecast/API.md).
"""

from __future__ import annotations

import hashlib
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Request, Response

from .. import jsonx
from ..auth.routes import SYMBOL, Ctx, fail
from ..outlook.router import gold_ctx
# accuracy, job and service need numpy: imported inside the handlers, so the website starts without numpy (finlit/lazymod.py, 18 Dec 2026)

router = APIRouter(prefix="/api/forecast")
CACHE_SECONDS = 600
SECTIONS = ("summary", "financials")
_sizes: list = [None, {}]   # (table stamp, {symbol: size})


async def size_of(store, symbol: str) -> Optional[str]:
    """Large / Mid / Small by market value rank (the same rule and table the nightly job sizes companies with); None when not known."""
    from ..screener.data import get_table
    from . import accuracy as A
    try:
        t = await get_table(store)
    except Exception:   # the table is optional: the ranges then use every company's figures, and the response says so
        return None
    stamp = (id(t), getattr(t, "loaded", None), t.n)
    if _sizes[0] != stamp:   # worked out once per table load, not per request
        _sizes[0], _sizes[1] = stamp, A.sebi_sizes(t.symbols, t.cols.get("market_cap") or [])
    return _sizes[1].get(symbol)


@router.get("/{symbol}")
async def forecast(request: Request, symbol: str, statement: Optional[Literal["consolidated", "standalone"]] = None, ctx: Ctx = Depends(gold_ctx)):
    sym = symbol.strip().upper()
    if not SYMBOL.match(sym):
        raise fail(400, "invalid_symbol", "That is not a stock symbol.")
    from . import job as calibration
    from .service import build_response
    store = request.app.state.store
    asked = statement or "consolidated"
    for st in ([asked, "standalone"] if asked == "consolidated" else [asked]):   # the company's default statement, as /api/outlook
        hits = {n: await store.get_section(sym, st, n) for n in SECTIONS}
        if hits["summary"] and hits["financials"]:
            break
    else:
        raise fail(404, "not_ready", "This company's report is not stored yet. Open its page once (it is prepared in about a minute), then try again.")
    version = hashlib.sha1("|".join(f"{n}:{hits[n][1]}" for n in SECTIONS).encode()).hexdigest()[:16]  # nosec B324 - cache key
    redis = store.redis
    payload, key = None, None
    try:
        stamp = await redis.get(calibration.STAMP_KEY)    # a new accuracy run is served at once, not after the 10 minutes
        # forecast3: yearly net profit is revenue estimate x recent net margin (known issue "cz", 15 Dec 2026; forecast2: task #722's eps, methods,
        # check and fyEndMonth), so no answer cached with the old estimate is served
        # forecast4: task #961, fix 11 (past error, no stand-in, no middle figure without a range)
        key = f"forecast4:{sym}:{st}:{version}:{hashlib.sha1(stamp if isinstance(stamp, bytes) else str(stamp).encode()).hexdigest()[:8]}"  # nosec B324 - cache key
        payload = await redis.get(key)
    except Exception:
        payload = None
    if payload is None:
        sections = {n: jsonx.loads(hits[n][0]) for n in SECTIONS}
        table, at = await calibration.read(store.pool)
        payload = jsonx.dumps(build_response(sym, st, sections, await size_of(store, sym), table, at))
        if key:
            try:
                await redis.set(key, payload, ex=CACHE_SECONDS)
            except Exception:
                pass
    return Response(content=payload, media_type="application/json", headers={"Cache-Control": "private, no-store", "Vary": "Cookie"})
