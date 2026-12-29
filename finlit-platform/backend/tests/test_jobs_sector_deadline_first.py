"""For #898 (22 Dec 2026, 05:15 IST, the live /api/jobs/status): the sector build had not started. It may START only 03:30-07:30 IST and needs
about 1 h 50 min (two 90-minute slices) before the 09:15 open. It waited behind world-cluster's run-alone claim (330 MB, overdue), and being inside
its own promise it would then give way to every late job waiting for memory (#881's 02:49 rule): eight world jobs were overdue, so its window would
pass and Sector Pulse would open on the last session's figures. Now a due job inside its own start hours with a hard end goes right after the live
prices and takes the run-alone turn itself. It still waits for a running job to finish; outside those hours nothing changes."""
from datetime import timedelta

import pytest

from finlit.jobs.due import JobState
from finlit.jobs.registry import SECTOR_HOURS, Job, Sla

from test_jobs_supervisor import light, make

pytestmark = pytest.mark.asyncio
TUE_0515 = __import__("jobs_fakes").ist(2026, 12, 22, 5, 15)     # 23:45 UTC on 21 Dec, the live check
IDLE, FREE = 245, 18                                              # the live memoryGate.idleFreeMb and the free memory the gate read


def sectors(**kw):
    return Job("sectors", ("refresh-sectors",), cls="bulk", priority=13, max_runtime_min=90, weight_mb=450, resumable=True,
               time_rule=SECTOR_HOURS, sla=Sla("session", 16), **kw)


def world(name, mb, prio):
    return light(name, prio, weight_mb=mb, sla=Sla("hours", 1), interval_min=10, max_runtime_min=9)


async def _setup(now=TUE_0515, jobs=None):
    jobs = jobs or [sectors(), world("world-cluster", 330, 26), world("world-wire", 150, 23), world("world-tag", 170, 26)]
    sup, clock = make(jobs, now=now, free=IDLE)
    for j in jobs:
        if j.name == "sectors":   # last built 18 Dec (19 and 20 Dec had no session): the 21 Dec session is due
            await sup.state.save(JobState(job=j.name, first_seen_at=now - timedelta(days=30), last_status="ok",
                                          last_attempt_at=now - timedelta(days=3, hours=15), last_success_at=now - timedelta(days=3, hours=14)))
        else:                     # the world jobs: overdue, last run hours ago
            await sup.state.save(JobState(job=j.name, first_seen_at=now - timedelta(days=30), last_status="ok",
                                          last_attempt_at=now - timedelta(hours=7), last_success_at=now - timedelta(hours=7)))
    sup._idle_free = [((now - timedelta(hours=1)).timestamp(), IDLE)]
    sup.resources.free_mb = FREE
    return sup, clock


async def test_inside_its_hours_the_sector_build_takes_the_run_alone_turn_before_the_late_world_jobs():
    """Fails on the old rules: world-cluster (late, the claim) took the turn, and sectors gave way to every late job after it."""
    sup, _ = await _setup()
    plan = await sup.plan()
    assert plan.verdicts["sectors"].due and plan.deadline == ["sectors"]
    assert {"world-cluster", "world-wire", "world-tag"} <= set(plan.late_due)
    assert plan.alone == "sectors", plan.blocked
    assert "sectors needs the memory to itself" in plan.blocked["world-cluster"]
    assert "is past its promise and needs the memory first" not in plan.blocked.get("sectors", "")


async def test_it_starts_after_one_settle_and_the_late_jobs_follow():
    sup, clock = await _setup()
    started = []
    for _ in range(15):
        sup.resources.free_mb = FREE
        clock.advance(seconds=60)
        await sup.step()
        started = [h.job.name for h in sup.runner.handles]
        if started:
            break
    assert started[:1] == ["sectors"], started


async def test_outside_its_hours_nothing_changes():
    """At 08:00 IST no new sector build may start: it is not due, and the late world job takes the turn as before."""
    sup, _ = await _setup(now=TUE_0515 + timedelta(hours=2, minutes=45))
    plan = await sup.plan()
    assert not plan.verdicts["sectors"].due and plan.deadline == []
    assert plan.alone in ("world-cluster", "world-tag", "world-wire")


async def test_a_job_without_a_hard_end_keeps_the_old_order():
    """A bulk job of the same size inside its promise but with no time rule is no deadline job: the late world job keeps the turn (#881)."""
    other = Job("big", ("big",), cls="bulk", priority=13, max_runtime_min=90, weight_mb=450, resumable=True, sla=Sla("hours", 200), interval_min=60)
    sup, _ = await _setup(jobs=[other, world("world-cluster", 330, 26)])
    # due (hourly) but not starved: last run 2 hours ago. (A job 3.6 days without a run would be starved since #2197, DAILY_TURN_H, and take
    # the turn as every job does once a day, which is not what this test is about.)
    await sup.state.save(JobState(job="big", first_seen_at=TUE_0515 - timedelta(days=30), last_status="ok",
                                  last_attempt_at=TUE_0515 - timedelta(hours=2, minutes=30), last_success_at=TUE_0515 - timedelta(hours=2)))
    plan = await sup.plan()
    assert plan.deadline == [] and "big" not in plan.starved and plan.alone == "world-cluster"
