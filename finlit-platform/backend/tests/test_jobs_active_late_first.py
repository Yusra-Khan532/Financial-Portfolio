"""For #881 (21 Dec 2026, the coordinator from the live /api/jobs/status at 12:05 UTC): results (190 MB, a 2-hour promise in active hours) was
5.5 hours late. Lighter than the most the container had free with nothing running (226 MB), it waited for 190 MB to be free at the moment it was
looked at, which never came while the server swapped (the gate takes the server's free memory too); meanwhile each starved run-alone job took the
turn and started after its settle whatever was free. A job whose promise runs in active hours and is past it now goes before the run-alone claim
and the starved jobs, and takes the run-alone turn itself when it does not fit."""
from datetime import timedelta

from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla

from test_jobs_supervisor import NOON, light, make, settle

IDLE, SWAPPING = 226, 67           # the live memoryGate.idleFreeMb and the free memory the gate read at 12:05 UTC


def results():
    return light("results", 5, weight_mb=190, interval_min=25, active_hours=(8, 23), sla=Sla("active", 2.0), catchup=False, max_runtime_min=15)


def starved_alone():
    """mf as on the live table: too big to share the container, no promise, waiting for days (starved)."""
    return light("mf", 40, weight_mb=300, sla=Sla("none"), interval_min=24 * 60, max_runtime_min=15)


async def _setup():
    sup, clock = make([results(), starved_alone()], free=IDLE)
    await sup.state.save(JobState(job="results", first_seen_at=NOON - timedelta(days=10), last_attempt_at=NOON - timedelta(hours=6),
                                  last_success_at=NOON - timedelta(hours=6)))
    await sup.state.save(JobState(job="mf", first_seen_at=NOON - timedelta(days=2)))
    sup._idle_free = [((NOON - timedelta(hours=1)).timestamp(), IDLE)]       # the most the container has had free with nothing running
    sup.resources.free_mb = SWAPPING
    return sup, clock


async def test_a_late_active_hours_job_takes_the_run_alone_turn_before_a_starved_one():
    """Fails on the old rules: mf (starved) took the run-alone turn and results waited for 190 MB that never came."""
    sup, clock = await _setup()
    plan = await sup.plan()
    assert "results" in plan.late_due and "mf" in plan.starved
    assert plan.alone == "results", plan.blocked
    assert "results needs the memory to itself" in plan.blocked["mf"]


async def test_while_the_server_swaps_the_late_job_still_starts_after_one_settle():
    sup, clock = await _setup()
    started = []
    for _ in range(15):
        sup.resources.free_mb = SWAPPING
        await settle(sup, clock, 60)
        started += [h.job.name for h in sup.runner.handles if h.job.name not in started]
        if started:
            break
    assert started and started[0] == "results", started


async def test_a_late_job_without_an_active_hours_promise_keeps_the_old_order():
    sup, clock = make([light("daily", 5, weight_mb=190, sla=Sla("hours", 2), interval_min=24 * 60, max_runtime_min=15), starved_alone()], free=IDLE)
    await sup.state.save(JobState(job="daily", first_seen_at=NOON - timedelta(days=10), last_attempt_at=NOON - timedelta(hours=6),
                                  last_success_at=NOON - timedelta(hours=6)))
    await sup.state.save(JobState(job="mf", first_seen_at=NOON - timedelta(days=2)))
    sup._idle_free = [((NOON - timedelta(hours=1)).timestamp(), IDLE)]
    sup.resources.free_mb = SWAPPING
    plan = await sup.plan()
    assert plan.alone == "mf"
