"""FAQ rows, batch 3 (the coordinator, 27 Dec 2026): eleven more questions from the general list, each one FAQ row on an existing Learn page.
Most explain how something works and need no figure; the rules come from SEBI's own texts (the buyback regulations, the Master Circular for
Mutual Funds) and the Federal Reserve's FOMC statement of 9 Dec 2026, worked examples are on assumed figures. Each row is checked as a
member meets it: the heading in the member's words, a first sentence under 40 words with its subject, no advice words, its facts, and the
source listed on the page."""
import html
import json
import re
from pathlib import Path

from finlit.learn import pack

TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-3.md"
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)

ROWS = [
    ("MAC-06", "B72", 'I keep hearing "soft landing". What does it mean, and are we getting one?', "A soft landing is"),
    ("MAC-11", "B85", "How do stocks, bonds and gold usually behave in a slowdown?", "In a slowdown profits usually fall"),
    ("CMD-13", "B85", "Why is copper called a barometer of the economy, and what is it signalling?", "Copper is called a barometer"),
    ("ETF-04", "B79", "What are leveraged and inverse ETFs, and why do they lose value over time?", "Leveraged ETFs aim to give"),
    ("FIS-08", "B81", "What is the US debt ceiling, and what happens if it is not raised?", "The US debt ceiling is a limit set by Congress"),
    ("CMD-05", "B80", "What is the difference between Brent and WTI, and why does the spread change?", "Brent is crude oil from the North Sea"),
    ("DEA-19", "B78", "What should a company's debt-to-equity be, and how do CFOs decide?", "There is no single right debt-to-equity ratio"),
    ("ESG-09", "B62", "What is greenwashing, and how are regulators tackling it in fund names?", "Greenwashing is"),
    ("COM-39", "B93", "How does the buyback work, and what is the acceptance ratio likely to be?", "In a buyback through a tender offer"),
    ("MAC-26", "B66", 'What does deglobalisation or "friend-shoring" mean for trade and inflation?', "friend-shoring is"),
    ("XIM-21", "B66", "What are rules of origin, and how do I prove origin for a lower tariff?", "Rules of origin decide"),
]
FACTS = {
    "MAC-06": ["statement of 9 Dec 2026", "raised its rate to 4–4¼%", "FinLit doesn't forecast it"],
    "ETF-04": ["ending at 99, down 1%", "from 100 to 120 and then to 96, down 4%", "not the 2%"],
    "DEA-19": ["makes ₹6 crore on ₹50 crore of equity, 12%", "only 2% (₹1 crore on ₹50 crore)"],
    "ESG-09": ["one of six strategies", "XYZ ESG Exclusionary Strategy Fund", "At least 80%", "at least 65%", "paras 4.6.1 to 4.6.3"],
    "COM-39": ["at least 15%", "no more than ₹2 lakh", "regulations 2(1)(n), 6 and 9, as amended up to 6 Jul 2026", "7.5%", "about 4.7%",
               "FinLit doesn't forecast it"],
    "CMD-13": ["FinLit's macro page charts copper's monthly average price"],
    "XIM-21": ["FinLit holds no official text on India's steps"],
}
SOURCES = {
    "B72": ["FOMC statement, 9 Dec 2026"],
    "B62": ["Master Circular for Mutual Funds, 20 Mar 2026, paras 4.6.1 to 4.6.3 (ESG schemes)"],
    "B93": ["Buy-back of Securities Regulations, 2018, amended up to 6 Jul 2026, regulations 2(1)(n), 6 and 9"],
}
LINKS = {
    "B72": ["https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm"],
    "B62": ["https://www.sebi.gov.in/sebi_data/attachdocs/mar-2026/1774024028162.pdf"],
    "B93": ["https://www.sebi.gov.in/sebi_data/attachdocs/jul-2026/1784895062551.pdf"],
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
        if doc_id == "B62":  # SEBI's own name for an ESG strategy
            row = row.replace("best-in-class", "")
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
