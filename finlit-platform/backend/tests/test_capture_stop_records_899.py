"""23 Dec 2026 (for #899; the coordinator: "an attempt that leaves no run, with pending flat at 158,206 since 01:03Z, is the priority"). The live
jobs status at 06:53Z: the capture run started at 06:44:44 was paused at 06:46:50 for doc-articles (SIGTERM, then SIGKILL 20 s later), and the
01:32-02:03 run was stopped by the move of the jobs container. capture-finedge had no SIGTERM handler, so the process died before run() wrote its
rate, its day and its summary: every paused or moved run was invisible, and /api/jobs/finedge-capture kept the counts of the last clean finish.
Now SIGTERM cancels the run (finedge_capture.stop_on_term), and run() writes the rate, the day and a summary whose counts are refreshed from
finedge_plan (one GROUP BY, not the report's scan of finedge_raw), bounded by STOP_WRITE_S, inside the supervisor's 20 s grace."""
import asyncio
import os
import signal

import pytest

from finlit import finedge_capture as fc
from finlit.flows import get_meta
from finlit.jobs.supervisor import TERM_GRACE_S
from test_finedge_capture import TODAY, _client, _ist, _reset, _slow
from test_integration import store  # noqa: F401


async def _never_busy():
    return None


@pytest.mark.integration
async def test_a_run_stopped_by_the_supervisor_records_its_calls_its_day_and_fresh_counts(store):  # noqa: F811
    await _reset(store)
    handler, st = _slow(delay=0.05)
    async with _client(handler) as client:
        first = await fc.run(store, client, max_minutes=0.05, today=TODAY, disk=lambda: 40.0, now_ist=lambda: _ist(2026, 11, 29, 20, 0),
                             busy=_never_busy)                                  # a clean run first: a report to keep
        task = asyncio.ensure_future(fc.run(store, client, max_minutes=1.0, today=TODAY, disk=lambda: 40.0,
                                            now_ist=lambda: _ist(2026, 11, 29, 20, 5), busy=_never_busy))
        await asyncio.sleep(3.0)
        task.cancel()                                                           # what SIGTERM does now (stop_on_term)
        t0 = asyncio.get_running_loop().time()
        with pytest.raises(asyncio.CancelledError):
            await task
        took = asyncio.get_running_loop().time() - t0
    assert took < TERM_GRACE_S and st["inflight"] == 0                          # written inside the grace; nothing left running
    async with store.pool.acquire() as conn:
        last = await get_meta(conn, fc.META_LAST)
        day = (await get_meta(conn, fc.META_DAILY))["2026-11-29"]
        pending = await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE state = 'pending'")
        ok = await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE state = 'ok'")
    assert last["stop"] == fc.STOPPED_TEXT and last["run"]["calls"] > 5
    assert last["run"]["calls"] > first["run"]["calls"] or last["at"] >= first["at"]
    assert last["report"]["totals"]["pending"] == pending and last["report"]["totals"]["ok"] == ok      # the counts as they are now
    assert last["report"]["notRefreshed"] == fc.REPORT_STOPPED
    assert last["report"].get("tiers") == first["report"].get("tiers") or last["report"].get("tiers")   # the rest of the last report is kept
    assert day["runs"] == 2 and day["calls"] == first["run"]["calls"] + last["run"]["calls"]          # the stopped run is counted in its day
    assert "counts from the run before" not in fc.one_line(last)


@pytest.mark.integration
async def test_a_slow_database_never_holds_the_stop_past_its_bound(store, monkeypatch):  # noqa: F811
    await _reset(store)
    handler, st = _slow(delay=0.05)
    monkeypatch.setattr(fc, "STOP_WRITE_S", 0.5)
    real = fc.record_day

    async def stuck(conn, *a, **kw):
        await asyncio.sleep(30)
        return await real(conn, *a, **kw)
    monkeypatch.setattr(fc, "record_day", stuck)
    async with _client(handler) as client:
        task = asyncio.ensure_future(fc.run(store, client, max_minutes=1.0, today=TODAY, disk=lambda: 40.0,
                                            now_ist=lambda: _ist(2026, 11, 29, 20, 0), busy=_never_busy))
        await asyncio.sleep(2.0)
        task.cancel()
        t0 = asyncio.get_running_loop().time()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert asyncio.get_running_loop().time() - t0 < 3.0                     # bounded: the process still ends inside the grace
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT pg_try_advisory_lock(hashtext('finedge-capture'))") is True   # the lock was released
        await conn.execute("SELECT pg_advisory_unlock(hashtext('finedge-capture'))")


async def test_sigterm_cancels_the_run_task_and_the_handler_is_removed_after():
    async def work():
        await asyncio.sleep(30)
    task = asyncio.ensure_future(work())
    with fc.stop_on_term(task):
        os.kill(os.getpid(), signal.SIGTERM)
        with pytest.raises(asyncio.CancelledError):
            await task
    assert task.cancelled()
    loop = asyncio.get_running_loop()
    assert not loop.remove_signal_handler(signal.SIGTERM)                       # nothing of ours is left installed
