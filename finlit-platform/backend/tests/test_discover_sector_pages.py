"""Each macro sector, sector and industry of Discover has its own title, description, heading and text from the stored board; a made-up one is a 404, and
one with fewer than five companies, or with the same list as a level above it, stays open but out of search. All companies here are made up."""
import html
import json
import re
from datetime import date
from pathlib import Path

import pytest

from finlit import seo, seo_lists, sitemapdays
from finlit.discovery import api, board
from finlit.hotcache import CACHE
from test_discover_theme_pages import ADVICE, BASE, BROAD, DEF, FRONT, NUC, desc_of, row, site, theme, words  # noqa: F401 (site is a fixture)


def level(i, mac, sc, ind, th=DEF, **kw):
    return {**row(i, th, ind=ind, **kw), "mac": mac, "sc": sc}


ROWS = [*[level(i, "Industrials", "Capital Goods", "Aerospace & Defense") for i in range(1, 6)], level(6, "Industrials", "Capital Goods", "Industrial Products", NUC, st="MoU / pilot"),
        *[level(i, "Industrials", "Construction", "Construction", BROAD, dd="2026-06-16") for i in range(10, 16)],
        *[level(i, "Healthcare", "Healthcare", "Pharmaceuticals & Biotechnology" if i < 26 else "Healthcare Services") for i in range(20, 32)],
        level(40, "Diversified", "Diversified", "Diversified", name="<b>Odd</b> Ltd"), level(41, None, None, None)]
BOARD = {"rows": ROWS, "days": 90, "themes": [theme(DEF, ROWS), theme(NUC, ROWS), theme(BROAD, ROWS, broad=True)]}
PAGES, THEMES = board.sector_pages(BOARD), board.theme_pages(BOARD)


def page(key):
    return seo.render_sector_page(BASE, key, PAGES, THEMES)


def hrefs(text):
    return [x for x in re.findall(r'href="([^"]+)"', text.split('<nav aria-label="Main pages">')[0]) if x.startswith("/discover/")]


def test_a_level_says_its_own_stored_figures():
    r = page("sectors/industrials")
    t = words(r)
    assert r.status == 200 and r.robots == "index" and r.title == "Industrials (Macro Sector): Listed Indian Companies | FinLit"
    assert r.body.count("<h1>") == 1 and "<h1>Industrials</h1>" in r.body and f'<link rel="canonical" href="{BASE}/discover/sectors/industrials">' in r.head
    assert "12 listed Indian companies on FinLit Discover are in NSE's Industrials macro sector." in t and desc_of(r).startswith("12 listed Indian companies")
    assert "not every listed company" in t and "dated 16 Jun 2026 to 20 Nov 2026" in t and "11 operating and 1 MoU / pilot" in t and "not proof of real business" in t
    assert page("sectors/industrials/capital-goods").title == "Capital Goods Sector: Listed Indian Companies | FinLit"
    assert page("industries/aerospace-and-defense").title == "Aerospace & Defense Industry: Listed Indian Companies | FinLit"
    ld = r.head
    assert "CollectionPage" in ld and "BreadcrumbList" in ld


def test_levels_link_to_the_ones_above_and_below_that_are_in_search():
    assert hrefs(page("sectors/industrials").body) == ["/discover/sectors/industrials/capital-goods", "/discover/sectors/industrials/construction", "/discover/themes/defence-and-aerospace"]
    cap = page("sectors/industrials/capital-goods")
    assert hrefs(cap.body)[:2] == ["/discover/sectors/industrials", "/discover/industries/aerospace-and-defense"] and "<li>Industrial Products (1)</li>" in cap.body
    assert hrefs(page("industries/aerospace-and-defense").body)[:2] == ["/discover/sectors/industrials", "/discover/sectors/industrials/capital-goods"]


def test_a_level_that_repeats_the_one_above_is_open_but_not_indexed_and_leads_to_it():
    for key, to in (("sectors/healthcare/healthcare", "sectors/healthcare"), ("industries/construction", "sectors/industrials/construction")):
        r = page(key)
        assert r.status == 200 and r.robots == "noindex" and "canonical" not in r.head and "the same companies" in words(r) and f"/discover/{to}" in hrefs(r.body), key
    health = page("sectors/healthcare")                      # its one sector repeats it, so it names that sector's industries itself
    assert health.robots == "index" and hrefs(health.body)[:2] == ["/discover/industries/healthcare-services", "/discover/industries/pharmaceuticals-and-biotechnology"]
    assert "/discover/sectors/healthcare/healthcare" not in hrefs(page("industries/healthcare-services").body)


def test_a_small_level_is_open_but_not_indexed_and_names_are_escaped():
    r = page("sectors/diversified")
    assert r.robots == "noindex" and "1 listed Indian company on FinLit Discover is in NSE's Diversified macro sector." in words(r)
    assert "&lt;b&gt;Odd&lt;/b&gt; Ltd (ZZ40)" in r.body and "<b>Odd" not in r.body
    assert sorted(k for k, s in PAGES.items() if seo.sector_indexed(s)) == ["industries/aerospace-and-defense", "industries/healthcare-services", "industries/pharmaceuticals-and-biotechnology",
                                                                           "sectors/healthcare", "sectors/industrials", "sectors/industrials/capital-goods", "sectors/industrials/construction"]


