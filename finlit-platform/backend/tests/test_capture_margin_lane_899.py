"""23 Dec 2026 (for #899; the coordinator's decision at 21:21Z): the FinEdge capture's own lane rule. On the night of 23 Dec the capture (audit
class) waited two hours and more behind data-shadow ("audits run one at a time, in their own lane"), which re-runs back to back, while its lead
on the pace line (the coordinator's: as if access ended 26 Dec, about 3,050 requests a working hour, 15:45 to 09:00 IST) fell by about 3,050 an
hour. When the lead falls under CAPTURE_LANE_FLOOR_H, the capture may run beside an audit-lane job, if the memory allows by the supervisor's own
declared numbers. It never stops, pauses or shortens data-shadow or any other job; the memory gate and every other rule stay as they are."""
from datetime import datetime, timedelta, timezone

import pytest

from finlit import finedge_capture as fc
from finlit.jobs.registry import Job, Sla, build_jobs
from finlit.jobs.state import MemoryState
from finlit.jobs.supervisor import Supervisor
from jobs_fakes import FakeClock, FakePause, FakeResources, FakeRunner, FakeSignals, config

UTC = timezone.utc
NIGHT = datetime(2026, 12, 23, 21, 20, tzinfo=UTC)          # 02:50 IST on 24 Dec: the capture-first hours


# ------------------------------------------------------------------------------------------------ the pace line (pure)
def test_the_lead_counts_only_the_capture_hours_to_the_line_end():
    # 21:20Z on 23 Dec: 6 h 10 min to 03:30Z, then two whole nights of 17 h 15 min each before 26 Dec 03:30Z
    hours = fc.pace_hours_left(NIGHT)
    assert abs(hours - (6 + 10 / 60 + 2 * 17.25)) < 1e-6
    lead = fc.pace_lead_hours(109_722, NIGHT)
    assert abs(lead - (hours * fc.PACE_LINE_RATE - 109_722) / fc.PACE_LINE_RATE) < 1e-6 and 4.6 < lead < 4.8


def test_the_day_hours_do_not_count_and_the_line_meets_its_checkpoints():
    day = datetime(2026, 12, 24, 6, 0, tzinfo=UTC)          # 11:30 IST: market hours, not capture hours
    assert fc.pace_hours_left(day) == fc.pace_hours_left(datetime(2026, 12, 24, 10, 15, tzinfo=UTC)) == 2 * 17.25
    at_24 = datetime(2026, 12, 24, 3, 30, tzinfo=UTC)
    assert abs(fc.pace_hours_left(at_24) * fc.PACE_LINE_RATE - 105_225) < 1      # the coordinator's checkpoint: at most 105,000 then
    assert fc.pace_hours_left(fc.PACE_LINE_DONE_AT) == 0.0
    assert fc.pace_lead_hours(0, fc.PACE_LINE_DONE_AT + timedelta(hours=1)) == 0.0     # done: no lead needed
    assert fc.pace_lead_hours(500, fc.PACE_LINE_DONE_AT + timedelta(hours=1)) < 0      # past the line with work left: behind


def test_behind_is_the_lead_under_the_floor():
    assert fc.behind_line(109_722, NIGHT) is False                                    # 4.7 h ahead
    later = NIGHT + timedelta(hours=2)                                                # no progress for 2 more hours: about 2.7 h
    assert fc.behind_line(109_722, later) is True and fc.pace_lead_hours(109_722, later) < fc.CAPTURE_LANE_FLOOR_H


def test_the_capture_job_carries_the_lane_probe():
    cap = next(j for j in build_jobs({}) if j.name == "finedge-capture")
    assert cap.cls == "audit" and cap.behind_probe == "finedge-capture-behind"
    assert all(j.behind_probe is None for j in build_jobs({}) if j.name != "finedge-capture")


# ------------------------------------------------------------------------------------------------ the supervisor's lane rule
def make(jobs, free, behind):
    clock = FakeClock(NIGHT)

    async def probe():
        return behind
    sup = Supervisor(jobs=jobs, state=MemoryState(), runner=FakeRunner(clock), resources=FakeResources(free), signals=FakeSignals(),
                     pause=FakePause(), clock=clock, config=config(boot_delay_s=0), env={}, probes={"finedge-capture-behind": probe, "work-waiting": _yes})
    return sup, clock


def shadow():
    return Job("data-shadow", ("data-shadow",), cls="audit", priority=60, weight_mb=100)


def capture(**kw):
    return Job("finedge-capture", ("capture-finedge",), cls="audit", priority=90, weight_mb=180, behind_probe="finedge-capture-behind", **kw)


async def _shadow_running(sup):
    await sup.step()
    assert sup.runner.started == ["data-shadow"]           # data-shadow first (priority 60), the capture waits in the audit lane


@pytest.mark.asyncio
async def test_behind_the_line_the_capture_runs_beside_data_shadow_when_the_memory_allows():
    sup, clock = make([shadow(), capture()], free=900, behind=True)
    await sup.step()
    assert sup.runner.started == ["data-shadow", "finedge-capture"]
    h = sup.runner.of("data-shadow")
    assert not h.terminated and not h.killed and h.poll() is None              # data-shadow untouched: never stopped, paused or shortened
    st = await sup.state.load_all()
    assert "in their own lane" not in (st["finedge-capture"].state_reason or "")


