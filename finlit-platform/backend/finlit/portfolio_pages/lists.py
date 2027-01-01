"""The member's own lists, read on the server (task #929): the Equity portfolio's shares from the saved portfolio (user_state.portfolio), each with what is
left of its buys, its last price and its day's change. Quantities stay in memory for one answer; nothing here stores or logs them."""

from __future__ import annotations

import json
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from .. import jsonx

DEFAULT_PF = "main"


def rows_of(raw: Any, pf: Optional[str] = None) -> List[Dict[str, Any]]:
    """The saved portfolio's rows (buys and sales), of one account when `pf` names it."""
    state = (json.loads(raw) if isinstance(raw, (str, bytes)) else raw) or {}
    rows = [r for r in state.get("holdings") or [] if isinstance(r, dict) and r.get("symbol")] if isinstance(state, dict) else []
    return [r for r in rows if pf in (None, "all") or (r.get("pf") or DEFAULT_PF) == pf]


def held(rows: List[Dict[str, Any]]) -> Dict[str, Optional[float]]:
    """{symbol: units still held, or None when none is known}, in the list's order: the same rule as the page's own list (frontend lib/myInvest.ts
    sharesBody). A row without `owned` is a share added by its name only: it is on the list, and the 1 stored as its quantity means nothing. A share
    sold in full is not on the list."""
    from ..swot.data import open_lots
    left = {s: sum(float(x["qty"]) for x in lots) for s, lots in open_lots(rows).items()}
    bought = {str(r["symbol"]).strip().upper() for r in rows if r.get("owned") and r.get("side") != "sell" and (r.get("qty") or 0) > 0}
    out: Dict[str, Optional[float]] = {}
    for s in dict.fromkeys(str(r["symbol"]).strip().upper() for r in rows):
        if s not in bought:
            out[s] = None
        elif left.get(s, 0) > 1e-9:
            out[s] = left[s]
    return out


async def saved(pool, user_id: str, pf: Optional[str] = None) -> Dict[str, Optional[float]]:
    async with pool.acquire() as conn:
        return held(rows_of(await conn.fetchval("SELECT portfolio FROM user_state WHERE user_id = $1", user_id), pf))


async def kinds(pool, user_id: str, areas: Dict[str, bool]) -> Dict[str, bool]:
    """Which of the three lists the member has something on, of those the plan opens, and whether the summary of all of them is there: the AI summary offers those, on every page."""
    from ..mfportfolio.api import holdings_of
    async with pool.acquire() as conn:
        eq = bool(held(rows_of(await conn.fetchval("SELECT portfolio FROM user_state WHERE user_id = $1", user_id)))) if areas["eq"] else False
        mf = bool(await holdings_of(conn, user_id)) if areas["mf"] else False
        etf = bool(await conn.fetchval("SELECT 1 FROM etf_holdings WHERE user_id = $1 LIMIT 1", user_id)) if areas["mf"] else False
    return {"eq": eq, "mf": mf, "etf": etf, "all": areas["eq"] and areas["mf"] and eq + mf + etf > 1}


async def shares(store, qty: Dict[str, Optional[float]]) -> Tuple[Dict[str, Dict[str, Any]], Optional[float]]:
    """({symbol: {s, n, value, chg, day}}, the list's value, or None unless every share has a quantity and a price)."""
    from ..myinvest.api import _quotes
    syms = list(qty)
    if not syms:
        return {}, None
    quotes = await _quotes(store, syms)
    async with store.pool.acquire() as conn:
        names = {r["symbol"]: r["name"] for r in await conn.fetch("SELECT symbol, name FROM companies WHERE symbol = ANY($1::text[])", syms)}
    out: Dict[str, Dict[str, Any]] = {}
    for s in syms:
        q = quotes.get(s) or {}
        out[s] = {"s": s, "n": names.get(s) or s, "value": qty[s] * q["price"] if qty[s] and q.get("price") else None, "chg": q.get("changePct"),
                  "day": str(q["asOf"])[:10] if q.get("asOf") else None}
    total = sum(r["value"] for r in out.values()) if all(r["value"] is not None for r in out.values()) else None
    return out, total


async def funds(pool, user_id: str) -> List[Dict[str, Any]]:
    """The member's mutual funds with units: [{s: code, n, tracks: the category, value}], one row a scheme."""
    from ..mfportfolio.api import holdings_of
    async with pool.acquire() as conn:
        units: Dict[int, float] = {}
        for h in await holdings_of(conn, user_id):
            n = sum(float(x["units"]) for x in h["lots"] if x.get("units"))
            if n > 0:
                units[h["code"]] = units.get(h["code"], 0.0) + n
        rows = {r["code"]: r for r in await conn.fetch("SELECT code, name, category, nav FROM mf_schemes WHERE code = ANY($1::int[])", list(units))} if units else {}
    return [{"s": str(c), "n": rows[c]["name"], "tracks": rows[c]["category"], "value": n * float(rows[c]["nav"]) if rows[c]["nav"] is not None else None}
            for c, n in units.items() if c in rows]


def facts(prices: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """From each share's daily closes: the change over 1 month and 1 year, and how far it is below its highest close of the past year. None with too short a record."""
    from ..myinvest.api import _days_closes, _year_change
    out: Dict[str, Dict[str, Any]] = {}
    for s, p in prices.items():
        days, closes = _days_closes(p)
        if not days:
            continue
        month = next(((d, c) for d, c in zip(reversed(days), reversed(closes)) if d <= days[-1] - 30), None)
        year = [c for d, c in zip(days, closes) if d > days[-1] - 365]
        full = days[-1] - days[0] >= 360
        y1 = _year_change(days, closes)
        out[s] = {"m1": round((closes[-1] / month[1] - 1) * 100, 2) if month and month[1] and days[-1] - month[0] <= 40 else None,
                  "y1": round(y1, 2) if y1 is not None else None, "below": round((1 - closes[-1] / max(year)) * 100, 2) if full and year else None,
                  "day": date.fromordinal(days[-1]).isoformat()}
    return out


def body_of(response: Any) -> Any:
    """The JSON a route handler answered with, for one combined answer."""
    return jsonx.loads(response.body) if hasattr(response, "body") else response


def year_of_two(mine: Optional[Dict[str, Any]], other: Optional[Dict[str, Any]], weeks: int = 52, least: int = 50) -> Optional[Dict[str, Any]]:
    """Two shares' weekly closes over the last year on the weeks both have, each from 100: {d, a, b}; None with under a year for either."""
    if not mine or not other:
        return None
    theirs = {d[:10]: v for d, v in zip(other["dates"], other["stock"]) if v}
    both = [(d[:10], v, theirs[d[:10]]) for d, v in zip(mine["dates"], mine["stock"]) if v and d[:10] in theirs][-(weeks + 1):]
    if len(both) <= least:
        return None
    a0, b0 = both[0][1], both[0][2]
    return {"d": [x[0] for x in both], "a": [round(x[1] / a0 * 100, 2) for x in both], "b": [round(x[2] / b0 * 100, 2) for x in both]}
