"""For #881 (21 Dec 2026, the coordinator from the live job table): ai-h2h-check (650 MB measured, so it runs alone) held the run-alone turn at
12:29 IST on a market day while quotes, kpi-registry, company-docs and the FinEdge capture waited behind it, though its set runs only in the
quiet hours and a daytime run ends in a second. It now starts only every night from 21:30 to 08:30 IST (QUIET_NIGHTS)."""
from datetime import timedelta

from finlit.jobs.due import Ctx, JobState, evaluate
from finlit.jobs.registry import QUIET_NIGHTS, build_jobs
from finlit.jobs.schedule import ist as in_ist
from jobs_fakes import ist

JOB = {j.name: j for j in build_jobs()}["ai-h2h-check"]
MON_DAY = ist(2026, 12, 21, 12, 29)          # the live moment: Monday, market open
MON_NIGHT = ist(2026, 12, 21, 22, 0)


def _state(now):
    """Work waiting (its probe says the set is due), last run 8 hours ago and inside its 192-hour promise."""
    at = now - timedelta(hours=8)
    return JobState(job=JOB.name, first_seen_at=now - timedelta(days=10), last_attempt_at=at, last_success_at=at)


def test_ai_h2h_check_is_not_due_by_day_and_is_due_at_night():
    assert JOB.time_rule is QUIET_NIGHTS
    day = evaluate(JOB, _state(MON_DAY), Ctx(now=MON_DAY, probes={"ai-h2h-check": True}))
    assert not day.due and "21:30" in (day.reason or "")
    night = evaluate(JOB, _state(MON_NIGHT), Ctx(now=MON_NIGHT, probes={"ai-h2h-check": True}))
    assert night.due


def test_the_quiet_nights_rule():
    ok = lambda *a: QUIET_NIGHTS.ok(in_ist(ist(*a)))    # noqa: E731  (the rule takes IST times, as due.py passes them)
    assert ok(2026, 12, 21, 21, 30) and ok(2026, 12, 22, 8, 29) and ok(2026, 12, 20, 2, 0)
    assert not ok(2026, 12, 21, 8, 30) and not ok(2026, 12, 21, 12, 29) and not ok(2026, 12, 20, 14, 0)     # every day, weekends too
    assert QUIET_NIGHTS.next_start(in_ist(MON_DAY)) == in_ist(ist(2026, 12, 21, 21, 30))


def test_discovery_runs_only_at_night_too():
    """Its measured peak is 720 MB, so it runs alone; at 13:42 IST on 21 Dec it was next in line for the run-alone turn in market hours."""
    job = {j.name: j for j in build_jobs()}["discovery"]
    assert job.time_rule is QUIET_NIGHTS
    st = lambda now: JobState(job="discovery", first_seen_at=now - timedelta(days=10), last_attempt_at=now - timedelta(hours=2),   # noqa: E731
                              last_success_at=now - timedelta(hours=8))
    assert not evaluate(job, st(MON_DAY), Ctx(now=MON_DAY, probes={"discovery": True})).due
    assert evaluate(job, st(MON_NIGHT), Ctx(now=MON_NIGHT, probes={"discovery": True})).due
