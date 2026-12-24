"""24 Dec 2026 (task #16 for #899, C2 from the host samples of 11:19-12:05 UTC): the website's health misses while ingest ran came from a steady
overcommit, not a burst. Every 5 to 11 minutes the kernel moved 100-240 MB of the website to swap, MemAvailable then read 410-630 MB, and the gate
started a light job into that room within seconds (filing-feed-check 11:49:25 after the 11:49:11 swap-out, results-light 11:59:50 after 11:59:40).
The rule: after a swap-out (SWAP_SETTLE_PAGES_S pages a second over the last minute, or memory pressure "full" at SWAP_SETTLE_FULL) no NEW job
starts for SWAP_SETTLE_S. Running jobs are never stopped; nothing is skipped (a job waits for the settle at most SWAP_SETTLE_MAX_WAIT_S in all); a
reading that cannot be taken changes nothing."""
from datetime import timedelta

import pytest

from finlit.jobs import resources as R
from finlit.jobs import supervisor as S
from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla
from test_jobs_supervisor import bulk, light, make

pytestmark = pytest.mark.asyncio


class Swap:
    """The server's swap counters as the supervisor reads them: pages swapped out since boot and memory pressure full avg10."""

    def __init__(self, out=1_000_000, full=0.0):
        self.out, self.full = out, full

    def __call__(self):
        return self.out, self.full


def _setup(jobs, swap=None, **kw):
    sup, clock = make(jobs, **kw)
    sw = swap or Swap()
    sup.resources.swap_reading = sw
    return sup, clock, sw


async def _tick(sup, clock, sw, seconds, pages_s=0.0, full=None):
    """Move the clock on and the counters with it (pages_s pages a second over the span), then plan once."""
    clock.advance(seconds=seconds)
    sw.out += int(pages_s * seconds)
    if full is not None:
        sw.full = full
    return await sup.plan()


def started(plan):
    return [j.name for j in plan.start]


async def test_calm_server_starts_as_before():
    sup, clock, sw = _setup([light("filing-feed-check")])
    await sup.plan()
    plan = await _tick(sup, clock, sw, 30, pages_s=100)
    assert "filing-feed-check" in started(plan)
    assert plan.swap_settle is None


async def test_after_a_swap_out_no_new_job_starts_then_it_starts_once_settled():
    """Today's case: 11:49:11 the website swapped out at about 1,950 pages a second; filing-feed-check started 14 s later."""
    sup, clock, sw = _setup([light("filing-feed-check")])
    await sup.plan()
    plan = await _tick(sup, clock, sw, 60, pages_s=1950)
    assert started(plan) == []
    why = plan.blocked["filing-feed-check"]
    assert why.startswith("waiting: the server has just moved memory to swap") and "pages a second" in why and "website" in why
    plan = await _tick(sup, clock, sw, 60, pages_s=0)            # the minute after: still settling (the last minute's rate is calm now)
    assert started(plan) == [] and "moved memory to swap" in plan.blocked["filing-feed-check"]
    plan = await _tick(sup, clock, sw, 61, pages_s=0)            # 121 s after the spike, calm: it starts
    assert "filing-feed-check" in started(plan)
    assert plan.swap_settle is None


async def test_the_measured_thresholds_calm_662_no_settle_mini_reclaim_965_settles():
    """Calm minutes reached at most 662 pages a second; the two small reclaims (11:28, 11:40) 994 and 965; every health miss 1,276 or more."""
    sup, clock, sw = _setup([light("a")])
    await sup.plan()
    plan = await _tick(sup, clock, sw, 60, pages_s=662)
    assert "a" in started(plan)
    sup2, clock2, sw2 = _setup([light("a")])
    await sup2.plan()
    plan2 = await _tick(sup2, clock2, sw2, 60, pages_s=965)
    assert started(plan2) == []


async def test_a_rate_over_a_few_seconds_says_nothing():
    """The rate needs at least SWAP_MIN_SPAN_S of readings: a 5-second spike of a few thousand pages does not hold every start."""
    sup, clock, sw = _setup([light("a")])
    await sup.plan()
    plan = await _tick(sup, clock, sw, 5, pages_s=3000)
    assert "a" in started(plan)


async def test_memory_pressure_full_alone_settles_and_a_moderate_one_does_not():
    sup, clock, sw = _setup([light("a")])
    await sup.plan()
    plan = await _tick(sup, clock, sw, 30, full=6.1)              # 11:57:40 had full 6.12 with no swap-out: not a settle
    assert "a" in started(plan)
    sup2, clock2, sw2 = _setup([light("a")])
    await sup2.plan()
    plan2 = await _tick(sup2, clock2, sw2, 30, full=15.99)        # 11:59:40
    assert started(plan2) == [] and "memory pressure full 15.99%" in plan2.blocked["a"]


