"""Discover's list views, filing groups and call topics have their own title, description, heading and text from stored data; the addresses with nothing of
their own stay open, out of search, with their links followed. All companies here are made up."""
import html
import json
import re
from datetime import date
from pathlib import Path

import pytest

from finlit import seo, seo_lists, sitemapdays
from finlit.discovery import api, board, sources
from finlit.discovery import keywords as K
from finlit.hotcache import CACHE
from test_discover_sector_pages import ROWS as LEVEL_ROWS
from test_discover_theme_pages import ADVICE, BASE, FRONT, desc_of, site, words  # noqa: F401 (site is a fixture)
from test_integration import store  # noqa: F401  (fixture)

ROWS = [{**r, "ev": {"order": 1 + i % 2, "legal": 1} if i < 6 else {"rating": 1} if i == 6 else {}} for i, r in enumerate(LEVEL_ROWS)]
FILED = [{"d": "2026-12-22", "s": "ZZ01", "n": "Example <1> Ltd", "l": "https://nsearchives.nseindia.com/corporate/x.pdf", "t": "A made-up person joins"}, {"d": "2026-12-20", "s": "ZZ02", "n": "Example 02 Ltd", "l": "javascript:alert(1)", "t": "x"}]
BOARD = {"rows": ROWS, "days": 90, "themes": [], "efil": {"order": FILED}}
LEVELS, GROUPS = board.sector_pages(BOARD), board.group_pages(BOARD)
TOPIC = {"label": "Margins & Profitability", "n": 12, "figures": 9, "tones": {"Positive": 8, "Mixed": 4, "Negative": 0}, "keywords": ["Operating leverage"], "verify": ["Separate one-off items."],
         "sectors": [("Industrials", 11), ("Diversified", 1)], "from": "2026-01-05", "to": "2026-12-24"}
CALLS = {"read": 20, "companies": 1367, "days": 400, "newest": "2026-12-24",
         "topics": {k.split("/")[1]: {**TOPIC, "label": k} for k in seo.discover_groups() if k.startswith("calls/")} | {"margins-and-profitability": TOPIC}}


def test_a_filing_group_says_its_own_stored_figures():
    r = seo.render_group(BASE, "order", GROUPS["order"], LEVELS)
    t = words(r)
    assert r.robots == "index" and r.title == "Order wins: Filings of the Last 90 Days | FinLit" and r.body.count("<h1>") == 1 and "<h1>Order wins</h1>" in r.body
    assert "6 listed Indian companies on FinLit Discover made at least one exchange filing in the last 90 days that FinLit sorts under Order wins." in t and "They made 9 such exchange filings." in t and "can be sorted wrongly" in t
    assert '22 Dec 2026: <a href="/stocks/ZZ01">Example &lt;1&gt; Ltd</a> (<a href="https://nsearchives.nseindia.com/corporate/x.pdf" rel="nofollow noopener">filing</a>)' in r.body
    assert "javascript:" not in r.body and "made-up person" not in r.body                    # a filing's headline can name a person: not repeated here
    assert '<a href="/discover/sectors/industrials">Industrials</a> (6)' in r.body and re.findall(r'<li><a href="/stocks/(ZZ\d+)">', r.body) == sorted(r["s"] for r in ROWS[:6])


def test_a_small_or_empty_group_is_open_but_not_indexed():
    one, none = seo.render_group(BASE, "rating", GROUPS["rating"], LEVELS), seo.render_group(BASE, "mna", GROUPS["mna"], LEVELS)
    assert one.robots == none.robots == "noindex" and one.follow and none.follow and '"noindex, follow"' in one.head and "canonical" not in one.head
    assert "1 listed Indian company on FinLit Discover made at least one exchange filing" in words(one) and "No company on FinLit Discover made an exchange filing" in words(none) and "A to Z" not in words(none)
    text = seo.render_changes(BASE, GROUPS).body
    assert '<a href="/discover/changes/order">Order wins</a>: 6 companies, 9 filings' in text and "<li>Credit ratings: 1 company, 1 filing</li>" in text


