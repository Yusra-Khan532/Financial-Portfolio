"""The job failures of 11 Dec 2026 (lab-rsi, world-cluster, price-sections; results and doc-articles the same way): with the server busy (load
5.9 per core) a statement that takes a second or two on a quiet server passed asyncpg's 10-second limit, which every job process inherited
from the website's pool. The job then ended on a bare TimeoutError, or on "connection is closed" when the cancel was not answered in time, and
lab-rsi and price-sections ended before recording anything.

What must hold now:
- a job process (FINLIT_JOB_NAME, set by the runner) gets a statement limit fit for a job (120 s) and the website keeps 10 s; every FinLit
  connection runs with Postgres's JIT compiler off (it spent about a second compiling lab-rsi's daily-closes query on every run);
- a slow or dropped database step is tried again inside the job (store.retry_transient), and an error that still ends the run is recorded
  first, with the error it happened while handling;
- world-cluster's writes go in bounded batches and its clustering pass is repeated after a dropped connection; price-sections' reads too;
- a job start no longer re-runs the seed syncs (and their 3 s of imports) once the release has run them within the hour."""
import asyncio
from datetime import datetime, timedelta

import asyncpg
import pytest

from finlit import jsonx, store as S
from finlit.dhan import IST
from finlit.lab import rsi as R
from test_integration import make_settings, store  # noqa: F401  (fixtures)
from test_lab_rsi import FakeClient, FakeRedis, FakeStore, _universe

pg = pytest.mark.integration


# ------------------------------------------------------------------------------------------------ the pool a job gets

def test_a_job_process_gets_a_job_sized_statement_limit_and_the_website_keeps_its_own(monkeypatch):
    monkeypatch.delenv("FINLIT_DB_COMMAND_TIMEOUT", raising=False)
    monkeypatch.delenv("FINLIT_JOB_NAME", raising=False)
    assert S.command_timeout() == 10 and S.connect_timeout() == 15
    assert S.command_timeout(300) == 300                    # a long command run by hand (worker.BY_HAND_LONG)
    monkeypatch.setenv("FINLIT_JOB_NAME", "lab-rsi")
    assert S.command_timeout() == S.command_timeout(300) == 120 and S.connect_timeout() == 60
    monkeypatch.setenv("FINLIT_DB_COMMAND_TIMEOUT", "45")
    assert S.command_timeout() == S.command_timeout(300) == 45
    monkeypatch.setenv("FINLIT_DB_COMMAND_TIMEOUT", "nonsense")
    assert S.command_timeout() == 120


@pg
async def test_job_connections_have_the_job_limit_and_jit_off(monkeypatch):
    monkeypatch.setenv("FINLIT_JOB_NAME", "test-dec11")
    try:
        st = await S.Store.connect(make_settings())
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"postgres not available: {exc}")
    try:
        async with st.pool.acquire() as conn:
            assert await conn.fetchval("SHOW jit") == "off"
            assert conn._config.command_timeout == 120
            assert await conn.fetchval("SHOW application_name") == "finlit-job:test-dec11"
    finally:
        await st.close()
    monkeypatch.delenv("FINLIT_JOB_NAME")
    st = await S.Store.connect(make_settings())
    try:
        async with st.pool.acquire() as conn:
            assert await conn.fetchval("SHOW jit") == "off" and conn._config.command_timeout == 10
    finally:
        await st.close()


# ------------------------------------------------------------------------------------------------ retry and the recorded reason

async def test_a_slow_step_is_tried_again_and_a_wrong_query_is_not():
    calls = []

    async def slow_twice():
        calls.append(1)
        if len(calls) < 3:
            raise asyncio.TimeoutError()
        return "done"
    assert await S.retry_transient(slow_twice, "test", pause_s=0) == "done" and len(calls) == 3

    async def always_slow():
        raise asyncpg.exceptions.InterfaceError("cannot perform operation: connection is closed")
    with pytest.raises(asyncpg.exceptions.InterfaceError):
        await S.retry_transient(always_slow, "test", tries=2, pause_s=0)

    wrong = []

    async def bad_sql():
        wrong.append(1)
        raise asyncpg.exceptions.UndefinedColumnError("column x does not exist")
    with pytest.raises(asyncpg.exceptions.UndefinedColumnError):
        await S.retry_transient(bad_sql, "test", pause_s=0)
    assert len(wrong) == 1                                            # a real bug is not hidden behind retries


