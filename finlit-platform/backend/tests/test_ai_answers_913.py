"""Task #913 (22 Dec 2026): what an AI crawler or agent gets from a whole page type. One live page of each type was read on that day
(docs/search-growth/AI-ANSWERS-2026-12-22.md); these are the gaps the site itself could close:
  - a Learn doc opened with "Economy · Inflation", its tables, questions and source links flattened into one paragraph cut at 1,500 characters;
  - a glossary term had no heading and no link to another term; its definition did not name the term;
  - a fund, an ETF and an IPO page were one run of sentences with no heading;
  - no page named its Markdown copy; and the glossary still offered a public MCP connection (administrators only since 21 Dec 2026, task #905).
Every company, fund and figure here is made up."""
import json
import re
from datetime import date
from pathlib import Path

import pytest

from finlit import datastory, seo, seo_md
from finlit.learn import crawlhtml, pack, tree
from finlit.learn.sanitize import clean
from test_seo import BASE
from test_seo_fund_665 import BARE, FULL

ROOT = Path(__file__).resolve().parents[2]
LONG = "<p>" + "An example sentence about costs. " * 80 + "The last words are here.</p>"
DOC = {"to": "/learn/economy/example-rate", "title": "Example rate", "eb": "Economy · Rates", "as_of": "2026-12-13", "disclaimer": "Information only, not investment advice.",
       "meta": '<span><span class="kd-dot"></span>Latest: <b>October 2026</b>, released 12 Nov 2026</span><span>Source: Example Office</span>',
       "related": [{"doc_id": "X", "name": "Another doc", "to": "/learn/economy/another", "why": "Economy"}],
       "sections": [
           {"key": "glance", "title": "At a glance", "lead": "The example rate was <b>4.10%</b> in October 2026, " + "with a long tail of words " * 8 + "to the end.",
            "body_html": '<div class="kd-tiles"><div class="kd-tile"><small>Latest</small><b>4.10%</b></div></div>'},
           {"key": "table", "title": "By group", "lead": "Two groups rose.", "body_html":
            '<table class="kd-t"><thead><tr><th><button type="button" class="kd-sort">Group</button></th><th>Rate</th></tr></thead><tbody><tr><td>Food</td><td>5.2%</td></tr></tbody></table>'},
           {"key": "long", "title": "Costs", "lead": "Costs in words.", "body_html": LONG},
           {"key": "deep", "title": "The paid part", "lead": "Paid lead.", "locked": True},
           {"key": "faq", "title": "Questions people ask", "lead": "Short answers.", "body_html":
            '<details class="kd-dd"><summary>What is the example rate?</summary><div><p>A made-up rate.</p></div></details>'},
           {"key": "src", "title": "Sources and dates", "lead": "Where it comes from.", "body_html":
            '<ol><li><a class="kd-lk2" href="https://example.org/a?b=1&amp;c=2">Example release</a>, 12 Nov 2026</li></ol>'}]}


def _own(r) -> str:
    return seo_md.own_part(r.body)


def _ld(r, kind):
    return next(x for x in map(json.loads, re.findall(r'<script type="application/ld\+json">(.*?)</script>', r.head, re.S)) if x["@type"] == kind)


# ---- Learn docs
def test_a_learn_doc_opens_with_its_whole_answer_and_then_its_date():
    own = _own(seo.render_learn_doc(BASE, DOC))
    first, second = re.findall(r"<p>(.*?)</p>", own)[:2]
    assert first.startswith("The example rate was 4.10% in October 2026") and first.endswith("to the end.")       # not cut to a description's length
    assert second == "Economy · Rates · Latest: October 2026, released 12 Nov 2026 · Source: Example Office"
    assert own.count("with a long tail of words to the end") == 1                                                   # the answer is said once
    plain = _own(seo.render_learn_doc(BASE, {**DOC, "meta": None}))
    assert "Economy · Rates · Data as of 13 Dec 2026" in plain                                                      # the page's own words for a sector doc


