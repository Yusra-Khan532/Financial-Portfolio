"""Task #673 (launch stage L7): Cloudflare may keep a public page for five minutes, and never anything that belongs to a person or a plan.

Only a page that is the same for everyone, asked for without a session cookie, says `public`. Every other page says `private, no-cache`. These tests
fail if a private page, a signed-in answer or an answer that sets a cookie ever becomes storable, and if a page's lookup starts reading the visitor."""
import ast
import re
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse

from finlit import asset_archive, edgecache, seo, web
from finlit.auth.service import cookie_name

ROOT = Path(__file__).resolve().parents[2]
SHELL = '<html><head><title>x</title></head><body><div id="root"></div></body></html>'
MEMBER = {"cookie": "a=1; __Host-fl_session=made-up"}
VISITORS = ({"user-agent": "Mozilla/5.0 (iPhone)", "accept-language": "hi-IN", "x-forwarded-for": "192.0.2.1", "cookie": "_ga=1; theme=dark"},
            {"user-agent": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)", "accept-language": "en"},
            {"user-agent": "Mozilla/5.0 (Windows NT 10.0)", **MEMBER})


@pytest.fixture
def site(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text(SHELL)
    seo._cache.clear()

    async def company(app, symbol):
        if symbol == "BUSY":
            raise RuntimeError("the lookup failed")
        if symbol == "NOFIGURES":                             # task #663 part 3: no stored report and no score row, with the reason
            return ("Unrated Ltd", "Banks", {"missing": "its first load has not run yet."}, None)
        return ("Example Ltd", "Banks", None, None) if symbol == "EXAMPLE" else None

    async def no_example(app, tid):
        return None

    monkeypatch.setattr(web.seofacts, "page", company)
    monkeypatch.setattr("finlit.glossary_examples.for_term", no_example)
    seo.remember("dir:all", seo.bucket([("EXAMPLE", "Example Ltd", "Banks")]), 3600.0)
    app = FastAPI()
    app.state.store = SimpleNamespace(pool=None, redis=None)
    assert web.mount_frontend(app, tmp_path)
    yield httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
    seo._cache.clear()


def _pages():
    term = next(iter(seo.TERMS))
    looked = [f"/glossary/{term}", "/stocks/EXAMPLE", "/stocks/NOFIGURES", "/companies/e", f"/learn/fno-academy/{seo.fno_slugs()[0]}"]
    looked += [f"/learn/paths/{x['slug']}" for x in seo.learning_paths()]      # task #786; their hub is in seo.PUBLIC
    return ["/" + p for p in seo.PUBLIC if p != seo.DATA_STORIES] + looked


async def test_every_public_page_is_storable_for_a_visitor_and_the_same_for_everyone(site):
    for path in _pages():
        answers = [await site.get(path, headers=h) for h in VISITORS]
        assert [a.status_code for a in answers] == [200] * 3, path
        assert len({a.text for a in answers}) == 1, path                    # phone, crawler and member: the same bytes
        assert [a.headers["cache-control"] for a in answers] == [edgecache.SHARED, edgecache.SHARED, edgecache.PRIVATE], path
        assert all("set-cookie" not in a.headers and "x-robots-tag" not in a.headers for a in answers), path
        assert all(a.text.count('<link rel="canonical"') == 1 for a in answers), path      # task #917: the one address travels with the kept copy


async def test_private_pages_queries_misses_and_failed_lookups_are_never_storable(site):
    private = ["/" + p for p in seo.PRIVATE + seo.PRIVATE_EXACT] + ["/account/plan", "/forum/x", "/world/story/1"]
    for path in private + ["/stocks/NOSUCH", "/stocks/BUSY", "/no-such-page", "/glossary/no-such-term", "/prism/EXAMPLE", "/funds/123456/similar",
                           "/?a=1", "/glossary?utm_source=x", "/about?token=made-up"]:
        r = await site.get(path)
        if r.status_code == 301:                                           # an address that moved: not a page
            continue
        assert r.headers["cache-control"] == edgecache.PRIVATE, path


async def test_a_token_is_as_good_as_a_cookie(site):
    assert (await site.get("/about", headers={"authorization": "Bearer x"})).headers["cache-control"] == edgecache.PRIVATE
    assert (await site.get("/about", headers={"cookie": "fl_session=x"})).headers["cache-control"] == edgecache.PRIVATE


async def test_a_moved_address_is_kept_at_the_edge_no_longer_than_a_page(site):
    r = await site.get("/score-screener", follow_redirects=False)
    assert r.status_code == 301 and r.headers["cache-control"] == "public, max-age=86400, s-maxage=300"


async def test_the_reason_page_of_a_company_without_figures_is_kept_as_long_as_any_page(site):
    r = await site.get("/stocks/NOFIGURES")
    assert "its first load has not run yet." in r.text and r.headers["cache-control"] == edgecache.SHARED


async def test_noindex_answers_and_moves_never_carry_a_public_page_s_header(site, tmp_path):
    """With task #917: a noindex page, the shell's file name and an article's PDF each keep their own rule."""
    for path in ("/account", "/prism/EXAMPLE", "/funds/123456/similar", "/stocks/NOSUCH", "/learn/paths/no-such-path"):
        r = await site.get(path)
        assert r.headers["x-robots-tag"].startswith("noindex") and r.headers["cache-control"] == edgecache.PRIVATE, path
    for path, to in (("/index.html", "/"), ("/score-screener", "/advanced-score-screener"), ("/learn/sectors", "/learn")):
        r = await site.get(path, follow_redirects=False)
        assert (r.status_code, r.headers["location"]) == (301, to)
        assert r.headers.get_list("cache-control") == ["public, max-age=86400, s-maxage=300"] != [edgecache.SHARED], path
    slug = web.ARTICLES[0]["slug"]
    (tmp_path / "blog" / "pdf").mkdir(parents=True)
    (tmp_path / "blog" / "pdf" / f"{slug}.pdf").write_bytes(b"%PDF-1.4")
    pdf = await site.get(f"/blog/pdf/{slug}.pdf")
    assert pdf.headers["link"].endswith(f'/blog/{slug}>; rel="canonical"') and pdf.headers["cache-control"] == "public, max-age=3600"


def test_a_refused_page_is_private_and_still_opens_at_once_on_back():
    assert edgecache.PRIVATE == "private, no-cache"        # private: no shared cache may store it; no-store would switch off the browser's Back copy


def test_a_new_kind_of_page_stays_out_until_it_is_added():
    page = seo.Rendered(200, "", "", "index", "x")
    assert edgecache.page_cache({"headers": []}, "about", page) == edgecache.SHARED
    assert edgecache.page_cache({"headers": []}, "somewhere-new/x", page) == edgecache.PRIVATE
    for p in seo.PRIVATE + seo.PRIVATE_EXACT:                               # even if its page were ever marked for indexing
        assert edgecache.page_cache({"headers": []}, p, page) == edgecache.PRIVATE, p


def test_the_session_cookie_is_the_one_looked_for():
    for secure in (True, False):
        assert edgecache.SESSION_MARK.decode() in cookie_name(SimpleNamespace(cookie_secure=secure))


def test_the_page_code_reads_nothing_about_the_visitor():
    """The proof that a page is the same for everyone: web.py's only reads of a request are these. A new one must be looked at here first."""
    tree = ast.parse((ROOT / "backend/finlit/web.py").read_text())
    read = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "request":
            read.add(n.attr)
    # url: the query of a redirect; headers: below; scope: edgecache.page_cache; state: the busy mark; app: the stored data
    assert read <= {"app", "url", "headers", "state", "scope"}, read
    src = (ROOT / "backend/finlit/web.py").read_text()
    assert set(re.findall(r'request\.headers\.get\("([a-z-]+)"', src)) == {"user-agent", "accept-encoding"}
    assert src.count("request.headers") == len(re.findall(r'request\.headers\.get\("', src))
    # the second: "/" differs for someone signed in (task #666), whose answer is never a shared one (test_home_page_666.py)
    assert re.findall(r"edgecache\.(\w+)\(request\.scope", src) == ["page_cache", "signed"] and src.count("request.scope") == 2
    learn = (ROOT / "backend/finlit/learn/site.py").read_text()
    assert set(re.findall(r"request\.(\w+)", learn)) == {"app"} and "Ctx(), record=False" in learn   # a Learn doc as a signed-out reader gets it


async def test_the_guard_has_the_last_word():
    app = FastAPI()
    app.add_middleware(edgecache.SharedCacheGuard)

    @app.get("/html")
    async def html():
        return HTMLResponse("x", headers={"Cache-Control": "public, max-age=60"})

    @app.get("/cookie")
    async def cookie():
        r = JSONResponse({}, headers={"Cache-Control": "s-maxage=60"})
        r.set_cookie("x", "1")
        return r

    @app.get("/json")
    async def js():
        return JSONResponse({}, headers={"Cache-Control": "public, max-age=60"})

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        async def cc(path, **h):
            return (await c.get(path, headers=h)).headers.get_list("cache-control")
        assert await cc("/html") == ["public, max-age=60"]
        assert await cc("/html", **MEMBER) == [edgecache.PRIVATE]
        assert await cc("/cookie") == [edgecache.NEVER] == ["private, no-store"]
        assert await cc("/json", **MEMBER) == ["public, max-age=60"]        # shared data, audited in #1474; a member's browser may keep it


def _behind_the_guard(site):
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=edgecache.SharedCacheGuard(site._transport.app)), base_url="http://test")