def test_companies_are_a_to_z_heads_are_unique_and_nothing_advises():
    out = [page(k) for k in PAGES]
    assert len({r.title for r in out}) == len({desc_of(r) for r in out}) == len(out)
    for r in out:
        assert len(html.unescape(r.title)) <= 65 and len(desc_of(r)) <= 155 and not ADVICE.search(r.title + desc_of(r) + words(r)), r.title
    assert re.findall(r'<li><a href="/stocks/(ZZ\d+)">', page("sectors/industrials/construction").body) == [f"ZZ{i}" for i in range(10, 16)]
    long = board.sector_pages({"rows": [level(1, "Industrials", "Capital Goods", "Agricultural, Commercial & Construction Vehicles")], "themes": []})
    assert seo.render_sector_page(BASE, "industries/agricultural-commercial-and-construction-vehicles", long, {}).title == "Agricultural, Commercial & Construction Vehicles Industry"


def test_an_industry_in_two_sectors_never_counts_as_a_copy_of_one():
    p = board.sector_pages({"rows": [level(1, "A", "B", "C"), level(2, "A", "D", "C")], "themes": []})
    assert p["industries/c"]["n"] == 2 and p["industries/c"]["same"] == "sectors/a" and p["sectors/a/b"]["same"] is None


def test_only_addresses_that_can_exist_are_looked_up():
    for p in ("discover/sectors/energy", "discover/sectors/energy/power", "discover/industries/power"):
        assert seo.is_known(p) is None and seo.render_generic(BASE, p).robots == "noindex", p
    for p in ("discover/sectors/a/b/c", "discover/industries/a/b", "discover/sectors/A", "discover/changes/zz", "discover/calls/zz", "discover/companies/x", "discover/zz"):
        assert seo.is_known(p) is False, p


def test_the_groups_the_server_knows_are_the_ones_the_page_has():
    model = (FRONT / "src" / "discovery" / "model.ts").read_text(encoding="utf-8")
    keys = re.findall(r'\bk: "([a-z-]+)"', model[model.index("export const EVENTS"):model.index("export const CORNERS")])
    known = seo.discover_groups()
    assert keys and {k.split("/")[1] for k in known if k.startswith("changes/")} == set(keys)
    assert len([k for k in known if k.startswith("calls/")]) == 8 and "calls/analyst-qanda-and-management-language-signals" in known


def test_the_browser_writes_the_same_words():
    src = (FRONT / "src" / "pages" / "Discovery.tsx").read_text(encoding="utf-8")
    assert "${said}: Listed Indian Companies" in src and "With the themes of their own investor presentations. Information only." in src


def test_the_sitemap_and_the_hub_list_what_may_be_indexed():
    given = tuple((k, date(2026, 11, 20)) for k, s in PAGES.items() if seo.sector_indexed(s))
    xml = seo.sitemap_xml(BASE, [], date(2026, 12, 26), sectors=given)
    assert f"<loc>{BASE}/discover/sectors/industrials/capital-goods</loc><lastmod>2026-11-20</lastmod>" in xml and xml.count("<loc>" + BASE + "/discover/") == len(given)
    assert hrefs(seo_lists.sectors_html(PAGES)) == ["/discover/sectors/healthcare", "/discover/sectors/industrials"] and seo_lists.sectors_html({}) == ""
    last = sitemapdays.listed(xml)                           # a busy database: web.py finds the same rows again in the last good copy
    assert sorted((p[len("discover/"):], d) for p, d in last.items() if p.startswith(("discover/sectors/", "discover/industries/"))) == sorted(given)
    assert 'part("sectors", read_sectors, kept_sectors)' in (Path(seo.__file__).parent / "web.py").read_text(encoding="utf-8")


# ---------------------------------------------------------------------------------------------------- the running site, on a made-up board
@pytest.fixture
def levels(site):  # noqa: F811
    site.board["b"] = BOARD
    return site


async def test_the_site_answers_each_level_with_its_own_page_and_a_made_up_one_with_404(levels):
    r = await levels.get("/discover/sectors/industrials/capital-goods")
    assert r.status_code == 200 and "<title>Capital Goods Sector: Listed Indian Companies | FinLit</title>" in r.text and "x-robots-tag" not in r.headers
    r = await levels.get("/discover/sectors/healthcare/healthcare")
    assert r.status_code == 200 and r.headers["x-robots-tag"].startswith("noindex") and "<h1>Healthcare</h1>" in r.text
    for p in ("sectors/not-real", "sectors/healthcare/capital-goods", "industries/not-real", "industries/capital-goods", "changes/not-real", "calls/not-real", "not-real"):
        assert (await levels.get(f"/discover/{p}")).status_code == 404, p
    for p in ("sectors", "changes", "changes/order", "calls", "companies"):
        assert (await levels.get(f"/discover/{p}")).status_code == 200, p
    assert (await levels.get("/discover/themes/nuclear-energy")).status_code == 200 and len(levels.built) == 1       # one board for all of them
    assert "/discover/sectors/industrials" in (await levels.get("/discover")).text


async def test_without_any_company_no_level_is_called_missing(levels):
    levels.board["b"] = {"rows": [], "themes": [], "days": 90}
    r = await levels.get("/discover/sectors/industrials")
    assert r.status_code == 200 and "NSE's" not in html.unescape(r.text.split("<main")[-1][:600])


async def test_a_new_board_gives_new_figures(levels):
    assert (await api.sector_pages(levels.app))["sectors/industrials"]["n"] == 12
    levels.board["b"] = {**BOARD, "rows": [*ROWS, level(50, "Industrials", "Construction", "Construction")]}
    CACHE.clear()
    assert (await api.sector_pages(levels.app))["sectors/industrials"]["n"] == 13
    json.dumps(await api.sector_pages(levels.app))
