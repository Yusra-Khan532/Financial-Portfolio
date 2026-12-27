"""The debt-change card's one query (Q15) against Postgres: 500 index members, each with a stored "financials" section of about 70 KB (the
balance sheet plus a padded quarterly part, larger than a real one), half of them with a standalone copy too, and their NSE industry. The query
takes the consolidated sheet first, cuts the balance-sheet part inside Postgres, and its time is printed and bounded."""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone

import pytest

from finlit.ask import debtcard as D
from test_integration import store  # noqa: F401

pg = pytest.mark.integration
N = 500


def body(i: int, statement: str) -> str:
    b = [1000.0 + i, 900.0 + i, 800.0 + i, 700.0 + i, 600.0 + i, 500.0 + i] if statement == "consolidated" else [1.0] * 6
    return json.dumps({"meta": {"symbol": f"S{i}", "statement": statement},
                       "yearly": {"bs": {"periods": ["FY21", "FY22", "FY23", "FY24", "FY25", "FY26"],
                                         "periodEnds": [f"20{n}-03-31" for n in range(21, 27)],
                                         "rows": {"borrowings": b, "cash": [10.0] * 6, "total_assets": [5000.0] * 6}},
                                  "pl": {"rows": {"filler": ["x" * 60] * 1000}}},
                       "quarterly": {"rows": {"filler": ["y" * 60] * 150}}})


@pg
async def test_one_query_over_five_hundred_members_is_timed(store):  # noqa: F811
    now = datetime.now(timezone.utc)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM index_members WHERE index_code = 'NIFTY500'")
        await conn.execute("DELETE FROM snapshots WHERE symbol LIKE 'S%' AND section = 'financials'")
        await conn.executemany("INSERT INTO companies (symbol, name) VALUES ($1, $2) ON CONFLICT (symbol) DO NOTHING",
                               [(f"S{i}", f"Company {i} Ltd") for i in range(N)])
        await conn.executemany("INSERT INTO index_members (index_code, symbol) VALUES ('NIFTY500', $1) ON CONFLICT DO NOTHING",
                               [(f"S{i}",) for i in range(N)])
        await conn.executemany("INSERT INTO company_classification (symbol, industry, rule_version) VALUES ($1, $2, 1) ON CONFLICT (symbol) DO NOTHING",
                               [(f"S{i}", "Banks" if i % 10 == 0 else "Cement & Cement Products") for i in range(N)])
        snaps = [(f"S{i}", "consolidated", "financials", body(i, "consolidated"), "e", now) for i in range(N)]
        snaps += [(f"S{i}", "standalone", "financials", body(i, "standalone"), "e", now) for i in range(0, N, 2)]
        await conn.executemany("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ($1, $2, $3, $4, $5, $6) "
                               "ON CONFLICT (symbol, statement, section) DO UPDATE SET body = EXCLUDED.body", snaps)
        await conn.execute("ANALYZE snapshots")
        runs = []
        for _ in range(3):
            t = time.perf_counter()
            rows = await D.read(conn, "NIFTY500")
            runs.append(time.perf_counter() - t)
        got = D.compare(rows, 3)
        plan = "\n".join(r[0] for r in await conn.fetch("EXPLAIN (ANALYZE, VERBOSE, BUFFERS) " + D.SQL, "NIFTY500"))
        sent = sum(len(json.dumps(r["bs"])) for r in rows)
        await conn.execute("DELETE FROM index_members WHERE index_code = 'NIFTY500'")
        await conn.execute("DELETE FROM snapshots WHERE symbol LIKE 'S%' AND section = 'financials'")
        await conn.execute("DELETE FROM company_classification WHERE symbol LIKE 'S%'")
        await conn.execute("DELETE FROM companies WHERE symbol LIKE 'S%' AND name LIKE 'Company % Ltd'")
    assert len(rows) == N and all(r["statement"] == "consolidated" for r in rows)
    assert len(got["lenders"]) == 50 and len(got["moved"]) == 450 and all(m["change"] == -300.0 for m in got["moved"])
    size = len(body(1, "consolidated"))
    print(f"\ndebt-change query, {N} members, {size // 1000} KB a stored section (+{N // 2} standalone copies): "
          + ", ".join(f"{x * 1000:.0f} ms" for x in runs) + f"; sent back {sent // 1000} KB in all")
    assert "Index Only Scan using snapshots_pkey on public.snapshots x" in plan     # the statement chosen without reading a body
    assert plan.count("loops=500") >= 3
    assert min(runs) < D.TIMEOUT_MS / 1000
