"""24 Dec 2026 (for #899; the coordinator, after the owner's renewal note at about 11:45 UTC): 25 Dec 2026 is an NSE trading holiday (Christmas),
but the capture's own market window (finedge_capture.market_hours: 09:00-16:00 IST on weekdays) knew no holidays, so it paced the day as a market
day: 2 s between starts and one request in flight (about 1,560 an hour) instead of the night pace (0.5 s, up to 4 in flight, about 5,000 an hour),
seven hours at a third of the speed. Now a dated exchange-holiday list, used ONLY by the capture's own window, makes a holiday run at the night pace.
The site's visitor lane (site_first, LIVE_SET) and every other job's notion of market hours are unchanged."""
from datetime import datetime

import pytest

from finlit import finedge_capture as fc

IST = fc.IST


def at(y, m, d, hh, mm=0):
    return datetime(y, m, d, hh, mm, tzinfo=IST)


def test_christmas_2026_runs_at_the_night_pace():
    t = at(2026, 12, 25, 10, 0)                       # Friday, an NSE holiday
    assert fc.market_hours(t) is False
    assert fc.pace(t) == fc.INTERVAL_S and fc.overlap(t) == fc.MAX_INFLIGHT and fc.run_minutes(t) == fc.NIGHT_MINUTES


def test_the_next_market_day_keeps_the_day_pace():
    t = at(2026, 12, 28, 10, 0)                       # Monday 28 Dec: a trading day
    assert fc.market_hours(t) is True
    assert fc.pace(t) == fc.INTERVAL_MARKET_S and fc.overlap(t) == 1 and fc.run_minutes(t) == fc.DAY_MINUTES


def test_a_holiday_morning_is_not_cut_short_at_09_00():
    t = at(2026, 12, 25, 8, 30)                       # before 09:00 IST on a weekday holiday: the full night box, not "until the open"
    assert fc.run_minutes(t) == fc.NIGHT_MINUTES


def test_the_list_holds_its_source_and_only_dated_days():
    assert fc.date(2026, 12, 25) in fc.exchange_holidays()
    assert "NSE" in fc.EXCHANGE_HOLIDAYS_SOURCE


# 27 Dec 2026 (for #899, the coordinator's written OK): the example day moved from 26 Jan 2027, which NSE's 2027 list puts in the code, to Wed 27 Jan
# 2027, a day in no list, so each case still proves that the environment adds a day; same assertions
@pytest.mark.parametrize("raw, extra", [("2027-01-27", {"2027-01-27"}), ("2027-01-27, 2027-03-03", {"2027-01-27", "2027-03-03"}),
                                        ("not-a-date, 2027-01-27", {"2027-01-27"}), ("", set())])
def test_an_extra_holiday_can_be_given_without_a_code_change(monkeypatch, raw, extra):
    monkeypatch.setenv("FINEDGE_CAPTURE_HOLIDAYS", raw)
    days = {d.isoformat() for d in fc.exchange_holidays()}
    assert extra <= days and "2026-12-25" in days
    if extra:
        d = fc.date.fromisoformat(sorted(extra)[0])
        assert d.weekday() < 5 and fc.market_hours(datetime(d.year, d.month, d.day, 11, 0, tzinfo=IST)) is False   # a weekday holiday is not market hours
