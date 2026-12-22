"""Task #768 (FinLit AI plan C2): measure the filing-day job on REAL filings, on a local database, before it ships.

It copies real filings from FinLit's public News & filings list (/api/feed: the companies' results filings, presentations and transcripts, with
their exchange links) and each company's NSE industry (the Learn doc /api/learn/entity names) into a LOCAL database as if FinLit had just stored
them, then runs the job (finlit/filingday.run) with the real polite fetcher against the exchange archive, and reports per filing the seconds from
"FinLit stored it" to each update, and the process's memory. The answer model (articles) and Perplexity are not called (no keys here); their time
is the live job's to measure (GET /api/jobs/filing-day after the deploy).

    TEST_DATABASE_URL=postgresql://finlit:finlit@localhost:5432/finlit_test TEST_REDIS_URL=redis://localhost:6379/15 \
        python scripts/filing_day_measure.py --symbols HDFCBANK,TCS --from 2026-10-15 --to 2026-10-31

Never point it at the live database: it writes test rows (feed_items, company_classification, filing_day, doc_change) and removes them again."""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import resource
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

SITE = "https://finlitventures.com"


def rss_mb() -> float:
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", required=True)
    ap.add_argument("--from", dest="frm", required=True)
    ap.add_argument("--to", required=True)
    ap.add_argument("--limit", type=int, default=60)
    ap.add_argument("--as-new", action="store_true", help="date the copies today, as a filing of this evening (the What changed lines are written "
                    "only for a quarter whose newest filing is at most 10 days old)")
    a = ap.parse_args()
    db = os.environ.get("TEST_DATABASE_URL", "")
    if not db or "localhost" not in db and "127.0.0.1" not in db:
        print("TEST_DATABASE_URL must name a local test database")
        return 2
    from finlit import dochistory as DH, filingday as FD
    from finlit.config import Settings
    from finlit.feed import save_announcements
    from finlit.learn import tree
    from finlit.store import Store
    syms = [s.strip().upper() for s in a.symbols.split(",") if s.strip()]
    async with httpx.AsyncClient(timeout=60, headers={"User-Agent": "finlit-measure"}) as http:
        r = await http.get(f"{SITE}/api/feed", params={"kind": "result,document", "filed": "true", "symbol": ",".join(syms), "from_date": a.frm,
                                                       "to_date": a.to, "limit": 1000})
        items = r.json().get("items", [])
        cls = {}
        for s in syms:
            e = (await http.get(f"{SITE}/api/learn/entity", params={"symbol": s})).json().get("doc") or {}
            d = next((x for x in tree.doc_list() if x["doc_id"] == e.get("doc_id")), None)
            if d and d.get("sub"):
                cls[s] = (d["macro"], d["sector"], d["industry"], d["sub"])
    base = rss_mb()
    st = await Store.connect(Settings(finedge_api_key="x", finedge_mode="fixtures", database_url=db,
                                      redis_url=os.environ.get("TEST_REDIS_URL", "redis://localhost:6379/15")))
    await st.migrate()

    async def uni(conn, n):
        return syms
    DH.universe = uni
    try:
        async with st.pool.acquire() as conn:
            for t in ("filing_day", "doc_history", "document_pages", "feed_items", "doc_articles"):
                await conn.execute(f"DELETE FROM {t} WHERE symbol = ANY($1::text[])", syms)   # nosec B608 - fixed names
            await conn.execute("DELETE FROM flows_meta WHERE key = ANY($1::text[])", [FD.META_CURSOR, FD.META_LAST])
            for s, (m, sec, ind, sub) in cls.items():
                await conn.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, rule_version) "
                                   "VALUES ($1,$2,$3,$4,$5,1) ON CONFLICT (symbol) DO UPDATE SET macro_sector = $2, sector = $3, industry = $4, basic_industry = $5",
                                   s, m, sec, ind, sub)
            for s in syms:
                rows = [{"date": datetime.now(FD.IST).date().isoformat() if a.as_new else i["date"], "category": i.get("category") or "", "description": i["title"], "link": i["link"]}
                        for i in items if i["symbol"] == s and i.get("link")]
                name = next((i.get("company") for i in items if i["symbol"] == s and i.get("company")), s)
                await conn.execute("INSERT INTO companies (symbol, name) VALUES ($1, $2) ON CONFLICT (symbol) DO UPDATE SET name = EXCLUDED.name", s, name)
                await save_announcements(conn, s, name, rows)
        t0 = time.monotonic()
        rep = await FD.run(st, limit=a.limit, max_minutes=30)
        secs = round(time.monotonic() - t0, 1)
        async with st.pool.acquire() as conn:
            rows = [dict(r) for r in await conn.fetch("SELECT symbol, kind, state, reason, seen_at, kept_at, changed_at, changed_docs FROM filing_day "
                                                      "WHERE symbol = ANY($1::text[]) ORDER BY seen_at, symbol", syms)]
            pages = {r["link"]: r["n"] for r in await conn.fetch("SELECT link, jsonb_array_length(pages) AS n FROM document_pages WHERE symbol = ANY($1::text[])", syms)}
            lines = await conn.fetchval("SELECT count(*) FROM doc_change WHERE line_key LIKE ANY($1::text[])", [f"filing:{s}:%" for s in syms])
            samples = [f"{r['doc_id']}: {r['text_html']}" for r in await conn.fetch(
                "SELECT DISTINCT ON (line_key) doc_id, text_html FROM doc_change WHERE line_key LIKE ANY($1::text[]) ORDER BY line_key, doc_id LIMIT 4",
                [f"filing:{s}:%" for s in syms])]
        kept = [r for r in rows if r["kept_at"]]
        to_kept = [(r["kept_at"] - r["seen_at"]).total_seconds() for r in kept]
        to_line = [(r["changed_at"] - r["seen_at"]).total_seconds() for r in rows if r["changed_at"]]
        out = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "symbols": syms, "classified": len(cls), "feedItems": len(items),
               "filings": len(rows), "states": {s: sum(1 for r in rows if r["state"] == s) for s in {r["state"] for r in rows}},
               "pagesKept": sum(pages.values()), "runSeconds": secs, "requests": rep.get("find"),
               "secondsStoredToKept": {"median": FD.quantile(to_kept, 0.5), "max": max(to_kept) if to_kept else None},
               "secondsStoredToWhatChanged": {"median": FD.quantile(to_line, 0.5), "max": max(to_line) if to_line else None},
               "whatChangedLines": lines, "sampleLines": samples, "memoryMb": {"beforeRun": base, "peak": rss_mb()},
               "failedReasons": sorted({r["reason"] for r in rows if r["state"] == "failed" and r["reason"]})}
        print(json.dumps(out, default=str, indent=1))
    finally:
        async with st.pool.acquire() as conn:
            for t in ("filing_day", "doc_history", "document_pages", "feed_items", "doc_articles", "company_classification"):
                await conn.execute(f"DELETE FROM {t} WHERE symbol = ANY($1::text[])", syms)   # nosec B608 - fixed names
            await conn.execute("DELETE FROM doc_change WHERE line_key LIKE ANY($1::text[])", [f"filing:{s}:%" for s in syms])
            await conn.execute("DELETE FROM flows_meta WHERE key = ANY($1::text[])", [FD.META_CURSOR, FD.META_LAST])
        await st.close()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