EDGE_NAMES = ("cloudflare-cdn-cache-control", "cdn-cache-control")


async def test_an_older_copy_may_stand_in_only_for_a_public_page_and_browsers_see_no_change(site):
    """23 Dec 2026: 1.5 minutes without an answer during a deploy, and kept pages failed with the server."""
    async with _behind_the_guard(site) as c:
        for path in _pages():
            visitor, crawler, member = [await c.get(path, headers=h) for h in VISITORS]
            for r in (visitor, crawler):
                assert r.headers.get_list("cloudflare-cdn-cache-control") == [edgecache.EDGE], path
                assert r.headers.get_list("cache-control") == [edgecache.SHARED], path         # what a browser reads: as before
            assert member.headers["cache-control"] == edgecache.PRIVATE and not any(n in member.headers for n in EDGE_NAMES), path
        head = await c.head("/about")
        assert head.headers["cloudflare-cdn-cache-control"] == edgecache.EDGE


async def test_no_other_answer_carries_cloudflare_s_own_header(site, tmp_path):
    """Cloudflare reads that header before Cache-Control, so next to `private` it would let a shared cache keep the answer."""
    (tmp_path / "robots.txt").write_text("User-agent: *")
    private = ["/" + p for p in seo.PRIVATE + seo.PRIVATE_EXACT] + ["/account/plan", "/forum/x", "/world/story/1"]
    async with _behind_the_guard(site) as c:
        for path in private + ["/stocks/NOSUCH", "/stocks/BUSY", "/no-such-page", "/glossary/no-such-term", "/prism/EXAMPLE", "/funds/123456/similar", "/?a=1",
                               "/glossary?utm_source=x", "/about?_fresh=1", "/score-screener", "/index.html", "/robots.txt", "/assets/none.js", "/glossary.md"]:
            r = await c.get(path, follow_redirects=False)
            assert not any(n in r.headers for n in EDGE_NAMES), path
        for h in ({"authorization": "Bearer x"}, {"cookie": "fl_session=x"}, MEMBER):
            r = await c.get("/about", headers=h)
            assert not any(n in r.headers for n in EDGE_NAMES), h
        r = await c.post("/about")
        assert not any(n in r.headers for n in EDGE_NAMES)


