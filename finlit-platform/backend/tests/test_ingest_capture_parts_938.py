"""26 Dec 2026 (task #938, the coordinator): 241 of the top 2,500 have no stored report, and FinEdge's access ends (22 Jan 2027 by the plan,
provisional). The FinEdge capture holds nearly every company's answers (finedge_raw). A build of a company with no stored report, or of one cut
at the cap last time, now takes a part from the capture's stored answer when that answer is fresh enough for it, and asks FinEdge for the rest:
  * prices, price ratios, corporate actions, announcements and the quote: never from the stored copy (always asked live);
  * statements, segments, ratios, growth, basic and annual price ratios: only when stored AFTER the company's latest results filing FinLit holds
    (feed_items, kind 'result'); with no results filing known, never;
  * shareholding: only when its newest quarter is at least the latest quarter already due (21 days after the quarter's end, SEBI Reg 31);
  * dividends: at most 1 day old; profile and peers: at most 7 days old;
  * the stored answer's own fetch day is noted for the report's as-of (meta.providerAsOf), never today's;
  * the accuracy checks are not touched: a company that fails them is still not shown.
The stored copy is read through dataplatform.frozen (the exact request, an indexed read with its own 2 s limit); nothing is written to it."""
from datetime import datetime, timedelta, timezone

import pytest

from finlit import finedge
from finlit.finedge import PartKeeper, capture_fit

NOW = datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)
RESULTS = (NOW - timedelta(days=30)).timestamp()        # the company's latest results filing: 26 Nov 2026


def iso(days_ago):
    return (NOW - timedelta(days=days_ago)).isoformat()


@pytest.mark.parametrize("part, payload, fetched_days_ago, results_at, ok", [
    ("pl_annual", {"financials": [1]}, 10, RESULTS, True),             # stored after the latest results filing
    ("pl_quarterly", {"financials": [1]}, 40, RESULTS, False),         # stored before it: may be the old quarter
    ("bs_annual", {"financials": [1]}, 10, None, False),               # no results filing known: never
    ("segments", {"x": 1}, 5, RESULTS, True),
    ("ratios_pr", {"x": 1}, 5, RESULTS, True),
    ("dividends", {"x": 1}, 0.5, RESULTS, True), ("dividends", {"x": 1}, 2, RESULTS, False),
    ("profile", {"x": 1}, 6, None, True), ("profile", {"x": 1}, 8, None, False), ("peers", {"x": 1}, 3, None, True),
    ("quote", {"x": 1}, 0, RESULTS, False), ("daily_quotes", {"x": 1}, 0, RESULTS, False), ("daily_price_ratios", {"x": 1}, 0, RESULTS, False),
    ("corporate_actions", {"x": 1}, 0, RESULTS, False), ("announcements", {"x": 1}, 0, RESULTS, False),
])
def test_which_stored_answers_are_fresh_enough(part, payload, fetched_days_ago, results_at, ok):
    assert capture_fit(part, payload, iso(fetched_days_ago), results_at, NOW) is ok


def test_shareholding_needs_the_latest_quarter_already_due():
    sep = {"columns": ["Mar 2026", "Jun 2026", "Sep 2026"], "rows": []}
    jun = {"columns": ["Mar 2026", "Jun 2026"], "rows": []}
    assert capture_fit("shareholding", sep, iso(60), None, NOW) is True          # Sep 2026 was due on 21 Oct: held
    assert capture_fit("shareholding", jun, iso(1), None, NOW) is False          # stored yesterday, but Sep 2026 is missing
    assert capture_fit("shareholding", jun, iso(1), None, datetime(2026, 10, 15, tzinfo=timezone.utc)) is True   # before 21 Oct, Jun is the latest due


class _Client(finedge.FinEdgeClient):
    def __init__(self):
        self.asked = []

    async def get(self, path, params=None, timeout=None, retries=None, low=False):
        self.asked.append(path)
        return {"live": path}


REQS = {"pl_annual": ("/financials/ZZC", {"statement_type": "c", "statement_code": "pl", "period": "annual"}, 5),
        "quote": ("/quote", {"symbol": "ZZC"}, 5),
        "corporate_actions": ("/corporate-actions/all", {"symbol": "ZZC", "from_date": "2020-01-01", "to_date": "2027-12-31"}, 5)}


class FakeRedis:
    def __init__(self):
        self.kv = {}

    async def get(self, k):
        return self.kv.get(k)

    async def set(self, k, v, ex=None):
        self.kv[k] = v

    async def sadd(self, *a):
        pass

    async def expire(self, *a):
        pass

    async def zadd(self, *a, **k):
        pass

    async def zcard(self, *a):
        return 0


async def test_a_build_takes_a_fresh_stored_answer_notes_its_day_and_asks_live_for_prices_and_actions(monkeypatch):
    frozen_asked = []

    async def frozen(path, params):
        frozen_asked.append(path)
        return {"financials": [{"year": 2026}]}, iso(10)
    monkeypatch.setattr(finedge._dp, "frozen", frozen)
    monkeypatch.setattr(finedge, "_utcnow", lambda: NOW)
    c, days = _Client(), []
    tok = finedge.KEEP_PARTS.set(PartKeeper(FakeRedis(), "ZZC", read=False, results_at=RESULTS, capture=True))
    stok = finedge._STORED.set(days)
    try:
        got, errors = await c._fetch_many(REQS)
    finally:
        finedge.KEEP_PARTS.reset(tok)
        finedge._STORED.reset(stok)
    assert got["pl_annual"] == {"financials": [{"year": 2026}]} and not errors
    assert sorted(c.asked) == ["/corporate-actions/all", "/quote"] and frozen_asked == ["/financials/ZZC"]   # prices and actions never looked up
    assert days == [(NOW - timedelta(days=10)).date().isoformat()]                                          # the stored answer's own day


