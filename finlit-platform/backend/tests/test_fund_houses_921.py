"""Task #921 (PR B): /funds/house/<slug>, one page per mutual fund house listing its Direct plan Growth funds, and the list of houses on /funds.
Every fund and house here is made up, except the names of the houses FinLit reads from AMFI (their addresses must not collide)."""
import html
import re
import time
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from finlit import fundhouses, seo, seo_lists
from finlit.mf import AMC_IDS
from finlit.web import mount_frontend
from test_seo import BASE, INDEX
from test_seo_company import ADVICE

ROWS = [{"code": 3, "name": "Alpha  Liquid Fund", "amc": "Alpha Mutual Fund", "category": "Debt Scheme - Liquid Fund"},
        {"code": 1, "name": "Alpha Bluechip Fund", "amc": "Alpha Mutual Fund", "category": "Equity Scheme - Large Cap Fund"},
        {"code": 2, "name": "Alpha <Mid> Cap Fund", "amc": "Alpha Mutual Fund", "category": "Equity Scheme - Mid Cap Fund"},
        {"code": 4, "name": "Beta Flexi Cap Fund", "amc": "beta & Sons Mutual Fund", "category": "Equity Scheme - Flexi Cap Fund"}]

OTHERS = [{"code": 5, "name": "ALPHA OLD BOND FUND", "amc": "Alpha Mutual Fund", "category": "Debt Scheme - Liquid Fund", "plan": "Regular", "option_class": "IDCW", "option_label": "Monthly IDCW"}]


class Pool:
    def __init__(self, rows=None, fail=False):
        self.rows, self.fail, self.reads = rows if rows is not None else ROWS, fail, 0

    def acquire(self):
        pool = self

        class C:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            async def fetch(self, q, *a):
                if q == fundhouses.OTHERS_SQL:            # task #922: read with the list, not counted
                    return OTHERS
                pool.reads += 1
                if pool.fail:
                    raise RuntimeError("database away")
                return pool.rows
        return C()


def app_of(pool):
    return SimpleNamespace(state=SimpleNamespace(store=SimpleNamespace(pool=pool)))


def test_the_houses_are_a_to_z_with_their_funds_by_type():
    h = fundhouses.houses_of(ROWS)
    assert list(h) == ["alpha", "beta-sons"] and h["alpha"]["count"] == 3
    assert [(g["label"], [f["code"] for f in g["funds"]]) for g in h["alpha"]["groups"]] == [("Equity", [1, 2]), ("Debt", [3])]     # the read is A to Z by name
    assert h["alpha"]["groups"][1]["funds"][0]["name"] == "Alpha Liquid Fund"


def test_a_fund_without_a_direct_growth_plan_has_a_link_and_is_not_counted():
    """Task #922: such a fund's pages were linked from no page."""
    h = fundhouses.houses_of(ROWS, OTHERS)["alpha"]
    assert h["count"] == 3 and h["others"] == [{"code": 5, "name": "Alpha Old Bond Fund Regular Monthly IDCW", "category": "Liquid"}]
    body = seo.render_fund_house(BASE, h).body
    assert '<h2>Funds without a Direct Growth plan (1)</h2><ul><li><a href="/funds/5">Alpha Old Bond Fund Regular Monthly IDCW</a>' in body and "has 3 funds on FinLit in the Direct plan" in body
    assert "without a Direct Growth plan" not in seo.render_fund_house(BASE, fundhouses.houses_of(ROWS)["alpha"]).body


def test_every_house_finlit_reads_has_its_own_address():
    slugs = [fundhouses.slug_of(n) for n in AMC_IDS]
    assert len(set(slugs)) == len(slugs) and all(seo.is_known(f"funds/house/{s}") is None for s in slugs)
    assert fundhouses.slug_of("ICICI Prudential Mutual Fund") == "icici-prudential" and fundhouses.slug_of("IL&FS Mutual Fund (IDF)") == "il-fs-idf"


def test_the_page_lists_each_fund_once_with_no_figure_that_ranks_it():
    r = seo.render_fund_house(BASE, fundhouses.houses_of(ROWS)["alpha"])
    text = html.unescape(re.sub(r"<[^>]+>", " ", r.body))
    assert f'<link rel="canonical" href="{BASE}/funds/house/alpha">' in r.head and r.robots == "index" and len(r.title) <= 70
    assert "Alpha Mutual Fund has 3 funds on FinLit in the Direct plan with the Growth option: 2 equity and 1 debt." in text
    assert [int(x) for x in re.findall(r'href="/funds/(\d+)"', r.body)] == [1, 2, 3] and "Alpha &lt;Mid&gt; Cap Fund" in r.body
    assert "not a ranking" in text and "%" not in text.split("What you can do on FinLit")[0] and not ADVICE.search(text.split("not a recommendation")[0])
    desc = re.search(r'<meta name="description" content="([^"]*)"', r.head).group(1)
    assert len(desc) <= 155


def test_a_house_with_as_many_funds_as_the_largest_stays_small():
    many = [{"code": i, "name": f"Example House Banking and Financial Services Opportunities Fund {i}", "amc": "Example House Mutual Fund",
             "category": "Equity Scheme - Sectoral/ Thematic"} for i in range(150)]
    assert len(seo.render_fund_house(BASE, fundhouses.houses_of(many)["example-house"]).body.encode()) < 60_000


