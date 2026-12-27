"""Task #666, a trial (NOT IN USE: the owner chose on 27 Dec 2026 to keep the opening logo on the home page, for visitors too): a visitor's "/" is the landing page itself, from the build's dist/home-page.json; someone signed in is sent the text as
before, so they never see the visitors' page."""
import html
import json
import re

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from finlit import edgecache, seo
from finlit.web import mount_frontend
from test_seo import BASE

SHELL = '<!doctype html><html lang="en" data-theme="light"><head><title>x</title></head><body><div id="root"></div><div id="ll-boot"></div></body></html>'
PIECE = {"css": ["/assets/L-1.css"], "html": '<section><h1 id="hh-title">Research deeper</h1><a href="/markets">Markets today</a></section>'}


@pytest.fixture
def site(tmp_path):
    (tmp_path / "index.html").write_text(SHELL, encoding="utf-8")
    (tmp_path / "home-page.json").write_text(json.dumps(PIECE), encoding="utf-8")
    app = FastAPI()
    mount_frontend(app, tmp_path)
    return TestClient(app), tmp_path


def h1s(page: str) -> list:
    return re.findall(r"<h1[^>]*>(.*?)</h1>", page)


def test_a_visitor_is_sent_the_page_with_one_heading_and_every_link(site):
    client, _ = site
    r = client.get("/")
    assert r.status_code == 200 and h1s(r.text) == ["Research deeper"]
    assert '<div id="root"><!--email_off--><main data-seo="1" data-home="1"><div class="hh" data-text-asis=""><section>' in r.text
    assert '<html class="lp926" lang="en"' in r.text and '<link rel="stylesheet" crossorigin href="/assets/L-1.css">' in r.text.split("</head>")[0]
    links = set(re.findall(r'href="(/[^"]*)"', r.text))
    before = set(re.findall(r'href="(/[^"]*)"', seo.render_static(BASE, "").body))
    in_words = {"/funds/122639", "/stocks/RELIANCE", "/prism/RELIANCE"}     # examples in the text about the page only; the landing page has its own
    assert before - links <= in_words, before - links - in_words
    assert r.headers["cache-control"] == edgecache.SHARED
    assert client.get("/?utm_source=x").text == r.text


def test_it_says_what_finlit_ventures_is_in_the_sites_own_words(site):
    client, _ = site
    words = html.unescape(client.get("/").text)
    part = words[words.index("<h2>What is FinLit Ventures?</h2>"):words.index('<nav aria-label="Main pages">')]
    assert [re.sub(r"<[^>]+>", "", x) for x in re.findall(r"<p>(.*?)</p>", part)] == [seo.ABOUT_FIRST, seo.DISAMBIGUATION, seo.PUBLIC[""].description]
    assert re.findall(r'href="([^"]+)"', part) == ["/about", "/plans"]
    assert words.count('href="/about"') == 1 and words.index('class="home-links"') < words.index("<h2>What is FinLit Ventures?</h2>")   # in the visible part under the page


@pytest.mark.parametrize("headers", [{"cookie": "__Host-fl_session=abc"}, {"cookie": "fl_session=abc"}, {"authorization": "Bearer x"}])
def test_someone_signed_in_is_never_sent_the_visitors_page(site, headers):
    client, _ = site
    r = client.get("/", headers=headers)
    assert "data-home" not in r.text and "lp926" not in r.text and h1s(r.text) == ["Every listed Indian stock, scored and explained"]
    assert r.headers["cache-control"] == edgecache.PRIVATE


@pytest.mark.parametrize("piece", [None, "not json", "{}", '{"css": [], "html": "<h1>x</h1>"}', '["x"]'])
def test_without_a_whole_piece_the_home_page_is_served_as_before(site, piece):
    client, dist = site
    if piece is None:
        (dist / "home-page.json").unlink()
    else:
        (dist / "home-page.json").write_text(piece, encoding="utf-8")
    r = client.get("/")
    assert r.status_code == 200 and "data-home" not in r.text and h1s(r.text) == ["Every listed Indian stock, scored and explained"]


def test_no_other_page_carries_it(site):
    client, _ = site
    assert "data-home" not in client.get("/screener").text
