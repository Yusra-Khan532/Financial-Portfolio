"""One address per page (from the survey under task #915, 22 Dec 2026): answers under /api/ and copies of a page stay out of search results, so each page is
found at one address. The frontend half (the canonical address kept as the server sent it) is in frontend/src/lib/title.test.tsx."""
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI, Response
from starlette.responses import JSONResponse

from finlit import seo
from finlit.blog_articles import ARTICLES
from finlit.security import SecurityHeadersMiddleware
from finlit.web import mount_frontend

BASE = "https://finlitventures.com"
PUBLIC = Path(__file__).resolve().parents[2] / "frontend" / "public"


@pytest.fixture
def client(tmp_path):
    (tmp_path / "index.html").write_text('<html><head><title>x</title></head><body><div id="root"></div></body></html>')
    (tmp_path / "blog" / "pdf").mkdir(parents=True)
    for name in [a["slug"] for a in ARTICLES] + ["not-an-article"]:
        (tmp_path / "blog" / "pdf" / f"{name}.pdf").write_bytes(b"%PDF-1.4")
    app = FastAPI()
    app.state.settings = type("S", (), {"public_site_url": BASE})()

    @app.get("/api/deals")
    async def deals(format: str = "json"):
        return Response("a,b\n", media_type="text/csv; charset=utf-8") if format == "csv" else JSONResponse({"rows": []})

    @app.get("/api/feed.ics")
    async def own():
        return Response("x", media_type="text/calendar", headers={"X-Robots-Tag": "noindex, nofollow"})

    @app.get("/api/logos/TCS")
    async def logo():
        return Response(b"x", media_type="image/png")

    @app.get("/api/logos/same")
    async def same():
        return Response(status_code=304)

    app.add_middleware(SecurityHeadersMiddleware)
    assert mount_frontend(app, tmp_path)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def test_every_api_answer_is_kept_out_of_search_but_not_pictures(client):
    for path in ("/api/deals", "/api/deals?days=7&format=csv", "/api/deals?days=7&amp;format=csv", "/api/not-there"):
        assert (await client.get(path)).headers.get_list("x-robots-tag") == ["noindex"], path
    assert (await client.get("/api/feed.ics")).headers.get_list("x-robots-tag") == ["noindex, nofollow"]      # a route's own is kept, once
    for path in ("/api/logos/TCS", "/api/logos/same"):
        assert "x-robots-tag" not in (await client.get(path)).headers, path


async def test_a_public_page_is_untouched(client):
    r = await client.get("/")
    assert r.status_code == 200 and "x-robots-tag" not in r.headers and f'<link rel="canonical" href="{BASE}/">' in r.text


async def test_the_shell_s_file_name_moves_to_the_home_page(client):
    for path, to in (("/index.html", "/"), ("/index.html?utm_source=x", "/?utm_source=x")):
        r = await client.get(path)
        assert r.status_code == 301 and r.headers["location"] == to, path


async def test_an_article_s_pdf_names_its_article(client):
    for a in ARTICLES:
        r = await client.get(f"/blog/pdf/{a['slug']}.pdf")
        assert r.status_code == 200 and r.headers["link"] == f'<{BASE}/blog/{a["slug"]}>; rel="canonical"'
        assert seo.is_known(f"blog/{a['slug']}") is not False
    assert "link" not in (await client.get("/blog/pdf/not-an-article.pdf")).headers
    assert {p.stem for p in (PUBLIC / "blog" / "pdf").glob("*.pdf")} <= {a["slug"] for a in ARTICLES}      # every PDF on the site has its article


def test_the_site_never_asks_for_the_shell_by_its_file_name():
    """The 301 above would send such a caller round again; and robots.txt leaves /api open, so the noindex above can be read."""
    assert "index.html" not in (PUBLIC / "sw.js").read_text()
    star = (PUBLIC / "robots.txt").read_text().split("User-agent: GPTBot")[0]
    assert "Disallow: /api/\n" not in star and "Disallow: /api\n" not in star


def test_an_ampersand_in_a_symbol_is_written_one_way_in_the_canonical_the_sitemap_and_the_links():
    """Search Console, 22 Dec 2026: /stocks/M&MFIN was one of the addresses Google kept under another. The server writes "&" itself, never "%26"."""
    import html
    import re
    from datetime import date
    page = seo.render_company(BASE, "M&MFIN", "Example Financial Services Ltd", None)
    assert html.unescape(re.search(r'rel="canonical" href="([^"]+)"', page.head).group(1)) == f"{BASE}/stocks/M&MFIN"
    assert f"<loc>{BASE}/stocks/M&amp;MFIN</loc>" in seo.sitemap_xml(BASE, [("M&MFIN", date(2026, 12, 21))], date(2026, 12, 22))
    listed = seo.render_directory(BASE, "e", seo.bucket([("M&MFIN", "Example Financial Services Ltd", None)])).body
    ipo = seo.ipo_facts({"symbol": "M&MFIN", "name": "Example", "companyPage": True})[1]
    for text in (listed, ipo):
        assert 'href="/stocks/M&amp;MFIN"' in text and "%26" not in text


def test_the_ipo_page_links_to_the_company_pages_own_symbol():
    """27 Dec 2026: a BSE-only company's page is at its BSE code, and a company renamed since its issue at the symbol it has now."""
    bse_only = seo.ipo_facts({"symbol": "999201", "name": "Example Foods", "companyPage": True, "companySymbol": "999201"})[1]
    renamed = seo.ipo_facts({"symbol": "OLDNAME", "name": "Example Foods", "companyPage": True, "companySymbol": "NEWNAME"})[1]
    assert 'href="/stocks/999201"' in bse_only and 'href="/stocks/NEWNAME"' in renamed and "OLDNAME" not in renamed
    assert "/stocks/" not in seo.ipo_facts({"symbol": "999201", "name": "Example Foods", "companyPage": False, "companySymbol": None})[1]


def test_a_csv_download_link_is_not_followed():
    """The newest 25 examples of "Duplicate without user-selected canonical" were CSV downloads. Their answers say noindex (above), and no page passes
    a crawler on to one; robots.txt does not block them, or the noindex could not be read."""
    root = PUBLIC.parent / "src"
    for f, link in (("newsFilings/DealsDesk.tsx", 'href={apiUrl(csvPath(f))} download rel="nofollow"'), ("datastory/DataStory.tsx", 'href={s.csv} download rel="nofollow"')):
        assert link in (root / f).read_text(encoding="utf-8"), f
    src = Path(seo.__file__).read_text(encoding="utf-8")
    anchors = [x for x in src.split("<a ")[1:] if ".csv" in x.split(">")[0]]
    assert len(anchors) == 1 and 'rel="nofollow"' in anchors[0].split(">")[0]
