"""For #881 (21 Dec 2026, the coordinator from the live /api/jobs/status at 02:49 UTC): ai-h2h-check (light, 650 MB measured, a 192-hour promise,
inside it) took the run-alone turn at 02:40 and every other job waited for its whole run, twelve of them past their promise (the world jobs,
filing-lines, offload-dispatch). A job inside its promise does not take the run-alone turn, nor keep a claim on it, while a job past its promise is
waiting for memory: the late one goes first. A starved job (the fair turn) keeps its turn, so the late jobs never hold a job back for ever."""
from datetime import timedelta

from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla

from finlit.jobs.supervisor import Supervisor

from test_jobs_supervisor import NOON, light, make, settle

IDLE = 150          # the most the container has had free with no job running (the live idleFreeMb of the 2 GB host swings around this)


def h2h():
    """ai-h2h-check as in registry.py: light, a 192-hour promise, its measured weight (650 MB) too big to share the container."""
    return light("ai-h2h-check", 72, weight_mb=650, sla=Sla("hours", 192), interval_min=30)   # live: its probe, at least 30 minutes apart


def classify():
    """a world job: light, every 10 minutes, a 2-hour promise, small enough to share the container when the memory is free."""
    return light("world-classify", 26, weight_mb=140, interval_min=10, sla=Sla("hours", 2), catchup=False)


async def _states(sup, h2h_ran_h=8.0, classify_ran_h=6.0):
    for name, h in (("ai-h2h-check", h2h_ran_h), ("world-classify", classify_ran_h)):
        at = NOON - timedelta(hours=h)
        await sup.state.save(JobState(job=name, first_seen_at=NOON - timedelta(days=10), last_attempt_at=at, last_success_at=at))


def _seen_idle(sup, mb=IDLE):
    """the container has been watched with nothing running: at most `mb` MB free"""
    t = NOON.timestamp()
    sup._idle_free = [(t - 3600 + 60 * i, mb) for i in range(30)]


async def test_a_job_inside_its_promise_does_not_take_the_run_alone_turn_while_a_late_job_waits_for_memory():
    """Fails on the old rules: there ai-h2h-check took the turn (plan.alone) and the late world job waited for its whole run."""
    sup, clock = make([h2h(), classify()], free=100)
    await _states(sup)
    _seen_idle(sup)
    plan = await sup.plan()
    assert plan.late_due == ["world-classify"] and plan.alone is None
    assert plan.blocked["world-classify"].startswith("waiting for memory")
    assert "world-classify is past its promise and needs the memory first" in plan.blocked["ai-h2h-check"]
    # the memory frees: the late job starts; once it has, the other takes the run-alone turn as before
    sup.resources.free_mb = 160
    await settle(sup, clock, 60)
    assert sup.runner.started == ["world-classify"]
    sup.runner.of("world-classify").finish(0)
    sup.resources.free_mb = 100
    await settle(sup, clock, 60)
    plan = await sup.plan()
    assert plan.late_due == [] and (plan.alone == "ai-h2h-check" or "ai-h2h-check" in sup.runner.started)   # its turn (it may already run:
    # 22 Dec 2026 (#899, tests/test_jobs_idle_start_899.py): with nothing of ours running for ALONE_IDLE_START_S the run-alone job starts)


async def test_a_claim_held_by_a_job_inside_its_promise_goes_back_to_the_queue_when_a_late_job_is_due():
    sup, clock = make([h2h(), classify()], free=100)
    await _states(sup)
    _seen_idle(sup)
    sup._alone_claim = "ai-h2h-check"                  # it was counting down to run alone before the world job fell late
    plan = await sup.plan()
    assert plan.alone is None and "past its promise" in plan.blocked["ai-h2h-check"]


def test_a_job_that_completed_and_is_inside_its_promise_is_not_starved():
    """Live, 21 Dec 02:40 UTC: ai-h2h-check had completed 8 hours before (its promise: 192 hours) and counted as starved (its probe's gap is 30
    minutes), so it went before twelve jobs past their promise. Fails on the old rule."""
    j = h2h()
    done = JobState(job=j.name, last_attempt_at=NOON - timedelta(hours=8), last_success_at=NOON - timedelta(hours=8))
    assert Supervisor.starved_h(j, done, NOON) is None
    never = JobState(job=j.name, first_seen_at=NOON - timedelta(hours=8))                  # never completed: starved as before
    assert Supervisor.starved_h(j, never, NOON) == 8.0
    late = JobState(job=j.name, last_attempt_at=NOON - timedelta(hours=200), last_success_at=NOON - timedelta(hours=200))   # past its promise
    assert Supervisor.starved_h(j, late, NOON) == 200.0
    failing = JobState(job=j.name, last_attempt_at=NOON - timedelta(hours=8), last_success_at=None, first_seen_at=NOON - timedelta(days=3))
    assert Supervisor.starved_h(j, failing, NOON) == 8.0


async def test_a_starved_job_keeps_its_run_alone_turn_over_the_late_jobs():
    """The fair turn holds: a job that never completed and has waited past its own rhythm plus STARVE_GRACE_H takes the turn even while late
    jobs wait (own-embed, doc-kpis and the like on 20 Dec)."""
    sup, clock = make([h2h(), classify()], free=100)
    await _states(sup)
    await sup.state.save(JobState(job="ai-h2h-check", first_seen_at=NOON - timedelta(days=2)))     # never completed
    _seen_idle(sup)
    plan = await sup.plan()
    assert "ai-h2h-check" in plan.starved and plan.alone == "ai-h2h-check"


async def test_with_no_late_job_the_run_alone_turn_is_as_before():
    sup, clock = make([h2h(), classify()], free=100)
    await _states(sup, classify_ran_h=0.5)              # the world job ran half an hour ago: inside its promise
    _seen_idle(sup)
    plan = await sup.plan()
    assert plan.late_due == [] and plan.alone == "ai-h2h-check"
