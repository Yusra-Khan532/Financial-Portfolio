"""Task #662 (search pipeline S2): an address with a value in it is looked up before it is answered. A made-up value is a 404; a real one has its own title,
description and heading. Indexed: an ETF, an IPO, a tracked superinvestor, an F&O Academy lesson or tool, a posted article. Own head but noindex: a sector or
industry, a filed name, FinLit Prism, a company's timeline. All data here is made up."""
import json
import os
import re
import time
from datetime import date
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI

from finlit import etf, ipoapi, seo, siteproxy
from finlit import superinvestors as si
from finlit.web import mount_frontend
from test_seo import every_sitemap  # noqa: E402

BASE = "https://finlitventures.com"
ROOT = Path(__file__).resolve().parents[2]
INDEX = (ROOT / "frontend" / "index.html").read_text()
ADVICE = re.compile(r"\b(buy|sell|hold|avoid|accumulate|multibagger|top pick|best)\b", re.I)

ETF_A = {"symbol": "EXAMPLEBEES", "isin": "INF000X01012", "display_name": "Example Nifty 50 ETF", "fund_house": "Example Fund House", "category": "nifty50",
         "price": 295.96, "price_date": date(2026, 12, 11), "ret_1y": 1.03, "cagr_3y": 8.49, "cagr_5y": None, "active": True}
ETF_B = {**ETF_A, "symbol": "EXAMPLEGOLD", "isin": "INF000X01020", "display_name": "Example Gold ETF", "category": "gold", "price": 112.5, "ret_1y": 41.2, "cagr_3y": 22.0}
IPO_COLUMNS = ("ig_id url name nse bse isin board sector issue_price listing_price listing_date subscription issue_size_cr gmp gmp_pct listing_pct listed open_date "
               "close_date fetched_at issue day1_open day1_high day1_low day1_close day1_src last_px last_px_date last_px_src ca_factor tt cats listing_open "
               "listing_close last_close last_day page_symbol quote_price quote_at").split()
IPO_ROW = {**{k: None for k in IPO_COLUMNS}, "ig_id": 1913, "name": "Example Containers", "board": "mainboard", "sector": "Industrial Products", "listed": False,
           "issue_price": 819, "issue_size_cr": 306.72, "open_date": date(2026, 12, 17), "close_date": date(2026, 12, 21),
           "issue": json.dumps({"priceLow": 774, "priceHigh": 819}), "tt": json.dumps({"listing": "2026-12-24"}), "cats": "[]"}


def _clean_head(text: str) -> str:
    return text.split("</head>")[0]


# ------------------------------------------------------------------------------------------------ each kind of page, rendered from a made-up row

def test_two_etfs_have_their_own_title_description_and_heading():
    a, b = (seo.render_etf(BASE, {**r, "category_label": "Nifty 50" if r is ETF_A else "Gold"}) for r in (ETF_A, ETF_B))
    assert a.title != b.title and "Example Nifty 50 ETF (EXAMPLEBEES)" in a.title and "Example Gold ETF (EXAMPLEGOLD)" in b.title
    assert a.robots == "index" and f'<link rel="canonical" href="{BASE}/etfs/EXAMPLEBEES">' in a.head and "<h1>Example Nifty 50 ETF</h1>" in a.body
    desc = re.search(r'name="description" content="([^"]+)"', a.head).group(1)
    assert len(desc) <= 155 and "₹295.96 on 11 Dec 2026" in desc and "Nifty 50 exchange-traded fund from Example Fund House" in desc
    assert "Past returns do not describe what a fund will do next" in a.body and not ADVICE.search(desc + a.title)
    assert len(a.title) <= 65 and len(b.title) <= 65