@pytest.mark.asyncio
async def test_ahead_of_the_line_the_audit_lane_is_unchanged():
    sup, clock = make([shadow(), capture()], free=900, behind=False)
    await sup.step()
    assert sup.runner.started == ["data-shadow"]
    st = await sup.state.load_all()
    assert "waiting for data-shadow (audits run one at a time, in their own lane)" == st["finedge-capture"].state_reason


@pytest.mark.asyncio
async def test_behind_the_line_the_memory_gate_still_refuses():
    sup, clock = make([shadow(), capture()], free=150, behind=True)            # 150 MB free, data-shadow takes 100, the capture needs 180
    await sup.step()
    assert "finedge-capture" not in sup.runner.started
    st = await sup.state.load_all()
    assert "memory" in st["finedge-capture"].state_reason and "own lane" not in st["finedge-capture"].state_reason
    assert not sup.runner.of("data-shadow").terminated


@pytest.mark.asyncio
async def test_only_the_capture_gets_the_extra_place_and_only_one():
    other = Job("integ", ("integ",), cls="audit", priority=95, weight_mb=60)
    sup, clock = make([shadow(), capture(), other], free=900, behind=True)
    await sup.step()
    assert sup.runner.started == ["data-shadow", "finedge-capture"]            # the third audit still waits for the lane
    st = await sup.state.load_all()
    assert "in their own lane" in st["integ"].state_reason


@pytest.mark.asyncio
async def test_an_unanswerable_probe_changes_nothing():
    sup, clock = make([shadow(), capture()], free=900, behind=None)
    await sup.step()
    assert sup.runner.started == ["data-shadow"]


@pytest.mark.asyncio
async def test_two_jobs_behind_their_lines_share_one_extra_place():
    second = Job("finedge-export", ("export-finedge-capture",), cls="audit", priority=91, weight_mb=150, behind_probe="finedge-capture-behind")
    sup, clock = make([shadow(), capture(), second], free=900, behind=True)
    await sup.step()
    assert sup.runner.started == ["data-shadow", "finedge-capture"]            # the lane's cap plus one, never more
    st = await sup.state.load_all()
    assert "in their own lane" in st["finedge-export"].state_reason


# ------------------------------------------------------------------------------------------------ the root cause: data-shadow's back-to-back re-runs
def night_capture(**kw):
    # as registered: no time promise, resumable, due by FinEdge's end, first in the capture-first hours (so overdue whenever due, #899)
    return capture(due_by="2027-01-22T23:59:00+05:30", first_off_market=True, resumable=True, sla=Sla("none"), max_runtime_min=55, **kw)


@pytest.mark.asyncio
async def test_behind_its_line_the_capture_takes_the_lane_at_data_shadows_next_rerun_boundary():
    # 200 MB free: only one of the two fits at a time. data-shadow has work waiting again (it re-runs back to back); the capture is behind its line
    sup, clock = make([shadow(), night_capture()], free=200, behind=True)
    await sup.step()
    assert sup.runner.started == ["finedge-capture"]                          # the capture first at the boundary, data-shadow after its slice
    st = await sup.state.load_all()
    assert st["data-shadow"].state_reason                                     # waiting, never stopped or shortened (it was not running)
    sup.runner.of("finedge-capture").finish(0)
    clock.advance(minutes=2)
    await sup.step()
    assert sup.runner.started == ["finedge-capture", "data-shadow"]            # data-shadow simply re-runs after the capture's slice


@pytest.mark.asyncio
async def test_ahead_of_its_line_data_shadow_still_goes_before_the_overdue_capture():
    sup, clock = make([shadow(), night_capture()], free=200, behind=False)
    await sup.step()
    assert sup.runner.started == ["data-shadow"]                              # CAPTURE_GIVES_WAY, as before: the capture is demoted behind it


@pytest.mark.asyncio
async def test_a_running_data_shadow_is_never_stopped_for_the_capture():
    from finlit.jobs.due import JobState
    sup, clock = make([shadow(), night_capture(min_gap_min=5, probe="work-waiting")], free=200, behind=False)
    await sup.state.save(JobState(job="finedge-capture", first_seen_at=NIGHT - timedelta(days=3), last_success_at=NIGHT, last_attempt_at=NIGHT))
    await sup.step()
    assert sup.runner.started == ["data-shadow"]                              # the capture just ran (its 5-minute gap): data-shadow takes the lane
    sup.probes["finedge-capture-behind"] = _yes
    sup._probe_cache.clear()
    clock.advance(minutes=6)
    await sup.step()
    h = sup.runner.of("data-shadow")
    assert not h.terminated and not h.killed and h.poll() is None              # it runs its slice to the end
    assert sup.runner.started == ["data-shadow", "finedge-capture"]            # behind its line, the capture goes beside it (200 MB fits)


async def _yes():
    return True
