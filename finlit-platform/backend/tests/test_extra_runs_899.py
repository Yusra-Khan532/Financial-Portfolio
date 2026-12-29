"""Extra runs forced by the freshness check (29 Dec 2026, for #899; finlit/jobs/extra_runs.py). Measured live: on 29 Dec technicals ran on the force
from 10:25 to 11:10 IST and the shared live price stood 54 minutes; at 11:11, one minute after an ok run, it was due a third time.

Held (each fails without the hook in Supervisor._hold_extra_runs): a long job's forced-only run in market hours on a trading day with its promise
ending after the close; after the close while the closing prices are owed; any forced-only run inside its gap after a good run.
Near misses that still start: a holiday, a weekend, before 08:30, at 16:50 even with the close owed, a promise ending inside market hours or
already passed, a job owning live prices (quotes, ticker), a light job's force, and a run due by its own schedule."""
from datetime import timedelta

import pytest

from finlit.jobs import extra_runs
from finlit.jobs.due import Ctx, JobState
from finlit.jobs.registry import Job, Sla, WindowRun
from jobs_fakes import ist
from test_jobs_supervisor import bulk, light, make

pytestmark = pytest.mark.asyncio
MON = (2026, 12, 29)          # a Monday, a trading day


async def _forced(sup, name, now, ok_ago_min=180, **kw):
    st = JobState(job=name, first_seen_at=now - timedelta(days=5), last_success_at=now - timedelta(minutes=ok_ago_min),
                  last_attempt_at=now - timedelta(minutes=ok_ago_min), last_status="ok", forced_at=now - timedelta(seconds=30), **kw)
    await sup.state.save(st)
    return st


NIGHT_WINDOWS = (WindowRun("AFTER_CLOSE", 0), WindowRun("MORNING", 0))


def tech(**kw):
    kw.setdefault("sla", Sla("session", 12))
    kw.setdefault("owns", ("technicals",))
    kw.setdefault("interval_min", 24 * 60)
    kw.setdefault("windows", NIGHT_WINDOWS)          # as technicals: its own windows, none in market hours (a night catch-up job)
    return bulk("technicals", 10, weight_mb=150, **kw)


async def _started(job, when, ok_ago_min=180, forced=True, probe=None):
    probes = {}
    if probe is not None:
        async def answer():
            return probe
        probes = {job.probe: answer}
    sup, _ = make([job], now=when, free=900, probes=probes)
    now = sup.clock.now()
    if forced:
        await _forced(sup, job.name, now, ok_ago_min)
    else:
        await sup.state.save(JobState(job=job.name, first_seen_at=now - timedelta(days=5), last_success_at=now - timedelta(minutes=ok_ago_min),
                                      last_attempt_at=now - timedelta(minutes=ok_ago_min), last_status="ok"))
    await sup.step()
    return sup.runner.started == [job.name], (await sup.state.load_all())[job.name].state_reason or ""


async def test_the_29_december_case_a_forced_technicals_run_waits_for_the_close():
    ran, why = await _started(tech(), ist(*MON, 11, 11))
    assert not ran and "does not start in market hours" in why and "16:50 IST at the latest" in why
    ran, why = await _started(tech(), ist(*MON, 8, 30))
    assert not ran                                                                    # from 08:30: the pre-open live runs come first
    ran, _ = await _started(tech(), ist(*MON, 16, 0))
    assert ran                                                                        # after the close, nothing owed: it starts


async def test_after_the_close_it_waits_while_the_closing_prices_are_owed_and_starts_at_16_50_at_the_latest():
    j = tech()
    for h, m, closing, held in ((15, 31, True, True), (16, 49, True, True), (16, 50, True, False), (15, 31, False, False)):
        now = ist(*MON, h, m)
        st = JobState(job=j.name, first_seen_at=now - timedelta(days=5), last_success_at=now - timedelta(hours=3),
                      last_attempt_at=now - timedelta(hours=3), last_status="ok", forced_at=now - timedelta(minutes=1))
        assert (extra_runs.hold(j, st, Ctx(now=now), closing) is not None) is held, (h, m, closing)


async def test_a_forced_run_keeps_its_gap_after_a_good_run():
    ran, why = await _started(tech(), ist(2026, 12, 26, 11, 0), ok_ago_min=1)          # Saturday: only the gap holds it
    assert not ran and "keeps 120 minutes after the last good run" in why
    ran, _ = await _started(tech(), ist(2026, 12, 26, 11, 0), ok_ago_min=121)
    assert ran
    ran, why = await _started(tech(min_gap_min=180), ist(2026, 12, 26, 11, 0), ok_ago_min=150)
    assert not ran and "keeps 180 minutes" in why                                     # the job's own longer gap
    ran, why = await _started(light("calendars", 3, interval_min=24 * 60, sla=Sla("hours", 30)), ist(*MON, 11, 0), ok_ago_min=10)
    assert ran                                                                        # a light job's forced run is as before (no gap rule)


