"""Task #899 (the coordinator's GO of 27 Dec 2026, after D.B. Corp): doc-history keeps the results filings of the newest 2 quarters of every company
of Rs 500 crore or more outside the 500 largest and outside the KPI registry's companies, last of all: only from what everything else leaves, the
newest quarter for every one of them first, then the older quarter; the first refusal stops them for the run; they wait at AR_DISK_STOP; a filing
set aside earlier as "no longer among the 500 largest" is wanted again, and no other skip is undone."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, List

import pytest

from earnings_fakes import make_pdf
from finlit import dochistory as DH
from finlit.earnings import transcripts as TR
from test_doc_history_560 import FakeFetcher
from test_integration import ingested, store  # noqa: F401

TOP = ["ZZ899T1"]                       # one of "the 500 largest"
EXTRA = ["ZZ899X1"]                     # one registry company outside them
WIDE = ["ZZ899W1", "ZZ899W2"]           # two companies of Rs 500 crore or more, W1 the larger
LOW = ["ZZ899L1"]                       # below the floor
ALL = TOP + EXTRA + WIDE + LOW
CAPS = {"ZZ899T1": 99000.0, "ZZ899X1": 7000.0, "ZZ899W1": 2464.37, "ZZ899W2": 612.5, "ZZ899L1": 480.0}


def pg(f):
    return pytest.mark.integration(f)


async def _clean(st: Any) -> None:
    async with st.pool.acquire() as c:
        for t in ("doc_history", "document_pages", "feed_items", "company_classification", "listing_quotes", "companies"):
            await c.execute(f"DELETE FROM {t} WHERE symbol = ANY($1::text[])", ALL)   # nosec B608 - constant table names
        await c.execute("DELETE FROM flows_meta WHERE key = ANY($1::text[])", [DH.META_LAST, DH.META_CURSOR, DH.META_REGISTRY_CURSOR, DH.META_WIDE_CURSOR])


async def _seed(st: Any, today: date) -> List[str]:
    """The top company and the registry company: one pending results filing of the newest quarter each. Each wide company: a results filing of
    the newest quarter, one of the quarter before, an investor presentation of the newest quarter (not wanted) and a results filing 3 quarters back
    (not wanted). The company below the floor: a results filing of the newest quarter (not wanted)."""
    (fy0, q0), (fy1, q1), _, (fy3, q3) = TR.recent_quarters(today, 4)
    rows = [(f"https://www.bseindia.com/zz899/{s}-rf0.pdf", s, "Results filing", fy0, q0, 10) for s in TOP + EXTRA]
    for s in WIDE:
        rows += [(f"https://www.bseindia.com/zz899/{s}-rf0.pdf", s, "Results filing", fy0, q0, 12),
                 (f"https://www.bseindia.com/zz899/{s}-rf1.pdf", s, "Results filing", fy1, q1, 100),
                 (f"https://www.bseindia.com/zz899/{s}-ip0.pdf", s, "Investor presentation", fy0, q0, 11),
                 (f"https://www.bseindia.com/zz899/{s}-rf3.pdf", s, "Results filing", fy3, q3, 280)]
    rows += [(f"https://www.bseindia.com/zz899/{s}-rf0.pdf", s, "Results filing", fy0, q0, 12) for s in LOW]
    async with st.pool.acquire() as c:
        for link, sym, kind, fy, q, ago in rows:
            await c.execute("INSERT INTO doc_history (link, symbol, kind, title, filed, fy, quarter, source) VALUES ($1, $2, $3, $3, $4, $5, $6, 'feed')",
                            link, sym, kind, today - timedelta(days=ago), fy, q)
        await c.executemany("INSERT INTO companies (symbol, name) VALUES ($1, $1) ON CONFLICT (symbol) DO NOTHING", [(s,) for s in ALL])
        await c.executemany("INSERT INTO listing_quotes (symbol, market_cap) VALUES ($1, $2) ON CONFLICT (symbol) DO UPDATE SET market_cap = EXCLUDED.market_cap",
                            list(CAPS.items()))
    return [r[0] for r in rows]


def _links(links: List[str], *names: str) -> List[str]:
    return [next(x for x in links if x.endswith(f"/{n}.pdf")) for n in names]


@pg
async def test_the_set_is_every_company_of_500_crore_outside_the_largest_and_the_registry_largest_first(store, monkeypatch):  # noqa: F811
    await _clean(store)
    try:
        await _seed(store, date.today())
        async with store.pool.acquire() as c:
            got = [s for s in await DH.wide_extras(c, TOP, EXTRA) if s in ALL]
            assert got == WIDE                                                    # largest first; not the top, not the registry, not below the floor
            monkeypatch.setenv("DOC_HISTORY_WIDE", "0")
            assert await DH.wide_extras(c, TOP, EXTRA) == []
    finally:
        await _clean(store)


@pg
async def test_they_come_after_everything_else_newest_quarter_for_all_first_and_results_filings_only(store):  # noqa: F811
    today = date.today()
    await _clean(store)
    try:
        links = await _seed(store, today)
        (fy0, q0), (fy1, q1) = TR.recent_quarters(today, 2)
        async with store.pool.acquire() as c:
            assert not any(r.get("wide") for r in await DH.todo_rows(c, TOP, EXTRA, 2, today, None, WIDE))      # the others fill the run: none left
            every = await DH.todo_rows(c, TOP, EXTRA, 50, today, None, WIDE)
        assert [r["symbol"] for r in every[:2]] == TOP + EXTRA and not any(r.get("wide") for r in every[:2])
        wide = every[2:]
        assert all(r.get("wide") for r in wide)
        assert [r["link"] for r in wide] == _links(links, "ZZ899W1-rf0", "ZZ899W2-rf0", "ZZ899W1-rf1", "ZZ899W2-rf1")   # newest quarter for all, then the older
        assert [(r["fy"], r["quarter"]) for r in wide] == [(fy0, q0), (fy0, q0), (fy1, q1), (fy1, q1)]
    finally:
        await _clean(store)


@pg
async def test_a_run_reads_them_last_until_the_first_refusal_and_keeps_their_wanted_filings_pending(store, monkeypatch):  # noqa: F811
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
        w2 = _links(links, "ZZ899W2-rf0")[0]
        f = FakeFetcher(files, refuse={w2: "www.bseindia.com refused the request (403)"})
        rep = await DH.run(store, fetcher=f, max_minutes=5, gap_s=0)
        wide = rep["resultsOutside"]
        assert wide["companies"] >= 2 and wide["todo"] >= 4 and "waiting" not in wide
        assert f.asked[:2] == _links(links, "ZZ899T1-rf0", "ZZ899X1-rf0")                       # the 500 largest, then the registry company
        assert f.asked[2:] == _links(links, "ZZ899W1-rf0", "ZZ899W2-rf0")                       # then W1's newest; nothing after W2's refusal
        assert wide["stopped"].startswith("www.bseindia.com refused") and wide["read"] == 1
        async with store.pool.acquire() as c:
            st = {r["link"].rsplit("/", 1)[1]: (r["state"], r["reason"] or "") for r in
                  await c.fetch("SELECT link, state, reason FROM doc_history WHERE symbol = ANY($1::text[])", ALL)}
        assert st["ZZ899W1-rf0.pdf"][0] == "kept" and st["ZZ899W1-rf1.pdf"][0] == "pending" and st["ZZ899W2-rf1.pdf"][0] == "pending"   # the next run continues
        assert st["ZZ899W1-ip0.pdf"][0] == "skipped" and st["ZZ899W1-rf3.pdf"][0] == "skipped"     # not wanted: left, with the reason
        assert st["ZZ899L1-rf0.pdf"][0] == "skipped"                                                # below the floor
        async with store.pool.acquire() as c:
            last = await DH.status(store)
        assert last["lastRun"]["resultsOutside"]["read"] == 1                                       # the job's own output says how many it read
    finally:
        DH._status_cache.clear()
        await _clean(store)


@pg
async def test_they_wait_while_the_disk_is_at_the_annual_reports_stop_and_nothing_else_changes(store, monkeypatch):  # noqa: F811
    today = date.today()
    await _clean(store)

    async def uni(conn, n):
        return list(TOP)

    async def extras(conn, u):
        return list(EXTRA)
    monkeypatch.setattr(DH, "universe", uni)
    monkeypatch.setattr(DH, "registry_extras", extras)
    monkeypatch.setattr("finlit.jobs.resources.disk_percent", lambda path="/": 76.1)        # the server's disk on 27 Dec 2026, 03:59 UTC
    try:
        links = await _seed(store, today)
        f = FakeFetcher({x: make_pdf([["Results"], ["Revenue 100"]]) for x in links})
        rep = await DH.run(store, fetcher=f, max_minutes=5, gap_s=0)
        assert rep["resultsOutside"]["waiting"].startswith("the disk is 76% full") and "75%" in rep["resultsOutside"]["waiting"]
        assert f.asked == _links(links, "ZZ899T1-rf0", "ZZ899X1-rf0")                            # the others read as before; none of the set
        async with store.pool.acquire() as c:
            st = {r["link"].rsplit("/", 1)[1]: r["state"] for r in await c.fetch("SELECT link, state FROM doc_history WHERE symbol = ANY($1::text[])", WIDE)}
        assert st["ZZ899W1-rf0.pdf"] == "pending" and st["ZZ899W2-rf1.pdf"] == "pending"           # still wanted, never set aside while waiting
    finally:
        DH._status_cache.clear()
        await _clean(store)


@pg
async def test_a_filing_set_aside_as_outside_the_largest_is_wanted_again_and_no_other_skip_is_undone(store):  # noqa: F811
    today = date.today()
    await _clean(store)
    try:
        await _seed(store, today)
        async with store.pool.acquire() as c:
            await c.execute("UPDATE doc_history SET state = 'skipped', reason = 'no longer among the 500 largest companies' WHERE symbol = 'ZZ899W1'")
            await c.execute("UPDATE doc_history SET state = 'skipped', reason = 'a scanned letter with no text' WHERE link LIKE '%ZZ899W2-rf0.pdf'")
        rep = await DH.wide_index(store, WIDE, today)
        assert rep["reopened"] == 2                                                                 # W1's two wanted results filings
        async with store.pool.acquire() as c:
            st = {r["link"].rsplit("/", 1)[1]: r["state"] for r in await c.fetch("SELECT link, state FROM doc_history WHERE symbol = ANY($1::text[])", WIDE)}
        assert st["ZZ899W1-rf0.pdf"] == "pending" and st["ZZ899W1-rf1.pdf"] == "pending"
        assert st["ZZ899W1-ip0.pdf"] == "skipped" and st["ZZ899W1-rf3.pdf"] == "skipped"           # not wanted: stays set aside
        assert st["ZZ899W2-rf0.pdf"] == "skipped"                                                   # set aside for another reason: stays
    finally:
        await _clean(store)


@pg
async def test_their_filings_in_the_stored_feed_are_found_with_their_own_cursor(store):  # noqa: F811
    today = date.today()
    await _clean(store)
    fy0, q0 = TR.recent_quarters(today, 1)[0]
    filed = min(TR.quarter_end(fy0, q0) + timedelta(days=20), today)
    title, link = "Financial results for the quarter", "https://nsearchives.nseindia.com/corporate/ZZ899W1_rf0.pdf"
    want = DH.candidate("ZZ899W1", "Outcome of Board Meeting", title, link, filed, "feed", today, feed_kind="result")
    assert want and DH.wide_wanted(want, today)                                   # the job's own reading: a results filing of the newest quarter
    try:
        async with store.pool.acquire() as c:
            await c.execute("INSERT INTO companies (symbol, name) VALUES ('ZZ899W1', 'ZZ899W1') ON CONFLICT (symbol) DO NOTHING")
            await c.execute("INSERT INTO feed_items (kind, title, symbol, company, source, link, item_date, category, auto, dedupe) VALUES "
                            "('result', $1, 'ZZ899W1', 'W1', 'Exchange filing', $2, $3, 'Outcome of Board Meeting', true, 'zz899:w1:rf0')", title, link, filed)
            await c.execute("INSERT INTO feed_items (kind, title, symbol, company, source, link, item_date, category, auto, dedupe) VALUES "
                            "('document', 'Investor Presentation', 'ZZ899W1', 'W1', 'Exchange filing', $1, $2, 'Investor Presentation', true, 'zz899:w1:ip0')",
                            "https://nsearchives.nseindia.com/corporate/ZZ899W1_ip0.pdf", filed)
        rep = await DH.wide_index(store, WIDE, today)
        async with store.pool.acquire() as c:
            got = [dict(r) for r in await c.fetch("SELECT link, kind, state, fy, quarter FROM doc_history WHERE symbol = ANY($1::text[])", WIDE)]
            cur = await DH._meta(c, DH.META_WIDE_CURSOR)
        assert rep["added"] == 1 and got == [{"link": link, "kind": "Results filing", "state": "pending", "fy": want["fy"], "quarter": want["quarter"]}]
        assert int(cur.get("feedId") or 0) > 0                                    # its own cursor: the next run reads only newer stored filings
        again = await DH.wide_index(store, WIDE, today)
        assert again["added"] == 0 and again["feed"] == 0
    finally:
        await _clean(store)