async def test_a_stale_stored_answer_is_not_used_and_a_company_without_capture_never_looks(monkeypatch):
    async def frozen(path, params):
        return {"financials": [1]}, iso(40)                                     # before the latest results filing
    monkeypatch.setattr(finedge._dp, "frozen", frozen)
    monkeypatch.setattr(finedge, "_utcnow", lambda: NOW)
    for capture in (True, False):
        c = _Client()
        tok = finedge.KEEP_PARTS.set(PartKeeper(FakeRedis(), "ZZC", read=False, results_at=RESULTS, capture=capture))
        try:
            got, _ = await c._fetch_many({"pl_annual": REQS["pl_annual"]})
        finally:
            finedge.KEEP_PARTS.reset(tok)
        assert c.asked == ["/financials/ZZC"] and got["pl_annual"] == {"live": "/financials/ZZC"}


async def test_a_stored_copy_that_cannot_be_read_falls_back_to_a_live_call(monkeypatch):
    async def frozen(path, params):
        return None
    monkeypatch.setattr(finedge._dp, "frozen", frozen)
    c = _Client()
    tok = finedge.KEEP_PARTS.set(PartKeeper(FakeRedis(), "ZZC", read=False, results_at=RESULTS, capture=True))
    try:
        got, _ = await c._fetch_many({"pl_annual": REQS["pl_annual"]})
    finally:
        finedge.KEEP_PARTS.reset(tok)
    assert c.asked == ["/financials/ZZC"]


@pytest.mark.parametrize("day, want", [((2026, 12, 26), (2026, 9)), ((2026, 10, 21), (2026, 9)), ((2026, 10, 20), (2026, 6)),
                                       ((2027, 1, 22), (2026, 12)), ((2027, 1, 20), (2026, 9)), ((2026, 4, 25), (2026, 3))])
def test_the_latest_quarter_already_due(day, want):
    assert finedge._latest_due_quarter(datetime(*day, 12, tzinfo=timezone.utc)) == want


from finlit import worker  # noqa: E402
from test_integration import store  # noqa: E402,F401


@pytest.mark.integration
async def test_ingest_many_takes_from_the_capture_only_for_a_company_with_no_stored_report_or_cut_last_time(store, monkeypatch):  # noqa: F811
    seen = {}

    async def quick(client, store_, symbol, statement="consolidated", slim=False, low=False):
        k = finedge.KEEP_PARTS.get()
        seen[symbol] = (k.capture, k.read, k.results_at)
        return {"symbol": symbol, "status": "ok", "errors": {}}
    monkeypatch.setattr(worker, "ingest_one", quick)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM snapshots WHERE symbol IN ('ZZCBUILT', 'ZZCNEW', 'ZZCCUT')")
        await conn.execute("DELETE FROM feed_items WHERE symbol IN ('ZZCBUILT', 'ZZCNEW', 'ZZCCUT')")
        await conn.execute("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES "
                           "('ZZCBUILT', 'consolidated', 'summary', '{}', 'e', now()), ('ZZCCUT', 'consolidated', 'summary', '{}', 'e', now())")
        await conn.execute("INSERT INTO feed_items (kind, title, symbol, item_date, dedupe, created_at) VALUES "
                           "('result', 'Q2', 'ZZCNEW', '2026-11-20', 'zzcnew-1', '2026-11-20T10:00:00+00:00')")

    class _C:
        calls, throttled = 0, 0
    try:
        await worker.ingest_many(_C(), store, [("ZZCBUILT", "consolidated"), ("ZZCNEW", "consolidated"), ("ZZCCUT", "consolidated")],
                                 parallel=1, company_timeout_s=5.0, long_for={"ZZCCUT"}, long_timeout_s=5.0)
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM snapshots WHERE symbol IN ('ZZCBUILT', 'ZZCNEW', 'ZZCCUT')")
            await conn.execute("DELETE FROM feed_items WHERE symbol IN ('ZZCBUILT', 'ZZCNEW', 'ZZCCUT')")
    assert seen["ZZCBUILT"] == (False, False, None)                                 # a stored report is refreshed live
    assert seen["ZZCNEW"][:2] == (True, False) and seen["ZZCNEW"][2] == datetime(2026, 11, 20, 10, tzinfo=timezone.utc).timestamp()
    assert seen["ZZCCUT"][:2] == (True, True)                                       # cut last time: its kept parts and the capture


async def test_no_part_comes_from_the_capture_when_the_stored_reports_cannot_be_read(monkeypatch):
    seen = []

    async def quick(client, store_, symbol, statement="consolidated", slim=False, low=False):
        seen.append(finedge.KEEP_PARTS.get().capture)
        return {"symbol": symbol, "status": "ok", "errors": {}}
    monkeypatch.setattr(worker, "ingest_one", quick)

    class _S:
        redis = None

    class _C:
        calls, throttled = 0, 0
    await worker.ingest_many(_C(), _S(), [("ZZX", "consolidated")], parallel=1, company_timeout_s=1.0)
    assert seen == [False]
