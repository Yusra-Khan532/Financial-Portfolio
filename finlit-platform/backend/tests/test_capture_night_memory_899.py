"""23 Dec 2026 (for #899): pins how the FinEdge capture and a late world job share the memory, so a later change cannot quietly undo it.

Outside market hours (market_open: weekdays 09:15-15:30 IST), until FinEdge ends, the capture counts as overdue whenever it is due
(Supervisor.no_promise_overdue, its due_by rule), and at night #2160 also looks at it first (_off_market_first). So the 12 Dec rule "a late job with
a promise gets the memory before a job with no promise" (_blocker, _alone_yields) does not hold it back for a late world job (1 to 3-hour promises,
late most of the time on this host): the capture starts, and a running capture is not stopped for it; the world job waits for memory and is never
skipped. A job #2160 puts first (members' daily data past its promise, CAPTURE_YIELDS_TO) still gets the memory first at night. By day (market
hours), and after FinEdge ends, a late world job gets the memory first and a running capture pauses for it.
Mutation-checked: with both the due_by rule and _off_market_first switched off, the two night tests fail. Written test-first for a change proposed on
23 Dec; the tests showed the night behaviour already holds, so that change was withdrawn and these pins were kept (the coordinator's request)."""
from datetime import timedelta

import pytest

from finlit import finedge_end
from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla
from test_deploy_gate_no_promise_yield import _late, capture_job, work_waiting
from test_jobs_finedge_due_by import NIGHT
from test_jobs_supervisor import NOON, bulk, light, make
from jobs_fakes import ist


def world(name="world-markets"):
    # a world job: a 2-hour promise, owns no dataset, more memory than is free now, less than the container has with nothing running
    return light(name, 30, weight_mb=600, sla=Sla("hours", 2), interval_min=60)


async def _capture_ran_recently(sup, clock):
    await sup.state.save(JobState(job="finedge-capture", first_seen_at=clock.now() - timedelta(days=10), last_attempt_at=clock.now() - timedelta(minutes=30),
                                  last_success_at=clock.now() - timedelta(minutes=30)))     # inside its 48 h: not "overdue"


async def _waiting_late_job_and_capture(now, job=None, late_h=5):
    job = job or world()
    sup, clock = make([job, capture_job()], now=now, free=520, probes={"finedge-capture": work_waiting})
    sup._idle_free.append((clock.now().timestamp() - 60, 689))        # 689 MB free with nothing running: the late job fits once memory frees
    await _capture_ran_recently(sup, clock)
    await _late(sup, job.name, clock, hours=late_h)
    await sup.step()
    return sup, clock


@pytest.mark.asyncio
async def test_at_night_the_capture_starts_beside_a_late_world_job_waiting_for_memory():
    sup, _ = await _waiting_late_job_and_capture(NIGHT + timedelta(hours=1))         # 01:00 IST
    st = await sup.state.load_all()
    assert sup.runner.started == ["finedge-capture"]
    assert st["world-markets"].state_reason.startswith("waiting for memory")          # late, waiting for memory, never skipped


@pytest.mark.asyncio
async def test_by_day_a_late_world_job_gets_the_memory_first():
    sup, _ = await _waiting_late_job_and_capture(NOON)
    assert "finedge-capture" not in sup.runner.started
    assert (await sup.state.load_all())["finedge-capture"].state_reason.startswith("waiting: world-markets is late and needs the memory first")


@pytest.mark.asyncio
async def test_after_finedge_ends_a_late_world_job_gets_the_memory_first_at_night_too():
    after = finedge_end.LAST_DAY + timedelta(days=1)                    # 01:00 IST the night after FinEdge's access ends (finedge_end, #2384)
    assert ist(after.year, after.month, after.day, 1, 0) > finedge_end.ENDS_AT
    sup, _ = await _waiting_late_job_and_capture(ist(after.year, after.month, after.day, 1, 0))
    assert "finedge-capture" not in sup.runner.started
    assert (await sup.state.load_all())["finedge-capture"].state_reason.startswith("waiting: world-markets is late and needs the memory first")


@pytest.mark.asyncio
async def test_at_night_members_daily_data_past_its_promise_still_gets_the_memory_first():
    ingest = bulk("ingest", 10, weight_mb=500, max_runtime_min=90, resumable=True, sla=Sla("hours", 26))
    sup, _ = await _waiting_late_job_and_capture(NIGHT + timedelta(hours=1), job=ingest, late_h=44)
    assert "finedge-capture" not in sup.runner.started
    assert (await sup.state.load_all())["finedge-capture"].state_reason.startswith("waiting: ingest is late and needs the memory first")


async def _running_capture_then_a_late_world_job(now):
    job = world()
    sup, clock = make([job, capture_job()], now=now, free=700, probes={"finedge-capture": work_waiting})
    sup._idle_free.append((clock.now().timestamp() - 60, 689))
    await _capture_ran_recently(sup, clock)
    clock.advance(minutes=31)
    await sup.state.save(JobState(job="world-markets", first_seen_at=clock.now() - timedelta(days=10), last_attempt_at=clock.now(),
                                  last_success_at=clock.now()))                      # just ran: not due yet, so the capture starts alone
    await sup.step()
    assert sup.runner.started == ["finedge-capture"]
    await _late(sup, job.name, clock, hours=5)
    sup.resources.free_mb = 300
    clock.advance(seconds=301)
    await sup.step()
    return sup


@pytest.mark.asyncio
async def test_at_night_a_running_capture_is_not_stopped_for_a_late_world_job():
    sup = await _running_capture_then_a_late_world_job(NIGHT + timedelta(hours=1))
    assert sup.running["finedge-capture"].kill_cause is None
    assert (await sup.state.load_all())["world-markets"].state_reason.startswith("waiting")   # it waits; nothing is skipped


@pytest.mark.asyncio
async def test_by_day_a_running_capture_pauses_for_a_late_world_job():
    sup = await _running_capture_then_a_late_world_job(NOON)
    assert sup.running["finedge-capture"].kill_cause == "paused"
