"""The price-moves card's one query (Q6) against Postgres with TimescaleDB, as on the server: 500 index members with 500 days of daily prices each
in price_daily as a hypertable, every chunk older than 30 days compressed (one segment per company, as store._compress_prices sets it). The
query's time is printed and bounded. Skipped where TimescaleDB is not installed in the test database."""
from __future__ import annotations

import time
from datetime import date, timedelta

import pytest

from finlit.ask import pricemoves as P
from test_integration import store  # noqa: F401

pg = pytest.mark.integration
N, DAYS = 500, 500


@pg
async def test_one_query_over_five_hundred_members_on_compressed_chunks(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        if not await conn.fetchval("SELECT count(*) FROM pg_extension WHERE extname = 'timescaledb'"):
            pytest.skip("TimescaleDB is not installed in the test database")
        hyper = await conn.fetchval("SELECT count(*) FROM timescaledb_information.hypertables WHERE hypertable_name = 'price_daily'")
        assert hyper == 1, "price_daily should be a hypertable where TimescaleDB is installed"
        await conn.execute("DELETE FROM index_members WHERE index_code = 'NIFTY500'")
        await conn.execute("TRUNCATE price_daily")
        today = date.today()
        await conn.executemany("INSERT INTO companies (symbol, name) VALUES ($1, $2) ON CONFLICT (symbol) DO NOTHING",
                               [(f"P{i}", f"Price Co {i} Ltd") for i in range(N)])
        await conn.executemany("INSERT INTO index_members (index_code, symbol) VALUES ('NIFTY500', $1) ON CONFLICT DO NOTHING",
                               [(f"P{i}",) for i in range(N)])
        rows = [(f"P{i}", today - timedelta(days=d), 100.0 + i + d % 7, 101.0 + i, 99.0 + i, 100.0 + i + (d % 11), 1000 + d)
                for i in range(N) for d in range(DAYS) if (today - timedelta(days=d)).weekday() < 5]
        await conn.copy_records_to_table("price_daily", records=rows, columns=["symbol", "day", "open", "high", "low", "close", "volume"])
        await conn.execute("ALTER TABLE price_daily SET (timescaledb.compress, timescaledb.compress_segmentby = 'symbol', "
                           "timescaledb.compress_orderby = 'day DESC')")
        chunks = [r[0] for r in await conn.fetch("SELECT show_chunks('price_daily', older_than => (current_date - 30))::text")]
        for c in chunks:
            await conn.execute(f"SELECT compress_chunk('{c}', if_not_compressed => true)")
        await conn.execute("ANALYZE price_daily")
        compressed = await conn.fetchval("SELECT count(*) FROM timescaledb_information.chunks WHERE hypertable_name = 'price_daily' AND is_compressed")
        ask = {"code": "NIFTY500", "names": None, "period": {"months": 3, "days": 0, "since": None}}
        runs = {}
        for months in (3, 12):
            ask["period"] = {"months": months, "days": 0, "since": None}
            took = []
            for _ in range(3):
                t = time.perf_counter()
                got = await P.read(conn, ask)
                took.append(time.perf_counter() - t)
            runs[months] = took
        n = len(rows)
        await conn.execute("DELETE FROM index_members WHERE index_code = 'NIFTY500'")
        await conn.execute("TRUNCATE price_daily")
        await conn.execute("DELETE FROM companies WHERE symbol LIKE 'P%' AND name LIKE 'Price Co % Ltd'")
    assert len(got) == N and all(r["c0"] is not None and r["c1"] is not None for r in got)
    print(f"\nprice-moves query, {N} members, {n:,} daily rows, {compressed} of {len(chunks) + 1}+ chunks compressed: "
          + "; ".join(f"{m} months " + ", ".join(f"{x * 1000:.0f} ms" for x in v) for m, v in runs.items()))
    assert min(runs[12]) < P.TIMEOUT_MS / 1000
