"""deep-auto gets its one weekly chance (27 Dec 2026, for #899, the coordinator).

The deep reports' writer (task #862) may start only on Saturday night, 23:00 IST to 01:00 on Sunday (registry SATURDAY_NIGHT). On 26 Dec it never
started (lastAttemptAt null, then "idle until 2 Jan 23:00 IST"): it was due, but it waited for its 150 MB to be free, which on the 2 GB server rarely
happens at night (the sector job ran 23:02 to 23:41 IST), and none of the rules that take the run-alone turn applied to it: not late (an 8-day
promise), not starved (its rhythm is a week), not raised, not in deadline hours (no continue_until). At 01:00 the window closed with no attempt.

Now a due job inside the only start window of its week (TimeRule.weekly_chance, SATURDAY_NIGHT only) takes the run-alone turn itself when it does not
fit, as the sector build does in its own hours; never ahead of a job past its promise or one inside its own deadline hours. No schedule, limit,
weight or retry changed; publishing stays off (the job only sends the week's task).
"""
import dataclasses
from datetime import datetime, timedelta, timezone

import pytest
from test_jobs_supervisor import bulk, light, make

from finlit.jobs.due import JobState
from finlit.jobs.registry import SATURDAY_NIGHT, Sla, TimeRule, by_name
from finlit.jobs.schedule import IST

SAT_23 = datetime(2026, 12, 26, 23, 0, tzinfo=IST)


def _deep(flag=True):
    dj = by_name({})["deep-auto"]
    return dataclasses.replace(dj, time_rule=dataclasses.replace(dj.time_rule, weekly_chance=flag))


async def _night(jobs, free=0, minutes=125, finish=None, prep=None, after=None):
    """Minute by minute from Saturday 23:00 IST (after the start-up settle); each running job ends after finish[name] minutes. `after`: the free
    memory from the second minute on (the first reading is `free`: the best the container had, as at night before the website took its share)."""
    sup, clock = make(jobs, now=SAT_23.astimezone(timezone.utc) - timedelta(minutes=10), free=free)
    clock.advance(seconds=600)
    await sup.state.ensure(sup.jobs, clock.now())
    if prep:
        await prep(sup, clock)
    starts = []
    seen = 0
    for minute in range(minutes):
        if after is not None and minute == 1:
            sup.resources.free_mb = after
        await sup.step()
        for name in sup.runner.started[seen:]:
            starts.append((name, clock.now()))
        seen = len(sup.runner.started)
        for h in sup.runner.handles:
            h.__dict__.setdefault("t0", clock.now().timestamp())
            if h.rc is None:
                h.activity = clock.now().timestamp()
                if clock.now().timestamp() - h.t0 >= (finish or {}).get(h.job.name, 3) * 60:
                    h.finish(0)
        clock.advance(seconds=60)
    return sup, starts


async def _best_300(sup, clock):
    """The container's best reading of the last hours was 300 MB (more than deep-auto's 150), so deep-auto is not 'too big to share': it waits for
    its 150 MB to be free at the moment it is looked at, as on 26 Dec; now about 100 MB are free."""
    sup._idle_free.append((clock.now().timestamp() - 1800, 300.0))


def _in_window(t):
    return SATURDAY_NIGHT.ok(t.astimezone(IST))


@pytest.mark.asyncio
async def test_the_night_of_26_december_before_and_after():
    """As that night: the container's best reading was 300 MB, about 130 were free; the sector build ran 39 minutes and another long job after it,
    and light jobs ran back to back, so the container was never idle and deep-auto (150 MB) always waited for its memory. Before: no start in its
    window. Now: it takes the turn and starts inside it."""
    jobs = [bulk("sectors-like", 10, weight_mb=20, max_runtime_min=60, interval_min=7 * 24 * 60),
            bulk("prism-like", 12, weight_mb=20, max_runtime_min=120, interval_min=7 * 24 * 60),
            light("s1", 40, weight_mb=30, interval_min=2, max_runtime_min=10), light("s2", 41, weight_mb=30, interval_min=2, max_runtime_min=10)]
    for flag, want in ((False, False), (True, True)):
        _, starts = await _night([_deep(flag), *jobs], free=130, prep=_best_300, finish={"sectors-like": 39, "prism-like": 95, "s1": 3, "s2": 4})
        got = [t for n, t in starts if n == "deep-auto"]
        assert bool(got) is want and all(_in_window(t) for t in got), (flag, starts[:12])


@pytest.mark.asyncio
async def test_never_ahead_of_a_late_job():
    late = light("late-light", 50, weight_mb=150, interval_min=60, sla=Sla("hours", 2))

    async def prep(sup, clock):
        st = (await sup.state.load_all())["late-light"]
        st.last_success_at = st.last_attempt_at = clock.now() - timedelta(hours=5)       # 3 hours past its 2-hour promise
        st.last_status = "ok"
        await sup.state.save(st)
    sup, starts = await _night([_deep(), late], free=0, prep=prep, minutes=60)
    names = [n for n, _ in starts]
    assert names.index("late-light") < names.index("deep-auto")                        # the late job keeps its turn; deep-auto right after
    assert all(_in_window(t) for n, t in starts if n == "deep-auto")