def test_a_learn_doc_keeps_tables_questions_links_and_every_word():
    r = seo.render_learn_doc(BASE, DOC)
    own, md = _own(r), seo_md.to_markdown(r.body, BASE, BASE + DOC["to"])
    assert "<table><thead><tr><th>Group</th><th>Rate</th></tr></thead><tbody><tr><td>Food</td><td>5.2%</td></tr></tbody></table>" in own
    assert "| Group | Rate |" in md and "| Food | 5.2% |" in md
    assert "<h3>What is the example rate?</h3>" in own and "### What is the example rate?" in md
    assert "The last words are here." in own                                                                        # nothing is cut at 1,500 characters
    assert 'href="https://example.org/a?b=1&amp;c=2"' in own and "[Example release](https://example.org/a?b=1&c=2)" in md
    assert '<a href="/learn/economy/another">Another doc</a>' in own
    assert "Latest</b>" not in own and "Latest <b>4.10%</b>" in own                                                 # a tile's label and value stay apart


def test_a_locked_part_stays_out_and_the_data_says_so():
    r = seo.render_learn_doc(BASE, DOC)
    assert "The paid part" not in r.body and "Paid lead" not in r.body
    art = _ld(r, "Article")
    assert art["isAccessibleForFree"] is False and art["hasPart"] == {"@type": "WebPageElement", "isAccessibleForFree": False, "cssSelector": ".lk-lockgrp"}
    assert 'className="lk-lockgrp"' in (ROOT / "frontend/src/learn/LearnDoc.tsx").read_text()                      # the part the data names is on the page
    free = seo.render_learn_doc(BASE, {**DOC, "sections": [s for s in DOC["sections"] if not s.get("locked")]})
    assert _ld(free, "Article")["isAccessibleForFree"] is True and "hasPart" not in _ld(free, "Article")


def test_the_questions_in_the_data_are_headings_on_the_page():
    r = seo.render_learn_doc(BASE, DOC)
    for q in _ld(r, "FAQPage")["mainEntity"]:
        assert f"<h3>{q['name']}</h3>" in r.body and q["acceptedAnswer"]["text"] in r.body


def test_no_word_of_a_stored_doc_is_lost_and_no_styling_or_script_is_left():
    letters = lambda h: "".join(re.findall(r"\w", re.sub(r"<[^>]+>", "", re.sub(r"<svg[\s\S]*?</svg>", "", h))))   # noqa: E731
    seen = 0
    for d in tree.phase1()[::12]:
        for s in (pack.doc(d["doc_id"], "quick") or {}).get("sections", []):
            body = clean(s.get("body_html") or "")
            out = crawlhtml.simple(body)
            assert letters(body) == letters(out), (d["doc_id"], s["key"])
            assert not re.search(r"<(?:svg|span|button|small|details|script)\b|\b(?:class|style|on\w+)=", out), (d["doc_id"], s["key"])
            assert all(out.count(f"<{t}>") + out.count(f"<{t} ") == out.count(f"</{t}>") for t in ("table", "tr", "td", "th", "p", "li", "ul", "div", "a", "h3"))
            seen += bool(out)
    assert seen > 100


@pytest.mark.parametrize("bad", ['<a href="javascript:alert(1)">x</a>', '<a href="//evil.example/x">x</a>'])
def test_a_link_that_is_not_a_web_address_keeps_only_its_words(bad):
    assert crawlhtml.simple(bad) == "<p>x</p>" and crawlhtml.simple("<p> </p>") == "" and crawlhtml.simple("") == ""


