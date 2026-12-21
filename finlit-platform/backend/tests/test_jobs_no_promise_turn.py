"""Task #899 (20 Dec 2026, the coordinator, from the live /api/jobs/status): data-shadow (audit, no time promise, resumable, 120 MB) had not
completed since 17 Dec. On the 2 GB host a run-alone world job is nearly always waiting, and a job with no time promise gave way to every one:
it waited behind each run-alone turn ("only light jobs go in the gap"), stepped aside for any late job waiting for memory, and once started it
was stopped for the next run-alone job (yields_to_move). Jobs never stop: a no-promise job that has not completed for NO_PROMISE_DUE_H takes
the run-alone turn itself and is not asked to give way until it has run. Only the order and who steps aside change; nothing is skipped."""
from datetime import timedelta

from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla
from finlit.jobs.supervisor import NO_PROMISE_DUE_H, Supervisor

from test_jobs_fair_turn import TURN_S, _late_world, world
from test_jobs_supervisor import NOON, audit, light, make, settle

IDLE = 350          # the live memoryGate.idleFreeMb at 22:21 UTC on 20 Dec
NIGHT = NOON + timedelta(hours=12)    # 00:00 IST, outside market hours (the 48-hour rule gives way inside them, for #881)


def shadow(**kw):
    """data-shadow as in registry.py: audit lane, no time promise, resumable, every 10 minutes while there is work."""
    kw.setdefault("weight_mb", 120)
    return audit("data-shadow", 89, interval_min=10, sla=Sla("none"), resumable=True, max_runtime_min=55, **kw)


async def _not_done_since(sup, hours, name="data-shadow", now=NIGHT):
    at = now - timedelta(hours=hours)
    await sup.state.save(JobState(job=name, first_seen_at=now - timedelta(days=10), last_attempt_at=at, last_success_at=at))


# the gate's free memory on the live host, a minute apart: it swings with the website's own use (MemAvailable less the host reserve)
SWING = [40, 90, 150, 30, 200, 350, 60, 110, 180, 20, 260, 120]
SHADOW_RUN_S = 45 * 60      # its --max-minutes


async def _night(sup, clock, minutes=720):
    """`minutes` decisions a minute apart on the live host's memory: the swing less what our running jobs hold; a world run takes TURN_S and
    data-shadow's SHADOW_RUN_S (it reports progress all along), then each ends well."""
    born = {}
    for i in range(minutes):
        used = sum(h.job.weight_mb for h in sup.runner.handles if h.rc is None)
        sup.resources.free_mb = max(0, SWING[i % len(SWING)] - used)
        await settle(sup, clock, 60)
        for h in sup.runner.handles:
            born.setdefault(id(h), clock.now().timestamp())
            h.touch()
            took = SHADOW_RUN_S if h.job.name == "data-shadow" else TURN_S
            if h.rc is None and clock.now().timestamp() - born[id(h)] >= took:
                h.finish(0)


async def test_a_no_promise_job_overdue_for_days_completes_a_run_among_the_late_run_alone_world_jobs():
    """Fails on the old rules: data-shadow started once, was stopped for the next run-alone world job, and (its last attempt now recent, no
    longer starved) waited behind the world jobs for the rest of the night without completing."""
    worlds = ["world-cluster", "world-tag", "world-news", "world-gdelt"]
    sup, clock = make([world(n, 21 + i) for i, n in enumerate(worlds)] + [shadow()], free=IDLE, now=NIGHT)
    for n in worlds:
        await _late_world(sup, n)
    await _not_done_since(sup, 68)
    await _night(sup, clock)
    runs = [h for h in sup.runner.handles if h.job.name == "data-shadow"]
    assert any(h.rc == 0 and not h.terminated for h in runs), [(h.rc, h.terminated) for h in runs]
    assert all(sup.runner.started.count(n) >= 2 for n in worlds), {n: sup.runner.started.count(n) for n in worlds}   # the world jobs still run


