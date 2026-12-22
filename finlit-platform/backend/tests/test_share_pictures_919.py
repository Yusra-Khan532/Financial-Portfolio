"""Task #919: each company, fund, glossary term and Learn doc names a share picture of its own (finlit/share_pictures.py, /share/<page>.png in web.py):
1200 x 630, only facts already on the page, each figure with its period, no share price, NAV or return; and the site's general picture whenever drawing
is busy or fails. Every company and fund here is made up."""
import asyncio
import re
import struct
import threading
import zlib
from pathlib import Path
from urllib.robotparser import RobotFileParser

import pytest

from finlit import seo, share_pictures as sp, web
from finlit.normalize.glossary import TERMS
from test_seo import BASE, site  # noqa: F401  (the test site: a made-up TCS row, a made-up debt fund)
from test_seo_company import page as company_page, sections
from test_seo_fund_665 import ADVICE, BARE, FULL, IDCW, NEW

PUBLIC = Path(__file__).resolve().parents[2] / "frontend" / "public"
GENERAL = (PUBLIC / seo.OG_IMAGE.lstrip("/")).read_bytes()
DOC = {"to": "/learn/sectors/a-doc", "title": "Made-up sector", "eb": "Sector · Quick view", "sub": "What this made-up sector sells, and to whom.", "sections": []}
PAGES = {"company": lambda: company_page(), "fund": lambda: seo.render_fund(BASE, 900001, FULL), "term": lambda: seo.render_term(BASE, "loan-spread"),
         "learn": lambda: seo.render_learn_doc(BASE, DOC)}


def pixels(png: bytes) -> list:
    """The picture's rows of colour numbers, read back from the file with nothing but zlib: every checksum, the size and the length are right."""
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    at, parts = 8, {}
    while at < len(png):
        n, kind = struct.unpack(">I4s", png[at:at + 8])
        body = png[at + 8:at + 8 + n]
        assert struct.unpack(">I", png[at + 8 + n:at + 12 + n])[0] == zlib.crc32(kind + body), kind
        parts[kind] = body
        at += 12 + n
    assert struct.unpack(">IIBBBBB", parts[b"IHDR"]) == (1200, 630, 8, 3, 0, 0, 0) and b"IEND" in parts
    raw = zlib.decompress(parts[b"IDAT"])
    assert len(raw) == 1201 * 630 and max(raw) < len(parts[b"PLTE"]) // 3 <= 256
    return [raw[y * 1201 + 1:(y + 1) * 1201] for y in range(630)]


def named(head: str) -> str:
    og = re.findall(r'<meta property="og:image" content="([^"]+)">', head)
    tw = re.findall(r'<meta name="twitter:image" content="([^"]+)">', head)
    assert len(og) == 1 and og == tw
    return og[0].replace("&amp;", "&")


@pytest.mark.parametrize("kind", sorted(PAGES))
def test_the_page_names_a_picture_of_its_own_and_it_is_1200_by_630(kind):
    r = PAGES[kind]()
    url = named(r.head)
    assert re.fullmatch(re.escape(f"{BASE}/share/{r.card.path}.png?v=") + "[0-9a-f]{10}", url)
    assert f'<link rel="canonical" href="{BASE}/{r.card.path}">' in r.head
    assert f'<meta property="og:image:alt" content="{r.title}">' in r.head or "&" in r.title
    assert '<meta property="og:image:width" content="1200">' in r.head and '<meta property="og:image:height" content="630">' in r.head
    png = sp.draw(r.card)
    pixels(png)
    assert len(png) < 60_000
    robots = RobotFileParser()
    robots.parse((PUBLIC / "robots.txt").read_text().splitlines())
    assert robots.can_fetch("Googlebot-Image", url) and robots.can_fetch("Twitterbot", url)


def test_every_figure_is_on_the_page_and_has_its_period():
    c, f = PAGES["company"](), PAGES["fund"]()
    assert c.card.facts == (("Revenue", "₹1,200 crore", "quarter to Sep 2026"), ("Net profit", "₹80 crore", "quarter to Sep 2026"),
                            ("Promoters' holding", "54.50%", "Sep 2026"))
    assert "consolidated figures" in c.card.line and "NSE: EXIND" in c.card.line
    assert f.card.facts == (("Fund size, all plans", "₹32,144 crore", "average, quarter to 30 Sep 2026"), ("Expense ratio", "0.61% a year", "as of 5 Nov 2026"))
    for r in (c, f):
        text = re.sub(r"<[^>]+>", " ", r.head + r.body)
        for _, value, period in r.card.facts:
            assert re.search(r"\d{4}$", period)
            assert re.search(r"[\d,.]+\d", value).group(0).removesuffix("0").rstrip(".") in text, value
            assert re.search(r"[A-Z][a-z]{2} \d{4}$", period).group(0) in text, period
    assert PAGES["term"]().card.facts == PAGES["learn"]().card.facts == ()


