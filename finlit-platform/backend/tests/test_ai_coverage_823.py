"""FinLit AI plan A8 (task #823): every data family checked three ways (FinLit AI reads it, a document carries it, it is fresh)."""
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from test_integration import store  # noqa: F401  (fixture)

from finlit.ask import coverage as C

NOW = datetime(2026, 12, 20, 12, tzinfo=timezone.utc)
MIG = Path(__file__).resolve().parents[1] / "finlit" / "migrations"


def test_every_named_tool_job_and_table_exists():
    from finlit.jobs.registry import build_jobs
    tools, jobs = C.tool_names(), {j.name for j in build_jobs({})}
    tables = set(re.findall(r"CREATE TABLE IF NOT EXISTS ([a-z_0-9]+)", "\n".join(p.read_text() for p in MIG.glob("*.sql"))))
    for f in C.FAMILIES:
        assert set(f.tools) <= tools, (f.key, set(f.tools) - tools)
        assert set(f.jobs) <= jobs, (f.key, set(f.jobs) - jobs)
        assert set(f.tables) <= tables, (f.key, set(f.tables) - tables)
    assert len({f.key for f in C.FAMILIES}) == len(C.FAMILIES)
    # the families the plan names (companies, filings, KPIs, shareholding, deals, corporate actions in the filings, results calendar, sectors,
    # economy, schemes, world, funds, ETFs, IPOs, the member's own data) are all here
    assert {"companies", "filings", "kpis", "shareholding", "deals", "calendar", "sectors", "economy", "schemes", "world", "funds", "etfs", "ipos",
            "member"} <= {f.key for f in C.FAMILIES}


def test_three_checks_and_gaps():
    f = C.Family("deals", "Deals", ("market_deals",), ("get_bulk_block_deals",), ("deals",), sections=(("T8", "flows"),), fresh_hours=36)
    ok = C.check_family(f, {"get_bulk_block_deals"}, {("T8", "flows"): 2}, {}, {"deals": NOW - timedelta(hours=3)}, {"market_deals": 500}, NOW)
    assert (ok["read"], ok["inDoc"], ok["fresh"], ok["covered"], ok["rows"], ok["docs"]) == ("yes", "yes", "yes", True, 500, 2)
    bad = C.check_family(f, set(), {}, {}, {"deals": NOW - timedelta(days=3)}, {}, NOW)
    assert (bad["read"], bad["inDoc"], bad["fresh"], bad["covered"], bad["rows"]) == ("no", "no", "no", False, None)
    assert any("get_bulk_block_deals" in g for g in bad["gaps"]) and any("T8/flows" in g for g in bad["gaps"]) and any("Older than 36 h" in g for g in bad["gaps"])
    never = C.check_family(f, {"get_bulk_block_deals"}, {("T8", "flows"): 1}, {}, {}, {}, NOW)
    assert never["fresh"] == "no" and "Never finished a run: deals." in never["gaps"]


def test_no_tool_no_job_and_private_data():
    orders = next(f for f in C.FAMILIES if f.key == "orders")     # a Learn hub only; trade had this role until task #884, schemes until A6 (#825)
    r = C.check_family(orders, C.tool_names(), {}, {}, {}, {}, NOW)
    assert "FinLit AI has no tool that reads it." in r["gaps"] and "No job keeps it up to date." in r["gaps"] and not r["covered"]
    trade = next(f for f in C.FAMILIES if f.key == "trade")       # task #884: its tool and its job
    t = C.check_family(trade, C.tool_names(), {("T11", "us"): 2}, {}, {"trade-policy": NOW}, {}, NOW)
    assert t["read"] == "yes" and t["fresh"] == "yes" and t["covered"], t["gaps"]
    schemes = next(f for f in C.FAMILIES if f.key == "schemes")   # A6 (task #825): its tool and its job
    s = C.check_family(schemes, C.tool_names(), {("T1", "pol"): 3}, {}, {"gov-schemes": NOW}, {}, NOW)
    assert s["read"] == "yes" and s["fresh"] == "yes" and s["covered"], s["gaps"]
    member = next(f for f in C.FAMILIES if f.key == "member")
    m = C.check_family(member, C.tool_names(), {}, {}, {}, {}, NOW)
    assert (m["read"], m["inDoc"], m["fresh"], m["gaps"]) == ("yes", "n/a", "n/a", []) and m["covered"]


def test_filing_lines_count_as_documents_and_the_scorecard_row():
    filings = next(f for f in C.FAMILIES if f.key == "filings")
    r = C.check_family(filings, C.tool_names(), {}, {"filing": 40}, {j: NOW for j in filings.jobs}, {}, NOW)
    assert r["inDoc"] == "yes" and r["covered"]
    table = {"families": [r, C.check_family(next(f for f in C.FAMILIES if f.key == "schemes"), set(), {}, {}, {}, {}, NOW)], "builtAt": NOW.isoformat()}
    table["summary"] = C.summary(table["families"])
    row = C.scorecard_row(table)
    assert row["key"] == "families" and row["status"] == "short" and row["value"] == "1 of 2 data families fully covered"
    assert any(l.startswith("Government schemes and policy:") for l in row["lines"]) and row["numbers"]["summary"]["covered"] == 1


@pytest.mark.integration
async def test_build_reads_the_database_and_the_monthly_run_stores_a_row(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        rid = await conn.fetchval("INSERT INTO job_runs (job, started_at, finished_at, status) VALUES ('deals', now(), now(), 'ok') RETURNING id")
        try:
            table = await C.build(conn)
            deals = next(r for r in table["families"] if r["key"] == "deals")
            assert deals["fresh"] == "yes" and deals["lastRun"] and table["summary"]["families"] == len(C.FAMILIES)
            before = await conn.fetchval("SELECT count(*) FROM ai_coverage_runs")
        finally:
            pass
    try:
        out = await C.run(store)
        async with store.pool.acquire() as conn:
            assert out["status"] == "ok" and await conn.fetchval("SELECT count(*) FROM ai_coverage_runs") == before + 1
            assert (await C.previous(conn))["families"] == len(C.FAMILIES)
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM job_runs WHERE id = $1", rid)        # the test database only
