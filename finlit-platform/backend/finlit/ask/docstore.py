"""The text of company documents FinLit has already read (task #255), and where to find a company's investor presentation when the Documents list
does not name one. FinLit AI reads a document from here first, then from memory, and only then from the exchange, so a slow or throttled exchange no
longer leaves it with nothing. Written by FinLit AI after a download and by the Discovery job when it reads a presentation (migration 115).

Task #560 (6 Dec 2026): the store keeps a company's filing history, not only its newest document of each kind: the last 8 quarters of results
filings, investor presentations and call transcripts, and its two newest annual reports (HISTORY_DAYS, ANNUAL_KEPT), filled by the doc-history job
(finlit/dochistory.py) and by every read as before. FinLit AI lists and searches them by company and period (`listing`, `history_documents`).

Every function takes the app's store (Postgres pool) and is safe without one (tests, the MCP server without a database): it then returns nothing and
the caller goes on as before. A database fault is logged and never stops an answer or a job."""

from __future__ import annotations

import json
import logging
import re
from datetime import date
from typing import Any, Dict, List, Optional

log = logging.getLogger("finlit.ask.docs")
KEEP_DAYS = 400              # the same window as Discovery's (discovery/service.py LOOKBACK_DAYS)
PRUNE_BATCH = 500            # rows removed per prune, so a prune is always short

# The newest filing the Documents page calls an investor presentation, in the last KEEP_DAYS days: Discovery's own rule (discovery/service.py PENDING_SQL).
FEED_PRESENTATION_SQL = """
SELECT f.title, f.item_date, f.link, f.category FROM feed_items f
WHERE f.kind = 'document' AND f.symbol = $1 AND f.link LIKE 'https://%'
  AND f.item_date >= current_date - $2::int
  AND (coalesce(f.category, '') || ' ' || f.title) ~* 'presentation'
  AND (coalesce(f.category, '') || ' ' || f.title) !~* 'annual report|integrated report|transcript|concall|earnings call'
ORDER BY f.item_date DESC, f.id DESC LIMIT 1
"""
# Task #254: the newest stored filing of any other kind the Documents page shows (call transcript, annual report, results filing), straight from the
# database, for when the Documents list (newest filings only) does not reach it. An annual report is filed once a year, so its window is two years.
KIND_RULES = {
    "Call transcript": ("document", r"transcript|concall|earnings call", r"annual report|integrated report"),
    "Annual report": ("document", r"annual report|integrated report", r"intimation|notice of (agm|annual general)|book closure|record date|newspaper"),
    "Results filing": ("result", r"financial results|outcome of board meeting|results for the (quarter|period|year)",
                       r"board meeting for results|intimation|con\.? ?call|analyst|recording|transcript|press release|newspaper"),
}
KIND_DAYS = {"Annual report": 760}
FEED_KIND_SQL = """
SELECT f.title, f.item_date, f.link, f.category FROM feed_items f
WHERE f.kind = $2 AND f.symbol = $1 AND f.link LIKE 'https://%'
  AND f.item_date >= current_date - $5::int
  AND (coalesce(f.category, '') || ' ' || f.title) ~* $3
  AND (coalesce(f.category, '') || ' ' || f.title) !~* $4
ORDER BY f.item_date DESC, f.id DESC LIMIT 12
"""
HELD_SQL = """
SELECT coalesce(category, '') AS category, title, item_date FROM feed_items
WHERE kind = 'document' AND symbol = $1 AND item_date >= current_date - $2::int ORDER BY item_date DESC LIMIT 200
"""