async def test_nothing_is_skipped_a_job_waits_for_the_settle_at_most_ten_minutes_in_all():
    """A server that keeps swapping never holds a job for ever: after SWAP_SETTLE_MAX_WAIT_S of settles it starts as before."""
    sup, clock, sw = _setup([light("a")])
    await sup.plan()
    waited = 0
    plan = None
    while waited < S.SWAP_SETTLE_MAX_WAIT_S - 30:
        plan = await _tick(sup, clock, sw, 30, pages_s=2000)
        waited += 30
        assert started(plan) == []
    plan = await _tick(sup, clock, sw, 60, pages_s=2000)
    assert "a" in started(plan)
    assert plan.swap_settle is not None                           # still swapping: the settle stands, this job has waited its share


async def test_a_late_job_waits_only_the_settle():
    """A job past its promise waits the settle like any other (two minutes), then starts; it is never skipped."""
    sup, clock, sw = _setup([light("results-light", sla=Sla("hours", 1))])
    now = clock.now()
    await sup.state.save(JobState(job="results-light", first_seen_at=now - timedelta(days=3), last_status="ok",
                                  last_attempt_at=now - timedelta(hours=5), last_success_at=now - timedelta(hours=5)))
    await sup.plan()
    plan = await _tick(sup, clock, sw, 60, pages_s=2083)          # 11:59:40
    assert plan.verdicts["results-light"].due and started(plan) == []
    plan = await _tick(sup, clock, sw, 121, pages_s=0)
    assert "results-light" in started(plan)


async def test_a_running_job_is_never_stopped_by_a_settle():
    sup, clock, sw = _setup([bulk("ingest", 20, weight_mb=200), light("a", interval_min=1)])
    now = clock.now()
    await sup.state.save(JobState(job="a", first_seen_at=now - timedelta(days=3), last_status="ok", last_attempt_at=now, last_success_at=now))
    await sup.decide()
    assert "ingest" in sup.running and "a" not in sup.running       # a ran just now: not due yet
    clock.advance(seconds=61)
    sw.out += 61 * 2000
    plan = await sup.decide()
    assert "ingest" in sup.running and sup.running["ingest"].term_at is None
    assert plan.verdicts["a"].due, plan.verdicts["a"]
    assert "a" not in sup.running and "moved memory to swap" in plan.blocked.get("a", ""), plan.blocked


async def test_an_unreadable_counter_changes_nothing():
    sup, clock = make([light("a")])
    sup.resources.swap_reading = lambda: (None, None)
    await sup.plan()
    clock.advance(seconds=60)
    assert "a" in started(await sup.plan())
    sup2, clock2 = make([light("a")])

    def broken():
        raise OSError("no /proc")
    sup2.resources.swap_reading = broken
    clock2.advance(seconds=60)
    assert "a" in started(await sup2.plan())


async def test_a_counter_reset_is_not_read_as_a_rate():
    sup, clock, sw = _setup([light("a")])
    await sup.plan()
    sw.out = 10                                                   # a smaller count than before (a new boot, a different reading)
    clock.advance(seconds=30)
    assert "a" in started(await sup.plan())


async def test_swap_counters_are_read_from_proc(tmp_path):
    vm = tmp_path / "vmstat"
    vm.write_text("nr_free_pages 1234\npswpin 55\npswpout 987654\n")
    pr = tmp_path / "memory"
    pr.write_text("some avg10=12.50 avg60=3.00 avg300=1.00 total=1\nfull avg10=4.83 avg60=1.00 avg300=0.50 total=1\n")
    assert R.swap_out_pages(str(vm)) == 987654
    assert R.memory_full_avg10(str(pr)) == 4.83
    assert R.swap_out_pages(str(tmp_path / "missing")) is None
    assert R.memory_full_avg10(str(tmp_path / "missing")) is None
    (tmp_path / "bad").write_text("full avg10=x\n")
    assert R.memory_full_avg10(str(tmp_path / "bad")) is None


async def test_a_reading_after_a_long_pause_is_not_compared():
    """Two readings more than SWAP_MAX_SPAN_S apart say nothing about now: no settle from their average."""
    sup, clock, sw = _setup([light("a")])
    await sup.plan()
    plan = await _tick(sup, clock, sw, S.SWAP_MAX_SPAN_S + 60, pages_s=2000)
    assert "a" in started(plan)
