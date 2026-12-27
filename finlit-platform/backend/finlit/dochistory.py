"""FinLit AI's filing history (task #560, 6 Dec 2026): the last 8 quarters of results filings, investor presentations and call transcripts, plus the
annual reports and investor-day / analyst-meet decks, of the 500 largest companies, kept so FinLit AI can read and search them by company and period.

Why: FinLit AI read only each company's newest results filing, presentation and transcript (document_pages kept one of each kind), so questions over
several quarters or companies failed (the 6 Dec head-to-head: Q7 JLR guidance against the actual over four quarters, S2 HDFC Bank's margin over six
quarters, S3 four life insurers side by side).

Two steps a run (the nightly job `doc-history`, finlit/jobs/registry.py):
  1. Index (database only, no request to anyone): the filings FinLit already stores are sorted into the five kinds and given their period: the
     Documents and News & filings feed (feed_items), the market-wide weekly announcements and call transcripts in the provider's stored copy
     (finedge_raw; the provider keeps one year), and the earnings-call list (earnings_calls). The newest few of each kind per company and quarter
     go into doc_history as 'pending'. Older quarters than the provider's year are asked of NSE's announcement list, a few companies a run, once a
     week each; NSE refuses the server's listing requests at times, and then the reason is shown and nothing is invented.
  2. Read (gentle): each pending filing once from the exchange archive with the earnings-call reader's polite fetcher (robots.txt, one request at a
     time with a pause, back-off on 429/503, a refused host left alone for the run, a byte cap), its text kept in document_pages. New filings (the
     last 3 days) first, so a new filing is kept on the first run after FinLit stores it (within 24 hours); then the largest companies first, newest
     quarter first.

Gentle and never in the way (the founder's rule: jobs never stop, and a new job never slows the others): it starts only off-peak (DOC_HOURS), it is
the last of the bulk jobs by priority, and while it runs it checks every half minute whether a deploy or another job is waiting for it (or for the
memory or the CPU it uses). It ends its run at once for a deploy, or for a job that is late, within URGENT_WITHIN_MIN of its promise or in its
deadline hours; a job with time to spare waits until the run has had its share (MIN_SLICE_MIN, 15 minutes; 12 Dec 2026: stepping aside for any
waiting job left every run at 0 files on the busy jobs container). Resumable: each file is kept as it is read, the next run continues. It stops starting new downloads at
DISK_STOP_PERCENT of the disk and at STORE_CAP_MB of kept text. Progress: GET /api/jobs/doc-history (public counts) and the job's line on
/api/jobs/status."""

from __future__ import annotations

import asyncio
import gzip
import json
import logging
import os
import re
import time
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlsplit
from typing import Any, Dict, Iterable, List, Optional, Tuple

from fastapi import Request    # at module level: with "from __future__ import annotations" the route's annotation is looked up here (task #560 fix)

log = logging.getLogger("finlit.dochistory")

JOB = "doc-history"
COMMAND = "refresh-doc-history"
META_LAST = "doc-history:last"          # flows_meta: the last run's summary
META_CURSOR = "doc-history:cursor"      # flows_meta: how far the index step has read (feed_items id, finedge_raw id, NSE lookups)
QUARTERS = 8
TOP = 500
HISTORY_DAYS = 800                      # docstore.HISTORY_DAYS: 8 quarters and the two months a quarter's filings take
ANNUAL_YEARS = 2                        # the two newest annual reports
PER_PERIOD = 2                          # at most this many filings of one kind per company and quarter (a results filing and its revision ...)
NEW_DAYS = 3                            # a filing this new is read first (the 24-hour promise)
MAX_ATTEMPTS = 3                        # a file the exchange does not give is tried again after 3, then 6 days, then left with its reason
from .jobs.resources import DISK_STOP_WRITES_PCT as DISK_STOP_PERCENT   # the disk ladder (jobs/resources.py): 85%, after the 82% alert. Was 78 (the clean-up line,
                                        # which held the backfill at 82% with 0.5 GB left to fetch), then 83 (task #560, 11 Dec 2026). The kept text is capped by STORE_CAP_MB as before
STORE_CAP_MB = 4000                     # kept text (document_pages) at most this size: the history is about 1 GB; a cap keeps a surprise bounded
GAP_S = 2.0                             # a pause between two documents, beside the fetcher's own pause between requests
CHECK_EVERY_S = 30.0                    # how often a run looks for a job or a deploy waiting for it
FEED_BATCH = 50000                      # stored filings read at a time by the index
RAW_BATCH = 8                          # stored weekly answers decompressed at a time
NSE_LOOKUPS = 12                        # companies asked of NSE's announcement list a run (older quarters than the provider's year)
NSE_EVERY_DAYS = 7
HOST_REFUSALS = 5                       # filing_text.HOST_REFUSALS: an archive host is left for the run after this many files refused in a row
MAX_PAGES = 120                         # ask/pages.MAX_PAGES_READ: FinLit AI reads at most this many pages of a document
KINDS = ("Results filing", "Investor presentation", "Call transcript", "Annual report", "Investor day")
RAW_PATHS = ("/corp-announcements", "/investor-call-transcripts")

# Task #887 (A14, the coordinator's approval of 21 Dec 2026): the companies of the KPI registry's industries (kpireg/registry: banks, IT, pharma,
# cement, autos, insurance, finance) outside the 500 largest, at the lowest priority. Only their results filings and investor presentations, only
# the newest 2 quarters, newest quarter first, and only from what is left of a run's budget once every pending filing of the 500 largest is
# taken (the run's request budget, `limit * 3 + 40`, is the same); the same polite fetcher; the first refusal on one of these stops them for the
# run. They let the registry's rule readers fill the per-company KPI tables of smaller companies. DOC_HISTORY_REGISTRY=0 leaves them out.
REGISTRY_KINDS = ("Results filing", "Investor presentation")
REGISTRY_QUARTERS = 2
REGISTRY_DAYS = 200                     # the stored feed read for them: the newest 2 quarters and the weeks their filings take
META_REGISTRY_CURSOR = "doc-history:registry-cursor"   # flows_meta: how far their index has read the stored feed


# Task #887, point 9 (A14; the coordinator's approval of 22 Dec 2026, "behind a switch shipped OFF"): the newest annual report of every listed
# company outside the 500 largest (about 1,150 more, AR_MAX at most), so FinLit AI and the registry's annual-report readers have it. Only that one
# document per company; only from what is left of a run once the 500 largest and the registry companies have had theirs; the same polite
# fetcher, and the first refusal stops them for the run. Off until the switch `doc_history_ar_all` (feature_flags, migration 337, Console >
# Feature switches) is turned on, which waits for the live size stats (/api/jobs/doc-history `sizes`), a measured memory peak and the disk below
# AR_DISK_STOP: at or above it they are not read (said so in the status), whatever the switch says.
AR_FLAG = "doc_history_ar_all"
AR_MAX = 1200
AR_DISK_STOP = 75.0
AR_DAYS = 200                           # the stored feed read for them: an annual report is filed within months of the year's end
META_AR_CURSOR = "doc-history:ar-cursor"   # flows_meta: how far their index has read the stored feed


# Task #899 (the coordinator's GO of 27 Dec 2026, after D.B. Corp): a company of Rs 500 crore or more outside the 500 largest and outside the KPI
# registry's industries had no results filing kept at all (465 companies on 27 Dec: auto components, textiles, commercial services, media ...), so
# FinLit AI and the reported-EPS block said "FinLit holds no results filing" for a quarter whose filing FinLit lists. Now their results filings of
# the newest 2 quarters are kept too: only results filings; the newest quarter for every one of them first, then the older quarter, so that each soon
# has one; only from what is left of a run once everything else the job reads has had its turn (the 500 largest, the registry companies, point 9's
# annual reports); the same polite fetcher and request budget; the first refusal stops them for the run; and they wait while the disk is at or above
# AR_DISK_STOP, as point 9 does. The pace, the hours, the disk stop and STORE_CAP_MB are unchanged. DOC_HISTORY_WIDE=0 leaves them out.
WIDE_FLOOR_CR = 500                     # market value floor, Rs crore (listing_quotes.market_cap)
WIDE_KINDS = ("Results filing",)
WIDE_DAYS = 200                         # the stored feed read for them: the newest 2 quarters and the weeks their filings take
META_WIDE_CURSOR = "doc-history:wide-cursor"   # flows_meta: how far their index has read the stored feed


def env_int(name: str, default: int) -> int:
    try:
        return max(0, int(os.environ.get(name, default)))
    except (TypeError, ValueError):
        return default


# ------------------------------------------------------------------------------------------------ what a filing is, and its period
INVESTOR_DAY = re.compile(r"investor(?:s)?[' ]*\s*day|analyst(?:s)?[' ]*\s*day|capital markets? day|strategy day|analysts?\s*(?:and|&)\s*investors?\s*(?:meet|day)"
                          r"|investors?\s*(?:and|&)\s*analysts?\s*(?:meet|day)|analysts?\s+meet\b|investor\s+meet\b|investor conference|\bagm presentation", re.I)
ANNUAL_AVOID = re.compile(r"intimation|notice of (?:agm|annual general)|book closure|record date|newspaper|dispatch|web ?link|cut-?off", re.I)
# Task #887 (A14): a notice is avoided, but a filing of the notice TOGETHER WITH the annual report holds the report ("Notice of AGM and Annual
# Report 2025-26", "Notice along with the Annual Report"); dispatch, newspaper, web-link, intimation, record-date and cut-off filings never do.
ANNUAL_NEVER = re.compile(r"intimation|book closure|record date|newspaper|dispatch|web ?link|cut-?off", re.I)
ANNUAL_WITH = re.compile(r"(?:along|together)\s+with\s+(?:the\s+)?(?:\d+\w*\s+)?annual report|annual report\s+(?:along|together)\s+with|"
                         r"notice\s+of\s+(?:the\s+)?(?:\d+\w*\s+)?(?:agm|annual general meeting)\s+(?:and|&)\s+(?:the\s+)?annual report", re.I)


