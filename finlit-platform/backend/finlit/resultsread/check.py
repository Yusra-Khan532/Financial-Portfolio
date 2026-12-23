"""Task #923 step 3: `results-reader-check`, the proof run on the server's own filings (docs/finlit-ai/RESULTS-READER.md).

Read-only: it reads the results filings FinLit already keeps (document_pages, filled by doc-history and filing-day; no fetch of its own), reads
each the way the job does (store.tables_for: a bank's by the bank reader, a lender's by Division III, any other's by pl.read), and puts the reader's quarters beside the stored financials section's (proof.compare). It writes nothing to
the database or the cache and calls no outside service. One filing's pages are in memory at a time; the peak memory is measured and reported.
"""
from __future__ import annotations

import json
import resource
import time
from typing import Any, Dict, List, Optional, Sequence

from . import pl as PL
from . import proof
from . import store as ST

KIND = "Results filing"


def _peak_mb() -> float:
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 1)      # Linux: kilobytes


async def _symbols(conn: Any, limit: int) -> List[str]:
    """The companies with the most results filings kept, newest filing first: the ones the proof can say the most about."""
    rows = await conn.fetch("SELECT symbol, count(*) AS n, max(filed) AS last FROM document_pages WHERE kind = $1 AND symbol IS NOT NULL "
                            "GROUP BY symbol ORDER BY count(*) DESC, max(filed) DESC NULLS LAST, symbol LIMIT $2", KIND, limit)
    return [r["symbol"] for r in rows]


async def industry_of(conn: Any, symbol: str) -> Optional[str]:
    """The company's NSE industry (company_classification), which picks its reader; None (no row) reads by pl.read."""
    row = await conn.fetchrow("SELECT industry FROM company_classification WHERE symbol = $1", symbol)
    return row["industry"] if row else None


async def _section(store: Any, symbol: str) -> Optional[Dict[str, Any]]:
    hit = await store.get_section(symbol, "consolidated", "financials")
    if not hit:
        return None
    try:
        return json.loads(bytes(hit[0]))
    except ValueError:
        return None


async def check_company(store: Any, symbol: str, filings: int = 6, quarters: int = 4) -> Dict[str, Any]:
    """One company: its newest `filings` results filings read, one at a time, then compared with its stored quarters."""
    section = await _section(store, symbol)
    if section is None:
        return {"symbol": symbol, "skipped": "no stored financials section"}
    async with store.pool.acquire() as conn:
        industry = await industry_of(conn, symbol)
        docs = await conn.fetch("SELECT link, filed FROM document_pages WHERE symbol = $1 AND kind = $2 ORDER BY filed DESC NULLS LAST, link LIMIT $3",
                                symbol, KIND, filings)
    readings: List[Dict[str, Any]] = []
    read_log: List[Dict[str, Any]] = []
    for d in docs:
        async with store.pool.acquire() as conn:
            pages = await conn.fetchval("SELECT pages FROM document_pages WHERE link = $1", d["link"])
        if isinstance(pages, str):
            pages = json.loads(pages)
        try:
            tables = ST.tables_for(industry, pages or [], d["filed"])
        except Exception as e:      # a reader fault on one filing is reported, never the end of the run
            tables = []
            read_log.append({"link": d["link"], "error": f"{type(e).__name__}: {str(e)[:200]}"})
        pages = None
        readings.append({"link": d["link"], "filed": str(d["filed"] or ""), "tables": tables})
        read_log.append({"link": d["link"], "filed": str(d["filed"] or ""), "reader": ST.reader_for(industry),
                         "tables": [{"basis": t["basis"], "page": t.get("page"), "kept": t["counts"]["kept"], "dropped": t["counts"]["dropped"],
                                     "labelInferred": t["counts"].get("labelInferred", 0)} for t in tables]})
    res = proof.compare(symbol, readings, section, quarters=quarters)
    res["filings"] = read_log
    return res


def coverage(results: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """How much of what is kept the reader could read, apart from how well what it read matches: filings read / filings stored, and the rows
    named by their place (the label the PDF lost) by what fixed them. Pure."""
    logs = [f for r in results for f in r.get("filings") or [] if "tables" in f]
    stored = len(logs)
    read = sum(1 for f in logs if f["tables"])
    kept = sum(t["kept"] for f in logs for t in f["tables"])
    dropped = sum(t["dropped"] for f in logs for t in f["tables"])
    return {"filingsStored": stored, "filingsRead": read, "filingsReadPct": round(100.0 * read / stored, 2) if stored else None,
            "figuresKept": kept, "figuresDropped": dropped,
            "labelInferred": sum(t.get("labelInferred", 0) for f in logs for t in f["tables"]),
            "notRead": [f["link"] for f in logs if not f["tables"]][:50]}


async def run(store: Any, symbols: Optional[Sequence[str]] = None, limit: int = 20, filings: int = 6, quarters: int = 4,
              max_minutes: float = 10.0, show: int = 200) -> Dict[str, Any]:
    """The proof over `symbols` (or the `limit` companies with the most results filings kept). Returns the summary, each company's counts and
    up to `show` differences with their causes. Read-only."""
    started = time.monotonic()
    if not symbols:
        async with store.pool.acquire() as conn:
            symbols = await _symbols(conn, limit)
    results: List[Dict[str, Any]] = []
    skipped: Dict[str, str] = {}
    status = "ok"
    for sym in symbols:
        if time.monotonic() - started > max_minutes * 60:
            status = "partial (time)"
            break
        r = await check_company(store, sym.strip().upper(), filings=filings, quarters=quarters)
        if r.get("skipped"):
            skipped[r["symbol"]] = r["skipped"]
            continue
        results.append(r)
    diffs = [ln for r in results for ln in r["lines"] if ln["status"] == "differs"]
    return {"status": status, "reader": PL.READER, "coverage": coverage(results), "summary": proof.summary(results), "skipped": skipped,
            "companies": {r["symbol"]: dict(r["counts"], basis=r["basis"]) for r in results},
            "differences": diffs[:show], "differencesShown": min(len(diffs), show), "differencesAll": len(diffs),
            "peakMb": _peak_mb(), "seconds": round(time.monotonic() - started, 1), "writes": 0}
