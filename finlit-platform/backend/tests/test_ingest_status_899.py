"""22 Dec 2026 (for #899, the coordinator): 896 of the top 2,500 had no stored report; why could be read only on the server. GET /api/jobs/ingest
counts the loader's failed and refused runs of the last 7 days by reason, lists the top set's companies with no stored report with their last
reason, and counts the unbuilt companies up to prune's kept rank inside and outside the top set. Public: counts and symbols only."""
import json

import httpx
import pytest
from fastapi import FastAPI
from test_integration import make_settings, store  # noqa: F401

from finlit import ingest_status, worker
from finlit.finedge import FinEdgeClient
from finlit.ingest_status import reason_of


def test_a_refusal_counts_its_checks_not_each_period():
    errors = {"quality": [{"key": "dividend_return_FY24", "severity": "critical"}, {"key": "dividend_return_FY23", "severity": "critical"},
                          {"key": "quarter_sum_Mar 2026", "severity": "critical"}]}
    assert reason_of("rejected", errors) == "refused by the accuracy checks: dividend_return, quarter_sum"
    assert reason_of("rejected", json.dumps(errors)) == reason_of("rejected", errors)                       # stored as text or as JSON
    many = {"quality": [{"key": k} for k in ("a", "b", "c", "d", "e")]}
    assert reason_of("rejected", many) == "refused by the accuracy checks: a, b, c and 2 more"
    assert reason_of("rejected", {}) == "refused by the accuracy checks"


def test_a_failure_shows_a_scrubbed_reason_never_a_key():
    r = reason_of("failed", {"error": "GET https://data.finedgeapi.com/api/v1/x?token=abc123secretvalue -> 503 busy"})
    assert r.startswith("failed: ") and "abc123secretvalue" not in r and "token=" not in r
    assert reason_of("failed", {}) == "failed: no reason recorded"
    assert reason_of("failed", "plain text error") == "failed: plain text error"


@pytest.mark.integration
async def test_the_report_counts_reasons_and_lists_the_unbuilt_by_rank(store):  # noqa: F811
    async with FinEdgeClient(make_settings()) as client:
        await worker.refresh_universe(client, store)
        await worker.ingest_one(client, store, "RELIANCE")
    async with store.pool.acquire() as conn:
        ranked = [r["symbol"] for r in await conn.fetch(f"WITH ranked AS ({store.RANKED}) SELECT symbol FROM ranked ORDER BY rn")]  # nosec B608
        built = {r["symbol"] for r in await conn.fetch("SELECT DISTINCT symbol FROM snapshots WHERE statement = 'consolidated' AND section = 'financials'")}
        unbuilt = [s for s in ranked if s not in built]
        assert "RELIANCE" in built and len(unbuilt) >= 3
        a, b = unbuilt[0], unbuilt[1]
        await conn.execute("INSERT INTO ingest_runs (symbol, statement, status, errors, started_at) VALUES "
                           "($1, 'consolidated', 'failed', '{\"error\": \"timeout reading /financials\"}', now() - interval '2 hours'), "
                           "($1, 'consolidated', 'failed', '{\"error\": \"timeout reading /financials\"}', now() - interval '1 hour'), "
                           "($2, 'consolidated', 'rejected', '{\"quality\": [{\"key\": \"quarter_sum_Mar 2026\"}]}', now() - interval '3 hours'), "
                           "($2, 'consolidated', 'failed', '{\"error\": \"old\"}', now() - interval '9 days')", a, b)
    try:
        top = len(ranked)
        rep = await ingest_status.report(store, top=top, keep=top)
        reasons = {x["reason"]: x["runs"] for x in rep["failures7d"]["byReason"]}
        assert reasons == {"failed: timeout reading /financials": 2, "refused by the accuracy checks: quarter_sum": 1}   # the 9-day-old run is out
        shown = {x["symbol"]: x for x in rep["neverBuilt"]["shown"]}
        assert shown[a]["lastReason"] == "failed: timeout reading /financials" and shown[a]["runs7d"] == 2
        assert shown[b]["lastReason"] == "refused by the accuracy checks: quarter_sum" and shown[b]["runs7d"] == 1
        assert [x["rank"] for x in rep["neverBuilt"]["shown"]] == sorted(x["rank"] for x in rep["neverBuilt"]["shown"])     # most important first
        assert "RELIANCE" not in shown and rep["neverBuilt"]["count"] == len(unbuilt)
        assert rep["neverBuilt"]["neverAttempted"] == len(unbuilt) - 2
        small = await ingest_status.report(store, top=1, keep=top)                    # a top set of one: the rest are outside it
        assert small["unbuiltToKeep"]["count"] == len(unbuilt)
        assert small["unbuiltToKeep"]["insideTopSet"] + small["unbuiltToKeep"]["outsideTopSet"] == len(unbuilt)
        assert set(rep) >= {"lendersPending", "financialsMissing"} and set(rep["lendersPending"]) == {"top", "outside"}

        ingest_status._cache.clear()
        app = FastAPI()
        app.state.store, app.state.settings = store, make_settings()
        app.include_router(ingest_status.router)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            res = await c.get("/api/jobs/ingest")
            assert res.status_code == 200 and res.headers["cache-control"].startswith("no-store")
            body = res.json()
            assert body["topSet"] >= 1 and "failures7d" in body and "@" not in json.dumps(body)        # counts and symbols only
            assert (await c.get("/api/jobs/ingest?statement=other")).status_code == 400
            again = (await c.get("/api/jobs/ingest")).json()
            assert again["at"] == body["at"]                                         # one read per two minutes: the second answer is the cached one
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM ingest_runs WHERE symbol = ANY($1::text[])", [a, b])
