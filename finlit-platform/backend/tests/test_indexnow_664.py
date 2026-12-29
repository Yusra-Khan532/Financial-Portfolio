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
        await conn.execute("DELETE FROM indexnow_sent")   # all of it: the first call depends on whether anything was ever accepted
    await st.redis.delete(indexnow.REFUSED_KEY)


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

    def __init__(self, paths, status=200, key=None, answer=None, key_headers=None):
        self.paths, self.status, self.key, self.posts, self.gets = list(paths), status, key, [], []
        self.answer, self.key_headers, self.raw = answer, key_headers or {}, []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if request.method == "POST":
            assert url == indexnow.ENDPOINT
            self.raw.append(request)
            self.posts.append(json.loads(request.content))
            return httpx.Response(self.status, text=self.answer or "")
        self.gets.append(url)
        if url.endswith(".txt"):
            return httpx.Response(200, text=self.key or indexnow.key(SECRET), headers=self.key_headers)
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
        assert out["listed"] == 4 and out["due"] == 4 and out["sent"] == 4 and out["left"] == 0 and web.sent() == paths   # own host only
        assert [len(p["urlList"]) for p in web.posts] == [1, 3]                      # the first address alone, the rest once it was accepted
        body = web.posts[0]
        assert body["host"] == "example-site.test" and body["key"] == indexnow.key(SECRET)
        assert set(body) == {"host", "key", "urlList"}                               # the key file is at the root: no keyLocation
        assert web.raw[0].headers["content-type"] == "application/json; charset=utf-8"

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
@pytest.mark.parametrize("status", [301, 400, 422, 429, 500])
async def test_a_refused_call_marks_nothing_so_the_next_run_sends_it_again(store, status):  # noqa: F811
    await _clean(store)
    try:
        web = FakeWeb(["/zzi-a", "/zzi-b"], status=status)
        async with web.client() as c:
            with pytest.raises(RuntimeError, match=str(status)):
                await indexnow.run(store, PROD, client=c)
        web = FakeWeb(["/zzi-a", "/zzi-b"], status=202)                          # 202: received, the key is still being checked: the rest waits
        async with web.client() as c:
            out = await indexnow.run(store, PROD, client=c)
            assert out["sent"] == 1 and out["left"] == 1 and "still checking" in out["note"] and web.sent() == ["/zzi-a"]
            assert (await indexnow.run(store, PROD, client=c))["sent"] == 1 and web.sent() == ["/zzi-a", "/zzi-b"]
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


@pg
async def test_a_403_before_anything_was_accepted_waits_two_days_with_indexnow_s_own_words_then_fails(store):  # noqa: F811
    k = indexnow.key(SECRET)
    answer = json.dumps({"errorCode": "SomeCode", "message": f"The key {k.upper()} is\nnot verified. " + "x" * 400, "details": None})
    await _clean(store)
    try:
        web = FakeWeb(["/zzi-a", "/", "/zzi-b"], status=403, answer=answer)
        async with web.client() as c:
            out = await indexnow.run(store, PROD, client=c)
            assert web.sent() == ["/"] and out["sent"] == 0 and out["left"] == 3                       # the home page only, and nothing is marked
            why = out["waiting"]
            assert "IndexNow answered 403 for 1 address (0 sent before it): SomeCode: The key <key> is not verified." in why
            assert k not in why.lower() and len(why) < 520
            since = await store.redis.get(indexnow.REFUSED_KEY)
            assert "waiting" in await indexnow.run(store, PROD, client=c)
            assert await store.redis.get(indexnow.REFUSED_KEY) == since                                # the count runs from the first refusal
            await store.redis.set(indexnow.REFUSED_KEY, str(float(since) - 49 * 3600))
            with pytest.raises(RuntimeError, match="403.*SomeCode"):
                await indexnow.run(store, PROD, client=c)
        web = FakeWeb(["/zzi-a", "/", "/zzi-b"])
        async with web.client() as c:
            assert (await indexnow.run(store, PROD, client=c))["sent"] == 3 and web.sent() == ["/", "/zzi-a", "/zzi-b"]
        assert await store.redis.get(indexnow.REFUSED_KEY) is None
        web = FakeWeb(["/", "/zzi-new"], status=403)                             # refused after calls were accepted: a real failure at once
        async with web.client() as c:
            with pytest.raises(RuntimeError, match="403"):
                await indexnow.run(store, PROD, client=c)
    finally:
        await _clean(store)


