"""29 Dec 2026 (#881): the funds' NAVs of 28 Dec were missing on every fund page the next morning. mf had been due since 23:00 IST and did not start in nine
hours of open window; after 08:00 neither its windows nor its promise brought it back before 11:21. facts, past its promise at 07:29, held the run-alone claim
when ingest ended at 07:37, lost it to the short round, and ingest-day (no promise) ran next. Replayed here with those jobs and times."""
from datetime import timedelta

import pytest

from finlit.jobs.due import JobState, evaluate, night_owed_since
from finlit.jobs.registry import Job, Sla, WindowRun, build_jobs

from jobs_fakes import ist
from test_jobs_supervisor import bulk, light, make

JOBS = {j.name: j for j in build_jobs({"FUND_LOADS_ENABLED": "1"})}
MF_BEFORE, FACTS_BEFORE = ist(2026, 12, 28, 7, 21), ist(2026, 12, 28, 1, 29)      # their last successes on the live table


def put(sup, name, success, attempt=None, **kw):
    sup.state.states[name] = JobState(job=name, first_seen_at=success - timedelta(days=9), last_success_at=success, last_attempt_at=attempt or success, last_status="ok", **kw)


def world(now, jobs, free=197, runtimes=None):
    sup, clock = make(jobs, now=now, free=free)
    sup.runtimes, sup._weights_mono = dict(runtimes or {}), 1e18
    sup._idle_free, sup._last_busy = [(now.timestamp() - 3000, free), (now.timestamp() - 10, free)], now.timestamp()
    return sup, clock


async def play(sup, clock, minutes, took):
    """Run the loop; each job ends after its seconds in `took` (30 when not named)."""
    end = clock.now() + timedelta(minutes=minutes)
    while clock.now() < end:
        await sup.step()
        for n, r in list(sup.running.items()):
            sup.runner.of(n).touch()
            if (clock.now() - r.started).total_seconds() >= took.get(n, 30):
                sup.runner.of(n).finish(0)
        clock.advance(seconds=5)
    return sup.runner.started


async def test_the_nights_first_run_of_mf_goes_before_the_whole_queue():
    now = ist(2026, 12, 28, 23, 0)
    names = [light(f"w{i:02d}", 21, weight_mb=200, interval_min=30, sla=Sla("hours", 1)) for i in range(30)]
    sup, clock = world(now, [JOBS["mf"], JOBS["facts"], *names], runtimes={j.name: 60.0 for j in names})
    put(sup, "mf", MF_BEFORE)
    put(sup, "facts", FACTS_BEFORE)
    for j in names:
        put(sup, j.name, now - timedelta(hours=9))
    started = await play(sup, clock, 5, {"mf": 63, "facts": 120})
    assert started[:2] == ["mf", "facts"], started[:5]
    st = (await sup.state.load_all())["mf"]
    assert night_owed_since(JOBS["mf"], st, clock.now()) is None, "one success, and it takes its place in the queue as before"


async def test_a_night_without_navs_is_made_up_by_day_with_visitors_on_the_site():
    now = ist(2026, 12, 29, 8, 41)
    sup, clock = world(now, [JOBS["mf"], light("w", 21, weight_mb=200, interval_min=30, sla=Sla("hours", 1))])
    sup.signals.visitor = True
    put(sup, "mf", MF_BEFORE)
    put(sup, "w", now - timedelta(hours=9))
    assert (await play(sup, clock, 2, {"mf": 63}))[0] == "mf"


async def test_the_live_prices_still_go_before_mf():
    now = ist(2026, 12, 29, 10, 0)
    sup, clock = world(now, [JOBS["mf"], JOBS["quotes"]])
    sup.signals.visitor = True
    put(sup, "mf", MF_BEFORE)
    put(sup, "quotes", now - timedelta(minutes=20))
    assert (await play(sup, clock, 4, {"mf": 63, "quotes": 120}))[:2] == ["quotes", "mf"]


