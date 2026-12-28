"""Stock quotes freshness by trade time (28 Dec 2026, for #899, the coordinator): the status page's "Stock quotes" time was the listing table's write
time, not a trade time (09:06 IST at 09:35 while the live prices were of 09:40, and the other way round once quotes stopped), so a frozen live price
could read fresh. In market hours the dataset is now judged by the newest shared trade time (livequote: what search and every page show), kept in
live:quote:newest; outside market hours, and with none held, by the listing table's time as before."""
from datetime import datetime, timedelta, timezone

import pytest

from finlit import livequote
from finlit.jobs.freshness import judge_quotes, quotes_newest
from test_integration import store  # noqa: F401  (fixture)

IST = timezone(timedelta(hours=5, minutes=30))
OPEN_NOW = datetime(2026, 12, 28, 11, 19, tzinfo=IST)            # a Monday, market open (the 28 Dec reading)


def test_in_market_hours_the_newest_shared_trade_time_is_used():
    listing, live = datetime(2026, 12, 28, 9, 6, tzinfo=IST), datetime(2026, 12, 28, 11, 18, tzinfo=IST)
    assert quotes_newest({"listing_newest": listing, "live_newest": live}, OPEN_NOW) == live
    assert quotes_newest({"listing_newest": listing, "live_newest": None}, OPEN_NOW) == listing                 # none held: as before
    assert quotes_newest({"listing_newest": listing}, OPEN_NOW) == listing
    assert quotes_newest({"listing_newest": listing, "live_newest": live}, OPEN_NOW.replace(hour=17)) == listing   # after the close: as before
    assert quotes_newest({"listing_newest": listing, "live_newest": live}, OPEN_NOW + timedelta(days=-1)) == listing   # Sunday: as before


def test_a_frozen_live_price_shows_late_even_when_the_listing_table_was_just_written():
    listing, frozen = datetime(2026, 12, 28, 11, 10, tzinfo=IST), datetime(2026, 12, 28, 10, 20, tzinfo=IST)     # prism held the memory from 10:25
    before = judge_quotes(listing, OPEN_NOW, None, OPEN_NOW.date())
    now = judge_quotes(quotes_newest({"listing_newest": listing, "live_newest": frozen + timedelta(minutes=-35)}, OPEN_NOW), OPEN_NOW, None, OPEN_NOW.date())
    assert before.status == "fresh" and now.status == "late" and now.lag == 94


@pytest.mark.integration
async def test_the_newest_shared_trade_time_never_moves_back_and_reads_none_when_absent(store):  # noqa: F811
    assert await livequote.newest(store.redis) is None
    await livequote.save(store.redis, {"A": {"price": 10.0, "asOf": "2026-12-28T10:59:00+05:30"}})
    await livequote.save(store.redis, {"B": {"price": 9.0, "asOf": "2026-12-28T10:00:00+05:30"}})
    await livequote.save(store.redis, {"C": {"price": 9.0, "asOf": None}})
    got = await livequote.newest(store.redis)
    assert got is not None and got.isoformat().startswith("2026-12-28T10:59")


@pytest.mark.integration
async def test_gather_reads_it(store):  # noqa: F811
    from finlit.jobs.freshness import gather
    await livequote.save(store.redis, {"A": {"price": 10.0, "asOf": "2026-12-28T10:59:00+05:30"}})
    f = await gather(store, OPEN_NOW.astimezone(timezone.utc))
    assert f["live_newest"] is not None and f["live_newest"].isoformat().startswith("2026-12-28T10:59")
