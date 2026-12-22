"""Task #806 (FinLit AI plan A12b part 4, part of #790): the unlisted companies everywhere else.

The owner (18 Dec 2026): "In the deep documents there should be also unlisted companies, not only listed companies. Apply this update to everywhere
where it is to be updated." These tests prove: the public routes /api/unlisted/* (the same for everyone, marked public); FinLit AI's tool names a
company as unlisted with each figure's source and period and never a price-based figure; the Learn search lists unlisted companies, opening their
industry document; the Global Desk's entity names include them as unl:<key> (never co:, never a lone word); the scorecard's Coverage row counts them.
"""
from __future__ import annotations

from datetime import date

import httpx
import pytest

from finlit.api import create_app
from finlit.ask import tools as T
from finlit.ask import unlisted as AU
from finlit.mcp.gateway import Gateway
from finlit.unlisted import store as S
from finlit.world import entities as E
from test_integration import make_settings, store  # noqa: F401
from test_unlisted_791 import _fresh, fig

pg = pytest.mark.integration


# ---------- pure ----------
def test_entity_names_take_unlisted_companies_without_taking_a_lone_word_or_a_listed_name():
    b = E.build([{"symbol": "MARUTI", "name": "Maruti Suzuki India Ltd", "nse_code": "MARUTI"}],
                unlisted=[{"key": "kia-india", "name": "Kia India Private Limited", "cin": "U34100AP2017FTC105000"},
                          {"key": "toyota-kirloskar-motor", "name": "Toyota Kirloskar Motor Private Limited"},
                          {"key": "copy", "name": "Maruti Suzuki India Limited"}])
    kia = b.entities["unl:kia-india"]
    assert kia["kind"] == "company" and kia["codes"] == {"unlisted": "kia-india", "cin": "U34100AP2017FTC105000"} and kia["source"] == "companies"
    keys = {a.norm for a in b.aliases if a.entity_id == "unl:kia-india"}
    assert "kia india" in keys and "kia" not in keys                                     # "Kia India Private Limited" is written "Kia India"
    assert not any(a.norm == "toyota" for a in b.aliases if a.entity_id.startswith("unl:"))  # the world's Toyota stays the world's
    assert "unl:copy" not in b.entities                                                  # a listed company's name is the listed company
    assert not any(e.startswith("co:") and "kia" in e.lower() for e in b.entities)


def test_the_scorecard_lines():
    lines = S.coverage_lines({"companies": 117, "documents": 20, "companies_with_figures": 70, "figures": 600, "newest_period_end": "2026-11-30",
                              "families": [{"state": "ok"}, {"state": "failed"}, {"state": "not_built"}]})
    assert lines[0].startswith("Unlisted companies: 117 in 20 industry documents, 70 with reported figures (600 current figures")
    assert "1 of 2 read families answered" in lines[1] and "1 family not built yet" in lines[1]
    assert S.coverage_lines({"companies": 0, "families": []})[1] == "Unlisted sources: not read yet."


def test_the_ai_tool_is_offered_with_its_rule():
    assert T.BY_NAME["get_unlisted_company"] is AU.TOOL and T.DOING["get_unlisted_company"]
    d = next(x for x in T.definitions(False) if x["name"] == "get_unlisted_company")
    assert d["input_schema"]["required"] == ["name"] and "no share price" in d["description"]
    assert "never give a market value, P/E, P/B" in AU.RULE


# ---------- the routes, the Learn search and the AI tool (Postgres) ----------
@pytest.fixture
async def app(store):  # noqa: F811
    await _fresh(store)
    reg = S.load_register()
    await S.sync_companies(store.pool, reg["companies"], reg["basis"])
    await S.put_figures(store.pool, [
        fig(company="kia-india", measure="retail_units_pv", label="Retail registrations, passenger vehicles (FADA, from the RTOs)",
            period="November 2026", period_end=date(2026, 11, 30), value=31600, unit="vehicles",
            link="https://www.fada.in/images/press-release/x.pdf", quote="KIA INDIA PRIVATE LIMITED 31,600 6.67%", page=12),
        fig(company="tata-asset-management")])
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ('learn_docs', true) ON CONFLICT (name) DO UPDATE SET enabled = true")
    a = create_app(make_settings(), store=store)
    async with a.router.lifespan_context(a):
        yield a


def _client(app):
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