def kind_of(category: Optional[str], title: str, link: str, feed_kind: Optional[str] = None) -> Optional[str]:
    """One of KINDS for a filing, or None (not a document the history keeps). The Documents page's own rule (ask/pages.doc_type), the results
    rule (pages.is_results_filing, plus the word "result"), a transcript must carry the call (not a notice that it will be filed), and an
    investor-day or analyst-meet deck is a presentation whose own words say so (the exchange files every meeting notice under "Analysts/Institutional
    Investor Meet", so the category is not used for it)."""
    from .ask import pages as P
    from .earnings import transcripts as T
    if not str(link or "").startswith("https://"):
        return None
    if feed_kind is None:
        from .feed import classify
        feed_kind = classify(category or "", title or "")
    text = f"{category or ''} {title or ''}"
    if feed_kind == "result":
        ok = P.is_results_filing({"category": category, "title": title, "link": link}) and re.search(r"result", text, re.I)
        return "Results filing" if ok else None
    dt = P.doc_type(category, title or "")
    if dt == "Annual report":
        if ANNUAL_NEVER.search(text) or (ANNUAL_AVOID.search(text) and not ANNUAL_WITH.search(text)):
            return None
        return "Annual report"
    if dt == "Call transcript":
        return "Call transcript" if T.is_transcript(text, link) else None
    if dt == "Investor presentation":
        return "Investor day" if INVESTOR_DAY.search(title or "") else "Investor presentation"
    if dt == "Results filing" and P.is_results_filing({"category": category, "title": title, "link": link}):
        return "Results filing"
    return None


def _ar_year(title: str) -> Optional[int]:
    from .company_brief.discovery import _year
    return _year(title)


def period_of(kind: str, title: str, filed: date) -> Tuple[int, int]:
    """(fiscal year, quarter) the filing is about; quarter 0 for an annual report. The period the title names when it is plausible for the filing
    date (a quarter that ended before it, at most 400 days before), else the last quarter that ended before the filing day (results, calls and decks
    are filed after the quarter ends); an annual report is of the year that ended before it was filed."""
    from .earnings import transcripts as T
    if kind == "Annual report":
        fy = T.fiscal(filed)[0] - 1
        y = _ar_year(title or "")
        return (y if y in (fy, fy + 1) and date(y, 3, 31) < filed else fy), 0
    per = T.period_from_text(title or "")
    if per is not None:
        end = T.quarter_end(*per)
        if end < filed and (filed - end).days <= 400:
            return per
    return T.quarter_for_call(filed)


def period_label(fy: Optional[int], q: Optional[int]) -> Optional[str]:
    if not fy:
        return None
    return f"FY{fy % 100:02d}" if not q else f"Q{q} FY{fy % 100:02d}"


def wanted(today: date) -> Tuple[List[Tuple[int, int]], List[int]]:
    """The 8 quarters (newest first) and the annual-report years the history holds as of `today`."""
    from .earnings import transcripts as T
    qs = T.recent_quarters(today, QUARTERS)
    fy_now = T.fiscal(today)[0]
    return qs, [fy_now - 1 - i for i in range(ANNUAL_YEARS)]


def candidate(symbol: str, category: Optional[str], title: str, link: str, filed: Optional[date], source: str, today: date,
              feed_kind: Optional[str] = None, period: Optional[Tuple[int, int]] = None) -> Optional[Dict[str, Any]]:
    """One filing -> a history row, or None when it is not one of the kinds, has no date, or is outside the 8 quarters (the 2 annual reports)."""
    if not symbol or filed is None or filed > today or (today - filed).days > HISTORY_DAYS:
        return None
    link = str(link or "").strip()
    kind = kind_of(category, title, link, feed_kind)
    if kind is None:
        return None
    fy, q = period or period_of(kind, title, filed)
    quarters, years = wanted(today)
    if (kind == "Annual report" and fy not in years) or (kind != "Annual report" and (fy, q) not in quarters):
        return None
    return {"link": link, "symbol": symbol.upper(), "kind": kind, "title": (title or "")[:300], "filed": filed, "fy": fy, "quarter": q, "source": source}


def _title(category: str, description: str) -> str:
    """The title the feed would store (feed.rows_from_announcements)."""
    d = " ".join((description or "").split())
    return d if 10 <= len(d) <= 160 else f"{category}: {d[:140]}".strip(": ")


def _day(v: Any) -> Optional[date]:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v or "").strip()
    for fmt, n in (("%Y-%m-%d", 10), ("%d-%b-%Y", 11), ("%d-%m-%Y", 10)):
        try:
            return datetime.strptime(s[:n], fmt).date()
        except ValueError:
            continue
    return None


def from_provider(payload: Any, symbols: Optional[set], today: date, path: str = "/corp-announcements") -> List[Dict[str, Any]]:
    """The history rows in one stored provider answer: the announcements shape (stock_symbol / nse_code, category, description, announcement_date,
    pdf_file_link) or the call-transcripts shape (a symbol, a date and an https link under any name). Only the companies asked for."""
    from .finedge_capture import _longest_list
    out: List[Dict[str, Any]] = []
    for a in _longest_list(payload) or []:
        if not isinstance(a, dict):
            continue
        sym = str(a.get("nse_code") or a.get("stock_symbol") or a.get("symbol") or a.get("nse_symbol") or "").strip().upper()
        if not sym or (symbols is not None and sym not in symbols):
            continue
        link = a.get("pdf_file_link") or a.get("pdf_file_link_hist") or next(
            (str(v) for k, v in a.items() if isinstance(v, str) and v.startswith("https://") and re.search(r"link|url|pdf|file|attach", k, re.I)), "")
        when = _day(a.get("announcement_date") or a.get("date") or a.get("call_date") or a.get("filing_date") or a.get("published_date"))
        if path == "/investor-call-transcripts":
            cat, desc = "Call transcript", str(a.get("description") or a.get("title") or a.get("subject") or "Transcript of the earnings call")
            if "transcript" not in desc.lower():
                desc = f"Transcript: {desc}"
            c = candidate(sym, cat, desc[:300], link, when, "provider-transcripts", today, feed_kind="document")
        else:
            cat, desc = str(a.get("category") or "General"), str(a.get("description") or "")
            c = candidate(sym, cat, _title(cat, desc), link, when, "provider-weekly", today)
        if c:
            out.append(c)
    return out


def from_nse(items: Iterable[dict], symbol: str, today: date) -> List[Dict[str, Any]]:
    """NSE's announcement list shape (desc, attchmntText, attchmntFile, an_dt)."""
    out = []
    for a in items or []:
        if not isinstance(a, dict) or str(a.get("symbol") or symbol).upper() != symbol.upper():
            continue
        cat, text = str(a.get("desc") or ""), " ".join(str(a.get("attchmntText") or "").split())
        c = candidate(symbol, cat, _title(cat, text or cat), str(a.get("attchmntFile") or ""), _day(a.get("an_dt") or a.get("sort_date")), "nse", today)
        if c:
            out.append(c)
    return out


# ------------------------------------------------------------------------------------------------ the index (database only)
INSERT_SQL = """
INSERT INTO doc_history (link, symbol, kind, title, filed, fy, quarter, source)
SELECT $1, $2, $3, $4, $5, $6, $7, $8
WHERE (SELECT count(*) FROM doc_history WHERE symbol = $2 AND kind = $3 AND fy = $6 AND quarter = $7) < $9
ON CONFLICT (link) DO NOTHING
"""


BSE_ROWS_SQL = """
SELECT f.kind, c.symbol AS nse, f.title, f.category, f.link, f.item_date FROM feed_items f JOIN companies c ON c.bse_code = f.symbol
WHERE f.id > $1 AND f.id <= $2 AND f.symbol ~ '^[0-9]{5,6}$' AND f.kind IN ('document', 'result') AND c.symbol = ANY($3::text[])
  AND f.link LIKE 'https://%' AND f.item_date >= current_date - $4::int
ORDER BY f.id LIMIT 50000
"""


async def bse_rows(conn: Any, after: int, upto: int, symbols: List[str], days: int) -> List[Any]:
    """The stored feed's filings kept under a BSE scrip code, for the NSE symbols asked (companies.bse_code). Database only. Tested."""
    return await conn.fetch(BSE_ROWS_SQL, after, upto, symbols, days)


async def universe(conn: Any, n: int) -> List[str]:
    """The n largest companies by market cap (the earnings-call job's own list)."""
    from .earnings.service import universe as top
    return await top(conn, n)


async def registry_extras(conn: Any, uni: List[str]) -> List[str]:
    """The companies of the KPI registry's industries outside `uni` (the n largest), largest first (no market value: last). Empty when
    DOC_HISTORY_REGISTRY=0."""
    if env_int("DOC_HISTORY_REGISTRY", 1) == 0:
        return []
    from .kpireg import registry as KR
    names = sorted({nse for ind in KR.INDUSTRIES for level, nse in ind.levels if level == "industry"})
    rows = await conn.fetch("SELECT c.symbol FROM company_classification c LEFT JOIN listing_quotes q ON q.symbol = c.symbol "
                            "WHERE c.industry = ANY($1::text[]) AND NOT (c.symbol = ANY($2::text[])) "
                            "ORDER BY q.market_cap DESC NULLS LAST, c.symbol", names, uni)
    return [r["symbol"] for r in rows]


