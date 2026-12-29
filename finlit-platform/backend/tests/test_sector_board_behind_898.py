"""#898 (22 Dec 2026): the board of Sector Pulse says when it is a session behind. sector_job.board_due_session is the newest session the board
should already show: the weekday rule shifted to the next open (a session closed at 16:00 IST is due on the board by 09:15 IST the next morning,
when the morning build has had its hours), capped by the technicals job's holiday-aware find. The board route returns it as latest_session; the
page says "Not yet updated for ..." while the board's date is older (frontend/src/pages/sectorPulseBehind898.test.tsx)."""
import json
from datetime import date, datetime, timedelta, timezone

import pytest

from finlit import prism_technical as pt
from finlit import sector_job

from test_sectors_api import gold, out  # noqa: F401  (fixtures)
from test_auth import anon, app, new_client, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

IST = timezone(timedelta(hours=5, minutes=30))


class _Store:
    def __init__(self, target=None):
        self.redis = _Redis(target)


class _Redis:
    def __init__(self, target):
        self.v = target

    async def get(self, k):
        return json.dumps(self.v) if self.v else None


@pytest.mark.asyncio
@pytest.mark.parametrize("when,due", [
    (datetime(2026, 12, 22, 5, 15, tzinfo=IST), date(2026, 12, 18)),     # Tuesday 05:15 IST: Monday's board is still in its build hours
    (datetime(2026, 12, 22, 9, 14, tzinfo=IST), date(2026, 12, 18)),     # a minute before the open
    (datetime(2026, 12, 22, 9, 15, tzinfo=IST), date(2026, 12, 21)),     # from the open, Monday's session is due on the board
    (datetime(2026, 12, 22, 18, 0, tzinfo=IST), date(2026, 12, 21)),     # Tuesday evening: Tuesday's session is due only tomorrow at the open
    (datetime(2026, 12, 19, 12, 0, tzinfo=IST), date(2026, 12, 18)),     # Saturday: Friday's
    (datetime(2026, 12, 21, 9, 0, tzinfo=IST), date(2026, 12, 18)),      # Monday before the open: Friday's (17 h 15 min back is Sunday 15:45)
])
async def test_the_session_due_on_the_board(when, due):
    assert await sector_job.board_due_session(_Store(), when) == due


@pytest.mark.asyncio
async def test_a_holiday_found_by_the_technicals_job_caps_it():
    when = datetime(2026, 12, 22, 10, 0, tzinfo=IST)
    expected = pt.expected_session(when)
    store = _Store({"expected": expected.isoformat(), "target": "2026-12-18"})     # the market's calendar says Monday had no session
    assert await sector_job.board_due_session(store, when) == date(2026, 12, 18)


@pytest.mark.asyncio
async def test_the_board_route_carries_latest_session(gold, out):  # noqa: F811
    r = (await gold.get("/api/sectors")).json()
    assert r["date"] == "2026-10-29" and isinstance(r["latest_session"], str) and date.fromisoformat(r["latest_session"]) >= date(2026, 10, 29)
