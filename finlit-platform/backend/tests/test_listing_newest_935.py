"""Task #935, step 1 (26 Dec 2026): the listing job (screener, lists, search, size class) judges Dhan's price against the newest price FinLit holds and
never writes an older price over a newer one. Before, every run started from the provider's market-wide list: once that list is the stored copy of
the provider's last day, a share more than 25% away from it went back to that day's price. Made-up symbols and figures; no network."""
from datetime import datetime, timedelta, timezone

import pytest

from finlit import dhan
from finlit.screener import listing
from test_integration import store  # noqa: F401  (fixture)

IST = timezone(timedelta(hours=5, minutes=30))
END = datetime(2027, 1, 22, 15, 30, tzinfo=IST)          # the day of the old list


def rec(price=1000.0, cap=100000.0, at=END, chg=0.5):
    return {"symbol": "ZZL", "price": price, "change_pct": chg, "market_cap": cap, "high52": None, "low52": None, "volume": 5, "traded_at": at}


class Dhan:
    configured = True

    def __init__(self, price, prev, at):
        self.raw = {"last_price": price, "net_change": round(price - prev, 2), "ohlc": {"close": prev}, "volume": 7,
                    "last_trade_time": at.strftime("%d/%m/%Y %H:%M:%S") if at else "01/01/1980 00:00:00"}

    async def quotes(self, ids):
        return {i: self.raw for i in ids}


@pytest.fixture(autouse=True)
def one_match(monkeypatch):
    async def ids(_store, syms):
        return {s: ("NSE_EQ", "1") for s in syms}
    monkeypatch.setattr(dhan, "security_map", ids)


async def night(held, dc):
    """One run from the old list, with the row of the run before; the row it would write."""
    r = rec()
    listing.keep_newest([r], {"ZZL": held} if held else {})
    await listing.dhan_overlay([r], None, dc)
    return r


@pytest.mark.asyncio
@pytest.mark.parametrize("step", [1.03, 0.96])
async def test_a_slow_move_of_more_than_thirty_percent_is_followed_from_an_old_list(step):
    held, prev, day = None, 1000.0, END
    for _ in range(12):
        day += timedelta(days=1)
        price = round(prev * step, 2)
        r = await night(held, Dhan(price, prev, day))
        assert (r["price"], r["traded_at"]) == (price, day)
        assert r["market_cap"] == pytest.approx(100 * price, rel=1e-3)         # the list's share count, 100 crore, at today's price
        held, prev = r, price
    assert abs(prev / 1000 - 1) > 0.3


@pytest.mark.asyncio
async def test_a_holiday_and_a_missing_answer_keep_the_newest_price():
    day = END + timedelta(days=40)
    held = rec(1300.0, 130000.0, day, 1.0)
    r = await night(held, Dhan(1300.0, 1287.13, day))                          # a holiday: Dhan repeats the last session
    assert (r["price"], r["traded_at"], r["market_cap"]) == (1300.0, day, 130000.0)
    for dc in (None, Dhan(0, 0, day), Dhan(1290.0, 1300.0, day - timedelta(days=3)), Dhan(990.0, 1000.0, None)):     # no client, no price, an older quote, one without a time
        r = await night(held, dc)
        assert (r["price"], r["change_pct"], r["traded_at"], r["market_cap"]) == (1300.0, 1.0, day, 130000.0)


@pytest.mark.asyncio
async def test_a_wrong_companys_price_is_still_refused():
    day = END + timedelta(days=40)
    held = rec(1300.0, 130000.0, day, 1.0)
    for price in (20.0, 900.0, 1700.0, 9000.0):
        r = await night(held, Dhan(price, price * 0.99, day + timedelta(days=1)))
        assert (r["price"], r["traded_at"]) == (1300.0, day), price
    r = await night(None, Dhan(20.0, 19.9, day))
    assert r["price"] == 1000.0


