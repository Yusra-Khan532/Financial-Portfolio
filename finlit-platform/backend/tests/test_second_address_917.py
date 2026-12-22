"""Task #917 (second part): a page asked for in another case, with a slash at the end or doubled, answers one 301 straight to its one address; a lookup
that fails asks a crawler to come back; rights entitlements are in no list; the fund houses and the IPO years are in the sitemap. Names are made up."""
import re
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from finlit import fundhouses, ipoapi, ipoyears, seo, web
from finlit.web import mount_frontend
from test_fund_houses_921 import ROWS, Pool
from test_ipo_crawler_757 import TODAY, Store
from test_ipo_years_921 import MADE
from test_seo import BASE, INDEX

GOOGLEBOT = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"


@pytest.mark.parametrize("path,one", [
    ("glossary/", "glossary"), ("Glossary", "glossary"), ("//GLOSSARY//Beta/", "glossary/beta"), ("stocks/tcs", "stocks/TCS"), ("Stocks/tcs/", "stocks/TCS"),
    ("stocks//M&M", "stocks/M&M"), ("etfs/niftybees", "etfs/NIFTYBEES"), ("etfs/Compare", "etfs/compare"), ("companies/T", "companies/t"), ("/", ""),
    ("ipo/1913/", "ipo/1913"), ("IPO/Year/2025", "ipo/year/2025"), ("funds/house/Alpha", "funds/house/alpha"), ("Learn/Paths/Financial-Ratios/", "learn/paths/financial-ratios"),
    ("superinvestors/name/Some%20Name/", "superinvestors/name/Some%20Name"), ("world/story/AbC/", "world/story/AbC"), ("Account/", "account"), ("Plans", "plans")])
def test_the_one_address(path, one):
    assert seo.one_address(path) == one and seo.one_address(one) is None          # the new address never moves again


@pytest.mark.parametrize("path", ["", "stocks/TCS", "stocks/M&M", "superinvestors/name/Some Name", "world/story/AbC", "API/x", "api/Stocks/", "assets/Index-AbC.js", "robots.txt/",
                                  "Sitemaps/pages.xml", "mcp/", ".well-known/Card/", "stocks/TCS.md", "Favicon.ICO", "forum/AbC"])
def test_what_never_moves(path):
    assert seo.one_address(path) is None


def test_no_address_of_the_sitemap_moves():
    xml = seo.sitemap_xml(BASE, [("TCS", None), ("M&M", None)], TODAY, seo.DIR_LETTERS, houses=("alpha",), ipo_years=("2025",), etfs=(("NIFTYBEES", None),), ipos=((1913, None),))
    import html
    for u in re.findall(r"<loc>([^<]+)</loc>", xml):
        p = html.unescape(u).removeprefix(BASE).lstrip("/")
        assert seo.one_address(p) is None and seo.redirect_for(p) is None, p


