"""A rebuild the code orders keeps its first place until a NEW report is stored (27 Dec 2026, for #899: SBICARD and HUDCO, flagged lenders in the
top set, were still on their 22 Dec reports after the nightly runs of 26-27 Dec).

store.pending_symbols put such a company first only while it had not been attempted since its stored build. One attempt that stored nothing (failed,
rejected, cut at its cap) sent it to the back of the queue, sorted by that recent attempt, and nothing said so. Now it is first again once its last
attempt is older than the refresh window: one try a night, first in line, so a company that fails every time cannot hold the queue; a rejection
inside the window is still left out, as before. The run names each company it did not load, with the reason (worker.not_loaded, `notLoaded`)."""
from datetime import timedelta

import pytest
from test_integration import make_settings, store  # noqa: F401
from test_lender_flagged_rebuild_899 import AFTER, NBFC, _cleanup, _setup

from finlit import worker

pytestmark = pytest.mark.integration


async def _attempt(store, sym, status, ago):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO ingest_runs (symbol, statement, status, errors, started_at, finished_at) VALUES "
                           "($1, 'consolidated', $2, '{\"quality\": [\"operating profit disagrees with profit before tax plus depreciation\"]}'::jsonb, "
                           "now() - $3::interval, now() - $3::interval)", sym, status, ago)


async def _clean_runs(store, syms):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ingest_runs WHERE symbol = ANY($1::text[])", syms)


async def test_a_failed_rebuild_waits_out_the_night_then_is_first_again(store):  # noqa: F811
    top, low, put, report = await _setup(store)
    try:
        await put(top, report(NBFC), age=timedelta(hours=30))                     # an ordered rebuild (flagged lender, no lenderRule), built 30 h ago
        assert (await store.pending_symbols(limit=3, now=AFTER)).index(top) == 0  # not attempted since its build: first
        await _attempt(store, top, "failed", timedelta(hours=2))                   # tried tonight, nothing stored
        assert (await store.pending_symbols(limit=3, now=AFTER)).index(top) != 0  # already tried this night: not first again tonight
        await _clean_runs(store, [top])
        await _attempt(store, top, "failed", timedelta(hours=26))                  # tried last night, nothing stored (older than the 24 h window)
        assert (await store.pending_symbols(limit=3, now=AFTER)).index(top) == 0  # first again: one try a night, never dropped to the back
    finally:
        await _clean_runs(store, [top, low])
        await _cleanup(store, top, low)


async def test_a_rejected_rebuild_is_left_out_inside_the_window_and_first_after_it(store):  # noqa: F811
    top, low, put, report = await _setup(store)
    try:
        await put(top, report(NBFC), age=timedelta(hours=30))
        await _attempt(store, top, "rejected", timedelta(hours=3))
        assert top not in await store.pending_symbols(limit=3, now=AFTER)          # rejected inside the window: left out, as before
        await _clean_runs(store, [top])
        await _attempt(store, top, "rejected", timedelta(hours=26))
        assert (await store.pending_symbols(limit=3, now=AFTER)).index(top) == 0  # after the window: first, its one try of the night
    finally:
        await _clean_runs(store, [top, low])
        await _cleanup(store, top, low)


def test_the_run_names_what_it_did_not_load_with_the_reason():
    got = worker.not_loaded([
        {"symbol": "HUDCO", "status": "rejected", "errors": {"quality": ["operating profit disagrees with profit before tax plus depreciation", "x"]}},
        {"symbol": "SBICARD", "status": "failed", "errors": {"error": "timed out after 120 s"}},
        {"symbol": "TCS", "status": "ok", "errors": {}}, {"symbol": "INFY", "status": "warnings", "errors": {"quality": ["a"]}},
        {"symbol": "X", "status": "failed", "errors": {}}])
    assert got == [{"symbol": "HUDCO", "status": "rejected", "reason": "operating profit disagrees with profit before tax plus depreciation"},
                   {"symbol": "SBICARD", "status": "failed", "reason": "timed out after 120 s"},
                   {"symbol": "X", "status": "failed", "reason": "no reason recorded"}]
