"""Task #820 (A10): the nightly `insider-trades` job.

The "Insider Trading / SAST" filings FinLit's filing feed already holds (feed_items, any listed company), newest first: each PDF is fetched once
from the exchange's archive with the same polite fetcher as the filing-text job (robots.txt obeyed, one request at a time with a pause, a request
budget, the exchange relay on the server when a host refuses), read by rules (forms.py) and its checked rows kept in insider_trade. Every outcome
is kept in insider_read, so a file is never fetched twice; a file that could not be fetched is tried again after 3, 9 and 27 days, then never.
"""

from __future__ import annotations

import hashlib
import io
import logging
import time
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlsplit

from . import forms

log = logging.getLogger("finlit.insider")

PDF_CAP = 10 * 1024 * 1024       # a Form C is one to three pages (under 1 MB); Dabur's batch of twenty forms is 2.9 MB
PLAIN_PAGES = 40                 # a batch of Form Cs filed together runs to 35 pages
LAYOUT_PAGES = 12                # a Regulation 29 form with its Part B is under 10 pages
RETRY_DAYS = (3, 9, 27)
HOST_REFUSALS = 3

PENDING_SQL = r"""
SELECT f.id, f.symbol, f.company, f.link, f.item_date, f.title, f.category FROM feed_items f LEFT JOIN insider_read r ON r.feed_id = f.id
WHERE f.auto AND f.source = $1 AND f.symbol IS NOT NULL AND f.item_date >= $2
  AND f.link ~* '^https://([a-z0-9-]+\.)*(nseindia\.(com|in)|bseindia\.com)/.*\.pdf'
  AND (f.category ~* 'insider trading|\msast\M|substantial acquisition'
       OR f.title ~* '(regulation|reg\.?)\s*(7\s*\(\s*2|29\s*\(\s*[12])|\msast\M|insider trading|substantial acquisition')
  AND (r.feed_id IS NULL OR (r.status = 'failed' AND r.retry_after IS NOT NULL AND r.retry_after <= now()))
ORDER BY f.item_date DESC, f.id DESC LIMIT $3"""


def doc_key(link: str) -> str:
    """The filing's link, lower case, without its query (the same file asked at nseindia.com or .in is one file)."""
    s = urlsplit((link or "").strip())
    host = (s.hostname or "").lower().replace("nseindia.in", "nseindia.com")
    return f"{host}{s.path}".lower()


def pages_of(pdf: bytes, layout: bool) -> Tuple[List[str], List[str]]:
    """(plain pages, layout pages) of a PDF; empty lists when it has no text layer or cannot be read."""
    from pypdf import PdfReader
    try:
        rd = PdfReader(io.BytesIO(pdf), strict=False)
        if rd.is_encrypted and not rd.decrypt(""):
            return [], []
        plain, lay = [], []
        for i, p in enumerate(rd.pages):
            if i >= PLAIN_PAGES:
                break
            try:
                plain.append((p.extract_text() or "").replace("\x00", ""))
            except Exception:
                plain.append("")
            if layout and i < LAYOUT_PAGES:
                try:
                    lay.append((p.extract_text(extraction_mode="layout") or "").replace("\x00", ""))
                except Exception:
                    lay.append("")
        return plain, lay
    except Exception as exc:
        log.info("could not read an insider-trading PDF: %s", type(exc).__name__)
        return [], []


def read_pdf(pdf: bytes) -> forms.Reading:
    """The form and the checked rows of one file."""
    plain, _ = pages_of(pdf, layout=False)
    text = "\n".join(plain)
    if len(text.split()) < 20:
        return forms.Reading(None, [], "no text (a scanned file)")
    kind = forms.which(text)
    if kind and kind.startswith("sast"):
        plain, lay = pages_of(pdf, layout=True)
        return forms.read(plain, lay)
    if kind is None:
        _, lay = pages_of(pdf, layout=True)
        if forms.which("\n".join(lay)):
            return forms.read(plain, lay)
    return forms.read(plain, [])


