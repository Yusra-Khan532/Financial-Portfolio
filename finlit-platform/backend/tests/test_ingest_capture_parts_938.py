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
        frozen_asked.append((path, params.get("period")))
        return {"financials": [{"period_end": "2026-09-30", "year": 2027}]}, iso(10)
    monkeypatch.setattr(finedge._dp, "frozen", frozen)
    monkeypatch.setattr(finedge, "_utcnow", lambda: NOW)
    c, days = _Client(), []
    tok = finedge.KEEP_PARTS.set(PartKeeper(FakeRedis(), "ZZC", read=False, results_at=RESULTS, capture=True, results_quarter=(2026, 9)))
    stok = finedge._STORED.set(days)
    try:
        got, errors = await c._fetch_many(REQS)
    finally:
        finedge.KEEP_PARTS.reset(tok)
        finedge._STORED.reset(stok)
    assert got["pl_annual"] == {"financials": [{"period_end": "2026-09-30", "year": 2027}]} and not errors
    assert sorted(c.asked) == ["/corporate-actions/all", "/quote"]                    # prices and actions never looked up in the stored copy
    assert {p for p, _ in frozen_asked} == {"/financials/ZZC"}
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
    seen, quarters = {}, {}

    async def quick(client, store_, symbol, statement="consolidated", slim=False, low=False):
        k = finedge.KEEP_PARTS.get()
        seen[symbol] = (k.capture, k.read, k.results_at)
        quarters[symbol] = k.results_quarter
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
    assert quarters["ZZCNEW"] == (2026, 9)                                          # filed 20 Nov 2026: it reports on the September quarter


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



def _frozen_with(quarter_end, annual_end, fetched=10):
    async def frozen(path, params):
        end = quarter_end if params.get("period") == "quarterly" else annual_end
        return {"financials": [{"period_end": end}]}, iso(fetched)
    return frozen


STATEMENTS = {"pl_annual": ("/financials/ZZC", {"statement_type": "c", "statement_code": "pl", "period": "annual"}, 5),
              "pl_quarterly": ("/financials/ZZC", {"statement_type": "c", "statement_code": "pl", "period": "quarterly"}, 5),
              "bs_annual": ("/financials/ZZC", {"statement_type": "c", "statement_code": "bs", "period": "annual"}, 5),
              "segments": ("/segment-revenue/ZZC", {"statement_type": "c", "statement_code": "pl", "period": "annual"}, 5)}


async def _run(monkeypatch, frozen, quarter):
    monkeypatch.setattr(finedge._dp, "frozen", frozen)
    monkeypatch.setattr(finedge, "_utcnow", lambda: NOW)
    c = _Client()
    tok = finedge.KEEP_PARTS.set(PartKeeper(FakeRedis(), "ZZC", read=False, results_at=RESULTS, capture=True, results_quarter=quarter))
    try:
        got, _ = await c._fetch_many(STATEMENTS)
    finally:
        finedge.KEEP_PARTS.reset(tok)
    return c.asked


async def test_statements_stored_before_the_filings_quarter_are_all_asked_live(monkeypatch):
    """The coordinator: an answer stored after the filing can still end at the quarter before (the provider takes days to add it). Then every
    statement part is asked live, so one report never mixes parts from before and after a quarter."""
    asked = await _run(monkeypatch, _frozen_with("2026-06-30", "2026-03-31"), (2026, 9))
    assert sorted(asked) == ["/financials/ZZC", "/financials/ZZC", "/financials/ZZC", "/segment-revenue/ZZC"]


async def test_statements_holding_the_filings_quarter_are_taken_from_the_capture(monkeypatch):
    assert await _run(monkeypatch, _frozen_with("2026-09-30", "2026-03-31"), (2026, 9)) == []


async def test_a_march_quarter_filing_also_needs_the_years_columns(monkeypatch):
    assert len(await _run(monkeypatch, _frozen_with("2026-03-31", "2025-03-31"), (2026, 3))) == 4        # FY26 missing: all live
    assert await _run(monkeypatch, _frozen_with("2026-03-31", "2026-03-31"), (2026, 3)) == []             # FY26 there: captured


async def test_no_filing_quarter_known_means_live_statements(monkeypatch):
    assert len(await _run(monkeypatch, _frozen_with("2026-09-30", "2026-03-31"), None)) == 4


async def test_a_captured_part_is_not_kept_so_a_cut_rebuild_still_shows_the_stored_day(monkeypatch):
    """The coordinator: a captured part written to the keeper got at = now, and a cut build's next try read it back as a kept part with no stored
    day, so the report looked fresher than it was. Captured parts are not kept (they are in the database already)."""
    monkeypatch.setattr(finedge._dp, "frozen", _frozen_with("2026-09-30", "2026-03-31"))
    monkeypatch.setattr(finedge, "_utcnow", lambda: NOW)
    r = FakeRedis()
    for _ in range(2):                                                          # the first build is cut; the second builds again
        days, c = [], _Client()
        tok = finedge.KEEP_PARTS.set(PartKeeper(r, "ZZC", read=True, results_at=RESULTS, capture=True, results_quarter=(2026, 9)))
        stok = finedge._STORED.set(days)
        try:
            await c._fetch_many({"pl_quarterly": STATEMENTS["pl_quarterly"]})
        finally:
            finedge.KEEP_PARTS.reset(tok)
            finedge._STORED.reset(stok)
        assert days == [(NOW - timedelta(days=10)).date().isoformat()] and c.asked == []
    assert not [k for k in r.kv if k.startswith("ingest:part:")]


@pytest.mark.parametrize("filed, want", [("2026-11-12", (2026, 9)), ("2026-10-01", (2026, 9)), ("2026-05-20", (2026, 3)), ("2027-01-05", (2026, 12))])
def test_the_filings_quarter_is_the_newest_quarter_end_before_its_date(filed, want):
    from datetime import date
    assert finedge.quarter_before(date.fromisoformat(filed)) == want
