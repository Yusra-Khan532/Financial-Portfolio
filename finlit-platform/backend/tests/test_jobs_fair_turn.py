"""20 Dec 2026 (the coordinator, from the live /api/jobs/status at 17:41 IST): on the 2 GB host nearly every job runs alone, and the world jobs,
always past their promise, took every run-alone turn; own-embed, doc-kpis, learning-loop, learn-tell-me and connection-map had never been
attempted since they merged. A fair turn: a due job that has waited longer than its own rhythm plus STARVE_GRACE_H (since its last attempt, or
since it was first seen when it never ran) goes before the late jobs, the longest wait first. Only the order changes: nothing is skipped,
weakened or re-weighted, and the world jobs still run (just not every turn)."""
from datetime import timedelta

from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla
from finlit.jobs.supervisor import STARVE_GRACE_H, Supervisor

from test_jobs_supervisor import NOON, bulk, light, make, settle

FREE = 150          # the live container's idle free memory (memoryGate.idleFreeMb 152)
TURN_S = 600        # a run-alone turn on the live host: the run and the memory settle around it (about 10 minutes)


def world(name="world-cluster", prio=26, **kw):
    """A world job as on the live table: light, every 10 minutes, a 1-hour promise, too big to share the container."""
    kw.setdefault("weight_mb", 450)
    return light(name, prio, interval_min=10, sla=Sla("hours", 1), catchup=False, **kw)


async def _late_world(sup, name="world-cluster", hours=2.0):
    """The world job last ran `hours` ago: past its 1-hour promise, so it is a late light job."""
    at = NOON - timedelta(hours=hours)
    await sup.state.save(JobState(job=name, first_seen_at=NOON - timedelta(days=5), last_attempt_at=at, last_success_at=at))


def test_a_jobs_rhythm_and_when_it_counts_as_starved():
    assert Supervisor.period_min(world()) == 10 and Supervisor.period_min(light("daily", sla=Sla("hours", 30))) == 24 * 60
    assert Supervisor.period_min(light("quotes", interval_min=5, interval_idle_min=15)) == 15        # the slower of its two rhythms
    assert Supervisor.period_min(light("probe", probe="x", min_gap_min=55)) == 55
    never = JobState(job="new", first_seen_at=NOON - timedelta(days=2))
    assert Supervisor.starved_h(light("new"), never, NOON) == 48.0                                   # never ran, seen 2 days ago
    assert Supervisor.starved_h(light("new"), JobState(job="new", first_seen_at=NOON - timedelta(hours=2)), NOON) is None   # just added
    w = world()
    assert Supervisor.starved_h(w, JobState(job=w.name, last_attempt_at=NOON - timedelta(hours=2)), NOON) is None         # late, not starved
    limit = 10 / 60 + STARVE_GRACE_H
    assert Supervisor.starved_h(w, JobState(job=w.name, last_attempt_at=NOON - timedelta(hours=limit + 0.1)), NOON) is not None
    assert Supervisor.starved_h(light("d"), JobState(job="d", last_attempt_at=NOON - timedelta(hours=26)), NOON) is None  # a daily job: 27 h
    assert Supervisor.starved_h(light("d"), JobState(job="d", last_attempt_at=NOON - timedelta(hours=28)), NOON) == 28.0
    assert Supervisor.starved_h(light("x"), None, NOON) is None


async def test_a_job_that_never_ran_takes_the_run_alone_turn_from_the_late_world_job():
    """Fails on the old order: there the late world job took the turn every time, and the new job waited for ever."""
    sup, clock = make([world(), light("learning-loop", 63, weight_mb=200, sla=Sla("hours", 30))], free=FREE)
    await _late_world(sup)
    await sup.state.save(JobState(job="learning-loop", first_seen_at=NOON - timedelta(days=2)))
    plan = await sup.plan()
    assert plan.alone == "learning-loop" and plan.starved == ["learning-loop"]
    assert "learning-loop needs the memory to itself" in plan.blocked["world-cluster"]                # the world job waits its turn, nothing more


async def test_the_world_jobs_still_run_and_a_job_just_added_waits_its_normal_turn():
    sup, clock = make([world(), light("learning-loop", 63, weight_mb=200, sla=Sla("hours", 30))], free=FREE)
    await _late_world(sup)
    await sup.state.save(JobState(job="learning-loop", first_seen_at=NOON - timedelta(hours=1)))        # added an hour ago: not starved
    plan = await sup.plan()
    assert plan.alone == "world-cluster" and plan.starved == []                                       # the order as before
    # once the starved job has had its turn it is no longer starved, and the late world job takes the next one
    sup2, _ = make([world(), light("learning-loop", 63, weight_mb=200, sla=Sla("hours", 30))], free=FREE)
    await _late_world(sup2)
    await sup2.state.save(JobState(job="learning-loop", first_seen_at=NOON - timedelta(days=2), last_attempt_at=NOON - timedelta(minutes=30),
                                   last_success_at=NOON - timedelta(minutes=30)))
    plan = await sup2.plan()
    assert plan.starved == [] and plan.alone in (None, "world-cluster")