async def test_the_guard_alone_writes_cloudflare_s_header():
    """A route that sets it by itself, a cookie, an error, a noindex page, a busy crawler's 503: never."""
    app = FastAPI()
    app.add_middleware(edgecache.SharedCacheGuard)
    mark = {"Cloudflare-CDN-Cache-Control": "max-age=9", "CDN-Cache-Control": "max-age=9"}

    @app.get("/{kind}")
    async def answer(kind: str):
        if kind == "json":
            return JSONResponse({}, headers={"Cache-Control": edgecache.SHARED, **mark})
        status = {"gone": 404, "busy": 503, "down": 500}.get(kind, 200)
        cache = {"private": edgecache.PRIVATE, "busy": "no-store", "other": "public, max-age=60"}.get(kind, edgecache.SHARED)
        r = HTMLResponse("x", status_code=status, headers={"Cache-Control": cache, **mark, **({"X-Robots-Tag": "noindex"} if kind == "noindex" else {})})
        if kind == "cookie":
            r.set_cookie("x", "1")
        return r

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        for kind in ("json", "gone", "busy", "down", "private", "other", "noindex", "cookie"):
            r = await c.get("/" + kind)
            assert not any(n in r.headers for n in EDGE_NAMES), kind
        good = await c.get("/page")
        assert good.headers.get_list("cloudflare-cdn-cache-control") == [edgecache.EDGE] and "cdn-cache-control" not in good.headers


