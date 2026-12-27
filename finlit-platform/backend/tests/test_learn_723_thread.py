"""Task #723 follow-up: the docs' CPU work (sanitize and checks of 590 views, about 11 s) runs off the event loop, so the loop keeps answering."""
import asyncio
import inspect
import json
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

from finlit.learn import knowledge, live, pack  # noqa: E402

from test_learn_640 import _seed, pg  # noqa: E402,F401
from test_integration import ingested, store  # noqa: E402,F401

# What the loader writes, from the pack itself (no count kept here to go stale): one doc for each page of the team's pack (its manifest) and one
# for each concept doc written in the repo (learn/data/concepts/, B42 onwards), and one for each row of the Knowledge Centre's list
# (learn/data/knowledge_docs.csv; a row whose document is not written yet is a draft)
PACK_IDS = {page["doc_id"] for page in pack.manifest()["page"].values()}
K_IDS = {r["doc_id"] for r in knowledge.registry()}
DOCS = len(PACK_IDS) + len(pack.concept_files()) + len(K_IDS)


def test_the_loader_writes_each_pack_page_and_each_concept_doc_and_nothing_else():
    from finlit.learn import tree
    ids = [d["doc_id"] for d in tree.doc_list()]
    concepts = set(pack.concept_files())
    assert PACK_IDS and concepts and not PACK_IDS & concepts                  # a concept doc is never also a pack page
    assert len(K_IDS) == 199 and not K_IDS & (PACK_IDS | concepts)
    assert len(ids) == len(set(ids)) == DOCS and set(ids) == PACK_IDS | concepts | K_IDS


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
    assert again["docs"] == DOCS
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT title FROM doc WHERE doc_id = 'C01'") == "Nifty 50"
        assert await conn.fetchval("SELECT body->>'pack' FROM flows_meta WHERE key = 'learn:pack'") == pack.version()


@pg
async def test_a_start_up_sync_stamps_the_boards_data_date_not_the_clock(store, monkeypatch):  # noqa: F811
    await _seed(store)
    monkeypatch.setattr(live, "data_date", lambda: "2026-12-12")
    await loader.sync(store.pool, force=True)                   # no data date given, as Store.migrate calls it
    assert await loader.stamped(store.pool) == datetime(2026, 12, 12, tzinfo=timezone.utc).date()


# ------------------------------------------------------------------------------------------------ an older release never writes over a newer one
@pg
async def test_a_process_of_an_older_release_leaves_the_docs_a_newer_release_wrote(store, monkeypatch, caplog):  # noqa: F811
    # 22 Dec 2026 (#910): the jobs container, still on the previous release, wrote the docs back from its own older deep reports once an hour
    # while the website ran the new one; the team pack's number is the same in both, so the pack guard never held it back
    await _seed(store)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM flows_meta WHERE key IN ('learn:pack', 'learn:releases')")
    try:
        monkeypatch.setenv("APP_VERSION", "old1234")
        first = await loader.sync(store.pool, force=True)           # the old release writes first (it was deployed first)
        assert first["docs"] == DOCS
        monkeypatch.setenv("APP_VERSION", "new5678")
        second = await loader.sync(store.pool, force=True)          # the new release arrives later and writes
        assert second["docs"] == DOCS
        async with store.pool.acquire() as conn:
            assert await conn.fetchval("SELECT body->>'writer' FROM flows_meta WHERE key = 'learn:pack'") == "new5678"
            seen = await conn.fetchval("SELECT body FROM flows_meta WHERE key = 'learn:releases'")
            seen = json.loads(seen) if isinstance(seen, str) else seen
            assert set(seen) == {"old1234", "new5678"} and seen["old1234"] < seen["new5678"]
            await conn.execute("UPDATE doc SET title = 'written by the newer release' WHERE doc_id = 'C01'")
        monkeypatch.setenv("APP_VERSION", "old1234")                # the old jobs process's hourly sync, even forced (the nightly run)
        with caplog.at_level("INFO", logger="finlit.learn.loader"):
            held = await loader.sync(store.pool, force=True)
        assert held == {"skipped": True, "newer_release": "new5678"}
        assert any("release new5678 already wrote them" in r.getMessage() and "older release old1234" in r.getMessage() for r in caplog.records)
        async with store.pool.acquire() as conn:
            assert await conn.fetchval("SELECT title FROM doc WHERE doc_id = 'C01'") == "written by the newer release"
            assert await conn.fetchval("SELECT body->>'writer' FROM flows_meta WHERE key = 'learn:pack'") == "new5678"
        monkeypatch.setenv("APP_VERSION", "new5678")                # the same (newer) release writes as before
        assert (await loader.sync(store.pool, force=True))["docs"] == DOCS
        monkeypatch.setenv("APP_VERSION", "next9999")               # and a release after it, seen for the first time, writes too
        assert (await loader.sync(store.pool, force=True))["docs"] == DOCS
        monkeypatch.setenv("APP_VERSION", "old1234")                # a deliberate rollback: held without the override ...
        assert (await loader.sync(store.pool, force=True)) == {"skipped": True, "newer_release": "next9999"}
        assert (await loader.sync(store.pool, force=True, allow_older=True))["docs"] == DOCS   # ... written with the worker option
        async with store.pool.acquire() as conn:
            assert await conn.fetchval("SELECT body->>'writer' FROM flows_meta WHERE key = 'learn:pack'") == "old1234"
        monkeypatch.setenv("APP_VERSION", "new5678")                # the release rolled away from is now behind the writer only by order
        assert (await loader.sync(store.pool, force=True))["docs"] == DOCS   # newer than the writer (old1234): writes
        monkeypatch.setenv("APP_VERSION", "old1234")
        assert (await loader.sync(store.pool, force=True))["skipped"] is True
        monkeypatch.setenv(loader.ALLOW_OLDER_ENV, "1")             # ... and with the environment flag
        assert (await loader.sync(store.pool, force=True))["docs"] == DOCS
        monkeypatch.delenv(loader.ALLOW_OLDER_ENV)
        monkeypatch.delenv("APP_VERSION")                           # no known release (tests, a hand run): never held back
        assert (await loader.sync(store.pool, force=True))["docs"] == DOCS
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM flows_meta WHERE key IN ('learn:pack', 'learn:releases')")


def test_the_release_is_the_images_commit_or_none():
    import os
    old = os.environ.pop("APP_VERSION", None)
    try:
        assert loader.release() is None
        os.environ["APP_VERSION"] = "unknown"
        assert loader.release() is None
        os.environ["APP_VERSION"] = "04d6cb3"
        assert loader.release() == "04d6cb3"
    finally:
        os.environ.pop("APP_VERSION", None)
        if old is not None:
            os.environ["APP_VERSION"] = old


def test_the_rollback_override_is_explicit(monkeypatch):
    monkeypatch.delenv(loader.ALLOW_OLDER_ENV, raising=False)
    assert loader.allow_older_release() is False                     # never on by default
    for v, want in (("1", True), ("true", True), ("yes", True), ("0", False), ("", False), ("no", False)):
        monkeypatch.setenv(loader.ALLOW_OLDER_ENV, v)
        assert loader.allow_older_release() is want
    from finlit import worker
    parser = worker.build_parser()
    assert parser.parse_args(["refresh-learn-docs"]).allow_older_release is False       # the nightly job's own command: never the override
    assert parser.parse_args(["refresh-learn-docs", "--allow-older-release"]).allow_older_release is True
    assert inspect.signature(loader.nightly).parameters["allow_older"].default is False
