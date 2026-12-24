"""23 Dec 2026 (for #899; the coordinator at 22:48 UTC, "every job completes every day"): finedge-export, the durable copy of the FinEdge
capture, had not run for 62 hours (last attempt 21 Dec 08:45 UTC). Not memory (150 MB, audit lane): order. At night the capture is
first_off_market and takes every boundary of the audit lane (one audit at a time); the export has due_by, so the starved-past-the-bound rule
leaves it out and it is demoted whenever a market-facing job is late; by day the run-alone turns hold it (only light jobs go in the gap). Now the
export has the capture's own capture-first hours too: inside the night group its own order applies (starved first, then priority 88 before the
capture's 90), so it takes the lane at the capture's next run boundary and the capture continues after it. No job is stopped, shortened or
skipped; the day hours are unchanged."""
from datetime import timedelta

import pytest

from finlit.jobs.due import JobState
from finlit.jobs.registry import FINEDGE_ENDS, Sla, build_jobs

from test_jobs_finedge_due_by import NIGHT, UNTIL, capture as _capture
from test_jobs_supervisor import NOON, audit, make



def capture(**kw):
    return _capture(first_off_market=True, **kw)


def export(**kw):
    """finedge-export as in registry.py: audit, priority 88, no promise, resumable, 150 MB, due by FinEdge's end, the capture-first hours."""
    kw.setdefault("first_off_market", True)
    return audit("finedge-export", 88, interval_min=30, sla=Sla("none"), resumable=True, max_runtime_min=55, weight_mb=150, due_by=UNTIL, **kw)


async def _states(sup, now, export_ran_h=62):
    await sup.state.save(JobState(job="finedge-export", first_seen_at=now - timedelta(days=10), last_attempt_at=now - timedelta(hours=export_ran_h),
                                  last_success_at=now - timedelta(hours=export_ran_h)))
    await sup.state.save(JobState(job="finedge-capture", first_seen_at=now - timedelta(days=10), last_attempt_at=now - timedelta(minutes=30),
                                  last_success_at=now - timedelta(minutes=30)))


def test_the_registry_gives_the_export_the_capture_first_hours():
    live = {x.name: x for x in build_jobs()}
    ex = live["finedge-export"]
    assert ex.first_off_market and ex.due_by == FINEDGE_ENDS and ex.cls == "audit" and ex.priority < live["finedge-capture"].priority


@pytest.mark.asyncio
async def test_at_night_the_starved_export_takes_the_audit_lane_before_the_capture():
    now = NIGHT + timedelta(hours=1)
    sup, clock = make([capture(), export()], free=900, now=now)
    await _states(sup, now)
    plan = await sup.plan()
    assert set(plan.night_first) == {"finedge-capture", "finedge-export"}
    assert [j.name for j in plan.start] == ["finedge-export"]                           # the lane's one place goes to the export
    assert "in their own lane" in plan.blocked["finedge-capture"]


@pytest.mark.asyncio
async def test_a_running_capture_is_never_stopped_the_export_goes_at_its_next_boundary():
    now = NIGHT + timedelta(hours=1)
    sup, clock = make([capture(), export()], free=900, now=now)
    await _states(sup, now, export_ran_h=0)                                              # the export just ran: not due, the capture takes the lane
    await sup.step()
    assert sup.runner.started == ["finedge-capture"]
    await _states(sup, now, export_ran_h=62)                                             # now the export is due and starved while the capture runs
    clock.advance(minutes=10)
    await sup.step()
    h = sup.runner.of("finedge-capture")
    assert not h.terminated and not h.killed and h.poll() is None                        # the capture runs its slice to the end
    assert sup.runner.started == ["finedge-capture"]                                     # one audit at a time: the export waits for the boundary
    h.finish(0)
    clock.advance(minutes=1)
    await sup.step()
    assert sup.runner.started == ["finedge-capture", "finedge-export"]                   # at the boundary the export goes, before the capture again


