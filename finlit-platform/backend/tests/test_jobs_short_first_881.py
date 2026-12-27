"""27 Dec 2026 (for #881, the owner: "all job must run without waiting so much of time"). On the live table at 05:04 IST 56 jobs waited, most of them
jobs of 5 to 20 seconds. Long jobs (26 to 80 minutes) ran one after another with nothing beside them, and when one ended the next long job was often
started first: ingest, score-mf and portfolios ran from 02:12 to 04:04 IST while the short ones waited. And each run-alone turn began with an empty
minute. Now, when no long job runs, every due short light job gets one run before the next long job starts, for at most SHORT_ROUND_MAX_S."""
from datetime import timedelta

from finlit.jobs.due import JobState
from finlit.jobs.supervisor import ALONE_IDLE_START_S, ROUND_KEY, SHORT_JOB_S, SHORT_ROUND_MAX_S

from test_jobs_supervisor import bulk, light, make


def sup_of(jobs, free=900, runtimes=None):
    sup, clock = make(jobs, free=free)
    sup.runtimes, sup._weights_mono = dict(runtimes or {}), 1e18
    return sup, clock


async def reason(sup, name):
    return (await sup.state.load_all())[name].state_reason or ""


async def finish(sup, clock, name, seconds=10):
    clock.advance(seconds=seconds)
    sup.runner.of(name).finish(0)
    await sup.step()


async def test_the_short_jobs_run_before_the_next_long_job_and_then_it_starts():
    sup, clock = sup_of([bulk("long", 1), light("a", 50), light("b", 60)], runtimes={"a": 10.0, "b": 10.0})
    await sup.step()
    assert "long" not in sup.runner.started and {"a", "b"} == set(sup.runner.started)
    await finish(sup, clock, "a")
    await finish(sup, clock, "b")
    assert sup.runner.started[-1] == "long"


async def test_the_long_job_says_why_it_waits():
    sup, clock = sup_of([bulk("long", 1), light("a", 50, weight_mb=300), light("b", 60, weight_mb=300)], free=100, runtimes={"a": 10.0, "b": 10.0})
    await sup.step()
    assert (await reason(sup, "long")).startswith("waiting: 2 short jobs go first, one run each (a, b)")


async def test_one_run_each_a_short_job_due_again_does_not_hold_the_long_job():
    sup, clock = sup_of([bulk("long", 1), light("a", 50, interval_min=0.1)], runtimes={"a": 10.0})
    await sup.step()
    assert sup.runner.started == ["a"]
    await finish(sup, clock, "a", 30)
    assert "long" in sup.runner.started


async def test_the_round_ends_after_its_limit_whatever_still_waits():
    names = [f"s{i:02d}" for i in range(40)]
    sup, clock = sup_of([bulk("long", 1, weight_mb=300)] + [light(n, 50, weight_mb=300) for n in names], free=100, runtimes={n: 60.0 for n in names})
    t0 = clock.now()
    while "long" not in sup.runner.started and clock.now() - t0 < timedelta(hours=1):
        await sup.step()
        for n in list(sup.running):
            if n != "long" and (clock.now() - sup.running[n].started).total_seconds() >= 60:
                sup.runner.of(n).finish(0)
        clock.advance(seconds=5)
    waited = (clock.now() - t0).total_seconds()
    assert "long" in sup.runner.started and waited <= SHORT_ROUND_MAX_S + 60 + ALONE_IDLE_START_S + 30, waited
    assert len(sup.runner.started) > 3                                          # and several short jobs had their run first


async def test_after_a_long_job_the_next_round_begins():
    sup, clock = sup_of([bulk("one", 1), bulk("two", 2), light("a", 50, interval_min=1)], runtimes={"a": 10.0})
    await sup.step()
    await finish(sup, clock, "a")
    assert sup.runner.started == ["a", "one"]
    clock.advance(minutes=30)
    sup.runner.of("one").touch()
    await sup.step()                                                            # room beside it: the short job runs again as before
    for n in [x for x in sup.running if x != "one"]:
        await finish(sup, clock, n)
    clock.advance(minutes=5)
    sup.runner.of("one").finish(0)
    await sup.step()
    assert sup.runner.started[-1] == "a" and "two" not in sup.runner.started     # its next run comes before the second long job
    await finish(sup, clock, "a")
    assert sup.runner.started[-1] == "two"


async def test_an_unmeasured_or_a_slow_light_job_holds_nobody_back():
    for rt in ({}, {"a": SHORT_JOB_S + 1}):
        sup, clock = sup_of([bulk("long", 1), light("a", 50)], runtimes=rt)
        await sup.step()
        assert "long" in sup.runner.started, rt


async def test_nothing_running_is_stopped_and_a_running_long_job_keeps_its_run():
    sup, clock = sup_of([bulk("long", 1, resumable=True), light("a", 50, weight_mb=300)], free=900, runtimes={})
    await sup.step()
    assert "long" in sup.running
    if "a" in sup.running:
        sup.runner.of("a").finish(0)
    sup.runtimes, sup.resources.free_mb = {"a": 10.0}, 50
    for _ in range(30):
        clock.advance(seconds=60)
        sup.runner.of("long").touch()
        await sup.step()
    assert "long" in sup.running and not sup.runner.of("long").terminated