# ---- glossary terms
def test_every_term_names_itself_first_and_has_headings_and_links_to_other_terms():
    linked = set()
    for tid, t in seo.TERMS.items():
        own = _own(seo.render_term(BASE, tid))
        first = seo.html.unescape(re.search(r"<p>(.*?)</p>", own).group(1))
        assert first.lower().startswith(t["term"].lower()) and t["meaning"].strip() in first, tid
        for label, key in (("Why it matters", "why"), ("How to use it", "how"), ("Formula", "formula"), ("How FinLit measures it", "finlit")):
            assert (f"<h2>{label}</h2>" in own) is bool(t.get(key)), (tid, label)
        near = seo._near_terms(tid)
        assert tid not in near and len(set(near)) == len(near) <= seo.NEAR_TERMS and all(f'href="/glossary/{n}"' in own for n in near)
        assert all(seo.TERMS[n]["topic"] == t["topic"] for n in near)
        linked.update(near)
    alone = {k for k, t in seo.TERMS.items() if sum(x["topic"] == t["topic"] for x in seo.TERMS.values()) == 1}
    assert linked == set(seo.TERMS) - alone                          # every term is reached from another term's page


def test_the_headings_are_the_cards_own_words():
    card = (ROOT / "frontend/src/pages/Glossary.tsx").read_text()
    for label in ("Why it matters", "How to use it", "Formula", "How FinLit measures it"):
        assert f'<span className="gp-k">{label}</span>' in card


# ---- funds, ETFs, IPOs
def test_a_fund_page_has_named_parts_and_none_is_empty():
    for row in (FULL, BARE):
        own = _own(seo.render_fund(BASE, 900001, row))
        heads = re.findall(r"<h2>(.*?)</h2>", own)
        assert "NAV" in heads and "Fund size and expense ratio" in heads and "Past returns" in heads
        assert not re.search(r"</h2>(?:<h2>|$)", own)
    assert "Ups and downs" in re.findall(r"<h2>(.*?)</h2>", _own(seo.render_fund(BASE, 900001, FULL)))
    assert "Ups and downs" not in _own(seo.render_fund(BASE, 900001, BARE))                                       # no figure, no heading


def test_parts_drops_a_heading_with_nothing_under_it():
    H = seo.Heading
    assert seo._parts(["a", H("One"), H("Two"), "b", "", H("Three")]) == ["a", "Two", "b"]


def test_an_ipo_page_has_named_parts():
    own = _own(seo.render_ipo(BASE, 7, {"name": "Example Ltd", "board": "mainboard", "status": "listed", "issuePrice": 100, "listingDate": "2026-12-01", "listingPrice": 110,
                                        "listingPct": 10.0, "subQib": 2.0, "subNii": 3.0, "subRetail": 4.0, "nse": "EXAMPLE"}))
    heads = re.findall(r"<h2>(.*?)</h2>", own)
    assert heads == ["Subscription", "Listing and trading", "What the page shows"] and not re.search(r"</h2>(?:<h2>|$)", own)


def test_an_ipo_page_opens_with_what_when_and_at_what_price():
    row = {"name": "Example Containers", "board": "mainboard", "sector": "Industrial Products", "status": "closed", "openDate": "2026-12-17", "closeDate": "2026-12-21",
           "listingDate": "2026-12-24", "priceLow": 774.0, "priceHigh": 819.0, "issuePrice": 819.0, "issueSizeCr": 306.72, "kind": "Book built", "exchanges": ["BSE", "NSE"]}
    first = lambda r: re.search(r"<p>(.*?)</p>", _own(seo.render_ipo(BASE, 7, r))).group(1)   # noqa: E731
    assert first(row) == ("Example Containers IPO is a mainboard share issue in Industrial Products, with bidding from 17 Dec 2026 to 21 Dec 2026, at a price band of ₹774 to ₹819 a share. "
                          "The issue size is ₹307 crore. Bidding closed on 21 Dec 2026; the timetable gives 24 Dec 2026 as the listing date.")
    assert _own(seo.render_ipo(BASE, 7, row)).count("Bidding closed on") == 1                                      # said once
    bare = first({"name": "Example Ltd", "board": "sme", "status": "upcoming"})
    assert bare == "Example Ltd IPO is an SME share issue. The issue has not opened for bids yet."                 # a missing figure is left out, never guessed


