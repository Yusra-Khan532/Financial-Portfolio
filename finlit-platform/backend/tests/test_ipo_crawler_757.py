"""Task #757: the crawler page of one IPO (/ipo/<id>) reads its record from one copy of every IPO's public record kept in memory, not with two
statements per page. A crawler sweep makes no per-page database call, so the pages keep answering while rolling deploys load the server (on 13-14 Dec
and 18 Dec 2026 the per-page statements passed the 10 s web limit and Google counted 21 IPO pages as server errors). Made-up issues only."""
import asyncio
import json
import time
from datetime import date, datetime, timezone

import pytest

from finlit import ipoapi, seo
from test_seo import BASE
from test_seo_values_662 import IPO_COLUMNS, IPO_ROW

TODAY = date(2026, 12, 18)
LISTED = {**{k: None for k in IPO_COLUMNS}, "ig_id": 2001, "name": "Example Pumps", "nse": "EXPUMP", "board": "sme", "sector": "Capital Goods", "listed": True,
          "issue_price": 120, "issue_size_cr": 48.5, "subscription": 210.4, "open_date": date(2026, 11, 3), "close_date": date(2026, 11, 5),
          "listing_date": date(2026, 11, 10), "listing_price": 150, "listing_pct": 25.0, "gmp": 30, "gmp_pct": 25.0, "day1_open": 151, "day1_high": 158,
          "day1_low": 140, "day1_close": 143.5, "day1_src": "NSE", "last_px": 131.2, "last_px_date": date(2026, 12, 17), "page_symbol": "EXPUMP",
          "issue": json.dumps({"priceLow": 114, "priceHigh": 120, "lotSize": 1000, "kind": "Book Built Issue IPO", "exchanges": ["NSE SME"]}),
          "tt": json.dumps({"listing": "2026-11-10"}), "cats": json.dumps([{"key": "qib", "times": 150.2}, {"key": "retail", "times": 260.9}]),
          "listing_open": 151, "listing_close": 143.5, "quote_price": 130.0, "quote_at": datetime(2026, 12, 17, 10, 0, tzinfo=timezone.utc)}
MORE = {2001: {"ig_id": 2001, "people": json.dumps({"leadManagers": ["Example Capital Ltd"], "registrar": "Example Registry Ltd"}),
               "objects": json.dumps([{"object": "Working capital", "amountCr": 30.0}]), "company": json.dumps({"founded": 2009}),
               "documents": json.dumps({"rhp": "https://example.test/rhp.pdf"})}}
ROWS = {1913: dict(IPO_ROW), 2001: LISTED}


class Store:
    """A made-up database: counts every statement the IPO pages make."""

    def __init__(self, rows=ROWS, fail_bulk=False):
        self.rows, self.fail_bulk, self.calls = dict(rows), fail_bulk, []
        outer = self

        class Conn:
            async def fetch(self, q, *a):
                outer.calls.append(("fetch", q))
                if outer.fail_bulk:
                    raise asyncio.TimeoutError()
                if q is ipoapi.ROWS_SQL:
                    return [dict(r) for r in outer.rows.values()]
                if q is ipoapi.MORE_ALL_SQL:
                    return [dict(m) for m in MORE.values()]
                raise AssertionError(q)

            async def fetchrow(self, q, *a):
                outer.calls.append(("fetchrow", q))
                if q is ipoapi.ROWS_SQL:
                    r = outer.rows.get(a[0])
                    return dict(r) if r else None
                if q is ipoapi.MORE_SQL:
                    m = MORE.get(a[0])
                    return dict(m) if m else None
                raise AssertionError(q)

        class Acq:
            async def __aenter__(self):
                return Conn()

            async def __aexit__(self, *a):
                return False

        class Pool:
            def acquire(self):
                return Acq()

        self.pool = Pool()


