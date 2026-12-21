"""For #881 (21 Dec 2026, the coordinator from the live /api/jobs/status at 17:30 UTC): gov-schemes (120 MB) had never started. It was starved, but
lighter than the most the container had free with nothing running (226 MB), so on its turn it waited for 120 MB to be free, which never came while
the server's free memory less the 250 MB reserve stayed near 0. A starved job that does not fit now takes the run-alone turn itself, as a raised
one does, and starts after one settle; the reserve is unchanged."""
from datetime import timedelta

from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla
from finlit.jobs.resources import HOST_RESERVE_MB
from finlit.jobs.supervisor import STARVED_WAIT_S

from test_jobs_supervisor import NOON, light, make, settle

IDLE, SWAPPING = 226, 9            # the live idle max and the server's free memory less the reserve (259 - 250)


def gov_schemes():
    return light("gov-schemes", 60, weight_mb=120, sla=Sla("hours", 30), interval_min=24 * 60, max_runtime_min=20)


async def _setup(**kw):
    sup, clock = make([gov_schemes()], free=IDLE, **kw)
    await sup.state.save(JobState(job="gov-schemes", first_seen_at=NOON - timedelta(days=2)))     # never ran: starved
    sup._idle_free = [((NOON - timedelta(hours=1)).timestamp(), IDLE)]
    sup._due_since["gov-schemes"] = (NOON - timedelta(hours=3)).timestamp()                     # due since its 21:50 IST start, waiting since
    sup.resources.free_mb = SWAPPING
    return sup, clock


async def test_a_starved_job_lighter_than_the_idle_max_takes_the_run_alone_turn_and_starts():
    """Fails on the old rules: it waited 'for memory: 9 MB free, needs about 120 MB' for ever."""
    sup, clock = await _setup()
    plan = await sup.plan()
    assert "gov-schemes" in plan.starved and plan.alone == "gov-schemes", plan.blocked
    started = False
    for _ in range(15):
        sup.resources.free_mb = SWAPPING
        await settle(sup, clock, 60)
        if any(h.job.name == "gov-schemes" for h in sup.runner.handles):
            started = True
            break
    assert started


async def test_a_job_that_is_not_starved_still_waits_for_its_memory_and_the_reserve_is_unchanged():
    sup, clock = make([gov_schemes()], free=IDLE)
    at = NOON - timedelta(hours=1)
    await sup.state.save(JobState(job="gov-schemes", first_seen_at=NOON - timedelta(days=2), last_attempt_at=at, last_success_at=at - timedelta(days=1)))
    sup._idle_free = [((NOON - timedelta(hours=1)).timestamp(), IDLE)]
    sup.resources.free_mb = SWAPPING
    plan = await sup.plan()
    assert "gov-schemes" not in plan.starved                                         # it ran an hour ago
    assert "waiting for memory" in plan.blocked["gov-schemes"] and plan.alone is None
    assert HOST_RESERVE_MB == 250


async def test_a_starved_job_that_has_only_just_become_due_still_waits_for_its_memory():
    """The rules of #1948 for a job whose memory may free in a moment: only after STARVED_WAIT_S of waiting does a starved job take the turn."""
    assert STARVED_WAIT_S == 3600
    sup, clock = await _setup()
    sup._due_since["gov-schemes"] = NOON.timestamp()                                            # due just now
    plan = await sup.plan()
    assert "gov-schemes" in plan.starved and plan.alone is None
    assert plan.blocked["gov-schemes"].startswith("waiting for memory")