def test_no_price_nav_return_or_advice_is_on_a_picture():
    cards = [company_page(bank=True).card, company_page().card] + [seo.render_fund(BASE, 9, row).card for row in (FULL, NEW, IDCW, BARE)]
    for card in cards:
        said = " | ".join([card.kicker, card.line, *(x for f in card.facts for x in f)])
        assert not ADVICE.search(said), said
        assert not re.search(r"\b(price|nav|return|cagr|p/e|score|rating)\b", said, re.I), said
        for stale in ("1,234", "118.43", "107.41", "9.16", "11.56"):
            assert stale not in said
    assert "not advice" in sp.NOTE


def test_a_month_end_size_a_yearly_company_and_missing_figures():
    assert seo.render_fund(BASE, 9, {**FULL, "aum_kind": "m"}).card.facts[0][2] == "end of Sep 2026"
    assert seo.render_fund(BASE, 9, BARE).card.facts == ()
    s = sections()
    del s["financials"]["quarterly"]
    r = seo.render_company(BASE, "EXIND", "Example Industries Ltd", "Industrials", seo.company_facts(s), None)
    assert r.card.facts[:2] == (("Revenue", "₹4,600 crore", "FY26"), ("Net profit", "₹410 crore", "FY26"))
    bare = seo.render_company(BASE, "M&MX", "Example Financial Services Ltd", None)
    assert bare.card.facts == () and "figures" not in bare.card.line and f"{BASE}/share/stocks/M%26MX.png?v=" in named(bare.head)
    pixels(sp.draw(bare.card))
    assert sp._rupees(-1212.4) == "−₹1,212 crore"


def test_the_address_changes_only_when_the_picture_does():
    first = named(PAGES["company"]().head)
    s = sections()
    s["summary"]["quote"]["price"] = 999.0                        # a new price: the same picture, so the apps keep what they hold
    assert named(seo.render_company(BASE, "EXIND", "Example Industries Ltd", "Industrials", seo.company_facts(s), None).head) == first
    s["financials"]["quarterly"]["pl"]["rows"]["revenue"][-1] = 1300.0
    assert named(seo.render_company(BASE, "EXIND", "Example Industries Ltd", "Industrials", seo.company_facts(s), None).head) != first
    card = PAGES["term"]().card
    assert sp.draw(card) == sp.draw(card)


def test_every_glossary_term_can_be_drawn():
    for tid in TERMS:
        r = seo.render_term(BASE, tid)
        assert "/share/glossary/" in named(r.head), tid
        assert not re.search(r"<[a-z/]", r.card.title + r.card.line), tid
    longest = max(TERMS, key=lambda t: len(TERMS[t]["term"]))
    pixels(sp.draw(seo.render_term(BASE, longest).card))


@pytest.mark.parametrize("name", ["ITC", "Example Prudential Large Cap Fund (erstwhile Bluechip Fund)", "W" * 90,
                                  "Example Fixed Maturity Plan Series 99 (1093 Days) Tenth Issue of the Third Capital Protection Oriented Scheme " * 2])
def test_a_long_name_never_runs_into_the_figures_or_off_the_picture(name):
    facts = (("Revenue", "₹99,99,99,999 crore", "quarter to Sep 2026"), ("Net profit", "−₹99,99,99,999 crore", "quarter to Sep 2026"), ("Promoters' holding", "100.00%", "Sep 2026"))
    rows = pixels(sp.draw(sp.Card("stocks/X", "Listed company · " + "Long industry " * 20, name, "NSE: EXAMPLE · BSE: 500001, consolidated figures", facts)))
    blank = [not any(row[:1200]) for row in rows]
    assert any(blank[395:417])                                    # a clear strip between the name's lines and the figures
    assert all(not any(row[1129:]) and not any(row[:70]) for row in rows)
    assert all(blank[530:546]) and all(blank[600:])               # and above and below the last line


