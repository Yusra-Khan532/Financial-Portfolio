"""Task #885 (A8): order wins, served from order_win.

    GET /api/orders/{symbol}    one company's order wins as filed, newest first: the order's value, currency and unit, counterparty, scope and
                                execution period where the filing states them, each with its quote, and the filing's date and exchange link;
                                each blank with its reason
    GET /api/orders             the latest order wins across companies, or of one industry or sector (?industry=, words of FinLit's industry
                                or sector name), and how much the reader has read

Public: the exchanges publish these filings, and the answer is the same for every visitor and every plan (Cache-Control public), like
/api/insider. Every figure is the filing's own; FinLit estimates nothing and converts no currency. Describes what was filed; never advises.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, Optional

from fastapi import APIRouter, Path, Query, Request
from fastapi.responses import JSONResponse

router = APIRouter()

HEADERS = {"Cache-Control": "public, max-age=600"}
NOTE = ("Orders a company says it has won, as filed with the exchange, read by FinLit's rules from the filing's own subject and opening text. "
        "A figure is shown only where the filing states it, with the words it came from; a blank says why. FinLit estimates nothing and converts "
        "no currency. It describes what was filed; it is not a recommendation. Information only, not investment advice.")
COLS = ("o.id, o.feed_id, o.symbol, coalesce(o.company, c.name) AS company, c.industry, c.sector, o.filed, o.link, o.category, o.subject, o.value_num, "
        "o.value_unit, o.value_currency, o.value_cr, o.value_qualifier, o.value_basis, o.value_text, o.value_quote, o.value_source, o.value_why, "
        "o.value_currency_why, o.value_cr_why, o.value_class, o.value_class_quote, o.book_num, o.book_unit, o.book_currency, o.book_cr, o.book_text, "
        "o.book_quote, o.book_why, o.counterparty, o.counterparty_quote, o.counterparty_why, o.scope, o.scope_quote, o.scope_why, o.period, "
        "o.period_quote, o.period_why, o.text_read")
FROM = "FROM order_win o LEFT JOIN companies c ON c.symbol = o.symbol WHERE o.status = 'order'"


def _num(v) -> Optional[float]:
    return float(v) if v is not None else None


def _day(v) -> Optional[str]:
    return v.isoformat() if isinstance(v, date) else None


def row(r: Dict[str, Any]) -> Dict[str, Any]:
    """One order win for the reader: each stated figure with its quote, each blank with its reason (pure: tested)."""
    value = None
    if r["value_num"] is not None:
        value = {"amount": _num(r["value_num"]), "unit": r["value_unit"], "currency": r["value_currency"], "asWritten": r["value_text"],
                 "qualifier": r["value_qualifier"], "taxBasis": r["value_basis"], "inRupeesCrore": _num(r["value_cr"]), "quote": r["value_quote"],
                 "quoteFrom": r["value_source"]}
        if r["value_currency_why"]:
            value["currencyWhy"] = r["value_currency_why"]
        if r["value_cr_why"]:
            value["inRupeesCroreWhy"] = r["value_cr_why"]
    book = None
    if r["book_num"] is not None:
        book = {"amount": _num(r["book_num"]), "unit": r["book_unit"], "currency": r["book_currency"], "asWritten": r["book_text"],
                "inRupeesCrore": _num(r["book_cr"]), "quote": r["book_quote"]}

    def part(name: str) -> Dict[str, Any]:
        return {"text": r[name], "quote": r[f"{name}_quote"]} if r[name] else {"text": None, "why": r[f"{name}_why"]}

    out = {"symbol": r["symbol"], "company": r["company"], "industry": r.get("industry"), "filed": _day(r["filed"]), "link": r["link"],
           "category": r["category"], "subject": r["subject"], "value": value, "counterparty": part("counterparty"), "scope": part("scope"),
           "executionPeriod": part("period"), "orderBook": book, "textRead": r["text_read"]}
    if value is None:
        out["valueWhy"] = r["value_why"]
    if r["value_class"]:
        out["sizeClass"] = {"text": r["value_class"], "quote": r["value_class_quote"],
                            "note": "the company's own size class for the order, as printed; FinLit does not turn it into a figure"}
    if book is None:
        out["orderBookWhy"] = r["book_why"]
    return out


async def for_symbol(pool, symbol: str, limit: int = 20) -> Dict[str, Any]:
    async with pool.acquire() as conn:
        rs = await conn.fetch(f"SELECT {COLS} {FROM} AND o.symbol = $1 ORDER BY o.filed DESC, o.id DESC LIMIT $2",  # nosec B608: fixed text
                              symbol, limit)
        tot = await conn.fetchrow("SELECT count(*) AS n, count(value_num) AS valued, min(filed) AS since FROM order_win "
                                  "WHERE symbol = $1 AND status = 'order'", symbol)
    return {"symbol": symbol, "rows": [row(dict(r)) for r in rs], "total": tot["n"], "withValue": tot["valued"], "since": _day(tot["since"]),
            "note": NOTE}


async def latest(pool, industry: Optional[str] = None, limit: int = 30) -> Dict[str, Any]:
    from .job import summary
    words = " ".join((industry or "").split())[:80]
    async with pool.acquire() as conn:
        if words:
            pat = "%" + words.replace("\\", "").replace("%", "").replace("_", " ") + "%"
            rs = await conn.fetch(f"SELECT {COLS} {FROM} AND (c.industry ILIKE $1 OR c.sector ILIKE $1) "  # nosec B608: fixed text, the words a parameter
                                  "ORDER BY o.filed DESC, o.id DESC LIMIT $2", pat, limit)
        else:
            rs = await conn.fetch(f"SELECT {COLS} {FROM} ORDER BY o.filed DESC, o.id DESC LIMIT $1", limit)  # nosec B608: fixed text
    out: Dict[str, Any] = {"rows": [row(dict(r)) for r in rs], "reader": await summary(pool), "note": NOTE}
    if words:
        out["industry"] = words
        if not rs:
            out["why"] = (f"No order win is held for a company whose FinLit industry or sector names \"{words}\" (the words may not match FinLit's "
                          "industry names, or no such company has filed one since the reader started).")
    return out


@router.get("/api/orders/{symbol}")
async def company(request: Request, symbol: str = Path(..., pattern=r"^[A-Za-z0-9&\-_.]{1,30}$"),
                  limit: int = Query(20, ge=1, le=100)) -> JSONResponse:
    """Public. One company's order wins as filed, newest first."""
    return JSONResponse(await for_symbol(request.app.state.store.pool, symbol.upper(), limit), headers=HEADERS)


@router.get("/api/orders")
async def across(request: Request, industry: Optional[str] = Query(None, max_length=80), limit: int = Query(30, ge=1, le=100)) -> JSONResponse:
    """Public. The latest order wins across companies, or of one industry or sector, and what the reader has read so far."""
    return JSONResponse(await latest(request.app.state.store.pool, industry, limit), headers=HEADERS)