# ---- the data stories list
def test_the_data_stories_list_says_what_they_are_as_the_page_does():
    s = datastory.STORIES[0]
    own = seo.html.unescape(_own(seo.render_data_stories(BASE, {s.slug: date(2026, 12, 21)})))
    page = (ROOT / "frontend/src/datastory/api.ts").read_text(encoding="utf-8")
    assert re.search(r"<p>(.*?)</p>", own).group(1).endswith(datastory.OPENING) and 40 <= len(datastory.OPENING.split()) <= 60
    for x in (datastory.OPENING, *datastory.HOW):
        assert x in own and json.dumps(x) in page, x                     # one text for people and crawlers
    assert f"<h2>{datastory.HOW_HEADING}</h2>" in own and datastory.HOW_HEADING in (ROOT / "frontend/src/datastory/DataStory.tsx").read_text(encoding="utf-8")
    assert f"{s.title}</a>: {s.dek} Figures read on 21 December 2026." in own
    assert "Figures read on" not in _own(seo.render_data_stories(BASE, {}))                                         # no date until the figures are read


# ---- every page
def test_every_page_that_may_be_indexed_names_its_markdown_copy():
    for p in seo.PUBLIC:
        head = seo.render_static(BASE, p).head
        found = re.findall(r'<link rel="alternate" type="text/markdown"[^>]*href="([^"]+)">', head)
        want = [] if p == "prism" or 'rel="canonical"' not in head else [f"{BASE}/{p or 'index'}.md"]             # Prism has no copy (seo_md.NO_COPY)
        assert found == want, p
        for u in found:
            assert seo_md.page_of(u[len(BASE) + 1:]) == p                                                         # the address opens this page's copy
    assert "text/markdown" not in seo.render_private(BASE, "account").head + seo.not_found(BASE).head


def test_a_fixed_page_says_what_it_is_in_words_the_page_shows():
    for p, pg in seo.PUBLIC.items():
        r = seo.render_static(BASE, p)
        # Organization, Blog, WebApplication and (the learning paths hub of task #786, drawn by its own renderer) ItemList data say it there
        if not p or p in ("blog", "learn/paths") or p in seo.CALCULATORS:
            continue
        d = _ld(r, "WebPage")
        text = seo.html.unescape(re.sub(r"<[^>]+>", " ", r.body))
        assert d["name"] == pg.h1 and d["name"] in text and d["description"] in text and d["url"] == f"{BASE}/{p}", p
        assert "dateModified" not in d and d["publisher"]["name"] == "FinLit Ventures"


def test_the_pe_answer_reads_as_a_sentence():
    facts = {"metrics": {"pe": {"v": 17.6, "p": "TTM"}}}
    a = seo.company_answers("Example Industries Ltd", facts)["questions"][0]["a"]
    assert a == "Example Industries' price to earnings ratio was 17.60 on the earnings of the last twelve months: the share price was 17.60 times its earnings per share."
    facts["metrics"]["pe"]["p"] = "As of 18 Dec 2026"
    assert "was 17.60 as of 18 Dec 2026: the" in seo.company_answers("Example Industries Ltd", facts)["questions"][0]["a"]


def test_no_public_text_offers_the_mcp_server():
    """Task #905: the server, its page and its discovery file answer administrators only, so nothing public offers a connection."""
    offer = re.compile(r"\bfree\b[^.]{0,60}\bMCP\b|\bFinLit MCP\b|finlitventures\.com/mcp|Connect AI assistants", re.I)
    t = seo.TERMS["mcp-model-context-protocol"]
    assert not offer.search(json.dumps(t)) and "FinLit" not in t["meaning"] + t["why"] + t["how"]
    for f in ("backend/finlit/normalize/glossary_data.json", "frontend/src/content/glossary.json", "extension/data/glossary.json", "frontend/public/llms.txt"):
        assert not offer.search((ROOT / f).read_text(encoding="utf-8")), f
    for p in seo.PUBLIC:
        if p != "legal/privacy":                                     # the privacy notice says plainly that only administrators can use it
            r = seo.render_static(BASE, p)
            assert not offer.search(r.head + r.body), p
