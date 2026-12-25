"""24 Dec 2026 (for #899; the coordinator after the 08:29:20 UTC stall): presets (800 MB measured, p95 769) started at 13:57 IST on a freshness force,
in market hours, on a host with about 272 MB available beside a website holding about 410 MB. Its own memory pushed the website into swap (web swap
462 of 500 MB, swap-in 1,725 pages/s, memory pressure "full" 90.7%) and /api/health missed an answer. The minute before it started was calm, so a
host-calm check before the start could not have caught it. The rule: in market hours (09:15-15:30 IST) a long job too big to share the container
heavier than the server's MemAvailable does not START, whatever made it due; it starts at the close (the session bounds the wait, at most 6 h 15
min; the coordinator: no "late enough" exception in market hours, since that is exactly today's case). The sector build in its own hours, a late
market-facing job (#2535) and every light job are unchanged; outside market hours nothing changes; nothing running is stopped."""
from datetime import timedelta

import pytest

from finlit.jobs import supervisor as S
from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla
from jobs_fakes import ist
from test_jobs_supervisor import bulk, light, make

pytestmark = pytest.mark.asyncio
STALL = ist(2026, 12, 24, 13, 57)            # 08:27 UTC, Thursday, market open
CLOSE = ist(2026, 12, 24, 15, 31)            # after the close
IDLE = 281


def presets():
    return bulk("presets", 30, weight_mb=800, sla=Sla("hours", 30), max_runtime_min=40)


async def _seen(sup, now, mb=IDLE):
    t = now.timestamp()
    sup._idle_free = [(t - 3600 + 60 * i, mb) for i in range(30)]


async def _state(sup, name, now, ok_h):
    await sup.state.save(JobState(job=name, first_seen_at=now - timedelta(days=30), last_status="ok",
                                  last_attempt_at=now - timedelta(hours=ok_h), last_success_at=now - timedelta(hours=ok_h)))


def _host(sup, mb):
    sup.resources.host_available_mb = lambda: mb


async def test_in_market_hours_a_job_too_big_to_share_waits_for_the_close():
    """Today's case: 08:27 UTC, presets 800 MB, the server with 272 MB available."""
    sup, _ = make([presets()], now=STALL, free=IDLE)
    _host(sup, 272)
    await _seen(sup, STALL)
    await _state(sup, "presets", STALL, 30.02)            # just past its 30-hour promise, as live
    plan = await sup.plan()
    assert plan.verdicts["presets"].due
    assert "presets" not in [j.name for j in plan.start]
    why = plan.blocked["presets"]
    assert why.startswith("waiting for the close") and "15:30 IST" in why and "800" in why and "272" in why


async def test_after_the_close_it_starts_as_before():
    """10:01 UTC (15:31 IST): the same presets is no longer held for the close (it then takes its run-alone turn as before)."""
    sup, clock = make([presets()], now=CLOSE, free=IDLE)
    _host(sup, 272)
    await _seen(sup, CLOSE)
    await _state(sup, "presets", CLOSE, 31.6)
    plan = await sup.plan()
    assert "waiting for the close" not in plan.blocked.get("presets", "")


async def test_a_long_overdue_heavy_job_still_waits_for_the_close_in_market_hours():
    """No "late enough" exception inside market hours (the coordinator): a starved presets is exactly what stalled the site."""
    sup, _ = make([presets()], now=STALL, free=IDLE)
    _host(sup, 272)
    await _seen(sup, STALL)
    await _state(sup, "presets", STALL, 48)
    plan = await sup.plan()
    assert "waiting for the close" in plan.blocked["presets"] and plan.alone != "presets"


async def test_a_deferred_job_never_claims_the_run_alone_turn():
    """Placed before the memory gate: the deferred job does not hold the queue as a waiting run-alone claimant for the session."""
    other = bulk("stress", 43, weight_mb=200, sla=Sla("hours", 30))
    sup, _ = make([presets(), other], now=STALL, free=IDLE)
    _host(sup, 272)
    await _seen(sup, STALL)
    await _state(sup, "presets", STALL, 30.02)
    await _state(sup, "stress", STALL, 31)
    plan = await sup.plan()
    assert plan.alone != "presets" and "presets needs the memory to itself" not in plan.blocked.get("stress", "")


