"""Company size and My stocks on the rotation map over HTTP (Phase 2 pack 02, task #632). Additions to GET /api/rotation:

    GET /api/rotation?show=size                       rows[4]  {slug: large|mid|small|micro, n, corner, vs_average, tail[8], ...}
    GET /api/rotation?show=list&portfolio=all          rows[]   {symbol, n, corner, vs_average, tail[8], weight_pct, ...}   own holdings, all accounts
    GET /api/rotation?show=list&watchlist={id}        rows[]   {symbol, n, corner, vs_average, tail[8], ...}               own watchlists only
    GET /api/rotation?show=list&basket={id}           rows[]   same                                                       own saved baskets only

Every other `show` (sectors, industries, none) is answered by sector_api.rotation_map exactly as before: this route is registered first and hands those
requests on untouched, so their bytes do not change. The rows are the engine's (finlit/rotation_sets_job.py, worked out after each sector build) passed
through the same public filter as the sector rows, so the map reads them with no new parsing; `corner` is the engine's own box for the latest week.

- Follows Sector Rotation's gate (Gold and Platinum, administrators; sector_api._locked). Behind the `p2_rotation_sets` switch (feature_flags, read at most
  every 20 s): while it is off only administrators get the new answers and everyone else gets 200 {"available": false, "status": "hidden"}, so the page
  stays as it was.
- A list is never another person's: the portfolio is the signed-in person's own; a watchlist or basket id that is not theirs is 404. Lists are worked out
  when the map is opened from the stored stock rows and never stored with the rotation answers (no-store).
- More than 30 companies: the 30 largest by value held (portfolio) or by market value (lists). Describes past prices; never advice.
"""
from __future__ import annotations

import re
import time
from typing import Any, Dict, List, Optional, Tuple

from . import jsonx
from fastapi import APIRouter, Request, Response

from . import breadth as _br
from .auth.service import current

router = APIRouter()
FLAG = "p2_rotation_sets"
_flag: Dict[str, Any] = {"at": 0.0, "on": False}
NO_STORE = _br.NO_STORE
MAX_DOTS = 30
NOT_YET = ("The size groups and stocks are not worked out yet: they are worked out after each sector build, and the first run has not finished. "
           "The sector and industry maps are unaffected.")
LIST_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
SHORT = "too little price history"
NO_PRICES = "no NSE daily prices"


async def flag_on(store) -> bool:
    """Whether the p2_rotation_sets switch is on for everyone. Read from the database at most every 20 seconds; a database error reads as off."""
    if time.monotonic() - _flag["at"] > 20:
        try:
            async with store.pool.acquire() as conn:
                _flag["on"] = bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", FLAG))
        except Exception:  # noqa: BLE001
            _flag["on"] = False
        _flag["at"] = time.monotonic()
    return bool(_flag["on"])


async def shown_to(request: Request) -> Optional[str]:
    if await flag_on(request.app.state.store):
        return "everyone"
    try:
        return "admin" if (await current(request)).role == "admin" else None
    except Exception:  # noqa: BLE001
        return None


def _j(v: Any) -> Any:
    return jsonx.loads(v) if isinstance(v, (str, bytes)) else v


def norm(sym: Any) -> str:
    """'nse:reliance' / 'RELIANCE.NS' -> 'RELIANCE'."""
    s = str(sym or "").strip().upper()
    if ":" in s:
        s = s.split(":", 1)[1]
    return s[:-3] if s.endswith(".NS") else s


def net_shares(holdings: Any) -> Dict[str, Optional[float]]:
    """The portfolio's shares across all accounts, as the page reads them (frontend lib/myInvest sharesBody): rows not marked `owned: false`; what is left of the
    buys after the sales, first in, first out within each account (swot.data.open_lots, the server's copy of lib/ledger.ts); a share sold in full is left out;
    a share with no quantity keeps None."""
    from .swot.data import open_lots
    rows = [h for h in holdings or [] if isinstance(h, dict) and h.get("owned") is not False and h.get("symbol")]
    lots = open_lots([{**h, "owned": True, "symbol": norm(h.get("symbol"))} for h in rows])
    out: Dict[str, Optional[float]] = {}
    for h in rows:
        s = norm(h.get("symbol"))
        if s in out:
            continue
        buys = [x for x in rows if norm(x.get("symbol")) == s and x.get("side") != "sell" and (x.get("qty") or 0) > 0]
        q = sum(float(lot["qty"]) for lot in lots.get(s, []))
        if buys and q <= 1e-9:
            continue                          # sold in full
        out[s] = q if q > 1e-9 else None
    return out


