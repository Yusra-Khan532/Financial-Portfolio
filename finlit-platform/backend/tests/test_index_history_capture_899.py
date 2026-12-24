"""24 Dec 2026 (for #899, the coordinator; CMD-10 "gold vs Nifty over 20 years"): FinLit's index history (/api/indices/<code>/history) asked
FinEdge for five years only, so the Nifty 50 began on 23 Dec 2021, while the FinEdge capture had already asked FinEdge for each index's whole
price history (endpoint "index:price-historical", in 5-year windows back toward 1990, kept in finedge_raw). The index-history job reads those
stored answers into index_levels (no new provider call, FinEdge's own dates), and the history route serves the stored days older than the live
five years, up to MAX_YEARS. Idempotent: run twice, the same rows; a newer answer for a day wins. The job's result names, per index, the first and
last day and the row count (its run log is the proof)."""
import gzip
import hashlib
import json
from datetime import datetime

import pytest

from finlit import index_history as IH
from finlit import indices as IX
from finlit.jobs.registry import build_jobs
from test_auth import app, new_client  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401

CODES = ("ZZNIF50", "ZZSNSX")


def answer(code, days, close=100.0):
    return {"status": "Success", "index_symbol": code,
            "rows": [{"quote_date": d, "open_price": close, "high_price": close + 1, "low_price": close - 1, "close_price": close + i}
                     for i, d in enumerate(days)]}


async def _raw(conn, code, body, key, status=200, fetched="2026-12-20T00:00:00+00:00"):
    fetched = datetime.fromisoformat(fetched)
    raw = json.dumps(body).encode()
    await conn.execute("INSERT INTO finedge_raw (req_key, endpoint, path, params, symbol, http_status, bytes, sha256, body_gz, rows, fetched_at) "
                       "VALUES ($1, 'index:price-historical', '/index/market-price/historical', $2::jsonb, NULL, $3, $4, $5, $6, $7, $8)",
                       f"zz|{code}|{key}", json.dumps({"index_symbol": code, "from_date": "x", "to_date": "y"}), status, len(raw),
                       hashlib.sha256(raw).hexdigest(), gzip.compress(raw), len(body.get("rows") or []), fetched)


async def _clean(conn):
    await conn.execute("DELETE FROM finedge_raw WHERE req_key LIKE 'zz|%'")
    await conn.execute("DELETE FROM index_levels WHERE code = ANY($1::text[])", list(CODES))


@pytest.mark.integration
async def test_the_stored_answers_become_the_index_history_once(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await _clean(conn)
        await _raw(conn, "ZZNIF50", answer("ZZNIF50", ["2005-01-03", "2005-01-04", "2009-12-31"]), "w1")
        await _raw(conn, "ZZNIF50", answer("ZZNIF50", ["2021-12-23", "2021-12-24"], 17000.0), "w4")
        await _raw(conn, "ZZNIF50", {"status": "Error"}, "bad", status=500)                  # a failed answer is never read
        await _raw(conn, "ZZSNSX", answer("ZZSNSX", ["2024-12-26"], 78000.0), "w1")
    try:
        res = await IH.load_from_capture(store)
        by = {x["code"]: x for x in res["indices"]}
        assert by["ZZNIF50"] == {"code": "ZZNIF50", "first": "2005-01-03", "last": "2021-12-24", "rows": 5}
        assert by["ZZSNSX"] == {"code": "ZZSNSX", "first": "2024-12-26", "last": "2024-12-26", "rows": 1}
        assert res["status"] == "ok" and res["answers"] >= 3 and res["providerCalls"] == 0
        again = await IH.load_from_capture(store)                                           # idempotent: the same rows
        assert {x["code"]: x for x in again["indices"]}["ZZNIF50"]["rows"] == 5
        async with store.pool.acquire() as conn:
            row = await conn.fetchrow("SELECT c, o, h, l, source FROM index_levels WHERE code = 'ZZNIF50' AND d = '2005-01-04'")
            assert (row["c"], row["o"], row["h"], row["l"], row["source"]) == (101.0, 100.0, 101.0, 99.0, "finedge-capture")
            await _raw(conn, "ZZNIF50", answer("ZZNIF50", ["2005-01-04"], 250.0), "w1b", fetched="2026-12-22T00:00:00+00:00")
        await IH.load_from_capture(store)                                                    # a newer answer for a day wins
        async with store.pool.acquire() as conn:
            assert await conn.fetchval("SELECT c FROM index_levels WHERE code = 'ZZNIF50' AND d = '2005-01-04'") == 250.0
            await _raw(conn, "ZZNIF50", answer("ZZNIF50", ["2005-01-04"], 9.0), "w1old", fetched="2026-12-01T00:00:00+00:00")
        await IH.load_from_capture(store)                                                    # an older one never overwrites it
        async with store.pool.acquire() as conn:
            assert await conn.fetchval("SELECT c FROM index_levels WHERE code = 'ZZNIF50' AND d = '2005-01-04'") == 250.0
    finally:
        async with store.pool.acquire() as conn:
            await _clean(conn)


@pytest.mark.integration
async def test_the_history_route_reaches_back_as_far_as_the_stored_days(app):  # noqa: F811
    live = answer("ZZNIF50", ["2021-12-23", "2021-12-24", "2026-12-23"], 17000.0)
    async with app.state.store.pool.acquire() as conn:
        await _clean(conn)
        await _raw(conn, "ZZNIF50", answer("ZZNIF50", ["2005-01-03", "2009-12-31", "2021-12-23"], 1000.0), "w1")
    await app.state.store.redis.set("idx:px:ZZNIF50", IX.pack_saved(live))                  # the live five years, as saved
    await app.state.store.redis.delete("idx:feed")
    try:
        await IH.load_from_capture(app.state.store)
        async with new_client(app) as c:
            r = await c.get("/api/indices/ZZNIF50/history", params={"years": 20})
            assert r.status_code == 200
            body = r.json()
            days = [x["d"] for x in body["rows"]]
            assert days[0] == "2009-12-31" and days[-1] == "2026-12-23"                     # 20 years back from the newest day
            assert days.count("2021-12-23") == 1                                             # a day both have: the live answer's
            assert next(x for x in body["rows"] if x["d"] == "2021-12-23")["c"] == 17000.0
            assert body["stored"] == 1 and body["years"] == 20
            r5 = (await c.get("/api/indices/ZZNIF50/history")).json()                        # the default is still five years
            assert [x["d"] for x in r5["rows"]][0] == "2021-12-23" and r5["stored"] == 0
            assert (await c.get("/api/indices/ZZNIF50/history", params={"years": IX.MAX_YEARS + 1})).status_code == 422
    finally:
        await app.state.store.redis.delete("idx:px:ZZNIF50")
        async with app.state.store.pool.acquire() as conn:
            await _clean(conn)


def test_the_job_is_registered_light_daily_and_database_only():
    j = {x.name: x for x in build_jobs({})}["index-history"]
    assert j.args[0] == "index-history" and j.cls == "light" and j.weight_mb <= 150 and j.sla.kind == "hours"
    assert IX.MAX_YEARS >= 20
