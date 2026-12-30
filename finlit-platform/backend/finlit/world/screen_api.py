"""The route of the world markets screen (Global Desk Part 7, docs/WORLD.md, task #588; tiles and job in world/screen.py). Public, for every plan
and signed-out readers too (decision D60: market figures with their sources, like /api/global-markets and FinLit's gauges), one cached answer: this
process keeps it for a minute and Redis for 5 minutes; the world-screen job clears the Redis copy each time it writes.

    GET /api/world/markets   every tile by tab (value, change, 1-week and 1-month moves, source, delay, as-of time or day, class, open or closed,
                             the India line and its driver), GIFT Nifty with the overnight India proxies when its last trade is old, the Indian
                             ADRs beside their NSE closes, FinLit's computed gauges, and India beside sixteen emerging economies; a tile without a
                             figure carries `why`.
Describes; never advises. Information only, not investment advice.
"""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

from .. import jsonx
from fastapi import APIRouter, Request, Response

from . import screen
from .markets import register

log = logging.getLogger("finlit.world.screen_api")
router = APIRouter(prefix="/api/world")

CACHE_KEY = "world:markets:v1"
CACHE_SECONDS = 300
MEM_SECONDS = 60
HEADERS = {"Cache-Control": "public, max-age=60"}
_mem: Tuple[float, Optional[dict]] = (0.0, None)
_lock = asyncio.Lock()


def _now() -> datetime:
    """The clock the answer judges a figure's age by (tests set their own)."""
    return datetime.now(timezone.utc)


async def forget(store=None) -> None:
    """Drop the copies (the world-screen job has just written)."""
    global _mem
    _mem = (0.0, None)
    redis = getattr(store, "redis", None) if store is not None else None
    if redis is not None:
        await redis.delete(CACHE_KEY)


async def build(app, now: Optional[datetime] = None) -> Dict[str, Any]:
    now = now or _now()
    from ..indices import saved_close
    day = screen.nifty_session(now)
    close = await saved_close(getattr(app.state.store, "redis", None), "NIF50", day, now.astimezone(screen.IST))     # the Dashboard's own Nifty 50 close (task #660, W4)
    async with app.state.store.pool.acquire() as conn:
        reg = await register(conn)
        out = await screen.board(conn, reg, now, nifty_close=(day, close) if close else None)
    for g in out["gauges"]:          # the screen shows each gauge compact; its worked inputs are on /world/gauges
        g.pop("explain", None)
    return out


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
                log.warning("world markets screen: cache write failed", exc_info=True)
        _mem = (time.time(), out)
        return out


@router.get("/markets")
async def world_markets(request: Request) -> Response:
    """Every plan, signed in or not."""
    return Response(content=jsonx.dumps(await data(request.app)), media_type="application/json", headers=HEADERS)