INSERT_SQL = """
INSERT INTO insider_trade (symbol, company, source, form, person, category, promoter, direction, how, mode, shares, value_rs, before_shares,
    before_pct, after_shares, after_pct, change_pct, trade_from, trade_to, intimated, filed, checked, feed_id, doc_key, row_no, sha, read_at)
VALUES ($1, $2, 'filing_pdf', $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21, $22, $23, $24, $25, now())
ON CONFLICT (source, doc_key, row_no) DO UPDATE SET symbol = EXCLUDED.symbol, company = EXCLUDED.company, form = EXCLUDED.form,
    person = EXCLUDED.person, category = EXCLUDED.category, promoter = EXCLUDED.promoter, direction = EXCLUDED.direction, how = EXCLUDED.how,
    mode = EXCLUDED.mode, shares = EXCLUDED.shares, value_rs = EXCLUDED.value_rs, before_shares = EXCLUDED.before_shares,
    before_pct = EXCLUDED.before_pct, after_shares = EXCLUDED.after_shares, after_pct = EXCLUDED.after_pct, change_pct = EXCLUDED.change_pct,
    trade_from = EXCLUDED.trade_from, trade_to = EXCLUDED.trade_to, intimated = EXCLUDED.intimated, filed = EXCLUDED.filed,
    checked = EXCLUDED.checked, feed_id = EXCLUDED.feed_id, sha = EXCLUDED.sha, read_at = now()"""

RECORD_SQL = """
INSERT INTO insider_read (feed_id, status, form, rows, reason, tries, read_at, retry_after) VALUES ($1, $2, $3, $4, $5, 1, now(), $6)
ON CONFLICT (feed_id) DO UPDATE SET status = EXCLUDED.status, form = EXCLUDED.form, rows = EXCLUDED.rows, reason = EXCLUDED.reason,
    tries = insider_read.tries + 1, read_at = now(),
    retry_after = CASE WHEN EXCLUDED.status = 'failed' THEN
        CASE insider_read.tries WHEN 1 THEN now() + interval '9 days' WHEN 2 THEN now() + interval '27 days' ELSE NULL END
        ELSE NULL END"""


async def store_reading(conn, row: Dict[str, Any], reading: forms.Reading, sha: Optional[str]) -> int:
    """Keeps the checked rows of one filing and records the outcome. Returns the rows kept."""
    key = doc_key(row["link"])
    for t in reading.trades:
        await conn.execute(
            INSERT_SQL, row["symbol"], t.company or row.get("company"), t.form, t.person, t.category, t.promoter, t.direction, t.how, t.mode,
            t.shares, t.value_rs, t.before_shares, t.before_pct, t.after_shares, t.after_pct, t.change_pct, t.trade_from, t.trade_to,
            t.intimated, row["item_date"], t.checked, row["id"], key, t.row, sha)
    if reading.trades:
        status = "ok"
    elif reading.form is None:
        status = "no_text" if (reading.refused or "").startswith("no text") else "not_form"
    else:
        status = "none"
    await conn.execute(RECORD_SQL, row["id"], status, reading.form, len(reading.trades), reading.refused, None)
    return len(reading.trades)


async def _failed(conn, feed_id: int, reason: str) -> None:
    await conn.execute(RECORD_SQL, feed_id, "failed", None, 0, reason[:300], _utc_in(RETRY_DAYS[0]))


def _utc_in(days: int):
    from datetime import datetime, timezone
    return datetime.now(timezone.utc) + timedelta(days=days)