@pytest.mark.asyncio
async def test_without_the_capture_first_hours_the_capture_took_every_boundary():
    # the night of 21 to 23 Dec: the export, starved 62 hours, lost the audit lane to the capture at every boundary
    now = NIGHT + timedelta(hours=1)
    sup, clock = make([capture(), export(first_off_market=False)], free=900, now=now)
    await _states(sup, now)
    plan = await sup.plan()
    assert [j.name for j in plan.start] == ["finedge-capture"] and "in their own lane" in plan.blocked["finedge-export"]


@pytest.mark.asyncio
async def test_by_day_nothing_changes():
    now = NOON + timedelta(hours=1)                                                      # 13:00 IST: the day hours keep the usual rules
    sup, clock = make([capture(), export()], free=900, now=now)
    await _states(sup, now)
    plan = await sup.plan()
    assert plan.night_first == []


# ------------------------------------------------------------------------------------------------ the root rule: a due_by job can starve too
def _day_jobs():
    from finlit.jobs.registry import Job
    return [Job("results", ("results",), cls="light", priority=1, weight_mb=190, interval_min=25, sla=Sla("active", 1.5)),
            Job("market-mood", ("market-mood",), cls="light", priority=30, weight_mb=520, interval_min=30, sla=Sla("active", 2.0)),
            export(first_off_market=False)]


async def _day(export_waited_h):
    sup, clock = make(_day_jobs(), free=0)
    now = clock.now()
    sup._idle_free = [(now.timestamp() - 3600, 246)]
    for n in ("results", "market-mood"):                                                 # both past their active promise: late again every cycle
        s = JobState(job=n, first_seen_at=now - timedelta(days=30))
        s.last_success_at = s.last_attempt_at = now - timedelta(hours=3)
        s.last_status = "ok"
        await sup.state.save(s)
    await sup.state.save(JobState(job="finedge-export", first_seen_at=now - timedelta(days=30), last_attempt_at=now - timedelta(hours=export_waited_h),
                                  last_success_at=now - timedelta(hours=export_waited_h)))
    sup._due_since["finedge-export"] = now.timestamp() - export_waited_h * 3600
    return sup


@pytest.mark.asyncio
async def test_a_due_by_job_starved_a_day_goes_before_the_late_jobs_like_any_starved_job():
    """Fails before: starved_first left every due_by job out ("and not due_by"), so the export, starved 62 hours, never passed a late job."""
    sup = await _day(62)
    plan = await sup.plan()
    assert "finedge-export" in plan.starved
    assert plan.alone == "finedge-export", (plan.alone, plan.blocked)                    # it takes the turn, ahead of results and market-mood


@pytest.mark.asyncio
async def test_under_a_day_a_due_by_job_keeps_its_own_bound_after_the_market_facing_late_jobs():
    sup = await _day(10)                                                                 # past rhythm + 5 h, under a day (#2155 still holds)
    plan = await sup.plan()
    assert "finedge-export" in plan.starved and plan.alone != "finedge-export"


def test_a_job_starved_more_than_a_day_shows_as_degraded_on_the_status_page():
    from finlit.jobs.status import starved_degraded, starved_summary
    jobs = [export(first_off_market=False)]
    states = {"finedge-export": JobState(job="finedge-export", first_seen_at=NOON - timedelta(days=9), last_attempt_at=NOON - timedelta(hours=62),
                                         last_success_at=NOON - timedelta(hours=62))}
    rows = [{"name": "finedge-export", "state": "waiting", "reason": "waiting: ai-h2h-check needs the memory to itself"}]
    s = starved_summary(jobs, states, rows, NOON)
    assert s["over24h"] == [{"job": "finedge-export", "waitedH": 62.0}]
    deg = starved_degraded(s)
    assert deg == [{"name": "finedge-export", "reason": "starved 62.0 h: no run for more than a day (every job runs every day)"}]
    fresh = {"finedge-export": JobState(job="finedge-export", first_seen_at=NOON - timedelta(days=9), last_attempt_at=NOON - timedelta(hours=10),
                                        last_success_at=NOON - timedelta(hours=10))}
    assert starved_degraded(starved_summary(jobs, fresh, rows, NOON)) == []              # starved under a day: listed as starved, not degraded