def _public_row(row: Dict[str, Any]) -> Dict[str, Any]:
    from .sector_api import _pub
    out = _pub._rot_row(row)
    for k in ("symbol", "n", "close", "mcap"):
        if k in row:
            out[k] = row[k]
    return out


async def _run(conn) -> Optional[Any]:
    return await conn.fetchrow("SELECT as_of, week, sizes FROM rotation_set_runs ORDER BY as_of DESC LIMIT 1")


def _frame(run, show: str, rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    from .sector_api import _pub
    d = run["week"].isoformat()
    counts = {}
    for r in rows:
        counts[r.get("corner_name") or ""] = counts.get(r.get("corner_name") or "", 0) + 1
    return {"available": True, "show": show, "date": d, "date_label": _pub.date_label(d), "as_of": run["as_of"].isoformat(), "week_closed": True,
            "groups": len(rows), "rows": rows, "counts": counts, "benchmark": "The average group: every NSE industry or sector group with a reading, each counted equally."}


async def sizes_payload(store) -> Optional[Dict[str, Any]]:
    async with store.pool.acquire() as conn:
        run = await _run(conn)
    if not run:
        return None
    s = _j(run["sizes"]) or {}
    rows = [_public_row(r) for r in s.get("rows") or []]
    return {**_frame(run, "size", rows), "counted": s.get("counted"), "unsized": s.get("unsized", 0)}


async def _names(conn, syms: List[str]) -> Dict[str, str]:
    rows = await conn.fetch("SELECT upper(nse_code) AS c, upper(symbol) AS s, name FROM companies WHERE upper(nse_code) = ANY($1::text[]) OR upper(symbol) = ANY($1::text[])", syms)
    out: Dict[str, str] = {}
    for r in rows:
        for k in (r["c"], r["s"]):
            if k and r["name"] and k not in out:
                out[k] = r["name"]
    return out


async def _basket_syms(request: Request, conn, ctx, basket_id: str) -> Tuple[Optional[str], List[str]]:
    """(name, symbols by market value, largest first) of the person's own saved basket; (None, []) when it is not theirs."""
    if not UUID.match(basket_id):
        return None, []
    row = await conn.fetchrow("SELECT name, query, recent FROM query_baskets WHERE id = $1 AND user_id = $2", basket_id, ctx.user_id)
    if not row:
        return None, []
    import asyncio
    from .screener.data import get_table
    from .screener.ql import analyze
    from .screener.qeval import run
    t = await get_table(request.app.state.store)
    plan = getattr(ctx, "plan", "basic")

    def go() -> List[str]:
        a = analyze(row["query"], plan)
        if not a.ok:
            return []
        try:
            res = run(t, a.root, row["recent"])
        except ValueError:
            return []
        return [norm(t.symbols[i]) for i in t.sort(res.index, "market_cap", True)]
    return row["name"], await asyncio.to_thread(go)


async def list_payload(request: Request, ctx, which: Dict[str, str]) -> Tuple[int, Dict[str, Any]]:
    """(status, answer) for the person's portfolio, one of their watchlists or one of their baskets."""
    store = request.app.state.store
    async with store.pool.acquire() as conn:
        run = await _run(conn)
        if not run:
            return 200, {"available": False, "status": "not_loaded", "reason": NOT_YET, "show": "list"}
        st = await conn.fetchrow("SELECT watchlist, portfolio FROM user_state WHERE user_id = $1", ctx.user_id)
        weights: Dict[str, Optional[float]] = {}
        if "portfolio" in which:
            kind, lid, name = "portfolio", "all", "All accounts"
            held = net_shares((_j(st["portfolio"]) or {}).get("holdings") if st else [])
            syms = list(held)
        elif "watchlist" in which:
            kind, lid = "watchlist", which["watchlist"]
            lists = ((_j(st["watchlist"]) or {}).get("lists") if st else None) or []
            hit = next((x for x in lists if isinstance(x, dict) and str(x.get("id")) == lid), None) if LIST_ID.match(lid) else None
            if not hit:
                return 404, {"status": "not_found", "detail": "That list was not found."}
            name = str(hit.get("name") or "")
            syms = list(dict.fromkeys(norm(s) for s in hit.get("symbols") or [] if s))
        else:
            kind, lid = "basket", which["basket"]
            name, syms = await _basket_syms(request, conn, ctx, lid)
            if name is None:
                return 404, {"status": "not_found", "detail": "That basket was not found."}
        stored = {r["sym"]: _j(r["row"]) for r in await conn.fetch("SELECT sym, row FROM rotation_set_stocks WHERE sym = ANY($1::text[])", syms)} if syms else {}
        names = await _names(conn, syms) if syms else {}
    if kind == "portfolio":
        vals = {s: (q * stored[s]["close"] if q and stored.get(s) and stored[s].get("close") else None) for s, q in held.items()}
        total = sum(v for v in vals.values() if v)
        weights = {s: (round(100.0 * v / total, 1) if v and total else None) for s, v in vals.items()}
        order = sorted(syms, key=lambda s: (-(vals.get(s) or 0), s))
    else:
        order = syms if kind == "basket" else sorted(syms, key=lambda s: (-((stored.get(s) or {}).get("mcap") or 0), s))
    rows, left = [], []
    for s in order:
        r = stored.get(s)
        if not r:
            left.append({"symbol": s, "name": names.get(s) or s, "reason": SHORT if s in stored else NO_PRICES})
            continue
        rows.append(r)
    total_n = len(rows)
    out_rows = []
    for r in rows[:MAX_DOTS]:
        s = r.get("symbol") or r.get("name")
        pr = _public_row({**r, "name": names.get(s) or s})
        pr["symbol"] = s
        pr["n"] = 1
        if kind == "portfolio":
            pr["weight_pct"] = weights.get(s)
        out_rows.append(pr)
    body = {**_frame(run, "list", out_rows),
            "list": {"kind": kind, "id": lid, "name": name, "companies": len(syms), "drawn": total_n, "shown": len(out_rows), "left_off": left}}
    return 200, body


async def answer(request: Request, show: str, started: float) -> Response:
    reply = _br._reply
    who = await shown_to(request)
    if who is None:
        return reply(request, {"available": False, "status": "hidden"}, started, cache=NO_STORE)
    from .sector_api import _locked
    if (locked := await _locked(request, started)) is not None:
        return locked
    if show == "size":
        data = await sizes_payload(request.app.state.store)
        if not data or not data["rows"]:
            return reply(request, {"available": False, "status": "not_loaded", "reason": NOT_YET, "show": "size"}, started, cache=NO_STORE)
        return reply(request, {**data, "shown_to": who}, started)
    q = request.query_params
    which = {k: q[k] for k in ("portfolio", "watchlist", "basket") if q.get(k)}
    if len(which) != 1 or which.get("portfolio", "all") != "all":
        return reply(request, {"status": "bad_request", "detail": "Ask for one list: portfolio=all, watchlist=<id> or basket=<id>."}, started, status=400, cache=NO_STORE)
    ctx = await current(request)
    if not getattr(ctx, "authed", False) or not getattr(ctx, "user_id", None):
        return reply(request, {"available": False, "status": "signed_out", "show": "list"}, started, cache=NO_STORE)
    status, body = await list_payload(request, ctx, which)
    if status == 200 and body.get("available"):
        body["shown_to"] = who
    return reply(request, body, started, status=status, cache=NO_STORE)


@router.get("/api/rotation")
async def rotation_map(request: Request, show: Optional[str] = None) -> Response:
    started = time.perf_counter()
    if show in ("size", "list"):
        return await answer(request, show, started)
    from .sector_api import rotation_map as live
    return await live(request, show)


async def has_work(store) -> bool:
    """The job's probe: the live sector board holds a session the rotation-set tables do not."""
    import asyncio
    from . import sector_data as sd
    from .breadth_job import board_groups
    rel = await asyncio.to_thread(sd.live_release)
    if not rel:
        return False
    as_of, _ = await asyncio.to_thread(board_groups, rel)
    if not as_of:
        return False
    try:
        async with store.pool.acquire() as conn:
            got = await conn.fetchval("SELECT max(as_of) FROM rotation_set_runs")
    except Exception:  # noqa: BLE001 - no table yet (before the migration): the job says so when it runs
        return True
    return got is None or got.isoformat() < as_of
