"""24 Dec 2026 (for #899, the live /api/jobs/status at 02:05 UTC, 07:35 IST, before the 09:15 open): after the jobs move at 01:53 UTC nothing
ran and the gate read 0 MB free (MemAvailable flat at about 216-278 MB, the new jobs processes resident; MEM). The market chain was late:
candles (280 MB), technicals (200 MB, a session promise, deadline 06:30 IST) and price-sections (350 MB). Each was lighter than the most the
container had had free with nothing running, so it waited for its weight to be free "at that moment", which would not come for hours, and
only a late ACTIVE-hours job took the run-alone turn (#881). A late job with a market-facing promise (Supervisor._market_facing: active or
session, or a short promise on a dataset members see) and a long class (bulk or audit) now takes the run-alone turn itself, as a late active
one does: one at a time, after the settle, never beside a running long job; light jobs and the starved rule as before. Only the order and the turn change; nothing is skipped, stopped or re-weighted."""
from datetime import timedelta

from finlit.jobs.due import JobState
from finlit.jobs.registry import Job, Sla

from finlit.jobs import supervisor as S
from test_jobs_supervisor import NOON, bulk, light, make, settle

IDLE, NOW_FREE = 425, 0            # the live memoryGate.idleFreeMb before the move, and what the gate read at 02:05 UTC


def technicals():
    return bulk("technicals", 10, weight_mb=100, sla=Sla("session", 12), interval_min=24 * 60, catchup=False, max_runtime_min=75)


def world():
    """A late job whose promise is not market-facing (a world job: 1-hour promise, late most of the time on this host)."""
    return light("world-wire", 21, weight_mb=160, sla=Sla("hours", 1), interval_min=10, catchup=False, max_runtime_min=8)


async def _setup(jobs):
    sup, clock = make(jobs, free=IDLE)
    for j in jobs:
        await sup.state.save(JobState(job=j.name, first_seen_at=NOON - timedelta(days=10), last_attempt_at=NOON - timedelta(hours=25),
                                      last_success_at=NOON - timedelta(hours=25)))
    sup._idle_free = [((NOON - timedelta(hours=1)).timestamp(), IDLE)]         # the most the container has had free with nothing running
    sup.resources.free_mb = NOW_FREE
    return sup, clock


async def test_a_late_session_job_takes_the_run_alone_turn_on_an_empty_but_full_host():
    """Fails on the old rules: technicals waited for 200 MB to be free at that moment."""
    sup, clock = await _setup([technicals()])
    plan = await sup.plan()
    assert "technicals" in plan.late_due and "technicals" not in plan.starved          # late, but 25 h is not yet starved (24 h + 3)
    assert plan.alone == "technicals", plan.blocked


async def test_it_starts_after_one_settle_while_the_memory_stays_full():
    sup, clock = await _setup([technicals()])
    started = []
    for _ in range(15):
        sup.resources.free_mb = NOW_FREE
        await settle(sup, clock, 60)
        started = [h.job.name for h in sup.runner.handles]
        if started:
            break
    assert started == ["technicals"]


async def test_a_late_job_whose_promise_is_not_market_facing_keeps_the_old_wait():
    sup, clock = await _setup([world()])
    plan = await sup.plan()
    assert "world-wire" in plan.late_due and plan.alone is None
    assert plan.blocked["world-wire"].startswith("waiting for memory: 0 MB free")


async def test_the_market_job_goes_before_the_world_job():
    sup, clock = await _setup([technicals(), world()])
    plan = await sup.plan()
    assert plan.alone == "technicals" and [j.name for j in plan.start] == []        # the market job holds the turn; the world job waits for it
    assert plan.blocked["world-wire"].startswith("waiting: technicals needs the memory to itself")


def candles():
    return bulk("candles", 9, weight_mb=150, sla=Sla("session", 12), interval_min=24 * 60, catchup=False, max_runtime_min=160)


async def test_it_waits_one_tick_at_least_and_starts_within_the_settle():
    sup, clock = await _setup([technicals()])
    await settle(sup, clock, 0)
    assert sup.runner.handles == []                                               # not on the first look
    waited = 0
    while not sup.runner.handles and waited <= S.ALONE_SETTLE_S:
        sup.resources.free_mb = NOW_FREE
        await settle(sup, clock, 30)
        waited += 30
    assert [h.job.name for h in sup.runner.handles] == ["technicals"] and waited <= S.ALONE_SETTLE_S


async def test_one_at_a_time_two_late_market_jobs_take_the_turn_in_turn():
    sup, clock = await _setup([candles(), technicals()])
    for _ in range(25):
        sup.resources.free_mb = NOW_FREE
        await settle(sup, clock, 30)
    assert len(sup.runner.handles) == 1                                           # one runs, the other waits for it
    plan = await sup.plan()
    other = ({"candles", "technicals"} - {sup.runner.handles[0].job.name}).pop()
    assert other in plan.blocked and other not in [j.name for j in plan.start]


