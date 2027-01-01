"""The all-IPOs table and the IPO report, served from ipo_gmp (finlit/ipogmp.py, finlit/iporecord.py, finlit/iponse.py) and our own daily prices.

    GET /api/ipos/history          every IPO on record, current and past, one light row each (the table filters, sorts and searches in the browser)
    GET /api/ipos/record/{id}      one IPO in full: the row above plus issue terms, reservation, timetable, offer documents, subscription by category,
                                   bids at each price, GMP log, key figures, restated financials, objects of the issue, issue expenses and the anchor book

Arithmetic only: listing gain = (listing price - issue price) / issue price; listing-day close and the latest close come from our own daily prices (the
exchange's closes), return since IPO = (latest close - issue price) / issue price. Each source is named in the response. Describes; never advises.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Path, Request
from fastapi.responses import Response

from .ipogmp import SOURCE_NAME, SOURCE_URL, verdict

router = APIRouter()
log = logging.getLogger("finlit.ipoapi")
IST = timezone(timedelta(hours=5, minutes=30))
QUOTE_FALLBACK_DAYS = 365   # the nightly quote stands in for our daily closes only this long after listing (it is not split-adjusted)
# Days after the bidding closed with no listing date: the issue leaves "Closed, listing soon" and is shown as "Not listed" (task #329, developer file 29:
# four issues had read "listing soon" for two months; an issue normally lists within a week of its close). One rule for the calendar and the table.
NOT_LISTED_AFTER = 15

SOURCES = {
    "issue": {"name": SOURCE_NAME, "url": SOURCE_URL, "what": "Issue details, reservation, timetable, offer documents, overall subscription, GMP and figures from the offer document"},
    "nse": {"name": "NSE", "url": "https://www.nseindia.com/market-data/all-upcoming-issues-ipo", "what": "Subscription by investor category and bids at each price (consolidated book)"},
    "prices": {"name": "FinLit daily prices", "url": None, "what": "Listing-day close and latest close"},
}

ROWS_SQL = """SELECT g.ig_id, g.url, g.name, g.nse, g.bse, g.isin, g.board, g.sector, g.issue_price, g.listing_price, g.listing_date, g.subscription,
    g.issue_size_cr, g.gmp, g.gmp_pct, g.listing_pct, g.listed, g.open_date, g.close_date, g.fetched_at,
    g.detail -> 'issue' AS issue, g.day1_open, g.day1_high, g.day1_low, g.day1_close, g.day1_src, g.last_px, g.last_px_date, g.last_px_src, g.ca_factor, g.detail -> 'timetable' AS tt, g.nse_book -> 'categories' AS cats,
    lc.open AS listing_open, lc.close AS listing_close, NULL::numeric AS last_close, NULL::date AS last_day,
    COALESCE(cn.symbol, cs.symbol, cb.symbol) AS page_symbol, q.price AS quote_price, q.traded_at AS quote_at
    FROM ipo_gmp g
    -- one indexed lookup per issue (its listing day in our daily prices, for the adjustment factor). The latest close is the exchange file's
    -- (last_px, every listed issue): the per-issue 'newest day' lookup in our daily prices made this list slow enough to time out (22 Nov 2026)
    LEFT JOIN price_daily lc ON lc.symbol = g.nse AND lc.day = g.listing_date AND g.listed
    LEFT JOIN listing_quotes q ON q.symbol = g.nse AND g.listed
    -- the issue's company page (27 Dec 2026): by its NSE symbol; else by its BSE code, which is a BSE-only company's own symbol (545054); else the one
    -- company that carries that BSE code (renamed since the issue: Barbeque Nation is UFBL). A code two companies carry names neither.
    LEFT JOIN companies cn ON cn.symbol = g.nse
    LEFT JOIN companies cs ON cs.symbol = g.bse
    LEFT JOIN (SELECT bse_code, min(symbol) AS symbol FROM companies WHERE bse_code <> '' GROUP BY bse_code HAVING count(*) = 1) cb ON cb.bse_code = g.bse
    WHERE ($1::int IS NULL OR g.ig_id = $1)
    ORDER BY COALESCE(g.open_date, g.listing_date) DESC NULLS LAST, g.ig_id DESC"""
FULL_SQL = "SELECT detail, nse_book, nse_checked_at, history FROM ipo_gmp WHERE ig_id = $1"


def _f(v: Any) -> Optional[float]:
    return float(v) if v is not None else None


def _j(v: Any) -> Any:
    return json.loads(v) if isinstance(v, str) else v


def pct(a: Optional[float], b: Optional[float]) -> Optional[float]:
    """(a - b) / b in percent, rounded to 0.01."""
    return round((a - b) / b * 100, 2) if a is not None and b else None


def adjustment(our_open: Optional[float], listing_price: Optional[float]) -> Optional[float]:
    """Our daily prices are adjusted for later splits and bonuses; the issue and listing prices are not. The listing-day open in our prices against the
    listing price the exchange set gives the factor (1.0 when nothing has been adjusted; 0.5 after a 1:1 bonus or a 2-for-1 split). Within 2% it is 1.0
    (rounding and the odd revised open); None when either figure is missing, and then our closes are used against the issue price as they are."""
    if not our_open or not listing_price:
        return None
    k = our_open / listing_price
    if abs(k - 1) <= 0.02:
        return 1.0
    return k if k < 1 else None        # adjustments only ever lower past prices: a higher open is a data mismatch, not an adjustment


def status(listed: bool, withdrawn: bool, open_d: Optional[date], close_d: Optional[date], today: date, listing_d: Optional[str] = None) -> str:
    """Where an issue stands. A closed issue with no listing date is "not_listed" from NOT_LISTED_AFTER days after its close."""
    if withdrawn:
        return "withdrawn"
    if listed:
        return "listed"
    if open_d and today < open_d:
        return "upcoming"
    if open_d and close_d and open_d <= today <= close_d:
        return "open"
    if close_d and today > close_d:
        return "not_listed" if not listing_d and (today - close_d).days >= NOT_LISTED_AFTER else "closed"
    return "upcoming"


def row(r: Dict[str, Any], today: date) -> Dict[str, Any]:
    """One IPO as a table row."""
    iss, tt = _j(r["issue"]) or {}, _j(r["tt"]) or {}
    cats = {c["key"]: c["times"] for c in (_j(r["cats"]) or []) if isinstance(c, dict) and c.get("key")}
    issue = _f(r["issue_price"])
    # The listing price: the exchange's own open on the listing date when we have its file (InvestorGain's figure is the fallback: it is occasionally
    # wrong, e.g. Waterways Leisure Tourism, ₹500 there against NSE's ₹681 open)
    lp = _f(r.get("day1_open")) or _f(r["listing_price"])
    lpct = pct(lp, issue) if r.get("day1_open") else _f(r["listing_pct"])
    last, lclose = _f(r["last_close"]), _f(r["listing_close"])
    last_day = r["last_day"]
    k = adjustment(_f(r["listing_open"]), lp)
    base = issue * k if issue and k else issue          # the issue price in the same terms as our (split- and bonus-adjusted) daily prices
    since_base = base
    # The first-day close: the exchange's own file for the listing date (as traded, so it compares directly with the issue price); else our daily closes
    d1 = _f(r.get("day1_close"))
    lclose_pct = pct(d1, issue) if d1 else pct(lclose, base)
    lclose = d1 or lclose
    # No daily closes of our own: the newest close in the exchange's file, else the nightly quote, but only for an issue that listed within the last
    # year (neither is adjusted for splits and bonuses, which are rare in a share's first year; older issues need our adjusted daily history)
    recent = bool(r["listing_date"]) and (today - r["listing_date"]).days <= QUOTE_FALLBACK_DAYS
    # The exchange file's close is used when it is newer than our daily closes (ours can lag a few days for some shares) or when we have none, provided it
    # compares like with like: the issue listed within a year, or our own history shows no split or bonus since listing (factor 1.0)
    # NSE's corporate actions give the split and bonus factor since listing for issues we hold no adjusted history for (BSE-only issues have none)
    ca = _f(r.get("ca_factor"))
    bhav_newer = r.get("last_px") and r.get("last_px_date") and (last_day is None or r["last_px_date"] > last_day)
    if bhav_newer and (recent or k == 1.0 or ca is not None):
        last, last_day = _f(r["last_px"]), r.get("last_px_date")
        since_base = issue * ca if issue and ca else issue
    elif last is None and recent and r.get("quote_price"):
        last, since_base = _f(r["quote_price"]), issue
        qa = r.get("quote_at")
        last_day = qa.astimezone(IST).date() if qa else None
    day1 = {"open": _f(r.get("day1_open")), "high": _f(r.get("day1_high")), "low": _f(r.get("day1_low")), "close": d1, "source": r.get("day1_src")} if d1 else None
    st = status(bool(r["listed"]), bool(iss.get("withdrawn")), r["open_date"], r["close_date"], today, (r["listing_date"].isoformat() if r["listing_date"] else None) or tt.get("listing"))
    return {
        "id": r["ig_id"], "name": r["name"], "symbol": r["nse"] or r["bse"], "nse": r["nse"], "bse": r["bse"], "board": r["board"], "sector": r["sector"],
        "exchanges": iss.get("exchanges") or [], "kind": iss.get("kind"), "status": st,
        "openDate": r["open_date"].isoformat() if r["open_date"] else None, "closeDate": r["close_date"].isoformat() if r["close_date"] else None,
        "listingDate": r["listing_date"].isoformat() if r["listing_date"] else (tt.get("listing") if st in ("upcoming", "open", "closed") else None),
        "priceLow": iss.get("priceLow"), "priceHigh": iss.get("priceHigh"), "issuePrice": issue, "lotSize": iss.get("lotSize"), "minAmount": iss.get("minAmount"),
        "issueSizeCr": _f(r["issue_size_cr"]) if not iss.get("totalCr") else iss.get("totalCr"), "freshCr": iss.get("freshCr"), "ofsCr": iss.get("ofsCr"),
        "subscription": _f(r["subscription"]), "subQib": cats.get("qib"), "subNii": cats.get("nii"), "subRetail": cats.get("retail"),
        "gmp": _f(r["gmp"]), "gmpPct": _f(r["gmp_pct"]), "listingPrice": lp if r["listed"] else None, "listingPct": lpct if r["listed"] else None,
        "listingClose": lclose, "listingClosePct": lclose_pct, "day1": day1, "lastClose": last, "lastDay": last_day.isoformat() if last_day else None,
        "companyPage": bool(r.get("page_symbol")), "companySymbol": r.get("page_symbol"), "sinceIpoPct": pct(last, since_base), "adjustedBy": round(k, 4) if k and k != 1.0 else None, "verdict": verdict(_f(r["gmp_pct"]), lpct) if r["listed"] else None,
    }


def _today() -> date:
    return datetime.now(IST).date()


HISTORY_TTL_S = 300
# what the sources have given so far (for checking the data jobs from outside)
COVERAGE_SQL = """SELECT count(*) FILTER (WHERE listed) AS listed, count(*) FILTER (WHERE day1_close IS NOT NULL) AS day1,
    count(*) FILTER (WHERE last_px IS NOT NULL) AS "lastClose", count(*) FILTER (WHERE bse_ticker IS NOT NULL) AS "bseTickers",
    count(*) FILTER (WHERE ca_checked_at IS NOT NULL AND nse IS NOT NULL) AS "caCheckedNse", count(*) FILTER (WHERE ca_checked_at IS NOT NULL AND nse IS NULL) AS "caCheckedBse",
    count(*) FILTER (WHERE ca_factor IS NOT NULL AND nse IS NULL) AS "caFactorBse", count(*) FILTER (WHERE nse_book IS NOT NULL) AS "nseBooks" FROM ipo_gmp"""
_history: Dict[str, Any] = {"t": 0.0, "body": None, "task": None}


async def _build_history(store) -> str:
    """The list as the JSON text it is sent as (about 1,600 rows)."""
    async with store.pool.acquire() as conn:
        rs = [dict(x) for x in await conn.fetch(ROWS_SQL, None)]
        newest = await conn.fetchval("SELECT max(fetched_at) FROM ipo_gmp")
        cov = dict(await conn.fetchrow(COVERAGE_SQL))
        from .flows import get_meta
        cov["lastPricesRun"] = await get_meta(conn, "ipo-prices:last")
    today = _today()
    body = {"items": [row(x, today) for x in rs], "coverage": cov, "asOf": today.isoformat(), "updatedAt": newest.isoformat() if newest else None, "sources": SOURCES,
            "note": "GMP (grey market premium) is an informal, unofficial grey-market price, as InvestorGain recorded it; it is not an exchange figure."}
    return json.dumps(body, default=str)


async def _refresh_history(store) -> None:
    try:
        _history.update(t=time.monotonic(), body=await _build_history(store))
    except Exception:
        log.warning("all-IPOs list not rebuilt; the previous copy is kept", exc_info=True)
    finally:
        _history["task"] = None


# ------------------------------------------------------------------------------------------------ the IPO records the crawler page reads (task #757)
# The crawler page of one IPO (/ipo/<id>, finlit/web.py) read its record with two statements per page, kept ten minutes in one process. A crawler opens
# each of about 2,200 IPO pages once, so every page was a database round trip; on 13-14 Dec and 18 Dec 2026, while rolling deploys loaded the server,
# those statements passed the 10 s web limit and Google counted 21 IPO pages as server errors (503 after 25-55 s). Now one copy of every IPO's public
# record (the same two statements, run once for all issues) is kept in this process and read from memory. Older than RECORDS_TTL_S it is rebuilt in the
# background while the current copy keeps answering; a failed rebuild keeps the copy. An id not in the copy (a brand-new issue, or a made-up number)
# is looked up on its own, as before. Public data only (the IPO table); nothing per visitor. About 2,200 rows.
RECORDS_TTL_S = 600                     # the same freshness as the per-page copy it replaces (ten minutes); the IPO data jobs run every 30 minutes
MORE_SQL = ("SELECT detail -> 'people' AS people, detail -> 'objects' AS objects, detail -> 'company' AS company, detail -> 'documents' AS documents "
            "FROM ipo_gmp WHERE ig_id = $1")
MORE_ALL_SQL = ("SELECT ig_id, detail -> 'people' AS people, detail -> 'objects' AS objects, detail -> 'company' AS company, detail -> 'documents' AS documents "
                "FROM ipo_gmp")
_records: Dict[str, Any] = {"t": 0.0, "rows": None, "more": None, "task": None, "lock": None}


def page_record(r: Dict[str, Any], more: Optional[Dict[str, Any]], today: date) -> Dict[str, Any]:
    """The record the crawler page of one IPO renders: the IPO report's row plus the offer document's details (task #665, part 8)."""
    rec = row(dict(r), today)
    m = dict(more) if more else {}
    rec["more"] = {"issue": _j(r["issue"]) or {}, "timetable": _j(r["tt"]) or {}, **{k: _j(m.get(k)) for k in ("people", "objects", "company", "documents")}}
    return rec


async def _build_records(store) -> tuple:
    async with store.pool.acquire() as conn:
        rows = {x["ig_id"]: dict(x) for x in await conn.fetch(ROWS_SQL, None)}
        more = {x["ig_id"]: dict(x) for x in await conn.fetch(MORE_ALL_SQL)}
    return rows, more


async def _refresh_records(store) -> None:
    try:
        rows, more = await _build_records(store)
        _records.update(t=time.monotonic(), rows=rows, more=more)
    except Exception:
        log.warning("IPO records for the crawler pages not rebuilt; the previous copy is kept", exc_info=True)
    finally:
        _records["task"] = None


async def held_rows(store, wait: bool = True) -> Optional[Dict[int, Dict[str, Any]]]:
    """Every IPO's stored row by its id, from the copy in memory (built once, then rebuilt in the background). None when there is no copy: the build
    failed, or `wait` is False and the build has only been started (task #921: the list of years on /ipo never keeps the page waiting)."""
    if _records["rows"] is None and not wait:
        if not _records.get("task"):
            _records["task"] = asyncio.create_task(_refresh_records(store))
    elif _records["rows"] is None:
        if _records["lock"] is None:
            _records["lock"] = asyncio.Lock()
        async with _records["lock"]:            # many crawler requests at once after a restart: one build
            if _records["rows"] is None and _records.get("task"):      # one is already running, started for the list of years on /ipo
                await _records["task"]
            if _records["rows"] is None:
                try:
                    rows, more = await _build_records(store)
                    _records.update(t=time.monotonic(), rows=rows, more=more)
                except Exception:
                    log.warning("IPO records for the crawler pages not built; this page is looked up on its own", exc_info=True)
    elif time.monotonic() - _records["t"] >= RECORDS_TTL_S and not _records.get("task"):
        _records["task"] = asyncio.create_task(_refresh_records(store))
    return _records["rows"]


async def crawler_record(store, ig_id: int) -> Optional[Dict[str, Any]]:
    """One IPO's record for its crawler page, None when there is no such IPO. Read from the copy of every IPO's record (held_rows); an id the copy does
    not hold is looked up on its own, so a new issue has its page before the next rebuild."""
    rows = await held_rows(store)
    if rows is not None and ig_id in rows:
        return page_record(rows[ig_id], (_records["more"] or {}).get(ig_id), _today())
    async with store.pool.acquire() as conn:
        r = await conn.fetchrow(ROWS_SQL, ig_id)
        more = await conn.fetchrow(MORE_SQL, ig_id) if r else None
    return page_record(dict(r), dict(more) if more else None, _today()) if r else None


@router.get("/api/ipos/history")
async def history(request: Request) -> Response:
    """Public. Every IPO on record as a light row, newest first. Sent from the copy in memory: once it is older than five minutes, it is rebuilt in the
    background and the current copy is sent meanwhile, so a visitor never waits for a rebuild (3-6 s under load, 27 Nov 2026) except right after the
    server starts. The data jobs run every 30 minutes, so the copy is never far behind."""
    headers = {"Cache-Control": "public, max-age=600"}
    store = request.app.state.store
    if _history["body"] is None:
        _history.update(t=time.monotonic(), body=await _build_history(store))
    elif time.monotonic() - _history["t"] >= HISTORY_TTL_S and not _history.get("task"):
        _history["task"] = asyncio.create_task(_refresh_history(store))
    return Response(_history["body"], media_type="application/json", headers=headers)


@router.get("/api/ipos/record/{ig_id}")
async def record(request: Request, ig_id: int = Path(..., ge=1, le=10_000_000)) -> Response:
    """Public. One IPO in full."""
    async with request.app.state.store.pool.acquire() as conn:
        r = await conn.fetchrow(ROWS_SQL, ig_id)
        full = await conn.fetchrow(FULL_SQL, ig_id)
    if not r or not full:
        raise HTTPException(status_code=404, detail="No IPO with that id")
    base = row(dict(r), _today())
    det = _j(full["detail"]) or {}
    body = {**base, "url": r["url"], "isin": r["isin"], "detail": det or None, "nseBook": _j(full["nse_book"]),
            "bookAskedAt": full["nse_checked_at"].isoformat() if full["nse_checked_at"] else None, "gmpHistory": _j(full["history"]) or [],
            "updatedAt": r["fetched_at"].isoformat() if r["fetched_at"] else None, "sources": SOURCES,
            "note": "GMP (grey market premium) is an informal, unofficial grey-market price, as InvestorGain recorded it; it is not an exchange figure."}
    return Response(json.dumps(body, default=str), media_type="application/json", headers={"Cache-Control": "public, max-age=600"})


# ------------------------------------------------------------------------------------------------ the IPO calendar, completed from the IPO record
# The calendar's rows come from FinEdge, whose feed leaves out lot size, sector, listing date and listing price (so a listed issue read "Closed") and most
# details. Each calendar row is matched to its IPO record (NSE symbol or BSE code, else the same name with bidding opening within a week), and only what the
# calendar row lacks is filled in. The record id is added, so the calendar can open the IPO report.
CAL_RECORDS_SQL = """SELECT ig_id, name, nse, bse, board, sector, issue_price, listing_price, listing_date, subscription, issue_size_cr, gmp, gmp_pct, listed,
    history -> -1 ->> 't' AS gmp_at, open_date, close_date, day1_open, day1_close, detail, nse_book FROM ipo_gmp WHERE open_date IS NULL OR open_date > current_date - 400"""


def _norm(name: Optional[str]) -> str:
    n = re.sub(r"[^a-z0-9 ]", " ", (name or "").lower())
    n = re.sub(r"\b(limited|ltd|ipo|india|the|pvt|private|co|company)\b", " ", n)
    return re.sub(r"\s+", " ", n).strip()


def match(cal: Dict[str, Any], recs: List[Dict[str, Any]], by_sym: Dict[str, Dict[str, Any]], by_name: Dict[str, List[Dict[str, Any]]]) -> Optional[Dict[str, Any]]:
    sym = (cal.get("symbol") or "").upper()
    if sym and sym in by_sym:
        return by_sym[sym]
    cands = by_name.get(_norm(cal.get("name")), [])
    od = cal.get("openDate")
    for r in cands:
        if not od or not r.get("open_date") or abs((r["open_date"] - date.fromisoformat(od)).days) <= 7:
            return r
    return None


def subscribed(cal: Dict[str, Any], r: Dict[str, Any], book: Dict[str, Any], today: date) -> tuple:
    """(times subscribed for a calendar row, whether the IPO record's figure replaced the feed's). The feed (FinEdge) stops at an early figure of the bidding
    days: Carlsberg India 1.68 against a final 64.75 (task #931). Once bidding has closed the record's figure is the final one and wins, when it has a real
    one. While bidding is open the count only grows, so the higher of the two is the newer reading. The categories follow the overall figure they belong to."""
    sub = {k: v for k, v in ((cal.get("details") or {}).get("subscription") or {}).items()}
    cats = {{"employee": "employees", "shareholder": "shareholders"}.get(c.get("key"), c.get("key")): c.get("times") for c in book.get("categories") or []
            if c.get("key") in ("qib", "nii", "retail", "employee", "shareholder") and c.get("times") is not None}
    ours, theirs, close = _f(r.get("subscription")), sub.get("overall"), cal.get("closeDate")
    closed = bool(close) and date.fromisoformat(close) < today
    if ours and (closed or theirs is None or ours > theirs):
        moved = theirs is not None and abs(ours - theirs) > 0.02 * ours
        return {**({} if moved else sub), **cats, "overall": ours}, moved
    if closed and theirs == 0:
        sub.pop("overall")                        # nothing recorded, not "no bids"
    elif theirs is None and ours is not None and not closed:
        sub["overall"] = ours                     # a real 0 on the first day
    return {**cats, **{k: v for k, v in sub.items() if v is not None}}, False


def complete(cal: Dict[str, Any], r: Dict[str, Any], today: date) -> Dict[str, Any]:
    """One calendar row with the gaps filled from its IPO record."""
    det = _j(r.get("detail")) or {}
    iss, tt, ppl, docs = det.get("issue") or {}, det.get("timetable") or {}, det.get("people") or {}, det.get("documents") or {}
    book = _j(r.get("nse_book")) or {}
    f = _f
    out = dict(cal)
    out["recordId"] = r["ig_id"]
    out["sector"] = cal.get("sector") or r.get("sector") or (det.get("company") or {}).get("sector")
    out["lotSize"] = cal.get("lotSize") or (int(iss["lotSize"]) if iss.get("lotSize") else None)
    # The whole issue, as the offer document counts it, comes first: the calendar feed's size leaves out the anchor (and market maker) portion
    # (Carlsberg India: 2,570.96 there against 3,672.80; Conceptia Technologies: 15.11 against 26,01,600 shares at Rs 81 = 21.07)
    out["issueSizeCr"] = iss.get("totalCr") or f(r.get("issue_size_cr")) or cal.get("issueSizeCr")
    out["priceLow"] = cal.get("priceLow") or iss.get("priceLow")
    out["priceHigh"] = cal.get("priceHigh") or iss.get("priceHigh")
    if r.get("listed"):
        ld = r.get("listing_date")
        out["listingDate"] = cal.get("listingDate") or (ld.isoformat() if ld else None)
        out["listingPrice"] = cal.get("listingPrice") or f(r.get("day1_open")) or f(r.get("listing_price"))
        if out["listingDate"] and out.get("status") == "closed" and date.fromisoformat(out["listingDate"]) <= today:
            out["status"] = "listed"
    elif not cal.get("listingDate") and tt.get("listing"):
        out["listingDate"] = tt["listing"]
    d = dict(cal.get("details") or {})
    sub, moved = subscribed(cal, r, book, today)
    d.pop("subscription", None)
    if sub:
        d["subscription"] = sub
    if moved and "subscribed" in (cal.get("note") or "").lower():
        out["note"] = None                        # the feed's own line repeats its early figure ("Live · Subscribed 1.68x")
    fill = {"issueType": iss.get("kind"), "exchange": iss.get("exchanges") or None, "registrar": ppl.get("registrar"), "leadManagers": ppl.get("leadManagers") or None,
            "allotmentDate": tt.get("allotment"), "refundDate": tt.get("refunds"), "creditDate": tt.get("credit"), "faceValue": iss.get("faceValue"),
            "issuePrice": iss.get("issuePrice") if r.get("listed") or (cal.get("status") == "closed") else None, "freshIssueCr": iss.get("freshCr"), "ofsCr": iss.get("ofsCr"),
            "promoterPrePct": iss.get("promoterPre"), "promoterPostPct": iss.get("promoterPost")}
    for k, v in fill.items():
        if d.get(k) in (None, "", []) and v not in (None, "", []):
            d[k] = v
    dd = {k: v for k, v in (d.get("docs") or {}).items() if v}
    for k in ("drhp", "rhp", "prospectus"):
        if not dd.get(k) and docs.get(k):
            dd[k] = docs[k]
    if dd:
        d["docs"] = dd
    if r.get("gmp") is not None and r.get("gmp_pct") is not None:
        d["gmp"] = {"rupees": f(r["gmp"]), "pct": f(r["gmp_pct"]), "source": SOURCE_NAME, **({"asOf": r["gmp_at"]} if r.get("gmp_at") else {})}
    out["details"] = d
    return out


def settle(items: List[Dict[str, Any]], today: date) -> List[Dict[str, Any]]:
    """The calendar's "closed" issues that are NOT_LISTED_AFTER days or more past their close with no listing date become "not_listed": they leave
    "Closed, listing soon" (and its count) and show as Not listed in the list of every IPO (task #329). Run after the rows are completed from the IPO
    record, which may have found a listing or a listing date."""
    for it in items:
        cd = it.get("closeDate")
        if it.get("status") == "closed" and not it.get("listingDate") and cd and (today - date.fromisoformat(cd)).days >= NOT_LISTED_AFTER:
            it["status"] = "not_listed"
    return items


async def complete_calendar(conn, items: List[Dict[str, Any]], today: date) -> List[Dict[str, Any]]:
    recs = [dict(x) for x in await conn.fetch(CAL_RECORDS_SQL)]
    by_sym: Dict[str, Dict[str, Any]] = {}
    by_name: Dict[str, List[Dict[str, Any]]] = {}
    for r in recs:
        for s in (r.get("nse"), r.get("bse")):
            if s:
                by_sym.setdefault(s.upper(), r)
        by_name.setdefault(_norm(r["name"]), []).append(r)
    out = []
    for c in items:
        r = match(c, recs, by_sym, by_name)
        out.append(complete(c, r, today) if r else c)
    return out