async def test_once_it_runs_it_is_not_stopped_for_the_next_run_alone_job():
    worlds = ["world-cluster", "world-tag"]
    sup, clock = make([world(n, 21 + i) for i, n in enumerate(worlds)] + [shadow()], free=IDLE, now=NIGHT)
    for n in worlds:
        await _late_world(sup, n)
    await _not_done_since(sup, 68)
    for _ in range(120):
        await settle(sup, clock, 60)
        for h in sup.runner.handles:
            if h.rc is None and h.job.name != "data-shadow" and not getattr(h, "_t", None):
                h._t = clock.now().timestamp()
            if h.rc is None and h.job.name != "data-shadow" and clock.now().timestamp() - h._t >= TURN_S:
                h.finish(0)
        if "data-shadow" in sup.running:
            break
    assert "data-shadow" in sup.running
    for _ in range(30):                                               # 30 minutes into its run, with the world jobs due and waiting
        sup.runner.of("data-shadow").touch()                          # it reports progress, as the real run does
        await settle(sup, clock, 60)
        assert not sup.runner.of("data-shadow").terminated and "data-shadow" in sup.running, "data-shadow was asked to step aside"


async def test_a_no_promise_job_that_ran_recently_still_gives_way_as_before():
    worlds = ["world-cluster"]
    sup, clock = make([world(n) for n in worlds] + [shadow()], free=IDLE, now=NIGHT)
    await _late_world(sup)
    await _not_done_since(sup, 1)                                     # done an hour ago: not starved, not overdue, the old rules
    plan = await sup.plan()
    assert plan.alone == "world-cluster" and "data-shadow" not in [j.name for j in plan.start]
    assert "world-cluster is late and needs the memory first" in plan.blocked["data-shadow"]


def test_overdue_counts_from_the_last_success_not_the_last_attempt():
    j = shadow()
    stopped = JobState(job=j.name, last_attempt_at=NOON - timedelta(minutes=5), last_success_at=NOON - timedelta(hours=NO_PROMISE_DUE_H + 1))
    assert Supervisor.no_promise_overdue(j, stopped, NOON)                # a run stopped 5 minutes ago does not reset it
    assert not Supervisor.no_promise_overdue(j, JobState(job=j.name, last_success_at=NOON - timedelta(hours=1)), NOON)
    assert not Supervisor.no_promise_overdue(light("x", sla=Sla("hours", 30)), stopped, NOON)       # a job with a promise: the late rules
    never = JobState(job=j.name, first_seen_at=NOON - timedelta(hours=NO_PROMISE_DUE_H + 1))
    assert Supervisor.no_promise_overdue(j, never, NOON)


async def _twenty_five_minutes(now):
    sup, clock = make([world("scores-live", 4), shadow()], free=IDLE, now=now)
    await _late_world(sup, "scores-live")
    await _not_done_since(sup, 68, now=now)
    plans = []
    for _ in range(25):
        await settle(sup, clock, 60)
        for h in sup.runner.handles:
            h.touch()                                                     # each run reports progress
        plans.append(await sup.plan())
    return sup, plans


async def test_inside_market_hours_an_overdue_job_steps_aside_for_the_live_run_alone_job_and_keeps_its_starved_place():
    """For #881 (D16 and the coordinator, 21 Dec 2026): what members see live never waits on a long job with no promise (live, 21 Dec 00:00 UTC:
    own-embed paused for scores-live). At 12:00 IST on a weekday the overdue job is paused for the run-alone job as before, and stays starved so it
    has the next turn; at night it keeps running (the 48-hour rule)."""
    day, plans = await _twenty_five_minutes(NOON)                           # Friday 12:00 IST
    assert day.runner.started[:2] == ["data-shadow", "scores-live"] and day.runner.of("data-shadow").terminated
    waiting = [p for p in plans if "data-shadow" not in day.running and "data-shadow" in p.blocked]
    assert waiting and all("data-shadow" in p.starved for p in waiting)     # it keeps its starved place while it waits
    night, _ = await _twenty_five_minutes(NIGHT)
    assert night.runner.started == ["data-shadow"] and not night.runner.of("data-shadow").terminated
