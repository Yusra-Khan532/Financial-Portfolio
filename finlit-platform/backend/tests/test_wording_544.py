"""Task #544 (6 Dec 2026): "wherever IPOs is written remove it and make it only IPO, and wherever in the platform we have mentioning of Funds
mention Mutual Funds". The server-rendered head of every public page (title, description, h1, intro, breadcrumb; the sitemap and the crawler HTML
read the same entries), the Google Calendar feed's name, the e-mail digest and the glossary never say "IPOs", and no page is named plain "Funds"."""
import re
from pathlib import Path

from finlit import calendar_feed, seo
from finlit.normalize.glossary import _DATA as GLOSSARY

IPOS = re.compile(r"\bIPOs\b")


def test_no_public_page_head_says_ipos_and_none_is_named_plain_funds():
    for p, pg in seo.PUBLIC.items():
        for field in ("title", "description", "h1", "intro", "crumb"):
            v = getattr(pg, field)
            assert not IPOS.search(v), (p, field, v)
            assert not re.match(r"^Funds\b", v), (p, field, v)
    ipo, funds, score = seo.PUBLIC["ipo"], seo.PUBLIC["funds"], seo.PUBLIC["fund-score-screener"]
    assert (ipo.h1, ipo.crumb) == ("IPO", "IPO") and ipo.title.startswith("IPO India:")
    assert funds.crumb == "Mutual funds" and score.h1 == score.crumb == "Mutual Fund Score screener"


def test_the_calendar_feed_and_the_digest_say_ipo():
    assert calendar_feed.NAME == "FinLit: IPO and your results"
    src = (Path(__file__).resolve().parents[1] / "finlit" / "digest.py").read_text(encoding="utf-8")
    assert '"IPO: OPEN OR OPENING"' in src and "IPOs OPEN" not in src


def test_the_ai_summary_links_name_mutual_funds():
    """Task #551's AI portfolio summary (merged after this task) links to the fund pages by the same names as the menus."""
    from finlit.swot import ask, engine
    assert engine.PAGES["funds"] == "Mutual funds" and engine.PAGES["fund"] == "Mutual fund page"
    assert ask.LINKS["funds"] == ("/funds", "Mutual funds")
    assert not any(v == "Funds" or v.startswith("Fund page") for v in engine.PAGES.values())


def test_the_glossary_says_ipo_and_names_mutual_funds():
    assert "IPO and new share issues" in GLOSSARY["topics"] and "Mutual funds, ETFs, bonds and derivatives" in GLOSSARY["topics"]
    assert not any(IPOS.search(t) or t.startswith("Funds") for t in GLOSSARY["topics"])
    for t in GLOSSARY["terms"]:
        for k in ("term", "topic", "meaning", "why", "how", "formula", "finlit"):   # aliases are search words only ("SME IPOs" still finds the term)
            assert not IPOS.search(t.get(k) or ""), (t["id"], k)
