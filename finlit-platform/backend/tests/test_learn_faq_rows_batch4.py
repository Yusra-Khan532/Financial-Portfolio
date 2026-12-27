"""FAQ rows, batch 4 (the coordinator, 27 Dec 2026): six more questions from the general list, each one FAQ row on an existing Learn page.
The facts come from the Federal Reserve (Statement on Longer-Run Goals, reaffirmed 27 Jan 2026; FOMC statement of 9 Dec 2026), SEBI's NCS
master circular (green debt securities); worked examples are on assumed figures. Each row is checked as a
member meets it: the heading in the member's words, a first sentence under 40 words with its subject, no advice words, its facts, and its
source on the page."""
import html
import json
import re
from pathlib import Path

from finlit.learn import pack

TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-4.md"
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)

ROWS = [
    ("ECO-08", "B83", "What is US core PCE inflation, and why does the Fed prefer it to CPI?", "Core PCE inflation is"),
    ("MKT-15", "B74", "Is the rally broad, or driven by a few heavyweight stocks?", "Whether a rally is broad shows"),
    ("CUR-04", "B87", "What is the dollar index (DXY), and why is it rising?", "The dollar index (DXY) measures"),
    ("CUR-12", "B87", "What is the forward premium on dollar-rupee, and what does it cost to hedge?", "The forward premium on dollar-rupee is"),
    ("CUR-11", "B66", "How should an exporter hedge dollar receivables for the next six months?", "FinLit doesn't say how a particular exporter should hedge"),
    ("ESG-07", "B62", "What are green bonds and sovereign green bonds, and do they pay less (greenium)?", "A green bond is"),
]
FACTS = {
    "ECO-08": ["reaffirmed effective 27 Jan 2026", "as measured by the annual change in the price index for personal consumption expenditures",
               "FinLit's world calendar lists each US PCE release with its published figure"],
    "MKT-15": ["the index gains 8% but the equal-weighted average only 2%", "its Sector Pulse page, on the Gold and Platinum plans, counts, across the stocks it scans"],
    "CUR-04": ["FinLit doesn't have it, so FinLit can't say why it is rising", "H.10 release"],
    "CUR-12": ["about ₹92.16 (90 × 1.065 ÷ 1.04)", "about 2.4% a year", "FinLit doesn't show live forward rates"],
    "CUR-11": ["gets ₹91 lakh whether the dollar then trades at ₹88 or ₹94", "which FinLit doesn't have"],
    "ESG-07": ["15 Oct 2025, chapter IX", "chapter IX-A", "FinLit holds no official text on India's", "FinLit can't say"],
}
SOURCES = {
    "B83": ["Statement on Longer-Run Goals and Monetary Policy Strategy, reaffirmed effective 27 Jan 2026"],
    "B62": ["chapters IX and IX-A (green debt securities)"],
}
LINKS = {
    "B83": ["https://www.federalreserve.gov/monetarypolicy/files/FOMC_LongerRunGoals.pdf"],
    "B62": ["https://www.sebi.gov.in/sebi_data/attachdocs/oct-2025/1760532257519.pdf"],
}


def _doc(doc_id):
    return json.loads(pack.concept_files()[doc_id].read_text(encoding="utf-8"))


def _text(h):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", h)).split())


def _faq_rows(d):
    body = next(s for s in d["sections"] if s["key"] == "faq")["body_html"]
    return {_text(q): _text(a) for q, a in re.findall(r"<summary>(.*?)</summary><div>(.*?)</div></details>", body, re.S)}


def _src(doc_id):
    return next(s for s in _doc(doc_id)["sections"] if s["key"] == "src")["body_html"]


def test_each_row_is_one_faq_on_an_existing_page():
    for rid, doc_id, q, _ in ROWS:
        d = _doc(doc_id)
        assert list(_faq_rows(d)).count(q) == 1, rid
        assert d["questions"].count(q) == 1, rid
        assert [x["q"] for x in d["ai_answers"]].count(q) == 1, rid


def test_the_short_answer_is_the_first_sentence_with_its_subject():
    for rid, doc_id, q, subject in ROWS:
        d = _doc(doc_id)
        a = next(x for x in d["ai_answers"] if x["q"] == q)
        row = _faq_rows(d)[q]
        assert row.startswith(a["a"]) and a["a"].endswith("."), rid
        assert len(a["a"].split()) <= 40, (rid, len(a["a"].split()))
        assert subject in a["a"], rid
        assert a["src"].endswith("› Questions people ask · FinLit"), rid
        assert "What to watch:" in row, rid


def test_no_advice_words_in_the_rows():
    for rid, doc_id, q, _ in ROWS:
        row = _faq_rows(_doc(doc_id))[q]
        assert not ADVICE.search(row), (rid, ADVICE.search(row).group(0))


def test_the_rows_carry_their_facts_and_sources():
    by_id = {r[0]: r for r in ROWS}
    for rid, needles in FACTS.items():
        _, doc_id, q, _ = by_id[rid]
        row = _faq_rows(_doc(doc_id))[q]
        for n in needles:
            assert n in row, (rid, n)
    for doc_id, needles in SOURCES.items():
        for n in needles:
            assert n in _text(_src(doc_id)), (doc_id, n)
    for doc_id, links in LINKS.items():
        for u in links:
            assert u in _src(doc_id), (doc_id, u)


def test_the_texts_file_lists_every_row():
    t = TEXTS.read_text(encoding="utf-8")
    for rid, _, q, _ in ROWS:
        assert f"## {rid}: {q}" in t, rid
    assert t.count("\n## ") == len(ROWS)