def registry_periods(today: date) -> List[Tuple[int, int]]:
    """The newest REGISTRY_QUARTERS quarters (fy, q), newest first."""
    return wanted(today)[0][:REGISTRY_QUARTERS]


def registry_wanted(row: Dict[str, Any], today: date) -> bool:
    """A history row a registry company outside the 500 largest keeps: a results filing or presentation of the newest 2 quarters. Pure."""
    return row["kind"] in REGISTRY_KINDS and (row["fy"], row["quarter"]) in registry_periods(today)


async def registry_index(store: Any, extras: List[str], today: date) -> Dict[str, Any]:
    """Their history rows from the stored feed (database only), with its own cursor, so their filings already in the feed are found too."""
    rep: Dict[str, Any] = {"feed": 0, "added": 0}
    if not extras:
        return rep
    async with store.pool.acquire() as conn:
        cur = await _meta(conn, META_REGISTRY_CURSOR)
        last = int(cur.get("feedId") or 0)
        top_id = int(await conn.fetchval("SELECT coalesce(max(id), 0) FROM feed_items") or 0)
        rows = await conn.fetch("SELECT id, kind, symbol, title, category, link, item_date FROM feed_items WHERE id > $1 AND id <= $4 "
                                "AND kind IN ('document', 'result') AND symbol = ANY($2::text[]) AND link LIKE 'https://%' "
                                "AND item_date >= current_date - $3::int ORDER BY id LIMIT $5", last, extras, REGISTRY_DAYS, top_id, FEED_BATCH)
        found = [c for r in rows if (c := candidate(r["symbol"], r["category"], r["title"] or "", r["link"], r["item_date"], "feed", today,
                                                    feed_kind=r["kind"])) and registry_wanted(c, today)]
        found += [c for r in await bse_rows(conn, last, top_id, extras, REGISTRY_DAYS)
                  if (c := candidate(r["nse"], r["category"], r["title"] or "", r["link"], r["item_date"], "feed", today, feed_kind=r["kind"]))
                  and registry_wanted(c, today)]
        rep["feed"] = len(found)
        rep["added"] = await save_rows(conn, found)
        cur["feedId"] = rows[-1]["id"] if len(rows) >= FEED_BATCH else top_id
        await _set_meta(conn, META_REGISTRY_CURSOR, cur)
    return rep


def ar_year(today: date) -> int:
    """The fiscal year of the newest annual report a company has filed (the year ending the last 31 March: FY26 on 22 Dec 2026). Pure."""
    return max(wanted(today)[1])


def ar_wanted(row: Dict[str, Any], today: date) -> bool:
    """A history row a company outside the 500 largest keeps under point 9: its newest annual report only. Pure."""
    return row["kind"] == "Annual report" and row["fy"] == ar_year(today)


async def ar_on(conn: Any) -> bool:
    try:
        return bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", AR_FLAG))
    except Exception:          # noqa: BLE001 - no table (a fresh test database): off
        return False


def ar_disk() -> Optional[str]:
    """The reason the annual reports outside the 500 largest are not read now (the disk at or above AR_DISK_STOP), else None."""
    from .jobs.resources import disk_percent
    pct = disk_percent("/")
    return f"the disk is {pct:.0f}% full (these annual reports wait below {AR_DISK_STOP:.0f}%)" if pct is not None and pct >= AR_DISK_STOP else None


async def ar_extras(conn: Any, uni: List[str]) -> List[str]:
    """Every listed company outside `uni`, largest first (no market value: last), at most AR_MAX (DOC_HISTORY_AR_MAX). Database only."""
    rows = await conn.fetch("SELECT c.symbol FROM company_classification c LEFT JOIN listing_quotes q ON q.symbol = c.symbol "
                            "WHERE NOT (c.symbol = ANY($1::text[])) ORDER BY q.market_cap DESC NULLS LAST, c.symbol LIMIT $2",
                            uni, env_int("DOC_HISTORY_AR_MAX", AR_MAX))
    return [r["symbol"] for r in rows]


async def ar_index(store: Any, ar: List[str], today: date) -> Dict[str, Any]:
    """Their newest annual reports from the stored feed (database only; BSE-code rows mapped), with its own cursor."""
    rep: Dict[str, Any] = {"feed": 0, "added": 0}
    if not ar:
        return rep
    async with store.pool.acquire() as conn:
        cur = await _meta(conn, META_AR_CURSOR)
        last = int(cur.get("feedId") or 0)
        top_id = int(await conn.fetchval("SELECT coalesce(max(id), 0) FROM feed_items") or 0)
        rows = await conn.fetch("SELECT id, kind, symbol, title, category, link, item_date FROM feed_items WHERE id > $1 AND id <= $4 "
                                "AND kind IN ('document', 'result') AND symbol = ANY($2::text[]) AND link LIKE 'https://%' "
                                "AND item_date >= current_date - $3::int ORDER BY id LIMIT $5", last, ar, AR_DAYS, top_id, FEED_BATCH)
        found = [c for r in rows if (c := candidate(r["symbol"], r["category"], r["title"] or "", r["link"], r["item_date"], "feed", today,
                                                    feed_kind=r["kind"])) and ar_wanted(c, today)]
        found += [c for r in await bse_rows(conn, last, top_id, ar, AR_DAYS)
                  if (c := candidate(r["nse"], r["category"], r["title"] or "", r["link"], r["item_date"], "feed", today, feed_kind=r["kind"]))
                  and ar_wanted(c, today)]
        rep["feed"] = len(found)
        rep["added"] = await save_rows(conn, found)
        cur["feedId"] = rows[-1]["id"] if len(rows) >= FEED_BATCH else top_id
        await _set_meta(conn, META_AR_CURSOR, cur)
    return rep


async def wide_extras(conn: Any, uni: List[str], extras: List[str]) -> List[str]:
    """Task #899: the companies of WIDE_FLOOR_CR or more outside `uni` (the n largest) and outside `extras` (the registry companies), largest
    first. Database only; empty when DOC_HISTORY_WIDE=0."""
    if env_int("DOC_HISTORY_WIDE", 1) == 0:
        return []
    rows = await conn.fetch("SELECT c.symbol FROM companies c JOIN listing_quotes q ON q.symbol = c.symbol WHERE q.market_cap >= $3 "
                            "AND NOT (c.symbol = ANY($1::text[])) AND NOT (c.symbol = ANY($2::text[])) ORDER BY q.market_cap DESC, c.symbol",
                            uni, extras, WIDE_FLOOR_CR)
    return [r["symbol"] for r in rows]


def wide_wanted(row: Dict[str, Any], today: date) -> bool:
    """A history row a company of the Rs 500 crore set keeps: a results filing of the newest 2 quarters. Pure."""
    return row["kind"] in WIDE_KINDS and (row["fy"], row["quarter"]) in registry_periods(today)


def wide_disk() -> Optional[str]:
    """The reason the Rs 500 crore set's results filings are not read now (the disk at or above AR_DISK_STOP, as point 9), else None."""
    from .jobs.resources import disk_percent
    pct = disk_percent("/")
    return (f"the disk is {pct:.0f}% full (the results filings of the companies of Rs {WIDE_FLOOR_CR} crore or more outside the 500 largest wait "
            f"below {AR_DISK_STOP:.0f}%)") if pct is not None and pct >= AR_DISK_STOP else None


WIDE_REOPEN_SQL = """
UPDATE doc_history SET state = 'pending', reason = NULL
WHERE state = 'skipped' AND symbol = ANY($1::text[]) AND kind = ANY($2::text[]) AND (fy * 10 + quarter) = ANY($3::int[])
  AND reason LIKE 'no longer among the % largest companies'
"""


async def wide_index(store: Any, wide: List[str], today: date) -> Dict[str, Any]:
    """Their results filings of the newest 2 quarters from the stored feed (database only; BSE-code rows mapped), with its own cursor. A filing
    of theirs an earlier run set aside because the company was not among the 500 largest is wanted again (WIDE_REOPEN_SQL); no other skip is undone."""
    rep: Dict[str, Any] = {"feed": 0, "added": 0, "reopened": 0}
    if not wide:
        return rep
    periods = [fy * 10 + q for fy, q in registry_periods(today)]
    async with store.pool.acquire() as conn:
        cur = await _meta(conn, META_WIDE_CURSOR)
        last = int(cur.get("feedId") or 0)
        top_id = int(await conn.fetchval("SELECT coalesce(max(id), 0) FROM feed_items") or 0)
        rows = await conn.fetch("SELECT id, kind, symbol, title, category, link, item_date FROM feed_items WHERE id > $1 AND id <= $4 "
                                "AND kind IN ('document', 'result') AND symbol = ANY($2::text[]) AND link LIKE 'https://%' "
                                "AND item_date >= current_date - $3::int ORDER BY id LIMIT $5", last, wide, WIDE_DAYS, top_id, FEED_BATCH)
        found = [c for r in rows if (c := candidate(r["symbol"], r["category"], r["title"] or "", r["link"], r["item_date"], "feed", today,
                                                    feed_kind=r["kind"])) and wide_wanted(c, today)]
        found += [c for r in await bse_rows(conn, last, top_id, wide, WIDE_DAYS)
                  if (c := candidate(r["nse"], r["category"], r["title"] or "", r["link"], r["item_date"], "feed", today, feed_kind=r["kind"]))
                  and wide_wanted(c, today)]
        rep["feed"] = len(found)
        rep["added"] = await save_rows(conn, found)
        done = await conn.execute(WIDE_REOPEN_SQL, wide, list(WIDE_KINDS), periods)
        rep["reopened"] = int(str(done).split()[-1]) if str(done).split()[-1].isdigit() else 0
        cur["feedId"] = rows[-1]["id"] if len(rows) >= FEED_BATCH else top_id
        await _set_meta(conn, META_WIDE_CURSOR, cur)
    return rep


