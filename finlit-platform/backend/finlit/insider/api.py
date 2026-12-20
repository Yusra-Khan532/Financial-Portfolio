"""Task #820 (A10): insider and SAST trades, served from insider_trade.

    GET /api/insider/{symbol}   one company's trades as filed, newest first: who (name and category as the form prints them), what (acquired or
                                disposed, how, the number of shares, the holding before and after), when, and the filing it came from
    GET /api/insider            the latest trades across companies (the newest filings first), and how much the reader has read

Public: the exchanges publish these disclosures, and the answer is the same for every visitor (Cache-Control public). The value is the one the
filer wrote; FinLit works out nothing from a price. Describes what was disclosed; never advises.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, Optional

from fastapi import APIRouter, Path, Query, Request
from fastapi.responses import JSONResponse

router = APIRouter()

HEADERS = {"Cache-Control": "public, max-age=600"}
NOTE = ("Trades by a company's promoters, directors, key managerial persons and other insiders (SEBI's Form C), and changes in large holdings "
        "under the takeover regulations (Regulation 29), as filed with the exchange. Each row is checked by the form's own sum (held before "
        "plus or minus traded equals held after). They describe what was disclosed; they are not a recommendation. Information only, not "
        "investment advice.")
FORMS = {"pit_form_c": "Insider trade (Form C, Regulation 7(2) of SEBI's insider trading regulations)",
         "sast_29_1": "Holding crossed 5% (Regulation 29(1) of SEBI's takeover regulations)",
         "sast_29_2": "Change of 2% or more in a holding of 5% or more (Regulation 29(2) of SEBI's takeover regulations)"}
COLS = ("t.id, t.symbol, t.company, t.source, t.form, t.person, t.category, t.promoter, t.direction, t.how, t.mode, t.shares, t.value_rs, "
        "t.before_shares, t.before_pct, t.after_shares, t.after_pct, t.change_pct, t.trade_from, t.trade_to, t.intimated, t.filed, t.checked, "
        "f.link")


def _num(v) -> Optional[float]:
    return float(v) if v is not None else None


def _day(v) -> Optional[str]:
    return v.isoformat() if isinstance(v, date) else None


def row(r: Dict[str, Any]) -> Dict[str, Any]:
    return {"id": r["id"], "symbol": r["symbol"], "company": r["company"], "form": r["form"], "formName": FORMS.get(r["form"], r["form"]),
            "person": r["person"], "category": r["category"], "promoter": r["promoter"], "direction": r["direction"], "how": r["how"],
            "mode": r["mode"], "shares": r["shares"], "valueRs": _num(r["value_rs"]), "beforeShares": r["before_shares"],
            "beforePct": _num(r["before_pct"]), "afterShares": r["after_shares"], "afterPct": _num(r["after_pct"]),
            "changePct": _num(r["change_pct"]), "tradeFrom": _day(r["trade_from"]), "tradeTo": _day(r["trade_to"]),
            "intimated": _day(r["intimated"]), "filed": _day(r["filed"]), "checked": r["checked"], "source": r["source"], "link": r["link"]}


async def for_symbol(pool, symbol: str, limit: int = 50) -> Dict[str, Any]:
    async with pool.acquire() as conn:
        rs = await conn.fetch(f"SELECT {COLS} FROM insider_trade t LEFT JOIN feed_items f ON f.id = t.feed_id "  # nosec B608: fixed column list
                              "WHERE t.symbol = $1 ORDER BY t.filed DESC, t.id DESC LIMIT $2", symbol, limit)
        tot = await conn.fetchrow("SELECT count(*) AS n, min(filed) AS since FROM insider_trade WHERE symbol = $1", symbol)
    return {"symbol": symbol, "rows": [row(dict(r)) for r in rs], "total": tot["n"], "since": _day(tot["since"]), "note": NOTE}


@router.get("/api/insider/{symbol}")
async def company(request: Request, symbol: str = Path(..., pattern=r"^[A-Za-z0-9&\-_.]{1,30}$"),
                  limit: int = Query(50, ge=1, le=200)) -> JSONResponse:
    """Public. One company's insider and SAST trades as filed, newest first."""
    return JSONResponse(await for_symbol(request.app.state.store.pool, symbol.upper(), limit), headers=HEADERS)


@router.get("/api/insider")
async def latest(request: Request, limit: int = Query(50, ge=1, le=200)) -> JSONResponse:
    """Public. The latest insider and SAST trades across companies, and what the reader has read so far."""
    from .job import summary
    pool = request.app.state.store.pool
    async with pool.acquire() as conn:
        rs = await conn.fetch(f"SELECT {COLS} FROM insider_trade t LEFT JOIN feed_items f ON f.id = t.feed_id "  # nosec B608: fixed column list
                              "ORDER BY t.filed DESC, t.id DESC LIMIT $1", limit)
    return JSONResponse({"rows": [row(dict(r)) for r in rs], "reader": await summary(pool), "note": NOTE}, headers=HEADERS)
