"""Task #887 (A14; the coordinator's approval of 21 Dec 2026): doc-history keeps the results filings and investor presentations of the newest 2
quarters of the KPI registry's companies outside the 500 largest, at the lowest priority: only from the budget the 500 largest leave, newest
quarter first, the same request budget, and the first refusal stops them for the run."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, List

import pytest

from earnings_fakes import make_pdf
from finlit import dochistory as DH
from finlit.earnings import transcripts as TR
from test_doc_history_560 import FakeFetcher
from test_integration import ingested, store  # noqa: F401

TOP = ["ZZ887T1", "ZZ887T2"]            # two of "the 500 largest"
EXTRA = ["ZZ887X1", "ZZ887X2"]          # two cement companies outside them, X1 the larger
ALL = TOP + EXTRA


def pg(f):
    return pytest.mark.integration(f)


async def _clean(st: Any) -> None:
    async with st.pool.acquire() as c:
        for t in ("doc_history", "document_pages", "feed_items", "company_classification", "listing_quotes"):
            await c.execute(f"DELETE FROM {t} WHERE symbol = ANY($1::text[])", ALL)   # nosec B608 - constant table names
        await c.execute("DELETE FROM flows_meta WHERE key = ANY($1::text[])", [DH.META_LAST, DH.META_CURSOR, DH.META_REGISTRY_CURSOR])


async def _seed(st: Any, today: date) -> List[str]:
    """Each top company: one pending results filing. Each extra: a results filing and a presentation of the newest quarter, a results filing
    of the quarter before, a call transcript of the newest quarter (not wanted) and a results filing 3 quarters back (not wanted)."""
    (fy0, q0), (fy1, q1), _, (fy3, q3) = TR.recent_quarters(today, 4)
    rows = [(f"https://www.bseindia.com/zz887/{s}-rf0.pdf", s, "Results filing", fy0, q0, 10) for s in TOP]
    for s in EXTRA:
        rows += [(f"https://www.bseindia.com/zz887/{s}-rf0.pdf", s, "Results filing", fy0, q0, 12),
                 (f"https://www.bseindia.com/zz887/{s}-ip0.pdf", s, "Investor presentation", fy0, q0, 11),
                 (f"https://www.bseindia.com/zz887/{s}-rf1.pdf", s, "Results filing", fy1, q1, 100),
                 (f"https://www.bseindia.com/zz887/{s}-tr0.pdf", s, "Call transcript", fy0, q0, 14),
                 (f"https://www.bseindia.com/zz887/{s}-rf3.pdf", s, "Results filing", fy3, q3, 280)]
    async with st.pool.acquire() as c:
        for link, sym, kind, fy, q, ago in rows:
            await c.execute("INSERT INTO doc_history (link, symbol, kind, title, filed, fy, quarter, source) VALUES ($1, $2, $3, $3, $4, $5, $6, 'feed')",
                            link, sym, kind, today - timedelta(days=ago), fy, q)
        await c.executemany("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                            "VALUES ($1, 'Commodities', 'Construction Materials', 'Cement & Cement Products', 'Cement & Cement Products', 'test', 1) "
                            "ON CONFLICT (symbol) DO UPDATE SET industry = EXCLUDED.industry", [(s,) for s in ALL])
    return [r[0] for r in rows]


@pg
async def test_the_500_largest_come_first_and_registry_companies_only_take_the_budget_left(store):  # noqa: F811
    today = date.today()
    await _clean(store)
    try:
        await _seed(store, today)
        async with store.pool.acquire() as c:
            got = await DH.registry_extras(c, TOP)
            assert [s for s in got if s in ALL] == sorted(EXTRA) and not set(TOP) & set(got)         # outside the 500 largest only
            full = await DH.todo_rows(c, TOP, EXTRA, 2, today)                                       # the 500 largest fill the run: none left
            assert [r["symbol"] for r in full] == TOP and not any(r.get("registry") for r in full)
            some = await DH.todo_rows(c, TOP, EXTRA, 5, today)
            assert [r["symbol"] for r in some[:2]] == TOP and all(r.get("registry") for r in some[2:])
            fy0, q0 = TR.recent_quarters(today, 1)[0]
            assert [(r["symbol"], r["kind"], r["fy"], r["quarter"]) for r in some[2:]] == [          # newest quarter first, then the larger company
                ("ZZ887X1", "Investor presentation", fy0, q0), ("ZZ887X1", "Results filing", fy0, q0), ("ZZ887X2", "Investor presentation", fy0, q0)]
            every = await DH.todo_rows(c, TOP, EXTRA, 50, today)
            reg = [r for r in every if r.get("registry")]
            assert len(reg) == 6 and {r["kind"] for r in reg} == {"Results filing", "Investor presentation"}       # no call, no older quarter
            newest = [(r["fy"], r["quarter"]) for r in reg]
            assert newest == sorted(newest, reverse=True) and len(set(newest)) == 2
    finally:
        await _clean(store)


@pg
async def test_a_run_reads_the_500_largest_then_registry_companies_until_the_first_refusal(store, monkeypatch):  # noqa: F811
    today = date.today()
    await _clean(store)

    async def uni(conn, n):
        return list(TOP)

    async def extras(conn, u):
        return list(EXTRA)
    monkeypatch.setattr(DH, "universe", uni)
    monkeypatch.setattr(DH, "registry_extras", extras)
    monkeypatch.setattr("finlit.jobs.resources.disk_percent", lambda path="/": 50.0)
    try:
        links = await _seed(store, today)
        files = {x: make_pdf([["Results"], ["Revenue 100"]]) for x in links}
        x2 = [x for x in links if "ZZ887X2-rf0" in x][0]
        f = FakeFetcher(files, refuse={x2: "www.bseindia.com refused the request (403)"})
        rep = await DH.run(store, fetcher=f, max_minutes=5, gap_s=0)
        assert rep["registryCompanies"] == 2 and rep["registryTodo"] == 6
        assert f.asked[:2] == [links[0], links[1]]                                                        # the 500 largest first, largest first
        x1 = [x for x in links if "ZZ887X1-" in x and ("ip0" in x or "rf0" in x)]
        assert f.asked[2:] == [x1[1], x1[0], [x for x in links if "ZZ887X2-ip0" in x][0], x2]          # then the newest quarter; nothing after the refusal
        assert rep["registryStopped"].startswith("www.bseindia.com refused") and rep["kept"] == 5      # 2 top + X1 two, X2 one, then the refusal
        async with store.pool.acquire() as c:
            st = {r["link"].rsplit("/", 1)[1]: (r["state"], r["reason"] or "") for r in
                  await c.fetch("SELECT link, state, reason FROM doc_history WHERE symbol = ANY($1::text[])", ALL)}
        assert st["ZZ887X1-tr0.pdf"][0] == "skipped" and "newest 2 quarters" in st["ZZ887X1-tr0.pdf"][1]   # not wanted: left, with the reason
        assert st["ZZ887X1-rf3.pdf"][0] == "skipped" and st["ZZ887X2-rf1.pdf"][0] == "pending"           # the next run continues
    finally:
        DH._status_cache.clear()
        await _clean(store)
