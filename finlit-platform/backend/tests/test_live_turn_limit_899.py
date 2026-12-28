"""The live-price turn has a limit (28 Dec 2026, for #899, the coordinator from the live table).

On main 613ccf7 at the open, quotes (220 MB, no promise, every minute with a visitor, every 15 minutes at least) waited for its memory with no job
running (09:14 "183 MB free, needs 220", 09:18 "120 MB free"), ran 09:18:45 to 09:24:33, then waited again ("44 MB free"); the newest quote was 29
minutes old at 09:35. It is lighter than the most the container has had free (401 MB), has no promise and is not raised, so it waited for 220 MB to
be free at the moment it was looked at. #2598 lets a live-price job past its slower interval take the run-alone turn in market hours; this adds a
limit so that a one-minute job never starves a late job with a promise: while its prices are younger than LIVE_STALE_CAP_TIMES its slower interval
(quotes: 30 minutes), it lets a late job that waits only for memory go first; from then on it takes the turn whatever waits. The day's closing
prices and listing keep the turn as before. No job skipped, weakened or re-weighted; no reserve changed.
"""
import math
from datetime import timedelta

import pytest

from finlit.jobs import supervisor as SV
from finlit.jobs.due import JobState, sla_status
from finlit.jobs.registry import Sla
from jobs_fakes import ist
from test_jobs_supervisor import light, make

OPEN = ist(2026, 12, 28, 9, 15)                 # Monday 28 Dec 2026, the open
RUNS = {"quotes": 6, "results-like": 5, "filing-lines-like": 2, "world-news-like": 2, "calendars-like": 4, "starved-big": 10}


def quotes():
    return light("quotes", 4, weight_mb=220, interval_min=1, interval_idle_min=15, interval_market=True, catchup=False, max_runtime_min=10)


def jobs():
    """quotes and this morning's neighbours: jobs with a promise of 1 to 3 hours and one starved run-alone job, at their live weights."""
    return [quotes(),
            light("results-like", 20, weight_mb=190, interval_min=25, sla=Sla("hours", 2), max_runtime_min=20),
            light("filing-lines-like", 56, weight_mb=100, interval_min=15, sla=Sla("hours", 2), max_runtime_min=12),
            light("world-news-like", 26, weight_mb=140, interval_min=10, sla=Sla("hours", 1), max_runtime_min=10),
            light("calendars-like", 30, weight_mb=170, interval_min=60, sla=Sla("hours", 3), max_runtime_min=10),
            light("starved-big", 60, weight_mb=300, sla=Sla("none"), interval_min=24 * 60, max_runtime_min=15)]


def host_free(minute):
    """The host's memAvail swung between 179 and 444 MB this morning; the gate takes 250 off (JOBS_HOST_RESERVE_MB)."""
    return 311 + 133 * math.sin(minute / 23.0) - 250


async def _day(mode, monkeypatch, minutes=375):
    """09:15 to 15:30, minute by minute. mode: "no-turn" (main today: no live turn), "no-limit" (#2598 alone), "limit" (this change).
    Returns (the oldest the newest price got after the first 20 minutes, minutes late per job with a promise, starts per job)."""
    sup, clock = make(jobs(), now=OPEN - timedelta(minutes=10), free=0)
    clock.advance(seconds=600)
    now = clock.now()
    for n in sup.jobs:
        ago = 8 * 60 if n == "quotes" else 30
        last = None if n == "starved-big" else now - timedelta(minutes=ago)
        await sup.state.save(JobState(job=n, first_seen_at=now - timedelta(days=5), last_attempt_at=last, last_success_at=last, last_status="ok"))
    sup._idle_free.append((now.timestamp() - 3600, 401))                              # the container's best reading: 401 MB
    if mode == "no-turn":
        monkeypatch.setattr(sup, "_live_gives_way", lambda job, plan, now: "(no live turn)")
    monkeypatch.setattr(SV, "LIVE_STALE_CAP_TIMES", 0.0 if mode == "no-limit" else 2.0)
    born, last_price, oldest, late = {}, None, 0.0, {}
    for minute in range(minutes):
        used = sum(h.job.weight_mb for h in sup.runner.handles if h.rc is None)
        sup.resources.free_mb = max(-80, int(host_free(minute)) - used)
        await sup.step()
        for h in sup.runner.handles:
            born.setdefault(id(h), clock.now().timestamp())
            h.touch()
            if h.rc is None and not h.terminated and clock.now().timestamp() - born[id(h)] >= RUNS[h.job.name] * 60:
                h.finish(0)
                if h.job.name == "quotes":
                    last_price = clock.now()
        age = (clock.now() - last_price).total_seconds() / 60 if last_price else minute + 8 * 60
        if minute >= 20:
            oldest = max(oldest, age)
        states = await sup.state.load_all()
        for n, j in sup.jobs.items():
            if j.sla.kind != "none" and n not in sup.running and sla_status(j, states[n], clock.now()).breached:
                late[n] = late.get(n, 0) + 1
        clock.advance(seconds=60)
    starts = {}
    for h in sup.runner.handles:
        starts[h.job.name] = starts.get(h.job.name, 0) + 1
    return oldest, late, starts


