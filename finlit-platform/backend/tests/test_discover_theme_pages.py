"""Each theme page of Discover (/discover/themes/<slug>) has its own title, description, heading and text from the stored board, a made-up theme is a
404, and a theme with fewer than five companies or a broad group stays open but out of search. All companies here are made up."""
import html
import json
import re
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from finlit import seo, seo_lists
from finlit.discovery import api, board
from finlit.discovery import keywords as K
from finlit.hotcache import CACHE
from finlit.web import mount_frontend

BASE = "https://finlitventures.com"
FRONT = Path(__file__).resolve().parents[2] / "frontend"
ADVICE = re.compile(r"\b(buy|sell|hold|avoid|accumulate|multibagger|top pick|best)\b", re.I)


def row(i, th, sec=(), st="Operating", ind="Aerospace & Defense", dd="2026-11-20", name=None):
    return {"s": f"ZZ{i:02d}", "n": name or f"Example {i:02d} Ltd", "th": th, "sec": list(sec), "st": st, "ind": ind, "dd": dd}


def theme(name, rows, broad=False, filings=0, merged=()):
    return {"name": name, "label": board.label_of(name), "slug": board.theme_slug(name), "broad": broad, "n": sum(r["th"] == name for r in rows),
            "also": sum(name in r["sec"] for r in rows), "news": {"filings": filings}, "verify": ["Check approved vendor status and order wins."], "merged": list(merged)}


DEF, NUC, QUA, REN, BROAD = "Defence & Aerospace", "Nuclear Energy", "Quantum & Frontier Computing", "Renewable Energy & Power", "Industrial Manufacturing & Capex"
ROWS = [row(1, DEF, name="Zeta Example Ltd"), row(2, DEF, st="Planned", ind="Finance", dd="2026-06-16"), row(3, DEF, name="alpha <Example> Ltd"), row(4, DEF, dd=None), row(5, DEF),
        row(6, NUC, [DEF], st="MoU / pilot"), row(7, REN, [QUA]), *[row(i, BROAD, [DEF]) for i in range(10, 17)]]
BOARD = {"rows": ROWS, "days": 90, "themes": [theme(DEF, ROWS, filings=14), theme(NUC, ROWS, filings=1), theme(QUA, ROWS), theme(REN, ROWS, merged=["Renewable Power"]),
                                              theme(BROAD, ROWS, broad=True, filings=1200)]}
PAGES = board.theme_pages(BOARD)


def words(r):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r.body.split('<nav aria-label="Main pages">')[0])))


def desc_of(r):
    return html.unescape(re.search(r'name="description" content="([^"]+)"', r.head).group(1))