async def test_one_read_an_hour_and_the_older_list_when_a_read_fails():
    pool = Pool()
    app = app_of(pool)
    assert list(await fundhouses.held(app)) == list(await fundhouses.held(app)) == ["alpha", "beta-sons"] and pool.reads == 1
    app.state.fund_houses["until"] = time.monotonic() - 1
    pool.fail = True
    assert "alpha" in await fundhouses.held(app) and "alpha" in await fundhouses.held(app) and pool.reads == 2          # tried again after a minute, not at once
    app.state.fund_houses["until"], pool.fail, pool.rows = time.monotonic() - 1, False, []
    assert "alpha" in await fundhouses.held(app)                                      # an empty answer never clears the list
    with pytest.raises(RuntimeError):
        await fundhouses.held(app_of(Pool(fail=True)))


async def test_the_addresses_the_data_and_the_list_on_the_funds_page(tmp_path):
    (tmp_path / "index.html").write_text(INDEX)
    app = FastAPI()
    app.state.settings = SimpleNamespace(public_site_url=BASE)
    app.state.store = app_of(Pool()).state.store
    app.include_router(fundhouses.router)
    assert mount_frontend(app, tmp_path)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        r = await c.get("/funds/house/beta-sons")
        assert r.status_code == 200 and "beta &amp; Sons Mutual Fund: all funds" in r.text and 'href="/funds/4"' in r.text
        for gone in ("/funds/house/not-a-house", "/funds/house", "/funds/house/a/b", "/funds/house/Not-A-House"):
            assert (await c.get(gone)).status_code == 404, gone
        r = await c.get("/funds/house/Alpha")                                       # task #917: another case is one 301 to the page
        assert r.status_code == 301 and r.headers["location"] == "/funds/house/alpha"
        hub = (await c.get("/funds")).text
        assert f"<h2>{seo_lists.HOUSES_HEADING}</h2>" in hub and '<a href="/funds/house/alpha">Alpha Mutual Fund</a> (3)' in hub
        md = await c.get("/funds/house/alpha.md")
        assert md.status_code == 200 and f"{BASE}/funds/house/alpha" in md.headers["link"]
        j = (await c.get("/api/mf/houses")).json()
        assert j["houses"][0] == {"slug": "alpha", "name": "Alpha Mutual Fund", "count": 3}
        one = await c.get("/api/mf/houses/alpha")
        assert one.json()["groups"][0]["funds"][0] == {"code": 1, "name": "Alpha Bluechip Fund", "category": "Large Cap"} and "public" in one.headers["cache-control"]
        assert (await c.get("/api/mf/houses/nope")).status_code == 404


# ---------------------------------------------------------------- the real tables and the real app
from test_auth import app, new_client  # noqa: E402,F401
from test_integration import ingested, store  # noqa: E402,F401


@pytest.mark.integration
async def test_the_houses_hold_exactly_the_sitemap_s_funds_and_the_route_is_not_read_as_a_scheme_code(app):  # noqa: F811
    pool = app.state.store.pool
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM mf_schemes WHERE code BETWEEN 990001 AND 990009")
        await conn.executemany("INSERT INTO mf_schemes (code, name, amc, scheme_type, category, plan, option_class, family, active, isin) VALUES ($1, $2, 'Zeta Mutual Fund', "
                               "'Open Ended', 'Equity Scheme - Large Cap Fund', $3, $4, 'zeta', $5, $6)",
                               [(990001, "Zeta Large Cap Fund", "Direct", "Growth", True, None), (990002, "Zeta Large Cap Fund", "Regular", "Growth", True, None),
                                (990003, "Zeta Large Cap Fund", "Direct", "IDCW", True, None), (990004, "Zeta Old Fund", "Direct", "Growth", False, None)])
        await conn.execute("INSERT INTO mf_schemes (code, name, amc, scheme_type, category, plan, option_class, option_label, family, active) SELECT * FROM (VALUES "
                           "(990006, 'Zeta Bond', 'Zeta Mutual Fund', 'Open Ended', 'Debt Scheme - Liquid Fund', 'Direct', 'IDCW', 'IDCW', 'zeta b', true), "
                           "(990007, 'Zeta Bond', 'Zeta Mutual Fund', 'Open Ended', 'Debt Scheme - Liquid Fund', 'Regular', 'Growth', 'Growth', 'zeta b', true), "
                           "(990008, 'Zeta Bond', 'Zeta Mutual Fund', 'Open Ended', 'Debt Scheme - Liquid Fund', 'Direct', 'Growth', 'Growth', 'zeta b', false)) v")
    try:
        app.state.fund_houses = None
        async with new_client(app) as c:
            r = await c.get("/api/mf/houses/zeta")
            assert r.status_code == 200, r.text
            assert [f["code"] for g in r.json()["groups"] for f in g["funds"]] == [990001]
            assert [(f["code"], f["name"]) for f in r.json()["others"]] == [(990007, "Zeta Bond Regular Growth")]      # task #922: one plan of a fund with no live Direct Growth
            assert any(h["slug"] == "zeta" and h["count"] == 1 for h in (await c.get("/api/mf/houses")).json()["houses"])
    finally:
        async with pool.acquire() as conn:
            await conn.execute("DELETE FROM mf_schemes WHERE code BETWEEN 990001 AND 990009")
        app.state.fund_houses = None
