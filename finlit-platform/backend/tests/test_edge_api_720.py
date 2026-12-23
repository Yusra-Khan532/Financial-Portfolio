"""Task #720 (launch): which figures behind a page Cloudflare may keep for a minute (finlit/edgecache.py API_ROUTES).

The owner's rule of 11 Dec 2026: a shared cache never mixes people or plans. So the list is short, each address on it is proven here never to look at
who is asking, and every other /api answer tells Cloudflare not to keep it, whatever it tells a browser."""
import re
import sys
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse, Response
from starlette.requests import HTTPConnection

from finlit import edgecache, leadership_api
from finlit.auth import service
from test_auth import app, new_client  # noqa: F401  (fixtures: the real app with RELIANCE's report stored)
from test_integration import ingested, store  # noqa: F401  (fixtures)

ROOT = Path(__file__).resolve().parents[2]
EDGE = "cloudflare-cdn-cache-control"
FUND = 999720
LISTED = [f"/api/stocks/RELIANCE/{x}" for x in ("answers", "financials", "trading", "leadership", "milestones", "ownership-insights")] + [
    "/api/stocks/search-index", "/api/taxonomy/company/RELIANCE", "/api/batch/stocks/RELIANCE/sections?names=events,ownership"] + [
    f"/api/mf/{FUND}{x}" for x in ("", "/facts", "/portfolio", "/aum-watch", "/ai-swot")]
# every route template the list may reach; a new one is added here only after its code was read
TEMPLATES = {"/api/stocks/{symbol}/answers", "/api/stocks/{symbol}/{name}", "/api/stocks/{symbol}/trading", "/api/stocks/{symbol}/leadership",
             "/api/stocks/{symbol}/milestones", "/api/stocks/{symbol}/ownership-insights", "/api/stocks/search-index", "/api/taxonomy/company/{symbol}",
             "/api/batch/stocks/{symbol}/sections", "/api/mf/{code}", "/api/mf/{code}/facts", "/api/mf/{code}/portfolio", "/api/mf/{code}/aum-watch",
             "/api/mf/{code}/ai-swot"}


@pytest.fixture
async def full(app):  # noqa: F811
    """The real app with what the listed addresses need: a place in NSE's sectors, the leadership switch on, a fund."""
    pool = app.state.store.pool
    async with pool.acquire() as c:
        await c.execute("INSERT INTO company_classification (symbol, sector, rule_version) VALUES ('RELIANCE', 'Oil', 1) ON CONFLICT DO NOTHING")
        await c.execute("INSERT INTO mf_schemes (code, name, amc, scheme_type, category, plan, option_class, family, nav, nav_date) VALUES "
                        "($1, 'Made Up Fund', 'Made Up Mutual Fund', 'Open Ended', 'Equity Scheme - Large Cap Fund', 'Direct', 'Growth', 'made-up', 10, '2026-12-18') "
                        "ON CONFLICT DO NOTHING", FUND)
        await c.execute("INSERT INTO leadership (symbol, name, as_of, group_id, group_name, group_short, group_kind, ranked, rank, label, raw_label) VALUES "
                        "('RELIANCE', 'Reliance', '2026-12-18', 'g1', 'Oil', 'Oil', 'industry', 1, 1, 'in_line', 'in_line') ON CONFLICT DO NOTHING")
        await c.execute("UPDATE feature_flags SET enabled = true WHERE name = 'leadership'")
    leadership_api._flag.update(on=False, at=0.0)
    yield app
    leadership_api._flag.update(on=False, at=0.0)
    async with pool.acquire() as c:
        await c.execute("UPDATE feature_flags SET enabled = false WHERE name = 'leadership'")
        await c.execute("DELETE FROM leadership WHERE symbol = 'RELIANCE'")
        await c.execute("DELETE FROM mf_schemes WHERE code = $1", FUND)
        await c.execute("DELETE FROM company_classification WHERE symbol = 'RELIANCE' AND sector = 'Oil'")


@pytest.fixture
def nobody(monkeypatch):
    """Every way a route can learn who is asking is recorded and fails: the member lookup, wherever it was imported to, and the request's cookies."""
    asked: list = []

    async def who(request, *a, **kw):
        asked.append(f"current() for {request.url.path}")
        raise AssertionError("a listed /api route looked up the member")

    class Jar(dict):       # FastAPI itself fetches the jar for every request; looking inside it is what a route must not do
        def _open(self, *a, **kw):
            asked.append("a cookie")
            raise AssertionError("a listed /api route read a cookie")
        get = __getitem__ = __contains__ = __iter__ = __len__ = __bool__ = keys = values = items = copy = _open

    real = service.current
    for mod in list(sys.modules.values()):
        if getattr(mod, "__name__", "").startswith("finlit"):
            for name, value in list(vars(mod).items()):
                if value is real:
                    monkeypatch.setattr(mod, name, who)
    monkeypatch.setattr(HTTPConnection, "cookies", property(lambda self: Jar()))
    return asked


