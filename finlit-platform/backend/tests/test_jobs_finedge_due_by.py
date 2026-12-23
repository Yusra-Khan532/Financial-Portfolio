"""For #899 (the owner, 21 Dec 2026: FinEdge access has an end, since 23 Dec 22 Jan 2027; every capture run missed is data lost for good). finedge-capture (audit, no
time promise, resumable) had not completed since 18 Dec with 156,540 requests left: on the 2 GB host it was stopped ("paused") for every run-alone
job, stress at 05:25 and commodity-history at 02:14 on 21 Dec, and the 48-hour turn (#1929) gives it one completed run every two days at best.
Until FINEDGE_ENDS (Job.due_by) the capture and its export count as overdue whenever they are due: outside market hours they are not stopped for
a run-alone job and take their turn; inside market hours they still step aside (#1936). From the day after the end the usual rules apply by themselves."""
from datetime import timedelta

from finlit.jobs.due import JobState
from finlit.jobs.registry import FINEDGE_ENDS, Sla, build_jobs
from finlit.jobs.supervisor import Supervisor

from test_jobs_fair_turn import TURN_S, _late_world, world
from test_jobs_supervisor import NOON, audit, make, settle

IDLE = 350
NIGHT = NOON + timedelta(hours=12)       # 00:00 IST, outside market hours
UNTIL = (NOON + timedelta(days=3)).isoformat()


def capture(**kw):
    """finedge-capture as in registry.py (audit, no promise, resumable, work always waiting), with a due_by three days ahead."""
    return audit("finedge-capture", 90, interval_min=5, sla=Sla("none"), resumable=True, max_runtime_min=55, weight_mb=130, due_by=UNTIL, **kw)


def test_until_its_date_a_due_by_job_is_overdue_whenever_due_then_the_usual_rules():
    j = capture()
    ran = JobState(job=j.name, last_success_at=NIGHT - timedelta(hours=1))
    assert Supervisor.no_promise_overdue(j, ran, NIGHT) == 1.0                           # an hour since its last success: already overdue
    assert Supervisor.no_promise_overdue(j, JobState(job=j.name), NIGHT) is not None      # never seen, never ran
    later = NIGHT + timedelta(days=4)                                                    # past its date
    assert Supervisor.no_promise_overdue(j, JobState(job=j.name, last_success_at=later - timedelta(hours=1)), later) is None
    plain = audit("x", 90, sla=Sla("none"), resumable=True, max_runtime_min=55)
    assert Supervisor.no_promise_overdue(plain, ran, NIGHT) is None                      # no due_by: the 48-hour rule as before
    # inside market hours the usual rules: overdue only after NO_PROMISE_DUE_H, so it never takes a turn only to be stopped again
    assert Supervisor.no_promise_overdue(j, JobState(job=j.name, last_success_at=NOON - timedelta(hours=1)), NOON) is None
    assert Supervisor.no_promise_overdue(j, JobState(job=j.name, last_success_at=NOON - timedelta(hours=50)), NOON) is not None


def test_the_live_capture_and_export_hold_until_finedge_ends():
    jobs = {j.name: j for j in build_jobs()}
    assert FINEDGE_ENDS == "2027-01-22T23:59:00+05:30"
    assert jobs["finedge-capture"].due_by == FINEDGE_ENDS and jobs["finedge-export"].due_by == FINEDGE_ENDS
    assert jobs["data-shadow"].due_by == FINEDGE_ENDS                                     # its four clean nights before FinEdge ends
    assert sum(1 for j in jobs.values() if j.due_by) == 3


async def _night_with_a_late_run_alone_job(now):
    sup, clock = make([world("world-cluster", 21), capture()], free=IDLE, now=now)
    at = now - timedelta(hours=2)
    await sup.state.save(JobState(job="world-cluster", first_seen_at=now - timedelta(days=5), last_attempt_at=at, last_success_at=at))
    await sup.state.save(JobState(job="finedge-capture", first_seen_at=now - timedelta(days=10), last_attempt_at=now - timedelta(minutes=30),
                                  last_success_at=now - timedelta(minutes=30)))     # it completed half an hour ago: not 48 hours overdue
    sup.resources.free_mb = IDLE
    for _ in range(3):
        await settle(sup, clock, 60)
        if "finedge-capture" in sup.running:
            break
    return sup, clock


async def test_outside_market_hours_a_running_capture_is_not_stopped_for_a_late_run_alone_job():
    """Fails on the old rules: the capture, which completed half an hour ago, was stopped ("paused") for the late world job."""
    sup, clock = await _night_with_a_late_run_alone_job(NIGHT)
    assert "finedge-capture" in sup.running
    for _ in range(20):
        sup.runner.of("finedge-capture").touch()
        sup.resources.free_mb = IDLE - 130
        await settle(sup, clock, 60)
        assert not sup.runner.of("finedge-capture").terminated, "the capture was paused for the run-alone job"


async def test_inside_market_hours_nothing_changes_the_run_alone_job_goes_first():
    sup, clock = make([world("world-cluster", 21), capture()], free=IDLE, now=NOON)
    at = NOON - timedelta(hours=2)
    await sup.state.save(JobState(job="world-cluster", first_seen_at=NOON - timedelta(days=5), last_attempt_at=at, last_success_at=at))
    await sup.state.save(JobState(job="finedge-capture", first_seen_at=NOON - timedelta(days=10), last_attempt_at=NOON - timedelta(minutes=30),
                                  last_success_at=NOON - timedelta(minutes=30)))
    plan = await sup.plan()
    assert plan.alone == "world-cluster" and "finedge-capture" not in [j.name for j in plan.start]
