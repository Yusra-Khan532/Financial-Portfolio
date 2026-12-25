"""24 Dec 2026, member-visible: after the frozen market hours (test_jobs_market_live_frozen) the closing prices did not come either. The live
/api/jobs/status at 17:05 IST: listing, due since 15:50, "waiting for memory: -35 MB free, needs about 190 MB"; finedge-capture and ingest running,
results-light holding the next run-alone turn, the prices still from 10:31 IST and their row "fresh". While the day's closing prices are owed,
listing goes first, takes the run-alone turn itself and a no-promise job steps aside for it; the row says late."""
from datetime import timedelta

import pytest

from finlit.jobs import freshness as fr
from finlit.jobs.due import JobState, close_owed_since, sla_status
from finlit.jobs.registry import FINEDGE_ENDS, Sla, build_jobs
from finlit.jobs.supervisor import Running
from jobs_fakes import ist

from test_jobs_supervisor import audit, bulk, light, make, settle

NOW = ist(2026, 12, 24, 17, 5)              # Thursday
FROZEN = ist(2026, 12, 24, 10, 32)
IDLE = 355                                  # the live idleFreeMb


def listing():
    return light("listing", 6, weight_mb=190, interval_min=30, interval_market=True, daily_at=(15, 50), owns=("quotes", "ticker"),
                 sla=Sla("hours", 6, market_hours=1.0))


def results_light():
    return light("results-light", 2, weight_mb=160, interval_min=55, sla=Sla("active", 2.0), active_hours=(8, 23), owns=("results",))


def capture():
    return audit("finedge-capture", 90, weight_mb=180, resumable=True, max_runtime_min=55, due_by=FINEDGE_ENDS, first_off_market=True)


def ingest():
    return bulk("ingest", 20, weight_mb=200, resumable=True, sla=Sla("hours", 26), max_runtime_min=90)


async def _live(jobs, running, listing_ok=FROZEN, free=0, now=NOW):
    sup, clock = make(jobs, now=now, free=free)
    for j in jobs:
        ok = {"listing": listing_ok, "results-light": now - timedelta(hours=2.3)}.get(j.name, now - timedelta(hours=1))
        await sup.state.save(JobState(job=j.name, first_seen_at=now - timedelta(days=30), last_attempt_at=ok, last_success_at=ok))
    t = now.timestamp()
    sup._idle_free = [(t - 3600 + 60 * i, IDLE) for i in range(30)]
    for i, n in enumerate(running, 1):
        sup.running[n] = Running(job=sup.jobs[n], run_id=i, handle=sup.runner.start(sup.jobs[n]), started=now - timedelta(minutes=8), attempt=1)
    return sup, clock


def _st(ok):
    return JobState(job="listing", last_success_at=ok, first_seen_at=ist(2026, 11, 1, 9, 0))


@pytest.mark.parametrize("ok,now,owed", [
    (FROZEN, ist(2026, 12, 24, 15, 45), False),                       # the closing run is not due yet; yesterday's is long done
    (FROZEN, NOW, True),
    (ist(2026, 12, 24, 15, 52), NOW, False),                          # it has run
    (FROZEN, ist(2026, 12, 25, 2, 0), True),                          # through the night
    (ist(2026, 12, 18, 10, 32), ist(2026, 12, 20, 12, 0), True),      # and the weekend: Friday's close on a Sunday
    (ist(2026, 12, 18, 15, 52), ist(2026, 12, 20, 12, 0), False),
    (FROZEN, ist(2026, 12, 28, 10, 0), False),                        # the next open: the market-hours promise takes over
])
def test_when_the_closing_prices_are_owed(ok, now, owed):
    assert (close_owed_since(listing(), _st(ok), now) is not None) is owed


def test_quotes_and_listing_owe_closing_prices_and_listing_is_late_an_hour_after_their_time():
    real = {j.name: j for j in build_jobs({})}
    assert [n for n, j in real.items() if close_owed_since(j, JobState(job=n), NOW) is not None] == ["quotes", "listing"]
    midday = _st(ist(2026, 12, 24, 14, 55))                           # inside its 6-hour promise all evening before this rule
    assert not sla_status(real["listing"], midday, ist(2026, 12, 24, 16, 40)).breached
    assert sla_status(real["listing"], midday, ist(2026, 12, 24, 16, 55)).breached
    assert not sla_status(real["listing"], _st(ist(2026, 12, 24, 15, 52)), ist(2026, 12, 24, 21, 0)).breached


async def test_the_closing_run_takes_the_turn_before_results_light_and_the_capture_steps_aside():
    """The live case once ingest has finished."""
    sup, clock = await _live([listing(), results_light(), capture()], ["finedge-capture"])
    plan = await sup.plan()
    assert plan.close_owed == ["listing"] and plan.alone == "listing", plan.blocked
    assert "listing needs the memory to itself" in plan.blocked["results-light"]
    assert [r.job.name for r in sup._alone_yields(plan, NOW)] == ["finedge-capture"]


async def test_a_running_job_with_a_promise_is_never_stopped_for_it():
    sup, clock = await _live([listing(), ingest(), capture()], ["ingest", "finedge-capture"])
    plan = await sup.plan()
    assert plan.alone == "listing" and sup._alone_yields(plan, NOW) == []


