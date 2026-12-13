"""Task #664 (search pipeline S4, part 1): IndexNow and the change record of each company's page facts.

A company page counts as changed only when its own figures change (a new quarter, new owners, a new peer), never because the price moved; IndexNow is told
about every address once and afterwards only about addresses that are new or changed. The companies, figures and the site address here are made up."""
import copy
import json
import re
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from finlit import indexnow, seofacts
from test_seo_company import sections

SITE = "https://example-site.test"
SECRET = "a-made-up-secret-for-the-indexnow-tests-0123456789"


def _facts():
    return seofacts.build(sections())


# ---------------------------------------------------------------- the digest: what counts as a change
def test_a_new_price_is_not_a_change():
    a, b = _facts(), _facts()
    b.update(price=1300.0, priceDay="2026-11-27", high52=1600.0, low52=880.0, built="2026-11-28", priceAsOf="2026-11-27")
    for k, v in (("market_cap", 130000.0), ("pe", 26.9), ("pb", 4.4), ("dividend_yield", 1.2), ("ev_ebitda", 14.0)):
        b["metrics"][k] = {"v": v, "p": "As of 27 Nov 2026"}
    assert seofacts.digest(a) == seofacts.digest(b)


def test_a_new_quarter_new_owners_a_statement_ratio_or_another_peer_is_a_change():
    base = seofacts.digest(_facts())
    for change in (lambda f: f["quarter"].update(now="Dec 2026", revenue=[1300.0, 1100.0]),
                   lambda f: f["owners"]["mix"]["promoters"].__setitem__(0, 53.9),
                   lambda f: f["metrics"]["roe"].__setitem__("v", 19.0),
                   lambda f: f["peers"].append({"symbol": "PEERF", "name": "Peer F Ltd"}),
                   lambda f: f.update(fundamentalsAsOf="FY27")):
        f = _facts()
        change(f)
        assert seofacts.digest(f) != base


def test_float_noise_and_the_peers_order_or_names_are_not_a_change():
    f = _facts()
    f["metrics"]["roe"]["v"] = 18.2 + 1e-12                                    # the same filing worked out again
    f["peers"] = [dict(p, name=p["name"].upper()) for p in reversed(f["peers"])]
    assert seofacts.digest(f) == seofacts.digest(_facts())
    assert re.fullmatch(r"[0-9a-f]{64}", seofacts.digest(f))


# ---------------------------------------------------------------- the key and its file
def test_the_key_is_fixed_for_a_secret_and_says_nothing_about_it():
    k = indexnow.key(SECRET)
    assert re.fullmatch(r"[0-9a-f]{32}", k) and k == indexnow.key(SECRET) and k != indexnow.key(SECRET + "x")
    assert SECRET not in k and k not in SECRET


async def test_the_key_file_answers_the_key_and_nothing_else_does():
    app = FastAPI()
    k = indexnow.mount(app, SimpleNamespace(secret_key=SECRET))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        r = await c.get(f"/{k}.txt")
        assert r.status_code == 200 and r.text == k and r.headers["content-type"].startswith("text/plain")
        assert "max-age=86400" in r.headers["cache-control"]
        assert (await c.head(f"/{k}.txt")).status_code == 200
        assert (await c.get(f"/{indexnow.key('another')}.txt")).status_code == 404


def test_the_sitemap_gives_the_site_s_own_paths_once():
    xml = ("<urlset><url><loc>https://example-site.test/</loc></url><url><loc> https://example-site.test/stocks/ZZIONE </loc></url>"
           "<url><loc>https://example-site.test/stocks/ZZIONE</loc></url><url><loc>https://example-site.test/glossary?q=a&amp;b=c</loc></url>"
           "<url><loc>http://example-site.test/plain</loc></url><url><loc>https://elsewhere.test/x</loc></url>"
           "<url><loc>https://example-site.test.evil.test/y</loc></url></urlset>")
    assert indexnow.sitemap_paths(xml, SITE) == ["/", "/stocks/ZZIONE", "/glossary?q=a&b=c"]


# ---------------------------------------------------------------- real Postgres (TEST_DATABASE_URL), as the other seo_facts tests
from test_integration import make_settings, store  # noqa: E402,F401

pg = pytest.mark.integration


async def _row(st, symbol):
    async with st.pool.acquire() as conn:
        return await conn.fetchrow("SELECT facts_hash, changed_at, built_at FROM seo_facts WHERE symbol = $1 AND statement = 'consolidated'", symbol)


async def _clean(st):
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM seo_facts WHERE symbol LIKE 'ZZI%'")
        await conn.execute("DELETE FROM indexnow_sent WHERE path LIKE '/stocks/ZZI%' OR path LIKE '/zzi-%'")