async def test_no_listed_address_looks_at_who_is_asking_and_each_may_be_kept_for_a_minute(full, nobody):
    async with new_client(full) as c:
        for path in LISTED:
            r = await c.get(path)
            assert not nobody, (path, nobody)
            assert r.status_code == 200 and r.headers["cache-control"].startswith("public"), (path, r.status_code, r.text[:200])
            assert r.headers.get_list(EDGE) == ["public, max-age=60, stale-if-error=0"] == [edgecache.API_EDGE], path
            if "etag" in r.headers:      # Cloudflare asking whether its copy is still right
                again = await c.get(path, headers={"If-None-Match": r.headers["etag"]})
                assert again.status_code in (200, 304) and again.headers[EDGE] == edgecache.API_EDGE, path
        assert not nobody


async def test_the_check_above_notices_a_route_that_reads_the_member(full, nobody):
    """Two private addresses, to prove the trap works: the plan-trimmed summary and the member's own /auth/me."""
    async with new_client(full) as c:
        for path in ("/api/stocks/RELIANCE", "/api/auth/me"):
            before = len(nobody)
            with pytest.raises(AssertionError):
                await c.get(path)
            assert len(nobody) > before, path


async def test_a_person_in_the_request_keeps_the_answer_out(full):
    async with new_client(full) as c:
        for path in LISTED:
            for h in ({"cookie": "_ga=1"}, {"cookie": "__Host-fl_session=made-up"}, {"authorization": "Bearer x"}, {"origin": "https://app.example"}):
                assert (await c.get(path, headers=h)).headers[EDGE] == "no-store", (path, h)
        for path in ("/api/stocks/RELIANCE/financials?statement=standalone", "/api/stocks/search-index?x=1", "/api/batch/stocks/RELIANCE/sections?names=peers,ratios,segments",
                     "/api/batch/stocks/RELIANCE/sections?names=events,ownership&x=1", "/api/stocks/NOSUCHCO/trading/x", "/api/taxonomy/company/NOSUCHCO", "/api/mf/1/facts"):
            assert (await c.get(path)).headers[EDGE] == "no-store", path


async def test_leadership_stays_out_while_its_switch_is_off(full):
    async with full.state.store.pool.acquire() as c:
        await c.execute("UPDATE feature_flags SET enabled = false WHERE name = 'leadership'")
    leadership_api._flag.update(on=False, at=0.0)
    async with new_client(full) as c:
        r = await c.get("/api/stocks/RELIANCE/leadership")
    assert r.headers["cache-control"].startswith("private") and r.headers[EDGE] == "no-store"


async def test_every_other_public_looking_answer_says_no_store_to_cloudflare(full):
    async with new_client(full) as c:
        for path in ("/api/auth/me", "/api/stocks/RELIANCE", "/api/stocks/RELIANCE/price?range=1Y", "/api/stocks/RELIANCE/peers", "/api/stocks/RELIANCE/ratios",
                     "/api/search/quotes", "/api/search/live?symbols=RELIANCE", "/api/mf", "/api/mf/filters", f"/api/mf/{FUND}/score", "/api/forum/stats?symbol=RELIANCE",
                     "/api/learn/entity?symbol=RELIANCE", "/api/taxonomy/companies?symbols=RELIANCE", "/api/no-such-thing", "/api/ping"):
            r = await c.get(path)
            assert r.headers.get_list(EDGE) == ["no-store"], (path, r.status_code)
        assert (await c.get("/api/search/live?symbols=RELIANCE")).headers["cache-control"].startswith("public")      # so the header is what keeps it out
        assert (await c.post("/api/visits", json={})).headers[EDGE] == "no-store"


def _templates(routes, out):
    for r in routes:
        inner = getattr(r, "original_router", None) or getattr(r, "router", None)
        if hasattr(r, "path") and hasattr(r, "path_regex"):
            out.append(r)
        elif inner is not None:
            _templates(inner.routes, out)
    return out


async def test_the_list_reaches_only_the_routes_that_were_read(app):  # noqa: F811
    """Each listed address is answered by a route in TEMPLATES, and no other GET route of the site can match the list."""
    routes = [r for r in _templates(app.routes, []) if "GET" in (getattr(r, "methods", None) or ())]
    assert len(routes) > 300
    first = {p: next(r.path for r in routes if r.path_regex.match(p.split("?")[0])) for p in LISTED}
    assert set(first.values()) == TEMPLATES, first
    fill = {"symbol": "ABC", "code": "123", "name": "zzz"}
    for r in routes:
        path = re.sub(r"\{(\w+)(?::\w+)?\}", lambda m: fill.get(m[1], "abc"), r.path)
        if r.path not in TEMPLATES:
            assert not any(edgecache.api_route(path, q) for _, q in edgecache.API_ROUTES), r.path


