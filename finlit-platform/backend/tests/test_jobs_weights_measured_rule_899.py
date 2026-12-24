"""23 Dec 2026 (for #899; MEM's measured numbers and the coordinator's decision at 22:49 UTC): the gate weighed every job at max(declared,
p95 x 1.1), so a stale declared floor could never come down (sectors 450 against a p95 of 206, world-cluster 330 against 260), and while one ran
nothing fitted beside it. Now:
(a) once a job has WEIGHT_TRUST_RUNS (20) measured runs in WEIGHT_DAYS, its weight is what it measured: the larger of p95 x 1.1 and its largest
    recorded peak (out-of-memory runs included, their peak a lower bound), so it is never below a real peak; the declared weight is only the
    cold-start default. A job's documented real-size peak (Job.peak_floor_mb: sectors 364 MB, lab-rsi 287 MB, own-embed 312 MB in batches of 4, 18 Dec) stays a floor.
(b) under 20 runs, max(declared, p95 x 1.1) as before;
(c) during a run-alone turn, a job of any class but bulk whose weight fits the memory free now and whose run is done before the turn's wait
    would end goes in the gap (it was light jobs only), so a 650 MB claim waiting on sectors no longer holds an audit or medium job back.
Nothing is stopped, shortened or skipped, and the cap (the container's size) still holds."""
from datetime import timedelta

import pytest

from finlit.jobs import resources
from finlit.jobs.registry import build_jobs
from finlit.jobs.resources import WEIGHT_TRUST_RUNS, Weight, calibrate, effective_weight


def test_twenty_measured_runs_set_the_weight_even_below_a_stale_declared_floor():
    peaks = [190.0] * 18 + [206.0, 210.0]                                     # world-cluster-like: 20 runs, p95 206, largest 210
    w = effective_weight(450, peaks)
    assert WEIGHT_TRUST_RUNS == 20
    assert (w.mb, w.source, w.declared_mb, w.runs) == (230, "measured", 450, 20)   # 206 x 1.1 = 226.6 -> 230, above the largest peak 210


def test_under_twenty_runs_the_declared_weight_is_still_the_floor():
    w = effective_weight(450, [190.0] * 19)
    assert (w.mb, w.source) == (450, "declared")


def test_never_below_the_largest_recorded_peak_out_of_memory_runs_included():
    w = effective_weight(450, [100.0] * 19 + [380.0])                         # one run (an OOM kill's recorded peak) at 380: p95 is 100
    assert w.mb == 380 and w.source == "measured"
    assert effective_weight(450, [100.0] * 19 + [383.0]).mb == 390            # rounded up to the next 10 MB


def test_a_documented_real_size_peak_stays_a_floor():
    w = effective_weight(450, [190.0] * 20, peak_floor_mb=364)
    assert w.mb == 370 and w.source == "measured"                             # never below the 364 MB a real-size run took
    live = {j.name: j for j in build_jobs()}
    assert live["sectors"].peak_floor_mb == 364 and live["lab-rsi"].peak_floor_mb == 287 and live["own-embed"].peak_floor_mb == 312
    assert all(j.peak_floor_mb is None or j.peak_floor_mb <= j.weight_mb for j in live.values())   # a floor is a measured peak, never above the declared


def test_the_cap_still_holds():
    w = effective_weight(250, [900.0] * 20, cap_mb=800)
    assert (w.mb, w.capped) == (800, True)


def test_calibrate_passes_each_jobs_floor():
    out = calibrate({"sectors": 450, "quiet": 80}, {"sectors": [190.0] * 20}, 800, floors={"sectors": 364})
    assert out["sectors"].mb == 370 and out["quiet"] == Weight(80, "declared", 80)


# ------------------------------------------------------------------------------------------------ (c) the gap is not for light jobs only
@pytest.mark.asyncio
async def test_an_audit_job_that_fits_and_ends_in_time_goes_in_the_gap_of_a_run_alone_wait():
    from finlit.jobs.registry import Job, Sla
    from test_jobs_supervisor import make
    sectors = Job("sectors", ("sectors",), cls="bulk", priority=13, weight_mb=200, max_runtime_min=90)
    claim = Job("ai-h2h-check", ("ai-h2h-check",), cls="light", priority=40, weight_mb=650, interval_min=30, sla=Sla("hours", 4))
    export = Job("finedge-export", ("export",), cls="audit", priority=88, weight_mb=150, max_runtime_min=55, interval_min=30, sla=Sla("none"))
    sup, clock = make([sectors, claim, export], free=900)
    await _not_due(sup, "ai-h2h-check", "finedge-export")
    await sup.step()
    assert sup.runner.started == ["sectors"]
    await _due(sup, "ai-h2h-check", "finedge-export")
    sup.resources.free_mb = 400                                                # sectors runs: 400 MB free, the claim (650) must wait for it
    sup._idle_free = [(sup.clock.now().timestamp() - 3600, 425)]               # the live host: at most 425 MB free with nothing running
    sup.runtimes = {"sectors": 70 * 60.0, "finedge-export": 20 * 60.0}         # sectors runs about 70 min; the export about 20
    clock.advance(minutes=2)
    plan = await sup.plan()
    assert plan.alone == "ai-h2h-check"
    assert "finedge-export" in [j.name for j in plan.start], plan.blocked.get("finedge-export")   # fits (150 of the free) and ends before sectors
    assert "only light jobs" not in (plan.blocked.get("finedge-export") or "")


@pytest.mark.asyncio
async def test_a_bulk_job_still_never_goes_in_the_gap_and_one_that_would_not_end_in_time_waits():
    from finlit.jobs.registry import Job, Sla
    from test_jobs_supervisor import make
    sectors = Job("sectors", ("sectors",), cls="bulk", priority=13, weight_mb=200, max_runtime_min=90)
    claim = Job("ai-h2h-check", ("ai-h2h-check",), cls="light", priority=40, weight_mb=650, interval_min=30, sla=Sla("hours", 4))
    slow = Job("finedge-export", ("export",), cls="audit", priority=88, weight_mb=150, max_runtime_min=55, interval_min=30, sla=Sla("none"))
    sup, clock = make([sectors, claim, slow], free=900)
    await _not_due(sup, "ai-h2h-check", "finedge-export")
    await sup.step()
    assert sup.runner.started == ["sectors"]
    await _due(sup, "ai-h2h-check", "finedge-export")
    sup.resources.free_mb = 300
    sup._idle_free = [(sup.clock.now().timestamp() - 3600, 425)]
    sup.runtimes = {"sectors": 10 * 60.0, "finedge-export": 50 * 60.0}         # sectors ends in about 10 min; the export would need 50
    clock.advance(minutes=2)
    plan = await sup.plan()
    assert "finedge-export" not in [j.name for j in plan.start]                # it would delay the claim: it waits


async def _not_due(sup, *names):
    from finlit.jobs.due import JobState
    now = sup.clock.now()
    for n in names:
        await sup.state.save(JobState(job=n, first_seen_at=now - timedelta(days=3), last_attempt_at=now, last_success_at=now))


async def _due(sup, *names):
    from finlit.jobs.due import JobState
    now = sup.clock.now()
    for n in names:
        await sup.state.save(JobState(job=n, first_seen_at=now - timedelta(days=3), last_attempt_at=now - timedelta(hours=5),
                                      last_success_at=now - timedelta(hours=5)))
