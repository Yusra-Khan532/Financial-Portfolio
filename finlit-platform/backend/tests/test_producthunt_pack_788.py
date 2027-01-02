"""Product Hunt launch pack (task #788, 18 Dec 2026): docs/search-growth/producthunt/.

Product Hunt needs a 240x240 logo and gallery images of 1270x760; its name takes 40 characters, its tagline 60, its description 500, and it takes one to
three topics (its help pages, 25 Dec 2026). The texts use the owner's facts only, with the tool and term counts taken from the site's own files,
carry the SEBI/AMFI line, and describe without advising. The browser prompt P5-I stops for every sign-in, shows the whole post before saving and
schedules only after the founder's yes. Pure file checks: no database, no network.
"""
import json
import re
import struct
from pathlib import Path

from finlit.seo import GLOSSARY_ABOUT
from finlit.swot.words import advice_words

PACK = Path(__file__).resolve().parents[2] / "docs" / "search-growth" / "producthunt"
BRAND = Path(__file__).resolve().parents[2] / "frontend" / "public" / "brand"
LAUNCH = (PACK / "LAUNCH.md").read_text(encoding="utf-8")
GALLERY = ["01-home-1270x760.png", "02-company-report-tcs-1270x760.png", "03-screener-1270x760.png", "04-fund-page-1270x760.png",
           "05-glossary-1270x760.png"]
GOLIVE = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "landing" / "goliveData.js").read_text(encoding="utf-8")
DISCLAIMER = "Information only, not investment advice. FinLit Ventures is not registered with SEBI or AMFI."


def png_size(path: Path):
    head = path.read_bytes()[:24]
    assert head[:8] == b"\x89PNG\r\n\x1a\n", f"{path.name} is not a PNG"
    return struct.unpack(">II", head[16:24])


def block(label: str) -> str:
    """The first fenced block after the bold label in section 2."""
    m = re.search(r"\*\*" + re.escape(label) + r"\*\*[^\n]*\n```\n(.*?)\n```", LAUNCH, re.S)
    assert m, f"no block for {label}"
    return m.group(1)


def prompt() -> str:
    m = re.search(r"## 3\. Browser prompt P5-I.*?```\n(.*?)\n```", LAUNCH, re.S)
    assert m, "no P5-I prompt"
    return m.group(1)


def tools_about() -> str:
    """The tool count as the landing page shows it ("40+"): counted from AREAS in goliveData.js and rounded down to the ten (roundedCount there)."""
    text = re.search(r"export const AREAS = (\[.*?\n\]);", GOLIVE, re.S).group(1)
    areas = json.loads(re.sub(r"`([^`]*)`", lambda m: json.dumps(m.group(1)), text))   # task #660 (C7): one text takes the number of companies from lib/companyCount.js
    n = sum(len(a["tools"]) for a in areas)
    assert n >= 10, n
    return f"{n // 10 * 10}+"


def test_gallery_images_are_exactly_1270x760():
    assert 4 <= len(GALLERY) <= 5
    for name in GALLERY:
        assert png_size(PACK / name) == (1270, 760), name
        assert name in LAUNCH and name in prompt(), f"{name} is named in the table and in P5-I"


def test_logo_is_240_square_from_the_pack_icon():
    assert png_size(PACK / "finlit-logo-240x240.png") == (240, 240)
    # The pack's square icon scaled evenly (512 -> 240): never stretched, so the source must be square too.
    w, h = png_size(BRAND / "icon-512.png")
    assert w == h == 512


def test_texts_fit_product_hunt_limits():
    assert block("Name") == "FinLit Ventures" and "**Name** (15 of 40 characters)" in LAUNCH
    assert "- Name: FinLit Ventures\n" in prompt()
    tagline, description = block("Tagline"), block("Description")
    assert len(tagline) == 53 <= 60 and "**Tagline** (53 of 60 characters)" in LAUNCH
    assert len(description) <= 500 and f"**Description** ({len(description)} of 500 characters)" in LAUNCH
    # The same texts, word for word, inside the prompt.
    assert f"Tagline (60 characters max): {tagline}" in prompt()
    assert f"Description (500 characters max): {description}" in prompt()


def test_one_to_three_topics_the_same_in_the_prompt():
    listed = re.search(r"\*\*Topics\*\*[^\n]*\n((?:\d+\. [^\n]+\n)+)", LAUNCH).group(1)
    topics = re.findall(r"^\d+\. (.+)$", listed, re.M)
    assert 1 <= len(topics) <= 3, topics
    assert re.search(r"^- Topics \([^)]*\): (.+)$", prompt(), re.M).group(1).split(", ") == topics


def test_texts_use_the_owners_facts_and_the_disclaimer():
    description, comment = block("Description"), block("First comment")
    tools, terms = f"{tools_about()} tools", GLOSSARY_ABOUT
    for fact in ("5,800+", "1,700+", tools, f"{terms} glossary terms", "Free to start"):
        assert fact in description, fact
    for fact in ("5,800+", "1,700+", tools, f"{terms} terms", "free to start"):
        assert fact in comment, fact
    assert description.endswith(DISCLAIMER) and DISCLAIMER in comment
    assert comment in prompt(), "the first comment in P5-I is the same text"
    # Retired names and old figures never come back.
    for old in ("FinLit IQ", "Silver", "8,500+"):
        assert old not in LAUNCH, old
    for old in ("45 tools", "1,261"):   # typed by hand on 18 Dec, wrong a week later (the picture captions may still say what a picture shows)
        assert old not in description + comment + prompt(), old


def test_posting_texts_describe_and_never_advise():
    texts = [block("Name"), block("Tagline"), block("Description"), block("First comment")]
    for t in texts:
        assert advice_words(t) == [], (advice_words(t), t[:60])
    assert not re.search(r"\b(?:upvote|top pick|multibagger|guaranteed)\b", " ".join(texts), re.I)


def test_p5i_stops_for_sign_in_shows_the_post_and_schedules_only_after_yes():
    p = prompt()
    assert "STOP and let me do it" in p and "Never type or paste a password" in p
    assert "MY OWN personal Product Hunt account" in p
    assert "shown me the WHOLE post" in p and 'I have written "yes"' in p
    assert 'Schedule the launch only after a second, separate "yes"' in p
    assert "Never ask anyone for upvotes" in p and "Never pay" in p
    assert "FINAL REPORT" in p
