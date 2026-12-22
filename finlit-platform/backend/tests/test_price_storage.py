"""Daily prices kept small (docs/STORAGE.md): price_daily holds the last PRICE_DAYS days, is written only where a row is new or changed, keeps its
older days compressed (TimescaleDB), and the nightly prune drops whole old chunks; daily_candles keeps CANDLE_DAYS days."""
from datetime import date, timedelta

import asyncpg
import pytest

from finlit import store as store_mod
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)


def series(days: int, end: date, bump: float = 0.0) -> dict:
    ds = [end - timedelta(days=k) for k in range(days - 1, -1, -1)]
    return {"t": [d.isoformat() for d in ds], "o": [100 + bump] * days, "h": [101 + bump] * days, "l": [99 + bump] * days,
            "c": [100.5 + bump] * days, "v": [1000] * days}


async def write(st, sym, daily) -> int:
    async with st.pool.acquire() as conn, conn.transaction():
        return await st._upsert_prices(conn, sym, daily)


async def rows(st, sym):
    async with st.pool.acquire() as conn:
        return {r["day"]: r for r in await conn.fetch("SELECT day, close FROM price_daily WHERE symbol = $1", sym)}


@pytest.mark.integration
async def test_only_the_kept_window_is_written(store):  # noqa: F811
    today = date.today()
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM price_daily WHERE symbol = 'PXA'")
    await write(store, "PXA", series(2200, today))                       # six years from the provider
    got = await rows(store, "PXA")
    assert min(got) >= today - timedelta(days=store_mod.PRICE_DAYS) and len(got) == store_mod.PRICE_DAYS + 1


@pytest.mark.integration
async def test_an_unchanged_save_rewrites_nothing_and_a_changed_past_price_is_written(store):  # noqa: F811
    today = date.today()
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM price_daily WHERE symbol = 'PXB'")
    assert await write(store, "PXB", series(400, today)) == 400           # first save: every day is new
    assert await write(store, "PXB", series(400, today)) == 0             # the same series again: no row written
    split = series(400, today)
    old = (today - timedelta(days=300)).isoformat()
    split["c"][split["t"].index(old)] = 50.25                              # a split or bonus changes a past close
    assert await write(store, "PXB", split) == 1                           # only that row is written
    assert float((await rows(store, "PXB"))[date.fromisoformat(old)]["close"]) == 50.25


@pytest.mark.integration
async def test_a_day_the_provider_no_longer_reports_goes(store):  # noqa: F811
    today = date.today()
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM price_daily WHERE symbol = 'PXC'")
    await write(store, "PXC", series(30, today))
    s = series(30, today)
    gone = s["t"].pop(10); [s[k].pop(10) for k in "ohlcv"]
    await write(store, "PXC", s)
    assert date.fromisoformat(gone) not in await rows(store, "PXC") and len(await rows(store, "PXC")) == 29


@pytest.mark.integration
async def test_older_days_are_kept_compressed_with_timescaledb(store):  # noqa: F811
    if not store.timescale:
        pytest.skip("TimescaleDB is not installed here; on the server it is (timescale/timescaledb image)")
    async with store.pool.acquire() as conn:
        h = await conn.fetchrow("SELECT compression_enabled FROM timescaledb_information.hypertables WHERE hypertable_name = 'price_daily'")
        assert h and h["compression_enabled"] is True
        job = await conn.fetchrow("SELECT config FROM timescaledb_information.jobs WHERE hypertable_name = 'price_daily' AND proc_name = 'policy_compression'")
        assert job and f"{store_mod.COMPRESS_AFTER} days" in str(job["config"])
        seg = await conn.fetch("SELECT attname, segmentby_column_index, orderby_column_index, orderby_asc FROM timescaledb_information.compression_settings "
                               "WHERE hypertable_name = 'price_daily'")
        by = {r["attname"]: r for r in seg}
        assert by["symbol"]["segmentby_column_index"] == 1 and by["day"]["orderby_column_index"] == 1 and by["day"]["orderby_asc"] is False
    # a compressed chunk is still read and written as before
    today = date.today()
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM price_daily WHERE symbol = 'PXD'")
    await write(store, "PXD", series(120, today))
    async with store.pool.acquire() as conn:
        for c in await conn.fetch("SELECT format('%I.%I', chunk_schema, chunk_name) AS c FROM timescaledb_information.chunks "
                                  "WHERE hypertable_name = 'price_daily' AND range_end < now() - interval '40 days' AND NOT is_compressed"):
            try:
                await conn.execute("SELECT compress_chunk($1::regclass, if_not_compressed => TRUE)", c["c"])
            except asyncpg.exceptions.DuplicateObjectError:   # a chunk an earlier run left partly compressed: already in the state wanted
                pass
        assert await conn.fetchval("SELECT count(*) FROM timescaledb_information.chunks WHERE hypertable_name = 'price_daily' AND is_compressed") > 0
    assert len(await rows(store, "PXD")) == 120
    before = await rows(store, "PXD")
    assert await write(store, "PXD", series(120, today)) == 0             # unchanged: nothing written, compressed days left alone
    assert len(await rows(store, "PXD")) == 120
    s = series(120, today); s["c"][5] = 77.0                              # a change inside a compressed chunk still lands
    assert await write(store, "PXD", s) == 1
    after = await rows(store, "PXD")
    assert float(after[date.fromisoformat(s["t"][5])]["close"]) == 77.0 and len(after) == len(before)


