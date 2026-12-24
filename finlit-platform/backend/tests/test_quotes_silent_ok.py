"""24 Dec 2026 (the coordinator, member-visible): live prices stood at 10:31 IST for hours with the market open while the price jobs said "ok". A run
that stores nothing newer during market hours must be a failure the jobs page shows, never a silent ok:

  * refresh-quotes: it reached hundreds of companies with a stored summary and a price, in market hours, and changed none of them (the provider
    answering with the prices already held, or every fallback older than the price held): "failed: stored nothing newer";
  * refresh-listing: the provider's market-wide list was refused as too short (the last good rows kept, nothing stored): a failure with its reason,
    no longer printed and exited 0.
Outside market hours, or with too few companies to judge, nothing changes."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import pytest

from finlit import worker
from test_quotes_split import FakeStore

MARKET = datetime(2026, 12, 24, 6, 0, tzinfo=timezone.utc)        # Thursday 11:30 IST: market open
EVENING = datetime(2026, 12, 24, 14, 0, tzinfo=timezone.utc)      # 19:30 IST: closed
pg = pytest.mark.integration


class HeldStore(FakeStore):
    """Every company has a stored summary at price 100; nothing is ever saved unless the price changes."""

    def __init__(self, n):
        super().__init__(n, delay=0.0)
        self.saved = []

    async def get_section(self, symbol, statement, section):
        await asyncio.sleep(0)
        self.seen.append(symbol)
        return ('{"quote": {"price": 100, "asOf": "2026-12-24T10:31:00+05:30"}}',)

    async def save_snapshot(self, symbol, statement, sections):
        self.saved.append(symbol)


class Same:
    """The fallback provider answers with the price already held, newer by its trade time: an unchanged price is not rewritten."""

    def __init__(self, price):
        self.price = price

    async def get(self, path, params=None, timeout=None):
        return {"price": self.price}


def _quotes(monkeypatch, price, n=300, traded="2026-12-24T13:00:00+05:30"):
    from finlit import scorelive
    from finlit.screener import jobs as screener_jobs
    monkeypatch.setattr(worker.market, "quote", lambda payload, symbol: {"price": payload["price"], "asOf": traded})

    async def none(*a, **k):
        return None
    monkeypatch.setattr(scorelive, "apply_live_price", none)
    monkeypatch.setattr(screener_jobs, "refresh_metrics_for", none)
    store = HeldStore(n)
    updated = asyncio.run(worker.refresh_quotes(Same(price), store))
    return updated, dict(worker.QUOTES_LAST), store


def test_a_quotes_run_that_changed_nothing_in_market_hours_is_a_failure(monkeypatch):
    updated, stats, store = _quotes(monkeypatch, 100)
    assert updated == 0 and store.saved == []
    assert stats["priced"] == 300 and stats["updated"] == 0 and stats["reached"] == 300 and stats["tradeDays"] == {"2026-12-24": 300}
    bad = worker.quotes_verdict(stats, MARKET)
    assert bad and "stored nothing newer" in bad and "300" in bad
    assert worker.quotes_verdict(stats, EVENING) is None              # after the close an unchanged price is right


def test_an_exchange_holiday_or_a_halt_is_never_a_failure(monkeypatch):
    """The coordinator's guard: on an exchange holiday (or a market-wide halt, or with a provider on an older session) the quotes carry an older
    trade time, so nothing is "stored nothing newer"; a plain note says what was seen. No holiday is guessed: the quotes' own times decide."""
    # 25 Dec 2026 is a weekday and an NSE holiday: the newest trade is the 24th's close
    holiday = datetime(2026, 12, 25, 6, 0, tzinfo=timezone.utc)
    updated, stats, _ = _quotes(monkeypatch, 100, traded="2026-12-24T15:30:00+05:30")
    assert updated == 0 and worker.quotes_verdict(stats, holiday) is None
    note = worker.quotes_note(stats, holiday)
    assert note and "2026-12-24" in note and "holiday" in note
    # a market-wide halt from the open (or a provider still on the last session): no quote carries today's trade time, so no failure
    halted = dict(stats, tradeDays={"2026-12-23": 300})
    assert worker.quotes_verdict(halted, MARKET) is None


def test_no_verdict_before_the_first_ticks_after_the_open(monkeypatch):
    updated, stats, _ = _quotes(monkeypatch, 100)
    assert worker.quotes_verdict(stats, datetime(2026, 12, 24, 3, 55, tzinfo=timezone.utc)) is None     # 09:25 IST
    assert worker.quotes_verdict(stats, datetime(2026, 12, 24, 4, 20, tzinfo=timezone.utc))             # 09:50 IST


def test_a_quotes_run_that_moved_prices_or_saw_too_few_is_fine(monkeypatch):
    updated, stats, _ = _quotes(monkeypatch, 101)
    assert updated == 300 and worker.quotes_verdict(stats, MARKET) is None
    few = {"reached": 40, "priced": 40, "updated": 0, "total": 40}
    assert worker.quotes_verdict(few, MARKET) is None                 # too few to judge
    assert worker.quotes_verdict({}, MARKET) is None                  # no run recorded


def test_the_clock_the_command_reads_is_real_utc():
    now = worker._now_utc()
    assert now.tzinfo is not None and abs((now - datetime.now(timezone.utc)).total_seconds()) < 5


def test_a_refused_listing_is_a_failure_with_its_reason():
    bad = worker.listing_verdict({"refused": True, "quotes": 12, "listed": 5800})
    assert bad and "refused" in bad and "12" in bad and "5800" in bad
    assert worker.listing_verdict({"skipped": "refreshed recently", "at": "x"}) is None
    assert worker.listing_verdict({"listed": 5800, "quoted": 5600, "withPrice": 5500, "fromDhan": 5000, "stoppedTrading": 0}) is None


@pg
async def test_the_commands_exit_non_zero_so_the_jobs_page_shows_it(store, monkeypatch):  # noqa: F811
    from finlit.screener import listing
    from test_integration import make_settings

    async def refused(*a, **k):
        return {"refused": True, "quotes": 12, "listed": 5800}
    monkeypatch.setattr(listing, "refresh_listing", refused)
    assert await worker.main(["refresh-listing", "--force"], settings=make_settings()) == 1

    async def nothing_newer(*a, **k):
        worker.QUOTES_LAST.clear()
        worker.QUOTES_LAST.update(reached=500, priced=480, updated=0, total=5800, tradeDays={"2026-12-24": 480})
        return 0
    monkeypatch.setattr(worker, "refresh_quotes", nothing_newer)
    monkeypatch.setattr(worker, "_now_utc", lambda: MARKET)
    assert await worker.main(["refresh-quotes", "--max-minutes", "1"], settings=make_settings()) == 1
    monkeypatch.setattr(worker, "_now_utc", lambda: EVENING)
    assert await worker.main(["refresh-quotes", "--max-minutes", "1"], settings=make_settings()) == 0


from test_integration import store  # noqa: E402,F401
