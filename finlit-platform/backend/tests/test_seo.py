"""Search readiness (seo.py and web.py): every address gets its own head and content, unknown addresses a real 404, private pages noindex, one sitemap from the database."""
import json
import re
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI

from finlit import seo
from finlit.web import mount_frontend

BASE = "https://finlitventures.com"
ROOT = Path(__file__).resolve().parents[2]
APP_TSX = (ROOT / "frontend" / "src" / "App.tsx").read_text()
INDEX = (ROOT / "frontend" / "index.html").read_text()


def test_every_public_page_has_a_distinct_title_and_description_of_a_good_length():
    titles, descs = {}, {}
    for p, pg in seo.PUBLIC.items():
        assert 30 <= len(pg.title) <= 70, (p, len(pg.title))
        assert 90 <= len(pg.description) <= 165, (p, len(pg.description))
        if p != "pricing":                                           # the same page as /plans
            assert pg.title not in titles and pg.description not in descs, p
            titles[pg.title], descs[pg.description] = p, p
        text = (pg.title + " " + pg.description + " " + pg.intro).lower()
        assert not re.search(r"\b(buy|sell|hold|avoid|accumulate|multibagger|top pick)\b", text), p
        assert pg.title.rstrip().endswith(("FinLit", "FinLit Ventures")) or "FinLit" in pg.title, p


def test_every_route_in_the_app_is_classified_so_none_is_a_soft_404_by_accident():
    paths = re.findall(r'<Route path="([^"]+)"', APP_TSX)
    assert len(paths) > 60
    # task #662 (search S2): a value must look like one, so these routes are tried with a value of the right shape (a fund and an IPO are numbers;
    # a lesson and a legal document are fixed lists)
    sample = {"funds/:id": "funds/119551", "funds/:id/similar": "funds/119551/similar", "funds/house/:slug": "funds/house/icici-prudential", "ipo/:id": "ipo/1913", "ipo/year/:year": "ipo/year/2025", "learn/fno-academy/:slug": "learn/fno-academy/delta",
              "legal/:doc": "legal/terms", "research/data/:slug": "research/data/debt-free-listed-companies-india-december-2026", "learn/paths/:slug": "learn/paths/financial-ratios"}   # task #787: a real story; #786: the learning paths are a fixed list
    for raw in paths:
        if raw == "*":
            continue
        p = raw.replace("/*", "")
        concrete = sample.get(p) or re.sub(r":[a-z]+", "x", p)
        assert seo.is_known(concrete) is not False, f"route {raw} is not known to seo.py: add it to PUBLIC, PRIVATE or PARAM_PREFIXES"


def test_the_fno_academy_is_public_and_its_lessons_are_known_addresses():
    """Learn > F&O Academy (27 Nov 2026): the hub is a public page with its own head; each lesson and tool is one address under it."""
    assert "learn/fno-academy" in seo.PUBLIC and not seo.is_private("learn/fno-academy")
    assert seo.is_known("learn/fno-academy/delta") is True and seo.is_known("learn/fno-academy/a/b") is False
    page = seo.PUBLIC["learn/fno-academy"]
    assert "not investment advice" in page.intro and "high risk of loss" in page.intro


def test_unknown_addresses_are_not_known_and_params_need_a_real_parent():
    for bad in ("this-page-does-not-exist", "stocks", "stocks/a/b", "funds/x/y/z", "docs", "wp-admin"):
        assert seo.is_known(bad) is False, bad
    assert seo.is_known("stocks/TCS") is None and seo.is_known("glossary/roe") is None and seo.is_known("funds/123456") is None
    # task #662 (search S2): a fund is a number, so a name is not one; a sector is looked up like a company (it was True for any value: a soft 404)
    assert seo.is_known("funds/some-name") is False and seo.is_known("sectors/it") is None and seo.is_known("sectors/Not A Slug") is False