def _with_price(price):
    snap = sections()
    snap["summary"] = copy.deepcopy(snap["summary"])
    snap["summary"]["quote"].update(price=price, asOf="2026-11-27T15:30:00+05:30", high52=1600.0)
    assert seofacts.build(snap)["price"] == price
    return snap


def _with_quarter(now):
    snap = sections()
    f = seofacts.build(snap)
    assert f["quarter"]["now"] == "Sep 2026"
    blob = json.loads(json.dumps(snap).replace('"Sep 2026"', f'"{now}"'))
    assert seofacts.build(blob)["quarter"]["now"] == now
    return blob


@pg
async def test_changed_at_moves_only_when_the_company_s_own_figures_change(store):  # noqa: F811
    await _clean(store)
    try:
        assert await seofacts.keep(store, "ZZIONE", "consolidated", sections())
        first = await _row(store, "ZZIONE")
        assert first["changed_at"] is None and first["facts_hash"] == seofacts.digest(seofacts.build(sections()))   # first seen: no change seen yet
        assert await seofacts.keep(store, "ZZIONE", "consolidated", _with_price(1301.0))
        priced = await _row(store, "ZZIONE")
        assert priced["built_at"] > first["built_at"] and priced["changed_at"] is None                               # a new price: no change
        assert await seofacts.keep(store, "ZZIONE", "consolidated", _with_quarter("Dec 2026"))
        filed = await _row(store, "ZZIONE")
        assert filed["changed_at"] > first["built_at"] and filed["facts_hash"] != first["facts_hash"]                # a new quarter: changed
        dec_priced = _with_quarter("Dec 2026")
        dec_priced["summary"]["quote"].update(price=1302.0, asOf="2026-11-28T15:30:00+05:30")
        assert await seofacts.keep(store, "ZZIONE", "consolidated", dec_priced)
        assert (await _row(store, "ZZIONE"))["changed_at"] == filed["changed_at"]                                    # and stays when only the price moves
        # a record kept before the digest existed: it learns its digest on the next build, and when it last changed stays unknown
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE seo_facts SET facts_hash = NULL, changed_at = NULL WHERE symbol = 'ZZIONE'")
        assert await seofacts.keep(store, "ZZIONE", "consolidated", _with_quarter("Mar 2027"))
        old = await _row(store, "ZZIONE")
        assert old["changed_at"] is None and old["facts_hash"] == seofacts.digest(seofacts.build(_with_quarter("Mar 2027")))
        assert await seofacts.keep(store, "ZZIONE", "consolidated", sections())
        assert (await _row(store, "ZZIONE"))["changed_at"] > filed["changed_at"]                                     # its next real change is dated
    finally:
        await _clean(store)


class FakeWeb:
    """The site itself (its key file and sitemap) and the IndexNow endpoint, as one httpx transport."""

    def __init__(self, paths, status=200, key=None):
        self.paths, self.status, self.key, self.posts, self.gets = list(paths), status, key, [], []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if request.method == "POST":
            assert url == indexnow.ENDPOINT
            self.posts.append(json.loads(request.content))
            return httpx.Response(self.status)
        self.gets.append(url)
        if url.endswith(".txt"):
            return httpx.Response(200, text=self.key or indexnow.key(SECRET))
        if url == f"{SITE}/sitemap.xml":
            locs = "".join(f"<url><loc>{SITE}{p}</loc></url>" for p in self.paths) + "<url><loc>https://elsewhere.test/zzi-x</loc></url>"
            return httpx.Response(200, text=f'<?xml version="1.0"?><urlset>{locs}</urlset>')
        return httpx.Response(404)

    def client(self):
        return httpx.AsyncClient(transport=httpx.MockTransport(self))

    def sent(self):
        return [u.removeprefix(SITE) for p in self.posts for u in p["urlList"]]


PROD = SimpleNamespace(public_site_url=SITE, is_production=True, secret_key=SECRET)


