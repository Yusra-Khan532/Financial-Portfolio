"""24 Dec 2026 09:20:03Z (14:50 IST, market hours; the coordinator): live main paused finedge-export about two minutes in "for results, which needs
the memory to itself: this job has no time promise, so results does not wait for it" (the 11th pause in 24 hours; no success since 21 Dec 08:47Z,
72 hours). With #2573 a late results run still counted as members' live work (a job past a market-facing promise), so the overdue export still gave
way. Now a late job with a work probe (Job.work_probe: results) counts as members' live work only while its probe says a declared result is
waiting to be read; with nothing waiting the overdue export keeps its slice in market hours too. A probe that cannot be read changes nothing (as
before). quotes, scores-live, listing and the live-price jobs stay members' live work whatever the probe says."""
from datetime import timedelta

from finlit.jobs.due import JobState
from finlit.jobs.registry import FINEDGE_ENDS, Sla, build_jobs
from finlit.jobs.supervisor import Running
from jobs_fakes import ist
from test_jobs_supervisor import audit, light, make

AT = ist(2026, 12, 24, 14, 50)


def results(**kw):
    return light("results", 1, weight_mb=200, max_runtime_min=20, resumable=True, interval_min=25, active_hours=(8, 23), sla=Sla("active", 1.5),
                 owns=("results",), work_probe="results-waiting", **kw)


def export():
    return audit("finedge-export", 88, weight_mb=150, resumable=True, max_runtime_min=55, due_by=FINEDGE_ENDS)


async def _case(results_ok_h, waiting):
    sup, clock = make([results(), export()], now=AT, free=35)
    calls = []

    async def probe():
        calls.append(1)
        if isinstance(waiting, Exception):
            raise waiting
        return waiting
    sup.probes["results-waiting"] = probe
    t = AT.timestamp()
    sup._idle_free = [(t - 3600 + 60 * i, 150) for i in range(30)]
    await sup.state.save(JobState(job="results", first_seen_at=AT - timedelta(days=30), last_success_at=AT - timedelta(hours=results_ok_h),
                                  last_attempt_at=AT - timedelta(hours=results_ok_h)))
    await sup.state.save(JobState(job="finedge-export", first_seen_at=AT - timedelta(days=30), last_success_at=AT - timedelta(hours=72)))
    j = sup.jobs["finedge-export"]
    sup.running["finedge-export"] = Running(job=j, run_id=1, handle=sup.runner.start(j), started=AT - timedelta(minutes=2), attempt=1)
    plan = await sup.plan()
    return plan, [r.job.name for r in sup._alone_yields(plan, AT)], sup, calls


async def test_the_live_case_a_late_results_run_with_nothing_waiting_does_not_stop_the_export():
    """The probe of 09:20:03Z: results 2 h past its last success (late on its 1.5 h promise), nothing waiting to be read. Fails on #2573."""
    plan, ys, sup, _ = await _case(2.0, False)
    assert plan.late_due == ["results"]
    assert not sup._member_live("results", plan, AT)
    assert ys == []                                    # the export keeps its slice; results runs right after it


async def test_a_late_results_run_with_a_result_waiting_is_members_live_work():
    plan, ys, sup, _ = await _case(2.0, True)
    assert sup._member_live("results", plan, AT) and ys == ["finedge-export"]


async def test_an_unreadable_probe_changes_nothing():
    plan, ys, sup, _ = await _case(2.0, RuntimeError("store down"))
    assert sup._member_live("results", plan, AT) and ys == ["finedge-export"]       # as before #2573's successor: late market-facing goes first


async def test_results_inside_its_promise_never_stops_the_export_and_the_probe_is_not_asked():
    plan, ys, sup, calls = await _case(0.5, True)
    assert plan.late_due == [] and ys == [] and calls == []


async def test_live_price_jobs_stay_members_live_work_whatever_any_probe_says():
    quotes = light("quotes", 4, weight_mb=220, interval_min=1, interval_idle_min=15, interval_market=True, owns=("quotes",), catchup=False)
    listing = light("listing", 6, weight_mb=190, interval_min=30, interval_market=True, owns=("quotes", "ticker"), sla=Sla("hours", 6, market_hours=1.0))
    sup, clock = make([quotes, listing, export()], now=AT, free=35)
    plan = await sup.plan()
    assert sup._member_live("quotes", plan, AT) and sup._member_live("listing", plan, AT)


def test_results_has_its_work_probe_in_the_registry():
    from finlit.jobs.probes import build
    jobs = {j.name: j for j in build_jobs({})}
    assert jobs["results"].work_probe == "results-waiting"
    assert "results-waiting" in build(None)


class _Redis:
    def __init__(self, locked):
        self.locked = set(locked)

    async def exists(self, key):
        return 1 if key.split(":")[-1] in self.locked else 0


class _Store:
    def __init__(self, locked):
        self.redis = _Redis(locked)