@pytest.mark.asyncio
async def test_never_ahead_of_a_job_in_its_deadline_hours():
    always = TimeRule(lambda t: True, lambda t: t, "test hours", continue_until=(23, 59))
    deadline = bulk("deadline-job", 15, weight_mb=300, max_runtime_min=30, interval_min=7 * 24 * 60, time_rule=always)
    _, starts = await _night([_deep(), deadline], free=0, finish={"deadline-job": 20}, minutes=60)
    names = [n for n, _ in starts]
    assert names.index("deadline-job") < names.index("deep-auto")


@pytest.mark.asyncio
async def test_a_late_job_waiting_for_the_bulk_lane_does_not_keep_the_turn():
    """A late bulk job waits for the bulk LANE (a long bulk run holds it), not for memory: it loses nothing when deep-auto, a light job that never
    needs the bulk lane, takes the memory turn, so deep-auto takes it (27 Dec 2026, the coordinator: the lane can be held all of 23:00 to 01:00).
    Changed from this PR's own first version, which let such a job keep the turn."""
    running = bulk("long-bulk", 5, weight_mb=0, max_runtime_min=120, interval_min=7 * 24 * 60)        # fits: its weight plus the bulk reserve
    late = bulk("late-bulk", 50, weight_mb=0, max_runtime_min=30, interval_min=60, sla=Sla("hours", 2))
    sup, clock = make([_deep(), running, late], now=SAT_23.astimezone(timezone.utc) - timedelta(minutes=12), free=300)
    clock.advance(seconds=600)                                                         # 22:58 IST, before deep-auto's window
    await sup.state.ensure(sup.jobs, clock.now())

    async def last_ok(ago):
        st = (await sup.state.load_all())["late-bulk"]
        st.last_success_at = st.last_attempt_at = clock.now() - ago
        st.last_status = "ok"
        await sup.state.save(st)
    await last_ok(timedelta(minutes=10))                                               # not due yet
    await sup.step()
    assert sup.runner.started == ["long-bulk"]                                         # it holds the bulk lane
    await last_ok(timedelta(hours=5))                                                  # now 3 hours past its 2-hour promise, waiting for the lane
    sup.resources.free_mb = 100                                                        # deep-auto (150 MB) no longer fits
    clock.advance(seconds=120)                                                         # 23:00 IST: its window opens
    await sup.step()
    states = await sup.state.load_all()
    assert states["late-bulk"].state == "waiting" and "bulk jobs run one at a time" in states["late-bulk"].state_reason
    reason = states["deep-auto"].state_reason
    assert "keeps the turn" not in reason and "runs alone" in reason, reason               # it holds the memory turn itself
    assert sup.jobs["deep-auto"].cls == "light"                                        # it never needs the bulk lane


@pytest.mark.asyncio
async def test_the_reason_while_a_late_job_waiting_for_memory_keeps_the_turn():
    """A late light job that could start but for memory keeps the turn: deep-auto waits and says why."""
    late = light("late-light", 20, weight_mb=150, max_runtime_min=10, interval_min=60, sla=Sla("hours", 2))
    sup, clock = make([_deep(), late], now=SAT_23.astimezone(timezone.utc), free=100)
    clock.advance(seconds=600)
    await sup.state.ensure(sup.jobs, clock.now())
    await _best_300(sup, clock)
    s = (await sup.state.load_all())["late-light"]
    s.last_success_at = s.last_attempt_at = clock.now() - timedelta(hours=5)
    s.last_status = "ok"
    await sup.state.save(s)
    await sup.step()
    states = await sup.state.load_all()
    assert states["late-light"].state_reason.startswith("waiting for memory")
    reason = states["deep-auto"].state_reason
    assert "its weekly window is open, but late-light" in reason and "keeps the turn" in reason, reason


@pytest.mark.asyncio
async def test_outside_its_window_nothing_changes():
    sup, clock = make([_deep()], now=(SAT_23 + timedelta(hours=3)).astimezone(timezone.utc), free=0)   # Sunday 02:00 IST
    clock.advance(seconds=600)
    for _ in range(30):
        await sup.step()
        clock.advance(seconds=60)
    st = (await sup.state.load_all())["deep-auto"]
    assert sup.runner.started == [] and st.state == "idle" and "next from" in st.state_reason


def test_only_saturday_night_has_the_flag_and_deep_auto_is_unchanged():
    jobs = by_name({})
    flagged = sorted(n for n, j in jobs.items() if j.time_rule is not None and j.time_rule.weekly_chance)
    assert flagged == ["deep-auto"] and jobs["deep-auto"].time_rule is SATURDAY_NIGHT
    dj = jobs["deep-auto"]
    assert dj.args == ("deep-auto", "--max-minutes", "3") and dj.cls == "light" and dj.priority == 28 and dj.max_runtime_min == 8
    assert dj.weight_mb == 150 and dj.interval_min == 7 * 24 * 60 and dj.sla == Sla("hours", 8 * 24) and not dj.catchup and dj.max_attempts == 3
    assert SATURDAY_NIGHT.continue_until is None and SATURDAY_NIGHT.catch_up_from is None       # not a deadline-hours rule: no continuation
    assert JobState(job="deep-auto").last_attempt_at is None


