"""FAQ rows, batch 5 (the coordinator, 27 Dec 2026): five existing FAQs get a first sentence that answers the question (within 45 words, facts
unchanged), and nine more questions from the general list get one FAQ row each on an existing Learn page. The new rows explain a definition,
a mechanism or arithmetic; held facts only where cited (SEBI's investor material as on 30 Sep 2022 for T+1; FinLit's repo-rate record).
Each is checked as a member meets it: the question once, a first sentence within 45 words with its subject, no advice words, its facts."""
import html
import json
import re
from pathlib import Path

from finlit.learn import pack

TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-5.md"
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)

REWRITES = [
    ("CTY-EU-02", "B73", "Why are European stocks cheaper than US stocks?", "European stocks look cheaper mainly because"),
    ("PRT-14", "B79", "What are smart-beta or factor ETFs (momentum, low volatility, quality)?", "Smart-beta or factor ETFs are ETFs"),
    ("TRD-15", "B94", "What do delta, gamma, theta and vega tell me about an option?", "Delta, gamma, theta and vega show how an option's price responds"),
    ("REG-01", "B94", "What changed in SEBI's F&O rules for individual traders, and when do they apply?", "SEBI's circular of 1 Oct 2024"),
    ("BNK-17", "B49", "What caused past bank failures like Silicon Valley Bank, and could it happen here?", "Silicon Valley Bank failed because"),
]
ROWS = [
    ("PRT-01", "B63", "How much of my money should be in equity at age 30, 45 and 60?", "No rule sets how much of anyone's money should be in shares"),
    ("PRT-08", "B91", "How many stocks do I need for diversification?", "No number of stocks removes all risk"),
    ("TRD-05", "B67", "What is a head-and-shoulders pattern, and how reliable is it?", "A head-and-shoulders is"),
    ("TRD-07", "B67", "What does a golden cross mean, and how often has it worked on the Nifty?", "A golden cross is when"),
    ("EDU-09", "B77", "How are P/E, P/B, EV/EBITDA and PEG calculated, and when is each useful?", "P/E is the share price divided by earnings per share"),
    ("EDU-21", "B48", "What is the Phillips curve, and does it still hold?", "The Phillips curve is"),
    ("REG-02", "B93", "What is T+1 settlement, and how does it affect when I get my money?", "T+1 settlement means"),
    ("PFT-13", "B90", "How does a floating home-loan rate change when the repo rate moves?", "a repo change passes into the loan's rate"),
    ("CBK-15", "B42", "What tools does the RBI use to manage liquidity (VRR, VRRR, OMOs, FX swaps)?", "The RBI adds money to the banking system"),
]
FACTS = {
    "CTY-EU-02": ["ECB's November 2026 Financial Stability Review", "close to their average since 2005"],
    "BNK-17": ["review of 28 Apr 2023", "tripled in size in 2019–21", "lost over $40 billion of deposits in one day, 9 Mar 2023"],
    "REG-01": ["SEBI/HO/MRD/TPD-1/P/CIR/2024/132", "From 20 Nov 2024: a new index contract is worth at least ₹15 lakh"],
    "TRD-15": ["the Black-Scholes price is about ₹478"],
    "PRT-14": ["FinLit's list held 57 factor ETFs of 369 on 22 Dec 2026"],
    "PRT-01": ["70% at 30, 55% at 45 and 40% at 60", "FinLit doesn't say what share anyone should have in equity"],
    "PRT-08": ["5% with 10 stocks, about 1.7% with 30 and 1% with 50", "FinLit holds no official study giving a number"],
    "TRD-05": ["FinLit can't say"],
    "TRD-07": ["50-day average price rises above its 200-day average", "FinLit hasn't worked out how often"],
    "EDU-09": ["P/E of 20 and a P/B of 4", "EV/EBITDA of 10", "the PEG is 1.25"],
    "EDU-21": ["FinLit holds no official estimate of it now"],
    "REG-02": ["as on 30 Sep 2022", "in phases from 25 Feb 2022", "within 24 hours of the pay-out", "FinLit holds no SEBI text giving the date"],
    "PFT-13": ["about ₹43,391", "about ₹44,186, ₹795 more a month", "about 253 months instead of 240", "6.00% from 4 Dec 2026"],
    "CBK-15": ["variable rate repo (VRR)", "variable rate reverse repo (VRRR)", "FinLit holds no RBI text on current operations"],
}
SOURCES = {
    "B93": ["How to buy and sell shares in stock exchange", "as on 30 Sep 2022"],
    "B90": ["repo rate 6.00% from the MPC resolution of 4 Dec 2026"],
}
LINKS = {
    "B93": ["https://investor.sebi.gov.in/pdf/reference-material/ppt/PPT-6%20How%20to%20buy%20and%20sell%20shares%20in%20Stock%20Exchange%20updated%2030%20Sept%202022.pdf"],
}
ALL = REWRITES + ROWS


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
    for rid, doc_id, q, _ in ALL:
        d = _doc(doc_id)
        assert list(_faq_rows(d)).count(q) == 1, rid
        assert d["questions"].count(q) == 1, rid
        assert [x["q"] for x in d["ai_answers"]].count(q) == 1, rid


def test_the_short_answer_is_the_first_sentence_with_its_subject():
    for rid, doc_id, q, subject in ALL:
        d = _doc(doc_id)
        a = next(x for x in d["ai_answers"] if x["q"] == q)
        row = _faq_rows(d)[q]
        assert row.startswith(a["a"]) and a["a"].endswith("."), rid
        assert len(a["a"].split()) <= 45, (rid, len(a["a"].split()))
        assert subject in a["a"], rid
        if (rid, doc_id, q, subject) in ROWS:       # a rewrite keeps its own src, e.g. CTY-EU-02's "What the ECB says · ECB"
            assert a["src"].endswith("› Questions people ask · FinLit"), rid
            assert "What to watch:" in row, rid


def test_no_advice_words_in_the_rows():
    for rid, doc_id, q, _ in ALL:
        row = _faq_rows(_doc(doc_id))[q]
        assert not ADVICE.search(row), (rid, ADVICE.search(row).group(0))


def test_the_rows_carry_their_facts_and_sources():
    by_id = {r[0]: r for r in ALL}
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
    for rid, _, q, _ in ALL:
        assert f"## {rid}: {q}" in t, rid
    assert t.count("\n## ") == len(ALL)
