"""18 Dec 2026: the server ran out of memory from 06:30 to 09:40 IST, past the sector job's 07:30 last start, so the morning build never started and
Sector Pulse would have stayed on the 16 Dec close all of 18 Dec (the job was idle until 03:30 the next morning). Now a weekday whose morning build did
not start at all, with the board already late on its session, gets one build after the close: from 15:45 IST until 21:30 (TimeRule.catch_up_from).
Never during market hours, never a second build the same day, never when the board is current."""
from datetime import timedelta

import pytest

from finlit.jobs.due import JobState, catches_up_after_hours
from finlit.jobs.registry import SECTOR_HOURS, Job, Sla, build_jobs
from finlit.jobs.state import MemoryState
from finlit.jobs.supervisor import Supervisor
from jobs_fakes import FakeClock, FakePause, FakeResources, FakeRunner, FakeSignals, config, ist

pytestmark = pytest.mark.asyncio
FRI_1600 = ist(2026, 12, 18, 16, 0)            # Friday 18 Dec 2026, 16:00 IST: after the close, no sector build started today
LAST_OK = ist(2026, 12, 17, 5, 27)             # the 16 Dec session's board, built on the morning of 17 Dec


def make(jobs, now):
    clock = FakeClock(now)
    sup = Supervisor(jobs=jobs, state=MemoryState(), runner=FakeRunner(clock), resources=FakeResources(2000), signals=FakeSignals(), pause=FakePause(),
                     clock=clock, config=config(), env={})
    return sup, clock


def sectors():
    return Job("sectors", ("refresh-sectors",), cls="bulk", priority=13, max_runtime_min=90, weight_mb=450, resumable=True, time_rule=SECTOR_HOURS,
               sla=Sla("session", 16))


def state(attempt=ist(2026, 12, 17, 4, 47), success=LAST_OK, status="ok"):
    return JobState(job="sectors", first_seen_at=LAST_OK - timedelta(days=9), last_status=status, last_attempt_at=attempt, last_success_at=success)


async def test_a_missed_morning_builds_once_after_the_close():
    sup, _ = make([sectors()], FRI_1600)
    await sup.state.save(state())
    await sup.step()
    assert sup.runner.started == ["sectors"]


@pytest.mark.parametrize("hm", [(9, 30), (12, 0), (15, 30), (21, 30), (23, 0)])
async def test_never_in_market_hours_nor_after_2130(hm):
    now = ist(2026, 12, 18, *hm)
    sup, _ = make([sectors()], now)
    await sup.state.save(state())
    await sup.step()
    assert sup.runner.started == []
    assert not catches_up_after_hours(sectors(), state(), now)


async def test_not_when_a_run_already_started_today():
    # the morning build started (and failed): its retry waits for the next hours as before; the catch-up is for a day with no start at all
    st = state(attempt=ist(2026, 12, 18, 5, 10), status="failed")
    assert not catches_up_after_hours(sectors(), st, FRI_1600)
    sup, _ = make([sectors()], FRI_1600)
    await sup.state.save(st)
    await sup.step()
    assert sup.runner.started == []


async def test_not_when_the_board_is_current():
    # this morning's build succeeded: nothing to catch up
    st = state(attempt=ist(2026, 12, 18, 3, 40), success=ist(2026, 12, 18, 5, 0))
    assert not catches_up_after_hours(sectors(), st, FRI_1600)


async def test_not_on_a_weekend_day():
    sat = ist(2026, 12, 19, 16, 0)
    assert not catches_up_after_hours(sectors(), state(), sat)


async def test_the_catch_up_build_is_not_started_twice():
    sup, clock = make([sectors()], FRI_1600)
    await sup.state.save(state())
    await sup.step()
    sup.runner.of("sectors").finish(1)          # it failed: today has a start now, so no second new build this evening
    clock.advance(minutes=30)
    await sup.step()
    assert sup.runner.started == ["sectors"]


def test_the_registry_sector_job_has_the_evening_catch_up():
    job = next(j for j in build_jobs() if j.name == "sectors")
    assert job.time_rule.catch_up_from == (15, 45) and job.time_rule.continue_until == (21, 30)
    assert "builds once from 15:45 to 21:30" in job.time_rule.text