# Task #887 (A14, the coordinator's approval of 21 Dec 2026): the stored feed reaches back only to about September, so the annual reports the large
# companies filed in July and August were never in it (43 kept for the 500 largest on 21 Dec). NSE's public annual-reports listing (the address
# company_brief/discovery.py uses) names each company's report. Its shape is unverified, so every run first asks it for the largest company only
# and records the answer's STRUCTURE (type, keys, row count; no address, no value) in /api/jobs/doc-history; reading it for the 500 largest
# (NSE_AR_PER_RUN a run, largest first, each company again after NSE_AR_EVERY_DAYS) waits for the `doc_history_nse_ar` switch (feature_flags,
# Console > Feature switches; off). The paced fetcher, NSE's own hosts only, and the first refusal stops it for the run.
NSE_AR_FLAG = "doc_history_nse_ar"
NSE_AR_PER_RUN = 25
NSE_AR_EVERY_DAYS = 30
META_NSE_AR = "doc-history:nse-ar"      # flows_meta: the last probe's structure, and when each company's listing was last read
_NSE_HOST = re.compile(r"^(?:[a-z0-9-]+\.)*nseindia\.(?:com|in)$")


def structure(payload: Any) -> Dict[str, Any]:
    """The answer's shape only: its type, top keys, row count and first row's keys. No address, no value. Pure: tested."""
    rows = payload.get("data") if isinstance(payload, dict) else payload
    first = rows[0] if isinstance(rows, list) and rows else None
    return {"type": type(payload).__name__, "topKeys": sorted(map(str, payload))[:20] if isinstance(payload, dict) else None,
            "rows": len(rows) if isinstance(rows, list) else None, "firstRowKeys": sorted(map(str, first))[:30] if isinstance(first, dict) else None}


async def nse_ar_listing(fetcher: Any, symbol: str) -> Any:
    """NSE's annual-reports listing for one company, through the run's own paced fetcher (its budget, robots.txt and pauses). A fetcher that
    has its own method (company_brief's) is used as it is."""
    own = getattr(fetcher, "nse_annual_reports", None)
    if callable(own):
        return await own(symbol)
    from urllib.parse import quote
    from .company_brief.discovery import NSE_AR
    from .earnings import transcripts as T
    hdr = {"Accept": "application/json, text/plain, */*", "Referer": "https://www.nseindia.com/companies-listing/corporate-filings-annual-reports"}
    if not getattr(fetcher, "_nse_cookie", True):
        await fetcher._get(T.NSE_HOME, T.NSE_BROWSER_UA, hdr)          # the session cookie, as nse_announcements sets it
        fetcher._nse_cookie = True
    r = await fetcher._get(NSE_AR.format(symbol=quote(symbol, safe="")), T.NSE_BROWSER_UA, hdr)
    if r.status_code != 200:
        raise T.FetchFailed(f"HTTP {r.status_code}")
    try:
        return r.json()
    except ValueError:
        raise T.FetchFailed("the listing was not JSON") from None


async def nse_ar_on(conn: Any) -> bool:
    try:
        return bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", NSE_AR_FLAG))
    except Exception:          # noqa: BLE001 - no table (a fresh test database): off
        return False


async def nse_annual(store: Any, fetcher: Any, uni: List[str], today: date, rep: Dict[str, Any]) -> None:
    """The probe (always: the largest company, structure only), then, with the switch on, the listing of up to NSE_AR_PER_RUN companies,
    largest first, each one's newest annual report kept as a history row. The first refusal stops it for the run (recorded)."""
    from .company_brief.discovery import latest, parse_nse
    from .earnings.transcripts import Blocked, BudgetSpent, FetchFailed
    if not uni:
        return
    async with store.pool.acquire() as conn:
        cur = await _meta(conn, META_NSE_AR)
        on = await nse_ar_on(conn)
    asked: Dict[str, str] = dict(cur.get("asked") or {})
    out: Dict[str, Any] = {"switch": "on" if on else "off", "asked": 0, "found": 0, "added": 0}
    first: Any = None
    try:
        first = await nse_ar_listing(fetcher, uni[0])
        cur["probe"] = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "symbol": uni[0], **structure(first)}
    except (Blocked, FetchFailed) as e:
        cur["probe"] = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "symbol": uni[0], "refused": str(e)[:160]}
        out["stopped"] = cur["probe"]["refused"]
    except BudgetSpent:
        out["stopped"] = "the run's request budget is spent"
    if on and "stopped" not in out:
        due = [s for s in uni if not asked.get(s) or (today - date.fromisoformat(asked[s])).days >= NSE_AR_EVERY_DAYS][:NSE_AR_PER_RUN]
        rows: List[Dict[str, Any]] = []
        for sym in due:
            try:
                payload = first if sym == uni[0] and first is not None else await nse_ar_listing(fetcher, sym)
            except (Blocked, FetchFailed) as e:
                out["stopped"] = str(e)[:160]
                break
            except BudgetSpent:
                out["stopped"] = "the run's request budget is spent"
                break
            out["asked"] += 1
            asked[sym] = today.isoformat()
            best = latest([(y, u) for y, u in parse_nse(payload) if _NSE_HOST.match(urlsplit(u).hostname or "")])
            if best:
                out["found"] += 1
                y, url = best
                c = candidate(sym, "Annual Report", f"Annual Report {y - 1}-{y % 100:02d}", url, min(today, date(y, 9, 30)), "nse-annual-reports",
                              today, feed_kind="document")
                if c:
                    rows.append(c)
        async with store.pool.acquire() as conn:
            out["added"] = await save_rows(conn, rows)
    cur["asked"] = asked
    async with store.pool.acquire() as conn:
        await _set_meta(conn, META_NSE_AR, cur)
    out["probe"] = cur.get("probe")
    rep["nseAnnualReports"] = out


async def save_rows(conn: Any, rows: List[Dict[str, Any]]) -> int:
    """New history rows, newest first so the newest filings of a period are the ones kept when a period is full. Returns the rows added."""
    if not rows:
        return 0
    rows = sorted({r["link"]: r for r in rows}.values(), key=lambda r: (r["filed"], r["link"]), reverse=True)
    before = await conn.fetchval("SELECT count(*) FROM doc_history")
    await conn.executemany(INSERT_SQL, [(r["link"], r["symbol"], r["kind"], r["title"], r["filed"], r["fy"], r["quarter"], r["source"],
                                         PER_PERIOD) for r in rows])
    return int(await conn.fetchval("SELECT count(*) FROM doc_history") - before)


async def _meta(conn: Any, key: str) -> Dict[str, Any]:
    from .flows import get_meta
    return dict(await get_meta(conn, key) or {})


async def _set_meta(conn: Any, key: str, body: Dict[str, Any]) -> None:
    from .flows import set_meta
    await set_meta(conn, key, body)


async def index(store: Any, symbols: List[str], today: date, deadline: float) -> Dict[str, Any]:
    """Step 1: new history rows from what FinLit already stores. Continues where the last run stopped (META_CURSOR)."""
    want = set(symbols)
    rep: Dict[str, Any] = {"feed": 0, "providerAnswers": 0, "provider": 0, "earningsCalls": 0, "added": 0}
    async with store.pool.acquire() as conn:
        cur = await _meta(conn, META_CURSOR)
        # the stored feed: documents and results of the companies, newer than the last id read
        last_feed = int(cur.get("feedId") or 0)
        top_id = int(await conn.fetchval("SELECT coalesce(max(id), 0) FROM feed_items") or 0)
        rows = await conn.fetch("SELECT id, kind, symbol, title, category, link, item_date FROM feed_items WHERE id > $1 AND id <= $4 "
                                "AND kind IN ('document', 'result') AND symbol = ANY($2::text[]) AND link LIKE 'https://%' "
                                "AND item_date >= current_date - $3::int ORDER BY id LIMIT $5", last_feed, symbols, HISTORY_DAYS, top_id, FEED_BATCH)
        found = [c for r in rows if (c := candidate(r["symbol"], r["category"], r["title"] or "", r["link"], r["item_date"], "feed", today, feed_kind=r["kind"]))]
        # task #887 (A14): the feed keeps a filing the exchange gave under its BSE scrip code ("540696") with that code as its symbol; it is the
        # same company's filing, mapped to its NSE symbol through companies.bse_code (database only)
        found += [c for r in await bse_rows(conn, last_feed, top_id, symbols, HISTORY_DAYS)
                  if (c := candidate(r["nse"], r["category"], r["title"] or "", r["link"], r["item_date"], "feed", today, feed_kind=r["kind"]))]
        rep["feed"] = len(found)
        rep["added"] += await save_rows(conn, found)
        cur["feedId"] = rows[-1]["id"] if len(rows) >= FEED_BATCH else top_id      # every filing up to the newest is read (other companies' too)
        # the earnings-call list: transcripts with their quarter already worked out
        ec = await conn.fetch("SELECT symbol, fiscal_year, quarter, transcript_url, filed_at, call_date FROM earnings_calls "
                              "WHERE symbol = ANY($1::text[]) AND transcript_url LIKE 'https://%'", symbols)
        calls = [c for r in ec if (c := candidate(r["symbol"], "Call transcript", f"Transcript of the earnings call Q{r['quarter']} FY{r['fiscal_year'] % 100:02d}",
                                                  r["transcript_url"], _day(r["filed_at"]) or r["call_date"], "earnings-calls", today, feed_kind="document",
                                                  period=(r["fiscal_year"], r["quarter"])))]
        rep["earningsCalls"] = len(calls)
        rep["added"] += await save_rows(conn, calls)
        await _set_meta(conn, META_CURSOR, cur)
    # the provider's stored copy: market-wide weekly announcements and call transcripts (one year), one answer at a time
    last_raw = int(cur.get("rawId") or 0)
    while time.monotonic() < deadline:
        try:
            async with store.pool.acquire() as conn:
                raw = await conn.fetch("SELECT id, path, body_gz FROM finedge_raw WHERE id > $1 AND path = ANY($2::text[]) AND http_status = 200 "
                                       "AND (rows IS NULL OR rows > 0) ORDER BY id LIMIT $3", last_raw, list(RAW_PATHS), RAW_BATCH)
        except Exception as e:                     # no stored copy on this server (a test database): the feed alone
            rep["providerError"] = type(e).__name__
            break
        if not raw:
            break
        found = []
        for r in raw:
            try:
                payload = await asyncio.to_thread(lambda b=r["body_gz"]: json.loads(gzip.decompress(b)))
            except Exception:                      # nosec B112 - one unreadable stored answer never stops the index
                continue
            found += from_provider(payload, want, today, r["path"])
            rep["providerAnswers"] += 1
        last_raw = max(r["id"] for r in raw)
        async with store.pool.acquire() as conn:
            rep["provider"] += len(found)
            rep["added"] += await save_rows(conn, found)
            cur["rawId"] = last_raw
            await _set_meta(conn, META_CURSOR, cur)
        print(json.dumps({"index": {k: rep[k] for k in ("providerAnswers", "provider", "added")}}), flush=True)
    return rep


