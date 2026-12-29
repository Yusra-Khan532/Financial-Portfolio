"""Task #921 (PR D): every page's breadcrumb is visible in the server's HTML, the same list as its BreadcrumbList data; a fund leads up to its fund house
and an IPO to its year. The fund, house and IPO here are made up."""
import html
import json
import re

from finlit import fundhouses, seo
from finlit.learn import tree
from test_fund_houses_921 import Pool, app_of
from test_internal_links_921 import rendered
from test_seo import BASE

FUND = {"name": "Alpha Bluechip Fund", "amc": "Alpha Mutual Fund", "category": "Equity Scheme - Large Cap Fund", "active": True, "plan": "Direct", "option_class": "Growth"}
IPO = {"id": 11, "name": "Beta Foods", "board": "sme", "status": "listed", "openDate": "2025-12-30", "closeDate": "2026-01-01", "listingDate": "2026-01-06"}


def data(r) -> list:
    for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', r.head):
        d = json.loads(x)
        if d["@type"] == "BreadcrumbList":
            return [(i["name"], i["item"].removeprefix(BASE) or "/") for i in d["itemListElement"]]
    return []


def seen(r) -> list:
    nav = re.search(r'<nav aria-label="Breadcrumb">(.*?)</nav>', r.body)
    if not nav:
        return []
    return [(html.unescape(n), html.unescape(u)) for u, n in re.findall(r'<a href="([^"]+)">(.*?)</a>', nav.group(1))] + \
           [(html.unescape(n), None) for n in re.findall(r'<span aria-current="page">(.*?)</span>', nav.group(1))]


def test_every_kind_of_page_shows_the_trail_its_data_gives():
    term = next(iter(seo.TERMS))
    doc = next(d["slug"] for d in tree.phase1() if not d.get("canonical"))
    for path in ("/funds", "/etfs", "/ipo", "/companies", "/companies/t", "/stocks/TCS", f"/glossary/{term}", "/learn/fno-academy/delta", "/learn/paths/financial-ratios",
                 "/funds/house/example", "/ipo/year/2025", "/research/data", doc):
        r = rendered(path)
        want = data(r)
        assert len(want) >= 2 and seen(r) == want[:-1] + [(want[-1][0], None)], path
        assert r.body.count('aria-label="Breadcrumb"') == 1 and r.body.index('aria-label="Breadcrumb"') < r.body.index("<h1>"), path
        links = re.findall(r'<li><a href="([^"]+)"', r.body[r.body.index('<nav aria-label="Main pages">'):])
        assert not {u for _, u in want[:-1]} & set(links), path                                     # the shared block repeats none of them


def test_the_home_page_has_none():
    assert "Breadcrumb" not in seo.render_static(BASE, "").body


def test_a_fund_leads_up_to_its_house_and_an_ipo_to_the_year_bidding_opened():
    r = seo.render_fund(BASE, 1, {**FUND, "house": {"slug": "alpha", "name": "Alpha Mutual Fund"}})
    assert [u for _, u in seen(r)] == ["/", "/funds", "/funds/house/alpha", None]
    assert [u for _, u in seen(seo.render_fund(BASE, 1, FUND))] == ["/", "/funds", None]                       # no page for the house: no link to one
    r = seo.render_ipo(BASE, 11, IPO)
    assert seen(r) == [("Home", "/"), ("IPO", "/ipo"), ("IPO list 2025", "/ipo/year/2025"), ("Beta Foods IPO", None)]
    assert [u for _, u in seen(seo.render_ipo(BASE, 11, {**IPO, "openDate": None, "listingDate": None}))] == ["/", "/ipo", None]


def test_a_name_with_marks_in_it_is_escaped():
    r = seo.render_ipo(BASE, 11, {**IPO, "name": "A </script><b> & Co"})
    assert "<b>" not in r.body and seen(r)[-1][0] == "A </script><b> & Co IPO"


async def test_the_house_of_a_fund_never_breaks_the_fund_s_page():
    app = app_of(Pool())
    assert await fundhouses.house_of(app, "Alpha Mutual Fund") == {"slug": "alpha", "name": "Alpha Mutual Fund"}
    assert await fundhouses.house_of(app, "Alpha") is None and await fundhouses.house_of(app, "") is None      # another name with the same address is not it
    assert await fundhouses.house_of(app_of(Pool(fail=True)), "Alpha Mutual Fund") is None