def test_a_name_that_cannot_be_drawn_and_facts_of_another_shape_leave_the_general_picture():
    assert sp.address(None) is None and sp.address(sp.Card("x", "x", "टाटा")) is None and sp.address(sp.Card("x", "x", " ")) is None
    assert sp.address(sp.Card("x", "x", "Café Ārya")) is not None
    assert sp.company("X", "Example", "NSE: X", None, {"quarter": {"now": "Sep 2026", "revenue": ["n/a"]}}) is None
    r = seo.render_learn_doc(BASE, {**DOC, "title": "क्षेत्र"})
    assert r.status == 200 and named(r.head) == BASE + seo.OG_IMAGE


def test_pages_of_other_kinds_keep_the_general_picture():
    r = seo.render_static(BASE, "screener")
    assert named(r.head) == BASE + seo.OG_IMAGE and r.card is None


# ---------------------------------------------------------------------------------------------------------------------------------- the address itself

@pytest.fixture
def web_site(site, tmp_path):  # noqa: F811
    f = tmp_path / seo.OG_IMAGE.lstrip("/")
    f.parent.mkdir(parents=True)
    f.write_bytes(GENERAL)
    seo._cache.clear()
    yield site
    seo._cache.clear()


async def test_the_address_a_page_names_answers_with_its_picture(web_site):
    for path in ("/stocks/TCS", "/funds/119551", "/glossary/loan-spread"):
        url = named((await web_site.get(path)).text)
        r = await web_site.get(url.replace(BASE, ""), headers={"Origin": "https://claude.ai"})
        assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.content != GENERAL, path
        pixels(r.content)
        assert r.headers["cache-control"] == "public, max-age=604800" and r.headers["x-content-type-options"] == "nosniff"
        assert r.headers.get_list("cross-origin-resource-policy") == ["cross-origin"] and r.headers["access-control-allow-origin"] == "*"
        assert (await web_site.head(url.replace(BASE, ""))).status_code == 200


@pytest.mark.parametrize("path", ["stocks/NOSUCHCO", "glossary/not-a-term", "screener", "", "account", "funds/140084", "funds/119552", "not/a/page", "../index"])
async def test_a_page_without_a_picture_of_its_own_is_a_404(web_site, path):
    r = await web_site.get(f"/share/{path}.png")
    assert r.status_code == 404 and r.headers["cache-control"] == "no-store", path


async def test_the_general_picture_goes_out_when_the_lookup_or_the_drawing_fails(web_site, monkeypatch):
    def broken(card):
        raise ValueError("no letters")
    with monkeypatch.context() as m:
        m.setattr(sp, "draw", broken)
        r = await web_site.get("/share/glossary/loan-spread.png")
        assert r.status_code == 200 and r.content == GENERAL and r.headers["cache-control"] == "public, max-age=60"
        assert r.headers["cross-origin-resource-policy"] == "cross-origin"
    assert (await web_site.get("/share/glossary/loan-spread.png")).content != GENERAL          # the next one is drawn again
    seo._cache.clear()
    web_site._transport.app.state.store = None                                                 # the database cannot be reached
    r = await web_site.get("/share/stocks/TCS.png")
    assert r.status_code == 200 and r.content == GENERAL and r.headers["cache-control"] == "public, max-age=60"


async def test_pictures_are_drawn_one_at_a_time_and_the_general_one_goes_out_when_too_many_wait(web_site, monkeypatch):
    go, at_once, most, real = threading.Event(), [0], [0], sp.draw

    def slow(card):
        at_once[0] += 1
        most[0] = max(most[0], at_once[0])
        go.wait(20)
        at_once[0] -= 1
        return real(card)
    monkeypatch.setattr(sp, "draw", slow)
    asked = [asyncio.create_task(web_site.get("/share/glossary/loan-spread.png")) for _ in range(web.SHARE_QUEUE + 3)]
    for _ in range(400):
        if sum(t.done() for t in asked) >= 3:
            break
        await asyncio.sleep(0.02)
    early = [t for t in asked if t.done()]
    assert len(early) == 3 and all(t.result().content == GENERAL for t in early)               # they did not wait
    go.set()
    got = await asyncio.gather(*asked)
    assert most[0] == 1 and sum(r.content != GENERAL for r in got) == web.SHARE_QUEUE and all(r.status_code == 200 for r in got)
    assert (await web_site.get("/share/glossary/loan-spread.png")).content != GENERAL          # the places are free again