@pytest.mark.integration
async def test_the_prune_drops_old_prices_and_old_candles(store):  # noqa: F811
    today = date.today()
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM daily_candles WHERE symbol = 'PXE'")
        await conn.executemany("INSERT INTO daily_candles (symbol, day, open, high, low, close, volume, exch) VALUES ('PXE', $1, 1, 1, 1, 1, 1, 'NSE')",
                               [(today - timedelta(days=k),) for k in (5, store_mod.CANDLE_DAYS - 5, store_mod.CANDLE_DAYS + 5, 1500)])
        await conn.execute("INSERT INTO price_daily (symbol, day, open, high, low, close, volume) VALUES ('PXE', $1, 1, 1, 1, 1, 1)",
                           today - timedelta(days=store_mod.PRICE_DAYS + 200))
        await conn.execute("INSERT INTO price_daily (symbol, day, open, high, low, close, volume) VALUES ('PXE', $1, 1, 1, 1, 1, 1)", today - timedelta(days=3))
        # the prune counts every old candle day in the table, and another test file in the same CI shard may have left some of its own
        # (seen 21 Dec 2026 after the shards were rebalanced: 6 instead of 2), so the expected count is read just before the prune
        old = await conn.fetchval("SELECT count(*) FROM daily_candles WHERE day < current_date - $1::int", store_mod.CANDLE_DAYS)
    out = await store.prune(keep_top=100000)
    async with store.pool.acquire() as conn:
        left = sorted((today - r["day"]).days for r in await conn.fetch("SELECT day FROM daily_candles WHERE symbol = 'PXE'"))
        assert left == [5, store_mod.CANDLE_DAYS - 5]
        p = sorted((today - r["day"]).days for r in await conn.fetch("SELECT day FROM price_daily WHERE symbol = 'PXE'"))
        assert p == [3]
    assert old >= 2 and out["candle_days"] == old and "price_days" in out      # PXE's two old days among them, every one dropped and counted


@pytest.mark.integration
async def test_a_price_write_that_meets_the_compression_job_is_tried_again_and_never_fails_the_report(store, monkeypatch):  # noqa: F811
    """A report save writes its prices in a savepoint: a deadlock with TimescaleDB's compression job (seen in the test suite) is tried again,
    and if it keeps happening the prices are left for the next save while the report itself is saved."""
    today = date.today()
    calls = {"n": 0}
    real = store_mod.Store._write_prices

    async def flaky(self, conn, symbol, daily, fail_times):
        calls["n"] += 1
        if calls["n"] <= fail_times:
            await conn.execute("SELECT 1")   # something done inside the savepoint first, then rolled back
            raise asyncpg.exceptions.DeadlockDetectedError("deadlock detected")
        return await real(self, conn, symbol, daily)

    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM price_daily WHERE symbol IN ('PXF', 'PXG')")
    monkeypatch.setattr(store_mod.Store, "_write_prices", lambda self, conn, s, d: flaky(self, conn, s, d, 1))
    assert await write(store, "PXF", series(20, today)) == 20 and calls["n"] == 2        # once busy, then written
    calls["n"] = 0
    monkeypatch.setattr(store_mod.Store, "_write_prices", lambda self, conn, s, d: flaky(self, conn, s, d, 99))
    async with store.pool.acquire() as conn, conn.transaction():                          # the report's own transaction carries on
        assert await store._upsert_prices(conn, "PXG", series(20, today)) == 0
        assert await conn.fetchval("SELECT 1") == 1
    assert calls["n"] == 3 and await rows(store, "PXG") == {}


