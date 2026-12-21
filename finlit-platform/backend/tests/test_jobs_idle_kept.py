"""For #881 (21 Dec 2026, the coordinator): the most the jobs container has had free with no job running (the idle readings, IDLE_WINDOW_S) lived
only in the supervisor's memory, so each restart (23:00, 00:54 and 02:20 UTC that night) wiped it, and for a while 200 MB jobs (world-classify,
210 MB) counted as "runs alone" and held every other job behind them. The readings are kept in Redis (IDLE_KEY, expiring with the window) and read
back after a start; without Redis the supervisor starts empty, as before."""
from datetime import timedelta

from finlit.jobs.registry import Sla
from finlit.jobs.supervisor import IDLE_KEY, IDLE_WINDOW_S

from test_jobs_supervisor import NOON, light, make, settle


def classify():
    return light("world-classify", 26, weight_mb=210, interval_min=10, sla=Sla("hours", 2), catchup=False)


async def _watched(sup, clock, free=350, minutes=20):
    """`minutes` decisions with nothing running and `free` MB free"""
    sup.resources.free_mb = free
    for _ in range(minutes):
        await settle(sup, clock, 60)


async def test_a_restart_keeps_the_idle_readings_so_a_210_mb_job_does_not_run_alone():
    """Fails on the old rules: the new supervisor saw only 100 MB free and the 210 MB job counted as run-alone."""
    sup, clock = make([], free=350)                                        # before: the container watched with nothing to run
    await _watched(sup, clock)
    kept = sup.signals.json[IDLE_KEY]
    assert kept and max(f for _, f in kept) == 350 and sup.signals.ttls.get(IDLE_KEY) == int(IDLE_WINDOW_S)
    # the jobs container restarts: a new supervisor, the same Redis, little free right now
    again, _ = make([classify()], now=clock.now(), free=100)
    again.signals = sup.signals
    plan = await again.plan()
    assert again.idle_max_mb() == 350
    assert plan.alone is None and plan.blocked["world-classify"].startswith("waiting for memory: 100 MB free, needs about 210 MB")


async def test_without_kept_readings_the_supervisor_starts_empty_as_before():
    sup, clock = make([classify()], free=100)
    plan = await sup.plan()
    assert sup.idle_max_mb() == 100 and plan.alone == "world-classify"          # the old behaviour: 210 MB > the 100 MB seen


async def test_redis_unreachable_reading_or_writing_falls_back_and_never_stops_a_decision():
    sup, clock = make([classify()], free=100)

    async def boom(*a, **k):
        raise ConnectionError("redis is down")
    sup.signals.get_json = boom
    sup.signals.set_json = boom
    plan = await sup.plan()                                                    # no exception: it decides on its own readings
    assert sup.idle_max_mb() == 100 and plan.alone == "world-classify"
    await settle(sup, clock, 60)                                               # and keeps going


async def test_readings_older_than_the_window_or_unreadable_are_not_used():
    sup, clock = make([classify()], free=100)
    t = NOON.timestamp()
    sup.signals.json[IDLE_KEY] = [[t - IDLE_WINDOW_S - 60, 900], [t - 600, 300]]   # one from 6 h 1 min ago, one from 10 minutes ago
    await sup.plan()
    assert sup.idle_max_mb() == 300
    bad, _ = make([classify()], free=100)
    bad.signals.json[IDLE_KEY] = "not a list of readings"
    await bad.plan()
    assert bad.idle_max_mb() == 100                                            # unreadable: started empty, as before
