"""Task #921 (PR C): /ipo/year/<year>, one page per year of IPOs, and the list of years on /ipo. Every issue here is made up."""
import html
import re
from datetime import date
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from finlit import ipoapi, ipoyears, seo, seo_lists
from finlit.web import mount_frontend
from test_ipo_crawler_757 import LISTED, ROWS, TODAY, Store
from test_seo import BASE, INDEX
from test_seo_company import ADVICE


def made(i, name, opened=None, listing=None, **kw):
    return {**LISTED, "ig_id": i, "name": name, "open_date": opened, "close_date": kw.pop("close", opened), "listing_date": listing, "listed": bool(listing), "tt": None, **kw}


MADE = {r["ig_id"]: r for r in (
    made(10, "Alpha  <b> Tools", date(2025, 12, 30), date(2026, 1, 5)),                                   # bidding opened in 2025, listed in 2026: a 2025 issue
    made(11, "Beta Foods", date(2025, 3, 3), date(2025, 3, 10), board="mainboard"),
    made(12, "Gamma Steel", date(2026, 12, 17), None, close=date(2026, 12, 21)),
    made(13, "Delta Labs", None, date(2024, 10, 14)),                                                    # no bidding day held: its listing day
    made(14, "Epsilon Yarns"),                                                                          # no day yet
    made(15, "Zeta Withdrawn", date(2025, 3, 20), None, issue='{"withdrawn": true}'))}


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.setattr(ipoapi, "_today", lambda: TODAY)
    monkeypatch.setattr(ipoapi, "_records", {"t": 0.0, "rows": None, "more": None, "task": None, "lock": None})


def app_of(store):
    return SimpleNamespace(state=SimpleNamespace(store=store))


async def test_the_years_are_newest_first_by_the_day_bidding_opened():
    y = await ipoyears.held(app_of(Store(MADE)))
    assert {k: [r["id"] for r in v] for k, v in y.items()} == {"2026": [12], "2025": [10, 15, 11], "2024": [13], "": [14]} and list(y) == ["2026", "2025", "2024", ""]


async def test_a_year_page_links_each_issue_once_with_its_date_and_no_figure_that_ranks_it():
    y = await ipoyears.held(app_of(Store(MADE)))
    r = seo.render_ipo_year(BASE, "2025", y)
    text = html.unescape(re.sub(r"<[^>]+>", " ", r.body))
    assert f'<link rel="canonical" href="{BASE}/ipo/year/2025">' in r.head and r.robots == "index" and len(r.title) <= 70
    assert "FinLit's IPO record has 3 issues that opened for bids in 2025: 1 mainboard and 2 SME." in text
    assert [int(x) for x in re.findall(r'href="/ipo/(\d+)"', r.body)] == [10, 15, 11] and "Alpha &lt;b&gt; Tools" in r.body
    assert re.findall(r"<h2>(\w+ 2025 \(\d+\))</h2>", r.body) == ["December 2025 (1)", "March 2025 (2)"]
    assert "SME, listed 5 Jan 2026" in text and "Mainboard, listed 10 Mar 2025" in text and "SME, withdrawn" in text
    assert re.findall(r'href="/ipo/year/(\d+)"', r.body) == ["2026", "2024"] and "The record begins" not in text
    assert "IPOs" not in r.head + text.split("What you can do on FinLit")[0]                                   # task #544: IPO, never IPOs
    own = text.split("What you can do on FinLit")[0]
    assert "%" not in own and "₹" not in own and "premium" not in own.lower() and not ADVICE.search(own.split("not a recommendation")[0])
    assert len(re.search(r'<meta name="description" content="([^"]*)"', r.head).group(1)) <= 155
    assert "bidding 17 Dec 2026 to 21 Dec 2026" in seo.render_ipo_year(BASE, "2026", y).body
    first = html.unescape(seo.render_ipo_year(BASE, "2024", y).body)
    assert "The record begins in October 2024, so earlier issues are not in it." in first and "has 1 issue that opened" in first


def test_the_largest_year_stays_one_small_page():
    rows = [ipoapi.row(made(i, f"Example Speciality Engineering and Infrastructure {i}", date(2025, i % 12 + 1, 3), date(2025, i % 12 + 1, 10)), TODAY) for i in range(1, 501)]
    r = seo.render_ipo_year(BASE, "2025", ipoyears.years_of(rows))
    assert len(set(re.findall(r'href="/ipo/(\d+)"', r.body))) == 500 and len(r.body.encode()) < 100_000


async def test_the_copy_the_ipo_pages_hold_is_read_and_worked_out_once():
    store = Store(MADE)
    app = app_of(store)
    first = await ipoyears.held(app)
    assert await ipoyears.held(app) is first and len(store.calls) == 2 and await ipoapi.crawler_record(store, 11) and len(store.calls) == 2
    app.state.ipo_years["day"] = date(2026, 12, 17)
    assert (await ipoyears.held(app)) is not first and len(store.calls) == 2                # the next day: worked out again, not read again


async def test_the_hub_never_waits_for_the_copy_and_lists_the_years_once_it_is_there():
    store = Store(MADE)
    app = app_of(store)
    assert await seo_lists.of(app, "ipo") == "" and store.calls == []                    # started, not waited for
    years = await ipoyears.held(app)                                                 # a year page asked meanwhile waits for that same build
    assert len(store.calls) == 2 and years
    text = await seo_lists.of(app, "ipo")
    assert re.findall(r'href="([^"]+)"', text) == ["/ipo/year/2026", "/ipo/year/2025", "/ipo/year/2024", "/ipo/14"] and "Dates not announced yet" in text
    assert "IPO list 2025</a> (3)" in text


async def test_no_copy_is_never_a_wrong_404():
    assert await ipoyears.held(app_of(Store(MADE, fail_bulk=True))) is None


async def test_the_addresses(tmp_path):
    (tmp_path / "index.html").write_text(INDEX)
    app = FastAPI()
    app.state.settings = SimpleNamespace(public_site_url=BASE)
    app.state.store = Store({**MADE, **ROWS})
    assert mount_frontend(app, tmp_path)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        r = await c.get("/ipo/year/2025")
        assert r.status_code == 200 and "<h1>IPO list 2025</h1>" in r.text and 'href="/ipo/11"' in r.text
        for gone in ("/ipo/year", "/ipo/year/1999", "/ipo/year/2031", "/ipo/year/20255", "/ipo/year/2025/3", "/ipo/year/abc"):
            assert (await c.get(gone)).status_code == 404, gone
        assert f"<h2>{seo_lists.YEARS_HEADING}</h2>" in (await c.get("/ipo")).text
        assert (await c.get("/ipo/11")).status_code == 200 and (await c.get("/ipo/year/2025.md")).status_code == 200
