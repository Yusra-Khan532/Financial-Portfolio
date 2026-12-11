"""11 Dec 2026: Sector Pulse was still on the 9 Dec close at the 09:15 open. The build needs two 90-minute slices (about 1 h 50 min). The first
started at 05:34 IST and reached its cap at 07:04; the continuation (allowed until 15:30 since 10 Dec, TimeRule.continue_until) went to the back of
the queue as every resumable continuation does, and also waited for its prerequisite `technicals` to run again. technicals, past its own promise and
so not sent back, took the one bulk lane from 07:38 to 08:54 IST. Now the morning continuation keeps its place by priority and finishes the build it
began on the inputs it already took; the next round of technicals runs after it. A new build still starts only in its hours, and nothing else changes."""
from datetime import timedelta

import pytest

from finlit.jobs.due import JobState
from finlit.jobs.registry import SECTOR_HOURS, Job, Sla, build_jobs
from finlit.jobs.state import MemoryState
from finlit.jobs.supervisor import Supervisor
from jobs_fakes import FakeClock, FakePause, FakeResources, FakeRunner, FakeSignals, config, ist

pytestmark = pytest.mark.asyncio
THU_0738 = ist(2026, 12, 11, 7, 38)         # Friday 11 Dec 2026, 07:38 IST: after the restart, the sector run cut at 07:04 waits to continue
FIRST_START = ist(2026, 12, 11, 5, 34)


def make(jobs, now):
    clock = FakeClock(now)
    sup = Supervisor(jobs=jobs, state=MemoryState(), runner=FakeRunner(clock), resources=FakeResources(2000), signals=FakeSignals(), pause=FakePause(),
                     clock=clock, config=config(), env={})
    return sup, clock


def sectors():
    # the registry's sector job (priority 13, bulk, resumable, 90-minute cap, technicals first, the morning hours with continue_until), without its probe
    return Job("sectors", ("refresh-sectors",), cls="bulk", priority=13, max_runtime_min=90, weight_mb=450, resumable=True, prerequisites=("technicals",),
               time_rule=SECTOR_HOURS, sla=Sla("session", 16))


def technicals():
    return Job("technicals", ("refresh-technicals",), cls="bulk", priority=10, max_runtime_min=75, weight_mb=350, resumable=True, sla=Sla("session", 12))


async def seed(sup, now, sector_status="timeout", attempt_at=FIRST_START):
    await sup.state.save(JobState(job="sectors", first_seen_at=now - timedelta(days=9), last_status=sector_status, last_attempt_at=attempt_at,
                                  last_success_at=ist(2026, 12, 10, 13, 36), retry_at=attempt_at + timedelta(minutes=92)))
    # technicals last succeeded before the sector job did and is past its promise for the 10 Dec session: due, and not sent to the back
    await sup.state.save(JobState(job="technicals", first_seen_at=now - timedelta(days=9), last_status="ok",
                                  last_attempt_at=ist(2026, 12, 9, 20, 0), last_success_at=ist(2026, 12, 9, 21, 15)))


async def test_the_morning_continuation_goes_before_technicals_and_does_not_wait_for_it():
    sup, _ = make([sectors(), technicals()], THU_0738)
    await seed(sup, THU_0738)
    plan = await sup.plan()
    assert plan.verdicts["sectors"].due and plan.verdicts["technicals"].due      # both want the one bulk lane
    await sup.step()
    assert sup.runner.started == ["sectors"]                                     # the build that began at 05:34 finishes first
    st = await sup.state.load_all()
    assert "sectors" in st["technicals"].state_reason                            # technicals waits its turn (it reads nothing from a half-done build)


async def test_technicals_runs_as_soon_as_the_build_is_published():
    sup, clock = make([sectors(), technicals()], THU_0738)
    await seed(sup, THU_0738)
    await sup.step()
    sup.runner.of("sectors").finish(0)
    clock.advance(minutes=2)
    await sup.step()
    clock.advance(minutes=2)
    await sup.step()
    assert sup.runner.started[-1] == "technicals"


async def test_a_new_build_still_starts_only_in_its_hours():
    # yesterday's run was cut: no continuation today, and outside 03:30 to 07:30 no new build starts, so technicals has the lane as before
    sup, _ = make([sectors(), technicals()], THU_0738 + timedelta(minutes=30))
    await seed(sup, THU_0738, attempt_at=FIRST_START - timedelta(days=1))
    await sup.step()
    assert sup.runner.started == ["technicals"]


async def test_a_failed_run_is_not_a_continuation():
    # a run that failed (not cut by its cap or a restart) is retried in its hours as before; after 07:30 it waits for the next morning
    sup, _ = make([sectors(), technicals()], THU_0738)
    await seed(sup, THU_0738, sector_status="failed")
    await sup.step()
    assert sup.runner.started == ["technicals"]


async def test_only_the_sector_job_continues_after_its_hours():
    jobs = {j.name: j for j in build_jobs({})}
    assert jobs["sectors"].time_rule is SECTOR_HOURS and SECTOR_HOURS.continue_until == (15, 30)
    assert [n for n, j in jobs.items() if j.time_rule is not None and j.time_rule.continue_until is not None] == ["sectors"]
