"""For #881 (26 Dec 2026): after the exchange holiday of 25 Dec the sector job still expected a session of that day. Dhan had not answered since
24 Dec, so the technicals job had stored no holiday-aware find, and only the weekday rule was left. Each good build of 24 Dec ended "behind"
(exit code 1) and was built again. The expected session now steps back over the listed exchange holidays (finedge_capture.exchange_holidays)."""
import json
from datetime import date, datetime, timedelta, timezone

import pytest

from finlit import sector_job as sj

IST = timezone(timedelta(hours=5, minutes=30))
THU, FRI, MON = date(2026, 12, 24), date(2026, 12, 25), date(2026, 12, 28)      # Thursday; Christmas, a holiday; the next session


class _Redis:
    def __init__(self, value=None, down=False):
        self.value, self.down = value, down

    async def get(self, key):
        if self.down:
            raise ConnectionError("down")
        return json.dumps(self.value) if self.value else None


class _Store:
    def __init__(self, value=None, down=False):
        self.redis = _Redis(value, down)


def at(day, hh, mm=0, month=12, year=2026):
    return datetime(year, month, day, hh, mm, tzinfo=IST)


@pytest.fixture(autouse=True)
def only_the_list_in_the_code(monkeypatch):
    monkeypatch.delenv("FINEDGE_CAPTURE_HOLIDAYS", raising=False)


@pytest.mark.asyncio
@pytest.mark.parametrize("now", [at(25, 18), at(26, 5, 8), at(26, 23, 30), at(27, 3, 30), at(27, 23, 30), at(28, 5), at(28, 15, 59)])
@pytest.mark.parametrize("down", [False, True])
async def test_after_christmas_the_last_session_is_24_december_until_mondays_close(now, down):
    assert await sj.expected_data_date(_Store(down=down), now) == THU


@pytest.mark.asyncio
async def test_a_find_that_names_the_holiday_itself_is_stepped_back_too():
    found = {"expected": FRI.isoformat(), "target": FRI.isoformat()}
    assert await sj.expected_data_date(_Store(found), at(26, 5)) == THU


@pytest.mark.asyncio
@pytest.mark.parametrize("now,expected", [
    (at(22, 5), date(2026, 12, 21)),                       # Tuesday morning: Monday's
    (at(22, 16), date(2026, 12, 22)),                      # Tuesday after the close: Tuesday's
    (at(19, 12), date(2026, 12, 18)),                      # Saturday: Friday's
    (at(25, 5), THU),                                      # the morning of the holiday: Thursday's
    (at(28, 16), MON),                                     # Monday after the close: Monday's
    (at(29, 5), MON),
    (at(26, 5, year=2025), date(2025, 12, 25)),            # a day that is not in the list is not guessed
])
async def test_other_days_are_unchanged(now, expected):
    assert await sj.expected_data_date(_Store(), now) == expected


@pytest.mark.asyncio
async def test_an_earlier_day_found_by_the_technicals_job_still_counts():
    found = {"expected": "2026-12-21", "target": "2026-12-18"}
    assert await sj.expected_data_date(_Store(found), at(22, 5)) == date(2026, 12, 18)


@pytest.mark.asyncio
async def test_a_holiday_added_in_the_environment_counts(monkeypatch):
    # 27 Dec 2026 (for #899, the coordinator's written OK): moved from Tue 26 Jan 2027, which NSE's 2027 list puts in the code, to Wed 3 Feb 2027,
    # a day in no list, so it still proves the environment path; same assertion (the morning after the holiday expects the session before it).
    # Not 27 Jan: its session before is 26 Jan, itself a holiday once the 2027 list is in the code.
    monkeypatch.setenv("FINEDGE_CAPTURE_HOLIDAYS", "2027-02-03")
    assert await sj.expected_data_date(_Store(), at(4, 5, month=2, year=2027)) == date(2027, 2, 2)


@pytest.mark.asyncio
async def test_the_run_of_26_december_is_done_and_a_missing_session_is_still_behind():
    fetch = {"status": "partial", "message": "partial"}
    expected = await sj.expected_data_date(_Store(), at(26, 5, 8))
    for built, word in ((True, "ok"), (False, "unchanged")):
        res = sj._verdict(THU, expected, built=built, fetch=fetch)
        assert res["status"] == word and sj.exit_code(res) == 0
    # Thursday's own session missing, and Monday's missing on Tuesday morning: both are real sessions
    for data, now in ((date(2026, 12, 23), at(26, 5)), (THU, at(29, 5))):
        res = sj._verdict(data, await sj.expected_data_date(_Store(), now), built=True, fetch=fetch)
        assert res["status"] == "behind" and sj.exit_code(res) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("now,due", [
    (at(26, 9, 15), THU), (at(27, 12), THU), (at(28, 10), THU),       # the page never says "Not yet updated for 25 Dec"
    (at(29, 9, 14), THU), (at(29, 9, 15), MON),                       # Monday's session is due from Tuesday's open, as before
])
async def test_the_board_is_not_called_behind_for_a_holiday(now, due):
    assert await sj.board_due_session(_Store(), now) == due
