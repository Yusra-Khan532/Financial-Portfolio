"""The closing auction (29 Dec 2026, the coordinator; SEBI's circular of 15 Oct 2026, in force 7 Dec 2026; finlit/quotes_live.py): for F&O shares
the close is set in an auction from 15:30 to 15:40, so the API's live price round also runs from 15:41 to 15:50 on a trading day, visitor or not,
until the shared prices hold a trade time of 15:38 or later for the F&O shares, then stops for the day.

Tested here: the window (15:41 to 15:50 only, no visitor needed, market hours unchanged); the stop (after a round, or at once when the quotes job
already brought the prices; no list of F&O shares never stops early); the holiday and the weekend; an older trade time never over a newer one, an
equal one taken (Dhan may give the auction price the last trade's time); both off switches; one round a minute (the same lock)."""
import json
from datetime import date, datetime
from types import SimpleNamespace

import pytest

from finlit import livequote, quotes_live
from finlit.jobs.schedule import market_open
from test_integration import ingested, store  # noqa: F401  (fixtures)
from test_quotes_live_899 import IST_, KEY, RAW, Dhan, _app, _reliance, _visitor

DAY = date(2026, 12, 29)                                            # a Tuesday, a trading day


def at(h, m, s=0, d=DAY):
    return datetime(d.year, d.month, d.day, h, m, s, tzinfo=IST_)


def raw(trade, price=1431.0):
    return {KEY: {**RAW, "last_price": price, "last_trade_time": trade}}


AUCTION = "29/12/2026 15:39:12"                                     # an auction match after the random close
LAST = "29/12/2026 15:29:58"                                        # the last continuous trade


async def _fno(st, symbols=("RELIANCE",)):
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM fno_futures")
        for i, s in enumerate(symbols):
            await conn.execute("INSERT INTO fno_futures (security_id, underlying, expiry, lot_size) VALUES ($1, $2, $3, 250)", str(50000 + i), s, date(2027, 1, 28))


async def _next_minute(st):
    await st.redis.delete(quotes_live.ROUND_KEY)                    # the minute's lock has lapsed


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.setattr(quotes_live, "_fno", {})
    monkeypatch.delenv(quotes_live.SWITCH_ENV, raising=False)
    monkeypatch.delenv(quotes_live.CLOSE_SWITCH_ENV, raising=False)


def test_the_window_is_15_41_to_15_50_on_trading_days_and_market_open_is_unchanged():
    assert not quotes_live.closing_window(at(15, 40, 59))
    assert quotes_live.closing_window(at(15, 41, 1)) and quotes_live.closing_window(at(15, 50, 1))
    assert not quotes_live.closing_window(at(15, 51, 0)) and not quotes_live.closing_window(at(11, 0))
    assert not quotes_live.closing_window(at(15, 45, d=date(2026, 12, 25)))          # Christmas, a listed holiday
    assert not quotes_live.closing_window(at(15, 45, d=date(2026, 12, 27)))          # a Sunday
    assert not market_open(at(15, 30)) and not market_open(at(15, 45)) and market_open(at(15, 29, 59))
    assert not quotes_live.trading_now(at(15, 45))                                   # the session's gate stays as it was


def test_auction_priced_counts_only_today_s_trades_from_15_38_and_never_a_bad_stamp():
    q = lambda t: {"price": 1.0, "asOf": t}  # noqa: E731
    quotes = {"A": q("2026-12-29T15:38:00+05:30"), "B": q("2026-12-29T15:37:59+05:30"), "C": q("2026-12-28T15:39:00+05:30"),
              "D": q("2026-12-29T16:30:00+05:30"), "E": {"price": 1.0}, "F": {}}
    assert quotes_live.auction_priced(quotes, DAY, at(15, 45)) == (1, 5)            # D is more than a minute ahead of now; F has no price


@pytest.mark.integration
async def test_the_closing_rounds_run_without_a_visitor_only_in_the_window(ingested):  # noqa: F811
    await _reliance(ingested)
    await _fno(ingested)
    await _visitor(ingested, on=False)
    d = Dhan(raw(LAST))
    app = _app(ingested, d)
    assert await quotes_live.tick(app, at(15, 40, 1)) is None                       # the auction may still run: no call
    assert await quotes_live.tick(app, at(15, 51, 1)) is None
    assert await quotes_live.tick(app, at(11, 0)) is None                            # in the session a visitor is still needed
    assert d.asked == []
    out = await quotes_live.tick(app, at(15, 41, 1))
    assert out["shared"] == 1 and len(d.asked) == 1 and d.tries == [1]
    assert out["closing"] == {"done": False, "auctionPriced": 0, "priced": 1, "fno": 1}
    again = await quotes_live.tick(app, at(15, 41, 30))
    assert again["skipped"] == "a batch round already ran this minute" and len(d.asked) == 1              # one a minute (the same lock)
    await _next_minute(ingested)
    d.data = raw(LAST, price=1432.0)                                                 # Dhan moved the price but kept the last trade's time
    out = await quotes_live.tick(app, at(15, 50, 1))                                 # the auction time never came: on to 15:50
    assert out["priced"] == 1 and out["shared"] == 1 and len(d.asked) == 2
    assert (await livequote.read(ingested.redis, ["RELIANCE"]))["RELIANCE"]["price"] == 1432.0
    status = json.loads(await ingested.redis.get(quotes_live.STATUS_KEY))
    assert status["closing"]["done"] is False and status["at"]


