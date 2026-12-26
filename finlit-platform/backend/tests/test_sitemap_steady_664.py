"""Task #664 (22 Dec 2026): a busy database never takes the sitemap away and never empties it.

The live sitemap answered 503 at 03:02 IST, when the website had to build it while the night's jobs kept the database busy. The companies' days now come
from a kept copy that a job refreshes; the last good sitemap is served at once while a new one is built behind it; and a page type that cannot be read
keeps its last good rows."""
import asyncio
import json
from datetime import date
from types import SimpleNamespace

import httpx
import pytest

from finlit import newsjournal, seo, sitemapdays
from test_integration import make_settings, store  # noqa: F401
from test_seo import every_sitemap

pytestmark = pytest.mark.integration
SYM = "ZZSTEADY"
KEYS = (seo.SITEMAP_KEY, seo.SITEMAP_LAST_KEY, seo.SITEMAP_LOCK_KEY, seo.SITEMAP_BEFORE_KEY, sitemapdays.KEY)


async def _clean(st):
    await st.redis.delete(*KEYS)
    async with st.pool.acquire() as conn:
        for t in ("feed_items", "seo_facts", "scores", "companies"):
            await conn.execute(f"DELETE FROM {t} WHERE symbol = $1", SYM)


@pytest.fixture
async def site(store, tmp_path):  # noqa: F811
    from finlit.api import create_app
    (tmp_path / "index.html").write_text("<!doctype html><html><head><title>t</title></head><body><div id=root></div></body></html>")
    await _clean(store)
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO companies (symbol, name) VALUES ($1, 'Steady Example Ltd')", SYM)
        await conn.execute("INSERT INTO scores (symbol, statement, model) VALUES ($1, 'consolidated', 'v1')", SYM)
        await conn.execute("INSERT INTO feed_items (kind, title, symbol, item_date) VALUES ('result', 'made up', $1, '2026-11-07')", SYM)
    app = create_app(make_settings(frontend_dist=str(tmp_path)), store=store)
    app.state.store = store
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        yield c
    await _clean(store)


async def _get(c):
    """The sitemap index's answer, with the text of every part it lists after its own (task #664 part 3)."""
    r = await c.get("/sitemap.xml")
    return SimpleNamespace(status_code=r.status_code, headers=r.headers, text=await every_sitemap(c) if r.status_code == 200 else r.text)


def _day(xml: str):
    row = xml.split(f"/stocks/{SYM}</loc>")[1].split("</url>")[0]
    return row.split("<lastmod>")[1].split("<")[0] if "<lastmod>" in row else None


async def _until(check):
    """Wait for the build behind the answer."""
    for _ in range(200):
        if await check():
            return True
        await asyncio.sleep(0.05)
    return False


async def _boom(*a, **k):
    raise TimeoutError("made up: the database is busy")


async def test_the_website_reads_the_kept_days_and_does_not_work_them_out(site, store, monkeypatch):  # noqa: F811
    assert (await sitemapdays.refresh(store))[SYM] == "2026-11-07"          # the job's part
    monkeypatch.setattr(sitemapdays, "refresh", _boom)                      # the website never needs the big query while a copy is kept
    r = await _get(site)
    assert r.status_code == 200 and _day(r.text) == "2026-11-07" and r.headers["cache-control"] == "public, max-age=3600"


async def test_first_start_with_an_empty_redis_lists_everything_and_the_days_return_when_they_are_there(site, store, monkeypatch):  # noqa: F811
    """The jobs container moves to new code hours after the website: no days, no last copy. Never a 503, never an empty part, and only for ten minutes."""
    asked = []

    async def slow(st, timeout=None):
        asked.append(timeout)
        raise TimeoutError
    real = sitemapdays.refresh
    monkeypatch.setattr(sitemapdays, "refresh", slow)
    r = await _get(site)
    assert r.status_code == 200 and SYM in r.text and _day(r.text) is None and asked == [sitemapdays.WEB_TRY_S]
    assert 0 < await store.redis.ttl(seo.SITEMAP_KEY) <= 600 and await store.redis.get(seo.SITEMAP_LAST_KEY) is None
    await _get(site)
    assert await store.redis.get(seo.SITEMAP_LAST_KEY) is None              # a copy without the days never becomes the last good one
    monkeypatch.setattr(sitemapdays, "refresh", real)
    await store.redis.delete(seo.SITEMAP_KEY)                               # the ten minutes are over
    assert _day((await _get(site)).text) == "2026-11-07"
    assert json.loads(await store.redis.get(sitemapdays.KEY))[SYM] == "2026-11-07" and await store.redis.ttl(sitemapdays.KEY) > 7 * 86400
    assert await store.redis.get(seo.SITEMAP_LAST_KEY) is not None


