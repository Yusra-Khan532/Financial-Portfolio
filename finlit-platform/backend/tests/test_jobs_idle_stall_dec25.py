"""25 Dec 2026, live from 15:01 to past 15:22 UTC: nothing of ours running, 54 jobs waiting, and no job of any kind started. The most the container
had shown free with nothing running in the last six hours was 361 MB (one reading), so every job of 130 to 360 MB counted as one that fits beside
others and waited for its weight to be free at that moment ("waiting for memory: 62 MB free, needs about 160 MB"). The website had grown since, and
with nothing running the gate read 0 to 83 MB, minute after minute. The jobs above 361 MB may run alone, but they gave way to concalls (290 MB), which
was late and itself waiting. Nothing could start until the 361 MB reading was six hours old.

Now, once nothing of ours has run for ALONE_IDLE_START_S (two readings or more), the most a job can get is what was free in that time, not the best
moment of the last six hours: a job that needs more takes the run-alone turn, one at a time, as the bigger jobs already did."""
from datetime import timedelta

from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla

from jobs_fakes import ist
from test_jobs_supervisor import audit, bulk, light, make

NOW = ist(2026, 12, 25, 20, 33)

LIVE = [62, 27, 27, 83, 48, 39, 48, 17, 47, 49, 57, 9, 30, 4, 39, 0, 52, 62, 27, 40]      # the gate's readings, 15:03 to 15:20 UTC (MemAvailable - 250)


async def _live(frees, minutes):
    jobs = [light("world-gauges", 25, weight_mb=160, interval_min=120, sla=Sla("hours", 6)), light("world-cluster", 26, weight_mb=290, interval_min=120, sla=Sla("hours", 2)),
            bulk("basket-changes", 45, weight_mb=400, interval_min=600, sla=Sla("hours", 30)), bulk("concalls", 49, weight_mb=290, interval_min=600, sla=Sla("hours", 12)),
            audit("coverage", 62, weight_mb=160, interval_min=600, sla=Sla("hours", 30))]
    sup, clock = make(jobs, now=NOW, free=frees[0])
    for name, hours in (("world-gauges", 3), ("world-cluster", 4), ("basket-changes", 12), ("concalls", 12.2), ("coverage", 78)):
        ran = NOW - timedelta(hours=hours)
        await sup.state.save(JobState(job=name, first_seen_at=NOW - timedelta(days=9), last_attempt_at=ran, last_success_at=ran))
    t = clock.now().timestamp()
    sup._idle_free, sup._last_busy = [(t - 5400, 361)], t - 1                     # the one good reading; a job of ours has just finished
    order, beside = [], 0
    for i in range(minutes):
        sup.resources.free_mb = frees[i % len(frees)]
        await sup.step()
        order, beside = list(sup.runner.started), max(beside, len(sup.running))
        for n in list(sup.running):                                               # each job is done within the minute
            sup.runner.of(n).finish(0)
        clock.advance(seconds=61)
    return sup, order, beside


async def test_the_queue_moves_one_job_at_a_time_when_the_memory_seen_earlier_does_not_come_back():
    """On the old rule no job starts in these twenty minutes, nor in the hours after."""
    sup, order, beside = await _live(LIVE, 20)
    assert set(order) == {"world-gauges", "world-cluster", "concalls", "coverage", "basket-changes"}, (order, (await sup.state.load_all())["coverage"].state_reason)
    assert beside == 1                                                            # each has the server to itself


async def test_a_job_that_fits_what_is_really_free_still_starts_at_once():
    sup, order, _ = await _live([300], 1)                                          # 300 MB free now: nothing waits for a turn
    assert len(order) == 1


async def test_right_after_a_job_of_ours_the_earlier_reading_still_counts():
    """One low reading just after a job ended is not the whole picture yet: the job still waits for its weight, as before."""
    sup, order, _ = await _live([62], 1)
    assert order == [] and (await sup.state.load_all())["coverage"].state_reason.startswith("waiting")