async def test_the_closing_run_starts_and_then_the_others_have_their_turns():
    sup, clock = await _live([listing(), results_light(), capture()], ["finedge-capture"])
    for _ in range(8):
        if "listing" in sup.running:
            break
        await settle(sup, clock, 60)
        h = sup.runner.of("finedge-capture")
        if h.terminated and h.rc is None:
            h.finish(-15)
            sup.resources.free_mb = 100                               # less than its weight: it runs alone all the same
    assert "listing" in sup.running, (await sup.plan()).blocked
    sup.runner.of("listing").finish(0)
    sup.resources.free_mb = IDLE
    await settle(sup, clock, 60)
    assert (await sup.plan()).close_owed == [] and "results-light" in sup.runner.started


async def test_once_the_closing_prices_are_in_the_old_order_holds():
    sup, clock = await _live([listing(), results_light(), capture()], ["finedge-capture"], listing_ok=ist(2026, 12, 24, 15, 52))
    plan = await sup.plan()
    assert plan.close_owed == [] and plan.alone == "results-light"
    assert sup._alone_yields(plan, NOW) == []                         # the overdue capture keeps its slice off market hours, as before


@pytest.mark.parametrize("taken,now,status", [
    ((10, 31), (15, 31), "late"), ((10, 31), (15, 38), "late"), ((10, 31), (17, 5), "late"), ((10, 31), (18, 29), "late"), ((10, 31), (19, 0), "late"),
    ((15, 20), (15, 40), "fresh"), ((15, 20), (16, 49), "fresh"), ((15, 20), (16, 50), "late"), ((15, 52), (17, 5), "fresh"),
])
def test_prices_frozen_since_the_morning_are_not_fresh_after_the_close(taken, now, status):
    at = ist(2026, 12, 24, *now)
    d = fr.judge_quotes(ist(2026, 12, 24, *taken), at, None, fr.effective_expected(at, None))
    assert d.status == status and d.expected == "taken after the 2026-12-24 close"


def test_before_the_open_yesterdays_close_is_still_fresh():
    at = ist(2026, 12, 24, 8, 30)
    assert fr.judge_quotes(ist(2026, 12, 23, 15, 52), at, None, fr.effective_expected(at, None)).status == "fresh"


# ---- 25 Dec 2026, 10:19 to 10:55 IST: with #2573 live, quotes (last run 09:31) still waited while score took the run-alone turn ----
MARKET = ist(2026, 12, 24, 10, 19)


def quotes():
    return light("quotes", 4, weight_mb=220, interval_min=1, interval_idle_min=15, interval_market=True, daily_at=(15, 47), owns=("quotes",),
                 catchup=False)


async def _morning(quotes_min_ago, listing_min_ago):
    score = bulk("score", 40, weight_mb=260, sla=Sla("hours", 30), max_runtime_min=60)
    sup, clock = await _live([quotes(), listing(), score], [], free=64, now=MARKET)
    for n, m in (("quotes", quotes_min_ago), ("listing", listing_min_ago), ("score", 3 * 24 * 60)):
        at = MARKET - timedelta(minutes=m)
        await sup.state.save(JobState(job=n, first_seen_at=MARKET - timedelta(days=30), last_attempt_at=at, last_success_at=at))
    return sup


async def test_in_market_hours_stale_quotes_take_the_turn_even_when_they_could_fit_later():
    sup = await _morning(48, 4)
    plan = await sup.plan()
    assert "score" in plan.starved and plan.alone == "quotes", plan.blocked
    assert "quotes needs the memory to itself" in plan.blocked["score"]


async def test_current_prices_leave_the_turn_to_the_starved_job():
    sup = await _morning(5, 4)
    assert (await sup.plan()).alone == "score"


async def test_after_the_close_listing_then_quotes_take_their_turns():
    sup, clock = await _live([listing(), quotes(), results_light()], [])
    await sup.state.save(JobState(job="quotes", first_seen_at=NOW - timedelta(days=30), last_attempt_at=FROZEN, last_success_at=FROZEN))
    plan = await sup.plan()
    assert set(plan.close_owed) == {"quotes", "listing"} and plan.alone == "listing"          # past its promise: first
    await sup.state.save(JobState(job="listing", first_seen_at=NOW - timedelta(days=30), last_attempt_at=NOW, last_success_at=NOW))
    assert (await sup.plan()).alone == "quotes"


async def test_late_listing_in_market_hours_takes_the_turn_before_the_starved_job():
    """25 Dec 2026, 12:38 IST: listing (last run 10:15) waited for 190 MB to be free at the moment while one job after another took the turn."""
    sup = await _morning(5, 143)
    plan = await sup.plan()
    assert plan.late_due == ["listing", "score"] and "score" in plan.starved
    assert plan.alone == "listing" and "listing needs the memory to itself" in plan.blocked["score"], plan.blocked


async def test_when_both_prices_are_behind_only_one_takes_the_turn_and_no_other_job_does():
    sup = await _morning(48, 143)
    plan = await sup.plan()
    assert plan.alone in ("quotes", "listing") and "needs the memory to itself" in plan.blocked["score"]
    other = ({"quotes", "listing"} - {plan.alone}).pop()
    assert plan.blocked[other].startswith("waiting for memory")
