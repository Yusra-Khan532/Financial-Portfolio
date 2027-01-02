"""22 Dec 2026 (for #899, the coordinator's decisions (1) at 02:33 UTC and (4) at 02:42 UTC): until FinEdge ends (26 Dec 23:59 IST), in every hour
from 15:45 to 09:00 IST every day (the coordinator's choice (A): 09:00-15:45 keeps the usual rules every day, holidays and weekends included, so
launch day's own jobs run) finedge-capture goes first (Job.first_off_market): before the run-alone claim, the starved jobs and the other batch
jobs. Still before it: the live prices, a job past an active promise, a job past a market-facing promise (rule (a)), members' daily-data jobs
past their promise (CAPTURE_YIELDS_TO), data-shadow when due, the sector job's own hours, and the memory gate. After FinEdge ends nothing
changes: the rule ends by date, with no switch."""
from datetime import timedelta

from finlit.jobs.due import JobState
from finlit.jobs.registry import FINEDGE_ENDS, Sla, build_jobs
from finlit.jobs.supervisor import Supervisor

from test_jobs_finedge_due_by import NIGHT, capture as _capture
from test_jobs_late_before_due_by_899 import listing
from test_jobs_supervisor import NOON, bulk, make


def capture(**kw):
    return _capture(first_off_market=True, **kw)


def test_the_hours_are_15_45_to_09_00_every_day_until_finedge_ends():
    import dataclasses
    from jobs_fakes import ist
    j = dataclasses.replace(capture(), due_by=FINEDGE_ENDS)
    f = Supervisor._off_market_first
    assert f(j, ist(2026, 12, 22, 15, 45)) and f(j, ist(2026, 12, 23, 0, 30)) and f(j, ist(2026, 12, 23, 8, 59))
    assert not f(j, ist(2026, 12, 23, 9, 0)) and not f(j, ist(2026, 12, 24, 15, 44))                 # a weekday's day hours: as before
    assert not f(j, ist(2026, 12, 25, 11, 0)) and not f(j, ist(2027, 1, 22, 12, 0))                 # the holiday and Saturday by day: as before
    assert f(j, ist(2026, 12, 25, 20, 0)) and f(j, ist(2027, 1, 22, 23, 58))                         # their evenings, to the end
    assert not f(j, ist(2027, 1, 23, 0, 0)) and not f(j, ist(2027, 1, 24, 2, 0))                   # FinEdge has ended: gone, no switch
    live = {x.name: x for x in build_jobs()}
    assert live["finedge-capture"].first_off_market and live["finedge-capture"].due_by == FINEDGE_ENDS == "2027-01-22T23:59:00+05:30"
    assert [n for n, x in live.items() if x.first_off_market] == ["finedge-capture", "finedge-export"]   # the export too since 23 Dec (#899: 62 h unrun)
    from finlit.jobs.supervisor import CAPTURE_GIVES_WAY, CAPTURE_YIELDS_TO
    assert set(CAPTURE_YIELDS_TO) <= set(live) and set(CAPTURE_GIVES_WAY) <= set(live)                # every name is a real job
    assert CAPTURE_YIELDS_TO == ("ingest", "score", "prism", "portfolios", "presets", "score-mf", "mf", "indices", "macro", "flows",
                                 "company-docs")                                                    # pinned: company-docs added 22 Dec (coordinator)
    assert CAPTURE_GIVES_WAY == ("data-shadow",)


async def _night_with_a_starved_run_alone_job(now, free=100):
    stress = bulk("stress", 43, weight_mb=500, resumable=True, sla=Sla("hours", 30))
    sup, clock = make([stress, capture()], free=free, now=now)
    await sup.state.save(JobState(job="stress", first_seen_at=now - timedelta(days=5), last_attempt_at=now - timedelta(hours=40),
                                  last_success_at=now - timedelta(hours=40)))               # long starved, past its 30-hour promise
    await sup.state.save(JobState(job="finedge-capture", first_seen_at=now - timedelta(days=10), last_attempt_at=now - timedelta(minutes=30),
                                  last_success_at=now - timedelta(minutes=30)))
    return sup, clock


async def test_inside_the_window_the_capture_goes_before_a_starved_run_alone_job():
    """Fails without the window: the job starved longest (stress, 40 hours) took the run-alone turn first."""
    sup, clock = await _night_with_a_starved_run_alone_job(NIGHT + timedelta(hours=1))
    plan = await sup.plan()
    assert plan.night_first == ["finedge-capture"]
    assert plan.alone == "finedge-capture"                                                  # it needs its memory to itself: the turn is its
    assert plan.blocked["stress"].startswith("waiting: finedge-capture needs the memory to itself")


