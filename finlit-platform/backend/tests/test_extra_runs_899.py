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
from finlit.jobs.registry import Sla, WindowRun
from jobs_fakes import ist
from test_jobs_supervisor import bulk, light, make

pytestmark = pytest.mark.asyncio
MON = (2026, 12, 29)          # a Monday, a trading day


async def _forced(sup, name, now, ok_ago_min=180, **kw):
    st = JobState(job=name, first_seen_at=now - timedelta(days=5), last_success_at=now - timedelta(minutes=ok_ago_min),
                  last_attempt_at=now - timedelta(minutes=ok_ago_min), last_status="ok", forced_at=now - timedelta(seconds=30), **kw)
    await sup.state.save(st)
    return st


def tech(**kw):
    kw.setdefault("sla", Sla("session", 12))
    kw.setdefault("owns", ("technicals",))
    kw.setdefault("interval_min", 24 * 60)
    return bulk("technicals", 10, weight_mb=150, **kw)


async def _started(job, when, ok_ago_min=180):
    sup, _ = make([job], now=when, free=900)
    await _forced(sup, job.name, sup.clock.now(), ok_ago_min)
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
    assert not ran and "keeps 120 minutes" in why                                     # the gap is for every forced-only run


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
    ran, _ = await _started(bulk("listing", 5, weight_mb=150, interval_min=24 * 60, sla=Sla("hours", 24), owns=("ticker",)), now)
    assert ran
    ran, _ = await _started(bulk("quotes-bulk", 5, weight_mb=150, interval_min=24 * 60, sla=Sla("hours", 24), owns=("quotes",)), now)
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