def test_an_ipo_has_its_own_head_from_its_record():
    from finlit import ipoapi
    r = seo.render_ipo(BASE, 1913, ipoapi.row(dict(IPO_ROW), date(2026, 12, 13)))
    assert r.robots == "index" and r.title.startswith("Example Containers IPO") and len(r.title) <= 65
    desc = re.search(r'name="description" content="([^"]+)"', r.head).group(1)
    assert len(desc) <= 155 and "bidding 17 Dec 2026 to 21 Dec 2026" in desc and "price band ₹774 to ₹819" in desc
    assert "<h1>Example Containers IPO</h1>" in r.body and f'href="{BASE}/ipo/1913"' in r.head and "GMP" not in r.head + r.body
    assert not ADVICE.search(desc + r.title)


def test_kept_out_pages_have_their_own_head_but_noindex_and_never_a_score():
    for r, h1 in ((seo.render_sector(BASE, "example-industry", {"name": "Example Industry", "stocks_counted": 12}, "industry"), "Example Industry"),
                  (seo.render_superinvestor(BASE, "example-holder-ltd", "Example Holder Ltd", False, by_name=True), "Example Holder Ltd: portfolio"),
                  (seo.render_prism(BASE, "EXMPL", "Example Company Ltd"), "Example Company FinLit Prism")):
        assert r.status == 200 and r.robots == "noindex" and "noindex, nofollow" in r.head and "canonical" not in r.head and f"<h1>{h1}</h1>" in r.body
        assert not re.search(r"\b\d{1,3}(\.\d)?\s*/\s*100\b|score of", r.head + r.body, re.I), r.title    # no Prism figure leaks into a head
    assert seo.render_prism(BASE, "EXMPL", "Example Company Ltd").title == "Example Company FinLit Prism | FinLit"


def test_a_tracked_investor_is_indexed_with_their_name_and_never_a_holding():
    key = seo.tracked_keys()[0]
    name = seo.tracked_investor(key)["name"]
    r = seo.render_superinvestor(BASE, key, name, True)
    assert r.robots == "index" and name in r.title and f"<h1>{name}: portfolio</h1>" in r.body and '"ProfilePage"' in r.head
    assert len(seo.tracked_keys()) >= 20 and seo.tracked_investor("zz-made-up") is None
    # with the free list's figures for the same key (what a visitor below Gold sees), the description carries them, dated
    f = seo.render_superinvestor(BASE, "example-person", "Example Person", True, facts={"companies": 22, "valueCr": 4321.5, "asOf": "Sep 2026", "pricesAt": "2026-12-11T10:29:59+00:00"})
    desc = re.search(r'name="description" content="([^"]+)"', f.head).group(1)
    assert "named with 1% or more in 22 listed companies (filings to Sep 2026), worth ₹4,322 crore at the prices of 11 Dec 2026." in desc and len(desc) <= 155


def test_an_fno_lesson_carries_its_own_text_and_worked_example():
    r = seo.render_fno(BASE, "what-is-a-derivative")
    assert r and r.robots == "index" and r.title == "What a derivative is | F&O Academy | FinLit"
    assert "A derivative is a contract whose value comes from something else" in r.body and "<h2>Worked example:" in r.body
    assert '"LearningResource"' in r.head and 'href="/learn/fno-academy/why-derivatives-exist"' in r.body
    assert "high risk of loss" in r.body
    tool = seo.render_fno(BASE, "payoff-diagram")
    assert tool and tool.robots == "index" and tool.title.startswith("Payoff diagram") and 'href="/learn/fno-academy/reading-payoff-diagrams"' in tool.body
    assert seo.render_fno(BASE, "zz-made-up") is None
    titles = {seo.render_fno(BASE, s).title for s in seo.fno_slugs()}
    assert len(titles) == len(seo.fno_slugs()) >= 50      # every lesson and tool has a title of its own


def test_values_that_cannot_be_real_are_404_at_once_and_the_rest_are_looked_up():
    for p in ("funds/zz-made-up", "legal/zz-not-a-doc", "ipo/abc", "ipo/0", "learn/fno-academy/zz-made-up", "sectors/Not_A_Slug", "superinvestors/UPPER-case",
              "etfs/not a symbol", "blog/Bad_Slug"):
        assert seo.is_known(p) is False, p
        assert seo.render_generic(BASE, p).status == 404, p
    for p in ("etfs/ZZNOTREAL", "ipo/999999", "sectors/zz-not-a-sector", "superinvestors/zz-made-up", "superinvestors/name/zz-made-up", "timeline/ZZNOTREAL",
              "prism/ZZNOTREAL", "blog/zz-made-up"):
        assert seo.is_known(p) is None, p
        assert seo.render_generic(BASE, p).robots == "noindex", p      # never indexable without the lookup
    assert seo.is_known("learn/fno-academy/delta") is True and seo.is_known("legal/terms") is True and seo.is_known("ipo/all") is True