def test_a_theme_says_its_own_stored_figures():
    r = seo.render_theme(BASE, "defence-and-aerospace", PAGES["defence-and-aerospace"])
    t = words(r)
    assert r.status == 200 and r.robots == "index" and r.title == "Defence & Aerospace: Listed Indian Companies | FinLit"
    assert "<h1>Defence &amp; Aerospace</h1>" in r.body and r.body.count("<h1>") == 1
    assert f'<link rel="canonical" href="{BASE}/discover/themes/defence-and-aerospace">' in r.head
    assert "5 listed Indian companies have Defence & Aerospace as their main theme, and 8 more mention it." in t and desc_of(r).startswith("5 listed Indian companies")
    assert "dated 16 Jun 2026 to 20 Nov 2026" in t and "4 operating and 1 planned" in t and "Aerospace & Defense (4) and Finance (1)" in t
    assert "14 exchange filings of the last 90 days name this theme" in t and "not proof of real business" in t
    ld = [json.loads(html.unescape(x)) for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', r.head, re.S)]
    assert "CollectionPage" in json.dumps(ld) and "BreadcrumbList" in json.dumps(ld)


def test_the_companies_are_a_to_z_and_escaped():
    body = seo.render_theme(BASE, "defence-and-aerospace", PAGES["defence-and-aerospace"]).body
    assert re.findall(r'<li><a href="/stocks/(ZZ\d+)">', body) == ["ZZ03", "ZZ02", "ZZ04", "ZZ05", "ZZ01"]
    assert "alpha &lt;Example&gt; Ltd (ZZ03)" in body and "<Example>" not in body


def test_small_and_broad_themes_are_open_but_not_indexed():
    for slug, says in (("nuclear-energy", "1 listed Indian company has Nuclear Energy as its main theme."), ("industrial-manufacturing-and-capex", "7 listed Indian companies have"),
                       ("quantum-and-frontier-computing", "No company on FinLit Discover has Quantum & Frontier Computing as its main theme now; 1 mentions it.")):
        r = seo.render_theme(BASE, slug, PAGES[slug])
        assert r.status == 200 and r.robots == "noindex" and "canonical" not in r.head and says in words(r), slug
    n = words(seo.render_theme(BASE, "nuclear-energy", PAGES["nuclear-energy"]))
    assert "The presentation is dated 20 Nov 2026." in n and "By the company's own sentences on the theme: 1 MoU / pilot." in n and "1 exchange filing of the last 90 days names" in n
    q = words(seo.render_theme(BASE, "quantum-and-frontier-computing", PAGES["quantum-and-frontier-computing"]))
    assert "How far along" not in q and "A to Z" not in q and "Exchange filings" not in q and "dated" not in q       # a figure that is not there is left out
    assert seo.THEME_MIN == 5 and [s for s, t in PAGES.items() if seo.theme_indexed(t)] == ["defence-and-aerospace"]


def test_every_theme_of_the_directory_has_its_own_head_that_fits_and_advises_nothing():
    names = [t for t in K.THEMES if board.theme_of(t) == t]
    rows = [row(i, t) for i, t in enumerate(names)]
    b = {"rows": rows, "days": 90, "themes": [theme(t, rows) for t in names]}
    for x in b["themes"]:
        x["verify"] = (board._directory_verify().get(x["name"]) or [])[:6]
    out = [seo.render_theme(BASE, s, t) for s, t in board.theme_pages(b).items()]
    assert len(out) >= 30 and len({r.title for r in out}) == len({desc_of(r) for r in out}) == len(out)
    for r in out:
        assert len(html.unescape(r.title)) <= 65 and len(desc_of(r)) <= 155 and not ADVICE.search(r.title + desc_of(r) + words(r)), r.title


def test_the_address_is_checked_before_any_lookup():
    assert seo.is_known("discover/themes/solar-technology") is None
    for p in ("discover/themes/Solar", "discover/themes/a--b", "discover/themes/solar/more", "discover/themes/<x>"):
        assert seo.is_known(p) is False, p
    for p in ("discover/sectors", "discover/changes", "discover/changes/order", "discover/changes/order-book", "discover/calls/management-guidance-and-outlook"):
        assert seo.is_known(p) is True, p
    assert seo.render_generic(BASE, "discover/themes/solar-technology").robots == "noindex"      # nobody looked it up: never indexed


def test_the_browser_writes_the_same_title():
    page = (FRONT / "src" / "pages" / "Discovery.tsx").read_text(encoding="utf-8")
    assert "${t.label}: Listed Indian Companies" in page and "as its main theme now" in page


def test_the_sitemap_lists_the_themes_it_is_given_with_their_day():
    xml = seo.sitemap_xml(BASE, [], date(2026, 12, 22), themes=(("defence-and-aerospace", date(2026, 11, 20)),))
    assert f"<loc>{BASE}/discover/themes/defence-and-aerospace</loc><lastmod>2026-11-20</lastmod>" in xml and xml.count("/discover/themes/") == 1


def test_the_hub_lists_only_the_themes_that_may_be_indexed():
    text = seo_lists.themes_html(PAGES)
    assert re.findall(r'href="([^"]+)"', text) == ["/discover/themes/defence-and-aerospace"] and "(5 companies)" in text and seo_lists.themes_html({}) == ""


# ---------------------------------------------------------------------------------------------------- the running site, on a made-up board
class Redis:
    def __init__(self):
        self.kv = {}

    async def get(self, k):
        return self.kv.get(k)

    async def set(self, k, v, **kw):
        self.kv[k] = v


class NoDatabase:
    def acquire(self):
        raise AssertionError("a theme page asks the kept board, never the database")


@pytest.fixture
def site(tmp_path, monkeypatch):
    built = []

    async def fake(store, **kw):
        built.append(1)
        return site_board["b"]
    site_board = {"b": BOARD}
    monkeypatch.setattr(board, "board", fake)
    CACHE.clear()
    (tmp_path / "index.html").write_text((FRONT / "index.html").read_text(encoding="utf-8"), encoding="utf-8")
    app = FastAPI()
    app.state.settings = SimpleNamespace(public_site_url=BASE)
    app.state.store = SimpleNamespace(pool=NoDatabase(), redis=Redis())
    app.include_router(api.router)
    mount_frontend(app, tmp_path)
    c = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
    yield SimpleNamespace(get=c.get, built=built, app=app, board=site_board)
    CACHE.clear()


async def test_the_site_answers_each_theme_with_its_own_page_and_a_made_up_one_with_404(site):
    r = await site.get("/discover/themes/defence-and-aerospace")
    assert r.status_code == 200 and "<title>Defence &amp; Aerospace: Listed Indian Companies | FinLit</title>" in r.text and "x-robots-tag" not in r.headers
    small = await site.get("/discover/themes/nuclear-energy")
    assert small.status_code == 200 and small.headers["x-robots-tag"].startswith("noindex") and "<h1>Nuclear Energy</h1>" in small.text
    for p in ("not-a-theme-xyz", "Defence", "defence-and-aerospace/more"):
        assert (await site.get(f"/discover/themes/{p}", follow_redirects=True)).status_code == 404, p    # capitals may first move to small letters (task #917)
    old = await site.get("/discover/themes/renewable-power", follow_redirects=False)
    assert old.status_code == 301 and old.headers["location"] == "/discover/themes/renewable-energy-and-power"
    assert len(site.built) == 1                    # one board for all of them, the same one the page reads
    assert (await site.get("/api/discovery/board")).json()["days"] == 90 and len(site.built) == 1


async def test_the_hub_never_builds_a_board_but_uses_the_kept_one(site):
    r = await site.get("/discover")
    assert r.status_code == 200 and "/discover/themes/defence-and-aerospace" not in r.text and site.built == []
    await site.get("/api/discovery/board")
    r = await site.get("/discover")
    assert 'href="/discover/themes/defence-and-aerospace"' in r.text and len(site.built) == 1
    CACHE.clear()                                  # the kept board has ended: the last figures of this process still serve the hub
    assert await api.theme_pages(site.app, build=False) == PAGES and len(site.built) == 1


async def test_without_any_company_no_theme_is_called_missing_or_empty(site):
    site.board["b"] = {"rows": [], "themes": [theme(DEF, [])], "days": 90}
    r = await site.get("/discover/themes/defence-and-aerospace")
    assert r.status_code == 200 and "No company on FinLit Discover" not in r.text


async def test_a_new_board_gives_new_figures(site):
    assert (await api.theme_pages(site.app))["nuclear-energy"]["n"] == 1
    rows = ROWS + [row(20, NUC)]
    site.board["b"] = {**BOARD, "rows": rows, "themes": [theme(NUC, rows)]}
    CACHE.clear()
    assert (await api.theme_pages(site.app))["nuclear-energy"]["n"] == 2


def test_a_busy_database_keeps_the_themes_of_the_last_good_sitemap():
    """Task #664: a page type that cannot be read takes its rows from the last copy; the themes are found in it again."""
    from finlit import sitemapdays
    xml = seo.sitemap_xml(BASE, [], date(2026, 12, 22), themes=(("defence-and-aerospace", date(2026, 11, 20)),))
    assert sitemapdays.under(sitemapdays.listed(xml), "discover/themes/") == [("defence-and-aerospace", date(2026, 11, 20))]
    assert 'part("themes", read_themes' in (Path(seo.__file__).parent / "web.py").read_text(encoding="utf-8")
