"""23 Dec 2026 (for #899; the coordinator, from the owner's read-only ingest_runs result: NEOGEN, RANEHOLDIN, MANIPALHOS and VINATIORGA have
consolidated runs that all say ok or partial, the last on 21 Dec, and no stored statements; started_at equals finished_at in every row).
  * An ok run did store (save_snapshot writes unconditionally); the reports were then dropped by prune. Its guard kept a deep report's companies
    only by sector group, not the companies a live deep report CITES (learn/cited.py), which the rebuild order takes first: rebuilt, then dropped
    again. Now the guard keeps a cited company too ("cited").
  * A company ingest-all's per-company cap (INGEST_COMPANY_TIMEOUT_S) cut short was cancelled before ingest_one wrote its ingest_runs row: no row
    at all, so the attempt was invisible and the company looked untried since its last row. Now the cap writes the row ("failed", the reason and
    the calls made).
  * ingest_runs.started_at is the run's start (finished_at less its duration), not the moment the row is written."""
import asyncio
import json
from datetime import timedelta

from finlit import worker
from finlit.learn import cited

from test_integration import store  # noqa: F401
from test_prune_guard_899 import _captured, _company


class _Client:
    def __init__(self):
        self.calls = 0


async def test_a_company_cut_short_by_the_cap_writes_its_run_with_the_reason(store, monkeypatch):  # noqa: F811
    async def slow(client, store_, symbol, statement="consolidated", slim=False, low=False):
        client.calls += 7                                                     # seven provider calls made before the cap
        await asyncio.sleep(5)
        return {"symbol": symbol, "status": "ok"}
    monkeypatch.setattr(worker, "ingest_one", slow)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ingest_runs WHERE symbol = 'ZZSILENT'")
    got = await worker.ingest_many(_Client(), store, [("ZZSILENT", "consolidated")], parallel=1, company_timeout_s=0.3)
    assert got[0]["status"] == "failed" and got[0]["errors"]["error"] == "timed out after 0.3 s"
    async with store.pool.acquire() as conn:
        row = await conn.fetchrow("SELECT status, calls, errors, duration_ms, finished_at - started_at AS took FROM ingest_runs WHERE symbol = 'ZZSILENT'")
        await conn.execute("DELETE FROM ingest_runs WHERE symbol = 'ZZSILENT'")
    assert row is not None and row["status"] == "failed" and row["calls"] == 7
    assert json.loads(row["errors"]) == {"error": "timed out after 0.3 s"}
    assert row["duration_ms"] >= 300 and abs(row["took"].total_seconds() * 1000 - row["duration_ms"]) < 5


async def test_a_run_row_starts_when_the_run_started(store):  # noqa: F811
    await store.log_run("ZZSTART", "consolidated", "ok", 41, 93_500, {})
    async with store.pool.acquire() as conn:
        took = await conn.fetchval("SELECT finished_at - started_at FROM ingest_runs WHERE symbol = 'ZZSTART'")
        await conn.execute("DELETE FROM ingest_runs WHERE symbol = 'ZZSTART'")
    assert abs(took.total_seconds() - 93.5) < 0.01


async def test_prunes_guard_keeps_a_company_a_live_deep_report_cites(store, monkeypatch):  # noqa: F811
    async def live(conn, timeout=30):
        return ["ZZCITED"]
    monkeypatch.setattr(cited, "live_cited", live)
    async with store.pool.acquire() as conn:
        for sym in ("ZZCITED", "ZZPLAIN"):
            await _company(conn, sym, 300.0)                                  # under the size bar, no results, in no deep report's group
            await _captured(conn, sym)                                        # its statements held in the capture: the copy rule lets it go
    await store.redis.delete("viewed")
    try:
        async with store.pool.acquire() as conn:
            assert await store.prune_guard(conn, ["ZZCITED", "ZZPLAIN"]) == {"ZZCITED": "cited"}
        out = await store.prune(keep_top=0)
        async with store.pool.acquire() as conn:
            left = {r["symbol"] for r in await conn.fetch("SELECT DISTINCT symbol FROM snapshots WHERE symbol IN ('ZZCITED', 'ZZPLAIN')")}
        assert left == {"ZZCITED"} and out["kept_by_guard"].get("cited", 0) >= 1
    finally:
        async with store.pool.acquire() as conn:
            for t in ("finedge_plan", "snapshots", "scores", "company_classification", "companies"):
                await conn.execute(f"DELETE FROM {t} WHERE symbol IN ('ZZCITED', 'ZZPLAIN')")  # nosec B608 - fixed table names


async def test_a_failed_cited_read_never_stops_the_guard(store, monkeypatch):  # noqa: F811
    async def broken(conn, timeout=30):
        raise RuntimeError("database blinked")
    monkeypatch.setattr(cited, "live_cited", broken)
    async with store.pool.acquire() as conn:
        await _company(conn, "ZZBIGC", 50000.0)
        try:
            assert await store.prune_guard(conn, ["ZZBIGC"]) == {"ZZBIGC": "mcap"}
        finally:
            for t in ("snapshots", "scores", "company_classification", "companies"):
                await conn.execute(f"DELETE FROM {t} WHERE symbol = 'ZZBIGC'")  # nosec B608 - fixed table names


async def test_a_cited_unbuilt_company_whose_last_runs_said_ok_and_partial_comes_first(store):  # noqa: F811
    """The four's state on 23 Dec: no stored report, last rows an "ok" and a "partial" of 21 Dec (the on-demand lane), cited by a live report."""
    from finlit.finedge import FinEdgeClient
    from test_integration import make_settings
    async with FinEdgeClient(make_settings()) as client:
        await worker.refresh_universe(client, store)
    async with store.pool.acquire() as conn:
        ranked = [r["symbol"] for r in await conn.fetch(f"WITH ranked AS ({store.RANKED}) SELECT symbol FROM ranked ORDER BY rn")]  # nosec B608
        sym = ranked[-1]
        await conn.execute("DELETE FROM snapshots WHERE symbol = $1", sym)
        await conn.execute("DELETE FROM ingest_runs WHERE symbol = $1", sym)
        for status, ago in (("partial", timedelta(hours=46)), ("ok", timedelta(hours=45, minutes=59))):
            await conn.execute("INSERT INTO ingest_runs (symbol, statement, status, errors, started_at, finished_at) "
                               "VALUES ($1, 'consolidated', $2, '{}'::jsonb, now() - $3::interval, now() - $3::interval)", sym, status, ago)
    try:
        got = await store.pending_symbols("consolidated", 20, limit=1, keep=1, first=[sym])
        assert got and got[0] == sym
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM ingest_runs WHERE symbol = $1", sym)