@pg
async def test_the_backlog_goes_out_a_few_at_a_time_changed_companies_first(store, monkeypatch):  # noqa: F811
    monkeypatch.setattr(indexnow, "NEVER_SENT_A_RUN", 3)
    monkeypatch.setattr(indexnow, "MAX_URLS", 2)
    await _clean(store)
    paths = ["/", "/zzi-1", "/zzi-2", "/zzi-3", "/stocks/ZZIONE", "/stocks/ZZITWO"]
    try:
        for sym in ("ZZIONE", "ZZITWO"):
            assert await seofacts.keep(store, sym, "consolidated", sections())
        assert await seofacts.keep(store, "ZZITWO", "consolidated", _with_quarter("Dec 2026"))
        web = FakeWeb(paths)
        async with web.client() as c:
            out = await indexnow.run(store, PROD, client=c)
            assert [p["urlList"][0].removeprefix(SITE) for p in web.posts][:2] == ["/", "/stocks/ZZITWO"]
            assert max(len(p["urlList"]) for p in web.posts) == 2 and out["left"] == 6 - out["sent"] and 3 <= out["sent"] <= 4
            for _ in range(3):
                out = await indexnow.run(store, PROD, client=c)
        assert out["due"] == 0 and sorted(web.sent()) == sorted(paths)           # everything once, nothing twice
    finally:
        await _clean(store)


async def test_addresses_are_escaped_as_the_protocol_asks_and_ampersands_stay():
    web = FakeWeb([])
    async with web.client() as c:
        await indexnow.submit(c, SITE, "k" * 32, ["/stocks/M&M", "/a b", "/q?x=1&y=%20z", "/caf\u00e9"])
    assert web.posts[0]["urlList"] == [f"{SITE}/stocks/M&M", f"{SITE}/a%20b", f"{SITE}/q?x=1&y=%20z", f"{SITE}/caf%C3%A9"]


def test_an_answer_without_json_is_kept_too_and_never_the_key():
    k = indexnow.key(SECRET)
    assert indexnow.said(httpx.Response(403, text=f"<b>no {k}</b>"), k) == "<b>no <key></b>"
    assert indexnow.said(httpx.Response(403, text="[1]"), k) == "[1]" and indexnow.said(httpx.Response(403), k) == "no text"
    assert len(indexnow.said(httpx.Response(500, text="y" * 9000), k)) == 300


async def test_a_key_file_with_noindex_stops_the_job_before_any_call():
    web = FakeWeb(["/zzi-a"], key_headers={"X-Robots-Tag": "noindex, nofollow"})
    async with web.client() as c:
        with pytest.raises(RuntimeError, match="noindex"):
            await indexnow.run(SimpleNamespace(pool=None), PROD, client=c)
    assert web.posts == []


@pg
async def test_waiting_for_the_key_is_shown_as_degraded_with_its_reason_not_as_a_broken_job(store, monkeypatch, capsys):  # noqa: F811
    from finlit import worker
    from finlit.jobs.reasons import PARTIAL_EXIT

    async def close():
        pass

    async def connect(*a, **kw):
        return store

    async def run(st, settings):
        return result

    monkeypatch.setattr(store, "close", close)   # the fixture closes it
    monkeypatch.setattr(worker.Store, "connect", connect)
    monkeypatch.setattr(indexnow, "run", run)
    result = {"waiting": "IndexNow answered 403 for 1 address: SomeCode"}
    assert await worker.main(["indexnow"], settings=make_settings()) == PARTIAL_EXIT and capsys.readouterr().out.strip().endswith("SomeCode")
    from finlit.jobs.status import short
    from finlit.jobs.reasons import explain
    from finlit.mf import _meta
    async with store.pool.acquire() as conn:
        kept = await _meta(conn, "run:indexnow")
    assert kept["status"] == "partial" and short(explain(kept)) == "IndexNow answered 403 for 1 address: SomeCode"   # what /api/jobs/status shows
    result = {"sent": 3, "left": 9}
    assert await worker.main(["indexnow"], settings=make_settings()) == 0
    async with store.pool.acquire() as conn:
        kept = await _meta(conn, "run:indexnow")
        await conn.execute("DELETE FROM mf_meta WHERE key = 'run:indexnow'")
    assert (kept["status"], kept["error"], kept["sent"], kept["left"]) == ("ok", None, 3, 9)


@pg
async def test_the_app_serves_the_key_file_before_the_website_s_catch_all(store, tmp_path):  # noqa: F811
    from finlit.api import create_app
    (tmp_path / "index.html").write_text("<!doctype html><html><head><title>t</title></head><body><div id=root></div></body></html>")
    settings = make_settings(frontend_dist=str(tmp_path))
    app = create_app(settings, store=store)
    k = indexnow.key(settings.secret_key)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        r = await c.get(f"/{k}.txt")
        h = await c.head(f"/{k}.txt")
        bot = await c.get(f"/{k}.txt", headers={"User-Agent": "Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)"})
    assert r.status_code == 200 and r.text == k and h.status_code == 200 and bot.status_code == 200 and bot.text == k
    assert all("x-robots-tag" not in x.headers and x.headers["content-type"].startswith("text/plain") for x in (r, h, bot))
