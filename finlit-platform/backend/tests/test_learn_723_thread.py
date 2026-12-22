"""Task #723 follow-up: the docs' CPU work (sanitize and checks of 590 views, about 11 s) runs off the event loop, so the loop keeps answering."""
import asyncio
import inspect
import re
import time

from finlit.learn import loader


def test_the_write_reads_the_views_in_a_worker_thread():
    src = inspect.getsource(loader._write)
    # task #838 (plan C3): the views are given the published rewrites (views(texts)); still built in the worker thread, never inline
    assert re.search(r"await asyncio\.to_thread\(views(, \w+)?\)", src) and not re.search(r"in views\([^)]*\):", src)


async def test_the_event_loop_keeps_running_while_the_views_are_built(monkeypatch):
    def slow_views():
        time.sleep(0.6)              # stands in for the CPU work
        return []
    monkeypatch.setattr(loader, "views", slow_views)
    ticks = 0

    async def ticker():
        nonlocal ticks
        while True:
            await asyncio.sleep(0.05)
            ticks += 1

    t = asyncio.create_task(ticker())
    assert await asyncio.to_thread(loader.views) == []
    t.cancel()
    assert ticks >= 8                # the loop ran about 12 times during the 0.6 s


# ------------------------------------------------------------------------------------------------ a rolling release (seen live 14 Dec 2026)
from datetime import datetime, timezone  # noqa: E402

from finlit.learn import live, pack  # noqa: E402

from test_learn_640 import _seed, pg  # noqa: E402,F401
from test_integration import ingested, store  # noqa: E402,F401


def test_pack_numbers_compare_as_numbers():
    assert loader.pack_number("v44") == 44 and loader.pack_number("v9") < loader.pack_number("v44")
    assert loader.pack_number(None) is None and loader.pack_number("draft") is None


@pg
async def test_a_process_with_an_older_pack_leaves_the_newer_docs_alone(store):  # noqa: F811
    await _seed(store)
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT body->>'pack' FROM flows_meta WHERE key = 'learn:pack'") == pack.version()
        newer = f"v{loader.pack_number(pack.version()) + 1}"
        await conn.execute("UPDATE flows_meta SET body = jsonb_set(body, '{pack}', to_jsonb($1::text)) WHERE key = 'learn:pack'", newer)
        await conn.execute("UPDATE doc SET status = 'live', title = 'written by the newer release' WHERE doc_id = 'C01'")
    try:
        got = await loader.sync(store.pool, force=True)
        assert got == {"skipped": True, "newer_pack": newer}
        async with store.pool.acquire() as conn:
            assert await conn.fetchval("SELECT title FROM doc WHERE doc_id = 'C01'") == "written by the newer release"
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM flows_meta WHERE key = 'learn:pack'")
    again = await loader.sync(store.pool, force=True)          # the same pack (or no record) writes as before
    assert again["docs"] == 394          # the pack's 383 pages and the 11 concept docs
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT title FROM doc WHERE doc_id = 'C01'") == "Nifty 50"
        assert await conn.fetchval("SELECT body->>'pack' FROM flows_meta WHERE key = 'learn:pack'") == pack.version()


@pg
async def test_a_start_up_sync_stamps_the_boards_data_date_not_the_clock(store, monkeypatch):  # noqa: F811
    await _seed(store)
    monkeypatch.setattr(live, "data_date", lambda: "2026-12-12")
    await loader.sync(store.pool, force=True)                   # no data date given, as Store.migrate calls it
    assert await loader.stamped(store.pool) == datetime(2026, 12, 12, tzinfo=timezone.utc).date()