async def _compressed_market(conn, syms, days=200):
    await conn.execute("DELETE FROM price_daily WHERE symbol = ANY($1::text[])", syms)
    today = date.today()
    await conn.executemany("INSERT INTO price_daily (symbol, day, open, high, low, close, volume) VALUES ($1, $2, 1, 1, 1, 1, 1)",
                           [(s, today - timedelta(days=k)) for s in syms for k in range(days)])
    for c in await conn.fetch("SELECT format('%I.%I', chunk_schema, chunk_name) AS c FROM timescaledb_information.chunks "
                              "WHERE hypertable_name = 'price_daily' AND range_end < now() - interval '40 days' AND NOT is_compressed"):
        try:
            await conn.execute("SELECT compress_chunk($1::regclass, if_not_compressed => TRUE)", c["c"])
        except asyncpg.exceptions.DuplicateObjectError:
            pass


@pytest.mark.integration
async def test_deletes_on_compressed_days_unpack_only_the_companies_named_on_every_run(store):  # noqa: F811
    """6 Dec 2026: the prune's sixth batch of companies failed every night with "tuple decompression limit exceeded" (445,389 rows unpacked, limit
    100,000): after five runs Postgres planned the prepared DELETE generically, `symbol = ANY($1)` was no longer a known value, and TimescaleDB unpacked
    every compressed day of every company. Here the generic plan is forced and the limit set low, so the same failure happens at once without a
    big table; the prune's batch and a report's price save then still go through, because they plan each call with its own values."""
    if not store.timescale:
        pytest.skip("TimescaleDB is not installed here; on the server and in CI it is (timescale/timescaledb image)")
    syms = [f"PZ{i:02d}" for i in range(30)]
    async with store.pool.acquire() as conn:
        await _compressed_market(conn, syms)
        await conn.execute("SET plan_cache_mode = force_generic_plan")                      # what Postgres picked on the server after five runs
        await conn.execute("SET timescaledb.max_tuples_decompressed_per_dml_transaction = 1000")   # one company is 200 rows; all of them are 6,000
        try:
            with pytest.raises(asyncpg.exceptions.PostgresError, match="decompression limit"):
                async with conn.transaction():                                                    # the old way: the whole table is unpacked
                    await conn.execute("DELETE FROM price_daily WHERE symbol = ANY($1::text[])", syms[:2])
            for i in range(0, 10, 2):                                                             # the prune's batches, more than five of them
                async with conn.transaction():
                    await store._plan_per_call(conn)
                    await conn.execute("DELETE FROM price_daily WHERE symbol = ANY($1::text[])", syms[i:i + 2])
            async with conn.transaction():                                                        # a report save that drops a compressed day
                s = series(200, date.today())
                gone = s["t"].pop(150); [s[k].pop(150) for k in "ohlcv"]
                await store._write_prices(conn, "PZ20", s)
            assert await conn.fetchval("SELECT count(*) FROM price_daily WHERE symbol = ANY($1::text[])", syms[:10]) == 0
            assert await conn.fetchval("SELECT count(*) FROM price_daily WHERE symbol = 'PZ20' AND day = $1", date.fromisoformat(gone)) == 0
            assert await conn.fetchval("SELECT count(*) FROM price_daily WHERE symbol = 'PZ21'") == 200           # other companies untouched
            assert await conn.fetchval("SHOW plan_cache_mode") == "force_generic_plan"                             # SET LOCAL ended with each transaction
        finally:
            await conn.execute("RESET plan_cache_mode")
            await conn.execute("RESET timescaledb.max_tuples_decompressed_per_dml_transaction")
            await conn.execute("DELETE FROM price_daily WHERE symbol = ANY($1::text[])", syms)
