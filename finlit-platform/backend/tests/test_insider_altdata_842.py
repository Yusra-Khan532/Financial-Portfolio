"""Task #842 (FinLit AI plans A9 and A10, part 2): insider trades and official monthly data readable by FinLit AI, in the ownership pages and in
the economy and industry documents.

These tests prove: the two tools are offered with their rules; get_insider_trades gives each trade as filed with its filing link and no signal
words; get_official_monthly_data gives each series with its month, unit and link, filters by topic or by a Learn doc (an industry or an economy
document), and says why UPI is not held; the industry route serves the economy documents (B11, B19, B21, B25, B01) with each source's state."""
from __future__ import annotations

import json
from datetime import date

import httpx
import pytest

from finlit.altdata import series, store as AS
from finlit.api import create_app
from finlit.ask import altdata as AAD, insider as AIT, tools as T
from finlit.feed import FILING_SOURCE
from finlit.mcp.gateway import Gateway
from test_integration import make_settings, store  # noqa: F401

pg = pytest.mark.integration


def test_the_tools_are_offered_with_their_rules():
    for name, mod in (("get_insider_trades", AIT), ("get_official_monthly_data", AAD)):
        assert T.BY_NAME[name] is mod.TOOL and T.DOING[name]
    names = [t.name for t in T.TOOLS]
    assert names.index("get_insider_trades") == names.index("get_unlisted_company") + 1
    assert names.index("get_official_monthly_data") == names.index("get_insider_trades") + 1
    d = next(x for x in T.definitions(False) if x["name"] == "get_insider_trades")
    assert d["input_schema"]["required"] == ["symbol"]
    assert "Never call a trade a buy or sell signal" in AIT.RULE and "never forecast" in AAD.RULE


def test_the_economy_documents_get_their_series():
    assert [s.key for s in series.for_doc("B11")][0] == "gst_gross" and {s.family for s in series.for_doc("B11")} == {"gst"}
    assert {s.family for s in series.for_doc("B19")} == {"vehicles"} and {s.family for s in series.for_doc("B21")} == {"upi"}
    assert {s.family for s in series.for_doc("B25")} == {"amfi"} and {s.family for s in series.for_doc("B01")} == {"gst", "vehicles", "amfi", "upi"}
    assert series.for_doc("B02") == ()


@pytest.fixture
async def app(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("TRUNCATE alt_point, alt_source, insider_trade, insider_read")
        await conn.execute("DELETE FROM feed_items WHERE dedupe LIKE 'test-842-%'")
        fid = await conn.fetchval("INSERT INTO feed_items (kind, title, symbol, company, source, link, item_date, category, auto, dedupe) "
                                  "VALUES ('news', 'Insider Trading / SAST', 'DABUR', 'Dabur India Ltd', $1, $2, $3, 'Insider Trading / SAST', true, "
                                  "'test-842-1') RETURNING id", FILING_SOURCE, "https://nsearchives.nseindia.com/corporate/DABUR_1.pdf", date(2026, 12, 10))
        await conn.execute(
            "INSERT INTO insider_trade (symbol, company, form, person, category, promoter, direction, how, mode, shares, value_rs, before_shares, "
            "before_pct, after_shares, after_pct, trade_from, filed, checked, feed_id, doc_key, row_no) VALUES ('DABUR', 'Dabur India Limited', "
            "'pit_form_c', 'Mukesh Kumar Mishra', 'employee', false, 'acquired', 'esop', 'ESOP', 3500, 1965250, 111200, 0.01, 114700, 0.01, "
            "'2026-12-09', '2026-12-10', 'shares', $1, 'k', 0)", fid)
        await AS.put_points(conn, [AS.Point("gst_gross", date(2026, 11, 1), 216548, "https://tutorial.gst.gov.in/x.pdf", date(2026, 11, 30), "c"),
                                   AS.Point("gst_gross", date(2026, 10, 1), 231290, "https://tutorial.gst.gov.in/y.pdf", date(2026, 10, 31), "c"),
                                   AS.Point("veh_total", date(2026, 11, 1), 4172236, "https://www.fada.in/z.pdf", None, "c")])
        await AS.record_family(conn, "upi", "refused", "route 1, NPCI: robots.txt asks automated readers to stay off")
        await AS.record_family(conn, "gst", "ok", None, "https://tutorial.gst.gov.in/x.pdf", date(2026, 11, 1))
    a = create_app(make_settings(), store=store)
    async with a.router.lifespan_context(a):
        yield a
    async with store.pool.acquire() as conn:
        await conn.execute("TRUNCATE alt_point, alt_source, insider_trade, insider_read")
        await conn.execute("DELETE FROM feed_items WHERE dedupe LIKE 'test-842-%'")


@pg
async def test_finlit_ai_reads_the_insider_trades_as_filed(app):
    gw = Gateway(app, "test", "127.0.0.1")
    try:
        out = await T.run(gw, "get_insider_trades", {"symbol": "dabur"})
        none = await T.run(gw, "get_insider_trades", {"symbol": "TCS"})
    finally:
        await gw.aclose()
    assert out["error"] is False
    text = out["text"]
    assert "Mukesh Kumar Mishra" in text and '"direction":"acquired"' in text and '"shares":3500' in text and "DABUR_1.pdf" in text
    assert "Never call a trade a buy or sell signal" in text
    assert none["error"] is False and "no insider-trading" in none["text"]


@pg
async def test_finlit_ai_reads_the_official_monthly_data(app):
    gw = Gateway(app, "test", "127.0.0.1")
    try:
        gst = await T.run(gw, "get_official_monthly_data", {"topic": "gst"})
        upi = await T.run(gw, "get_official_monthly_data", {"topic": "upi"})
        autos = await T.run(gw, "get_official_monthly_data", {"industry_doc": "B19"})
    finally:
        await gw.aclose()
    assert '"key":"gst_gross"' in gst["text"] and "216548" in gst["text"] and '"changeOnMonth":-6.37' in gst["text"] and "tutorial.gst.gov.in" in gst["text"]
    assert '"veh_total"' not in gst["text"]
    assert '"state":"refused"' in upi["text"] and "robots.txt" in upi["text"] and '"series":[]' in upi["text"]
    assert "4172236" in autos["text"] and '"gst_gross"' not in autos["text"]


@pg
async def test_the_economy_documents_route(app):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        r = await c.get("/api/alt-data/industry/B21")
        b11 = (await c.get("/api/alt-data/industry/B11")).json()
        bad = await c.get("/api/alt-data/industry/X99")
    body = r.json()
    assert r.status_code == 200 and r.headers["cache-control"] == "public, max-age=600"
    assert {s["key"] for s in body["series"]} == {"upi_volume", "upi_value"} and body["families"]["upi"]["state"] == "refused"
    assert b11["series"][0]["latest"]["value"] == 216548.0 and set(b11["families"]) == {"gst"}
    assert bad.status_code == 422
    assert json.dumps(body).count("investment advice") == 1