# ------------------------------------------------------------------------------------------------ never in the way
# Task #560, 12 Dec 2026: the backfill stood at 114 of 500 companies from 11 Dec on. Every run ended after 5 to 6 s having read nothing, because on
# the 2-CPU, 800 MB jobs container another job nearly always waits (rotation-sets for memory, breadth for the bulk lane, ...), and a run stepped
# aside for ANY waiting job. Now each run has a guaranteed share (MIN_SLICE_MIN) before it steps aside for a job that is merely waiting; it still
# steps aside at once for a deploy that waits, and for a waiting job that is late, will be late within URGENT_WITHIN_MIN, or is inside its own
# deadline hours (the sector job's 03:30 to 07:30 IST). Every kept file is committed as it is read, so ending mid-share loses nothing.
MIN_SLICE_MIN = 15.0                    # each run reads at least this long before a waiting job with time to spare gets the lane (DOC_HISTORY_SLICE_MIN)
URGENT_WITHIN_MIN = 30.0                # a waiting job whose promise ends within this is treated as late: more than the share, so it never misses it
WAIT_SQL = ("SELECT job, state_reason FROM job_state WHERE job <> $1 AND state = 'waiting' AND (state_reason LIKE $2 "
            "OR state_reason LIKE 'waiting for memory%' OR state_reason LIKE 'waiting for the CPU%' OR state_reason LIKE 'waiting: %needs the memory%') "
            "ORDER BY job")


def slice_min() -> float:
    try:
        return max(0.0, float(os.environ.get("DOC_HISTORY_SLICE_MIN", "") or MIN_SLICE_MIN))
    except ValueError:
        return MIN_SLICE_MIN


def urgent(job: Any, st: Any, now: datetime) -> Optional[str]:
    """Why the waiting `job` (registry.Job, with its jobs.due.JobState `st`) cannot wait for this run's share, or None when it has time to spare:
    past its promise, within URGENT_WITHIN_MIN of it, or inside its own deadline hours (a job that starts only in a few hours and must finish
    in them, the sector job). A job with no time promise, or one not in the registry, waits for the share (it is never late)."""
    from .jobs.due import sla_status
    from .jobs.supervisor import Supervisor
    if job is None or st is None:
        return None
    if Supervisor._in_deadline_hours(job, now):
        return "inside its own deadline hours"
    sla = sla_status(job, st, now)
    if not sla.applicable or sla.deadline is None:
        return None
    if sla.breached:
        return f"late by {sla.lateness_hours:.1f} h"
    left = (sla.deadline - now).total_seconds() / 60
    return f"its promise ends in {left:.0f} min" if left <= URGENT_WITHIN_MIN else None


def _registry() -> Dict[str, Any]:
    from .jobs.registry import by_name
    return by_name(os.environ)


async def waiting_for_me(store: Any, share_done: bool = True, now: Optional[datetime] = None) -> Optional[str]:
    """The reason to end the run now, or None. A deploy that waits: at once. Another job that waits for this one (the bulk lane), for memory, for the
    CPU or for a job that runs alone: at once if it is late, nearly late or in its deadline hours (urgent()), otherwise only once this run has had its
    share (share_done)."""
    now = now or datetime.now(timezone.utc)
    try:
        from .jobs.deploy_gate import read_hold
        hold = await read_hold(store.redis)
        if hold and hold.get("mode") != "batching" and (JOB in (hold.get("waitingFor") or []) or hold.get("deploying")):   # a batching move holds nothing (deploy_gate.py)
            return "a deploy was waiting"
    except Exception:   # nosec B110 - no Redis, no hold
        pass
    try:
        async with store.pool.acquire() as conn:
            rows = await conn.fetch(WAIT_SQL, JOB, f"waiting for {JOB}%")
        if not rows:
            return None
        states: Dict[str, Any] = {}
        jobs: Dict[str, Any] = {}
        try:
            from .jobs.state import PgState
            states = await PgState(store.pool).load_all()
            jobs = _registry()
        except Exception:   # the promises cannot be read: the safe side, step aside at once as before (a deadline job never waits on a guess)
            log.warning("doc-history: the waiting jobs' promises could not be read", exc_info=True)
            r = rows[0]
            return f"{r['job']} was waiting ({r['state_reason'][:80]}); its promise could not be read"
        for r in rows:
            why = urgent(jobs.get(r["job"]), states.get(r["job"]), now)
            if why:
                return f"{r['job']} was waiting, {why} ({r['state_reason'][:80]})"
        if share_done:
            r = rows[0]
            return f"{r['job']} was waiting ({r['state_reason'][:80]}), after this run's share"
    except Exception:   # nosec B110 - without the job table the run goes on; the supervisor still runs one bulk job at a time
        pass
    return None


def disk_full() -> Optional[str]:
    from .jobs.resources import disk_percent
    pct = disk_percent("/")
    return f"the disk is {pct:.0f}% full (new downloads stop at {DISK_STOP_PERCENT:.0f}%)" if pct is not None and pct >= DISK_STOP_PERCENT else None


async def store_mb(store: Any) -> Optional[float]:
    try:
        async with store.pool.acquire() as conn:
            return round(float(await conn.fetchval("SELECT pg_total_relation_size('document_pages')")) / 1048576, 1)
    except Exception:
        return None


# ------------------------------------------------------------------------------------------------ the read (gentle)
TODO_SQL = """
SELECT h.link, h.symbol, h.kind, h.title, h.filed, h.fy, h.quarter, h.attempts FROM doc_history h
JOIN unnest($1::text[]) WITH ORDINALITY AS u(symbol, rank) ON u.symbol = h.symbol
WHERE h.state = 'pending'
   OR (h.state = 'failed' AND h.attempts < $2 AND h.tried_at < now() - make_interval(days => 3 * h.attempts))
ORDER BY (h.filed >= current_date - $3::int) DESC, u.rank, h.fy DESC, h.quarter DESC, h.filed DESC
LIMIT $4
"""

# the registry companies outside the 500 largest (REGISTRY_KINDS, the newest 2 quarters): newest quarter first, then the largest company
REGISTRY_TODO_SQL = """
SELECT h.link, h.symbol, h.kind, h.title, h.filed, h.fy, h.quarter, h.attempts FROM doc_history h
JOIN unnest($1::text[]) WITH ORDINALITY AS u(symbol, rank) ON u.symbol = h.symbol
WHERE (h.state = 'pending' OR (h.state = 'failed' AND h.attempts < $2 AND h.tried_at < now() - make_interval(days => 3 * h.attempts)))
  AND h.kind = ANY($3::text[]) AND (h.fy * 10 + h.quarter) = ANY($4::int[])
ORDER BY h.fy DESC, h.quarter DESC, u.rank, h.filed DESC
LIMIT $5
"""


# task #899: the results filings of the Rs 500 crore set, newest quarter for every company first (largest first), then the older quarter
WIDE_TODO_SQL = """
SELECT h.link, h.symbol, h.kind, h.title, h.filed, h.fy, h.quarter, h.attempts FROM doc_history h
JOIN unnest($1::text[]) WITH ORDINALITY AS u(symbol, rank) ON u.symbol = h.symbol
WHERE (h.state = 'pending' OR (h.state = 'failed' AND h.attempts < $2 AND h.tried_at < now() - make_interval(days => 3 * h.attempts)))
  AND h.kind = ANY($3::text[]) AND (h.fy * 10 + h.quarter) = ANY($4::int[])
ORDER BY h.fy DESC, h.quarter DESC, u.rank, h.filed DESC
LIMIT $5
"""