@pytest.mark.parametrize("live", ["quotes", "listing"])
async def test_in_market_hours_mf_neither_starts_nor_claims_while_a_live_price_job_is_due(live):
    """The coordinator's condition, 29 Dec 2026: here the prices wait for their memory, mf would fit at once, and it does not start."""
    now = ist(2026, 12, 29, 10, 0)
    import dataclasses
    small = dataclasses.replace(JOBS["mf"], weight_mb=50)
    big = dataclasses.replace(JOBS[live], weight_mb=190)
    sup, clock = world(now, [small, big, light("other", 30, weight_mb=60, interval_min=1)], free=300)
    sup.signals.visitor = True
    put(sup, "mf", MF_BEFORE)
    put(sup, live, now - timedelta(minutes=90))
    put(sup, "other", now - timedelta(minutes=5))
    sup.resources.free_mb = 100
    for _ in range(3):
        await sup.step()
        clock.advance(seconds=5)
    assert "mf" not in sup.runner.started and sup._alone_claim != "mf"
    assert "live prices go first" in (await sup.state.load_all())["mf"].state_reason
    sup.resources.free_mb = 300
    started = await play(sup, clock, 5, {"mf": 63, live: 40, "other": 5})
    assert started.index(live) < started.index("mf")


async def test_the_kept_claim_is_dropped_while_the_live_prices_are_due_in_market_hours():
    for hour, kept in ((7, "late"), (10, None)):
        now = ist(2026, 12, 29, hour, 0)
        late = light("late", 50, weight_mb=200, interval_min=60, sla=Sla("hours", 1))
        sup, clock = world(now, [late, JOBS["quotes"], light("run", 60, interval_min=60)])
        sup.signals.visitor = True
        put(sup, "late", now - timedelta(hours=20))
        put(sup, "quotes", now - timedelta(minutes=2 if hour == 10 else 1))     # in market hours due, and too young for #2598's own rule
        put(sup, "run", now - timedelta(hours=3))
        sup.resources.free_mb = 100                 # nothing heavy fits: the claim is only kept or dropped here
        sup._alone_claim = sup._late_claim = "late"
        plan = await sup.plan()
        assert (plan.price_due == ["quotes"]) == (hour == 10)
        assert sup._late_claim == kept, hour


@pytest.mark.parametrize("now,success,owed", [
    (ist(2026, 12, 28, 22, 59), ist(2026, 12, 28, 7, 21), False),         # the evening before: last night's run was there
    (ist(2026, 12, 28, 23, 0), ist(2026, 12, 28, 21, 12), True),          # the evening run is no run of the night
    (ist(2026, 12, 29, 6, 0), ist(2026, 12, 28, 23, 2), False),
    (ist(2026, 12, 29, 14, 0), ist(2026, 12, 28, 21, 12), True),          # the day after a missed night
])
def test_when_the_night_is_owed(now, success, owed):
    st = JobState(job="mf", last_success_at=success)
    assert (night_owed_since(JOBS["mf"], st, now) is not None) is owed
    assert night_owed_since(JOBS["quotes"], JobState(job="quotes", last_success_at=success), now) is None
    evening = JobState(job="facts", last_success_at=ist(2026, 12, 28, 21, 12))
    assert night_owed_since(JOBS["facts"], evening, now) is None, "facts of the same evening are the night's facts"


def test_only_mf_and_facts_have_it_and_a_failed_run_still_waits_for_its_retry():
    assert [j.name for j in JOBS.values() if j.first_in_shift] == ["mf", "facts"]
    from finlit.jobs.due import Ctx
    from jobs_fakes import config
    now = ist(2026, 12, 29, 9, 0)
    st = JobState(job="mf", last_success_at=MF_BEFORE, last_attempt_at=now - timedelta(minutes=5), last_status="failed", consecutive_failures=1, retry_at=now + timedelta(minutes=25))
    v = evaluate(JOBS["mf"], st, Ctx(now=now, visitor_active=True, env={"FUND_LOADS_ENABLED": "1"}, config=config()))
    assert not v.due and v.state == "waiting"


