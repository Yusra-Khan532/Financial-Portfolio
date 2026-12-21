"""Task #867 point 5 (20 Dec 2026): FinLit AI gave HDFC Bank's profit without saying it was standalone, and without the consolidated figure.
get_financials now says which statements its figures are, carries the other basis's profit and loss when it is stored (otherBasis), and reads that
other basis only when stored: asking never queues a report build. The instructions say every profit, EPS and P/E figure names its basis."""
import copy
import json

from finlit.ask import service
from test_auth import app, new_client  # noqa: F401  (fixtures + helpers)
from test_integration import ingested, make_settings, store  # noqa: F401
from test_mcp import _mcp_admin_gate_open, ok, site  # noqa: F401  (task #905: the admin gate is opened for these tests)


async def _queued(store) -> int:
    return await store.queue_length()


async def test_stored_only_never_queues_a_build(app):  # noqa: F811
    store = app.state.store
    async with new_client(app) as c:
        before = await _queued(store)
        r = await c.get("/api/stocks/RELIANCE/financials", params={"statement": "standalone", "stored": "only"})
        assert r.status_code == 404 and r.json()["status"] == "not_stored"
        assert await _queued(store) == before and await store.redis.get("pending:RELIANCE:standalone") is None
        # a stored part is served as before
        r = await c.get("/api/stocks/RELIANCE/financials", params={"stored": "only"})
        assert r.status_code == 200 and r.json()["meta"]["statement"] == "consolidated"


async def test_the_basis_is_named_and_a_missing_other_basis_is_said(app):  # noqa: F811
    store = app.state.store
    async with new_client(app) as c:
        before = await _queued(store)
        res = await ok(c, "get_financials", {"symbol": "RELIANCE", "period": "annual", "limit": 3})
        assert res["data"]["statementBasis"] == "consolidated" and "otherBasis" not in res["data"]
        assert any("standalone statements are not stored" in n for n in res["notes"])
        assert await _queued(store) == before and await store.redis.get("pending:RELIANCE:standalone") is None   # nothing was queued


async def test_both_bases_come_back_when_both_are_stored(app):  # noqa: F811
    store = app.state.store
    async with new_client(app) as c:
        f = await site(c, "/api/stocks/RELIANCE/financials")
        alone = copy.deepcopy(f)
        alone["meta"]["statement"] = "standalone"
        rows = alone["yearly"]["pl"]["rows"]
        key = "netProfit" if "netProfit" in rows else next(iter(rows))
        rows[key] = [None if v is None else round(v * 0.8, 2) for v in rows[key]]
        alone["quarterly"]["pl"]["rows"] = {k: [None if v is None else round(v * 0.8, 2) for v in vs] for k, vs in alone["quarterly"]["pl"]["rows"].items()}
        await store.save_sections("RELIANCE", "standalone", {"financials": alone})
        try:
            res = await ok(c, "get_financials", {"symbol": "RELIANCE", "period": "annual", "limit": 3})
            d = res["data"]
            assert d["statementBasis"] == "consolidated" and d["otherBasis"]["statementBasis"] == "standalone"
            assert d["otherBasis"]["profitAndLoss"]["rows"][key] == rows[key][-3:]
            assert d["profitAndLoss"]["rows"][key] == f["yearly"]["pl"]["rows"][key][-3:]          # the main figures are unchanged
            assert d["otherBasis"]["profitAndLoss"]["periods"] == f["yearly"]["pl"]["periods"][-3:]
            assert any("files both bases" in n for n in res["notes"])
            q = (await ok(c, "get_financials", {"symbol": "RELIANCE", "period": "quarterly", "limit": 2}))["data"]
            assert q["otherBasis"]["profitAndLoss"]["rows"]["revenue"] == alone["quarterly"]["pl"]["rows"]["revenue"][-2:]
        finally:
            await store.save_sections("RELIANCE", "standalone", {"financials": None})


async def test_out_of_date_consolidated_figures_are_called_standalone(app):  # noqa: F811
    store = app.state.store
    async with new_client(app) as c:
        s = await site(c, "/api/stocks/RELIANCE")
        stale = copy.deepcopy(s)
        stale["dataQuality"]["basis"] = {"chosen": "standalone", "requested": "consolidated", "reason": "stale_consolidated"}
        await store.save_sections("RELIANCE", "consolidated", {"summary": stale})
        try:
            res = await ok(c, "get_financials", {"symbol": "RELIANCE"})
            assert res["data"]["statementBasis"] == "standalone" and "otherBasis" not in res["data"]
            assert any("consolidated statements are out of date" in n for n in res["notes"])
        finally:
            await store.save_sections("RELIANCE", "consolidated", {"summary": s})
        assert json.loads(json.dumps((await site(c, "/api/stocks/RELIANCE"))["dataQuality"].get("basis"))) == s["dataQuality"].get("basis")


def test_the_instructions_ask_for_the_basis_of_every_profit_figure():
    s = service.SYSTEM
    assert "Every profit, EPS and P/E figure names its basis" in s and "give both" in s and "otherBasis" in s
