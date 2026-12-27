"""The switch of FinLit's own ROCE (27 Dec 2026, coordinator): feature_flags row "roce_finlit".

Off (and while the row does not exist): every served ROCE is the provider's, as before; FinLit's own is worked out at each build and stored
beside it (snapshot.finlit_roce "roceFinlit"), never served. On: the page, the screener column, presets, SWOT and FinLit AI serve FinLit's own.
The row is read at most every 20 seconds, like the other feature switches; a failure to read it reads as off.
"""
from __future__ import annotations

import time
from typing import Any, Dict

NAME = "roce_finlit"
_cache: Dict[str, Any] = {"at": 0.0, "on": False}


def reset() -> None:
    _cache["at"] = 0.0


async def is_on(pool: Any) -> bool:
    if time.monotonic() - _cache["at"] > 20:
        try:
            async with pool.acquire() as conn:
                _cache["on"] = bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", NAME))
        except Exception:   # the table could not be read: off, as before the change-over
            _cache["on"] = False
        _cache["at"] = time.monotonic()
    return bool(_cache["on"])