# Task #560: the history kept. 8 quarters are two years, and a quarter's last filings (the call transcript, the deck) come about two months after it
# ends: 800 days keeps all eight. A company's two newest annual reports stay however old (task #254: a yearly document stays until the next arrives).
HISTORY_DAYS = 800
ANNUAL_KEPT = 2
# Kept documents filed (or, with no date, read) more than $1 days ago, at most $2 a time, except each company's ANNUAL_KEPT newest annual reports.
# Task #560: a newer document of the same kind no longer removes the older ones (it did since task #254), so the quarters before the newest stay.
PRUNE_SQL = """
DELETE FROM document_pages WHERE link IN (
  SELECT x.link FROM (
    SELECT d.link, d.kind, coalesce(d.filed, d.read_at::date) AS day,
           row_number() OVER (PARTITION BY d.symbol, d.kind ORDER BY coalesce(d.filed, d.read_at::date) DESC, d.link) AS newest
    FROM document_pages d) x
  WHERE x.day < current_date - $1::int AND NOT (x.kind = 'Annual report' AND x.newest <= $3::int)
  LIMIT $2)
"""
# Task #560: a company's kept documents (no page text: only the stored size) and the filings the history job has found but not kept, newest first.
KEPT_SQL = """
SELECT d.link, d.kind, d.title, d.filed, d.read_at, h.kind AS hkind, h.fy, h.quarter, h.pages
FROM document_pages d LEFT JOIN doc_history h ON h.link = d.link
WHERE d.symbol = $1 AND coalesce(d.filed, d.read_at::date) >= current_date - $2::int
ORDER BY coalesce(d.filed, d.read_at::date) DESC, d.link LIMIT 200
"""
FOUND_SQL = """
SELECT h.link, h.kind, h.title, h.filed, h.fy, h.quarter, h.state, h.reason, h.attempts FROM doc_history h
WHERE h.symbol = $1 AND h.filed >= current_date - $2::int AND h.state <> 'skipped'
  AND NOT EXISTS (SELECT 1 FROM document_pages d WHERE d.link = h.link)
ORDER BY h.filed DESC, h.link LIMIT 200
"""


def store_of(gw: Any) -> Any:
    """The app's store behind a gateway (the in-process website), or None."""
    st = getattr(getattr(getattr(gw, "app", None), "state", None), "store", None)
    return st if getattr(st, "pool", None) is not None else None


def _day(v: Any) -> Optional[date]:
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v)[:10]) if v else None
    except ValueError:
        return None


async def get_pages(store: Any, link: str) -> Optional[List[str]]:
    if store is None or not link:
        return None
    try:
        async with store.pool.acquire() as conn:
            v = await conn.fetchval("SELECT pages FROM document_pages WHERE link = $1", link)
    except Exception:
        log.warning("document pages not read for %s", link, exc_info=True)
        return None
    if v is None:
        return None
    pages = json.loads(v) if isinstance(v, str) else v
    return [str(p) for p in pages] if isinstance(pages, list) and pages else None


def pg_text(text: Any) -> str:
    """Text PostgreSQL's jsonb accepts. Task #560 (13 Dec 2026): 6 filings failed with "the text could not be kept (database)": a PDF's text can
    hold a NUL or a lone UTF-16 surrogate (half of a pair, from a broken font map), and jsonb refuses both (the whole document was lost). A NUL is
    dropped and a lone surrogate becomes U+FFFD; every other character, valid pairs included, is kept as it was."""
    if not isinstance(text, str):
        return ""
    return _BAD.sub(lambda m: "" if m.group() == "\x00" else "\ufffd", text)


_BAD = re.compile("[\x00\ud800-\udfff]")