@pg
async def test_the_job_sends_everything_once_then_only_new_and_changed_addresses(store):  # noqa: F811
    await _clean(store)
    paths = ["/zzi-home", "/zzi-glossary", "/stocks/ZZIONE", "/stocks/ZZITWO"]
    try:
        for sym in ("ZZIONE", "ZZITWO"):
            assert await seofacts.keep(store, sym, "consolidated", sections())
        web = FakeWeb(paths)
        async with web.client() as c:
            out = await indexnow.run(store, PROD, client=c)
        assert out["listed"] == 4 and out["due"] == 4 and out["sent"] == 4 and web.sent() == paths   # the first run: the whole sitemap, own host only
        body = web.posts[0]
        assert body["host"] == "example-site.test" and body["key"] == indexnow.key(SECRET) and body["keyLocation"] == f"{SITE}/{body['key']}.txt"

        web = FakeWeb(paths)
        async with web.client() as c:
            out = await indexnow.run(store, PROD, client=c)
        assert out["sent"] == 0 and web.posts == []                                  # nothing new, nothing changed: no call at all

        assert await seofacts.keep(store, "ZZIONE", "consolidated", _with_price(1301.0))   # a new price only
        assert await seofacts.keep(store, "ZZITWO", "consolidated", _with_quarter("Dec 2026"))   # a new quarter
        web = FakeWeb(paths + ["/zzi-new"])
        async with web.client() as c:
            out = await indexnow.run(store, PROD, client=c)
        assert sorted(web.sent()) == ["/stocks/ZZITWO", "/zzi-new"] and out["sent"] == 2

        web = FakeWeb(paths + ["/zzi-new"])
        async with web.client() as c:
            assert (await indexnow.run(store, PROD, client=c))["sent"] == 0      # and never twice
    finally:
        await _clean(store)


@pg
@pytest.mark.parametrize("status", [403, 422, 429, 500])
async def test_a_refused_call_marks_nothing_so_the_next_run_sends_it_again(store, status):  # noqa: F811
    await _clean(store)
    try:
        web = FakeWeb(["/zzi-a", "/zzi-b"], status=status)
        async with web.client() as c:
            with pytest.raises(RuntimeError, match=str(status)):
                await indexnow.run(store, PROD, client=c)
        web = FakeWeb(["/zzi-a", "/zzi-b"], status=202)                          # 202: received, the key is still being checked
        async with web.client() as c:
            assert (await indexnow.run(store, PROD, client=c))["sent"] == 2 and web.sent() == ["/zzi-a", "/zzi-b"]
    finally:
        await _clean(store)


@pg
async def test_a_key_file_that_does_not_answer_the_key_stops_the_job_before_any_call(store):  # noqa: F811
    await _clean(store)
    try:
        web = FakeWeb(["/zzi-a"], key="not-the-key")
        async with web.client() as c:
            with pytest.raises(RuntimeError, match="key file"):
                await indexnow.run(store, PROD, client=c)
        assert web.posts == []
    finally:
        await _clean(store)


async def test_an_empty_sitemap_stops_the_job_before_any_call():
    web = FakeWeb([])                                                            # only an address on another host
    async with web.client() as c:
        with pytest.raises(RuntimeError, match="no address"):
            await indexnow.run(SimpleNamespace(pool=None), PROD, client=c)       # the database is never reached
    assert web.posts == []


@pytest.mark.parametrize("settings", [SimpleNamespace(public_site_url=SITE, is_production=False, secret_key=SECRET),
                                      SimpleNamespace(public_site_url="http://localhost:5173", is_production=True, secret_key=SECRET)])
async def test_outside_production_nothing_is_fetched_or_sent(settings):
    web = FakeWeb(["/zzi-a"])
    async with web.client() as c:
        assert await indexnow.run(SimpleNamespace(pool=None), settings, client=c) == {"skipped": "not production"}
    assert web.gets == [] and web.posts == []


async def test_more_than_ten_thousand_addresses_go_in_calls_of_at_most_ten_thousand(monkeypatch):
    sent, marked = [], []

    class Conn:
        async def fetchval(self, q):
            return "2026-12-13T00:00:00+00:00"

        async def fetch(self, q):
            return []

        async def executemany(self, q, rows):
            marked.extend(p for p, _ in rows)

    class Acq:
        async def __aenter__(self):
            return Conn()

        async def __aexit__(self, *a):
            return False

    async def submit(client, base, k, paths):
        sent.append(len(paths))
        return 200

    monkeypatch.setattr(indexnow, "submit", submit)
    paths = [f"/zzi-{i}" for i in range(11_027)]
    web = FakeWeb(paths)
    store = SimpleNamespace(pool=SimpleNamespace(acquire=lambda: Acq()))
    async with web.client() as c:
        out = await indexnow.run(store, PROD, client=c)
    assert sent == [10_000, 1_027] and out["sent"] == 11_027 and marked == paths


@pg
async def test_the_app_serves_the_key_file_before_the_website_s_catch_all(store, tmp_path):  # noqa: F811
    from finlit.api import create_app
    (tmp_path / "index.html").write_text("<!doctype html><html><head><title>t</title></head><body><div id=root></div></body></html>")
    settings = make_settings(frontend_dist=str(tmp_path))
    app = create_app(settings, store=store)
    k = indexnow.key(settings.secret_key)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        r = await c.get(f"/{k}.txt")
    assert r.status_code == 200 and r.text == k