@pytest.mark.asyncio
async def test_the_market_day_before_and_after(monkeypatch):
    """Today's main: quotes never runs in the replay (the price is the morning's all day). #2598 alone: prices at most 25 minutes old, and the jobs
    with a promise 120 minutes late in all. With the limit: prices at most 36 minutes old (their promise is 60), and those jobs 115 minutes late:
    filing-lines never late, results and the 1-hour world job as before (they are short of memory whatever the order)."""
    main_age, _, main_starts = await _day("no-turn", monkeypatch)
    free_age, free_late, _ = await _day("no-limit", monkeypatch)
    age, late, starts = await _day("limit", monkeypatch)
    assert main_age > 60 and "quotes" not in main_starts                               # the fault: the live prices miss their hour
    assert free_age <= age <= 2 * 15 + RUNS["quotes"] + 1 < 60                          # capped at 30 minutes plus a run: inside the promise
    assert starts["quotes"] >= 15                                                       # a refresh about every 25 minutes through the day
    assert sum(late.values()) <= sum(free_late.values())                                # the jobs with a promise lose no more than without the limit
    assert late.get("filing-lines-like", 0) == 0 and free_late.get("filing-lines-like", 0) > 0
    for n in ("results-like", "calendars-like", "starved-big", "filing-lines-like", "world-news-like"):
        assert starts.get(n, 0) >= 1                                                    # every job still runs


async def _two(sup, clock, quotes_ago_min, late_light=True):
    now = clock.now()
    await sup.state.save(JobState(job="quotes", first_seen_at=now - timedelta(days=5), last_attempt_at=now - timedelta(minutes=quotes_ago_min),
                                  last_success_at=now - timedelta(minutes=quotes_ago_min), last_status="ok"))
    if late_light:
        await sup.state.save(JobState(job="late", first_seen_at=now - timedelta(days=5), last_attempt_at=now - timedelta(hours=3),
                                      last_success_at=now - timedelta(hours=3), last_status="ok"))
    sup._idle_free.append((now.timestamp() - 3600, 401))


@pytest.mark.asyncio
async def test_a_late_job_waiting_for_memory_goes_first_until_the_prices_are_30_minutes_old():
    late = light("late", 20, weight_mb=190, interval_min=25, sla=Sla("hours", 2), max_runtime_min=20)
    for ago, gives_way in ((20, True), (31, False)):
        sup, clock = make([quotes(), late], now=OPEN + timedelta(minutes=60), free=100)
        await _two(sup, clock, ago)
        plan = await sup.plan()
        reason = plan.blocked.get("quotes", "")
        if gives_way:
            assert "late is late and waits for memory, so it goes first" in reason and "under 30" in reason, reason
            assert plan.alone != "quotes"                                                # it does not take the turn from the late job
        else:
            assert plan.alone == "quotes", plan.blocked                                 # 31 minutes old: it takes the turn whatever waits


@pytest.mark.asyncio
async def test_a_late_job_waiting_for_its_lane_does_not_hold_the_prices_back():
    """A late bulk job held by a running bulk job waits for its lane, not for memory: quotes takes the turn."""
    from test_jobs_supervisor import bulk
    running = bulk("long-bulk", 5, weight_mb=0, max_runtime_min=200, interval_min=24 * 60)
    late = bulk("late-bulk", 50, weight_mb=0, max_runtime_min=30, interval_min=60, sla=Sla("hours", 2))
    sup, clock = make([quotes(), running, late], now=OPEN + timedelta(minutes=60), free=100)   # quotes (220 MB) does not fit; a bulk job at 0 + 100 does
    now = clock.now()
    sup._idle_free.append((now.timestamp() - 3600, 401))                              # the container's best reading: quotes is not too big to share
    await sup.state.save(JobState(job="late-bulk", first_seen_at=now - timedelta(days=5), last_attempt_at=now - timedelta(minutes=5),
                                  last_success_at=now - timedelta(minutes=5), last_status="ok"))
    await sup.state.save(JobState(job="quotes", first_seen_at=now - timedelta(days=5), last_attempt_at=now - timedelta(minutes=5),
                                  last_success_at=now - timedelta(minutes=5), last_status="ok"))
    await sup.step()
    assert "long-bulk" in sup.runner.started, {n: x.state_reason for n, x in (await sup.state.load_all()).items()}
    await _two(sup, clock, 20, late_light=False)
    s = (await sup.state.load_all())["late-bulk"]
    s.last_success_at = clock.now() - timedelta(hours=3)
    await sup.state.save(s)
    sup.resources.free_mb = 100
    clock.advance(seconds=60)
    plan = await sup.plan()
    assert "goes first" not in plan.blocked.get("quotes", "") and plan.alone == "quotes", plan.blocked


@pytest.mark.asyncio
async def test_outside_market_hours_nothing_changes():
    late = light("late", 20, weight_mb=190, interval_min=25, sla=Sla("hours", 2), max_runtime_min=20)
    sup, clock = make([quotes(), late], now=OPEN - timedelta(hours=3), free=100)        # 06:15 IST
    await _two(sup, clock, 20)
    plan = await sup.plan()
    assert "goes first" not in plan.blocked.get("quotes", "") and "quotes" not in plan.live


def test_the_cap_is_two_slower_intervals():
    assert SV.LIVE_STALE_CAP_TIMES == 2.0 and SV.Supervisor._live_cap_min(quotes()) == 30.0