async def test_a_whole_copy_without_a_last_good_one_becomes_it_and_a_damaged_one_is_built_again(site, store):  # noqa: F811
    whole = (await _get(site)).text
    await store.redis.delete(seo.SITEMAP_LAST_KEY)
    await _get(site)
    assert await store.redis.exists(seo.SITEMAP_LAST_KEY)
    for damaged in ("{not json", "[]", "7", '{"pages": "x"}'):
        await store.redis.set(seo.SITEMAP_KEY, damaged, ex=3000)
        await store.redis.set(seo.SITEMAP_LAST_KEY, damaged, ex=3000)
        assert (await _get(site)).text == whole


async def test_on_the_first_start_the_copy_from_the_version_before_stands_in_for_what_cannot_be_read(site, store, monkeypatch):  # noqa: F811
    """A new version has a new key: its first build finds no last good copy of its own, but the rows of the version before (v4: the index and its parts, as JSON)."""
    before = seo.sitemap_set("http://test", seo.sitemap_rows("http://test", [(SYM, date(2026, 11, 6))], date(2026, 12, 22), houses=("a-fund-house",)))
    await store.redis.set(seo.SITEMAP_BEFORE_KEY, json.dumps(before), ex=900)
    monkeypatch.setattr(sitemapdays, "refresh", _boom)
    assert _day((await _get(site)).text) == "2026-11-06"
    await store.redis.delete(seo.SITEMAP_KEY)
    monkeypatch.setattr(sitemapdays, "companies", _boom)
    r = await _get(site)
    assert r.status_code == 200 and _day(r.text) == "2026-11-06"


async def test_when_the_hour_is_over_readers_get_the_last_good_copy_at_once_and_one_build_runs_behind(site, store, monkeypatch):  # noqa: F811
    whole = (await _get(site)).text
    await store.redis.delete(seo.SITEMAP_KEY)
    gate, builds, real = asyncio.Event(), [], sitemapdays.companies

    async def slow(st, timeout):
        builds.append(1)
        await gate.wait()
        return await real(st, timeout)
    monkeypatch.setattr(sitemapdays, "companies", slow)
    two = await asyncio.wait_for(asyncio.gather(_get(site), _get(site)), 9)   # both answered while the build is stuck
    assert [(r.status_code, r.text) for r in two] == [(200, whole)] * 2
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE feed_items SET item_date = '2026-11-08' WHERE symbol = $1", SYM)
    await store.redis.delete(sitemapdays.KEY)
    gate.set()
    assert await _until(lambda: store.redis.exists(seo.SITEMAP_KEY)) and len(builds) == 1
    assert _day((await _get(site)).text) == "2026-11-08"


async def test_a_failed_build_keeps_the_last_good_copy_and_is_tried_again_after_ten_minutes_not_by_every_reader(site, store, monkeypatch):  # noqa: F811
    whole = (await _get(site)).text
    await store.redis.delete(seo.SITEMAP_KEY)
    tries = []

    def bad(*a, **k):
        tries.append(1)
        raise TimeoutError
    monkeypatch.setattr("finlit.seo.sitemap_set", bad)                      # not a row source: the build itself fails
    for _ in range(3):
        r = await _get(site)
        assert r.status_code == 200 and r.text == whole
        await asyncio.sleep(0.2)
    assert await store.redis.get(seo.SITEMAP_KEY) is None and len(tries) == 1
    assert 0 < await store.redis.ttl(seo.SITEMAP_LOCK_KEY) <= 600