async def test_without_a_reading_the_idle_figure_decides():
    """No host reading (or an unreadable one): the most the server had with no job of ours running (idle 281 + the 250 reserve = 531) decides."""
    sup, _ = make([presets()], now=STALL, free=IDLE)
    await _seen(sup, STALL)
    await _state(sup, "presets", STALL, 30.02)
    plan = await sup.plan()
    assert "waiting for the close" in plan.blocked["presets"] and "531" in plan.blocked["presets"]

    def broken():
        raise OSError("no /proc/meminfo")
    sup.resources.host_available_mb = broken
    plan = await sup.plan()
    assert "waiting for the close" in plan.blocked["presets"] and "531" in plan.blocked["presets"]


async def test_a_job_that_fits_beside_others_and_light_jobs_are_unchanged():
    small = bulk("small", 31, weight_mb=200, sla=Sla("hours", 30))
    heavy_light = light("lab-rsi", 6, weight_mb=320, interval_min=15, interval_market=True, catchup=False)
    sup, _ = make([small, heavy_light], now=STALL, free=IDLE)
    _host(sup, 272)
    await _seen(sup, STALL)
    await _state(sup, "small", STALL, 31)
    await _state(sup, "lab-rsi", STALL, 0.5)
    plan = await sup.plan()
    assert "waiting for the close" not in plan.blocked.get("small", "") and "waiting for the close" not in plan.blocked.get("lab-rsi", "")


async def test_a_late_market_facing_job_is_not_held():
    candles = bulk("candles", 12, weight_mb=800, sla=Sla("session", 4), owns=("candles",))
    sup, _ = make([candles], now=STALL, free=IDLE)
    _host(sup, 272)
    await _seen(sup, STALL)
    await _state(sup, "candles", STALL, 30)   # last built a day and more ago: past its session promise
    plan = await sup.plan()
    assert "candles" in plan.late_due and sup._market_facing(sup.jobs["candles"])
    assert "waiting for the close" not in plan.blocked.get("candles", "")


async def test_off_market_hours_nothing_changes():
    evening = ist(2026, 12, 24, 20, 0)
    sup, _ = make([presets()], now=evening, free=IDLE)
    _host(sup, 272)
    await _seen(sup, evening)
    await _state(sup, "presets", evening, 31)
    plan = await sup.plan()
    assert "waiting for the close" not in plan.blocked.get("presets", "")


async def test_a_running_heavy_job_is_never_stopped_by_it():
    sup, _ = make([presets()], now=STALL, free=IDLE)
    _host(sup, 272)
    await _seen(sup, STALL)
    await _state(sup, "presets", STALL, 30.02)
    job = sup.jobs["presets"]
    sup.running["presets"] = S.Running(job=job, run_id=1, handle=sup.runner.start(job), started=STALL - timedelta(minutes=2), attempt=1)
    plan = await sup.plan()
    assert "presets" not in getattr(plan, "stop", []) and "presets" in sup.running


async def test_in_market_hours_a_heavy_starved_job_waits_for_the_close_and_the_capture_window_stays_off():
    """The capture's night-first window (test_jobs_capture_night_first_899) is off in market hours; on a server without room for stress, the
    heavy-job rule now holds stress for the close instead of letting it take the run-alone turn."""
    from test_jobs_capture_night_first_899 import _night_with_a_starved_run_alone_job
    from test_jobs_supervisor import NOON
    sup, _ = await _night_with_a_starved_run_alone_job(NOON)
    _host(sup, 272)
    plan = await sup.plan()
    assert plan.night_first == [] and plan.alone != "stress"
    assert plan.blocked["stress"].startswith("waiting for the close")