def test_descriptions_are_clipped_at_a_word_and_titles_fit():
    long = "word " * 60
    assert len(seo._clip(long)) <= 155 and seo._clip(long).endswith("…") and seo._clip("short.") == "short."
    assert seo._title("x" * 80 + " | FinLit", "Short | FinLit") == "Short | FinLit"


# ------------------------------------------------------------------------------------------------ the server: a made-up value of every kind is a 404

@pytest.fixture
def site(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text(INDEX)
    rel = tmp_path / "sectors-out" / "r1"
    for sub, rows in (("", [{"slug": "example-industry", "name": "Example Industry", "stocks_counted": 12}]),
                      ("by-sector/", [{"slug": "example-sector", "name": "Example Sector", "stocks_counted": 40}])):
        (rel / sub / "sectors").mkdir(parents=True, exist_ok=True)
        (rel / sub / "sectors" / "_board.json").write_text(json.dumps({"rows": rows}))
    os.symlink(rel, tmp_path / "sectors-out" / "current")
    monkeypatch.setenv("SECTOR_OUT_DIR", str(tmp_path / "sectors-out"))

    async def etf_load(app):
        return {"by": {r["symbol"]: r for r in (ETF_A, ETF_B)}, "rows": [ETF_A, ETF_B]}
    monkeypatch.setattr(etf, "_load", etf_load)
    monkeypatch.setattr(si, "_mem", (time.time(), {"investors": {"example-holder-ltd": {"name": "Example Holder Ltd"}}, "trackedNames": {}}))

    class Reply:
        def __init__(self, code, body=None):
            self.status_code, self.body = code, body

        def json(self):
            return self.body

    class Site:
        async def get(self, path, timeout=None):
            assert path == "/api/content"       # the fixed list: a visitor's address never becomes part of the request
            return Reply(200, [{"slug": "example-post", "title": "An example post from the content screen", "excerpt": "<p>A made-up excerpt.</p>"}])
    monkeypatch.setattr(siteproxy, "_client", lambda app, url: Site())

    class Conn:
        async def fetchrow(self, q, *a):
            if "ipo_gmp" in q:
                return dict(IPO_ROW) if a[0] == 1913 else None
            if "FROM companies" in q:
                return {"name": "Example Company Ltd", "sector": "Industrials", "has_consolidated": True} if a[0] == "EXMPL" else None
            return None

        async def fetch(self, q, *a):
            if q is ipoapi.ROWS_SQL:            # task #757: every IPO's record at once, for the crawler pages
                return [dict(IPO_ROW)]
            if q is ipoapi.MORE_ALL_SQL:
                return [{"ig_id": 1913, "people": None, "objects": None, "company": None, "documents": None}]
            if "ipo_gmp" in q:
                return [{"ig_id": 1913, "day": date(2026, 11, 24)}]
            if "seo_facts" in q:                      # the sitemap's company days (task #664 part 2)
                return [{"symbol": "EXMPL", "changed": None, "results": None}]
            if "FROM companies" in q:
                return [{"symbol": "EXMPL", "name": "Example Company Ltd", "sector": "Industrials"}]
            return []

    class Acq:
        async def __aenter__(self):
            return Conn()

        async def __aexit__(self, *a):
            return False

    class Pool:
        def acquire(self):
            return Acq()

    class Redis:
        async def get(self, k):
            return None

        async def set(self, *a, **k):
            return True

    class S:
        public_site_url = BASE
        site_api_url = "http://site.test"

    app = FastAPI()
    app.state.settings, app.state.store = S(), type("St", (), {"pool": Pool(), "redis": Redis()})()
    assert mount_frontend(app, tmp_path)
    seo._cache.clear()
    ipoapi._records.update(t=0.0, rows=None, more=None, task=None, lock=None)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def test_a_made_up_value_of_every_kind_of_address_is_a_404(site):
    """The guard for stage S2: every address with a value in it (PARAM_PREFIXES) that is not a member page answers 404 to a made-up value."""
    tried = []
    for prefix in seo.PARAM_PREFIXES:
        path = f"{prefix}/{'999999' if prefix == 'ipo' else 'zz-made-up'}"
        if seo.is_private(path):
            continue
        r = await site.get("/" + path)
        assert r.status_code == 404, (path, r.status_code)
        assert r.headers["x-robots-tag"].startswith("noindex")
        tried.append(prefix)
    assert {"etfs", "ipo", "sectors", "superinvestors", "superinvestors/name", "timeline", "prism", "blog", "funds", "legal", "learn/fno-academy"} <= set(tried)


async def test_each_real_value_has_its_own_head(site):
    pages = {"/etfs/EXAMPLEBEES": ("Example Nifty 50 ETF (EXAMPLEBEES)", True), "/etfs/EXAMPLEGOLD": ("Example Gold ETF (EXAMPLEGOLD)", True),
             "/ipo/1913": ("Example Containers IPO", True), "/learn/fno-academy/delta": ("Delta", True),
             f"/superinvestors/{seo.tracked_keys()[0]}": (seo.tracked_investor(seo.tracked_keys()[0])["name"], True),
             "/blog/example-post": ("An example post from the content screen", True),
             "/sectors/example-industry": ("Example Industry: NSE industry", False), "/sectors/example-sector": ("Example Sector: NSE sector", False),
             "/superinvestors/example-holder-ltd": ("Example Holder Ltd: Portfolio", False), "/superinvestors/name/example-holder-ltd": ("Example Holder Ltd: Portfolio", False),
             "/prism/EXMPL": ("Example Company FinLit Prism", False)}
    titles = set()
    for path, (words, indexed) in pages.items():
        r = await site.get(path)
        head = _clean_head(r.text)
        title = re.search(r"<title>(.*?)</title>", head).group(1)
        assert r.status_code == 200 and words.replace("&", "&amp;") in title, (path, title)
        assert ("noindex" not in head) is indexed and (f'rel="canonical" href="{BASE}{path}"' in head) is indexed, path
        if indexed:     # a filed name's two addresses are one page (both noindex): only indexed pages must differ
            assert title not in titles, path
            titles.add(title)


async def test_a_company_news_sentiments_address_opens_news_and_filings_for_that_company(site):
    """Task #752: News sentiments is part of News & filings: /timeline/<SYMBOL> of a real company opens /news for it over 90 days (a 301, a query
    string kept after it), /timeline opens /news, and a made-up symbol is still a 404."""
    r = await site.get("/timeline/exmpl", follow_redirects=False)
    assert r.status_code == 301 and r.headers["location"] == "/news?co=EXMPL&range=90"
    r = await site.get("/timeline/EXMPL?utm_source=x", follow_redirects=False)
    assert r.status_code == 301 and r.headers["location"] == "/news?co=EXMPL&range=90&utm_source=x"
    r = await site.get("/timeline", follow_redirects=False)
    assert r.status_code == 301 and r.headers["location"] == "/news"
    assert (await site.get("/timeline/ZZNOTREAL")).status_code == 404


async def test_an_etf_isin_moves_to_its_symbol_and_a_lower_case_symbol_moves_to_the_upper_case_page(site):
    r = await site.get("/etfs/INF000X01012", follow_redirects=False)
    assert r.status_code == 301 and r.headers["location"] == "/etfs/EXAMPLEBEES"
    low = await site.get("/etfs/examplebees", follow_redirects=False)              # task #917: one 301 to the page, no longer a second copy of it
    assert low.status_code == 301 and low.headers["location"] == "/etfs/EXAMPLEBEES"
    low = await site.get("/etfs/EXAMPLEBEES")
    assert low.status_code == 200 and f'rel="canonical" href="{BASE}/etfs/EXAMPLEBEES"' in low.text
    assert (await site.get("/etfs/INF000X09999")).status_code == 404


async def test_without_the_filings_at_hand_an_unknown_investor_gets_the_plain_app_not_a_wrong_404(site, monkeypatch):
    monkeypatch.setattr(si, "_mem", (0.0, None))
    async def no_copy(app):
        return None
    monkeypatch.setattr(si, "_cached", no_copy)   # no copy in Redis either
    r = await site.get("/superinvestors/some-filed-name")
    assert r.status_code == 200 and 'id="root"' in r.text
    tracked = await site.get(f"/superinvestors/{seo.tracked_keys()[0]}")      # a tracked investor needs no filings: the editors' list names them
    assert tracked.status_code == 200 and "noindex" not in _clean_head(tracked.text)


async def test_the_sitemap_lists_the_indexed_kinds_and_none_of_the_kept_out_ones(site):
    xml = (await every_sitemap(site))
    locs = set(re.findall(r"<loc>(.*?)</loc>", xml))
    for p in ("/etfs/EXAMPLEBEES", "/etfs/EXAMPLEGOLD", "/ipo/1913", "/learn/fno-academy/delta", "/learn/fno-academy/payoff-diagram", f"/superinvestors/{seo.tracked_keys()[0]}"):
        assert BASE + p in locs, p
    # the kept-out kinds are the site's own /sectors/, /prism/, /timeline/ and /superinvestors/name/ addresses, matched from the site's root: a
    # FinLit Learn document (/learn/sectors/..., task #640) is indexed and listed, and once a test has loaded Learn (test_research_804 does)
    # an unanchored "/sectors/" misread those as kept-out pages
    assert not [x for x in locs if re.match(re.escape(BASE) + r"/(sectors|prism|timeline|superinvestors/name)/", x)]
    assert f"<loc>{BASE}/ipo/1913</loc><lastmod>2026-11-24</lastmod>" in xml and f"<loc>{BASE}/etfs/EXAMPLEBEES</loc><lastmod>2026-12-11</lastmod>" in xml
    assert len(locs) == xml.count("<loc>")      # each address once


async def test_when_the_site_backend_fails_a_posted_article_gets_the_plain_app_not_a_wrong_404(site, monkeypatch):
    class Down:
        async def get(self, path, timeout=None):
            class R:
                status_code = 502

                def json(self):
                    return None
            return R()
    monkeypatch.setattr(siteproxy, "_client", lambda app, url: Down())
    seo._cache.clear()
    r = await site.get("/blog/example-post")
    assert r.status_code == 200 and 'id="root"' in r.text


async def test_a_process_that_has_not_built_the_list_reads_the_stored_copy_so_a_made_up_investor_is_a_404(site, monkeypatch):
    """Follow-up of 13 Dec 2026: live, a process that had not opened Superinvestors since its start answered /superinvestors/zz-nobody with 200 (the
    plain app). The copy in Redis is read instead (once, then kept); a build is never started for a crawler."""
    monkeypatch.setattr(si, "_mem", (0.0, None))
    stored = {"investors": {"example-holder-ltd": {"name": "Example Holder Ltd"}}, "trackedNames": {}, "builtAt": "2026-12-13T00:00:00Z"}
    reads = []
    async def copy(app):
        reads.append(1)
        return stored
    async def never(app):
        raise AssertionError("a crawler page must not start a build")
    monkeypatch.setattr(si, "_cached", copy)
    monkeypatch.setattr(si, "_load", never)
    assert (await site.get("/superinvestors/zz-made-up")).status_code == 404
    assert (await site.get("/superinvestors/name/zz-made-up")).status_code == 404
    real = await site.get("/superinvestors/example-holder-ltd")
    assert real.status_code == 200 and "Example Holder Ltd" in real.text
    assert reads == [1]                                     # read once, then this process holds it
    assert si._mem[1] is stored