def test_two_groups_are_never_for_search_and_no_group_says_a_filing_came_true():
    for k in ("management", "legal"):
        g = {**GROUPS[k], "n": 200}
        r = seo.render_group(BASE, k, g, LEVELS)
        assert not seo.group_indexed(g) and r.robots == "noindex" and '"noindex, follow"' in r.head
        text = seo.render_changes(BASE, {**GROUPS, k: g}).body
        assert f"<li>{g['label']}: 200 companies" in text and f"/discover/changes/{k}" not in text
    for k, g in GROUPS.items():
        assert not re.search(r"\b(received|won|bought|sold|raised|signed|penalty|had a)\b", words(seo.render_group(BASE, k, g, LEVELS))), k


def test_the_sectors_view_lists_every_level_and_links_those_in_search():
    r = seo.render_sectors_view(BASE, LEVELS)
    assert r.robots == "index" and "25 listed Indian companies" in desc_of(r)
    assert '<li>Diversified (1)</li>' in r.body and '<a href="/discover/sectors/industrials">Industrials</a> (12): <a href="/discover/sectors/industrials/capital-goods">Capital Goods</a> (6)' in r.body
    assert "/discover/sectors/healthcare/healthcare" not in r.body and "/discover/industries/healthcare-services" in r.body


def test_a_topic_says_its_counts_and_quotes_no_call():
    r = seo.render_topic(BASE, "margins-and-profitability", TOPIC, LEVELS)
    t = words(r)
    assert r.robots == "index" and r.title == "Margins & Profitability: Indian Earnings Calls | FinLit"
    assert "12 listed Indian companies name its keywords on their newest earnings call." in t and "9 of them give a figure" in t and "from 5 Jan 2026 to 24 Dec 2026" in t
    assert "8 positive and 4 mixed" in t and "negative" not in t and "Operating leverage" in t and "Separate one-off items." in t and "<li>Diversified (1)</li>" in r.body
    assert (K.MIN_DISTINCT, K.MIN_TOTAL) == (2, 5)                  # the rule the text states
    small = seo.render_topic(BASE, "x", {**TOPIC, "n": 1, "figures": 1}, LEVELS)
    assert small.robots == "noindex" and "1 listed Indian company names its keywords on its newest earnings call." in words(small) and "1 of them gives" in words(small)
    calls = seo.render_calls(BASE, CALLS)
    assert calls.robots == "index" and "1,367 listed Indian companies" in desc_of(calls) and "newest 24 Dec 2026" in words(calls)


def test_heads_are_unique_fit_and_advise_nothing():
    label = {g: sources.label_of(b) for b in sources.LEX["calls"].buckets for g in [board.slug_of(sources.label_of(b))]}
    plain = [seo.render_generic(BASE, "discover/" + p) for p in seo.DISCOVER_PLAIN]
    out = [seo.render_changes(BASE, GROUPS), seo.render_sectors_view(BASE, LEVELS), seo.render_calls(BASE, CALLS), *(seo.render_group(BASE, k, {**g, "n": 9}, LEVELS) for k, g in GROUPS.items()),
           *(seo.render_topic(BASE, g, {**TOPIC, "label": n}, LEVELS) for g, n in label.items()), *plain]
    assert len(out) == 23 and len({r.title for r in out}) == len({desc_of(r) for r in out}) == len(out)
    for r in out:
        assert len(html.unescape(r.title)) <= 65 and len(desc_of(r)) <= 155 and not ADVICE.search(r.title + desc_of(r) + words(r)), r.title
    for r in [*plain, seo.render_generic(BASE, "discover/results"), seo.render_generic(BASE, "discover/results/income-statement-line-items")]:
        assert r.status == 200 and r.robots == "noindex" and '"noindex, follow"' in r.head and r.body.count("<h1>") == 1