def test_the_recorded_error_names_the_timeout_behind_a_closed_connection():
    try:
        try:
            raise asyncio.TimeoutError()
        except asyncio.TimeoutError:
            raise asyncpg.exceptions.InterfaceError("cannot perform operation: connection is closed")
    except Exception as exc:
        text = S.describe_error(exc)
    assert text == "InterfaceError: cannot perform operation: connection is closed (after TimeoutError)"
    assert S.describe_error(asyncio.TimeoutError()) == "TimeoutError"


# ------------------------------------------------------------------------------------------------ lab-rsi

async def test_lab_rsi_survives_a_slow_daily_closes_query(monkeypatch):
    redis = FakeRedis()
    tries = []

    async def universe(_s):
        return _universe(2)

    async def daily(_s, _c, _t):
        tries.append(1)
        if len(tries) == 1:
            raise asyncio.TimeoutError()                               # the 11 Dec failure: the statement passed its limit
        return {}

    async def slot(_r, now=None, share=False):
        return None
    from finlit import intraday
    monkeypatch.setattr(R, "_universe", universe)
    monkeypatch.setattr(R, "_daily", daily)
    monkeypatch.setattr(intraday, "slot", slot)
    monkeypatch.setattr(R, "RETRY_PAUSE_S", 0)
    out = await R.refresh(FakeStore(redis), FakeClient(), now=datetime(2026, 11, 26, 10, 0, tzinfo=IST))
    assert out["status"] == "ok" and out["fetched"] == 2 and len(tries) == 2
    assert len(jsonx.loads(redis.kv[R.LATEST_KEY])["stocks"]) == 2


class _Dc:
    configured = True

    def __init__(self, *a, **k):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False


@pg
async def test_lab_rsi_records_why_it_failed_before_it_exits(monkeypatch, store):  # noqa: F811
    from finlit import dhan, worker
    from finlit.mf import _meta

    async def broken(*a, **k):
        try:
            raise asyncio.TimeoutError()
        except asyncio.TimeoutError:
            raise asyncpg.exceptions.InterfaceError("cannot perform operation: connection is closed")
    monkeypatch.setattr(dhan, "DhanClient", _Dc)
    monkeypatch.setattr(R, "refresh", broken)
    assert await worker.main(["refresh-lab-rsi", "--max-minutes", "1"], settings=make_settings()) == 1
    async with store.pool.acquire() as conn:
        rec = await _meta(conn, "run:refresh-lab-rsi")
    assert rec["status"] == "failed" and rec["error"] == "InterfaceError: cannot perform operation: connection is closed (after TimeoutError)"


# ------------------------------------------------------------------------------------------------ price-sections

@pg
async def test_price_sections_survives_a_slow_read_and_records_a_failure(monkeypatch, store):  # noqa: F811
    from finlit import candles, price_sections, worker
    from finlit.mf import _meta
    monkeypatch.setattr(price_sections, "RETRY_PAUSE_S", 0)
    real, tries = candles.bulk, []

    async def slow_once(*a, **k):
        tries.append(1)
        if len(tries) == 1:
            raise asyncio.TimeoutError()
        return await real(*a, **k)
    monkeypatch.setattr(candles, "bulk", slow_once)
    out = await price_sections.refresh(store, symbols=["T1211NONE"])
    assert out["failed"] == 0 and out["left"] == 0

    async def always_slow(*a, **k):
        raise asyncio.TimeoutError()
    monkeypatch.setattr(price_sections, "_reports", always_slow)
    with pytest.raises(asyncio.TimeoutError):
        await worker.main(["refresh-price-sections", "--max-minutes", "1"], settings=make_settings())
    async with store.pool.acquire() as conn:
        rec = await _meta(conn, "run:refresh-price-sections")
    assert rec["status"] == "failed" and rec["error"] == "TimeoutError"
    assert await price_sections.has_work(store) in (True, False)      # a failed record never breaks the probe


# ------------------------------------------------------------------------------------------------ world-cluster

