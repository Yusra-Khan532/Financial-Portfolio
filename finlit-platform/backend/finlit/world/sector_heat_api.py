"""The sector heat map's route (Global Desk Part 17, docs/WORLD.md D93-D96, task #642). The computation: finlit/world/sector_heat.py.

    GET /api/world/sector-heat?window=24h|7d   NSE's 22 sectors against the world drivers active in the window: each cell's intensity with its
                                               coverage and factor parts, the channel rules behind it, its stories and the desk link; Sector
                                               Pulse's breadth beside each sector (or a dash and the reason); the legend, the method and the
                                               disclaimer. "Exposure map, not a forecast."

Who sees it (D96): gated like every other Global Desk route first (403 desk_closed while the world_desk switch is off; administrators always),
then by plan like Sector Pulse and Sector Rotation (sector_api.py): the Gold tier (the Gold and Platinum plans) and administrators; everyone
else, visitors included, gets 403 plan_required with the plans that open it. The page shows the same lock card as Sector Pulse.

Cached in Redis for CACHE_S, one copy per window for every reader who may see it (nothing in it depends on the member), under the tag job's and
the clusterer's generations (each run that stores tags or stories retires the copies, as the impact card's copies are retired), the newest factor
snapshot and the hour. Sent privately (the answer depends on the plan): a minute in the browser once the desk is open, never stored for an
administrator while it is closed. No job and no table: computed on request.
"""
from __future__ import annotations

from datetime import datetime, timezone

from .. import jsonx
from fastapi import APIRouter, Request, Response

from ..auth.entitlements import has, sees_all
from ..auth.routes import fail
from ..auth.service import current
from . import cluster
from . import impact as I
from . import sector_heat as H
from .api import desk_gate
from .channels_api import lib
from .wording import check as wording_check

router = APIRouter(prefix="/api/world")

CACHE_S = 300
KEY = "world:sectorheat:v1"
PLAN_DETAIL = "Sector heat from world events is part of the Gold and Platinum plans, like Sector Pulse and Sector Rotation."


def clock() -> datetime:
    """The route's time (the windows move with it); the tests set it."""
    return datetime.now(timezone.utc)


async def plan_gate(request: Request) -> None:
    """The Gold tier (the Gold and Platinum plans) and administrators, exactly as Sector Pulse's _locked (sector_api.py)."""
    try:
        ctx = await current(request)
    except Exception:   # an unreadable session is a visitor
        ctx = None
    if ctx is not None and (sees_all(ctx) or (getattr(ctx, "authed", False) and has(getattr(ctx, "plan", "basic"), "gold"))):
        return
    raise fail(403, "plan_required", PLAN_DETAIL, plan="gold")


async def build(request: Request, window: str, now: datetime) -> dict:
    store = request.app.state.store
    library = await lib(request)
    async with store.pool.acquire() as conn:
        inputs = await H.load(conn, window, now)
    out = H.compute(window, now, H.nse_sectors(), library, inputs["stories"], inputs["moves"], inputs["betas"], inputs["crosswalk"], H.breadth_board())
    out["factorSnapshot"] = inputs["betaSnapshot"]
    for s in H.lines(out):
        if wording_check(s, "sector_heat"):   # FinLit's own lines are fixed and tested; this only reports a slip (Part 16: the desk's one checker)
            I.log.warning("world sector heat: a line breaks the desk's wording rules: %s", s[:80])
    return out


async def cached_body(request: Request, window: str, now: datetime) -> bytes:
    """The map of one window as JSON, from the shared Redis copy or built and kept for CACHE_S. Part 18 (Global links, task #647) reads the
    7-day map through cached_heat, so a stock, sector or fund page never computes the map again."""
    store = request.app.state.store
    try:
        gen = f"{int(await store.redis.get(I.GEN_KEY) or 0)}.{int(await store.redis.get(cluster.GEN_KEY) or 0)}"
    except Exception:
        gen = "0"
    try:
        async with store.pool.acquire() as conn:
            snap = await conn.fetchval("SELECT snapshot_id FROM factor_beta_snapshots WHERE status = 'complete' ORDER BY as_of DESC, completed_at DESC LIMIT 1")
    except Exception:
        snap = None
    key = f"{KEY}:{gen}:{snap or 'none'}:{window}:{now:%Y%m%d%H}"
    try:
        cached = await store.redis.get(key)
    except Exception:
        cached = None
    if cached:
        return cached if isinstance(cached, bytes) else str(cached).encode()
    body = jsonx.dumps(await build(request, window, now))
    try:
        await store.redis.set(key, body, ex=CACHE_S)
    except Exception:   # nosec B110 - the copy is a convenience
        pass
    return body


async def cached_heat(request: Request, window: str, now: datetime) -> dict:
    return jsonx.loads(await cached_body(request, window, now))


@router.get("/sector-heat")
async def sector_heat(request: Request, window: str = "24h") -> Response:
    if window not in H.WINDOWS:
        raise fail(400, "bad_window", "window is 24h or 7d.")
    who = await desk_gate(request)
    await plan_gate(request)
    body = await cached_body(request, window, clock())
    return Response(content=body, media_type="application/json",
                    headers={"Cache-Control": "private, max-age=60" if who == "everyone" else "private, no-store", "Vary": "Cookie"})
