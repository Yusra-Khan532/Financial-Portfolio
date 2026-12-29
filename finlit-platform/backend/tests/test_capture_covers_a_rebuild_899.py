"""22 Dec 2026 (for #899, the coordinator: "after 26 Dec, can a dropped company be rebuilt from our capture alone, with no FinEdge call?"):
dataplatform's "frozen" mode (and the safety net once FinEdge refuses the key) serves each request from the FinEdge capture (finedge_raw): the exact
request, or for a request with a date window the newest stored answer of the same path and other parameters. So a report can be rebuilt from the
capture only if every request a build makes has a captured request it matches. This test records every request a full build of a company makes
(worker.ingest_one) and checks each against the capture's plan for that company (finedge_capture.company_rows), by the frozen rule."""
from datetime import date

from test_integration import make_settings, store  # noqa: F401

from finlit import worker
from finlit.dataplatform import ANNOUNCEMENTS_PATH, DATE_KEYS, _params_wo_token
from finlit.finedge import FinEdgeClient
from finlit.finedge_capture import company_rows, market_rows, req_key


def _frozen_match(path, params, planned):
    """The frozen rule (dataplatform.frozen): the exact request, or, with a date window, the same path and the same other parameters; one
    company's announcements from the capture's market-wide weekly copies (dataplatform._announcements_from_weeks)."""
    p = _params_wo_token(params)
    if req_key(path, p) in planned["keys"]:
        return True
    if path == ANNOUNCEMENTS_PATH and p.get("symbol"):
        return any(pp == ANNOUNCEMENTS_PATH and "symbol" not in pr for pp, pr in planned["windows"])
    if any(k in p for k in DATE_KEYS):
        rest = {k: str(v) for k, v in p.items() if k not in DATE_KEYS}
        return any(pp == path and pr == rest for pp, pr in planned["windows"])
    return False


async def test_every_request_of_a_full_build_has_a_captured_request_to_rebuild_from(store, monkeypatch):  # noqa: F811
    seen = []
    real = FinEdgeClient.get

    async def recording(self, path, params=None, *a, **kw):
        seen.append((path, dict(params or {})))
        return await real(self, path, params, *a, **kw)

    monkeypatch.setattr(FinEdgeClient, "get", recording)
    async with FinEdgeClient(make_settings()) as client:
        await worker.refresh_universe(client, store)
        seen.clear()
        await worker.ingest_one(client, store, "RELIANCE")
    assert seen, "the build made no provider request"
    rows = company_rows("RELIANCE", 1, date.today()) + market_rows(date.today())
    planned = {"keys": {r["req_key"] for r in rows},
               "windows": [(r["path"], {k: v for k, v in r["params"].items() if k not in DATE_KEYS}) for r in rows]}
    missing = sorted({req_key(p, _params_wo_token(q)) for p, q in seen if not _frozen_match(p, q, planned)})
    assert not missing, f"a rebuild from the capture alone would lack these requests: {missing}"



async def test_one_companys_announcements_come_from_the_captures_weekly_market_wide_copies(store):  # noqa: F811
    """The one request a build makes that the capture holds differently: announcements are copied market-wide, week by week (finedge_capture
    ANNOUNCEMENTS_RETIRED). The frozen read assembles one company's window from the weeks that overlap it, keeping only its rows."""
    import gzip
    import hashlib
    import json
    from finlit import dataplatform as dp
    from finlit.finedge_capture import req_key as rk

    async def week(lo, hi, rows):
        body = json.dumps({"data": rows}).encode()
        params = {"from_date": lo, "to_date": hi}
        async with store.pool.acquire() as conn:
            await conn.execute("INSERT INTO finedge_raw (req_key, endpoint, path, params, symbol, http_status, bytes, sha256, body_gz, rows) "
                               "VALUES ($1, 'corp-announcements', '/corp-announcements', $2::jsonb, NULL, 200, $3, $4, $5, $6)",
                               rk("/corp-announcements", params), json.dumps(params), len(body), hashlib.sha256(body).hexdigest(), gzip.compress(body), len(rows))
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM finedge_raw WHERE path = '/corp-announcements'")
    dp.set_pool(store.pool)
    try:
        await week("2026-12-07", "2026-12-13", [{"nse_code": "RELIANCE", "category": "Outcome", "announcement_date": "2026-12-09"},
                                                {"nse_code": "TCS", "category": "Outcome", "announcement_date": "2026-12-10"}])
        await week("2026-12-14", "2026-12-20", [{"stock_symbol": "RELIANCE", "category": "Board", "announcement_date": "2026-12-15"}])
        await week("2025-01-06", "2025-01-12", [{"nse_code": "RELIANCE", "category": "Old", "announcement_date": "2025-01-07"}])
        got = await dp.frozen("/corp-announcements", {"symbol": "RELIANCE", "from_date": "2026-12-01", "to_date": "2026-12-31", "token": "x"})
        assert got is not None
        payload, _ = got
        assert sorted(a["category"] for a in payload["data"]) == ["Board", "Outcome"]          # only RELIANCE's, only weeks in the window
        assert await dp.frozen("/corp-announcements", {"symbol": "RELIANCE", "from_date": "2027-03-01", "to_date": "2027-03-31"}) is None
        none = await dp.frozen("/corp-announcements", {"symbol": "NOSUCH", "from_date": "2026-12-01", "to_date": "2026-12-31"})
        assert none is not None and none[0]["data"] == []                                     # weeks held, nothing for that company: a real empty answer
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM finedge_raw WHERE path = '/corp-announcements'")
        dp.set_pool(None)