# point 9: the newest annual report of the companies outside the 500 largest, the largest first
AR_TODO_SQL = """
SELECT h.link, h.symbol, h.kind, h.title, h.filed, h.fy, h.quarter, h.attempts FROM doc_history h
JOIN unnest($1::text[]) WITH ORDINALITY AS u(symbol, rank) ON u.symbol = h.symbol
WHERE (h.state = 'pending' OR (h.state = 'failed' AND h.attempts < $2 AND h.tried_at < now() - make_interval(days => 3 * h.attempts)))
  AND h.kind = 'Annual report' AND h.fy = $3
ORDER BY u.rank, h.filed DESC
LIMIT $4
"""


async def todo_rows(conn: Any, uni: List[str], extras: List[str], limit: int, today: date, ar: Optional[List[str]] = None,
                    wide: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """The run's filings to read, in order: every pending filing of the 500 largest first (TODO_SQL, up to `limit`); the registry companies
    outside them only in what is left of `limit` (REGISTRY_TODO_SQL), each marked `registry`; then, only with point 9's switch on (`ar`), the
    newest annual reports of the companies outside the 500 largest in what is left after both (AR_TODO_SQL), each marked `ar`; last of all (task
    #899), the results filings of the Rs 500 crore set in what is left after all of them (WIDE_TODO_SQL), each marked `wide`. Tested (the order is
    the coordinator's condition)."""
    todo = [dict(r) for r in await conn.fetch(TODO_SQL, uni, MAX_ATTEMPTS, NEW_DAYS, limit)]
    left = limit - len(todo)
    if left > 0 and extras:
        periods = [fy * 10 + q for fy, q in registry_periods(today)]
        todo += [dict(r, registry=True) for r in await conn.fetch(REGISTRY_TODO_SQL, extras, MAX_ATTEMPTS, list(REGISTRY_KINDS), periods, left)]
    left = limit - len(todo)
    if left > 0 and ar:
        seen = {r["link"] for r in todo}
        todo += [dict(r, ar=True) for r in await conn.fetch(AR_TODO_SQL, ar, MAX_ATTEMPTS, ar_year(today), left) if r["link"] not in seen]
    left = limit - len(todo)
    if left > 0 and wide:
        seen = {r["link"] for r in todo}
        periods = [fy * 10 + q for fy, q in registry_periods(today)]
        todo += [dict(r, wide=True) for r in await conn.fetch(WIDE_TODO_SQL, wide, MAX_ATTEMPTS, list(WIDE_KINDS), periods, left) if r["link"] not in seen]
    return todo


async def _mark(store: Any, link: str, state: str, reason: Optional[str] = None, pages: Optional[int] = None, chars: Optional[int] = None,
                tried: bool = True) -> None:
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE doc_history SET state = $2, reason = $3, pages = coalesce($4, pages), chars = coalesce($5, chars), "
                           "attempts = attempts + $6, tried_at = CASE WHEN $6 = 1 THEN now() ELSE tried_at END, "
                           "kept_at = CASE WHEN $2 IN ('kept', 'letter') THEN now() ELSE kept_at END WHERE link = $1",
                           link, state, reason, pages, chars, 1 if tried else 0)


def _host(fetcher: Any, link: str) -> str:
    """The archive host a link is fetched from (the fetcher's canonical address when it has one)."""
    from urllib.parse import urlsplit
    canon = getattr(fetcher, "canonical", None)
    try:
        return urlsplit(canon(link) if callable(canon) else link).hostname or ""
    except Exception:
        return urlsplit(link).hostname or ""


async def read_one(store: Any, fetcher: Any, row: Dict[str, Any]) -> str:
    """One history filing: its kept text when FinLit already has it, else downloaded and kept. Returns the new state."""
    from .ask import docstore
    from .ask.pages import is_cover_letter
    from .earnings.transcripts import DOC_PDF_BYTES, Blocked, FetchFailed, extract_pages
    link = row["link"]
    have = await docstore.get_pages(store, link)
    if have:
        await _mark(store, link, "kept", None, len(have), sum(len(p) for p in have), tried=False)
        return "kept"
    try:
        pdf = await fetcher.pdf(link, DOC_PDF_BYTES)
    except FetchFailed as e:
        await _mark(store, link, "failed", str(e)[:200])
        return "failed"
    except Blocked as e:
        if "robots.txt" not in str(e):          # this file refused (401/403): asked again after 3, 6 days; robots.txt is the host's word, not the file's
            await _mark(store, link, "failed", str(e)[:200])
        raise
    pages = await asyncio.to_thread(extract_pages, pdf, MAX_PAGES)
    del pdf
    if not pages:
        await _mark(store, link, "failed", "the file does not open as a PDF (cut off or broken); tried again later")
        return "failed"
    if not any(p.strip() for p in pages):
        await _mark(store, link, "scan", f"a scan: {len(pages)} pages with no text layer", len(pages), 0)
        return "scan"
    letter = is_cover_letter(pages)
    if not await docstore.put_pages(store, link, row["symbol"], docstore.doc_kind(row["kind"]), row.get("title"), row.get("filed"), pages):
        await _mark(store, link, "failed", "the text could not be kept (database)")
        return "failed"
    state = "letter" if letter else "kept"
    await _mark(store, link, state, "only the company's covering letter to the exchange" if letter else None, len(pages), sum(len(p) for p in pages))
    return state


async def nse_older(store: Any, fetcher: Any, symbols: List[str], today: date, cur: Dict[str, Any], rep: Dict[str, Any]) -> None:
    """The quarters older than the provider's one year, from NSE's announcement list: a few companies a run, each once a week, the largest first.
    The first refusal ends the lookups for the run, and its reason is kept for the status (nothing is guessed in its place)."""
    from .earnings.transcripts import Blocked, BudgetSpent, FetchFailed
    seen = dict(cur.get("nse") or {})
    since, until = today - timedelta(days=HISTORY_DAYS), today - timedelta(days=330)
    asked = 0
    for sym in symbols:
        if asked >= NSE_LOOKUPS:
            break
        last = _day(seen.get(sym))
        if last and (today - last).days < NSE_EVERY_DAYS:
            continue
        asked += 1
        seen[sym] = today.isoformat()
        try:
            items = await fetcher.nse_announcements(sym, since, until)
        except (Blocked, BudgetSpent) as e:
            rep["nseRefused"] = str(e)[:200] or type(e).__name__
            break
        except FetchFailed as e:
            rep.setdefault("nseErrors", []).append(f"{sym}: {e}"[:120])
            continue
        rows = from_nse(items, sym, today)
        async with store.pool.acquire() as conn:
            rep["nseAdded"] = rep.get("nseAdded", 0) + await save_rows(conn, rows)
    rep["nseAsked"] = asked
    cur["nse"] = seen
    cur["nseState"] = {"at": today.isoformat(), "refused": rep.get("nseRefused"), "asked": asked}


