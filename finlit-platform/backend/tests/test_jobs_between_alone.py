"""18 Dec 2026 (the owner, through the coordinator): light jobs go in the gap while a run-alone job waits for memory, when they fit in the memory
free now and are done before that wait would end; the run-alone job waits at most one cycle more, and nothing is skipped or weakened."""
from finlit.jobs.resources import runtime_s
from finlit.jobs.supervisor import ALONE_SETTLE_S

from test_jobs_supervisor import light, make, settle


def test_run_time_is_the_p95_of_good_runs_plus_ten_percent_and_never_a_guess():
    assert runtime_s([10, 20]) is None and runtime_s([]) is None
    assert runtime_s([60, 70, 80, 90, 100]) == 100 * 1.1


async def test_a_short_light_job_goes_in_the_gap_and_the_heavy_one_still_starts_on_time():
    sup, clock = make([light("heavy", 5, weight_mb=300), light("small", 10, weight_mb=100)], free=200)
    sup.runtimes, sup._weights_mono = {"small": 60.0}, clock.now().timestamp()     # as if read from job_runs just now
    await sup.step()
    assert sup.runner.started == ["small"]                                       # heavy (300 MB, never free) waits; small fits and is done in time
    st = await sup.state.load_all()
    assert st["heavy"].state == "waiting" and "runs alone" in st["heavy"].state_reason
    await settle(sup, clock, 61)                                                 # the next decision, small still running
    assert "small (let in while it waits) first finish" in (await sup.state.load_all())["heavy"].state_reason
    sup.runner.of("small").finish(0)
    await settle(sup, clock, 61)
    assert sup.runner.started == ["small"]                                       # heavy's wait goes on from where it began, not from zero
    await settle(sup, clock, ALONE_SETTLE_S - 122)
    assert sup.runner.started == ["small", "heavy"]                              # on time: the gap job cost it nothing


async def test_the_heavy_job_waits_at_most_one_cycle_more_when_a_gap_job_overruns():
    sup, clock = make([light("heavy", 5, weight_mb=300), light("small", 10, weight_mb=100)], free=200)
    sup.runtimes, sup._weights_mono = {"small": 500.0}, clock.now().timestamp()
    await sup.step()
    assert sup.runner.started == ["small"]
    await settle(sup, clock, ALONE_SETTLE_S + 30)                                # small overran its measured time: heavy waits for it, nothing new starts
    assert sup.runner.started == ["small"]
    sup.runner.of("small").finish(0)
    await settle(sup, clock, 5)
    assert sup.runner.started == ["small", "heavy"]                              # the very next cycle, no new wait


async def test_no_gap_for_a_job_without_a_measured_time_too_long_too_big_or_not_light():
    for runtimes, weight, why in (({}, 100, "not measured yet"), ({"small": 900.0}, 100, "the wait ends in"), ({"small": 60.0}, 250, "MB free")):
        sup, clock = make([light("heavy", 5, weight_mb=300), light("small", 10, weight_mb=weight)], free=200)
        sup.runtimes, sup._weights_mono = runtimes, clock.now().timestamp()
        await sup.step()
        assert sup.runner.started == []
        assert why in (await sup.state.load_all())["small"].state_reason