@pytest.mark.parametrize("when", [ist(2026, 12, 25, 11, 0), ist(2026, 12, 26, 11, 0), ist(2026, 12, 27, 11, 0), ist(*MON, 8, 29)])
async def test_near_misses_holiday_weekend_and_before_08_30_start_as_before(when):
    ran, _ = await _started(tech(), when)
    assert ran


async def test_near_misses_a_promise_ending_in_market_hours_or_passed_starts_now():
    now = ist(*MON, 11, 0)
    ran, _ = await _started(tech(sla=Sla("hours", 4)), now)                            # last good run 3 h ago: its promise ends at 12:00
    assert ran
    ran, _ = await _started(tech(sla=Sla("hours", 2)), now)                            # past its promise
    assert ran


async def test_near_misses_live_price_jobs_light_jobs_and_regular_runs_are_never_held_by_the_close_rule():
    now = ist(*MON, 11, 0)
    ran, _ = await _started(bulk("listing", 5, weight_mb=150, interval_min=24 * 60, sla=Sla("hours", 24), owns=("ticker",), windows=NIGHT_WINDOWS), now)
    assert ran
    ran, _ = await _started(bulk("quotes-bulk", 5, weight_mb=150, interval_min=24 * 60, sla=Sla("hours", 24), owns=("quotes",), windows=NIGHT_WINDOWS), now)
    assert ran
    ran, _ = await _started(light("calendars", 3, interval_min=24 * 60, sla=Sla("hours", 30)), now)
    assert ran                                                                        # light: the close rule is for long jobs
    ran, _ = await _started(tech(windows=(WindowRun("MORNING", 0),), interval_min=60), now)
    assert ran                                                                        # due by its own interval as well: a regular run


async def test_a_held_run_holds_no_turn_and_its_force_stays():
    sup, _ = make([tech(), light("small", 20, weight_mb=60, interval_min=5)], now=ist(*MON, 11, 11), free=100)
    st = await _forced(sup, "technicals", sup.clock.now())
    plan = await sup.decide()
    assert not plan.verdicts["technicals"].due and plan.alone != "technicals" and "small" in [j.name for j in plan.start]
    assert (await sup.state.load_all())["technicals"].forced_at == st.forced_at


async def test_the_live_price_datasets_are_the_supervisor_s():
    from finlit.jobs.supervisor import MARKET_LIVE_OWNS
    assert extra_runs.MARKET_LIVE == MARKET_LIVE_OWNS


async def test_the_old_case_forced_at_noon_on_a_trading_day_is_held_and_the_alert_still_goes_out_at_once():
    """The case test_jobs_supervisor's stale-dataset test ran before 29 Dec (the coordinator: kept as a near miss): a bulk job forced at noon on a
    trading Friday is held until the close, and the alert that the data is stale is raised the moment it is seen, as before."""
    from jobs_fakes import FakeNotifier
    notifier = FakeNotifier()
    report = {"datasets": [{"key": "technicals", "label": "Technical views", "status": "stale", "jobs": ["tech"], "expected": "2026-10-30", "actual": "2026-10-12", "detail": "506 of 510"}]}

    async def fresh(now):
        return report
    j = bulk("tech", 10, windows=(WindowRun("AFTER_CLOSE", 0),), sla=Sla("hours", 100000), catchup=False)
    noon = ist(2026, 10, 30, 12, 0)                                                   # Friday 30 Oct 2026, a trading day
    sup, clock = make([j], now=noon, notifier=notifier, freshness=fresh)
    await sup.state.save(JobState(job="tech", first_seen_at=noon - timedelta(days=30), last_success_at=noon - timedelta(hours=3)))
    await sup.step()
    first = [(k, b) for k, _, b in notifier.sent if k == "stale:technicals"]
    assert first and "asked to run again now" in first[0][1]                          # the alert at once, as before
    clock.advance(seconds=61)
    await sup.step()
    st = (await sup.state.load_all())["tech"]
    assert sup.runner.started == [] and st.forced_at is not None and "does not start in market hours" in (st.state_reason or "")
    clock.advance(hours=4)                                                            # 16:01: after the close, nothing owed
    await sup.step()
    assert sup.runner.started == ["tech"]


# ------------------------------------------------------------------ (A): the work probe as well as the force (the coordinator, 29 Dec 11:40 IST)