async def test_in_market_hours_nothing_changes():
    sup, clock = await _night_with_a_starved_run_alone_job(NOON)                                    # Friday 12:00 IST: market hours
    # 24 Dec 2026: a server with room for stress (500 MB), so the market-hours heavy-job rule (it waits for the close when heavier than the
    # server's MemAvailable: tests/test_jobs_market_hours_heavy_defer_899.py) does not decide here; this test is about the capture's window
    sup.resources.host_available_mb = lambda: 900
    plan = await sup.plan()
    assert plan.night_first == [] and plan.alone == "stress"


async def test_a_late_market_facing_job_still_goes_first_inside_the_window():
    sup, clock = make([listing(), capture()], free=200, now=NIGHT + timedelta(hours=1))
    await sup.state.save(JobState(job="listing", first_seen_at=NIGHT - timedelta(days=5), last_attempt_at=NIGHT - timedelta(hours=7),
                                  last_success_at=NIGHT - timedelta(hours=7)))
    await sup.state.save(JobState(job="finedge-capture", first_seen_at=NIGHT - timedelta(days=10), last_attempt_at=NIGHT - timedelta(minutes=30),
                                  last_success_at=NIGHT - timedelta(minutes=30)))
    plan = await sup.plan()
    assert plan.demoted == ["finedge-capture"] and plan.night_first == []                   # rule (a) wins inside the window too
    assert plan.blocked["finedge-capture"].startswith("waiting: listing is late and needs the memory first")


async def test_in_capture_hours_a_late_daily_data_job_goes_first_but_not_by_day():
    from test_jobs_supervisor import light as _light
    ingest = bulk("ingest", 20, weight_mb=250, resumable=True, sla=Sla("hours", 26))
    for at, demoted in ((NIGHT + timedelta(hours=1), ["finedge-capture"]), (NOON, [])):
        sup, clock = make([ingest, capture()], free=200, now=at)
        await sup.state.save(JobState(job="ingest", first_seen_at=at - timedelta(days=5), last_attempt_at=at - timedelta(hours=27),
                                      last_success_at=at - timedelta(hours=27)))
        await sup.state.save(JobState(job="finedge-capture", first_seen_at=at - timedelta(days=10), last_attempt_at=at - timedelta(minutes=30),
                                      last_success_at=at - timedelta(minutes=30)))
        plan = await sup.plan()
        assert plan.demoted == demoted, at


async def test_data_shadow_goes_before_the_capture_when_due_in_capture_hours():
    from test_jobs_supervisor import audit
    shadow = audit("data-shadow", 89, interval_min=10, sla=Sla("none"), resumable=True, max_runtime_min=45, weight_mb=95, due_by=capture().due_by)
    sup, clock = make([shadow, capture()], free=400, now=NIGHT + timedelta(hours=1))
    for n in ("data-shadow", "finedge-capture"):
        await sup.state.save(JobState(job=n, first_seen_at=NIGHT - timedelta(days=10), last_attempt_at=NIGHT - timedelta(hours=20),
                                      last_success_at=NIGHT - timedelta(hours=20)))
    plan = await sup.plan()
    started = [j.name for j in plan.start]
    assert started[:1] == ["data-shadow"] and "data-shadow" not in plan.demoted                       # the audit lane is its first


async def test_company_docs_past_its_promise_goes_before_the_capture_in_capture_hours():
    """22 Dec 2026 (the coordinator, B7's report: company-docs, 300 MB, waited from 21 Dec 10:21Z, its 30-hour promise 16:21Z): member-facing, past
    its promise it goes before the capture in capture hours (the capture is demoted, with the two-hour guard); before its promise it waits."""
    from test_jobs_supervisor import light
    for late_h, demoted in ((31, ["finedge-capture"]), (20, [])):
        at = NIGHT + timedelta(hours=1)
        docs = light("company-docs", 74, weight_mb=300, resumable=True, sla=Sla("hours", 30))
        sup, clock = make([docs, capture()], free=350, now=at)
        await sup.state.save(JobState(job="company-docs", first_seen_at=at - timedelta(days=5), last_attempt_at=at - timedelta(hours=late_h),
                                      last_success_at=at - timedelta(hours=late_h)))
        await sup.state.save(JobState(job="finedge-capture", first_seen_at=at - timedelta(days=10), last_attempt_at=at - timedelta(minutes=30),
                                      last_success_at=at - timedelta(minutes=30)))
        plan = await sup.plan()
        assert plan.demoted == demoted, late_h
        if demoted:
            assert [j.name for j in plan.start][:1] == ["company-docs"] or plan.alone == "company-docs"