@pg
async def test_world_cluster_repeats_a_pass_cut_by_a_dropped_connection_and_writes_in_batches(monkeypatch, store):  # noqa: F811
    from test_world_cluster import EVENT, OTHERS, _clean, _seed, _story, T
    from finlit.world import cluster
    monkeypatch.setattr(cluster, "RETRY_PAUSE_S", 0)
    monkeypatch.setattr(cluster, "WRITE_BATCH", 3)                    # 14 items: five batches
    real, tries = cluster.cluster_pending, []

    async def dropped_once(st, now, limit=cluster.PER_RUN):
        tries.append(1)
        if len(tries) == 1:
            raise asyncpg.exceptions.InterfaceError("cannot perform operation: connection is closed")
        return await real(st, now, limit)
    monkeypatch.setattr(cluster, "cluster_pending", dropped_once)
    await _clean(store)
    try:
        ids = await _seed(store, EVENT + OTHERS)
        out = await cluster.run(store, now=T, embedder=None, summaries=False)
        assert out["status"] == "ok" and out["items"] == len(EVENT + OTHERS) and len(tries) == 2
        s = await _story(store, ids[EVENT[0][4]])
        assert [(await _story(store, ids[e[4]]))["id"] for e in EVENT] == [s["id"]] * len(EVENT) and s["coverage"] == len(EVENT)
        async with store.pool.acquire() as conn:
            left = await conn.fetchval("SELECT count(*) FROM news_items WHERE id = ANY($1::bigint[]) AND clustered_at IS NULL", list(ids.values()))
        assert left == 0
    finally:
        await _clean(store)


# ------------------------------------------------------------------------------------------------ the start of every job

@pg
async def test_a_job_start_runs_the_seed_syncs_once_per_release_and_hour(monkeypatch, store):  # noqa: F811
    from finlit.learn import loader
    calls = []

    async def counted(pool):
        calls.append(1)
    monkeypatch.setattr(loader, "sync", counted)
    monkeypatch.setenv("APP_VERSION", "test-dec11-seeds")
    await store.redis.delete("store:seeds-synced:test-dec11-seeds")
    try:
        await store.migrate()
        await store.migrate()
        await store.migrate()
        assert len(calls) == 1                                        # the first start of the release; the others skip
        assert 0 < await store.redis.ttl("store:seeds-synced:test-dec11-seeds") <= S.Store.SEED_SYNC_TTL_S
        await store.redis.delete("store:seeds-synced:test-dec11-seeds")   # the hour is over (or a sync failed): they run again
        await store.migrate()
        assert len(calls) == 2
    finally:
        await store.redis.delete("store:seeds-synced:test-dec11-seeds")
    monkeypatch.delenv("APP_VERSION")                                 # no known release (tests, a hand run): every start, as before
    await store.migrate()
    await store.migrate()
    assert len(calls) == 4


@pg
async def test_world_cluster_reads_only_the_stories_a_new_item_can_still_join(monkeypatch, store):  # noqa: F811
    from test_world_cluster import _clean, _seed, _story, T, AETHER, BASF
    from finlit.world import cluster
    await _clean(store)
    try:
        # a story last seen 55 hours before the new report (more than JOIN_GAP_H): never read, and the report starts its own story, as before
        old = await _seed(store, [(-55 * 60 + 360, "et-markets", "The Economic Times", "economictimes.indiatimes.com",
                                   "BASF and Aether Industries form joint venture for specialty chemicals in India", "media", (AETHER, BASF), "en")])
        await cluster.run(store, now=T - timedelta(hours=55), embedder=None, summaries=False)
        new = await _seed(store, [(0, "mint-markets", "Mint", "livemint.com", "Aether Industries, BASF sign JV pact to make specialty chemicals",
                                   "media", (AETHER, BASF), "en")])
        seen = []
        real = cluster._it

        def spy(r):
            seen.append(r["id"])
            return real(r)
        monkeypatch.setattr(cluster, "_it", spy)
        await cluster.run(store, now=T, embedder=None, summaries=False)
        o, n = next(iter(old.values())), next(iter(new.values()))
        assert o not in seen and n in seen                             # the old story's member was not read
        assert (await _story(store, n))["id"] != (await _story(store, o))["id"]
    finally:
        await _clean(store)