def test_the_head_has_one_of_each_tag_and_valid_json_ld():
    r = seo.render_static(BASE, "screener")
    page = seo.inject(INDEX, r)
    assert page.count("<title>") == 1 and page.count('name="description"') == 1 and page.count('rel="canonical"') == 1
    assert page.count('property="og:title"') == 1 and page.count('name="twitter:card"') == 1 and page.count('property="og:image"') == 1
    assert f'<link rel="canonical" href="{BASE}/screener">' in page and "max-image-preview:large" in page
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)
    assert blocks and all(json.loads(b)["@context"] == "https://schema.org" for b in blocks)
    crumb = json.loads(blocks[0])
    assert crumb["@type"] == "BreadcrumbList" and [i["position"] for i in crumb["itemListElement"]] == [1, 2]
    home = seo.inject(INDEX, seo.render_static(BASE, ""))
    kinds = [json.loads(b)["@type"] for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', home, re.S)]
    assert kinds == ["Organization", "WebSite"]
    assert "<h1>Every listed Indian stock, scored and explained</h1>" in home


def test_company_and_term_pages_use_only_facts_we_hold():
    r = seo.render_company(BASE, "tcs", "Tata Consultancy Services Ltd", "Information Technology")
    assert "Tata Consultancy Services" in r.title and "Share Price" in r.title and len(r.title) <= 70 and r.status == 200      # search growth, Phase 1: how people search
    text = (r.head + r.body).lower()
    for word in ("aggregaterating", "\"review\"", "ratingvalue", " buy ", " sell ", "target price"):
        assert word not in text, word                             # no plan-gated score, no invented rating or review, no advice
    t = seo.render_term(BASE, "52-week-high-and-low")
    assert t and "DefinedTerm" in t.head and "canonical" in t.head and seo.render_term(BASE, "no-such-term") is None


def test_private_pages_are_noindex_and_have_no_canonical_or_social_tags():
    r = seo.render_private(BASE, "account/profile")
    assert "noindex, nofollow" in r.head and "canonical" not in r.head and "og:title" not in r.head and r.robots == "noindex"
    for p in ("dashboard", "console", "admin/login", "login", "holdings", "watchlist", "premium/report/TCS"):
        assert seo.is_private(p), p
    assert not seo.is_private("screener") and not seo.is_private("stocks/TCS")


async def every_sitemap(client) -> str:
    """The sitemap index and every part it lists, as one text (task #664 part 3: /sitemap.xml is an index of one sitemap per page type)."""
    from html import unescape
    from urllib.parse import urlsplit
    idx = await client.get("/sitemap.xml")
    parts = [urlsplit(unescape(u)).path for u in re.findall(r"<loc>([^<]+)</loc>", idx.text)]
    out = [idx.text]
    for p in parts:
        out.append((await client.get(p)).text)
    return "".join(out)


def test_the_sitemap_lists_each_canonical_page_once_and_dates_it_by_its_own_change():
    from datetime import date
    xml = seo.sitemap_xml(BASE, [("TCS", date(2026, 11, 9)), ("BAD SYMBOL!", None), ("TCS", None)], date(2026, 11, 10))
    locs = re.findall(r"<loc>(.*?)</loc>", xml)
    assert len(locs) == len(set(locs)) and f"{BASE}/stocks/TCS" in locs and f"{BASE}/pricing" not in locs and f"{BASE}/plans" in locs
    assert all("BAD" not in x for x in locs) and any("/glossary/" in x for x in locs)
    assert f"<loc>{BASE}/stocks/TCS</loc><lastmod>2026-11-09</lastmod>" in xml and "2026-11-10" not in re.findall(r"<lastmod>(.*?)</lastmod>", xml)   # task #664: no page is dated today for want of a day
    assert f"{BASE}/account" not in locs and f"{BASE}/dashboard" not in locs


@pytest.fixture
def site(tmp_path):
    (tmp_path / "index.html").write_text(INDEX)
    app = FastAPI()

    class Conn:
        async def fetchrow(self, q, sym):
            if "mf_schemes" in q:
                import datetime as _d
                return {"name": "Example Banking and PSU Debt Fund", "amc": "Example Mutual Fund", "category": "Income/Debt Oriented Schemes - Banking and PSU Debt Fund", "plan": "Direct",
                        "option_class": "Growth", "nav": 107.4135, "nav_date": _d.date(2026, 11, 9), "active": sym == 119551, "r1y": 7.5, "r3y": None, "r5y": None,
                        "etf": "NIFTYBEES" if sym == 140084 and "etf_funds" in q else None}   # task #542 (item 14): scheme 140084 is an ETF
            return {"name": "Tata Consultancy Services Ltd", "sector": "Information Technology"} if sym == "TCS" else None

        async def fetch(self, q, *a):
            if "mf_schemes" in q:
                return [{"code": 119551, "day": None}] + ([{"code": 140084, "day": None}] if "etf_funds" not in q else [])   # task #542: an ETF's scheme code is left out of the sitemap
            return [{"symbol": "TCS", "name": "Tata Consultancy Services Ltd", "sector": "Information Technology", "changed": None, "results": None},
                    {"symbol": "3MINDIA", "name": "3M India Ltd", "sector": None, "changed": None, "results": None}]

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

    app.state.settings, app.state.store = S(), type("St", (), {"pool": Pool(), "redis": Redis()})()
    assert mount_frontend(app, tmp_path)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def test_the_server_answers_each_kind_of_address_correctly(site):
    seo._cache.clear()
    home = await site.get("/")
    assert home.status_code == 200 and "<h1>Every listed Indian stock" in home.text and home.headers.get("x-robots-tag") is None
    tcs = await site.get("/stocks/TCS")
    assert tcs.status_code == 200 and "Tata Consultancy Services Ltd (TCS)" in tcs.text and f'{BASE}/stocks/TCS' in tcs.text
    gone = await site.get("/stocks/NOSUCHCO")
    assert gone.status_code == 404 and "noindex" in gone.text and gone.headers["x-robots-tag"].startswith("noindex")
    assert (await site.get("/this-page-does-not-exist")).status_code == 404
    assert (await site.get("/glossary/52-week-high-and-low")).status_code == 200 and (await site.get("/glossary/not-a-term")).status_code == 404
    acct = await site.get("/account/profile")
    assert acct.status_code == 200 and acct.headers["x-robots-tag"].startswith("noindex") and 'content="noindex, nofollow"' in acct.text
    assert "default-src 'self'" in tcs.headers["content-security-policy"] and tcs.headers["cache-control"] == "public, max-age=0, s-maxage=300, must-revalidate"   # task #673


async def test_the_sitemap_and_api_404(site):
    s = await site.get("/sitemap.xml")
    assert s.status_code == 200 and s.headers["content-type"].startswith("application/xml") and "<sitemapindex" in s.text
    part = await site.get("/sitemaps/stocks.xml")
    assert part.status_code == 200 and part.headers["content-type"].startswith("application/xml") and f"{BASE}/stocks/TCS" in part.text
    assert (await site.get("/sitemaps/nothing.xml")).status_code == 404
    r = await site.get("/api/nothing")
    assert r.status_code == 404 and r.json() == {"status": "not_found"}


async def test_a_lookup_failure_serves_the_plain_app_instead_of_an_error(site):
    site._transport.app.state.store = None
    seo._cache.clear()
    r = await site.get("/stocks/TCS")
    assert r.status_code == 200 and 'id="root"' in r.text


async def test_head_requests_are_answered_like_get(site):
    """Audit tools probe with HEAD; a 405 there is scored as a broken server."""
    seo._cache.clear()
    for path in ("/", "/robots.txt", "/sitemap.xml", "/glossary"):
        assert (await site.head(path)).status_code in (200, 404), path


def test_static_pages_carry_real_text_and_many_links_without_scripts():
    """Audit tools that do not run scripts judge the page by this block: enough words, section headings and internal links."""
    import re
    for path in ("", "screener", "sip-calculator", "xirr-calculator", "sharpe-ratio-calculator", "sortino-ratio-calculator"):   # task #474: the two ratio calculators too
        body = seo.render_static(BASE, path).body
        words = len(re.sub(r"<[^>]+>", " ", body).split())
        assert words >= 450 and body.count("<h2") >= 3 and body.count("<a ") >= 30, (path, words)
        hrefs = re.findall(r'href="(/[^"]*)"', body)
        assert all(h == "/" or seo.is_known(h.strip("/")) is not False for h in hrefs), [h for h in hrefs if seo.is_known(h.strip("/")) is False]


async def test_the_company_directory_lists_every_company_under_its_letter(site):
    seo._cache.clear()
    idx = await site.get("/companies")
    assert idx.status_code == 200 and '<a href="/companies/t">T (1)</a>' in idx.text and '/companies/0-9' in idx.text and "<h1>Listed Indian companies, A to Z</h1>" in idx.text
    t = await site.get("/companies/t")
    assert t.status_code == 200 and '<a href="/stocks/TCS">Tata Consultancy Services Ltd (TCS)</a>' in t.text and "Information Technology" in t.text
    assert f'<link rel="canonical" href="{BASE}/companies/t">' in t.text and "noindex" not in t.text.split("</head>")[0]
    assert "3M India Ltd" in (await site.get("/companies/0-9")).text
    empty = await site.get("/companies/q")
    assert empty.status_code == 200 and empty.headers.get("x-robots-tag") == "noindex, nofollow"      # a letter with no company: not offered to search engines
    assert (await site.get("/companies/zz")).status_code == 404
    assert (await site.get("/companies/t/x")).status_code == 404
    sm = (await every_sitemap(site))
    assert f"{BASE}/companies</loc>" in sm and f"{BASE}/companies/t</loc>" in sm and f"{BASE}/companies/q</loc>" not in sm


def test_every_link_text_and_address_is_used_once_and_the_heading_words_are_in_the_text():
    """Audit tools flag repeated link texts and a heading whose words the text never says."""
    import re
    for path in ("", "screener", "dcf-calculator", "companies"):
        body = seo.render_static(BASE, path).body
        links = re.findall(r'<a href="([^"]+)"[^>]*>(.*?)</a>', body)
        texts = [t.lower() for _, t in links]
        assert len(texts) == len(set(texts)), (path, [t for t in texts if texts.count(t) > 1])
        assert len({h for h, _ in links}) == len(links), path
        h1 = re.search(r"<h1>(.*?)</h1>", body).group(1)
        text = re.sub(r"<[^>]+>", " ", body.replace(f"<h1>{h1}</h1>", "")).lower()
        assert all(w.lower() in text for w in re.findall(r"[A-Za-z]{4,}", h1)), path
        assert body.count('rel="noopener"') >= 5          # official sources and share links


async def test_a_fund_page_has_its_own_head_and_facts_and_only_active_funds_are_offered(site):
    seo._cache.clear()
    r = await site.get("/funds/119551")
    assert r.status_code == 200 and "Example Banking and PSU Debt Fund NAV, Returns and Details | FinLit" in r.text and "Latest NAV Rs 107.4135 on 9 Nov 2026." in r.text and "on 2026-11-09" not in r.text
    assert f'<link rel="canonical" href="{BASE}/funds/119551">' in r.text and "1 year 7.50%" in r.text and '"@type": "InvestmentFund"' in r.text
    seo._cache.clear()
    gone = await site.get("/funds/42")                       # the stand-in database answers every code; an inactive scheme is kept out of search engines
    assert gone.status_code == 200 and gone.headers.get("x-robots-tag") == "noindex, nofollow"
    assert f"{BASE}/funds/119551</loc>" in (await every_sitemap(site))


async def test_an_etfs_fund_address_moves_for_good_to_its_one_etf_page(site):
    """Task #542, item 14: an ETF opened at /funds/<code> and at /etfs/<symbol> with two layouts. Its AMFI scheme address now answers a 301 to /etfs/<symbol>,
    the query string kept, and only the ETF page is offered in the sitemap. Before the fix /funds/140084 answered 200 with the fund layout."""
    seo._cache.clear()
    r = await site.get("/funds/140084?range=3Y", follow_redirects=False)
    assert r.status_code == 301 and r.headers["location"] == "/etfs/NIFTYBEES?range=3Y"
    seo._cache.clear()
    assert (await site.get("/funds/140084", follow_redirects=False)).headers["location"] == "/etfs/NIFTYBEES"
    assert (await site.get("/funds/119551", follow_redirects=False)).status_code == 200      # a mutual fund keeps its page
    assert f"{BASE}/funds/140084</loc>" not in (await every_sitemap(site))
    assert seo.render_fund(BASE, 1, {"etf": "A&B"}).location == "/etfs/A%26B"


def test_the_organization_names_its_founder_and_linkedin_and_never_a_made_up_phone():
    org = seo.organization(BASE)[0]
    # task #549: the footer's Follow on LinkedIn and Follow on Instagram (frontend/src/content/site.ts COMPANY) are FinLit's profiles, so sameAs names them.
    # Task #690 (13 Dec 2026): sameAs also names the confirmed profiles that have no Follow button (X, YouTube, Crunchbase); it is seo.PROFILES, tested in test_seo_identity.py
    assert org["sameAs"][:2] == ["https://www.linkedin.com/company/finlitventures/", "https://www.instagram.com/finlit.ventures/"] and org["founder"][0]["name"] == "Nishant Jain"
    site = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "content" / "site.ts").read_text(encoding="utf-8")
    company = site.split("export const COMPANY = {", 1)[1].split("};", 1)[0]                  # FinLit's own block, not the team's personal links
    footer = re.findall(r'(?:linkedin|instagram|x|twitter|youtube|facebook): "(https://[^"]+)"', company)
    assert footer and all(u in org["sameAs"] for u in footer)                            # the footer never links a profile sameAs leaves out
    assert "telephone" not in json.dumps(org) and "0000000" not in json.dumps(org)