async def put_pages(store: Any, link: str, symbol: str, kind: str, title: Optional[str], filed: Any, pages: List[str]) -> bool:
    """Keeps the text of a document read just now. Task #560: the older documents of the same kind and company stay (task #254 removed them), so
    FinLit AI can read every quarter of the history; the prune removes what is older than HISTORY_DAYS. False (logged) when it could not be kept;
    the caller goes on."""
    if store is None or not link or not any(isinstance(p, str) and p.strip() for p in pages or []):
        return False                  # a failed or empty parse is never kept, so the next question downloads the file again
    sym, day = (symbol or "").upper(), _day(filed)
    pages = [pg_text(p) for p in pages]
    try:
        async with store.pool.acquire() as conn:
            await conn.execute(
                "INSERT INTO document_pages (link, symbol, kind, title, filed, pages, read_at) VALUES ($1,$2,$3,$4,$5,$6::jsonb,now()) "
                "ON CONFLICT (link) DO UPDATE SET symbol=$2, kind=$3, title=$4, filed=$5, pages=$6::jsonb, read_at=now()",
                link, sym, kind, title, day, json.dumps(pages))
    except Exception:
        log.warning("document pages not kept for %s", link, exc_info=True)
        return False
    try:                              # task #615: its passages, searchable by keyword at once (the doc-index job adds their meaning)
        from .passages import index_document
        async with store.pool.acquire() as conn:
            await index_document(conn, link, sym, kind, day, pages)
    except Exception:
        safe = str(link).replace("\r", " ").replace("\n", " ")[:300]                  # one line in the log (no forged entries)
        log.warning("document passages not made for %s; the doc-index job makes them", safe, exc_info=True)
    return True


async def discovery_presentation(store: Any, symbol: str) -> Optional[Dict[str, Any]]:
    """The presentation Discovery read for the company (its link, title and date), when the Documents list names none."""
    if store is None:
        return None
    try:
        async with store.pool.acquire() as conn:
            r = await conn.fetchrow("SELECT doc_title, doc_date, doc_link FROM discovery_companies WHERE symbol = $1 AND doc_link LIKE 'https://%'",
                                    symbol.upper())
    except Exception:
        log.warning("discovery presentation not read for %s", symbol, exc_info=True)
        return None
    if not r:
        return None
    return {"title": r["doc_title"], "date": str(r["doc_date"]) if r["doc_date"] else None, "link": r["doc_link"], "from": "discovery"}


async def feed_presentation(store: Any, symbol: str) -> Optional[Dict[str, Any]]:
    """The newest stored filing that says "presentation" in its title or category, in the last 400 days (Discovery's rule), straight from the database
    (the Documents list the tool reads first returns the newest filings only)."""
    if store is None:
        return None
    try:
        async with store.pool.acquire() as conn:
            r = await conn.fetchrow(FEED_PRESENTATION_SQL, symbol.upper(), KEEP_DAYS)
    except Exception:
        log.warning("feed presentation not read for %s", symbol, exc_info=True)
        return None
    if not r:
        return None
    return {"title": r["title"], "date": str(r["item_date"]) if r["item_date"] else None, "link": r["link"], "from": "documents"}


async def feed_documents(store: Any, symbol: str, kind: str) -> List[Dict[str, Any]]:
    """Task #254: the stored filings of one kind (call transcript, annual report, results filing) for the company, newest first, from the database
    (the Documents list the tool reads first returns the newest filings only). Empty without a database or on a fault (logged)."""
    rule = KIND_RULES.get(kind)
    if store is None or rule is None:
        return []
    feed_kind, want, avoid = rule
    try:
        async with store.pool.acquire() as conn:
            rows = await conn.fetch(FEED_KIND_SQL, symbol.upper(), feed_kind, want, avoid, KIND_DAYS.get(kind, KEEP_DAYS))
    except Exception:
        log.warning("%s filings not read for %s", kind.lower(), symbol, exc_info=True)
        return []
    return [{"title": r["title"], "date": str(r["item_date"]) if r["item_date"] else None, "link": r["link"], "category": r["category"],
             "from": "documents"} for r in rows]


async def held(store: Any, symbol: str) -> List[Dict[str, Any]]:
    """The documents FinLit holds for the company in the last 400 days ({category, title, date}), to say what there is when no presentation is."""
    if store is None:
        return []
    try:
        async with store.pool.acquire() as conn:
            rows = await conn.fetch(HELD_SQL, symbol.upper(), KEEP_DAYS)
    except Exception:
        log.warning("documents held not read for %s", symbol, exc_info=True)
        return []
    return [{"category": r["category"], "title": r["title"], "date": str(r["item_date"]) if r["item_date"] else None} for r in rows]


