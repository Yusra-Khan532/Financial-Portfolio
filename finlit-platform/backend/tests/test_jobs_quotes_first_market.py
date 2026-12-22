"""For #881 (21 Dec 2026, the coordinator, from the live /api/jobs/status): quotes (live prices: every minute with a visitor, every 15 minutes
for member alerts) did not run from the 09:15 open until past 10:50 IST. At 190 MB it is heavier than the container had free with no job
running (168 MB), so it runs alone, and every starved job (own-embed, the world jobs, ath, scores-live) took the run-alone turn before it, one
after another. Inside market hours a live-price job past its slower interval goes first, before the claim and the starved jobs; once it has
run, the old order applies again, so the other jobs keep their turns between its runs. Outside market hours nothing changes."""
from datetime import timedelta

from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla
from finlit.jobs.supervisor import Supervisor

from test_jobs_fair_turn import TURN_S, world
from test_jobs_supervisor import NOON, bulk, light, make, settle

IDLE = 168          # the live memoryGate.idleFreeMb at 05:16 UTC on 21 Dec
NIGHT = NOON + timedelta(hours=12)    # 00:00 IST, outside market hours


def quotes(**kw):
    """quotes as in registry.py (no visitor gate here, so its 1-minute rhythm applies), at its live weight of 190 MB."""
    kw.setdefault("weight_mb", 190)
    return light("quotes", 4, interval_min=1, interval_idle_min=15, interval_market=True, catchup=False, max_runtime_min=10, **kw)


def own_embed(**kw):
    """own-embed as in registry.py: bulk, no promise, resumable, never succeeded (so starved), 350 MB."""
    return bulk("own-embed", 62, weight_mb=350, sla=Sla("none"), resumable=True, max_runtime_min=50, **kw)


async def _states(sup, quotes_ok_min_ago, now=NOON):
    """quotes last succeeded `quotes_ok_min_ago` minutes ago; the others never ran and were first seen two days ago (starved)."""
    for n in sup.jobs:
        if n == "quotes":
            at = now - timedelta(minutes=quotes_ok_min_ago)
            await sup.state.save(JobState(job=n, first_seen_at=now - timedelta(days=5), last_attempt_at=at, last_success_at=at))
        else:
            await sup.state.save(JobState(job=n, first_seen_at=now - timedelta(days=2)))


def test_a_live_price_job_is_stale_only_inside_market_hours_and_past_its_slower_interval():
    q = quotes()
    old = JobState(job="quotes", last_success_at=NOON - timedelta(hours=8))
    assert Supervisor.market_stale_min(q, old, NOON) == 8 * 60
    assert Supervisor.market_stale_min(q, JobState(job="quotes", last_success_at=NOON - timedelta(minutes=10)), NOON) is None   # inside 15 min
    assert Supervisor.market_stale_min(q, JobState(job="quotes"), NOON) == float("inf")                                       # never succeeded
    assert Supervisor.market_stale_min(q, old, NIGHT) is None                                                                  # market closed
    assert Supervisor.market_stale_min(light("lab-flow", interval_min=3, interval_market=True), old, NOON) is None             # no slower rhythm
    assert Supervisor.market_stale_min(world(), old, NOON) is None


async def test_in_market_hours_stale_quotes_take_the_run_alone_turn_before_the_starved_jobs():
    """Fails on the old rules: the starved world job (never ran, seen two days ago) took the run-alone turn and quotes waited behind it."""
    sup, clock = make([world("world-cluster", 21), quotes()], free=IDLE)
    await _states(sup, quotes_ok_min_ago=8 * 60)
    plan = await sup.plan()
    assert "world-cluster" in plan.starved
    assert plan.alone == "quotes", plan.blocked
    assert "quotes needs the memory to itself" in plan.blocked["world-cluster"]


async def test_quotes_that_ran_recently_keep_the_old_order():
    sup, clock = make([world("world-cluster", 21), quotes()], free=IDLE)
    await _states(sup, quotes_ok_min_ago=5)
    plan = await sup.plan()
    assert plan.alone == "world-cluster"
    assert "world-cluster needs the memory to itself" in plan.blocked["quotes"]


async def test_a_running_job_with_no_promise_steps_aside_for_stale_quotes():
    sup, clock = make([own_embed(), quotes()], free=IDLE)
    await _states(sup, quotes_ok_min_ago=5)
    for _ in range(3):
        await settle(sup, clock, 60)
        if "own-embed" in sup.running:
            break
    assert "own-embed" in sup.running and "quotes" not in sup.running
    clock.advance(minutes=15)                         # quotes is now 20+ minutes old in market hours
    for _ in range(3):
        sup.runner.of("own-embed").touch()
        await settle(sup, clock, 60)
    assert sup.runner.of("own-embed").terminated, "own-embed was not asked to step aside for quotes"


def starved(name, prio):
    """A job that never ran since it merged (seen two days ago, so starved), no promise, too big to share the container: as own-embed, doc-kpis,
    learning-loop, learn-tell-me and connection-map on the live table."""
    return light(name, prio, weight_mb=300, sla=Sla("none"), interval_min=24 * 60, max_runtime_min=15)


async def _morning(minutes=150):
    names = ["doc-kpis", "learning-loop", "learn-tell-me", "connection-map", "own-vectors", "world-gdelt"]
    sup, clock = make([starved(n, 40 + i) for i, n in enumerate(names)] + [quotes()], free=IDLE)
    await _states(sup, quotes_ok_min_ago=8 * 60)    # the open: quotes last ran yesterday
    born, starts = {}, []
    for minute in range(minutes):
        used = sum(h.job.weight_mb for h in sup.runner.handles if h.rc is None)
        sup.resources.free_mb = max(0, IDLE - used)
        await settle(sup, clock, 60)
        for h in sup.runner.handles:
            if id(h) not in born:
                born[id(h)] = clock.now().timestamp()
                starts.append((minute, h.job.name))
            h.touch()
            took = 5 * 60 if h.job.name == "quotes" else TURN_S
            if h.rc is None and not h.terminated and clock.now().timestamp() - born[id(h)] >= took:
                h.finish(0)
    return names, starts


async def test_through_a_market_morning_quotes_run_every_turn_or_so_and_the_starved_jobs_still_run():
    """Fails on the old rules: six starved run-alone jobs took turn after turn from the open and quotes waited behind all of them."""
    names, starts = await _morning()
    q = [m for m, n in starts if n == "quotes"]
    assert q and q[0] <= 15, starts
    assert all(b - a <= 40 for a, b in zip(q, q[1:])), q                              # a refresh at least every 40 minutes
    assert sum(1 for _, n in starts if n in names) >= 3, starts                         # the starved jobs still get their turns between