async def test_waiting_is_the_results_jobs_own_rule(monkeypatch):
    """C2's definition: len(todo) > 0 at the top of refresh_results: a candidate not under results:try:{symbol}."""
    from finlit import results
    seen = {}

    async def cands(store, refresh=True, **kw):
        seen["refresh"] = refresh
        return ["TCS", "INFY"]
    monkeypatch.setattr(results, "candidates", cands)
    assert await results.waiting(_Store(locked=["TCS"])) is True
    assert seen["refresh"] is False                     # the cached declarations: never the forced rebuild the job does
    assert await results.waiting(_Store(locked=["TCS", "INFY"])) is False

    async def none(store, refresh=True, **kw):
        return []
    monkeypatch.setattr(results, "candidates", none)
    assert await results.waiting(_Store(locked=[])) is False


async def test_the_job_and_the_probe_read_one_rule(monkeypatch):
    from finlit import results, worker
    got = {}

    async def cands(store, today=None, max_age_days=4, with_dates=False, refresh=True):
        got.update(refresh=refresh, with_dates=with_dates)
        return [("TCS", None)]
    monkeypatch.setattr(results, "candidates", cands)
    assert await worker.results_candidates(object(), with_dates=True) == [("TCS", None)]
    assert got == {"refresh": True, "with_dates": True}  # the job itself still reads the declarations fresh, as before


# ---- 09:52:48Z (15:22 IST): finedge-export paused 67 s in "for ingest, which is late and waits for memory" (the 12th pause in 24 hours) ----
async def test_the_live_case_a_late_ingest_waiting_for_memory_does_not_stop_the_overdue_export():
    """The probe of 09:52:48Z with the real registry's ingest (bulk, a 26-hour promise on daily prices): late and waiting for memory, it is not
    members' live work, so the export (past NO_PROMISE_DUE_H) keeps its slice. #2573 already covers this; pinned here."""
    real = {j.name: j for j in build_jobs({})}
    at = ist(2026, 12, 24, 15, 22)
    sup, clock = make([real["ingest"], export()], now=at, free=35)
    t = at.timestamp()
    sup._idle_free = [(t - 3600 + 60 * i, 281) for i in range(30)]
    await sup.state.save(JobState(job="ingest", first_seen_at=at - timedelta(days=30), last_success_at=at - timedelta(hours=30),
                                  last_attempt_at=at - timedelta(hours=30)))
    await sup.state.save(JobState(job="finedge-export", first_seen_at=at - timedelta(days=30), last_success_at=at - timedelta(hours=72)))
    j = sup.jobs["finedge-export"]
    sup.running["finedge-export"] = Running(job=j, run_id=1, handle=sup.runner.start(j), started=at - timedelta(seconds=67), attempt=1)
    plan = await sup.plan()
    plan.blocked["ingest"] = "waiting for memory: 35 MB free, needs about 400 MB"      # as live: late and waiting for memory
    if "ingest" not in plan.late_due:
        plan.late_due.append("ingest")
    assert not sup._member_live("ingest", plan, at)
    assert sup._alone_yields(plan, at) == []


async def test_past_its_bound_the_export_gives_way_only_to_members_live_work_every_job_probed():
    """The coordinator's rule (24 Dec 2026, corrected at 10:02Z): in market hours, past NO_PROMISE_DUE_H, the export gives way only to members'
    live work: quotes, scores-live, listing, live-price jobs, a late market-facing job (candles, price-sections, lab-*: what members see), and
    results only with a result waiting. A late job that is not market-facing (ingest, ingest-day, concalls, world-*) never takes its slice. Every
    registry job is probed late at 15:22 IST."""
    real = {j.name: j for j in build_jobs({})}
    at = ist(2026, 12, 24, 15, 22)
    sup, clock = make(list(real.values()), now=at, free=35)
    plan = await sup.plan()
    for name, job in real.items():
        plan.late_due, plan.has_work = [name], {"results": False}
        live = sup._member_live(name, plan, at)
        stale = sup.market_stale_min(job, plan.states.get(name), at) is not None
        always = name in ("quotes", "scores-live") or bool(set(job.owns or ()) & {"quotes", "ticker"}) or stale
        expected = always or (sup._market_facing(job) and not (job.work_probe and plan.has_work.get(name) is False))
        assert live == expected, name
    plan.late_due, plan.has_work = ["results"], {"results": True}
    assert sup._member_live("results", plan, at)          # results with a declared result waiting
    plan.has_work = {"results": False}
    assert not sup._member_live("results", plan, at)      # nothing waiting: the export keeps its slice
    for name in ("ingest", "ingest-day", "concalls"):     # late, not market-facing: never the export's slice
        if name in real:
            plan.late_due, plan.has_work = [name], {}
            assert not sup._member_live(name, plan, at), name
    worlds = [n for n in real if n.startswith("world-")]
    assert worlds
    for n in worlds:
        plan.late_due, plan.has_work = [n], {}
        assert not sup._member_live(n, plan, at), n
    for name in ("candles", "price-sections", "lab-scanner"):   # late and market-facing: what members see goes first (#2535)
        if name in real and sup._market_facing(real[name]):
            plan.late_due, plan.has_work = [name], {}
            assert sup._member_live(name, plan, at), name