@pytest.fixture
def site(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text(INDEX)
    (tmp_path / "robots.txt").write_text("User-agent: *\n")
    monkeypatch.setattr(ipoapi, "_today", lambda: TODAY)
    monkeypatch.setattr(ipoapi, "_records", {"t": 0.0, "rows": None, "more": None, "task": None, "lock": None})
    monkeypatch.setattr(web, "BUSY_PAUSE_S", 0.0)
    seo._cache.clear()

    async def company(app, symbol):
        return ("Tata Consultancy Services Ltd", "IT") if symbol.upper() in ("TCS", "M&M") else None
    monkeypatch.setattr(web.seofacts, "page", company)

    def make(store):
        app = FastAPI()
        app.state.settings, app.state.store = SimpleNamespace(public_site_url=BASE), store
        assert mount_frontend(app, tmp_path)
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test")
    yield make
    seo._cache.clear()


async def test_one_301_straight_to_the_page_with_its_query(site):
    async with site(Store(MADE)) as c:
        for asked, to in (("/stocks/tcs/?tab=peers&q=a%20b", "/stocks/TCS?tab=peers&q=a%20b"), ("/STOCKS//tcs", "/stocks/TCS"), ("/stocks/m%26m", "/stocks/M&M"),
                          ("/Glossary/", "/glossary"), ("/ipo/11/", "/ipo/11"), ("/ipo//Year/2025/", "/ipo/year/2025"), ("/plans/?utm_source=x", "/plans?utm_source=x")):
            r = await c.get(asked)
            assert (r.status_code, r.headers.get("location")) == (301, to), asked
            assert (await c.get(to)).status_code == 200, to                                                 # the end of the way, not a chain
            assert (await c.head(asked)).status_code == 301, asked
        # an address that had moved for good goes to its last address at once, by its own rule for the query
        assert (await c.get("/Commodities/")).headers["location"] == "/macro"
        assert (await c.get("/IPO/All/?board=sme")).headers["location"] == "/ipo?view=all&board=sme"


async def test_a_page_that_does_not_exist_is_a_404_where_it_was_asked(site):
    async with site(Store(MADE)) as c:
        for gone in ("/stocks/nosuch/", "/ipo/999999/", "/No-Such-Page/", "/ipo/Year/1999"):
            r = await c.get(gone)
            assert r.status_code == 404 and "location" not in r.headers, gone


async def test_files_the_api_and_other_hosts_are_left_alone(site):
    async with site(Store(MADE)) as c:
        assert (await c.get("/robots.txt")).status_code == 200
        for path in ("/api/Stocks/", "/api/", "/assets/None.js", "/None.PNG"):
            r = await c.get(path)
            assert r.status_code == 404 and "location" not in r.headers, path
        for path in ("//example.test/", "//example.test/Glossary/", "/\\example.test/", "///glossary/"):      # never a way off the site
            r = await c.get("http://test" + path)
            to = r.headers.get("location", "/")
            assert to.startswith("/") and not to.startswith("//") and "\\" not in to, (path, to)


async def test_a_crawler_is_asked_to_come_back_when_the_list_is_not_at_hand_and_a_visitor_gets_the_app(site):
    async with site(Store(MADE, fail_bulk=True)) as c:
        for path in ("/ipo/year/2025", "/IPO/year/2025/"):
            r = await c.get(path, headers={"user-agent": GOOGLEBOT})
            assert r.status_code == 503 and r.headers["retry-after"] == "120" and r.headers["cache-control"] == "no-store", path
            r = await c.get(path)
            assert r.status_code == 200 and "location" not in r.headers, path
    async with site(SimpleNamespace(pool=Pool(fail=True))) as c:
        r = await c.get("/funds/house/alpha", headers={"user-agent": GOOGLEBOT})
        assert r.status_code == 503


def test_a_rights_entitlement_is_in_no_list_and_a_company_with_a_hyphen_is():
    rows = [("NATCO-RE", "Natco Rights", None), ("ESSEN-RE3", "Essen Rights", None), ("BAJAJ-AUTO", "Bajaj Auto Ltd", None), ("CORE", "Core Ltd", None)]
    assert [s for v in seo.bucket(rows).values() for s, _, _ in v] == ["BAJAJ-AUTO", "CORE"]
    xml = seo.sitemap_xml(BASE, [(s, None) for s, _, _ in rows], TODAY)
    assert re.findall(r"/stocks/([^<]+)<", xml) == ["BAJAJ-AUTO", "CORE"]


def test_the_houses_and_the_years_are_in_the_sitemap_without_a_made_up_day():
    years = ipoyears.years_of([ipoapi.row(dict(r), TODAY) for r in MADE.values()])
    rows = seo.sitemap_rows(BASE, [], TODAY, houses=tuple(fundhouses.houses_of(ROWS)), ipo_years=tuple(y for y in years if y))
    got = {re.search(r"<loc>([^<]+)</loc>", x).group(1).removeprefix(BASE): (part, day) for part, x, day in rows}
    assert got["/funds/house/alpha"] == ("funds", None) and got["/funds/house/beta-sons"] == ("funds", None)
    assert [p for p in got if p.startswith("/ipo/year/")] == ["/ipo/year/2026", "/ipo/year/2025", "/ipo/year/2024"] and got["/ipo/year/2025"] == ("pages", None)