async def test_the_longest_wait_goes_first_and_the_job_counting_down_keeps_its_turn():
    jobs = [world(), light("doc-kpis", 62, weight_mb=200, interval_min=60, sla=Sla("hours", 24)), light("connection-map", 75, weight_mb=250, sla=Sla("hours", 30)),
            bulk("own-embed", 62, weight_mb=350)]
    sup, clock = make(jobs, free=FREE)
    await _late_world(sup)
    await sup.state.save(JobState(job="doc-kpis", first_seen_at=NOON - timedelta(days=5), last_attempt_at=NOON - timedelta(hours=30)))
    await sup.state.save(JobState(job="connection-map", first_seen_at=NOON - timedelta(days=2)))
    await sup.state.save(JobState(job="own-embed", first_seen_at=NOON - timedelta(days=2, hours=6)))
    plan = await sup.plan()
    assert plan.starved == ["own-embed", "connection-map", "doc-kpis"]                                 # 54 h, 48 h, 30 h: longest first
    assert plan.alone == "own-embed"
    first = plan.alone
    # its wait has begun: the next decision keeps it, even if another starved job has waited longer (no flip-flop)
    await settle(sup, clock, 61)
    assert first in sup.runner.started or (await sup.plan()).alone == first     # kept until it starts (22 Dec 2026 (#899, tests/test_jobs_idle_start_899.py): with nothing of ours running for ALONE_IDLE_START_S the run-alone job starts)


async def test_nothing_is_skipped_every_starved_job_and_the_world_job_run_in_turn():
    """A few hours of the starved host with eight late world jobs (as live): every due job runs, and every world job too. Fails on the old order."""
    worlds = ["world-cluster", "world-tag", "world-classify", "world-news", "world-wire", "world-sources", "world-alerts", "world-screen"]
    jobs = [world(n, 21 + i) for i, n in enumerate(worlds)] + [
        light("doc-kpis", 62, weight_mb=200, interval_min=60, sla=Sla("hours", 24)), light("learning-loop", 63, weight_mb=200, sla=Sla("hours", 30)),
        light("learn-tell-me", 56, weight_mb=150 + 10, sla=Sla("hours", 30))]
    sup, clock = make(jobs, free=FREE)
    for n in worlds:
        await _late_world(sup, n)
    for n in ("doc-kpis", "learning-loop", "learn-tell-me"):
        await sup.state.save(JobState(job=n, first_seen_at=NOON - timedelta(days=2)))
    born = {}
    for _ in range(720):                                                     # 720 decisions, a minute apart (12 hours: a night)
        await settle(sup, clock, 60)
        for h in sup.runner.handles:                                         # each run-alone turn takes TURN_S, then ends well
            born.setdefault(id(h), clock.now().timestamp())
            if h.rc is None and clock.now().timestamp() - born[id(h)] >= TURN_S:
                h.finish(0)
    started = sup.runner.started
    for n in ("doc-kpis", "learning-loop", "learn-tell-me"):
        assert n in started, f"{n} never ran: {started}"
    assert all(started.count(n) >= 2 for n in worlds), {n: started.count(n) for n in worlds}   # the world jobs still run, just not every turn


async def test_a_raised_light_job_keeps_the_first_turn_over_a_starved_job_while_its_raise_lasts():
    """The C2 session's guard (#1877, task #773): filing-feed-check's raise (priority 20 until 21 Dec 2026) must not lose its turn to a starved job."""
    feed = light("filing-feed-check", 57, weight_mb=200, sla=Sla("none"), raised=(20, (NOON + timedelta(days=1)).isoformat()))
    sup, clock = make([world(), feed, bulk("own-embed", 62, weight_mb=350)], free=FREE)
    await _late_world(sup)
    await sup.state.save(JobState(job="own-embed", first_seen_at=NOON - timedelta(days=3)))
    await sup.state.save(JobState(job="filing-feed-check", first_seen_at=NOON - timedelta(hours=1)))
    plan = await sup.plan()
    assert plan.starved[0] == "filing-feed-check" and plan.alone == "filing-feed-check"
    sup2, _ = make([world(), light("filing-feed-check", 57, weight_mb=200, sla=Sla("none"), raised=(20, (NOON - timedelta(hours=1)).isoformat())),
                    bulk("own-embed", 62, weight_mb=350)], free=FREE)
    await _late_world(sup2)
    await sup2.state.save(JobState(job="own-embed", first_seen_at=NOON - timedelta(days=3)))
    await sup2.state.save(JobState(job="filing-feed-check", first_seen_at=NOON - timedelta(hours=1)))
    assert (await sup2.plan()).starved == ["own-embed"]                         # the raise has ended: back to the normal order