def _before(r, more, today):
    """The record exactly as the per-page code built it before task #757 (finlit/web.py, task #665 part 8), kept here to prove the output is unchanged."""
    rec = ipoapi.row(dict(r), today)
    m = dict(more) if more else {}
    rec["more"] = {"issue": ipoapi._j(r["issue"]) or {}, "timetable": ipoapi._j(r["tt"]) or {},
                   **{k: ipoapi._j(m.get(k)) for k in ("people", "objects", "company", "documents")}}
    return rec


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    ipoapi._records.update(t=0.0, rows=None, more=None, task=None, lock=None)
    monkeypatch.setattr(ipoapi, "_today", lambda: TODAY)
    yield
    ipoapi._records.update(t=0.0, rows=None, more=None, task=None, lock=None)


async def test_the_page_is_byte_for_byte_the_page_the_per_page_lookup_made():
    store = Store()
    for ig in (1913, 2001):
        now = seo.render_ipo(BASE, ig, await ipoapi.crawler_record(store, ig))
        was = seo.render_ipo(BASE, ig, _before(ROWS[ig], MORE.get(ig), TODAY))
        assert now == was, ig
        assert now.status == 200 and now.robots == "index"
    assert "Example Capital Ltd" in seo.render_ipo(BASE, 2001, await ipoapi.crawler_record(store, 2001)).body


async def test_a_crawler_sweep_makes_two_statements_in_all_not_two_per_page():
    store = Store(rows={i: {**LISTED, "ig_id": i, "name": f"Example Issue {i}"} for i in range(1, 2201)})
    for i in range(1, 2201):
        assert (await ipoapi.crawler_record(store, i))["name"] == f"Example Issue {i}"
    assert [k for k, _ in store.calls] == ["fetch", "fetch"]          # one read of every record, one of their offer-document details


async def test_many_requests_at_once_after_a_restart_build_the_copy_once():
    store = Store()
    recs = await asyncio.gather(*(ipoapi.crawler_record(store, 2001 if i % 2 else 1913) for i in range(50)))
    assert all(recs) and [k for k, _ in store.calls] == ["fetch", "fetch"]


async def test_a_new_issue_and_a_made_up_number_are_looked_up_on_their_own():
    store = Store()
    await ipoapi.crawler_record(store, 1913)
    store.rows[2500] = {**LISTED, "ig_id": 2500, "name": "Example Newcomer"}     # added by the IPO job after the copy was made
    assert (await ipoapi.crawler_record(store, 2500))["name"] == "Example Newcomer"
    assert await ipoapi.crawler_record(store, 999999) is None
    assert [k for k, _ in store.calls][2:] == ["fetchrow", "fetchrow", "fetchrow"]   # 2500: record and details; 999999: no record, so no details


async def test_an_old_copy_keeps_answering_while_it_is_rebuilt_and_a_failed_rebuild_keeps_it():
    store = Store()
    await ipoapi.crawler_record(store, 2001)
    ipoapi._records["t"] = time.monotonic() - ipoapi.RECORDS_TTL_S - 1
    store.fail_bulk = True                                               # the database is too busy to answer the rebuild
    rec = await ipoapi.crawler_record(store, 2001)                       # answered from the copy at once
    assert rec["name"] == "Example Pumps"
    await asyncio.sleep(0)
    while ipoapi._records["task"]:
        await asyncio.sleep(0)
    assert ipoapi._records["rows"] and (await ipoapi.crawler_record(store, 2001))["name"] == "Example Pumps"
    assert not any(k == "fetchrow" for k, _ in store.calls)


async def test_when_the_copy_cannot_be_built_the_page_is_looked_up_on_its_own():
    store = Store(fail_bulk=True)
    rec = await ipoapi.crawler_record(store, 2001)
    assert seo.render_ipo(BASE, 2001, rec) == seo.render_ipo(BASE, 2001, _before(LISTED, MORE[2001], TODAY))
    assert [k for k, _ in store.calls] == ["fetch", "fetchrow", "fetchrow"]


def test_the_copy_holds_public_ipo_data_only():
    for q in (ipoapi.ROWS_SQL, ipoapi.MORE_ALL_SQL, ipoapi.MORE_SQL):
        assert "user" not in q.lower() and "member" not in q.lower() and "session" not in q.lower()
