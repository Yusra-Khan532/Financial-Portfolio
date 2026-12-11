"""The routes of FinLit's computed gauges (Global Desk Part 26, docs/WORLD.md; formulas in world/gauges.py). Public, for every plan (decision D4:
the computed gauges are free for everyone), cached like /api/global-markets (this process for a minute, Redis for 5 minutes, cleared by the
world-gauges job when it writes):

    GET /api/world/gauges         every gauge: label, value, unit, change from the day before, as-of date, the credit line "Computed by FinLit
                                  from <sources>", version, method, the latest day's inputs worked through (`explain`), or `why` when blank;
                                  plus the gauges not built yet (`planned`) with their reason.
    GET /api/world/gauges/{id}    one gauge for its method page: its history (date, value, version) and one day's inputs (the newest, or
                                  ?date=YYYY-MM-DD) with the sum worked through.
Describes; never advises. Information only, not investment advice.
"""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import date, datetime, timezone
from typing import Any, Dict, Optional, Tuple

from .. import jsonx
from fastapi import APIRouter, Query, Request, Response

from ..auth.routes import fail
from . import gauges
from .markets import register

log = logging.getLogger("finlit.world.gauges_api")
router = APIRouter(prefix="/api/world")

CACHE_KEY = "world:gauges:v1"
CACHE_SECONDS = 300
MEM_SECONDS = 60
HEADERS = {"Cache-Control": "public, max-age=300"}
_mem: Tuple[float, Optional[dict]] = (0.0, None)


def _now() -> datetime:
    """The clock the answer judges a figure's age by (tests set their own)."""
    return datetime.now(timezone.utc)


_lock = asyncio.Lock()


async def forget(store=None) -> None:
    """Drop the copies (the world-gauges job has just written)."""
    global _mem
    _mem = (0.0, None)
    redis = getattr(store, "redis", None) if store is not None else None
    if redis is not None:
        await redis.delete(CACHE_KEY)


async def build(app, now: Optional[datetime] = None) -> Dict[str, Any]:
    now = now or _now()
    async with app.state.store.pool.acquire() as conn:
        reg = await register(conn)
        return await gauges.board(conn, reg, now)


async def data(app) -> Dict[str, Any]:
    global _mem
    if _mem[1] is not None and time.time() - _mem[0] < MEM_SECONDS:
        return _mem[1]
    async with _lock:
        if _mem[1] is not None and time.time() - _mem[0] < MEM_SECONDS:
            return _mem[1]
        redis = getattr(app.state.store, "redis", None)
        raw = None
        try:
            raw = await redis.get(CACHE_KEY) if redis is not None else None
        except Exception:   # the cache is a convenience
            raw = None
        out = jsonx.loads(raw) if raw else await build(app)
        if not raw and redis is not None:
            try:
                await redis.set(CACHE_KEY, jsonx.dumps(out), ex=CACHE_SECONDS)
            except Exception:
                log.warning("world gauges: cache write failed", exc_info=True)
        _mem = (time.time(), out)
        return out


@router.get("/gauges")
async def all_gauges(request: Request) -> Response:
    """Every plan, signed in or not."""
    return Response(content=jsonx.dumps(await data(request.app)), media_type="application/json", headers=HEADERS)


@router.get("/gauges/{gauge_id}")
async def one_gauge(request: Request, gauge_id: str, day: Optional[str] = Query(None, alias="date", max_length=10)) -> Response:
    f = gauges.BY_ID.get(gauge_id)
    if f is None:
        raise fail(404, "not_found", "There is no FinLit gauge with that name.")
    on = None
    if day:
        try:
            on = date.fromisoformat(day)
        except ValueError:
            raise fail(400, "bad_date", "The date must be written as YYYY-MM-DD.") from None
    async with request.app.state.store.pool.acquire() as conn:
        reg = await register(conn)
        out = await gauges.detail(conn, f, reg, on)
    return Response(content=jsonx.dumps(out), media_type="application/json", headers=HEADERS)
