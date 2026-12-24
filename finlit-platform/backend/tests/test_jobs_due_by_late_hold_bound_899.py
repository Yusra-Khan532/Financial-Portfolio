"""24 Dec 2026 (for #899, the coordinator at 12:47 UTC): from 11:48 UTC the FinEdge capture (a due_by job, about 180 MB) waited "score-mf is late
and needs the memory first" while score-mf (late, 350 MB) waited for memory the host did not have (248 MB free): 248 MB would have run the
capture, and both stood still. Outside market hours a due_by job passed over for DUE_BY_LATE_HOLD_MAX_S (30 minutes) in a row no longer waits for
a late job that does not fit: it starts beside it if it fits itself. The late job keeps its place ahead of it, so it takes the next free memory
first; a late job that fits inside the 30 minutes still goes first; in market hours nothing changes."""
from datetime import timedelta

import pytest

from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla
from finlit.jobs.supervisor import DUE_BY_LATE_HOLD_MAX_S, DUE_BY_PASSED_MAX_S
from jobs_fakes import ist
from test_jobs_supervisor import audit, bulk, make

pytestmark = pytest.mark.asyncio
EVENING = ist(2026, 12, 24, 18, 16)          # 12:46 UTC, Thursday, after the close: the capture's night hours
MARKET = ist(2026, 12, 23, 11, 0)            # Wednesday, market open
UNTIL = "2027-01-22T18:29:00+00:00"


def capture():
    """finedge-capture as in registry.py: audit, no promise, resumable, a date to finish by, first outside market hours."""
    return audit("finedge-capture", 90, interval_min=5, sla=Sla("none"), resumable=True, max_runtime_min=55, weight_mb=180, due_by=UNTIL,
                 first_off_market=True)


def score_mf():
    """score-mf as live at 12:46 UTC: bulk, a 26-hour promise, 250 MB (the gate adds the bulk reserve: "needs about 350 MB")."""
    return bulk("score-mf", 55, weight_mb=250, sla=Sla("hours", 26), interval_min=24 * 60)


async def _setup(now, free=248):
    sup, clock = make([score_mf(), capture()], free=free, now=now)
    t = now.timestamp()
    sup._idle_free = [(t - 3600 + 60 * i, 355) for i in range(30)]          # the best idle free as live (355 MB): score-mf fits beside nothing
    await sup.state.save(JobState(job="score-mf", first_seen_at=now - timedelta(days=30), last_status="ok",
                                  last_attempt_at=now - timedelta(hours=28.8), last_success_at=now - timedelta(hours=28.8)))
    await sup.state.save(JobState(job="finedge-capture", first_seen_at=now - timedelta(days=30), last_status="ok",
                                  last_attempt_at=now - timedelta(hours=1.8), last_success_at=now - timedelta(hours=1)))
    return sup, clock


def started(plan):
    return [j.name for j in plan.start]


async def test_the_1246_case_the_capture_waits_at_most_30_minutes_then_starts_beside_the_late_job():
    sup, clock = await _setup(EVENING)
    plan = await sup.plan()
    assert plan.verdicts["score-mf"].due and plan.blocked["score-mf"].startswith("waiting for memory")
    assert "finedge-capture" in plan.demoted
    assert plan.blocked["finedge-capture"].startswith("waiting: score-mf is late and needs the memory first")
    clock.advance(seconds=DUE_BY_LATE_HOLD_MAX_S - 60)
    plan = await sup.plan()
    assert "finedge-capture" not in started(plan) and "score-mf is late" in plan.blocked["finedge-capture"]     # still inside 30 minutes
    clock.advance(seconds=120)
    plan = await sup.plan()
    assert "finedge-capture" in started(plan)                                   # 31 minutes: it fits in 248 MB and starts beside score-mf
    assert "score-mf" not in started(plan) and plan.blocked["score-mf"].startswith("waiting for memory")
    assert DUE_BY_LATE_HOLD_MAX_S < DUE_BY_PASSED_MAX_S                          # sooner than the two-hour turn of the existing bound


async def test_the_capture_still_needs_to_fit_itself():
    """After 30 minutes the capture starts only if it fits now: with 100 MB free (it needs 180) it keeps waiting behind score-mf and never takes
    a run-alone turn ahead of it."""
    sup, clock = await _setup(EVENING, free=100)
    await sup.plan()
    clock.advance(seconds=DUE_BY_LATE_HOLD_MAX_S + 60)
    plan = await sup.plan()
    assert "finedge-capture" not in started(plan) and "score-mf is late" in plan.blocked["finedge-capture"]
    assert plan.alone != "finedge-capture"


async def test_a_late_job_that_fits_soon_goes_first_and_the_capture_still_waits():
    sup, clock = await _setup(EVENING)
    await sup.plan()
    clock.advance(seconds=10 * 60)
    sup.resources.free_mb = 400                                                  # the memory frees inside the 30 minutes
    plan = await sup.plan()
    assert "score-mf" in started(plan) and "finedge-capture" not in started(plan)


async def test_the_late_job_keeps_first_claim_on_the_next_free_memory():
    """Past the 30 minutes, when the memory for both appears in one tick, the late job is still taken first."""
    sup, clock = await _setup(EVENING, free=100)
    await sup.plan()
    clock.advance(seconds=DUE_BY_LATE_HOLD_MAX_S + 60)
    sup.resources.free_mb = 360                                                  # enough for score-mf (350), not for both
    plan = await sup.plan()
    assert started(plan) == ["score-mf"]


async def test_in_market_hours_nothing_changes():
    sup, clock = await _setup(MARKET)
    plan0 = await sup.plan()
    clock.advance(seconds=DUE_BY_LATE_HOLD_MAX_S + 60)
    plan = await sup.plan()
    assert "finedge-capture" not in started(plan)
    assert plan.blocked.get("finedge-capture", "") == plan0.blocked.get("finedge-capture", "") or "score-mf" in plan.blocked.get("finedge-capture", "")