async def test_the_29_december_case_as_it_really_was_a_probe_due_technicals_run_at_11_11_waits_for_the_close():
    j = tech(probe="technicals", interval_min=None)                                     # as registered: probe, min_gap 30, no interval
    ran, why = await _started(j, ist(*MON, 11, 11), ok_ago_min=46, forced=False, probe=True)
    assert not ran and "due by its work, not its windows" in why
    ran, _ = await _started(j, ist(*MON, 16, 0), ok_ago_min=46, forced=False, probe=True)
    assert ran                                                                          # after the close: it catches up
    ran, _ = await _started(j, ist(2026, 12, 26, 11, 11), ok_ago_min=46, forced=False, probe=True)
    assert ran                                                                          # Saturday: as before


async def test_a_day_time_backlog_job_with_a_probe_is_never_held():
    for job in (Job("finedge-capture", ("x",), cls="audit", priority=50, weight_mb=180, probe="finedge-capture", min_gap_min=5),
                Job("ingest-day", ("x",), cls="bulk", priority=30, weight_mb=200, interval_min=60, active_hours=(9, 14)),
                Job("peer-labels", ("x",), cls="bulk", priority=40, weight_mb=250, probe="peer-labels")):
        ran, why = await _started(job, ist(*MON, 11, 11), ok_ago_min=120, forced=False, probe=True)
        assert ran, (job.name, why)
        assert not extra_runs.night_catchup(job)


async def test_the_morning_window_s_own_run_is_not_held_at_07_55_nor_its_carry_at_08_35_but_a_probe_only_run_at_08_35_is():
    """MORNING is 05:00-08:00 IST in schedule.WINDOWS: the window's run for a session not yet processed is due by time (at 07:55 by the window,
    at 08:35 by the promise it then breaks) and is never held; the same job due only by its probe at 08:35 is held."""
    j = tech(probe="technicals", interval_min=None, windows=(WindowRun("MORNING", 0),))
    from finlit.jobs.due import evaluate
    for hh, mm, why in ((7, 55, "morning window is open"), (8, 35, "SLA breached")):
        now = ist(*MON, hh, mm)
        st = JobState(job=j.name, first_seen_at=now - timedelta(days=5), last_success_at=now - timedelta(days=1),
                      last_attempt_at=now - timedelta(days=1), last_status="ok")
        ctx = Ctx(now=now, probes={"technicals": True})
        v = evaluate(j, st, Ctx(now=now))
        assert v.due and why in v.reason and extra_runs.hold(j, st, ctx, False) is None
    now = ist(*MON, 8, 35)
    st2 = JobState(job=j.name, first_seen_at=now - timedelta(days=5), last_success_at=now - timedelta(minutes=46),
                   last_attempt_at=now - timedelta(minutes=46), last_status="ok")
    assert extra_runs.hold(j, st2, Ctx(now=now, probes={"technicals": True}), False) is not None


async def test_a_window_run_inside_its_window_is_never_held():
    j = tech(probe="technicals", interval_min=None, windows=(WindowRun("MORNING", 0),))
    now = ist(*MON, 6, 0)                                                               # inside MORNING
    st = JobState(job=j.name, first_seen_at=now - timedelta(days=5), last_success_at=now - timedelta(days=1), last_attempt_at=now - timedelta(days=1), last_status="ok")
    assert extra_runs.hold(j, st, Ctx(now=now, probes={"technicals": True}), False) is None


async def test_prism_s_interval_run_in_market_hours_is_due_by_time_and_not_held():
    """prism (interval 120 minutes, windows NIGHT and MORNING, probe): its windows do not forbid the day, so a run due by its interval at 10:25 is
    a run by time and starts as today; only a run due by its probe or the force alone, inside its interval, would wait."""
    j = bulk("prism", 40, weight_mb=800, interval_min=120, min_gap_min=120, probe="prism", sla=Sla("hours", 26), owns=("prism",),
             windows=(WindowRun("NIGHT", 20), WindowRun("MORNING", 14)))
    now = ist(2026, 12, 28, 10, 25)
    st = JobState(job="prism", first_seen_at=now - timedelta(days=5), last_success_at=ist(2026, 12, 28, 6, 21), last_attempt_at=ist(2026, 12, 28, 5, 26),
                  last_status="ok", forced_at=now - timedelta(seconds=30))
    assert extra_runs.night_catchup(j)
    assert extra_runs.hold(j, st, Ctx(now=now, probes={"prism": True}), False) is None


async def test_every_registered_job_the_rule_can_touch_is_named():
    """The PR body lists these by name (the coordinator): a change to the set shows here first."""
    from finlit.jobs.registry import build_jobs
    jobs = build_jobs({})
    touched = sorted(j.name for j in jobs if extra_runs.night_catchup(j))
    assert "technicals" in touched and "prism" in touched and "candles" in touched
    assert sorted(j.name for j in jobs if j.cls in ("bulk", "audit") and not extra_runs.night_catchup(j)) == \
        ["data-shadow", "finedge-capture", "finedge-export", "ingest-day", "peer-labels"]
