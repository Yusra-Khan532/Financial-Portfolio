"""Task #567 follow-up (seen live on Monday 7 Dec 2026): the Federal Reserve's H.15 file, read on Monday morning, holds Thursday's figure (the
Board publishes each business day with a one-day lag), so a 96-hour limit counted over the weekend turned it "stale" every Monday. A source
published on business days (delay "daily" or "eod") now counts only Monday-to-Friday hours; every other source counts every hour."""
from datetime import datetime, timezone

from finlit.world import register

UTC = timezone.utc
THU = datetime(2026, 12, 3, tzinfo=UTC)                  # the H.15 figure's date
MON_0100 = datetime(2026, 12, 7, 1, 0, tzinfo=UTC)       # Monday morning, when it was seen stale


def row(**kw):
    return {"enabled": True, "last_success_at": MON_0100, "last_error_at": None, "newest_item_at": THU, "delay": "daily", "max_age_h": 96, **kw}


def test_weekday_hours_skip_saturday_and_sunday():
    assert register.weekday_hours(THU, MON_0100) == 49                     # Thursday 24 + Friday 24 + Monday 1
    assert register.weekday_hours(datetime(2026, 12, 5, 6, tzinfo=UTC), datetime(2026, 12, 6, 22, tzinfo=UTC)) == 0   # inside a weekend
    assert register.weekday_hours(MON_0100, THU) == 0
    assert register.weekday_hours(datetime(2026, 12, 4, 20, tzinfo=UTC), datetime(2026, 12, 7, 4, tzinfo=UTC)) == 8   # Friday 20:00 to Monday 04:00


def test_a_business_day_source_is_not_stale_on_monday_morning():
    assert register.health(row(), MON_0100) == "ok"
    assert register.age_h(row(), THU, MON_0100) == 49
    assert register.is_fresh(row(delay="eod"), THU, MON_0100)


def test_a_business_day_source_still_turns_stale_when_it_really_falls_behind():
    fri_night = datetime(2026, 12, 11, 23, tzinfo=UTC)                     # a full business week later
    assert register.health(row(), fri_night) == "stale"
    assert register.age_h(row(), THU, fri_night) == 24 * 6 + 23           # Thu, Fri, Mon to Thu, and 23 h of Friday


def test_every_other_source_counts_every_hour():
    for delay in ("realtime", "intraday", "delayed-15m", "release", "weekly", "monthly"):
        assert register.age_h(row(delay=delay), THU, MON_0100) == 97, delay
        assert register.health(row(delay=delay), MON_0100) == "stale", delay


def test_the_failing_and_waiting_rules_are_unchanged():
    assert register.health(row(last_error_at=datetime(2026, 12, 7, 2, tzinfo=UTC)), MON_0100) == "failing"
    assert register.health(row(last_success_at=None, newest_item_at=None), MON_0100) == "waiting"
    assert register.health(row(enabled=False), MON_0100) == "off"
