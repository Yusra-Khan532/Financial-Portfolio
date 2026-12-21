"""Stored coverage (21 Dec 2026, the owner's permanent fix): 484 of the top 2,500 companies had lost their stored report (a prune keeping only the
top 500, INGEST_LIMIT=500 on the server) while every job stayed green. The jobs now measure in the database how many of the top 1,000 and 2,500 have
their report and financials stored, and /api/jobs/status turns unhealthy, with the reason, below COVERAGE_MIN_TOP1000_PCT / _TOP2500_PCT."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from test_integration import make_settings, store  # noqa: F401

from finlit import snapshot, stored_coverage, worker
from finlit.finedge import FinEdgeClient
from finlit.jobs import status as jobs_status
from finlit.jobs.signals import BEAT_KEY

NOW = datetime(2026, 12, 21, 18, 0, tzinfo=timezone.utc)


def measured(top1000, top2500, at=NOW):
    def top(n, stored):
        return {"top": n, "companies": n, "reports": stored, "stored": stored, "pct": round(100.0 * stored / n, 1)}
    return {"at": at.isoformat(), "statement": "consolidated", "tops": [top(1000, top1000), top(2500, top2500)],
            "missing": {"top": 2500, "count": 2500 - top2500, "largest": [{"rank": 176, "symbol": "RBLBANK", "name": "RBL Bank Ltd", "report": False}]},
            "lenders": {"top": 2500, "afterInterest": {"top": 40, "all": 90}, "pending": {"top": 5, "all": 120}}}


# ---------------------------------------------------------------- the judgement (no database)

def test_the_21_december_picture_is_unhealthy_and_says_which_set_is_short_and_by_how_much():
    j = stored_coverage.judge(measured(962, 2016), {}, NOW)
    assert j["ok"] is False
    t1, t2 = j["tops"]
    assert (t1["pct"], t1["minPct"], t1["ok"]) == (96.2, 98.0, False) and (t2["pct"], t2["minPct"], t2["ok"]) == (80.6, 95.0, False)
    assert j["reason"] == ("stored reports below the minimum: top 1,000: 962 of 1,000 stored (96.2%, minimum 98%); "
                           "top 2,500: 2,016 of 2,500 stored (80.6%, minimum 95%)")
    assert j["missing"]["largest"][0]["symbol"] == "RBLBANK" and j["lenders"]["pending"]["all"] == 120


def test_at_or_above_both_minimums_it_is_ok_and_one_short_set_is_enough_to_fail():
    assert stored_coverage.judge(measured(980, 2375), {}, NOW)["ok"] is True                       # exactly 98% and 95%
    j = stored_coverage.judge(measured(990, 2300), {}, NOW)
    assert j["ok"] is False and "top 2,500" in j["reason"] and "top 1,000" not in j["reason"]


def test_the_minimums_are_settings_and_a_bad_value_keeps_the_default():
    env = {"COVERAGE_MIN_TOP1000_PCT": "90", "COVERAGE_MIN_TOP2500_PCT": "80"}
    assert stored_coverage.judge(measured(962, 2016), env, NOW)["ok"] is True
    assert stored_coverage.thresholds({"COVERAGE_MIN_TOP1000_PCT": "lots", "COVERAGE_MIN_TOP2500_PCT": ""}) == {1000: 98.0, 2500: 95.0}


def test_never_measured_is_unknown_never_an_alarm_and_an_old_figure_is_marked_old():
    j = stored_coverage.judge(None, {}, NOW)
    assert j["ok"] is None and j["reason"] is None and "not measured yet" in j["note"]
    old = stored_coverage.judge(measured(990, 2400, at=NOW - timedelta(hours=60)), {}, NOW)
    assert old["old"] is True and old["ageHours"] == 60.0 and old["ok"] is True
    assert stored_coverage.judge(measured(990, 2400, at=NOW - timedelta(hours=5)), {}, NOW)["old"] is False


def test_the_prune_and_the_nightly_refresh_both_measure_it_afterwards():
    src = Path(worker.__file__).read_text()
    ingest = src[src.index('elif args.cmd == "ingest-all":'):src.index('elif args.cmd == "probe":')]
    prune = src[src.index('elif args.cmd == "prune":'):src.index('elif args.cmd == "score-all":')]
    assert 'stored_coverage.refresh(store, "ingest-all")' in ingest
    assert prune.index('prune_record(store, "prune", info)') < prune.index('stored_coverage.refresh(store, "prune")')


# ---------------------------------------------------------------- measured in a real database


async def _forget(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM mf_meta WHERE key = $1", stored_coverage.KEY)


async def _summary(store, **change):  # noqa: F811
    async with store.pool.acquire() as conn:
        body = json.loads(await conn.fetchval("SELECT body FROM snapshots WHERE symbol = 'RELIANCE' AND statement = 'consolidated' AND section = 'summary'"))
        body["iqInputs"]["lender"] = change.get("lender", False)
        body["meta"].pop("lenderOp", None)
        if change.get("stamped"):
            body["meta"]["lenderOp"] = snapshot.LENDER_OP
        await conn.execute("UPDATE snapshots SET body = $1 WHERE symbol = 'RELIANCE' AND statement = 'consolidated' AND section = 'summary'", json.dumps(body))


@pytest.mark.integration
async def test_it_counts_reports_and_financials_in_the_stores_own_order_and_names_the_largest_missing(store):  # noqa: F811
    async with FinEdgeClient(make_settings()) as client:
        await worker.refresh_universe(client, store)
        await worker.ingest_one(client, store, "RELIANCE")
    async with store.pool.acquire() as conn:
        ranked = [r["symbol"] for r in await conn.fetch(f"SELECT symbol FROM ({store.RANKED}) x ORDER BY rn")]   # nosec B608 - fixed SQL
        held = {r["symbol"] for r in await conn.fetch("SELECT DISTINCT symbol FROM snapshots WHERE statement = 'consolidated' AND section = 'financials'")}
    try:
        cov = await stored_coverage.measure(store, NOW)
        t1, t2 = cov["tops"]
        assert t1["companies"] == min(1000, len(ranked)) and t2["companies"] == min(2500, len(ranked))
        assert t2["stored"] == len(held & set(ranked[:2500])) >= 1                                  # RELIANCE at least
        assert cov["missing"]["count"] == t2["companies"] - t2["stored"]
        names = [m["symbol"] for m in cov["missing"]["largest"]]
        assert len(names) == min(20, cov["missing"]["count"]) and "RELIANCE" not in names
        assert names == [s for s in ranked[:2500] if s not in held][:20]                            # largest first, in the store's order
        # a summary without its financials section is not stored (the half-stored case)
        async with store.pool.acquire() as conn:
            fin = await conn.fetchrow("SELECT * FROM snapshots WHERE symbol = 'RELIANCE' AND statement = 'consolidated' AND section = 'financials'")
            await conn.execute("DELETE FROM snapshots WHERE symbol = 'RELIANCE' AND statement = 'consolidated' AND section = 'financials'")
        try:
            half = await stored_coverage.measure(store, NOW)
            assert half["tops"][1]["stored"] == t2["stored"] - 1 and half["tops"][1]["reports"] == t2["reports"]
            assert any(m["symbol"] == "RELIANCE" and m["report"] is True for m in half["missing"]["largest"]) or half["missing"]["count"] > 20
        finally:
            async with store.pool.acquire() as conn:
                await conn.execute("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ($1, $2, $3, $4, $5, $6)",
                                   fin["symbol"], fin["statement"], fin["section"], fin["body"], fin["etag"], fin["generated_at"])
    finally:
        await _forget(store)


@pytest.mark.integration
async def test_lenders_after_interest_and_pending_are_live_counts_and_banks_are_left_out(store):  # noqa: F811
    async with FinEdgeClient(make_settings()) as client:
        await worker.refresh_universe(client, store)
        await worker.ingest_one(client, store, "RELIANCE")

    async def lenders():
        return (await stored_coverage.measure(store, NOW))["lenders"]
    try:
        await _summary(store, lender=False)
        base = await lenders()
        await _summary(store, lender=True, stamped=False)
        got = await lenders()
        assert got["pending"]["all"] == base["pending"]["all"] + 1 and got["pending"]["top"] == base["pending"]["top"] + 1
        await _summary(store, lender=True, stamped=True)
        got = await lenders()
        assert got["afterInterest"]["all"] == base["afterInterest"]["all"] + 1 and got["pending"] == base["pending"]
        await _summary(store, lender=True, stamped=False)
        async with store.pool.acquire() as conn:
            await conn.execute("""INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version)
                                  VALUES ('RELIANCE', 'Financial Services', 'Financial Services', 'Banks', 'Private Sector Bank', 'test', 1)
                                  ON CONFLICT (symbol) DO UPDATE SET industry = EXCLUDED.industry""")
        assert await lenders() == base                                                             # a bank: always after interest, not counted
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM company_classification WHERE symbol = 'RELIANCE' AND source = 'test'")
        await _summary(store, lender=False)
        await _forget(store)


@pytest.mark.integration
async def test_the_status_page_shows_it_and_turns_unhealthy_below_the_minimum_with_the_reason(store):  # noqa: F811
    env = {"FUND_LOADS_ENABLED": "0"}
    await store.redis.set(BEAT_KEY, json.dumps({"at": NOW.timestamp() - 30, "running": [], "dbOk": True}))
    try:
        await _forget(store)
        body = await jobs_status.build(store, store.redis, NOW, env)
        assert body["storedCoverage"]["ok"] is None and "stored reports" not in body["healthNote"]   # never measured: no alarm
        async with store.pool.acquire() as conn:
            await conn.execute("INSERT INTO mf_meta (key, value) VALUES ($1, $2::jsonb) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
                               stored_coverage.KEY, json.dumps(measured(962, 2016)))
        body = await jobs_status.build(store, store.redis, NOW, env)
        cov = body["storedCoverage"]
        assert cov["ok"] is False and body["healthy"] is False and cov["reason"] in body["healthNote"]
        assert cov["missing"]["largest"][0]["symbol"] == "RBLBANK" and cov["lenders"]["afterInterest"]["all"] == 90
        body = await jobs_status.build(store, store.redis, NOW, {**env, "COVERAGE_MIN_TOP1000_PCT": "90", "COVERAGE_MIN_TOP2500_PCT": "80"})
        assert body["storedCoverage"]["ok"] is True and "stored reports" not in body["healthNote"]
    finally:
        await _forget(store)


@pytest.mark.integration
async def test_refresh_keeps_the_measurement_and_the_command_prints_it(store, capsys):  # noqa: F811
    async with FinEdgeClient(make_settings()) as client:
        await worker.refresh_universe(client, store)
    try:
        cov = await stored_coverage.refresh(store, "ingest-all", NOW)
        assert cov["after"] == "ingest-all" and await stored_coverage.load(store) == json.loads(json.dumps(cov))
        capsys.readouterr()
        assert await worker.main(["stored-coverage"], settings=make_settings()) == 0
        out = capsys.readouterr().out
        printed = json.loads(out[out.index("{"):out.rindex("}") + 1])
        kept = await stored_coverage.load(store)
        assert kept["after"] == "manual" and [t["top"] for t in kept["tops"]] == [1000, 2500]
        assert printed["after"] == "manual" and [t["minPct"] for t in printed["tops"]] == [98.0, 95.0]
    finally:
        await _forget(store)


async def test_a_failed_measurement_never_raises_and_keeps_the_last_one():
    class Broken:
        RANKED = "SELECT 1"

        class pool:  # noqa: N801
            @staticmethod
            def acquire():
                raise RuntimeError("database away")
    assert await stored_coverage.refresh(Broken(), "prune") is None
    assert await stored_coverage.load(Broken()) is None
