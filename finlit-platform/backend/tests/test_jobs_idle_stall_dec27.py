"""27 Dec 2026, live at 08:56 to 09:00 UTC: nothing of ours running, 34 jobs waiting, and none started. filing-lines (a few seconds long) had ended at
08:56:21; offload-dispatch (170 MB, past its 2-hour promise) said "waiting for memory: 0 MB free, needs about 170 MB", and every job that runs alone
gave way to it ("offload-dispatch is past its promise and needs the memory first").

Since 25 Dec the most a job can get while nothing of ours runs is the BEST reading since a job of ours was last seen running. A job that starts and ends
between two readings is never seen running, so the good reading from before it stayed the best for as long as nothing ran, and nothing ran because of
it. Now it is the best reading of the last ALONE_IDLE_START_S."""
from datetime import timedelta

from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla

from jobs_fakes import ist
from test_jobs_supervisor import bulk, light, make

NOW = ist(2026, 12, 27, 14, 26)


async def _live(frees):
    """The gate's readings minute by minute; each job that starts is done within its minute."""
    jobs = [light("offload-dispatch", 26, weight_mb=170, interval_min=30, sla=Sla("hours", 2)), light("world-gauges", 25, weight_mb=160, interval_min=60, sla=Sla("hours", 6)),
            light("filing-lines", 10, weight_mb=120, interval_min=600, sla=Sla("hours", 24)),
            bulk("technicals", 12, weight_mb=400, interval_min=600, sla=Sla("hours", 30))]
    sup, clock = make(jobs, now=NOW, free=frees[0])
    for name, hours in (("offload-dispatch", 2.1), ("world-gauges", 2.5), ("technicals", 11), ("filing-lines", 25)):
        ran = NOW - timedelta(hours=hours)
        await sup.state.save(JobState(job=name, first_seen_at=NOW - timedelta(days=9), last_attempt_at=ran, last_success_at=ran))
    sup._last_busy = clock.now().timestamp() - 1                                  # a job of ours has just finished
    started_in = {}
    for i, free in enumerate(frees):
        sup.resources.free_mb = free
        before = len(sup.runner.started)
        await sup.step()
        for n in sup.runner.started[before:]:
            started_in[n] = i
        assert len(sup.running) <= 1                                              # each has the server to itself
        for n in list(sup.running):
            sup.runner.of(n).finish(0)
        clock.advance(seconds=61)
    return started_in, await sup.state.load_all()


async def test_a_good_reading_from_before_a_short_job_does_not_stop_the_queue():
    """On the old rule only filing-lines runs, in the first minute, and nothing starts after it for as long as the memory stays low."""
    started, states = await _live([200, 61, 61, 17, 0, 0, 12, 30, 0, 5, 20, 8])
    assert started["filing-lines"] == 0
    assert set(started) == {"filing-lines", "offload-dispatch", "world-gauges", "technicals"}, (started, states["offload-dispatch"].state_reason)
    assert started["offload-dispatch"] <= 3 and started["offload-dispatch"] < started["technicals"]   # soon, and the job past its promise first


async def test_memory_that_is_really_there_is_still_shared_as_before():
    started, _ = await _live([200, 200, 200, 200, 200, 200])
    assert started["filing-lines"] == 0 and started["offload-dispatch"] == 1 and set(started) == {"filing-lines", "offload-dispatch", "world-gauges", "technicals"}