def test_the_company_timeline_is_part_of_news_and_filings():
    """Task #470 made /timeline (News sentiments) and /timeline/<SYMBOL>; task #752 merged them into News & filings. /timeline moves to /news for good
    (a 301, out of the sitemap); a company's address is looked up first (web.py), then moves to /news for that company, a made-up one is a 404."""
    assert seo.redirect_for("timeline") == "/news" and "timeline" not in seo.PUBLIC
    assert seo.is_known("timeline/RELIANCE") is None and seo.is_known("timeline/RELIANCE/extra") is False
    r = seo.timeline_moved("m&m")
    assert r.status == 301 and r.location == "/news?co=M%26M&range=90"
    assert 'path="timeline"' in APP_TSX and 'path="timeline/:symbol"' in APP_TSX and "TimelineRedirect" in APP_TSX


def test_a_long_fund_name_is_cut_at_a_whole_word_in_the_title():
    import datetime
    row = {"name": "Aditya Birla Sun Life Banking & PSU Debt Fund", "amc": "A", "category": "Debt - Banking", "plan": "Direct", "option_class": "Growth", "nav": 1.0, "nav_date": datetime.date(2026, 11, 9), "active": True}
    t = seo.render_fund(BASE, 1, row).title
    assert len(t) <= 70 and "Banking & PSU Debt Fund NAV and Returns" in t   # 26 Dec 2026: the whole name, the words after it give way