async def test_a_job_past_its_promise_keeps_its_claim_through_the_short_round():
    """07:37 IST: ingest has just ended; facts is 8 minutes past its promise and holds the claim; three short jobs starve; ingest-day waits 48 hours."""
    now = ist(2026, 12, 29, 7, 37)
    facts = Job("facts", ("facts",), cls="light", priority=24, max_runtime_min=20, weight_mb=200, windows=(WindowRun("MORNING", 14),), sla=Sla("hours", 30))
    short = [light(n, 40, weight_mb=180, interval_min=5) for n in ("doc-index", "deals", "whatsapp-send")]
    day = bulk("ingest-day", 85, weight_mb=200, max_runtime_min=55, sla=Sla("none"), resumable=True, interval_min=60)
    long = bulk("ingest", 20, weight_mb=200, windows=(WindowRun("MORNING", 20),))
    sup, clock = world(now - timedelta(minutes=2), [facts, *short, day, long], runtimes={**{j.name: 20.0 for j in short}, "facts": 132.0})
    put(sup, "facts", FACTS_BEFORE)
    for j in short:
        put(sup, j.name, now - timedelta(hours=9))
    put(sup, "ingest-day", now - timedelta(hours=48))
    put(sup, "ingest", now - timedelta(minutes=5))
    sup._alone_claim = "facts"
    if hasattr(sup, "_late_claim"):
        sup._late_claim = "facts"
    started = await play(sup, clock, 12, {"facts": 120, "ingest-day": 3000, "doc-index": 16, "deals": 26, "whatsapp-send": 5})
    assert set(started[:3]) == {"doc-index", "deals", "whatsapp-send"}, "the round of seconds keeps its place"
    assert started.index("facts") < started.index("ingest-day"), started


async def test_mf_still_steps_back_for_a_reader_that_can_start_now():
    """FinLit AI's point 2: only while the job it waits for cannot start. The returns job fits at once here, so the old order holds."""
    now = ist(2026, 12, 28, 23, 0)
    for free, first in ((300, "mf-returns"), (90, "mf")):         # 120 MB: it fits, or it waits for memory inside its promise
        sup, clock = world(now, [JOBS["mf"], JOBS["mf-returns"]], free=max(free, 197))
        sup.resources.free_mb = free
        put(sup, "mf", MF_BEFORE)
        put(sup, "mf-returns", MF_BEFORE - timedelta(hours=1))
        assert (await play(sup, clock, 12, {"mf": 63, "mf-returns": 200}))[0] == first, free


async def test_only_mf_is_made_up_by_day():
    from finlit.jobs.due import Ctx
    from jobs_fakes import config
    ctx = Ctx(now=ist(2026, 12, 29, 12, 0), visitor_active=True, env={"FUND_LOADS_ENABLED": "1"}, config=config())
    late = ist(2026, 12, 28, 7, 40)
    assert evaluate(JOBS["mf"], JobState(job="mf", last_success_at=late, last_attempt_at=late, last_status="ok"), ctx).due
    assert not evaluate(JOBS["facts"], JobState(job="facts", last_success_at=late, last_attempt_at=late, last_status="ok"), ctx).due


async def test_a_kept_claim_never_passes_a_job_with_a_promise():
    """FinLit AI's point 4: the kept claim goes before a job WITHOUT a promise only."""
    now = ist(2026, 12, 29, 7, 37)
    for sla, first in ((Sla("none"), "late"), (Sla("hours", 1), "other")):
        late = light("late", 50, weight_mb=200, interval_min=60, sla=Sla("hours", 1))
        other = light("other", 60, weight_mb=200, interval_min=60, sla=sla)
        sup, clock = world(now, [late, other], runtimes={"late": 600.0, "other": 600.0})
        put(sup, "late", now - timedelta(hours=3))
        put(sup, "other", now - timedelta(hours=5.5))
        sup._late_claim, sup._alone_claim = "late", "other"
        assert (await play(sup, clock, 2, {}))[0] == first, sla
