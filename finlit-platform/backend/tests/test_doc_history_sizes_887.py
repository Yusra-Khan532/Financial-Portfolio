"""Task #887 (A14; the coordinator's measure-first rule before keeping more annual reports): /api/jobs/doc-history gives, per kind, the files
kept with their average and 90th-percentile pages and characters, and the kept annual reports' stored size in the database. Read-only."""
from __future__ import annotations

import json
from datetime import date
from typing import Any

import pytest

from finlit import dochistory as DH
from test_integration import ingested, store  # noqa: F401

SYMS = ["ZZSZ1", "ZZSZ2"]


async def _clean(st: Any) -> None:
    async with st.pool.acquire() as c:
        await c.execute("DELETE FROM doc_history WHERE symbol = ANY($1::text[])", SYMS)
        await c.execute("DELETE FROM document_pages WHERE symbol = ANY($1::text[])", SYMS)


@pytest.mark.integration
async def test_sizes_by_kind_and_the_stored_size_of_kept_annual_reports(store):  # noqa: F811
    await _clean(store)
    try:
        async with store.pool.acquire() as c:
            before = await DH.sizes(c)
            rows = [(f"https://x/zzsz/{i}.pdf", SYMS[i % 2], "Annual report", 2026, 0, p, ch) for i, (p, ch) in enumerate([(100, 400000), (120, 520000)])]
            rows += [(f"https://x/zzsz/r{i}.pdf", SYMS[0], "Results filing", 2027, 2, 10 + i, 30000 + i) for i in range(10)]
            for link, sym, kind, fy, q, pages, chars in rows:
                await c.execute("INSERT INTO doc_history (link, symbol, kind, title, filed, fy, quarter, source, state, pages, chars, kept_at) "
                                "VALUES ($1, $2, $3, $3, $4, $5, $6, 'feed', 'kept', $7, $8, now())", link, sym, kind, date(2026, 9, 1), fy, q, pages, chars)
                if kind == "Annual report":
                    await c.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, $2, $3, 'ar', $4, $5::jsonb)",
                                    link, sym, kind, date(2026, 9, 1), json.dumps(["Annual report text " * 200] * 3))
            got = await DH.sizes(c)
        ar, rf = got["byKind"]["Annual report"], got["byKind"]["Results filing"]
        b_ar = (before["byKind"].get("Annual report") or {}).get("files", 0)
        assert ar["files"] == b_ar + 2 and rf["files"] >= 10
        if b_ar == 0:
            assert ar["avgPages"] == 110 and ar["p90Pages"] == 120 and ar["avgChars"] == 460000 and ar["p90Chars"] == 520000
        assert got["annualReportStored"]["files"] >= 2 and got["annualReportStored"]["avgKb"] > 0 and got["annualReportStored"]["maxKb"] >= got["annualReportStored"]["avgKb"]
        DH._status_cache.clear()
        st = await DH.status(store)
        assert st["sizes"]["byKind"]["Annual report"]["files"] == ar["files"] and "not the PDF" in st["sizes"]["note"]
    finally:
        DH._status_cache.clear()
        await _clean(store)