def test_task_474_the_sharpe_and_sortino_calculators_are_public_indexed_pages_in_the_sitemap():
    """Task #474: /sharpe-ratio-calculator and /sortino-ratio-calculator are real addresses (not a 404 to crawlers), each with its own head, and both in the sitemap."""
    from datetime import date as _d
    sitemap = seo.sitemap_xml(BASE, [], _d(2026, 11, 28))
    for path, title, h1 in (("sharpe-ratio-calculator", "Sharpe Ratio Calculator: Return per Unit of Risk | FinLit", "Sharpe ratio calculator"),
                            ("sortino-ratio-calculator", "Sortino Ratio Calculator: Return per Unit of Downside | FinLit", "Sortino ratio calculator")):
        assert seo.is_known(path) is True and not seo.is_private(path)
        r = seo.render_static(BASE, path)
        assert r.status == 200 and f"<title>{title}</title>" in r.head and "noindex" not in r.head and f'<link rel="canonical" href="{BASE}/{path}"' in r.head
        assert f"<h1>{h1}</h1>" in r.body
        assert f"<loc>{BASE}/{path}</loc>" in sitemap


async def test_task_474_the_server_answers_200_for_both_calculators(site):
    """The React routes exist; without the PUBLIC entries the server would answer 404 to the same addresses."""
    for path in ("/sharpe-ratio-calculator", "/sortino-ratio-calculator"):
        assert (await site.get(path)).status_code == 200, path


