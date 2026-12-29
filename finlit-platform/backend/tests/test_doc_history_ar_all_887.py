"""Task #887, point 9 (A14; the coordinator's approval of 22 Dec 2026, "behind a switch shipped OFF"): doc-history keeps the newest annual
report of every listed company outside the 500 largest, only with the switch `doc_history_ar_all` on (migration 337, off), only from what is
left of a run after the 500 largest and the registry companies, largest first, never while the disk is at or above 75%, and the first refusal
stops them for the run. Off, nothing changes: their filings stay skipped, as before."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, List

import pytest

from earnings_fakes import make_pdf
from finlit import dochistory as DH
from finlit.earnings import transcripts as TR
from test_doc_history_560 import FakeFetcher
from test_integration import ingested, store  # noqa: F401

TOP = ["ZZ9AT1"]                    # one of "the 500 largest"
OUT = ["ZZ9AO1", "ZZ9AO2"]          # two companies outside them (no registry industry), O1 the larger
ALL = TOP + OUT


def pg(f):
    return pytest.mark.integration(f)


def test_the_wanted_annual_report_is_the_newest_years_only():
    today = date(2026, 12, 22)
    assert DH.ar_year(today) == 2026                                         # FY26, the year ended 31 Mar 2026
    assert DH.ar_wanted({"kind": "Annual report", "fy": 2026}, today)
    assert not DH.ar_wanted({"kind": "Annual report", "fy": 2025}, today)    # the year before: the 500 largest keep two, these one
    assert not DH.ar_wanted({"kind": "Results filing", "fy": 2026}, today)
    assert DH.AR_FLAG == "doc_history_ar_all" and DH.AR_DISK_STOP == 75.0


def test_the_switch_ships_off():
    from pathlib import Path
    sql = (Path(DH.__file__).parent / "migrations" / "337_doc_history_ar_all.sql").read_text()
    assert "('doc_history_ar_all', false)" in sql and "ON CONFLICT (name) DO NOTHING" in sql


async def _clean(st: Any) -> None:
    async with st.pool.acquire() as c:
        for t in ("doc_history", "document_pages", "feed_items", "company_classification", "listing_quotes"):
            await c.execute(f"DELETE FROM {t} WHERE symbol = ANY($1::text[])", ALL)   # nosec B608 - constant table names
        await c.execute("DELETE FROM flows_meta WHERE key = ANY($1::text[])", [DH.META_LAST, DH.META_CURSOR, DH.META_REGISTRY_CURSOR, DH.META_AR_CURSOR])
        await c.execute("INSERT INTO feature_flags (name, enabled) VALUES ($1, false) ON CONFLICT (name) DO UPDATE SET enabled = false", DH.AR_FLAG)


async def _seed(st: Any, today: date) -> List[str]:
    """The top company: a pending results filing. Each outside company: its newest annual report and the year before's, and a results filing."""
    fy = DH.ar_year(today)
    fy0, q0 = TR.recent_quarters(today, 1)[0]
    rows = [(f"https://www.bseindia.com/zz9a/{TOP[0]}-rf.pdf", TOP[0], "Results filing", fy0, q0, 10)]
    for s in OUT:
        rows += [(f"https://www.bseindia.com/zz9a/{s}-ar.pdf", s, "Annual report", fy, 0, 120),
                 (f"https://www.bseindia.com/zz9a/{s}-ar-old.pdf", s, "Annual report", fy - 1, 0, 480),
                 (f"https://www.bseindia.com/zz9a/{s}-rf.pdf", s, "Results filing", fy0, q0, 12)]
    async with st.pool.acquire() as c:
        for link, sym, kind, y, q, ago in rows:
            await c.execute("INSERT INTO doc_history (link, symbol, kind, title, filed, fy, quarter, source) VALUES ($1, $2, $3, $3, $4, $5, $6, 'feed')",
                            link, sym, kind, today - timedelta(days=ago), y, q)
        await c.executemany("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                            "VALUES ($1, 'Services', 'Services', 'Zz Point Nine', 'Zz Point Nine', 'test', 1) "
                            "ON CONFLICT (symbol) DO UPDATE SET industry = EXCLUDED.industry", [(s,) for s in ALL])
        await c.executemany("INSERT INTO listing_quotes (symbol, market_cap) VALUES ($1, $2) ON CONFLICT (symbol) DO UPDATE SET market_cap = EXCLUDED.market_cap",
                            [("ZZ9AO1", 900.0), ("ZZ9AO2", 400.0)])
    return [r[0] for r in rows]


