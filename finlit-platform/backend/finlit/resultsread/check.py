"""Task #923 step 3: `results-reader-check`, the proof run on the server's own filings (docs/finlit-ai/RESULTS-READER.md).

Read-only: it reads the results filings FinLit already keeps (document_pages, filled by doc-history and filing-day; no fetch of its own), reads
each with the rule reader (pl.read), and puts the reader's quarters beside the stored financials section's (proof.compare). It writes nothing to
the database or the cache and calls no outside service. One filing's pages are in memory at a time; the peak memory is measured and reported.
"""
from __future__ import annotations

import json
import resource
import time
from typing import Any, Dict, List, Optional, Sequence

from . import pl as PL
from . import proof

KIND = "Results filing"


def _peak_mb() -> float:
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 1)      # Linux: kilobytes


async def _symbols(conn: Any, limit: int) -> List[str]:
    """The companies with the most results filings kept, newest filing first: the ones the proof can say the most about."""
    rows = await conn.fetch("SELECT symbol, count(*) AS n, max(filed) AS last FROM document_pages WHERE kind = $1 AND symbol IS NOT NULL "
                            "GROUP BY symbol ORDER BY count(*) DESC, max(filed) DESC NULLS LAST, symbol LIMIT $2", KIND, limit)
    return [r["symbol"] for r in rows]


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
            tables = PL.read(pages or [])
        except Exception as e:      # a reader fault on one filing is reported, never the end of the run
            tables = []
            read_log.append({"link": d["link"], "error": f"{type(e).__name__}: {str(e)[:200]}"})
        pages = None
        readings.append({"link": d["link"], "filed": str(d["filed"] or ""), "tables": tables})
        read_log.append({"link": d["link"], "filed": str(d["filed"] or ""),
                         "tables": [{"basis": t["basis"], "page": t.get("page"), "kept": t["counts"]["kept"], "dropped": t["counts"]["dropped"]}
                                    for t in tables]})
    res = proof.compare(symbol, readings, section, quarters=quarters)
    res["filings"] = read_log
    return res


async def run(store: Any, symbols: Optional[Sequence[str]] = None, limit: int = 50, filings: int = 6, quarters: int = 4,
              max_minutes: float = 20.0, show: int = 200) -> Dict[str, Any]:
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
    return {"status": status, "reader": PL.READER, "summary": proof.summary(results), "skipped": skipped,
            "companies": {r["symbol"]: dict(r["counts"], basis=r["basis"]) for r in results},
            "differences": diffs[:show], "differencesShown": min(len(diffs), show), "differencesAll": len(diffs),
            "peakMb": _peak_mb(), "seconds": round(time.monotonic() - started, 1), "writes": 0}
