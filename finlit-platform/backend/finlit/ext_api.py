"""GET /api/ext/company/{symbol}: the one small answer the FinLit browser extension asks for, only when a person has selected a company name on a web page and pressed the
FinLit button (the glossary and the company list live inside the extension, so no other request is made).

Cheap on purpose: two indexed single-row reads, no on-demand report build, no view counting, no side effects, and the answer is kept in Redis for five minutes per
symbol and access level. Task #283 PR C (21 Nov 2026): FinLit Prism is FinLit's only company score (the FinLit IQ is retired). Gold and administrators get FinLit
Prism (the stored report's score, label and four parts, one more single-row read) with the key figures; the free showcase company is open to everyone the same way.
Every other plan, and a signed-out visitor, gets name, sector, price and market value and `locked: true` with the reason (FinLit Prism comes with a plan that has it).
`model` says what the card shows ("prism", or null when locked). The wording describes; it never advises.
Information only, not investment advice.
"""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any, Dict, Optional

from . import jsonx
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from .auth.entitlements import has, sees_all
from .auth.service import current
from .prism import PRISM_NAME, _PARTS, _num
from .search import QUOTES_SQL, _hydrate, _rec, quote_rows

router = APIRouter(prefix="/api/ext")
SYMBOL = re.compile(r"^[A-Z0-9&_.\-]{1,24}$")
TTL = 300
DISCLAIMER = "Describes the company's financial health from its filings and prices; not a recommendation. Information only, not investment advice."
LOCKED_WHY = f"{PRISM_NAME}, FinLit's only company score, comes with a plan that has it. Sign in or see plans on FinLit."
DETAIL_SQL = """SELECT name, sector, market_cap, pe, roe, debt_to_equity
                FROM scores WHERE symbol = $1 AND model = 'v1' ORDER BY (statement = 'consolidated') DESC, updated_at DESC LIMIT 1"""
NAME_SQL = "SELECT name, sector FROM companies WHERE symbol = $1"
PRISM_SQL = ("SELECT final, label, status, " + ", ".join(f"{_num('rating,parts,' + k)} AS p_{k}" for k in _PARTS)   # nosec B608: constant names only, the symbol is a bound value
             + " FROM prism_reports WHERE symbol = $1 ORDER BY (statement = 'consolidated') DESC LIMIT 1")
PRISM_PARTS = {"fundamental": "Growth & Profitability", "valuation": "Valuation", "quality": "Quality", "risk": "Safety index"}


def _n(v: Any, nd: int = 1) -> Optional[float]:
    return None if v is None else round(float(v), nd)


def prism_block(r: Any) -> Dict[str, Any]:
    """FinLit Prism for the card: its score, label and four parts from the stored report, or the reason there is none. A company the model did not rate shows no parts."""
    base: Dict[str, Any] = {"name": PRISM_NAME}
    if r is None:
        return {**base, "rated": False, "why": f"{PRISM_NAME} has not rated this company yet."}
    if r["status"] == "NOT RATED" or r["final"] is None:
        return {**base, "rated": False, "why": f"{PRISM_NAME} could not rate this company: the evidence is too thin."}
    return {**base, "rated": True, "score": _n(r["final"], 0), "label": (r["label"] or "").capitalize(), "provisional": r["status"] == "PROVISIONAL",
            "parts": [{"key": k, "label": PRISM_PARTS[k], "score": None if r[f"p_{k}"] is None else round(r[f"p_{k}"])} for k in _PARTS]}


async def build(request: Request, sym: str, level: str) -> Optional[Dict[str, Any]]:
    store = request.app.state.store
    showcase = set(request.app.state.settings.showcase_symbols)
    async with store.pool.acquire() as conn:
        q = await conn.fetchrow(QUOTES_SQL + " WHERE c.symbol = $1", sym)
        base = await conn.fetchrow(NAME_SQL, sym)
        d = await conn.fetchrow(DETAIL_SQL, sym)
        open_ = level == "gold" or sym in showcase       # FinLit Prism: Gold and administrators, and the free showcase company for everyone
        pz = await conn.fetchrow(PRISM_SQL, sym) if open_ else None
    if base is None:
        return None
    rows = quote_rows([_hydrate(_rec(q))], level, showcase) if q is not None else []
    price = rows[0][1] if rows else None
    change = rows[0][2] if rows else None
    when = rows[0][3] if rows else None
    out: Dict[str, Any] = {"symbol": sym, "name": (d and d["name"]) or base["name"], "sector": (d and d["sector"]) or base["sector"], "url": f"/stocks/{sym}",
                           "price": price, "changePct": change, "priceDate": when, "marketCapCr": _n(d["market_cap"], 0) if d else None, "locked": not open_,
                           "disclaimer": DISCLAIMER}
    out["model"] = "prism" if open_ else None
    if not open_:
        out["lockedWhy"] = LOCKED_WHY
        return out
    if d is not None:
        out["figures"] = {"pe": _n(d["pe"]), "roe": _n(d["roe"]), "debtToEquity": _n(d["debt_to_equity"], 2)}
    out["prism"] = prism_block(pz)
    return out


@router.get("/company/{symbol}")
async def company(request: Request, symbol: str):
    sym = symbol.strip().upper()
    if not SYMBOL.match(sym):
        return JSONResponse({"status": "not_found", "detail": "No such company."}, status_code=404)
    who = await current(request)
    level = "gold" if sees_all(who) or has(who.plan, "gold") else "silver" if has(who.plan, "silver") else "basic"   # silver and basic answer alike (no Prism)
    store = request.app.state.store
    key = f"ext:company:v2:{level}:{sym}"      # v2: task #283 PR C (no retired FinLit IQ)
    try:
        hit = await store.redis.get(key)
    except Exception:
        hit = None
    if hit:
        body = jsonx.loads(hit)
    else:
        body = await build(request, sym, level)
        if body is None:
            return JSONResponse({"status": "not_found", "detail": "No such company."}, status_code=404, headers={"Cache-Control": "public, max-age=300"})
        try:
            await store.redis.set(key, jsonx.dumps(body), ex=TTL)
        except Exception:   # nosec B110 - Redis down: answered from the database, just not kept
            pass
    body = {**body, "signedIn": bool(who.user_id)}      # never cached: it lets the card say "sign in" or "see plans", whichever is true for this person
    return JSONResponse(body, headers={"Cache-Control": "private, no-cache", "Vary": "Cookie"})