async def run(store: Any, limit: int = 300, max_minutes: float = 25.0, symbols: Optional[List[str]] = None, fetcher: Any = None,
              top: Optional[int] = None, today: Optional[date] = None, gap_s: float = GAP_S, min_slice_minutes: Optional[float] = None) -> Dict[str, Any]:
    from .earnings.transcripts import ARCHIVE_MIRROR, Blocked, BudgetSpent, Fetcher
    started = time.monotonic()
    deadline = started + max_minutes * 60
    share_until = started + min(max_minutes, slice_min() if min_slice_minutes is None else min_slice_minutes) * 60   # the guaranteed share (MIN_SLICE_MIN)
    today = today or date.today()
    n = top if top is not None else env_int("DOC_HISTORY_TOP", TOP)
    async with store.pool.acquire() as conn:
        uni = await universe(conn, n)
    if symbols:
        want = {s.upper() for s in symbols}
        uni = [s for s in uni if s in want] or sorted(want)
    extras: List[str] = []
    ar: List[str] = []
    ar_rep: Dict[str, Any] = {"switch": "off"}
    wide: List[str] = []
    if not symbols:                             # a company no longer among the largest: its unread filings are left, with the reason
        async with store.pool.acquire() as conn:
            extras = await registry_extras(conn, uni)
            wide = await wide_extras(conn, uni, extras)     # task #899: their results filings of the newest 2 quarters are never marked skipped below
            if await ar_on(conn):               # point 9: their newest annual report is wanted, so it is never marked skipped below
                ar = await ar_extras(conn, uni)
                ar_rep = {"switch": "on", "companies": len(ar)}
            fy_ar = ar_year(today)
            periods = [fy * 10 + q for fy, q in registry_periods(today)]
            await conn.execute("UPDATE doc_history SET state = 'skipped', reason = $2 WHERE state IN ('pending', 'failed') AND NOT (symbol = ANY($1::text[])) "
                               "AND NOT (symbol = ANY($3::text[]) AND kind = 'Annual report' AND fy = $4) "
                               "AND NOT (symbol = ANY($5::text[]) AND kind = ANY($6::text[]) AND (fy * 10 + quarter) = ANY($7::int[]))",
                               uni + extras, f"no longer among the {n} largest companies", ar, fy_ar, wide, list(WIDE_KINDS), periods)
            await conn.execute("UPDATE doc_history SET state = 'skipped', reason = $4 WHERE state IN ('pending', 'failed') AND symbol = ANY($1::text[]) "
                               "AND NOT (kind = ANY($2::text[]) AND (fy * 10 + quarter) = ANY($3::int[])) "
                               "AND NOT (symbol = ANY($5::text[]) AND kind = 'Annual report' AND fy = $6)", extras, list(REGISTRY_KINDS), periods,
                               f"a company of the KPI registry outside the {n} largest: only its results filings and presentations of the newest "
                               f"{REGISTRY_QUARTERS} quarters are kept", ar, fy_ar)
    rep: Dict[str, Any] = {"companies": len(uni), "registryCompanies": len(extras), "registryRead": 0, "read": 0, "kept": 0, "letters": 0, "scans": 0, "failed": 0, "fromKeptText": 0, "refused": 0, "stoppedBecause": None}
    given_up: Dict[str, str] = {}               # archive hosts left for this run, with the reason
    refusals: Dict[str, int] = {}               # files refused in a row, per host
    try:
        rep["index"] = await index(store, uni, today, started + max_minutes * 60 * 0.4)
    except Exception as e:                      # the index never stops the read of what is already found
        log.exception("doc-history: index failed")
        rep["index"] = {"error": type(e).__name__}
    try:
        rep["registryIndex"] = await registry_index(store, extras, today)
    except Exception as e:                      # never stops the read of the 500 largest
        log.exception("doc-history: registry index failed")
        rep["registryIndex"] = {"error": type(e).__name__}
    if ar:
        why = ar_disk()
        if why:                                 # point 9 waits below AR_DISK_STOP, whatever the switch says
            ar_rep["waiting"] = why
            ar = []
        else:
            try:
                ar_rep["index"] = await ar_index(store, ar, today)
            except Exception as e:              # never stops the read of the others
                log.exception("doc-history: annual-report index (point 9) failed")
                ar_rep["index"] = {"error": type(e).__name__}
    rep["annualOutside"] = ar_rep
    wide_rep: Dict[str, Any] = {"companies": len(wide), "floorCrore": WIDE_FLOOR_CR} if wide else {"companies": 0}
    if wide:
        why = wide_disk()
        if why:                                 # task #899: they wait below AR_DISK_STOP, as point 9 does
            wide_rep["waiting"] = why
            wide = []
        else:
            try:
                wide_rep["index"] = await wide_index(store, wide, today)
            except Exception as e:              # never stops the read of the others
                log.exception("doc-history: index of the Rs 500 crore set failed")
                wide_rep["index"] = {"error": type(e).__name__}
    rep["resultsOutside"] = wide_rep
    stop = disk_full()
    mb = await store_mb(store)
    cap = env_int("DOC_HISTORY_STORE_CAP_MB", STORE_CAP_MB)
    if stop is None and mb is not None and mb >= cap:
        stop = f"the kept text is {mb:.0f} MB, at its cap of {cap} MB (DOC_HISTORY_STORE_CAP_MB)"
    rep["storeMb"] = mb
    own = fetcher is None
    f = fetcher or Fetcher(budget=limit * 3 + 40)
    last_check = 0.0
    try:
        if stop is None:
            stop = await waiting_for_me(store, share_done=time.monotonic() >= share_until)
            if stop:
                rep["yielded"] = True
        if stop is None:
            try:
                await nse_annual(store, f, uni, today, rep)
            except Exception as e:                  # noqa: BLE001 - the listing never stops the read of what is already found
                log.warning("doc-history: NSE annual-report listing: %s", type(e).__name__)
                rep["nseAnnualReports"] = {"error": type(e).__name__}
            async with store.pool.acquire() as conn:
                todo = await todo_rows(conn, uni, extras, limit, today, ar, wide)
            rep["todo"] = len(todo)
            rep["registryTodo"] = sum(1 for r in todo if r.get("registry"))
            if ar_rep["switch"] == "on":
                ar_rep.update(todo=sum(1 for r in todo if r.get("ar")), read=0)
            if wide:
                wide_rep.update(todo=sum(1 for r in todo if r.get("wide")), read=0)
            registry_stop: Optional[str] = None
            ar_stop: Optional[str] = None
            wide_stop: Optional[str] = None
            for row in todo:
                if row.get("registry") and registry_stop:
                    continue                    # the first refusal on a registry company stopped them for this run
                if row.get("ar") and ar_stop:
                    continue                    # point 9: the same, for the annual reports outside the 500 largest
                if row.get("wide") and wide_stop:
                    continue                    # task #899: the same, for the Rs 500 crore set's results filings

                if time.monotonic() >= deadline:
                    stop = f"reached its {max_minutes:g}-minute run; the next run continues"
                    break
                if time.monotonic() - last_check >= CHECK_EVERY_S:
                    last_check = time.monotonic()
                    stop = await waiting_for_me(store, share_done=time.monotonic() >= share_until) or disk_full()
                    if stop:
                        rep["yielded"] = True
                        break
                host = _host(f, row["link"])
                if host in given_up:            # left for this run: the row stays as it is for the next run
                    continue
                try:
                    state = await read_one(store, f, row)
                    refusals.pop(host, None)
                except Blocked as e:
                    if row.get("registry"):     # the lowest priority: the first refusal stops them for this run (a refused file is asked again in 3 days)
                        registry_stop = str(e)[:160]
                        rep["registryStopped"] = registry_stop
                        continue
                    if row.get("ar"):           # point 9, lower still: the same
                        ar_stop = str(e)[:160]
                        ar_rep["stopped"] = ar_stop
                        continue
                    if row.get("wide"):         # task #899, the lowest: the same
                        wide_stop = str(e)[:160]
                        wide_rep["stopped"] = wide_stop
                        continue
                    # Live 7 Dec 2026: NSE's archive refused robots.txt once and the whole run ended after one file. As filing_text does: robots.txt
                    # refused leaves that host for this run (the file is not blamed); a refused file is kept as failed and the host is asked for the
                    # next file, left only after HOST_REFUSALS refusals in a row. The other hosts (BSE's archive) are still read.
                    msg = str(e)[:160]
                    if "robots.txt" in msg:
                        given_up[host] = msg
                        continue
                    blocked = getattr(f, "blocked", None)
                    if isinstance(blocked, dict):
                        for h in (host, ARCHIVE_MIRROR.get(host)):
                            if h and "robots.txt" not in blocked.get(h, ""):
                                blocked.pop(h, None)
                    refusals[host] = refusals.get(host, 0) + 1
                    rep["refused"] += 1
                    if refusals[host] >= HOST_REFUSALS:
                        given_up[host] = f"{host} refused {HOST_REFUSALS} files in a row ({msg})"
                    state = "failed"
                except BudgetSpent:
                    stop = "the run's request budget is spent; the next run continues"
                    break
                except Exception as e:          # one broken file never stops the run
                    log.warning("doc-history: %s %s: %s", row["symbol"], row["kind"], type(e).__name__)
                    await _mark(store, row["link"], "failed", f"could not be read ({type(e).__name__})")
                    state = "failed"
                rep["read"] += 1
                rep["registryRead"] += 1 if row.get("registry") else 0
                if row.get("ar"):
                    ar_rep["read"] += 1
                if row.get("wide"):
                    wide_rep["read"] += 1
                rep[{"kept": "kept", "letter": "letters", "scan": "scans"}.get(state, "failed")] += 1
                if rep["read"] % 10 == 0:                # a line now and then: the supervisor sees the run is alive (stall_min)
                    print(json.dumps({"progress": {k: rep[k] for k in ("read", "kept", "letters", "scans", "failed")}}), flush=True)
                if gap_s and own:
                    await asyncio.sleep(gap_s)
            if given_up:
                rep["hostsLeft"] = given_up
                if stop is None and len(given_up) >= len({_host(f, r["link"]) for r in todo}):
                    stop = "every archive host refused this run (" + "; ".join(given_up.values())[:200] + "); the next run tries again"
            if stop is None and time.monotonic() < deadline and not symbols:
                async with store.pool.acquire() as conn:
                    cur = await _meta(conn, META_CURSOR)
                await nse_older(store, f, uni, today, cur, rep)
                async with store.pool.acquire() as conn:
                    await _set_meta(conn, META_CURSOR, cur)
    finally:
        if own:
            await f.aclose()
    rep["stoppedBecause"] = stop
    rep["requests"] = getattr(f, "requests", None)
    rep["minutes"] = round((time.monotonic() - started) / 60, 2)
    rep["at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        async with store.pool.acquire() as conn:
            await _set_meta(conn, META_LAST, rep)
    except Exception:
        log.warning("doc-history: the run summary was not kept", exc_info=True)
    return rep


# ------------------------------------------------------------------------------------------------ for the supervisor and the status page
async def has_work(store: Any) -> Optional[bool]:
    """True when a filing waits to be read (pending, or a failed read due again), the stored feed holds documents newer than the index has read,
    or the job never ran. Database only, milliseconds."""
    async with store.pool.acquire() as conn:
        cur = await _meta(conn, META_CURSOR)
        if not cur:
            return True
        if await conn.fetchval("SELECT EXISTS (SELECT 1 FROM doc_history WHERE state = 'pending' OR (state = 'failed' AND attempts < $1 "
                               "AND tried_at < now() - make_interval(days => 3 * attempts)))", MAX_ATTEMPTS):
            last = await _meta(conn, META_LAST)
            # a run that stopped only because the disk or the store cap is full has nothing it can do until that changes
            why = str(last.get("stoppedBecause") or "")
            return not (why.startswith("the disk is") or why.startswith("the kept text is"))
        return bool(await conn.fetchval("SELECT EXISTS (SELECT 1 FROM feed_items WHERE id > $1 AND kind IN ('document', 'result') "
                                        "AND link LIKE 'https://%')", int(cur.get("feedId") or 0)))


STATUS_TTL_S = 60.0
_status_cache: Dict[str, Any] = {}


SIZES_SQL = """
SELECT kind, count(*) AS files, round(avg(pages)) AS avg_pages, percentile_disc(0.9) WITHIN GROUP (ORDER BY pages) AS p90_pages,
       round(avg(chars)) AS avg_chars, percentile_disc(0.9) WITHIN GROUP (ORDER BY chars) AS p90_chars
FROM doc_history WHERE state IN ('kept', 'letter') AND pages IS NOT NULL AND chars IS NOT NULL GROUP BY kind
"""
STORED_SQL = """
SELECT count(*) AS files, round(avg(pg_column_size(d.pages))) AS avg_bytes, max(pg_column_size(d.pages)) AS max_bytes
FROM (SELECT link FROM doc_history WHERE kind = 'Annual report' AND state = 'kept' ORDER BY kept_at DESC NULLS LAST LIMIT 200) h
JOIN document_pages d ON d.link = h.link
"""


async def sizes(conn: Any) -> Dict[str, Any]:
    """Task #887 (A14; the coordinator's measure-first rule for keeping more annual reports): per kind, the files kept and their average and
    90th-percentile pages and characters (doc_history records both per file), and the kept annual reports' stored size in the database
    (average and largest pg_column_size of their text, over the newest 200: what one more report costs on disk). Read-only; one aggregate each."""
    kinds = {r["kind"]: {"files": r["files"], "avgPages": int(r["avg_pages"] or 0), "p90Pages": r["p90_pages"], "avgChars": int(r["avg_chars"] or 0),
                         "p90Chars": r["p90_chars"]} for r in await conn.fetch(SIZES_SQL)}
    st = await conn.fetchrow(STORED_SQL)
    stored = {"files": st["files"], "avgKb": round(float(st["avg_bytes"]) / 1024, 1) if st["avg_bytes"] else None,
              "maxKb": round(float(st["max_bytes"]) / 1024, 1) if st["max_bytes"] else None} if st else None
    return {"byKind": kinds, "annualReportStored": stored,
            "note": "pages and characters of the text doc-history keeps (at most the first 120 pages), not the PDF; stored size after the database's compression"}


async def status(store: Any, today: Optional[date] = None) -> Dict[str, Any]:
    """Counts only, for GET /api/jobs/doc-history: how far the history is, per state, kind and quarter; the last run; what is left and the time left at
    the last run's pace; why older quarters are missing when they are."""
    today = today or date.today()
    hit = _status_cache.get("v")
    if hit and time.monotonic() - hit[0] < STATUS_TTL_S:
        return hit[1]
    quarters, years = wanted(today)
    async with store.pool.acquire() as conn:
        n = env_int("DOC_HISTORY_TOP", TOP)
        uni = await universe(conn, n)
        by_state = {r["state"]: r["n"] for r in await conn.fetch("SELECT state, count(*) AS n FROM doc_history WHERE symbol = ANY($1::text[]) GROUP BY 1", uni)}
        by_kind = await conn.fetch("SELECT kind, state, count(*) AS n FROM doc_history WHERE symbol = ANY($1::text[]) GROUP BY 1, 2", uni)
        by_q = await conn.fetch("SELECT fy, quarter, kind, count(DISTINCT symbol) AS companies FROM doc_history WHERE symbol = ANY($1::text[]) "
                                "AND state IN ('kept', 'letter') GROUP BY 1, 2, 3", uni)
        companies = await conn.fetchval("SELECT count(DISTINCT symbol) FROM doc_history WHERE symbol = ANY($1::text[]) AND state IN ('kept', 'letter')", uni)
        reasons = await conn.fetch("SELECT reason, count(*) AS n FROM doc_history WHERE symbol = ANY($1::text[]) AND state IN ('failed', 'scan') "
                                   "GROUP BY 1 ORDER BY 2 DESC LIMIT 5", uni)
        fresh = await conn.fetchrow("SELECT count(*) FILTER (WHERE state IN ('kept', 'letter')) AS kept, count(*) FILTER (WHERE state = 'pending') AS pending, "
                                    "max(extract(epoch FROM (now() - found_at)) / 3600) FILTER (WHERE state = 'pending') AS oldest_pending_h "
                                    "FROM doc_history WHERE filed >= current_date - $1::int", NEW_DAYS)
        last = await _meta(conn, META_LAST)
        cur = await _meta(conn, META_CURSOR)
    kinds: Dict[str, Dict[str, int]] = {}
    for r in by_kind:
        kinds.setdefault(r["kind"], {})[r["state"]] = r["n"]
    grid: Dict[str, Dict[str, int]] = {}
    for r in by_q:
        grid.setdefault(period_label(r["fy"], r["quarter"]) or "?", {})[r["kind"]] = r["companies"]
    q_rows = [{"period": period_label(fy, q), **{k: grid.get(period_label(fy, q), {}).get(k, 0) for k in ("Results filing", "Investor presentation",
                                                                                                         "Call transcript", "Investor day")}}
              for fy, q in quarters]
    ar_rows = [{"year": period_label(y, 0), "companies": grid.get(period_label(y, 0), {}).get("Annual report", 0)} for y in years]
    left = int(by_state.get("pending", 0))
    per_min = (float(last.get("read") or 0) / float(last.get("minutes") or 0)) if last.get("minutes") else None
    oldest_held = next((r["period"] for r in reversed(q_rows) if any(r[k] for k in ("Results filing", "Investor presentation", "Call transcript"))), None)
    nse = cur.get("nseState") or {}
    out = {
        "job": JOB, "asOf": datetime.now(timezone.utc).isoformat(timespec="seconds"), "universe": len(uni), "companiesWithHistory": companies,
        "quarters": [period_label(fy, q) for fy, q in quarters], "annualReportYears": [period_label(y, 0) for y in years],
        "states": by_state, "kinds": kinds, "byQuarter": q_rows, "annualReports": ar_rows,
        "pending": left, "etaHours": round(left / per_min / 60, 1) if per_min else None,
        "newFilings": {"days": NEW_DAYS, "kept": int(fresh["kept"] or 0), "pending": int(fresh["pending"] or 0),
                       "oldestPendingHours": round(float(fresh["oldest_pending_h"]), 1) if fresh["oldest_pending_h"] is not None else None},
        "failedReasons": [{"reason": r["reason"], "n": r["n"]} for r in reasons],
        "olderQuarters": {"oldestQuarterHeld": oldest_held, "nseLookup": nse or None,
                          "note": ("The provider's stored copy holds one year of filings (about the last 4 quarters); older quarters come from NSE's own "
                                   "announcement list, asked a few companies a night" + (f" (last answer: refused, {nse.get('refused')})" if nse.get("refused") else "")
                                   + ". The history fills to 8 quarters as new filings are kept: nothing is removed before it is 8 quarters old.")},
        "lastRun": {k: last.get(k) for k in ("at", "minutes", "read", "kept", "letters", "scans", "failed", "todo", "requests", "stoppedBecause", "yielded",
                                             "storeMb", "nseAsked", "nseRefused", "refused", "hostsLeft", "registryCompanies", "registryRead", "annualOutside", "resultsOutside",
                                             "nseAnnualReports")} if last else None,
        "lastIndex": (last or {}).get("index"),
        "rules": {"hours": "starts only 21:30 to 08:30 IST, and at weekends", "lane": "the last bulk job; each run reads for at least "
                  f"{slice_min():g} minutes, then steps aside for any job waiting for it; at once for a deploy, or for a waiting job that is late, within "
                  f"{URGENT_WITHIN_MIN:g} minutes of its promise or in its deadline hours", "pace": "one request at a time with a pause, robots.txt obeyed", "diskStopPercent": DISK_STOP_PERCENT,
                  "storeCapMb": env_int("DOC_HISTORY_STORE_CAP_MB", STORE_CAP_MB)},
    }
    try:                                        # task #887 (A14): how big a kept filing is, by kind, as doc-history keeps it (its text, not the PDF)
        async with store.pool.acquire() as conn:
            out["sizes"] = await sizes(conn)
    except Exception:                           # noqa: BLE001 - the counts above stand
        pass
    try:                                        # task #887: NSE's annual-report listing, its probe (structure only) and its switch
        async with store.pool.acquire() as conn:
            ar = await _meta(conn, META_NSE_AR)
            sw = await nse_ar_on(conn)
        out["nseAnnualReports"] = {"switch": "on" if sw else "off", "probe": ar.get("probe"), "companiesAsked": len(ar.get("asked") or {}),
                                   "rule": (f"every run asks NSE's annual-report listing for the largest company and records only its structure; with the "
                                            f"`{NSE_AR_FLAG}` switch on, up to {NSE_AR_PER_RUN} companies a run, largest first, each again after "
                                            f"{NSE_AR_EVERY_DAYS} days; NSE's own hosts only; the first refusal stops it for the run")}
    except Exception:                           # noqa: BLE001 - the counts above stand
        pass
    _status_cache["v"] = (time.monotonic(), out)
    return out


# ------------------------------------------------------------------------------------------------ GET /api/jobs/doc-history (public counts)
def _router() -> Any:
    from fastapi import APIRouter
    from fastapi.responses import Response

    from .auth.routes import NO_STORE
    r = APIRouter(prefix="/api")

    @r.get("/jobs/doc-history")
    async def public_status(request: Request) -> Response:
        """Counts only (like /api/jobs/status): the history's progress per state, kind and quarter, the last run and the time left; never a
        document's text."""
        try:
            body = await status(request.app.state.store)
        except Exception as e:                  # a missing table before the migration, a database fault: said plainly, never a 500 page
            log.warning("doc-history status not read: %s", type(e).__name__)
            body = {"job": JOB, "error": f"the history's status could not be read just now ({type(e).__name__})"}
        return Response(content=json.dumps(body, default=str), media_type="application/json", headers=NO_STORE)

    return r


router = _router()