def test_an_account_page_still_says_nofollow():
    assert '"noindex, nofollow"' in seo.render_private(BASE, "account").head


def test_the_words_are_the_pages_own():
    model = (FRONT / "src" / "discovery" / "model.ts").read_text(encoding="utf-8")
    assert tuple(board.GROUPS) == board.EVENTS
    for k, label in board.GROUPS.items():
        assert f'k: "{k}", t: "{label}"' in model
    page = (FRONT / "src" / "pages" / "Discovery.tsx").read_text(encoding="utf-8")
    for s in ("Filings of the Last ${board.days} Days", "What Changed: Filings of Listed Indian Companies", "NSE Sectors and Industries: Listed Indian Companies", "Indian Earnings Calls by Topic", "${t.label}: Indian Earnings Calls"):
        assert s in page, s


def test_the_sitemap_lists_them_and_finds_them_again():
    given = (("changes", date(2026, 12, 22)), ("changes/order", date(2026, 12, 22)), ("sectors", None), ("calls/margins-and-profitability", date(2026, 12, 24)))
    xml = seo.sitemap_xml(BASE, [], date(2026, 12, 27), views=given)
    assert f"<loc>{BASE}/discover/changes/order</loc><lastmod>2026-12-22</lastmod>" in xml and xml.count(f"<loc>{BASE}/discover/") == 4
    last = sitemapdays.listed(xml)
    assert {k for k in seo.discover_looked_up() if f"discover/{k}" in last} == {k for k, _ in given}
    assert 'part("discover views", read_views, kept_views)' in (Path(seo.__file__).parent / "web.py").read_text(encoding="utf-8")


# ---------------------------------------------------------------------------------------------------- the running site
@pytest.fixture
def views(site, monkeypatch):  # noqa: F811
    site.board["b"], site.calls, site.read = BOARD, CALLS, []

    async def fake(store, source="calls"):
        site.read.append(source)
        return site.calls
    monkeypatch.setattr(sources, "topic_pages", fake)
    return site


async def test_the_site_answers_each_with_its_own_page(views):
    for p, title in (("changes", "What Changed: Filings of Listed Indian Companies"), ("changes/order", "Order wins: Filings of the Last 90 Days"), ("sectors", "NSE Sectors and Industries: Listed Indian Companies"),
                     ("calls", "Indian Earnings Calls by Topic"), ("calls/margins-and-profitability", "Margins &amp; Profitability: Indian Earnings Calls")):
        r = await views.get(f"/discover/{p}")
        assert r.status_code == 200 and f"<title>{title} | FinLit</title>" in r.text and "x-robots-tag" not in r.headers, p
    for p in ("companies", "industries", "changes/rating", "changes/plans", "results", "results/income-statement-line-items"):
        r = await views.get(f"/discover/{p}")
        assert r.status_code == 200 and r.headers["x-robots-tag"] == "noindex, follow", p
    assert len(views.built) == 1 and views.read == ["calls"]                                 # one board and one read of the calls for all of them
    assert (await views.get("/discover/calls/zz")).status_code == 404
    hub = await views.get("/discover")
    assert all(f'href="/discover/{p}"' in hub.text for p in ("changes", "sectors", "calls")) and seo_lists.VIEWS_HTML in hub.text


async def test_nothing_read_yet_is_no_failure_and_not_for_search(views):
    views.board["b"], views.calls = {"rows": [], "themes": [], "days": 90}, {**CALLS, "companies": 0}
    for p in ("changes", "changes/order", "sectors", "calls", "calls/margins-and-profitability"):
        r = await views.get(f"/discover/{p}")
        assert r.status_code == 200 and r.headers["x-robots-tag"].startswith("noindex") and "No company" not in r.text, p
    CACHE.clear()