@pg
async def test_the_public_routes(app):
    async with _client(app) as c:
        r = await c.get("/api/unlisted/search", params={"q": "kia"})
        assert r.status_code == 200 and r.headers["cache-control"] == "public, max-age=600"
        body = r.json()
        assert body["companies"][0]["key"] == "kia-india" and body["companies"][0]["listed"] is False
        assert "no share price" in body["note"]
        assert (await c.get("/api/unlisted/search", params={"q": "BSNL"})).json()["companies"][0]["key"] == "bharat-sanchar-nigam"   # an alias
        assert (await c.get("/api/unlisted/search", params={"q": "k"})).json()["companies"] == []
        r = await c.get("/api/unlisted/company/kia-india")
        co = r.json()
        assert co["ownershipWords"] == "foreign-owned" and co["docId"].endswith("passenger-cars-utility-vehicles")
        f = co["figures"][0]
        assert (f["measure"], f["value"], f["period"], f["unit"], f["page"]) == ("retail_units_pv", 31600.0, "November 2026", "vehicles", 12)
        assert f["link"].startswith("https://www.fada.in/") and "31,600" in f["quote"]
        assert not any(S.price_measure(x["measure"]) for x in co["figures"])                # no price-based figure, ever
        assert (await c.get("/api/unlisted/company/nobody-here")).status_code == 404
        assert (await c.get("/api/unlisted/company/..%2Fetc")).status_code == 404
        ind = (await c.get("/api/unlisted/industry/A-I-automobile-and-auto-components--automobiles")).json()
        assert any(x["key"] == "kia-india" and x["figures"] for x in ind["companies"]) and "totals" in ind
        assert (await c.get("/api/unlisted/industry/not-a-doc")).status_code == 404
        cov = (await c.get("/api/unlisted/coverage")).json()
        assert cov["companies"] >= 100 and cov["figures"] == 2


@pg
async def test_a_company_listed_now_is_not_found_as_unlisted(app):
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO companies (symbol, name) VALUES ('TESTKIA', 'Kia India Pvt. Ltd.') ON CONFLICT (symbol) DO NOTHING")
    await S.mark_listed(app.state.store.pool)
    try:
        async with _client(app) as c:
            assert not any(x["key"] == "kia-india" for x in (await c.get("/api/unlisted/search", params={"q": "kia"})).json()["companies"])
            co = (await c.get("/api/unlisted/company/kia-india")).json()
            assert co["status"] == "listed" and "TESTKIA" in co["note"]
    finally:
        async with app.state.store.pool.acquire() as conn:
            await conn.execute("DELETE FROM companies WHERE symbol = 'TESTKIA'")
        await S.mark_listed(app.state.store.pool)


@pg
async def test_the_learn_search_lists_unlisted_companies(app):
    from finlit.learn import loader
    await loader.sync(app.state.store.pool, force=True)
    async with _client(app) as c:
        r = await c.get("/api/learn/search", params={"q": "Tata Asset"})
    hits = [x for x in r.json()["results"] if x.get("unlisted")]
    assert hits and hits[0]["kind"] == "company" and hits[0]["symbol"] == "unlisted:tata-asset-management"
    assert hits[0]["sub"].startswith("Unlisted (privately held) · ") and hits[0]["title"] == "Tata Asset Management Private Limited"


@pg
async def test_finlit_ai_names_the_company_as_unlisted_with_source_and_period(app):
    gw = Gateway(app, "test", "127.0.0.1")
    try:
        out = await T.run(gw, "get_unlisted_company", {"name": "Kia India"})
        missing = await T.run(gw, "get_unlisted_company", {"name": "No Such Company Pvt"})
    finally:
        await gw.aclose()
    assert out["error"] is False
    text = out["text"]
    assert '"unlisted":true' in text and "Kia India Private Limited" in text and "November 2026" in text and "fada.in" in text
    assert "never give a market value" in text                                         # the rule travels with the result
    assert not any(k in text for k in ('"marketCap"', '"pe":', '"pb":', '"price":'))
    assert missing["error"] is False and '"found":false' in missing["text"]


@pg
async def test_the_entity_job_writes_unlisted_entities(store):  # noqa: F811
    await _fresh(store)
    reg = S.load_register()
    await S.sync_companies(store.pool, reg["companies"], reg["basis"])
    got = await E.refresh(store.pool)
    assert got["unlisted"] == len(reg["companies"])
    async with store.pool.acquire() as conn:
        row = await conn.fetchrow("SELECT kind, name, status FROM entities WHERE id = 'unl:kia-india'")
        al = {r["norm"] for r in await conn.fetch("SELECT norm FROM entity_aliases WHERE entity_id = 'unl:kia-india'")}
    assert row["kind"] == "company" and row["status"] == "active" and "kia india" in al
