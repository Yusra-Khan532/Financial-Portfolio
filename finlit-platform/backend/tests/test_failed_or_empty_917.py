"""Task #917: a lookup that FAILED (an error, a time-out, a busy database) is not a page with nothing to say yet. Failed: the last good copy when one is
kept, and only then a 503 for a crawler; one log line either way. No figures yet: 200 with the page's name. Not existing: 404. Names are made up."""
import asyncio
import logging
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from finlit import datastory, ipoapi, seo, superinvestors, web
from finlit.web import mount_frontend
from test_seo import BASE, INDEX

BOT = {"user-agent": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"}
FUND = {"name": "Alpha Bluechip Fund", "amc": "Alpha Mutual Fund", "category": "Equity Scheme - Large Cap Fund", "active": True, "plan": "Direct", "option_class": "Growth"}
IPO = {"id": 11, "name": "Beta Foods", "board": "sme", "status": "upcoming"}


@pytest.fixture
def site(tmp_path, monkeypatch):
    """The website with what it stores: a company, a fund and an IPO, each with its name and no figure at all. `down`: the error every lookup meets."""
    (tmp_path / "index.html").write_text(INDEX)
    seo._cache.clear()
    monkeypatch.setattr(web, "BUSY_PAUSE_S", 0.0)
    down = SimpleNamespace(error=None)

    def answer(value):
        async def f(*a, **k):
            if down.error:
                raise down.error
            return value(*a)
        return f
    monkeypatch.setattr(web.seofacts, "page", answer(lambda app, sym: ("Gamma Steel Ltd", None, None, None) if sym.upper() == "GAMMA" else None))
    monkeypatch.setattr(web, "fund_row", answer(lambda pool, code: dict(FUND) if code == 7 else None))
    monkeypatch.setattr(ipoapi, "crawler_record", answer(lambda store, i: dict(IPO) if i == 11 else None))
    monkeypatch.setattr(datastory, "figures", answer(lambda store, story: None))
    monkeypatch.setattr(superinvestors, "held", answer(lambda app: None))
    app = FastAPI()
    app.state.settings, app.state.store = SimpleNamespace(public_site_url=BASE), SimpleNamespace(pool=None)
    app.state.fund_houses = {"until": float("inf"), "houses": {}}
    assert mount_frontend(app, tmp_path)
    c = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
    yield SimpleNamespace(get=c.get, down=down)
    seo._cache.clear()


@pytest.mark.parametrize("path,name", [("/stocks/GAMMA", "Gamma Steel"), ("/funds/7", "Alpha Bluechip Fund"), ("/ipo/11", "Beta Foods"),
                                       (f"/{datastory.STORIES[0].path}", datastory.STORIES[0].title)])
async def test_a_page_without_figures_answers_200_with_its_name(site, path, name):
    for headers in (BOT, {}):
        r = await site.get(path, headers=headers)
        assert r.status_code == 200 and "retry-after" not in r.headers and "x-robots-tag" not in r.headers, path
        assert f"<h1>{name}" in r.text and f'<link rel="canonical" href="{BASE}{path}">' in r.text, path


async def test_a_data_story_without_figures_says_so_and_gives_none(site):
    text = (await site.get(f"/{datastory.STORIES[0].path}", headers=BOT)).text
    assert "have not been read yet" in text and "Share debt-free" not in text


@pytest.mark.parametrize("path", ["/stocks/NOSUCH", "/funds/8", "/ipo/12"])
async def test_what_does_not_exist_is_a_404(site, path):
    assert (await site.get(path, headers=BOT)).status_code == 404


async def test_nothing_loaded_to_tell_is_neither_a_failure_nor_a_404_and_stays_out_of_search(site):
    r = await site.get("/superinvestors/name/some-holder", headers=BOT)
    assert r.status_code == 200 and "noindex" in r.headers["x-robots-tag"] and "retry-after" not in r.headers


@pytest.mark.parametrize("error,why", [(RuntimeError("bug"), "error"), (asyncio.TimeoutError(), "busy"), (ConnectionResetError(), None)])
async def test_a_failed_lookup_without_a_copy_is_a_503_for_a_crawler_and_the_app_for_a_visitor(site, caplog, error, why):
    site.down.error = error
    with caplog.at_level(logging.WARNING, logger="finlit.web"):
        r = await site.get("/ipo/11", headers=BOT)
    assert r.status_code == 503 and r.headers["retry-after"] == "120" and r.headers["cache-control"] == "no-store"
    said = [x.getMessage() for x in caplog.records if "seo lookup failed" in x.getMessage()]
    assert len(said) == 1 and "ipo/11" in said[0] and "503" in said[0] and (why is None or f"({why})" in said[0])
    r = await site.get("/ipo/11")
    assert r.status_code == 200 and "<h1>" not in r.text


async def test_a_failed_lookup_is_answered_from_the_last_good_copy(site, caplog, monkeypatch):
    before = {p: (await site.get(p, headers=BOT)).text for p in ("/ipo/11", "/funds/7", "/stocks/GAMMA")}
    seo._cache.clear()
    site.down.error = RuntimeError("bug")
    with caplog.at_level(logging.WARNING, logger="finlit.web"):
        for p, text in before.items():
            r = await site.get(p, headers=BOT)
            assert r.status_code == 200 and r.text == text and "retry-after" not in r.headers, p
    said = [x.getMessage() for x in caplog.records if "seo lookup failed" in x.getMessage()]
    assert len(said) == 3 and all("last good copy is served" in x for x in said)
    assert (await site.get("/stocks/gamma/", headers=BOT)).headers["location"] == "/stocks/GAMMA"      # another way to write it still moves
    monkeypatch.setattr(web, "GOOD_COPY_S", 0.0)
    assert (await site.get("/ipo/11", headers=BOT)).status_code == 503                                 # too old a copy is not served


async def test_the_kept_copy_still_draws_the_pages_share_picture(site):
    """Task #919 draws /share/<page>.png from what the page says. While the lookup fails, the kept copy answers for it too: never a 404 for a page that exists."""
    text = (await site.get("/funds/7")).text
    address = text.split('property="og:image" content="')[1].split('"')[0].replace(BASE, "")
    assert address.startswith("/share/funds/7.png")
    before = (await site.get(address)).content
    seo._cache.clear()                  # or the lookup's own hour-long copy of the row would answer, and nothing would fail
    site.down.error = RuntimeError("the database is away")
    r = await site.get(address)
    assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.content == before


async def test_only_so_many_copies_are_kept_and_a_404_is_never_one(site, monkeypatch):
    monkeypatch.setattr(web, "GOOD_COPIES", 1)
    for p in ("/ipo/11", "/funds/7", "/ipo/12"):
        await site.get(p, headers=BOT)
    seo._cache.clear()
    site.down.error = RuntimeError("bug")
    assert [(await site.get(p, headers=BOT)).status_code for p in ("/ipo/11", "/funds/7", "/ipo/12")] == [503, 200, 503]
