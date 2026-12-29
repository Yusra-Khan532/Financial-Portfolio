"""22 Dec 2026 (for #899, the coordinator from A13's 13:46Z reading on fdb1437): company-mix (light, 180 MB) had never run after about 5 hours,
each time behind another run-alone job (market-mood, then ai-cost-rollup, then results). In active hours a job past an active promise (results,
market-mood, calendars: late again every cycle on a host where every job runs alone) and the held run-alone claim were ordered before every starved
job, so a starved light job had no bound on its wait.

Now a starved job whose wait has passed its own rhythm plus STARVE_GRACE_H plus STARVED_FIRST_EXTRA_H goes right after the live prices and the jobs
in their deadline hours: before the active-late jobs and the claim. A never-run hourly job therefore gets its turn within about six hours of
being first seen, whatever keeps arriving; the jobs it passes take the next turns."""
from datetime import timedelta

from finlit.jobs.due import JobState
from finlit.jobs.registry import Job, Sla
from finlit.jobs.supervisor import STARVE_GRACE_H, STARVED_FIRST_EXTRA_H

from test_jobs_supervisor import make


def _jobs():
    return [Job("results", ("results",), cls="light", priority=1, weight_mb=190, interval_min=25, sla=Sla("active", 1.5)),
            Job("market-mood", ("market-mood",), cls="light", priority=30, weight_mb=520, interval_min=30, sla=Sla("active", 2.0)),
            Job("company-mix", ("company-mix",), cls="light", priority=65, weight_mb=180, interval_min=60, sla=Sla("hours", 24))]


async def _setup(cm_seen_h):
    sup, clock = make(_jobs(), free=0)
    now = clock.now()
    sup._idle_free = [(now.timestamp() - 3600, 246)]
    for n in ("results", "market-mood"):                                         # both past their active promise (3 h since their last run)
        s = JobState(job=n, first_seen_at=now - timedelta(days=30))
        s.last_success_at = s.last_attempt_at = now - timedelta(hours=3)
        s.last_status = "ok"
        await sup.state.save(s)
    await sup.state.save(JobState(job="company-mix", first_seen_at=now - timedelta(hours=cm_seen_h)))   # never ran
    sup._due_since["company-mix"] = now.timestamp() - cm_seen_h * 3600
    return sup


async def test_a_light_job_starved_past_the_bound_goes_before_the_active_late_jobs():
    bound = 1 + STARVE_GRACE_H + STARVED_FIRST_EXTRA_H                           # hourly: 1 h rhythm + 3 h grace + the extra
    assert bound == 6.0
    sup = await _setup(bound + 0.5)
    plan = await sup.plan()
    assert "company-mix" in plan.starved
    assert plan.alone == "company-mix", (plan.alone, plan.blocked)              # it takes the run-alone turn, ahead of results and market-mood


async def test_below_the_bound_the_active_late_jobs_still_go_first():
    sup = await _setup(5.0)                                                      # starved (over 4 h), not yet past the bound
    plan = await sup.plan()
    assert "company-mix" in plan.starved and plan.alone != "company-mix"


async def test_with_nothing_running_the_turn_never_stays_at_its_wait_has_not_begun():
    """(2): "its wait has not begun" is said only while jobs of ours run; with nothing running the run-alone job starts within a tick
    (ALONE_IDLE_START_S, #2213), and the job behind it goes next."""
    sup = await _setup(1.0)                                                      # company-mix not starved yet: results takes the turn
    sup._last_busy = sup.clock.now().timestamp() - 3600                          # nothing of ours has run for an hour
    for _ in range(2):
        sup.clock.advance(seconds=61)
        await sup.step()
    assert sup.runner.started and sup.runner.started[0] in ("results", "market-mood")   # within two ticks of nothing running, not ten minutes