BOT = {"user-agent": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"}


async def opens(site, path):  # noqa: F811
    """A reader still gets the page (the app draws it), out of no error page; a crawler is asked to come back. Never a 500."""
    r, bot = await site.get(path), await site.get(path, headers=BOT)
    assert r.status_code == 200 and '<div id="root">' in r.text and "not found" not in r.text.lower(), path
    assert bot.status_code == 503 and bot.headers["retry-after"], path


async def test_calls_that_cannot_be_read_leave_the_page_open(views, monkeypatch):
    async def broken(store, source="calls"):
        raise OSError("the database is busy")
    monkeypatch.setattr(sources, "topic_pages", broken)
    for p in ("/discover/calls", "/discover/calls/margins-and-profitability"):
        await opens(views, p)
    assert (await views.get("/discover/changes/order", headers=BOT)).status_code == 200


async def test_a_board_that_cannot_be_read_leaves_the_pages_open(views, monkeypatch):
    async def broken(store, **kw):
        raise OSError("the database is busy")
    monkeypatch.setattr(board, "board", broken)
    for p in ("/discover/changes", "/discover/changes/order", "/discover/sectors", "/discover/calls", "/discover/sectors/industrials"):
        await opens(views, p)
    assert (await views.get("/discover", headers=BOT)).status_code == 200


async def test_a_board_of_an_old_shape_takes_only_the_groups_with_it(views):
    views.board["b"] = {**BOARD, "efil": {"order": [{"symbol": "ZZ01"}]}}                     # a filing without the fields the groups read
    for p in ("/discover/changes", "/discover/changes/order"):
        await opens(views, p)
    for p in ("/discover/sectors", "/discover/sectors/industrials", "/discover/calls"):
        assert (await views.get(p, headers=BOT)).status_code == 200, p


async def test_the_last_good_copy_stands_in(views, monkeypatch):
    assert "Order wins: Filings" in (await views.get("/discover/changes/order")).text

    async def broken(app):
        raise OSError("the database is busy")
    monkeypatch.setattr(api, "group_pages", broken)
    r = await views.get("/discover/changes/order", headers=BOT)
    assert r.status_code == 200 and "Order wins: Filings" in r.text


async def test_topics_are_counted_as_the_page_counts_them(store):  # noqa: F811
    names = [b for b in sources.LEX["calls"].buckets][:2]
    kw = sources.LEX["calls"].directory[names[0]][0]["name"]
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM discovery_documents")
        for i in range(3):
            b = {names[0]: {"score": 9 - i, "distinct": 2, "total": 6, "terms": {kw: 6}, "evidence": [f"{kw} of 12% for FY27."] if i else [], "verify": []}} if i < 2 else {}
            await conn.execute("INSERT INTO discovery_documents (symbol, source, company, doc_date, doc_link, status, buckets, tone_label) "
                               "VALUES ($1, 'calls', $2, $3, 'https://nsearchives.nseindia.com/x.pdf', 'ok', $4::jsonb, 'Positive')",
                               f"ZZT{i}", f"Example {i} Ltd", date(2026, 12, 10 + i), json.dumps(b))
    got, page = await sources.topic_pages(store), await sources.overview(store, "calls")
    assert got["read"] == page["read"] == 3 and got["companies"] == page["companies"] and got["newest"] == page["newest"] == "2026-12-12"
    assert list(got["topics"]) == [board.slug_of(b["label"]) for b in page["buckets"]]
    for t, b in zip(got["topics"].values(), page["buckets"]):
        assert (t["label"], t["n"], t["figures"], t["tones"], t["keywords"], t["verify"]) == (b["label"], b["companies"], b["withEvidence"], b["tones"], b["keywords"], b["verify"])
    assert next(iter(got["topics"].values()))["n"] >= 1
    json.dumps(got)
    assert (await api.topic_pages(type("A", (), {"state": type("S", (), {"store": store})})()))["read"] == 3