async def test_the_retired_addresses_answer_301_with_the_query_dropped(site):
    """Task #283: FinLit IQ is retired. The Basic stock screener opens the Advanced one, the IQ's glossary entry FinLit Prism's, its five pillars and rating words the glossary."""
    for path, to in (("/score-screener", "/advanced-score-screener"), ("/score-screener?qmin=78&sort=overall&dir=desc", "/advanced-score-screener"),
                     ("/score-screener/", "/advanced-score-screener"), ("/glossary/finlit-iq", "/glossary/finlit-prism"), ("/glossary/finlit-score", "/glossary/finlit-prism"),
                     ("/glossary/pillars-quality-growth-profitability-balance-sheet-technical", "/glossary"), ("/glossary/score-bands-strong-healthy-mixed-watch", "/glossary")):
        for r in (await site.get(path), await site.head(path)):
            assert r.status_code == 301 and r.headers["location"] == to, path
    assert (await site.get("/advanced-score-screener")).status_code == 200


def test_task_439_the_xirr_calculator_is_a_public_indexed_page_in_the_sitemap():
    """Task #439: /xirr-calculator is a real address (not a 404 to crawlers), with its own head and listed in the sitemap beside the SIP calculator."""
    assert seo.is_known("xirr-calculator") is True and not seo.is_private("xirr-calculator")
    r = seo.render_static(BASE, "xirr-calculator")
    assert r.status == 200 and "<title>XIRR Calculator: SIP and Mutual Fund Returns by Date | FinLit</title>" in r.head and "noindex" not in r.head
    assert "<h1>XIRR calculator</h1>" in r.body
    from datetime import date as _d
    assert f"<loc>{BASE}/xirr-calculator</loc>" in seo.sitemap_xml(BASE, [], _d(2026, 11, 28))