async def run(store, limit: int = 150, max_minutes: float = 10.0, lookback_days: int = 120, fetcher: Any = None,
              clock=time.monotonic) -> Dict[str, Any]:
    """Reads up to `limit` insider-trading and SAST filings not read yet, newest first, until `max_minutes`; the next run continues."""
    from ..earnings import transcripts as T
    from ..feed import FILING_SOURCE

    t0 = clock()
    since = date.today() - timedelta(days=lookback_days)
    async with store.pool.acquire() as conn:
        todo = await conn.fetch(PENDING_SQL, FILING_SOURCE, since, limit)
    counts: Dict[str, Any] = {"filings": len(todo), "read": 0, "rows": 0, "none": 0, "notForm": 0, "noText": 0, "failed": 0, "hostLeft": 0,
                              "forms": {}}
    reasons: Dict[str, int] = {}
    own = fetcher is None
    f = fetcher or T.Fetcher(budget=limit + 20)
    stop: Optional[str] = None
    refusals: Dict[str, int] = {}
    given_up: Dict[str, str] = {}
    try:
        for r in todo:
            if (clock() - t0) / 60 >= max_minutes:
                stop = f"time budget of {max_minutes:g} min used"
                break
            host = (urlsplit(r["link"] or "").hostname or "").lower()
            if host in given_up:
                counts["hostLeft"] += 1
                continue
            try:
                pdf = await f.pdf(r["link"], cap=PDF_CAP)
            except T.BudgetSpent:
                stop = "request budget used"
                break
            except T.Blocked as e:
                msg = str(e)
                if "robots.txt" in msg:
                    given_up[host] = msg
                    counts["hostLeft"] += 1
                    continue
                refusals[host] = refusals.get(host, 0) + 1
                async with store.pool.acquire() as conn:
                    await _failed(conn, r["id"], f"refused: {msg}")
                counts["failed"] += 1
                reasons["refused"] = reasons.get("refused", 0) + 1
                if refusals[host] >= HOST_REFUSALS:
                    given_up[host] = f"{HOST_REFUSALS} files refused in a row"
                continue
            except Exception as e:                 # a network error or a file over the cap: tried again later
                async with store.pool.acquire() as conn:
                    await _failed(conn, r["id"], f"{type(e).__name__}: {str(e)[:200]}")
                counts["failed"] += 1
                reasons[type(e).__name__] = reasons.get(type(e).__name__, 0) + 1
                continue
            refusals[host] = 0
            reading = read_pdf(pdf)
            sha = hashlib.sha256(pdf).hexdigest()
            del pdf
            async with store.pool.acquire() as conn:
                async with conn.transaction():
                    kept = await store_reading(conn, dict(r), reading, sha)
            counts["read"] += 1
            counts["rows"] += kept
            if reading.form:
                counts["forms"][reading.form] = counts["forms"].get(reading.form, 0) + 1
            if not kept:
                k = "noText" if (reading.refused or "").startswith("no text") else ("notForm" if reading.form is None else "none")
                counts[k] += 1
                if reading.refused:
                    reasons[reading.refused] = reasons.get(reading.refused, 0) + 1
    finally:
        if own and hasattr(f, "aclose"):
            try:
                await f.aclose()
            except Exception as exc:
                log.info("closing the fetcher: %s", type(exc).__name__)
    counts["reasons"] = reasons
    counts["minutes"] = round((clock() - t0) / 60, 2)
    if given_up:
        counts["hostsLeft"] = given_up
    if stop:
        counts["stopped"] = stop
    partial = counts["failed"] and not counts["read"]
    counts["status"] = "partial" if partial else "ok"
    if partial:
        counts["why"] = (f"the exchange refused or did not send {counts['failed']} files; they are tried again after "
                         f"{RETRY_DAYS[0]}, {RETRY_DAYS[1]} and {RETRY_DAYS[2]} days")
    return counts


async def summary(pool) -> Dict[str, Any]:
    """What the reader has done so far: files by outcome, rows by form; for the Console and the scorecard."""
    async with pool.acquire() as conn:
        st = await conn.fetch("SELECT status, count(*) AS n FROM insider_read GROUP BY status")
        fm = await conn.fetch("SELECT form, count(*) AS n, count(DISTINCT symbol) AS companies, max(filed) AS newest FROM insider_trade GROUP BY form")
    return {"files": {r["status"]: r["n"] for r in st},
            "rows": {r["form"]: {"rows": r["n"], "companies": r["companies"], "newest": r["newest"].isoformat() if r["newest"] else None} for r in fm}}
