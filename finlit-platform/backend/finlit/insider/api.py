"""Task #820 (A10): insider and SAST trades, served from insider_trade.

    GET /api/insider/{symbol}   one company's trades as filed, newest first: who (name and category as the form prints them), what (acquired or
                                disposed, how, the number of shares, the holding before and after), when, and the filing it came from
    GET /api/insider            the latest trades across companies (the newest filings first), and how much the reader has read

Public: the exchanges publish these disclosures, and the answer is the same for every visitor (Cache-Control public). The value is the one the
filer wrote; FinLit works out nothing from a price. Describes what was disclosed; never advises.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional, Sequence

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


def _unknown(text: Optional[str], allowed: Sequence[str]) -> List[str]:
    """The values in a comma list that are not known, as the visitor wrote them. Pure: tested."""
    known = {a.lower() for a in allowed}
    return [w.strip() for w in (text or "").split(",") if w.strip() and w.strip().lower() not in known]


BAD_CUT = 40                 # each unknown value is cut to this many characters in the 400 reply, and at most BAD_SHOWN are listed
BAD_SHOWN = 5


def _bad_text(bad: Sequence[str]) -> str:
    """The unknown values for the 400 reply: each cut short, a few listed, the rest counted. Pure: tested."""
    cut = [w if len(w) <= BAD_CUT else w[:BAD_CUT] + "…" for w in bad[:BAD_SHOWN]]
    return ", ".join(cut) + (f" and {len(bad) - BAD_SHOWN} more" if len(bad) > BAD_SHOWN else "")


def _list(text: Optional[str], allowed: Sequence[str]) -> Optional[List[str]]:
    """A comma list of known values, or None for no filter; an unknown value is refused (HTTP 400), never ignored. Pure: tested."""
    if text is None or not text.strip():
        return None
    bad = _unknown(text, allowed)
    if bad:
        raise ValueError(", ".join(bad))
    known = {a.lower(): a for a in allowed}
    return list(dict.fromkeys(known[w.strip().lower()] for w in text.split(",") if w.strip()))


# The filter (B3, 26 Dec 2026, for FinLit AI's pledge card, M9 Q16): applied in SQL before the LIMIT, so "the latest six promoter pledges" are
# the latest six there are, not the ones that happen to be among the latest 200 trades of any kind.
LATEST_SQL = (f"SELECT {COLS} FROM insider_trade t LEFT JOIN feed_items f ON f.id = t.feed_id "  # nosec B608: fixed column list
              "WHERE ($1::boolean IS NULL OR t.promoter = $1) AND ($2::text[] IS NULL OR t.how = ANY($2::text[])) "
              "AND ($3::text[] IS NULL OR t.mode IS NULL OR NOT (t.mode = ANY($3::text[]))) "
              "ORDER BY t.filed DESC, t.id DESC LIMIT $4")


@router.get("/api/insider")
async def latest(request: Request, limit: int = Query(50, ge=1, le=200), promoter: Optional[bool] = Query(None),
                 how: Optional[str] = Query(None, max_length=200), not_mode: Optional[str] = Query(None, max_length=200)) -> JSONResponse:
    """Public. The latest insider and SAST trades across companies, and what the reader has read so far. Optional filters, applied before the
    limit: promoter=1 (trades by the promoter and promoter group only), how=pledge,sale (the kinds, forms.HOWS) and not_mode=off market,inter-se
    transfer (modes left out, forms.MODES). The answer is the same for every visitor; the query string is part of the cache key."""
    from .forms import HOWS, MODES
    from .job import summary
    bad = _unknown(how, HOWS) + _unknown(not_mode, MODES)
    if bad:                                  # named from the query itself, never from an exception's text (CodeQL py/stack-trace-exposure)
        return JSONResponse({"error": "unknown value: " + _bad_text(bad)}, status_code=400)
    hows, modes = _list(how, HOWS), _list(not_mode, MODES)
    pool = request.app.state.store.pool
    async with pool.acquire() as conn:
        rs = await conn.fetch(LATEST_SQL, promoter, hows, modes, limit)
    out: Dict[str, Any] = {"rows": [row(dict(r)) for r in rs], "reader": await summary(pool), "note": NOTE}
    if promoter is not None or hows or modes:
        out["filter"] = {"promoter": promoter, "how": hows, "notMode": modes}
    return JSONResponse(out, headers=HEADERS)
