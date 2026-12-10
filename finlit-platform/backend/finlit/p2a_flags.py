"""Phase 2 switches for packs 05 (`p2_checks`, the accounting checks) and 04 (`p2_compare`, Compare two figures in Query builder).

Each is a row of the feature_flags table (migration 060; seeded on by migrations 202 and 203), read at most every 20 seconds, as leadership_api.py
reads its own. A switch that is off shows its feature to administrators only (the table's rule); everyone else gets today's page and today's API.
"""

from __future__ import annotations

import time
from typing import Dict, Tuple

from fastapi import Request

from .auth.service import current

CHECKS = "p2_checks"
COMPARE = "p2_compare"
_flags: Dict[str, Tuple[float, bool]] = {}


async def public_now(store, name: str) -> bool:
    """Whether the switch is on for everyone. A database that cannot be read counts as off (the page stays today's)."""
    at, on = _flags.get(name, (float("-inf"), False))
    if time.monotonic() - at > 20:
        try:
            async with store.pool.acquire() as conn:
                on = bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", name))
        except Exception:
            on = False
        _flags[name] = (time.monotonic(), on)
    return on


async def shown(request: Request, name: str, ctx=None) -> bool:
    """True when this caller sees the feature: the switch is on, or the caller is an administrator."""
    if await public_now(request.app.state.store, name):
        return True
    ctx = ctx if ctx is not None else await current(request)
    return getattr(ctx, "role", None) == "admin"


def reset() -> None:
    """Forget the cached switches (tests, and after an administrator changes one)."""
    _flags.clear()