@pytest.mark.parametrize("target", [(sitemapdays, "companies"), (sitemapdays, "refresh"), (newsjournal, "sitemap_rows"), ("finlit.learn.site.sitemap_paths",),
                                    ("finlit.etf._load",), ("finlit.datastory.read_days",)])
async def test_a_page_type_that_cannot_be_read_keeps_its_last_good_rows_for_ten_minutes(site, store, monkeypatch, target):  # noqa: F811
    doc = "learn/sectors/chemicals"
    rows = {f"stocks/{SYM}": date(2026, 11, 7), "etfs/ZZETF": date(2026, 12, 18), "news/journal/2026-12-made-up": date(2026, 12, 1), "ipo/99000001": None,
            "funds/99000002": date(2026, 11, 6), doc: date(2026, 12, 14), "research/data": date(2026, 12, 2)}
    last = "<urlset>" + "".join(f"<url><loc>http://test/{p}</loc>{f'<lastmod>{d}</lastmod>' if d else ''}</url>" for p, d in rows.items()) + "</urlset>"
    last = json.dumps({"index": "<sitemapindex></sitemapindex>", "pages": last})
    await store.redis.set(seo.SITEMAP_LAST_KEY, last, ex=900)
    monkeypatch.setattr(*target, _boom)
    assert (await site.get("/sitemaps/pages.xml")).text == json.loads(last)["pages"]
    assert await _until(lambda: store.redis.exists(seo.SITEMAP_KEY))
    now = sitemapdays.listed(await _text(store, seo.SITEMAP_KEY))
    want = {"companies": f"stocks/{SYM}", "refresh": f"stocks/{SYM}", "sitemap_rows": "news/journal/2026-12-made-up"}.get(target[-1]) or \
        {"finlit.learn.site.sitemap_paths": doc, "finlit.etf._load": "etfs/ZZETF", "finlit.datastory.read_days": "research/data"}[target[0]]
    assert now.get(want, "gone") == rows[want] or want == "research/data" and want in now
    assert ("etfs/ZZETF" in now) == (want == "etfs/ZZETF")                  # a type that was read shows what was read, even when that is less
    assert 0 < await store.redis.ttl(seo.SITEMAP_KEY) <= 600
    assert await _text(store, seo.SITEMAP_LAST_KEY) == last                 # only a whole one replaces it


async def _text(st, key):
    v = await st.redis.get(key)
    return v.decode() if isinstance(v, bytes) else v


async def test_with_no_copy_at_all_and_no_list_of_companies_it_asks_to_come_back(site, store, monkeypatch):  # noqa: F811
    monkeypatch.setattr(sitemapdays, "companies", _boom)
    r = await _get(site)
    assert r.status_code == 503 and r.headers["retry-after"] and "no-store" in r.headers["cache-control"]


async def test_readers_together_with_no_copy_wait_for_one_build(site, store, monkeypatch):  # noqa: F811
    builds, real = [], sitemapdays.companies

    async def count(st, timeout):
        builds.append(1)
        await asyncio.sleep(0.2)
        return await real(st, timeout)
    monkeypatch.setattr(sitemapdays, "companies", count)
    two = await asyncio.gather(_get(site), _get(site))
    assert [r.status_code for r in two] == [200, 200] and two[0].text == two[1].text and len(builds) == 1


async def test_the_indexnow_job_refreshes_the_days_and_goes_on_when_that_fails(store, monkeypatch):  # noqa: F811
    from finlit import indexnow
    from test_indexnow_664 import PROD, FakeWeb
    calls = []

    async def note(st):
        calls.append(st)
        raise TimeoutError
    monkeypatch.setattr(sitemapdays, "refresh", note)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM indexnow_sent")
    web = FakeWeb(["/zzi-a"])
    async with web.client() as c:
        assert (await indexnow.run(store, PROD, client=c))["sent"] == 1 and calls == [store]
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM indexnow_sent")
