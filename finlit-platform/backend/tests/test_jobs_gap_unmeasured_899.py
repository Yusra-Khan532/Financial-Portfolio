"""23 Dec 2026 (for #899, the coordinator from the live table at 00:01 UTC): kpi-registry and company-mix (light, measured peak 86 MB, declared
180) waited all night behind one run-alone turn after another (rebuild-metrics, data-shadow, backfill-history, concalls, etf) with "this job's run
time is not measured yet": they had one good run each since their new readers, and the gap rule lets a light job in only when its run time is
known to end before the gap does (resources.runtime_s needs 3 runs; no guess). A job's own hard limit is not a guess: the watchdog stops it at
max_runtime_min whatever happens. So a light job with no measured run time yet is bounded by that limit: it goes in the gap when the limit ends
before the gap ends and its weight fits in the memory free now, exactly as a measured one. The run-alone job keeps its turn and its memory; the
fair turn is untouched; once a job has 3 runs its measured time decides, as before."""
from finlit.jobs.supervisor import ALONE_SETTLE_S

from test_jobs_alone_backfill_899 import _setup as _backfill_setup
from test_jobs_supervisor import light, make


async def _setup(long_rt, small_mb=60):
    """long (bulk) runs; heavy (light, 300 MB) holds the run-alone turn waiting for it; small (light) has NO measured run time and a 15-minute limit."""
    import test_jobs_alone_backfill_899 as base
    real_light = base.light

    def light15(name, prio=10, **kw):
        if name == "small":
            kw.setdefault("max_runtime_min", 15)
        return real_light(name, prio, **kw)
    base.light = light15
    try:
        sup, clock = await _backfill_setup(small_rt=None, long_rt=long_rt, small_mb=small_mb)
    finally:
        base.light = real_light
    return sup, clock


async def test_an_unmeasured_light_job_goes_in_when_its_own_limit_ends_before_the_running_jobs():
    sup, _ = await _setup(long_rt=3600.0)                         # long ends in 39 minutes; small's limit is 15
    assert sup.runner.started == ["long", "small"]
    assert "runs alone; long first finish" in (await sup.state.load_all())["heavy"].state_reason   # heavy keeps its turn


async def test_not_when_its_limit_would_outlast_the_running_jobs():
    sup, _ = await _setup(long_rt=1800.0)                         # long ends in 9 minutes: a 15-minute limit could outlast it
    assert sup.runner.started == ["long"]
    reason = (await sup.state.load_all())["small"].state_reason
    assert "not measured yet" in reason and "limit" in reason and "the running jobs are expected to end in" in reason


async def test_not_when_its_weight_does_not_fit_the_free_memory():
    sup, _ = await _setup(long_rt=3600.0, small_mb=210)           # more than the 200 MB free
    assert sup.runner.started == ["long"]
    assert "MB free" in (await sup.state.load_all())["small"].state_reason


async def test_a_measured_job_is_decided_by_its_measured_time_as_before():
    sup, _ = await _backfill_setup(small_rt=3000.0)               # measured 50 minutes, long ends in 39: no gap, whatever its limit
    assert sup.runner.started == ["long"]
    sup, _ = await _backfill_setup(small_rt=60.0)                 # measured 1 minute: in, as before
    assert sup.runner.started == ["long", "small"]


async def test_in_the_settle_nothing_longer_than_the_wait_goes_in():
    # heavy's own wait (nothing running): the gap is at most ALONE_IDLE_START_S; a job bounded only by a 15-minute limit never fits it
    sup, clock = make([light("heavy", 5, weight_mb=300), light("small", 10, weight_mb=100, max_runtime_min=15)], free=200)
    sup.runtimes, sup._weights_mono = {}, clock.now().timestamp()
    await sup.step()
    assert sup.runner.started == []
    reason = (await sup.state.load_all())["small"].state_reason
    assert "not measured yet" in reason and "the wait ends in" in reason
    assert ALONE_SETTLE_S > 0