def _patch(monkeypatch, disk: float = 50.0) -> None:
    async def uni(conn, n):
        return list(TOP)

    async def extras(conn, u):
        return []

    async def ar(conn, u):
        return list(OUT)
    monkeypatch.setattr(DH, "universe", uni)
    monkeypatch.setattr(DH, "registry_extras", extras)
    monkeypatch.setattr(DH, "ar_extras", ar)
    monkeypatch.setattr("finlit.jobs.resources.disk_percent", lambda path="/": disk)


async def _states(st: Any) -> dict:
    async with st.pool.acquire() as c:
        return {r["link"].rsplit("/", 1)[1]: (r["state"], r["reason"] or "") for r in
                await c.fetch("SELECT link, state, reason FROM doc_history WHERE symbol = ANY($1::text[])", ALL)}


@pg
async def test_off_nothing_changes_their_filings_stay_skipped(store, monkeypatch):  # noqa: F811
    today = date.today()
    await _clean(store)
    _patch(monkeypatch)
    try:
        links = await _seed(store, today)
        f = FakeFetcher({x: make_pdf([["Annual report"], ["Revenue 100"]]) for x in links})
        rep = await DH.run(store, fetcher=f, max_minutes=5, gap_s=0)
        assert rep["annualOutside"] == {"switch": "off"} and f.asked == [links[0]]          # the 500 largest only
        st = await _states(store)
        assert st["ZZ9AO1-ar.pdf"][0] == "skipped" and "no longer among" in st["ZZ9AO1-ar.pdf"][1]
    finally:
        DH._status_cache.clear()
        await _clean(store)


@pg
async def test_on_the_newest_annual_report_of_each_company_is_read_after_the_largest_until_the_first_refusal(store, monkeypatch):  # noqa: F811
    today = date.today()
    await _clean(store)
    _patch(monkeypatch)
    try:
        links = await _seed(store, today)
        async with store.pool.acquire() as c:
            await c.execute("UPDATE feature_flags SET enabled = true WHERE name = $1", DH.AR_FLAG)
            only_top = await DH.todo_rows(c, TOP, [], 1, today, list(OUT))         # the 500 largest fill the run: none left for these
            assert [r["symbol"] for r in only_top] == TOP and not any(r.get("ar") for r in only_top)
        o2 = [x for x in links if x.endswith("ZZ9AO2-ar.pdf")][0]
        f = FakeFetcher({x: make_pdf([["Annual report"], ["Revenue 100"]]) for x in links}, refuse={o2: "www.bseindia.com refused the request (403)"})
        rep = await DH.run(store, fetcher=f, max_minutes=5, gap_s=0)
        o1 = [x for x in links if x.endswith("ZZ9AO1-ar.pdf")][0]
        assert f.asked == [links[0], o1, o2]                      # the largest first, then the larger outside company; only the newest year
        out = rep["annualOutside"]
        assert out["switch"] == "on" and out["companies"] == 2 and out["todo"] == 2 and out["read"] == 1
        assert out["stopped"].startswith("www.bseindia.com refused")
        st = await _states(store)
        assert st["ZZ9AO1-ar.pdf"][0] == "kept" and st["ZZ9AO2-ar.pdf"][0] in ("pending", "failed")      # asked again on a later run
        assert st["ZZ9AO1-ar-old.pdf"][0] == "skipped" and st["ZZ9AO1-rf.pdf"][0] == "skipped"          # one document a company, nothing else
    finally:
        DH._status_cache.clear()
        await _clean(store)


@pg
async def test_on_but_the_disk_at_75_percent_they_wait_and_say_why(store, monkeypatch):  # noqa: F811
    today = date.today()
    await _clean(store)
    _patch(monkeypatch, disk=76.0)
    try:
        links = await _seed(store, today)
        async with store.pool.acquire() as c:
            await c.execute("UPDATE feature_flags SET enabled = true WHERE name = $1", DH.AR_FLAG)
        f = FakeFetcher({x: make_pdf([["Annual report"], ["Revenue 100"]]) for x in links})
        rep = await DH.run(store, fetcher=f, max_minutes=5, gap_s=0)
        assert f.asked == [links[0]] and "76% full" in rep["annualOutside"]["waiting"]
        st = await _states(store)
        assert st["ZZ9AO1-ar.pdf"][0] == "pending"               # kept for later, never marked skipped while the switch is on
    finally:
        DH._status_cache.clear()
        await _clean(store)
