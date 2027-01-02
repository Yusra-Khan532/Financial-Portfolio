"""The home page's server text says what the redesigned page shows (task #926; the search check of 26 Dec 2026 found "Active stock investor", a starting
point that was gone). The page's own words are read from its markup, so a part that is renamed or removed there fails here."""
import html
import re
from pathlib import Path

from finlit import seo, seo_pages
from test_seo import BASE

FRONTEND = Path(__file__).resolve().parents[2] / "frontend" / "src" / "landing"


def words(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s)).replace("’", "'")).strip().lower()


PAGE = words((FRONTEND / "r926" / "page.html").read_text(encoding="utf-8"))
HOME = seo_pages.TEXT[""]


def test_every_part_it_names_is_a_heading_on_the_page():
    for heading, _ in (*HOME.sections, *HOME.lists):
        if heading != "Start free. Add Prism when you need it.":   # drawn by goliveData's plan table
            assert words(heading) in PAGE, heading


def test_the_names_it_lists_are_on_the_page():
    text = words(" ".join(x for _, lines in HOME.sections for x in lines) + " ".join(x for _, items in HOME.lists for _, _, x in items))
    for name in ("Reliance", "HDFC Bank", "Infosys", "Watch FinLit in 50 seconds", "4 Fundamental Areas", "2 Technical Views", "Advanced stock screener", "All my investments", "Chart builder",
                 "News sentiments", "Sector Rotation", "Let’s start", "Mutual Funds", "Equities", "Investment Intelligence", "Small & mid portfolios", "Businesses & teams", "stock screeners", "broker apps",
                 "fund sites", "AI chatbots"):
        assert words(name) in text and words(name) in PAGE, name
    assert "active stock investor" not in text
    data = html.unescape((FRONTEND / "goliveData.js").read_text(encoding="utf-8")).lower()   # scripts, not markup: nothing in < > to drop
    for area in ("Discover", "Company 360", "Quant Lab", "Track & manage", "Follow the market", "Learn & connect"):
        assert words(area) in text and words(area) in data, area


def test_it_says_first_what_finlit_ventures_is_in_the_sites_own_words():
    body = html.unescape(seo.render_static(BASE, "").body)
    assert re.findall(r"<h2>(.*?)</h2>", body)[0] == "What is FinLit Ventures?"
    part = body[body.index("<h2>What is FinLit Ventures?</h2>"):]
    assert re.findall(r"<p>(.*?)</p>", part)[:2] == [seo.ABOUT_FIRST, seo.DISAMBIGUATION]
    assert body.count(seo.ABOUT_FIRST) == body.count(seo.DISAMBIGUATION) == body.count(seo.PUBLIC[""].description) == 1       # each said once
    assert "What is FinLit Ventures?" not in seo.render_static(BASE, "screener").body


def test_it_keeps_its_links_and_its_heading():
    body = seo.render_static(BASE, "").body
    assert re.findall(r"<h1>(.*?)</h1>", body) == ["Every listed Indian stock, scored and explained"]
    links = re.findall(r'href="(/[^"]*)"', body)
    for href in ("/plans", "/etfs", "/glossary", "/learn", "/companies", "/funds", "/sectors", "/screener", "/stocks/RELIANCE", "/prism/RELIANCE", "/funds/122639"):
        assert links.count(href) >= 1, href