@pytest.mark.integration
async def test_the_rounds_stop_once_the_auction_prices_are_in(ingested):  # noqa: F811
    await _reliance(ingested)
    await _fno(ingested)
    d = Dhan(raw(AUCTION))
    app = _app(ingested, d)
    out = await quotes_live.tick(app, at(15, 41, 1))
    assert out["closing"] == {"done": True, "auctionPriced": 1, "priced": 1, "fno": 1} and len(d.asked) == 1
    held = (await livequote.read(ingested.redis, ["RELIANCE"]))["RELIANCE"]
    assert (held["price"], held["asOf"]) == (1431.0, "2026-12-29T15:39:12+05:30")
    for m in range(42, 51):
        await _next_minute(ingested)
        assert await quotes_live.tick(app, at(15, m, 1)) is None                     # done for the day: no more calls
    assert len(d.asked) == 1
    assert await ingested.redis.get(quotes_live.CLOSE_DONE_KEY.format(day="2026-12-29"))


@pytest.mark.integration
async def test_no_call_when_the_quotes_job_already_brought_the_auction_prices(ingested):  # noqa: F811
    await _reliance(ingested)
    await _fno(ingested)
    await livequote.save(ingested.redis, {"RELIANCE": {"price": 1431.0, "asOf": "2026-12-29T15:39:40+05:30"}})
    d = Dhan(raw(LAST))
    out = await quotes_live.tick(_app(ingested, d), at(15, 45, 1))
    assert out["skipped"] == "the closing prices are in" and out["closing"]["done"] is True and d.asked == []


@pytest.mark.integration
async def test_most_f_and_o_shares_must_have_the_auction_time_and_no_list_never_stops_early(ingested, monkeypatch):  # noqa: F811
    await _reliance(ingested)
    await _fno(ingested, ("RELIANCE", "TCS"))
    await livequote.save(ingested.redis, {"TCS": {"price": 3500.0, "asOf": "2026-12-29T15:29:59+05:30"}})
    d = Dhan(raw(AUCTION))
    app = _app(ingested, d)
    out = await quotes_live.tick(app, at(15, 41, 1))
    assert out["closing"] == {"done": False, "auctionPriced": 1, "priced": 2, "fno": 2}   # half is under CLOSE_SHARE: the rounds go on
    async with ingested.pool.acquire() as conn:
        await conn.execute("DELETE FROM fno_futures")
    monkeypatch.setattr(quotes_live, "_fno", {})
    await _next_minute(ingested)
    out = await quotes_live.tick(app, at(15, 42, 1))
    assert out["closing"] == {"done": False, "auctionPriced": 0, "priced": 0, "fno": 0} and len(d.asked) == 2   # no list: on to 15:50


@pytest.mark.integration
async def test_no_closing_rounds_on_a_holiday_or_a_weekend(ingested):  # noqa: F811
    await _reliance(ingested)
    await _fno(ingested)
    d = Dhan(raw(AUCTION))
    app = _app(ingested, d)
    assert await quotes_live.tick(app, at(15, 45, 1, d=date(2026, 12, 25))) is None
    assert await quotes_live.tick(app, at(15, 45, 1, d=date(2026, 12, 26))) is None
    assert d.asked == []


@pytest.mark.integration
async def test_an_older_trade_time_never_goes_over_a_newer_one_and_an_equal_one_is_taken(ingested):  # noqa: F811
    await _reliance(ingested)
    await _fno(ingested, ("RELIANCE", "TCS", "INFY"))               # TCS and INFY have no shared price: RELIANCE alone decides
    await livequote.save(ingested.redis, {"RELIANCE": {"price": 1420.5, "asOf": "2026-12-29T15:29:58+05:30"}})
    out = await quotes_live.tick(_app(ingested, Dhan(raw(LAST, price=1431.0))), at(15, 41, 1))
    held = (await livequote.read(ingested.redis, ["RELIANCE"]))["RELIANCE"]
    assert out["shared"] == 1 and held["price"] == 1431.0                            # the auction price with the last trade's time: taken
    await livequote.save(ingested.redis, {"RELIANCE": {"price": 1433.0, "asOf": "2026-12-29T15:39:00+05:30"}})
    await _next_minute(ingested)
    await quotes_live.run(ingested, Dhan(raw("29/12/2026 15:29:57", price=1419.0)))
    held = (await livequote.read(ingested.redis, ["RELIANCE"]))["RELIANCE"]
    assert (held["price"], held["asOf"]) == (1433.0, "2026-12-29T15:39:00+05:30")    # an older time never over the auction's


@pytest.mark.integration
async def test_the_off_switches(ingested, monkeypatch):  # noqa: F811
    await _reliance(ingested)
    await _fno(ingested)
    await _visitor(ingested)
    d = Dhan(raw(AUCTION))
    app = _app(ingested, d)
    monkeypatch.setenv(quotes_live.CLOSE_SWITCH_ENV, "0")
    assert await quotes_live.tick(app, at(15, 45, 1)) is None and d.asked == []      # the closing rounds off
    out = await quotes_live.tick(app, at(11, 0))                                     # the session's rounds go on
    assert out["shared"] == 1 and "closing" not in out
    monkeypatch.delenv(quotes_live.CLOSE_SWITCH_ENV)
    monkeypatch.setenv(quotes_live.SWITCH_ENV, "0")
    await _next_minute(ingested)
    assert await quotes_live.tick(app, at(15, 45, 1)) is None and len(d.asked) == 1  # everything off
