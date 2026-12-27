"""A listed exchange holiday is no session, for every reader of the expected session (27 Dec 2026, for #899).

After Christmas (Friday 25 Dec 2026, an NSE holiday) the candles job waited all weekend for "the exchange's 2026-12-25 candles", which would never
come, and the data was called stale: jobs/schedule.expected_session and its copy prism_candles.expected_session skipped weekends only. Both now use
the one list (finedge_capture.exchange_holidays), and so do freshness's "the session before" and the sector job. A day NOT in the list is still a
session, so a day that is really missing keeps warning. The 2027 cases give NSE's 2027 holidays (circular of 22 Dec 2026, as published) the way an
operator can without a code change, FINEDGE_CAPTURE_HOLIDAYS; 29 Oct 2027 has a Muhurat session and is never given."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from finlit import finedge_capture as FC
from finlit import prism_candles as P
from finlit import sector_job
from finlit.jobs import freshness as F
from finlit.jobs import schedule as S

IST = timezone(timedelta(hours=5, minutes=30))
Y2027 = "2027-01-26,2027-03-10,2027-03-22,2027-03-26,2027-04-14,2027-04-15,2027-04-19,2027-05-17,2027-06-16"   # NSE's 2027 weekday holidays


@pytest.fixture
def holidays_2027(monkeypatch):
    monkeypatch.setenv("FINEDGE_CAPTURE_HOLIDAYS", Y2027)


def at(s: str) -> datetime:
    return datetime.fromisoformat(s).replace(tzinfo=IST)


@pytest.mark.parametrize("now,want", [
    ("2026-12-25T17:00", date(2026, 12, 24)),      # Christmas itself, after the close: no session that day
    ("2026-12-26T10:00", date(2026, 12, 24)),      # Saturday
    ("2026-12-27T10:00", date(2026, 12, 24)),      # Sunday: the day the candles job was waiting for 25 Dec
    ("2026-12-28T10:00", date(2026, 12, 24)),      # Monday before 16:00: the session before is 24 Dec, not 25
    ("2026-12-28T17:00", date(2026, 12, 28)),      # Monday after the close
    ("2027-01-26T17:00", date(2027, 1, 25)),       # Republic Day 2027
    ("2027-01-27T10:00", date(2027, 1, 25)),
    ("2027-03-29T10:00", date(2027, 3, 25)),       # Good Friday 26 Mar 2027, then the weekend
    ("2027-10-29T17:00", date(2027, 10, 29)),      # Diwali 2027 has a Muhurat session: still a session
])
def test_both_copies_of_the_expected_session_skip_listed_holidays(now, want, holidays_2027):
    assert S.expected_session(at(now)) == want and P.expected_session(at(now)) == want


def test_a_weekday_not_in_the_list_is_still_expected_so_a_missing_day_keeps_warning(holidays_2027):
    assert S.expected_session(at("2026-12-31T17:00")) == date(2026, 12, 31)
    assert S.expected_session(at("2027-01-01T17:00")) == date(2027, 1, 1)          # New Year's Day is not an NSE holiday: still a session
    assert S.is_session(date(2026, 12, 24)) and not S.is_session(date(2026, 12, 25)) and not S.is_session(date(2026, 12, 26))


def test_christmas_is_in_the_one_list_and_a_given_day_counts_everywhere(monkeypatch):
    assert date(2026, 12, 25) in FC.exchange_holidays()
    assert S.expected_session(at("2027-01-26T17:00")) == date(2027, 1, 26)         # not given: Republic Day 2027 is still expected (not in the list)
    monkeypatch.setenv("FINEDGE_CAPTURE_HOLIDAYS", "2027-01-26")                   # given without a code change: no session, for every reader
    assert S.expected_session(at("2027-01-26T17:00")) == date(2027, 1, 25) and P.expected_session(at("2027-01-26T17:00")) == date(2027, 1, 25)
    assert sector_job.trading_day_on_or_before(date(2027, 1, 26)) == date(2027, 1, 25) and F._prev_weekday(date(2027, 1, 27)) == date(2027, 1, 25)


def test_freshness_expects_the_session_before_a_holiday_not_the_holiday():
    # Monday 28 Dec 2026, 17:00 IST: the day's bar is not due yet, so the session before must be there. That is 24 Dec; the weekday rule said 25 Dec
    # and called the 24 Dec bar late.
    ds = F.judge_session("daily_prices", "Daily price history", ["candles"], "2026-12-24", date(2026, 12, 28), at("2026-12-28T17:00"), 2.0, 12.0)
    assert ds.expected == "2026-12-24" and ds.lag == 0
    late = F.judge_session("daily_prices", "Daily price history", ["candles"], "2026-12-23", date(2026, 12, 28), at("2026-12-28T17:00"), 2.0, 12.0)
    assert late.status in ("late", "stale")                                           # a bar that is really missing still warns


def test_the_sector_job_keeps_the_same_answers(holidays_2027):
    assert sector_job.trading_day_on_or_before(date(2026, 12, 27)) == date(2026, 12, 24)
    assert sector_job.trading_day_on_or_before(date(2026, 12, 24)) == date(2026, 12, 24)
    assert sector_job.trading_day_on_or_before(date(2027, 1, 26)) == date(2027, 1, 25)
