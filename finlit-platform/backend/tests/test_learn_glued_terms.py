"""A glossary term's markup must not split the words around it in the text FinLit AI and the page's plain-text readers get.

The Learn docs write a term as <span class="kd-term">Trading day</span><button data-g=...>i</button> and let a suffix or a comma follow straight after
("...</button>s out", "...</button>, so"). The browser shows "Trading days out"; the text converters used to put a space for every tag, so FinLit AI
read "1,231 Trading day s out" and "a Price index , so" (the coordinator's dry run 3 on the train 22 tree). Pure: no database."""
import json
import re
from pathlib import Path

import pytest

from finlit.learn import chunker, sanitize

CONCEPTS = Path(__file__).resolve().parent.parent / "finlit" / "learn" / "data" / "concepts"


def _term(t: str) -> str:
    return (f'<span class="kd-term">{t}</span><button type="button" class="kd-i" data-g="{t}" aria-label="What is {t}?">i</button>')


SAMPLE = f"<p>The Nifty 50 had 1,231 {_term('Trading day')}s out of five years; a {_term('Price index')}, so dividends are left out.</p>"
WANT = "The Nifty 50 had 1,231 Trading days out of five years; a Price index, so dividends are left out."


def test_a_suffix_or_comma_after_a_term_stays_on_the_word_in_the_raw_and_the_cleaned_html():
    assert chunker._text(SAMPLE)[0] == WANT
    assert chunker._plain(SAMPLE) == WANT
    cleaned = sanitize.clean(SAMPLE)
    assert "Trading day</span>s" in cleaned          # the page itself is unchanged: the browser joins the inline span to its suffix
    assert chunker._text(cleaned)[0] == WANT
    assert sanitize.plain(cleaned) == WANT


def test_separate_parts_written_side_by_side_keep_their_space():
    tile = '<div class="kd-tile"><small>India deposit cover</small><b>₹5 lakh</b><span>Per depositor per bank · DICGC</span></div>'
    assert chunker._plain(tile) == "India deposit cover ₹5 lakh Per depositor per bank · DICGC"
    row = "<table><tr><td><b>Fees</b></td><td>8,016.0</td></tr></table>"
    assert chunker._text(row)[1] == ["Fees · 8,016.0"]
    assert sanitize.glue("<b>Note</b>Text") == "<b>Note</b>Text"      # a capital after a closing tag starts a new part


def _split(doc: dict) -> list:
    terms = sorted(doc.get("glossary") or {}, key=len, reverse=True)
    if not terms:
        return []
    alt = "|".join(re.escape(t) for t in terms)
    # the term, then (in the raw pack HTML) maybe its button's stray "i", then a space before a suffix or punctuation
    bad = re.compile(r"\b(?:" + alt + r")(?: i)? (?:(?:s|es|ed|d|ing|ies|'s|’s)\b|[,.;:)%])")
    texts = []
    for p in chunker.pieces(doc, doc.get("as_of") or ""):               # what FinLit AI reads
        texts += [p.get("heading") or "", p.get("text") or ""] + list(p.get("table_rows") or [])
    for c in chunker.chunks(doc, doc.get("as_of") or ""):
        texts += [c.get("answer_line") or "", c.get("text") or ""] + list(c.get("table_rows") or [])
    for s in doc["sections"]:
        texts += [sanitize.plain(sanitize.clean(s.get("lead") or "")), sanitize.plain(sanitize.clean(s.get("body_html") or ""))]
    return sorted({m.group(0) for t in texts for m in bad.finditer(t)})


@pytest.mark.parametrize("path", sorted(CONCEPTS.glob("B*.json")), ids=lambda p: p.stem)
def test_no_concept_doc_reads_a_term_split_from_its_suffix_or_comma(path):
    doc = json.loads(path.read_text(encoding="utf-8"))
    assert _split(doc) == [], f"{path.stem}: a glossary term split from the text after it"
