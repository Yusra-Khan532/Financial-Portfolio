"""22 Dec 2026 (for #899, the coordinator's decision (a) at 02:10 UTC): listing (light, a 6-hour promise) was 6.8 hours late and waited behind
finedge-capture, which until FinEdge ends counts as overdue whenever due (Job.due_by) and so took the memory and the run-alone turn first. Now a
job past a MARKET-FACING promise (kind active or session, or hours under 12) goes before a due_by job, and the due_by job does not take the memory
that job waits for; it takes its turn right after. Passed over for more than two hours in a row, the due_by job takes the next turn whatever is
late, so it is never starved. A late job with a longer promise changes nothing."""
from datetime import timedelta

from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla
from finlit.jobs.supervisor import DUE_BY_PASSED_MAX_S, Supervisor

from test_jobs_finedge_due_by import NIGHT, capture
from test_jobs_supervisor import light, make, settle


def listing(**kw):
    """listing as in registry.py: light, a 6-hour promise; as heavy as the memory it waits for here."""
    kw.setdefault("sla", Sla("hours", 6))
    return light("listing", 6, weight_mb=250, interval_min=30, owns=("quotes", "ticker"), **kw)


async def _night(listing_job, free=200):
    sup, clock = make([listing_job, capture()], free=free, now=NIGHT)
    await sup.state.save(JobState(job="listing", first_seen_at=NIGHT - timedelta(days=5), last_attempt_at=NIGHT - timedelta(hours=7),
                                  last_success_at=NIGHT - timedelta(hours=7)))           # 7 hours since its last success: past its 6-hour promise
    await sup.state.save(JobState(job="finedge-capture", first_seen_at=NIGHT - timedelta(days=10), last_attempt_at=NIGHT - timedelta(minutes=30),
                                  last_success_at=NIGHT - timedelta(minutes=30)))     # overdue whenever due (due_by)
    return sup, clock


def test_which_promises_are_market_facing():
    f = Supervisor._market_facing
    assert f(light("a", sla=Sla("hours", 6), owns=("quotes",))) and f(light("b", sla=Sla("active", 2))) and f(light("c", sla=Sla("session", 12)))
    assert not f(light("d", sla=Sla("hours", 30), owns=("x",))) and not f(light("e", sla=Sla("hours", 12), owns=("x",))) and not f(light("f", sla=Sla("none")))
    assert not f(light("world-cluster", sla=Sla("hours", 1), owns=("world_stories",)))         # the world jobs: late most of the time
    assert not f(light("offload-dispatch", sla=Sla("hours", 2)))                               # owns no dataset


def test_the_live_registry_market_facing_jobs():
    from finlit.jobs.registry import build_jobs
    names = sorted(j.name for j in build_jobs() if Supervisor._market_facing(j))
    assert names == ["calendars", "candles", "impact-stats", "lab-scanner", "listing", "market-mood", "price-sections", "results", "results-light",
                     "sectors", "technicals"]


async def test_a_late_market_facing_job_gets_the_memory_before_the_due_by_capture():
    """Fails on the old rules: the overdue capture (130 MB, fits in 200) started and took the memory listing (250 MB) waits for."""
    sup, clock = await _night(listing())
    plan = await sup.plan()
    assert "finedge-capture" not in [j.name for j in plan.start] and plan.demoted == ["finedge-capture"]
    assert plan.blocked["listing"].startswith("waiting for memory")
    assert plan.blocked["finedge-capture"].startswith("waiting: listing is late and needs the memory first")
    sup.resources.free_mb = 300                                                 # the memory frees: listing first, then the capture
    await settle(sup, clock, 60)
    assert "listing" in sup.running and "finedge-capture" not in sup.running
    sup.runner.of("listing").finish(0)
    await sup.state.save(JobState(job="listing", first_seen_at=NIGHT - timedelta(days=5), last_attempt_at=clock.now(), last_success_at=clock.now()))
    for _ in range(3):
        await settle(sup, clock, 60)
        if "finedge-capture" in sup.running:
            break
    assert "finedge-capture" in sup.running                                     # right after


async def test_the_capture_passed_over_for_two_hours_takes_the_next_turn():
    sup, clock = await _night(listing())
    plan = await sup.plan()
    assert plan.demoted == ["finedge-capture"]
    clock.advance(seconds=DUE_BY_PASSED_MAX_S - 60)
    assert (await sup.plan()).demoted == ["finedge-capture"]                   # still inside two hours
    clock.advance(seconds=120)
    plan = await sup.plan()                                                     # past two hours, listing still waiting: the capture goes first
    assert plan.demoted == [] and plan.due_by_first == ["finedge-capture"] and "finedge-capture" in [j.name for j in plan.start]
    sup.runner.started.clear()
    await settle(sup, clock, 60)
    assert "finedge-capture" in sup.running
    sup.runner.of("finedge-capture").finish(0)                                  # once it has run, the count starts again
    await sup.state.save(JobState(job="finedge-capture", first_seen_at=NIGHT - timedelta(days=10), last_attempt_at=clock.now(), last_success_at=clock.now()))
    await settle(sup, clock, 60)
    assert "finedge-capture" not in sup._due_by_passed or sup._due_by_passed["finedge-capture"] >= clock.now().timestamp() - 120


async def test_a_late_job_with_a_long_promise_changes_nothing(monkeypatch):
    """The same tick with the new rule switched off gives the same plan: a 30-hour promise is not market-facing."""
    async def plan_of():
        sup, clock = await _night(listing(sla=Sla("hours", 30)))
        await sup.state.save(JobState(job="listing", first_seen_at=NIGHT - timedelta(days=5), last_attempt_at=NIGHT - timedelta(hours=31),
                                      last_success_at=NIGHT - timedelta(hours=31)))
        p = await sup.plan()
        return p, [j.name for j in p.start], dict(p.blocked)
    now, start, blocked = await plan_of()
    monkeypatch.setattr(Supervisor, "_market_facing", staticmethod(lambda job: False))
    _, start_off, blocked_off = await plan_of()
    assert now.demoted == [] and (start, blocked) == (start_off, blocked_off)


async def test_with_no_late_job_the_capture_goes_as_before():
    sup, clock = await _night(listing())
    await sup.state.save(JobState(job="listing", first_seen_at=NIGHT - timedelta(days=5), last_attempt_at=NIGHT - timedelta(minutes=10),
                                  last_success_at=NIGHT - timedelta(minutes=10)))
    plan = await sup.plan()
    assert plan.demoted == [] and "finedge-capture" in [j.name for j in plan.start]
