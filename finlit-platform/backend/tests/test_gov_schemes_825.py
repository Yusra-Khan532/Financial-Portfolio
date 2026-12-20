"""FinLit AI plan A6 (task #825): central government schemes from official releases; outlays and periods only from a release that states them."""
import hashlib
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient

from finlit import schemes as S
from test_integration import store  # noqa: F401  (fixture)


def test_the_list_names_real_nse_industries_and_has_no_figures():
    raw = open(S.__file__.replace("schemes.py", "data/nse_classification.json")).read()
    names = {b["basic_industry"] for b in json.loads(raw)["basic_industries"]}
    for s in S.SEED:
        assert set(s.industries) <= names, (s.key, set(s.industries) - names)
        assert not any(ch.isdigit() for ch in s.what), s.key          # no figure is written by hand: they come from releases
        assert s.names and len(s.key) < 40
    assert len({s.key for s in S.SEED}) == len(S.SEED)


@pytest.mark.parametrize("title,keys", [
    ("Cabinet approves PLI Scheme for Automobile and Auto Component Industry", ["pli-auto"]),
    ("Production Linked Incentive scheme for Specialty Steel: 2nd round opens", ["pli-steel"]),
    ("Government approves 3 more semiconductor units under the India Semiconductor Mission", ["semicon-india"]),
    ("Over 1 crore households register for PM Surya Ghar: Muft Bijli Yojana", ["pm-surya-ghar"]),
    ("PLI scheme for white goods: 18 companies selected", ["pli-white-goods"]),
    ("Exports of engineering goods rise in November", []),
    ("PLI scheme review meeting chaired by Secretary", []),              # PLI alone names no scheme
])
def test_releases_are_linked_only_to_the_scheme_they_name(title, keys):
    assert S.match(title) == keys


def test_outlay_and_period_only_when_the_release_states_them():
    assert S.outlay("Cabinet approves ₹7,280 crore scheme to promote rare earth permanent magnet manufacturing") == Decimal("7280")
    assert S.outlay("The scheme with a total outlay of Rs. 1.97 lakh crore over five years") == Decimal("197000.00")
    assert S.outlay("Companies under the scheme invested ₹1,46,000 crore and made sales of ₹12.5 lakh crore") is None   # other amounts are never an outlay
    assert S.period("to be implemented from 2021-22 to 2025-26") == "2021-22 to 2025-26"
    assert S.period("for a period of five years") == "5 years" and S.period("the next phase") is None
    got = S.read_release({"title": "Cabinet approves ₹7,280 crore scheme to promote rare earth permanent magnet manufacturing", "summary": None})
    assert got["schemes"] == ["rare-earth-magnets"] and got["outlay"] == Decimal("7280") and not got["candidate"]
    new = S.read_release({"title": "Cabinet approves the National Critical Mineral Mission", "summary": ""})
    assert new["schemes"] == [] and new["candidate"]


async def _pib(conn, title, when, summary=None):
    h = hashlib.sha256(title.encode()).hexdigest()
    return await conn.fetchval(
        "INSERT INTO news_items (source_id, dedup_hash, dedup_key, url, title, title_simhash, published_at, kind, summary) "
        "VALUES ('pib-rss', $1, $1, $2, $3, 0, $4, 'official', $5) RETURNING id", h, "https://pib.gov.in/PressReleasePage.aspx?PRID=" + h[:6], title, when, summary)


@pytest.mark.integration
async def test_the_job_links_releases_keeps_the_newest_outlay_and_candidates_and_the_route_and_tool_read_it(store):  # noqa: F811
    now = datetime.now(timezone.utc)
    async with store.pool.acquire() as conn:
        exists = await conn.fetchval("SELECT EXISTS (SELECT 1 FROM world_sources WHERE id = 'pib-rss')")
        if not exists:
            pytest.skip("the world sources are not registered in this test database")
        await conn.execute("TRUNCATE gov_scheme_releases, gov_scheme_candidates, gov_scheme_state")
        await conn.execute("DELETE FROM gov_schemes")
        await conn.execute("DELETE FROM news_items WHERE source_id = 'pib-rss' AND title LIKE '%[t825]%'")
        ids = [await _pib(conn, "Cabinet approves PLI scheme for automobile and auto components with an outlay of ₹25,938 crore [t825]", now - timedelta(days=400)),
               await _pib(conn, "PLI scheme for automobile: outlay of ₹26,058 crore from 2022-23 to 2026-27 [t825]", now - timedelta(days=30)),
               await _pib(conn, "Cabinet approves the National Critical Mineral Mission [t825]", now - timedelta(days=2)),
               await _pib(conn, "Minister visits a steel plant [t825]", now - timedelta(days=1))]
    try:
        out = await S.run(store)
        assert out["read"] >= 4 and out["linked"] == 2 and out["candidates"] >= 1 and out["seeded"] == len(S.SEED)
        async with store.pool.acquire() as conn:
            auto = await conn.fetchrow("SELECT * FROM gov_schemes WHERE key = 'pli-auto'")
            assert auto["outlay_cr"] == Decimal("26058") and auto["period"] == "2022-23 to 2026-27"
            assert json.loads(auto["outlay_source"])["url"].startswith("https://pib.gov.in/")
            assert await conn.fetchval("SELECT title FROM gov_scheme_candidates WHERE news_item_id = $1", ids[2])
        again = await S.run(store)
        assert again["read"] == 0 and again["linked"] == 0 and again["seeded"] == 0           # nothing read twice
        assert not await S.has_work(store)

        from fastapi import FastAPI
        app = FastAPI()
        app.include_router(S.router)
        app.state.store = store
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
            r = await c.get("/api/schemes", params={"industry": "Auto Components & Equipments"})

            class Gw:                       # FinLit AI's tool reads the same route
                async def json(self, path, params=None, **k):
                    return (await c.get(path, params=params)).json()
            t = S.tool()
            got = await t.handler(Gw(), {"q": "PLI"})
            assert t.name == "get_government_schemes" and any(x["key"] == "pli-auto" for x in got.data["schemes"])
        body = r.json()
        assert r.status_code == 200 and "public" in r.headers["cache-control"]
        keys = [x["key"] for x in body["schemes"]]
        assert "pli-auto" in keys and "pli-steel" not in keys
        auto = next(x for x in body["schemes"] if x["key"] == "pli-auto")
        assert auto["outlayCrore"] == 26058 and auto["releases"][0]["date"] == (now - timedelta(days=30)).date().isoformat()
        assert "not investment advice" in body["note"]
    finally:
        async with store.pool.acquire() as conn:      # the test database only
            await conn.execute("DELETE FROM gov_scheme_releases WHERE news_item_id = ANY($1::bigint[])", ids)
            await conn.execute("DELETE FROM gov_scheme_candidates WHERE news_item_id = ANY($1::bigint[])", ids)
            await conn.execute("DELETE FROM news_items WHERE id = ANY($1::bigint[])", ids)