async def test_refused_never_beside_a_running_long_job():
    checker = Job("checker", ("checker",), cls="audit", priority=60, weight_mb=100, interval_min=10, catchup=True, max_runtime_min=60)
    sup, clock = make([checker, technicals()], free=900)
    await sup.state.save(JobState(job="technicals", first_seen_at=NOON - timedelta(days=10), last_attempt_at=NOON - timedelta(hours=1),
                                  last_success_at=NOON - timedelta(hours=1)))          # not due yet
    sup._idle_free = [((NOON - timedelta(hours=1)).timestamp(), IDLE)]
    await settle(sup, clock, 0)
    assert [h.job.name for h in sup.runner.handles] == ["checker"]                # a long job is running
    await sup.state.save(JobState(job="technicals", first_seen_at=NOON - timedelta(days=10), last_attempt_at=NOON - timedelta(hours=25),
                                  last_success_at=NOON - timedelta(hours=25)))         # now late, and the host full
    for _ in range(25):
        sup.resources.free_mb = NOW_FREE
        await settle(sup, clock, 30)
    assert [h.job.name for h in sup.runner.handles] == ["checker"]                # never beside it
    plan = await sup.plan()
    assert plan.alone == "technicals" and "checker first finish" in plan.blocked["technicals"]


async def test_a_late_light_market_job_keeps_its_old_wait():
    listing = light("listing", 3, weight_mb=100, sla=Sla("hours", 6), owns=("quotes",), interval_min=24 * 60, catchup=False, max_runtime_min=15)
    sup, clock = await _setup([listing])
    plan = await sup.plan()
    assert "listing" in plan.late_due and plan.alone is None and plan.blocked["listing"].startswith("waiting for memory: 0 MB free")


async def test_after_a_run_alone_job_the_late_market_job_goes_before_a_starved_one():
    """The live order of 24 Dec 02:21 UTC: basket-changes (starved 28.6 h, a probe job) would have taken the next turn before technicals."""
    basket = light("basket-changes", 45, weight_mb=400, sla=Sla("hours", 30), probe="w", min_gap_min=5, catchup=False, max_runtime_min=15)
    sup, clock = await _setup([technicals(), basket])
    await sup.state.save(JobState(job="basket-changes", first_seen_at=NOON - timedelta(days=10), last_attempt_at=NOON - timedelta(hours=28.6),
                                  last_success_at=NOON - timedelta(hours=28.6)))
    sup.probes["w"] = _yes
    for n in ("technicals", "basket-changes"):
        sup._due_since[n] = (NOON - timedelta(hours=2)).timestamp()
    plan = await sup.plan()
    assert "basket-changes" in plan.starved and plan.alone == "technicals", plan.blocked
    assert "technicals needs the memory to itself" in plan.blocked["basket-changes"]


async def test_once_no_market_job_is_late_the_starved_jobs_keep_their_old_order():
    """The #2155 bound: with technicals on time, the starved jobs take the turn as before, the longest wait first."""
    basket = light("basket-changes", 45, weight_mb=400, sla=Sla("hours", 30), probe="w", min_gap_min=5, catchup=False, max_runtime_min=15)
    loop = light("learning-loop", 63, weight_mb=200, sla=Sla("hours", 30), interval_min=24 * 60, catchup=False, max_runtime_min=10)
    sup, clock = await _setup([technicals(), basket, loop])
    await sup.state.save(JobState(job="technicals", first_seen_at=NOON - timedelta(days=10), last_attempt_at=NOON - timedelta(hours=2),
                                  last_success_at=NOON - timedelta(hours=2)))                     # on time: not late, not due
    await sup.state.save(JobState(job="basket-changes", first_seen_at=NOON - timedelta(days=10), last_attempt_at=NOON - timedelta(hours=28.6),
                                  last_success_at=NOON - timedelta(hours=28.6)))
    await sup.state.save(JobState(job="learning-loop", first_seen_at=NOON - timedelta(days=10), last_attempt_at=NOON - timedelta(hours=30),
                                  last_success_at=NOON - timedelta(hours=30)))
    sup.probes["w"] = _yes
    for n in ("basket-changes", "learning-loop"):
        sup._due_since[n] = (NOON - timedelta(hours=2)).timestamp()
    plan = await sup.plan()
    assert "technicals" not in plan.late_due and plan.starved[:2] == ["learning-loop", "basket-changes"]
    assert plan.alone == "learning-loop", plan.blocked                            # the longest wait first, as before


async def _yes():
    return True