def test_cloudflare_s_header_says_what_its_documentation_needs():
    """Cache-Control's s-maxage, must-revalidate, proxy-revalidate and no-cache each switch stale copies off (docs/launch-readiness/EDGE-CACHE.md)."""
    said = dict((x.split("=") + [None])[:2] for x in edgecache.EDGE.split(", "))
    assert said == {"public": None, "max-age": "300", "stale-while-revalidate": "600", "stale-if-error": "3600"}
    assert all(v is None or v.isdigit() for v in said.values())                       # a fraction is ignored
    assert asset_archive.KEEP_DAYS * 86400 > 100 * (edgecache.EDGE_SECONDS + edgecache.ERROR_SECONDS)     # the oldest copy still finds its build files
    doc = (ROOT / "docs/launch-readiness/EDGE-CACHE.md").read_text()
    assert f"Cloudflare-CDN-Cache-Control: {edgecache.EDGE}" in doc


def test_the_guard_is_on_the_real_app_and_caddy_does_not_contradict_the_home_page():
    assert "app.add_middleware(SharedCacheGuard)" in (ROOT / "backend/finlit/api.py").read_text()
    fresh = re.search(r"^\s*@fresh path (.+)$", (ROOT / "deploy/aws/Caddyfile").read_text(), re.M).group(1).split()
    assert "/" not in fresh and "/version.json" in fresh and "/sw.js" in fresh


def test_a_kept_page_never_outlives_its_build_files():
    assert edgecache.EDGE_SECONDS == 300 and asset_archive.KEEP_DAYS * 86400 > 100 * edgecache.EDGE_SECONDS
    assert "stale" not in edgecache.SHARED and "max-age=0" in edgecache.SHARED


def test_the_cloudflare_rule_in_the_docs_says_the_same():
    doc = (ROOT / "docs/launch-readiness/EDGE-CACHE.md").read_text()
    full = re.search(r"FULL EXPRESSION:\n(.+)\n", doc).group(1)
    for part in ('http.host eq "finlitventures.com"', 'not http.cookie contains "fl_session"', 'http.request.uri.query eq ""',
                 'not starts_with(http.request.uri.path, "/api")', 'not starts_with(http.request.uri.path, "/mcp")',
                 'not http.request.uri.path contains "."'):
        assert part in full, part