def test_addresses_that_only_look_like_listed_ones():
    ok = edgecache.api_route
    assert ok("/api/stocks/M&M/trading", b"") and ok("/api/stocks/BAJAJ-AUTO/answers", b"") and ok("/api/mf/120586", b"")
    for path in ("/api/stocks/TCS/financials/", "/api/stocks/TCS/x/financials", "/api/stocks//financials", "/api/stocks/TCS/price-1Y", "/api/stocks/A.B/trading", "/api/mf/120586/score",
                 "/api/mf/filters", "/api/mf/12345678", "/api/mf/120586/facts.css", "/API/mf/120586", "/api/stocks/TCS/financials\n", "/x/api/mf/1", "/api/me/companies"):
        assert not ok(path, b""), path
    assert not ok("/api/batch/stocks/TCS/sections", b"") and not ok("/api/batch/stocks/TCS/sections", b"names=events,ownership,ratios")


async def test_by_itself_the_code_changes_nothing_but_the_header_cloudflare_reads(full, monkeypatch):
    """Cloudflare keeps no /api answer without a cache rule. Status, body and every header a browser gets are as they were; a file under /api (a logo),
    which Cloudflare keeps by its ending today, gets no such header."""
    async def seen(c, path):
        r = await c.get(path)
        return r.status_code, r.content, sorted((k, v) for k, v in r.headers.multi_items() if k not in (EDGE, "server-timing", "date"))
    paths = [p for p in LISTED if not p.endswith("ownership-insights")] + ["/api/stocks/RELIANCE/ratios", "/api/search/live?symbols=RELIANCE", "/api/no-such-thing"]
    async with new_client(full) as c:
        for p in paths:
            await c.get(p)               # warm, so both rounds read the same stored copy
        now = [await seen(c, p) for p in paths]
        monkeypatch.setattr(edgecache, "_kept_api", lambda *a: False)
        assert [await seen(c, p) for p in paths] == now
        logo = await c.get("/api/logos/none.png")
        assert EDGE not in logo.headers


async def test_an_answer_that_sets_a_cookie_or_is_no_success_is_never_kept():
    small = FastAPI()
    small.add_middleware(edgecache.SharedCacheGuard)
    mark = {"Cache-Control": "public, max-age=60", "Cloudflare-CDN-Cache-Control": "public, max-age=9"}

    @small.get("/api/mf/{code}")
    async def answer(code: int):
        if code == 1:
            r: Response = JSONResponse({}, headers=mark)
            r.set_cookie("x", "1")
            return r
        if code == 2:
            return JSONResponse({}, headers={**mark, "Cache-Control": "private, no-cache"})
        return JSONResponse({}, status_code=code, headers=mark)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=small), base_url="http://test") as c:
        for code in (1, 2, 202, 404, 429, 500, 503):
            assert (await c.get(f"/api/mf/{code}")).headers.get_list(EDGE) == ["no-store"], code
            c.cookies.clear()                # the client would send the cookie of the first answer with the next ones
        assert (await c.get("/api/mf/200")).headers.get_list(EDGE) == [edgecache.API_EDGE]
        assert (await c.get("/api/other")).headers.get_list(EDGE) == ["no-store"]


def test_the_second_cloudflare_rule_in_the_docs_names_the_same_addresses():
    doc = (ROOT / "docs/launch-readiness/EDGE-CACHE.md").read_text()
    rule = re.search(r"API EXPRESSION:\n(.+)\n", doc).group(1)
    for part in ('http.host eq "finlitventures.com"', 'http.cookie eq ""', '"authorization"', '"origin"', 'not http.request.uri.path contains "."', '"/api/stocks/search-index"',
                 'starts_with(http.request.uri.path, "/api/taxonomy/company/")', 'starts_with(http.request.uri.path, "/api/mf/")', 'http.request.uri.query eq "names=events,ownership"'):
        assert part in rule, part
    for name in ("answers", "financials", "trading", "leadership", "milestones", "ownership-insights"):
        assert f'ends_with(http.request.uri.path, "/{name}")' in rule, name
    assert rule.count("(") == rule.count(")") and len(rule) < 4096 and "live" not in rule and "price" not in rule
    assert f"Cloudflare-CDN-Cache-Control: {edgecache.API_EDGE}" in doc
