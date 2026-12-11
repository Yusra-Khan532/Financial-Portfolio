"""Task #621 (FinLit vs Kalpi, phase 1): the switches of the eight phase 1 packs, read by the site.

    GET /api/features    {"flags": {"p1_hide": true, ...}}: true where the part is shown to this caller. A switch that is on shows its part to
                         everyone; one that is off shows it to administrators only (the rule of the leadership switch, migration 060). The site
                         treats a missing answer as all off, so a failure here leaves every page exactly as it was.

The table is read at most every 20 seconds; the administrators' switch (PUT /api/admin/features/{name}) clears that cache at once.
"""
import time
from typing import Any, Dict

from . import jsonx
from fastapi import APIRouter, Request
from fastapi.responses import Response

from .auth.service import current

router = APIRouter()
P1_FLAGS = ("p1_hide", "p1_gloss", "p1_ai_card", "p1_season", "p1_assume", "p1_baskets_log", "p1_track", "p1_listchart")
_cache: Dict[str, Any] = {"at": 0.0, "on": {}}


def reset() -> None:
    _cache["at"] = 0.0


async def switched_on(request: Request) -> Dict[str, bool]:
    """Which phase 1 switches are on for everyone (unknown names read as off)."""
    if time.monotonic() - _cache["at"] > 20:
        async with request.app.state.store.pool.acquire() as conn:
            rows = await conn.fetch("SELECT name, enabled FROM feature_flags WHERE name = ANY($1::text[])", list(P1_FLAGS))
        _cache["on"] = {r["name"]: bool(r["enabled"]) for r in rows}
        _cache["at"] = time.monotonic()
    return {n: bool(_cache["on"].get(n, False)) for n in P1_FLAGS}


@router.get("/api/features")
async def features(request: Request) -> Response:
    on = await switched_on(request)
    if not all(on.values()) and (await current(request)).role == "admin":
        on = {n: True for n in P1_FLAGS}
    # private: an administrator's answer differs from a visitor's; a minute in the browser, so a switch reaches a member within a minute
    return Response(content=jsonx.dumps({"flags": on}), media_type="application/json", headers={"Cache-Control": "private, max-age=60", "Vary": "Cookie"})
