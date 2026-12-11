"""Market breadth over HTTP (Phase 2 pack 01, task #632): GET /api/sectors/breadth.

The figures are counted by the nightly job `breadth` (finlit/breadth_job.py) after each sector build and read here from Postgres; no numpy, no pandas.

    {"as_of": "2026-12-07", "counted": 1208, "traded": 1206, "days": [{"d", "n", "a20", "a50", "a200", "n200", "rose", "fell", "hi52", "lo52"} ...],
     "month_ago": "2026-11-06", "sizes": [{"band": "large", "n", "a20", ... "a50_month_ago_pct", "a50_3m_pct": [60 values]} ...]}

- `counted` is the ONE number of stocks Sector Pulse scans (owner's decision of 9 Dec 2026, FINDINGS § 1): `universe.counted_in_groups_with_reading` of the live
  Industries board, the members of the groups with a reading. The page's header, its "N counted" line and this block all show it from here.
- `days` are counts, not percentages: the page divides by `n` (by `n200` for the 200-day average: a stock without 200 sessions is left out of both).
- Follows Sector Pulse's gate (Gold and Platinum, administrators; sector_api._locked). Behind the `p2_breadth` switch (feature_flags, read at most every 20 s):
  while it is off only administrators get the figures and everyone else gets 200 {"available": false, "status": "hidden"} (as the leadership switch answers:
  no failed request in the browser's console), so the page stays as it was. Before the first count: 200 {"available": false, "status": "not_loaded"}.
- Additions only: no existing route changes. Describes past prices; never advice.
"""
from __future__ import annotations

import hashlib
import time
from datetime import date, timedelta
from typing import Any, Dict, Optional

from . import jsonx
from fastapi import APIRouter, Request, Response

from . import sector_data as sd
from .auth.service import current
from .background import etag_matches

router = APIRouter()
FLAG = "p2_breadth"
_flag: Dict[str, Any] = {"at": 0.0, "on": False}
PRIVATE = "private, max-age=300, must-revalidate"
NO_STORE = "private, no-store"
NOT_YET = ("Market breadth is not counted yet: it is worked out after each morning's sector build, and the first count has not finished. "
           "The rest of Sector Pulse is unaffected.")


async def flag_on(store) -> bool:
    """Whether the p2_breadth switch is on for everyone. Read from the database at most every 20 seconds; a database error reads as off."""
    if time.monotonic() - _flag["at"] > 20:
        try:
            async with store.pool.acquire() as conn:
                _flag["on"] = bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", FLAG))
        except Exception:  # noqa: BLE001
            _flag["on"] = False
        _flag["at"] = time.monotonic()
    return bool(_flag["on"])


async def shown_to(request: Request) -> Optional[str]:
    """"everyone" when the switch is on, "admin" for an administrator while it is off, None for anyone else (the page stays as it was)."""
    if await flag_on(request.app.state.store):
        return "everyone"
    try:
        return "admin" if (await current(request)).role == "admin" else None
    except Exception:  # noqa: BLE001
        return None


def _reply(request: Request, payload: Any, started: float, status: int = 200, cache: str = PRIVATE) -> Response:
    body = jsonx.dumps(payload)
    headers = {"Cache-Control": cache, "Vary": "Cookie", "Server-Timing": f"app;dur={(time.perf_counter() - started) * 1000:.2f}"}
    if status == 200:
        etag = '"' + hashlib.sha1(body).hexdigest()[:20] + '"'  # nosec B324 - cache validator, not security
        headers["ETag"] = etag
        if etag_matches(request.headers.get("if-none-match"), etag):
            return Response(status_code=304, headers=headers)
    return Response(content=body, media_type="application/json", status_code=status, headers=headers)


def counted_now() -> tuple:
    """(counted, board date) from the live Industries board: universe.counted_in_groups_with_reading, the stocks the page scans."""
    rel = sd.live_release()
    board = sd.read_json(rel / "sectors" / "_board.json") if rel else None
    if not isinstance(board, dict):
        return None, None
    u = board.get("universe") or {}
    n = u.get("counted_in_groups_with_reading")
    if n is None:
        n = sum(int(r.get("stocks_counted") or 0) for r in board.get("rows") or [] if isinstance(r, dict))
    return int(n), str(board.get("date"))[:10] if board.get("date") else None


def day_row(r) -> Dict[str, Any]:
    return {"d": r["d"].isoformat(), "n": r["n"], "a20": r["a20"], "a50": r["a50"], "a200": r["a200"], "n200": r["n200"], "rose": r["rose"], "fell": r["fell"],
            "hi52": r["hi52"], "lo52": r["lo52"]}


async def payload(store) -> Optional[Dict[str, Any]]:
    """The latest counted session with the year before it; None before the first count."""
    async with store.pool.acquire() as conn:
        run = await conn.fetchrow("SELECT as_of, traded, month_ago, sizes, unsized FROM market_breadth_runs ORDER BY as_of DESC LIMIT 1")
        if not run:
            return None
        a: date = run["as_of"]
        try:
            since = a.replace(year=a.year - 1)
        except ValueError:
            since = a - timedelta(days=365)
        rows = await conn.fetch("SELECT d, n, a20, a50, a200, n200, rose, fell, hi52, lo52 FROM market_breadth_days WHERE d > $1 AND d <= $2 ORDER BY d", since, a)
    sizes = run["sizes"]
    if isinstance(sizes, str):
        sizes = jsonx.loads(sizes)
    counted, board_date = counted_now()
    return {"as_of": a.isoformat(), "counted": counted, "board_date": board_date, "traded": run["traded"], "days": [day_row(r) for r in rows],
            "month_ago": run["month_ago"].isoformat() if run["month_ago"] else None, "sizes": sizes, "unsized": run["unsized"]}


@router.get("/api/sectors/breadth")
async def breadth(request: Request) -> Response:
    started = time.perf_counter()
    who = await shown_to(request)
    if who is None:
        return _reply(request, {"available": False, "status": "hidden"}, started, cache=NO_STORE)
    from .sector_api import _locked         # Sector Pulse's own gate: Gold and Platinum, administrators
    if (locked := await _locked(request, started)) is not None:
        return locked
    data = await payload(request.app.state.store)
    if not data or not data["days"]:
        return _reply(request, {"available": False, "status": "not_loaded", "reason": NOT_YET}, started, cache=NO_STORE)
    return _reply(request, {"available": True, **data, "shown_to": who}, started)


async def has_work(store) -> bool:
    """The job's probe: the live sector board holds a session the breadth tables do not."""
    import asyncio
    from .breadth_job import board_groups
    rel = await asyncio.to_thread(sd.live_release)
    if not rel:
        return False
    as_of, _ = await asyncio.to_thread(board_groups, rel)
    if not as_of:
        return False
    try:
        async with store.pool.acquire() as conn:
            got = await conn.fetchval("SELECT max(as_of) FROM market_breadth_runs")
    except Exception:  # noqa: BLE001 - no table yet (before the migration): the job says so when it runs
        return True
    return got is None or got.isoformat() < as_of