async def test_a_short_job_that_does_not_fit_takes_the_turn_in_its_round():
    """kpi-registry, results-reader, fpi-sectors, company-mix: lighter than the most ever free, so they only waited for that much to be free just then."""
    sup, clock = sup_of([light("small", 50, weight_mb=180)], free=60, runtimes={"small": 10.0})
    sup._idle_free = [(clock.now().timestamp() - 3600, 246)]
    for _ in range(12):
        await sup.step()
        clock.advance(seconds=5)
    assert sup.runner.started == ["small"]


async def test_the_longest_since_its_last_run_goes_first():
    sup, clock = sup_of([light("often", 1, weight_mb=300, interval_min=60), light("daily", 90, weight_mb=300, interval_min=60)], free=60, runtimes={"often": 10.0, "daily": 10.0})
    now = clock.now()
    await sup.state.ensure(sup.jobs, now)
    for n, h in (("often", 2.0), ("daily", 3.5)):                                # both due, neither starved yet
        t = now - timedelta(hours=h)
        await sup.state.save(JobState(job=n, first_seen_at=t, last_attempt_at=t, last_success_at=t, last_status="ok"))
    for _ in range(12):
        await sup.step()
        clock.advance(seconds=5)
    assert sup.runner.started[0] == "daily"


async def test_the_wait_before_a_run_alone_job_is_seconds_not_a_minute():
    sup, clock = sup_of([light("one", 1, weight_mb=300), light("two", 2, weight_mb=300)], free=60)
    while not sup.runner.started:
        await sup.step()
        clock.advance(seconds=5)
    t0 = clock.now()
    sup.runner.of(sup.runner.started[0]).finish(0)
    while len(sup.runner.started) < 2:
        await sup.step()
        clock.advance(seconds=5)
    gap = (clock.now() - t0).total_seconds()
    assert ALONE_IDLE_START_S <= gap <= ALONE_IDLE_START_S + 10, gap            # was 60 s and more


SHORTS = [f"s{i:02d}" for i in range(60)]


async def _until_long(sup, clock, seconds):
    """Run the loop until the long job starts or `seconds` have passed; each short job takes 60 s."""
    t0 = clock.now()
    while "long" not in sup.runner.started and (clock.now() - t0).total_seconds() < seconds:
        await sup.step()
        for n in list(sup.running):
            if n != "long" and (clock.now() - sup.running[n].started).total_seconds() >= 60:
                sup.runner.of(n).finish(0)
        clock.advance(seconds=5)


def _table():
    return [bulk("long", 1, weight_mb=300)] + [light(n, 50, weight_mb=300) for n in SHORTS]


async def test_a_restart_goes_on_with_the_round_and_never_opens_a_second_one():
    """C2's review (27 Dec 2026): in a replay a long job was held 1,555 s because each restart of the jobs container began a new 15-minute round."""
    for kept in (True, False):
        sup, clock = sup_of(_table(), free=100, runtimes={n: 60.0 for n in SHORTS})
        t0 = clock.now()
        await _until_long(sup, clock, 600)                                      # ten minutes into the round a deploy moves the container
        assert "long" not in sup.runner.started and sup.signals.json[ROUND_KEY]["owed"] == "long"
        ran = set(sup.runner.started[:-1])                                      # the last one was cut by the restart: it gets its run again
        if not kept:
            sup.signals.json.pop(ROUND_KEY)
        sup2, _ = sup_of(_table(), free=100, runtimes={n: 60.0 for n in SHORTS})
        sup2.signals, sup2.state, sup2.clock, sup2.runner.clock = sup.signals, sup.state, clock, clock
        await sup2.step()
        assert (ran <= sup2._short_done) is kept                                # those that had their run do not hold the long job again
        await _until_long(sup2, clock, 3600)
        held = (clock.now() - t0).total_seconds()
        assert "long" in sup2.runner.started
        assert (held <= SHORT_ROUND_MAX_S + 60 + ALONE_IDLE_START_S + 30) is kept, held


async def test_an_odd_or_old_kept_round_changes_nothing():
    for odd in ("x", {"since": "x", "owed": "long"}, {"since": 9e12, "owed": "long"}, {"since": 1.0, "owed": "gone"}, {"since": True, "owed": "long"}):
        sup, clock = sup_of([bulk("long", 1), light("a", 50)], runtimes={"a": 10.0})
        sup.signals.json[ROUND_KEY] = odd
        await sup.step()
        assert sup.runner.started == ["a"], odd                                 # a round of its own, as at a first start


async def test_a_long_job_starved_past_the_bound_is_not_held_back():
    """C2's review (27 Dec 2026): the rule of 22 Dec 2026 puts it right after the live prices and the deadline jobs."""
    for hours, first in ((39, "long"), (25, "a")):
        sup, clock = sup_of([bulk("long", 1, weight_mb=300, interval_min=1440), light("a", 50, weight_mb=300)], free=100, runtimes={"a": 10.0})
        t = clock.now() - timedelta(hours=hours)
        await sup.state.ensure(sup.jobs, clock.now())
        await sup.state.save(JobState(job="long", first_seen_at=t, last_attempt_at=t, last_success_at=t, last_status="ok"))
        for _ in range(12):
            await sup.step()
            clock.advance(seconds=5)
        assert sup.runner.started[0] == first, hours
