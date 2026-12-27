"""22 Dec 2026 (for #899, the coordinator from A13's 09:35Z reading on cb14069): nothing running, yet "results" (190 MB, late) held the run-alone
turn and 50 jobs waited behind it. It was in the run-alone settle (ALONE_SETTLE_S, ten minutes): the free memory swung between 1 and 334 MB with
the website's own use, so neither the steady rule (readings within ALONE_STEADY_MB for three minutes) nor the 0 MB rule (at most ALONE_ZERO_MB on
two readings) held, and every run-alone turn began with up to ten idle minutes. On the 2 GB host nearly every job runs alone.

Now, with nothing of ours running for ALONE_IDLE_START_S (one tick, two readings), the run-alone job starts: a job's memory is back the moment its
process ends, and the swings are the website's, not ours, so waiting longer cannot give the job more. Light jobs go in that short wait only when
they are done inside it (the gap while the running jobs finish, #2213, is unchanged).
27 Dec 2026 (for #881): that wait is 15 s, counted from the real end of our last job, still with two readings (tests/test_jobs_short_first_881.py)."""
from finlit.jobs.supervisor import ALONE_IDLE_START_S, ALONE_SETTLE_S

from test_jobs_supervisor import light, make


async def _idle_turn(frees, weight=300):
    big = light("big", 10, weight_mb=weight)
    sup, clock = make([big], free=frees[0])
    sup._idle_free = [(clock.now().timestamp() - 3600, 246)]                    # the most seen free with nothing running: 246 MB (live)
    sup._last_busy = clock.now().timestamp()                                    # a job of ours has just finished
    await sup.step()
    started_at = None
    for i, f in enumerate(frees[1:], 1):
        clock.advance(seconds=61)
        sup.resources.free_mb = f
        await sup.step()
        if sup.runner.started and started_at is None:
            started_at = i
    return sup, started_at


async def test_with_nothing_of_ours_running_for_a_tick_the_run_alone_job_starts_whatever_the_website_does_with_memory():
    assert ALONE_IDLE_START_S == 15.0 < ALONE_SETTLE_S
    sup, at = await _idle_turn([1, 80, 334, 248, 12, 200])                      # the live swings of 09:33-09:38Z
    assert sup.runner.started == ["big"] and at == 1                            # the next tick, not ten minutes later


async def test_right_after_a_job_of_ours_it_still_waits_its_settle():
    big = light("big", 10, weight_mb=300)
    sup, clock = make([big], free=100)
    sup._idle_free = [(clock.now().timestamp() - 3600, 246)]
    sup._last_busy = clock.now().timestamp()
    await sup.step()
    assert sup.runner.started == [] and "starts in" in (await sup.state.load_all())["big"].state_reason
    clock.advance(seconds=10)
    await sup.step()
    assert sup.runner.started == []                                             # 10 s since a job of ours ran: its memory may still be going
    clock.advance(seconds=6)
    await sup.step()
    assert sup.runner.started == ["big"]


async def test_a_light_job_goes_in_the_idle_wait_only_when_it_is_done_inside_it():
    for rt, want in ((10.0, ["small"]), (300.0, [])):
        sup, clock = make([light("heavy", 5, weight_mb=300), light("small", 10, weight_mb=100)], free=200)
        sup.runtimes, sup._weights_mono = {"small": rt}, clock.now().timestamp()
        await sup.step()
        assert sup.runner.started == want, rt                                     # 300 s would hold heavy back: not let in