async def prune(store: Any, days: int = HISTORY_DAYS, batch: int = PRUNE_BATCH) -> int:
    """Removes kept documents filed (or, with no date, read) more than `days` ago (task #560: 800, the 8 quarters of the history), at most `batch` at a
    time, keeping each company's ANNUAL_KEPT newest annual reports however old. 0 on any fault (logged)."""
    if store is None:
        return 0
    try:
        async with store.pool.acquire() as conn:
            res = await conn.execute(PRUNE_SQL, days, batch, ANNUAL_KEPT)
        return int(str(res).split()[-1]) if res else 0
    except Exception:
        log.warning("document pages not pruned", exc_info=True)
        return 0


# ------------------------------------------------------------------------------------------------ task #560: the filing history, by company and period
def doc_kind(kind: str) -> str:
    """The kind a history filing is kept and read under: an investor-day or analyst-meet deck is an investor presentation."""
    return "Investor presentation" if kind == "Investor day" else kind


async def listing(store: Any, symbol: str, days: int = HISTORY_DAYS) -> Dict[str, List[Dict[str, Any]]]:
    """Task #560: what FinLit holds for the company over the history window: {"kept": documents whose text is kept, "found": filings found but not
    kept yet (pending, or the reason they could not be read)}, newest first, without the page text. Empty without a database or on a fault (logged)."""
    out: Dict[str, List[Dict[str, Any]]] = {"kept": [], "found": []}
    if store is None:
        return out
    try:
        async with store.pool.acquire() as conn:
            kept = [dict(r) for r in await conn.fetch(KEPT_SQL, symbol.upper(), days)]
            found = [dict(r) for r in await conn.fetch(FOUND_SQL, symbol.upper(), days)]
        out["kept"] = [{"link": r["link"], "kind": r.get("hkind") or r["kind"], "title": r.get("title"),
                        "filed": _day(r.get("filed")) or (r["read_at"].date() if r.get("read_at") else None), "fy": r.get("fy"),
                        "quarter": r.get("quarter"), "pages": r.get("pages")} for r in kept]
        out["found"] = [{"link": r["link"], "kind": r["kind"], "title": r.get("title"), "filed": _day(r.get("filed")), "fy": r.get("fy"),
                         "quarter": r.get("quarter"), "state": r.get("state"), "reason": r.get("reason"), "attempts": r.get("attempts")} for r in found]
    except Exception:
        log.warning("document history not read for %s", symbol, exc_info=True)
        return {"kept": [], "found": []}
    return out


async def history_documents(store: Any, symbol: str, kind: str) -> List[Dict[str, Any]]:
    """Task #560: every filing of one kind (Results filing, Investor presentation, Call transcript, Annual report) FinLit holds for the company over the
    history window (kept, or found by the history job and not read yet), newest first, in the shape read_company_document's list uses, so a question
    about an older quarter reads that quarter's document."""
    got = await listing(store, symbol)
    rows = [d for d in got["kept"] + got["found"] if doc_kind(d["kind"]) == kind and d.get("state") not in ("failed", "scan")]
    rows.sort(key=lambda d: str(d.get("filed") or ""), reverse=True)
    return [{"title": d["title"], "date": str(d["filed"]) if d.get("filed") else None, "link": d["link"], "category": None, "from": "history"} for d in rows]


async def pages_many(store: Any, links: List[str]) -> Dict[str, List[str]]:
    """Task #560: the kept page texts of several documents at once ({link: pages}); empty without a database or on a fault (logged)."""
    if store is None or not links:
        return {}
    try:
        async with store.pool.acquire() as conn:
            rows = await conn.fetch("SELECT link, pages FROM document_pages WHERE link = ANY($1::text[])", list(links))
    except Exception:
        log.warning("document pages not read for %d documents", len(links), exc_info=True)
        return {}
    out: Dict[str, List[str]] = {}
    for r in rows:
        v = r["pages"]
        pages = json.loads(v) if isinstance(v, str) else v
        if isinstance(pages, list) and pages:
            out[r["link"]] = [str(p) for p in pages]
    return out