@pytest.mark.asyncio
async def test_a_large_move_inside_one_day_is_not_a_wrong_match():
    ten, two = datetime(2027, 3, 1, 10, 0, tzinfo=IST), datetime(2027, 3, 1, 14, 0, tzinfo=IST)
    for now, later in ((1400.0, 1420.0), (700.0, 690.0)):
        held = rec(now, now * 100, ten, (now / 1000 - 1) * 100)
        assert (await night(held, Dhan(later, 1000.0, two)))["price"] == later


@pytest.mark.asyncio
async def test_the_same_close_stamped_seconds_apart_takes_the_exchanges_change():
    r = rec(1000.0, 100000.0, END, 1.19)
    assert await listing.dhan_overlay([r], None, Dhan(1000.0, 995.4, END - timedelta(seconds=2))) == 1 and r["change_pct"] == 0.46


def test_a_newer_list_wins_and_its_share_count_is_always_the_one_used():
    day = END + timedelta(days=1)
    r = rec(510.0, 102000.0, day)                                              # after a bonus the list carries the new price and the new count
    assert listing.keep_newest([r], {"ZZL": rec(1000.0, 100000.0, END)}) == 0 and r["price"] == 510.0 and r["market_cap"] == 102000.0
    r = rec(1000.0, 120000.0, END)                                             # new shares in the list, an older price: 120 crore shares at the held price
    assert listing.keep_newest([r], {"ZZL": rec(1100.0, 110000.0, day)}) == 1 and r["price"] == 1100.0 and r["market_cap"] == 132000.0
    r = rec(None, None, None, None)                                            # the list has no price: the held one stays, no market value is made up
    assert listing.keep_newest([r], {"ZZL": rec(1100.0, 110000.0, day)}) == 1 and r["price"] == 1100.0 and r["market_cap"] is None
    for held in ({}, {"ZZL": {"price": None, "traded_at": day}}, {"ZZL": {"price": 5.0, "traded_at": None}}):
        r = rec()
        assert listing.keep_newest([r], held) == 0 and r["price"] == 1000.0


@pytest.mark.integration
async def test_the_job_itself_keeps_the_newer_row(store, monkeypatch):  # noqa: F811
    old, new = datetime.now(IST).replace(microsecond=0) - timedelta(days=60), datetime.now(IST).replace(microsecond=0) - timedelta(hours=3)

    class Provider:
        async def get(self, *a, **k):
            return {"ZZL": {"current_price": 1000.0, "change": 0.5, "market_cap": 100000.0, "tradetime": old.isoformat()}}

    async def no_universe(*a, **k):
        return None
    from finlit import worker
    monkeypatch.setattr(worker, "refresh_universe", no_universe)
    monkeypatch.setattr(listing, "MIN_QUOTES", 1)
    monkeypatch.setattr(listing, "MIN_SHARE", 0.0)
    async with store.pool.acquire() as conn:
        rows = [tuple(r) for r in await conn.fetch("SELECT * FROM listing_quotes")]
        await conn.execute("INSERT INTO companies(symbol, name) VALUES ('ZZL', 'Made Up Ltd') ON CONFLICT DO NOTHING")
        await conn.execute("INSERT INTO listing_quotes(symbol, price, change_pct, market_cap, traded_at) VALUES ('ZZL', 1300, 1, 130000, $1)", new)
    try:
        res = await listing.refresh_listing(Provider(), store, force=True)
        assert res["keptNewer"] == 1 and res["fromDhan"] == 0
        async with store.pool.acquire() as conn:
            r = await conn.fetchrow("SELECT price::float8 AS p, market_cap::float8 AS m, traded_at AS t FROM listing_quotes WHERE symbol = 'ZZL'")
        assert (r["p"], r["m"], r["t"]) == (1300.0, 130000.0, new)
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM listing_quotes")
            if rows:
                await conn.copy_records_to_table("listing_quotes", records=rows)
            await conn.execute("DELETE FROM companies WHERE symbol = 'ZZL'")
