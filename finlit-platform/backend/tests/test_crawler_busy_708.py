"""Task #708: a crawler page whose lookup found the database busy served the plain app shell (200, the home page's title, no H1, no canonical):
an indexable copy of the home page under the page's own address. Now a crawler's busy lookup is tried once more, and when it is still busy the
crawler gets a 503 with Retry-After (come back later). A visitor's page is never held up and never a 503: the plain shell draws the page itself.

The pool here is made up: it says "busy" (the 5 s wait for a free connection, asyncio.TimeoutError) a set number of times, then answers with
no row, so a page that got through is the made-up fund code's own 404 page (its own title), never the shell.
"""
import asyncio
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from finlit import seo, web

GOOGLEBOT = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
GPTBOT = "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; GPTBot/1.2; +https://openai.com/gptbot"
BROWSER = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
SHELL = '<html><head><title>x</title></head><body><div id="root"></div></body></html>'


class _Conn:
    def __init__(self, pool):
        self.pool = pool

    async def fetchrow(self, sql, *args):
        if self.pool.broken:
            raise RuntimeError("a bug, not a busy database")
        return None                     # no such scheme: the page is the 404 version, with its own head


class _Acquire:
    def __init__(self, pool):
        self.pool = pool

    async def __aenter__(self):
        self.pool.calls += 1
        if self.pool.busy > 0:
            self.pool.busy -= 1
            raise asyncio.TimeoutError()  # what the pool raises after its 5 s wait for a free connection (store._Pool)
        return _Conn(self.pool)

    async def __aexit__(self, *exc):
        return False


class _Pool:
    def __init__(self, busy=0, broken=False):
        self.busy, self.broken, self.calls = busy, broken, 0

    def acquire(self, *, timeout=None):
        return _Acquire(self)


@pytest.fixture
def make_site(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text(SHELL)
    monkeypatch.setattr(web, "BUSY_PAUSE_S", 0.0)
    seo._cache.clear()                  # no remembered fund row from another test

    def make(pool):
        app = FastAPI()
        app.state.store = SimpleNamespace(pool=pool)
        assert web.mount_frontend(app, tmp_path)
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")

    yield make
    seo._cache.clear()


async def test_a_crawler_gets_503_with_retry_after_when_the_database_stays_busy(make_site):
    pool = _Pool(busy=2)
    r = await make_site(pool).get("/funds/990001", headers={"user-agent": GOOGLEBOT})
    assert r.status_code == 503
    assert r.headers["retry-after"] == "120" and r.headers["cache-control"] == "no-store"
    assert 'id="root"' not in r.text and "<title>x</title>" not in r.text    # never the home-titled shell
    assert pool.calls == 2                                                    # tried once more before giving up


async def test_a_crawler_gets_the_page_when_the_second_try_answers(make_site):
    pool = _Pool(busy=1)
    r = await make_site(pool).get("/funds/990002", headers={"user-agent": GPTBOT})
    assert pool.calls == 2
    assert r.status_code == 404                                               # the made-up code's own page, looked up on the second try
    assert "<title>Page not found | FinLit</title>" in r.text and "<title>x</title>" not in r.text


async def test_a_visitor_is_never_held_up_and_never_gets_503(make_site):
    pool = _Pool(busy=2)
    r = await make_site(pool).get("/funds/990003", headers={"user-agent": BROWSER})
    assert r.status_code == 200 and r.text == SHELL                          # the plain shell, as before: the app draws the page
    assert r.headers["cache-control"] == "private, no-cache" and "retry-after" not in r.headers
    assert pool.calls == 1                                                    # no second try for a visitor


async def test_any_failed_lookup_asks_a_crawler_to_come_back(make_site):
    """Task #917 changed this: a lookup that failed for another reason gave a crawler the empty shell with a 200, titled as the home page."""
    pool = _Pool(broken=True)
    r = await make_site(pool).get("/funds/990004", headers={"user-agent": GOOGLEBOT})
    assert r.status_code == 503 and r.headers["retry-after"] == "120" and 'id="root"' not in r.text
    assert pool.calls == 1                                                    # a second try is for a busy database only
    r = await make_site(_Pool(broken=True)).get("/funds/990004", headers={"user-agent": BROWSER})
    assert r.status_code == 200 and r.text == SHELL                          # a visitor's page draws itself, as before


async def test_a_head_request_from_a_crawler_gets_the_same_503(make_site):
    pool = _Pool(busy=2)
    r = await make_site(pool).head("/funds/990005", headers={"user-agent": GOOGLEBOT})
    assert r.status_code == 503 and r.headers["retry-after"] == "120"