# ------------------------------------------------------------------------------------------------ only a late job that could start now keeps the turn
def _busy_night():
    return [bulk("sectors-like", 10, weight_mb=20, max_runtime_min=60, interval_min=7 * 24 * 60),
            bulk("prism-like", 12, weight_mb=20, max_runtime_min=120, interval_min=7 * 24 * 60),
            light("s1", 40, weight_mb=30, interval_min=2, max_runtime_min=10), light("s2", 41, weight_mb=30, interval_min=2, max_runtime_min=10)]


FINISH = {"sectors-like": 39, "prism-like": 95, "s1": 3, "s2": 4}


@pytest.mark.asyncio
async def test_a_late_job_that_cannot_start_does_not_keep_the_turn_all_window():
    """The coordinator's case (lab-flow: held after 16 failures; any late job in its retry pause): late all window, but its verdict is not due,
    so it cannot start now and does not keep deep-auto's turn: deep-auto starts inside its window."""
    held = light("held-late", 30, weight_mb=150, interval_min=60, sla=Sla("hours", 2), max_attempts=3)

    async def prep(sup, clock):
        await _best_300(sup, clock)
        s = (await sup.state.load_all())["held-late"]
        s.last_success_at = clock.now() - timedelta(hours=6)                           # 4 hours past its promise
        s.last_attempt_at = clock.now() - timedelta(minutes=5)
        s.last_status, s.consecutive_failures = "failed", 16
        s.retry_at = clock.now() + timedelta(hours=10)                                 # held until the morning
        await sup.state.save(s)
    sup, starts = await _night([_deep(), held, *_busy_night()], free=130, prep=prep, finish=FINISH)
    got = [t for n, t in starts if n == "deep-auto"]
    assert got and all(_in_window(t) for t in got) and "held-late" not in [n for n, _ in starts]


@pytest.mark.asyncio
async def test_a_late_job_held_by_its_prerequisite_does_not_keep_the_turn():
    """A late job whose prerequisite is running cannot start now: deep-auto does not leave the turn to it (it claims the run-alone turn itself and
    waits only for the running jobs to finish); a late job that could start keeps the turn, as test_never_ahead_of_a_late_job shows."""
    pre = bulk("pre-long", 5, weight_mb=0, max_runtime_min=200, interval_min=7 * 24 * 60)
    late = light("late-after-pre", 30, weight_mb=150, interval_min=60, sla=Sla("hours", 2), prerequisites=("pre-long",))
    sup, clock = make([_deep(), pre, late], now=SAT_23.astimezone(timezone.utc) - timedelta(minutes=12), free=300)
    clock.advance(seconds=600)                                                         # 22:58 IST: pre-long starts before the window
    await sup.state.ensure(sup.jobs, clock.now())
    s = (await sup.state.load_all())["late-after-pre"]
    s.last_success_at = s.last_attempt_at = clock.now() - timedelta(minutes=10)
    s.last_status = "ok"
    await sup.state.save(s)
    await sup.step()
    assert sup.runner.started == ["pre-long"]
    s = (await sup.state.load_all())["late-after-pre"]
    s.last_success_at = clock.now() - timedelta(hours=6)                               # now 4 hours past its promise, behind its running prerequisite
    await sup.state.save(s)
    sup.resources.free_mb = 100
    clock.advance(seconds=120)                                                         # 23:00 IST
    await sup.step()
    states = await sup.state.load_all()
    assert "keeps the turn" not in states["deep-auto"].state_reason, states["deep-auto"].state_reason
    assert "runs alone" in states["deep-auto"].state_reason                            # it holds the turn itself
    assert "late-after-pre" not in sup.runner.started


def test_inside_the_window_a_late_job_never_waits_for_a_quiet_moment():
    """23:00 to 01:00 IST lies inside the NIGHT window, where a late job's breach is never a soft wait for a quiet moment (due.need): such a job is
    due and can start, so it rightly keeps the turn (test_never_ahead_of_a_late_job); world-gold's quiet-moment wait happens only outside windows."""
    from finlit.jobs.due import Ctx, evaluate
    from finlit.jobs.schedule import open_windows
    wg = by_name({})["world-gold"]
    for minute in (0, 30, 59, 90, 119):
        t = SAT_23 + timedelta(minutes=minute)
        assert "NIGHT" in open_windows(t.astimezone(timezone.utc))
        st = JobState(job="world-gold", first_seen_at=t - timedelta(days=5), last_success_at=t - timedelta(hours=wg.sla.hours + 1))
        v = evaluate(wg, st, Ctx(now=t.astimezone(timezone.utc), pause=None, visitor_active=True, alerts_active=False, env={}, probes={}))
        assert v.due and "quiet moment" not in v.reason
