"""FAQ rows, batch 10 (the coordinator, 27 Dec 2026). Half A, mechanisms: each explained without claiming what will happen, its
first sentence within 45 words naming what FinLit has no figure for, every real figure from a FinLit page with its date. Each is
checked as a member meets it: the question once, a short answer with its subject, no advice words, its facts and sources."""
import html
import json
import re
from pathlib import Path

from finlit.learn import pack

TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-10.md"
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)
POINTER = re.compile(r"\b(this page|here|above|below)\b", re.I)

REWRITES = []
ROWS = [
    ("CMD-04", "B42", "How does a $10 rise in crude affect India's import bill, inflation and fiscal deficit?", "a $10 rise in crude adds roughly $18 billion a year"),
    ("CMD-07", "B80", "What is driving LNG and natural gas prices in Asia?", "Asian LNG prices follow the oil price"),
    ("CMD-09", "B50", "Why are central banks buying so much gold?", "Central banks add gold to spread their reserves"),
    ("CMD-11", "B85", "What drives the gold-silver ratio, and where is it now?", "The gold-silver ratio is gold's price divided by silver's"),
    ("CMD-14", "B85", "How do Chinese steel exports affect Indian steel prices and companies?", "Cheap Chinese steel exports pull down world steel prices"),
    ("BND-18", "B92", "Compare a bank fixed deposit, a corporate bond and a debt fund after tax.", "taxed at your slab rate"),
    ("BNK-04", "B49", "Is unsecured retail lending (personal loans, credit cards) a risk?", "Unsecured retail loans such as personal loans and credit cards are riskier"),
    ("CBK-16", "B90", "How quickly do repo rate cuts reach home-loan and deposit rates?", "A repo-rate change reaches floating home loans"),
    ("CTY-KR-01", "B55", 'What is the "Korea discount", and what is the Value-up programme doing about it?', 'The "Korea discount" describes South Korean shares'),
    ("CTY-KR-05", "B55", "How do chaebol structures affect governance and valuations?", "A chaebol is a South Korean business group"),
    ("CTY-EM-03", "B72", "Which emerging economies are most at risk from a strong dollar?", "large current-account deficits, heavy short-term borrowing in dollars"),
    ("CTY-US-04", "B42", "How do US elections and policy changes usually affect markets?", "US elections move markets mainly through what the winners then change"),
    ("MAC-22", "B56", "What happens to markets if US–China trade tensions escalate?", "higher tariffs raise costs for importers"),
    ("MAC-27", "B42", "How will ageing populations affect growth and interest rates in Japan, China and Europe?", "An ageing population tends to slow growth"),
    ("MAC-29", "B85", "What does the energy transition mean for commodity demand?", "The energy transition shifts demand from oil, gas and coal"),
]
FACTS = {
    "CMD-04": ["146.6 million tonnes of crude in April–October 2026 (PPAC)", "about $18.4 billion", "₹95.51 a dollar (PPAC)", "88.7%",
               "FinLit gives no estimate of either"],
    "CMD-07": ["nil on 3–5 Dec 2026", "FinLit shows no Asian LNG price"],
    "CMD-09": ["$698.59 billion on 4 Dec 2026", "$95.93 billion", "FinLit has no world total of central-bank gold purchases"],
    "CMD-11": ["$3,821 an ounce", "no silver price", "0.931 ÷ 0.83 ≈ 1.12"],
    "CMD-14": ["11.5% until 20 Apr 2027", "12% from 21 Apr 2025", "$223.82–$415 a tonne", "65.8% higher"],
    "BND-18": ["bought from 1 Apr 2023", "about 4.8%", "about 5.5%", "about 5.2%", "₹5 lakh"],
    "BNK-04": ["15.1%", "19.3%", "also includes home and vehicle loans", "FinLit has no figure for their bad-loan rate"],
    "CBK-16": ["Since October 2019", "6.00% from 4 Dec 2026", "6.11% from 5.88%", "FinLit has no series measuring how long transmission takes"],
    "CTY-KR-01": ["FinLit holds no record of the Value-up programme's terms or results", "since 31 Mar 2023"],
    "CTY-KR-05": ["an economic stake of 12%", "FinLit holds no Korean company or valuation data"],
    "CTY-EM-03": ["FinLit gives no country ranking", "$698.59 billion on 4 Dec 2026"],
    "CTY-US-04": ["FinLit holds no study of how markets moved around past elections"],
    "MAC-22": ["23.4% in yuan terms in the year to November 2026", "FinLit makes no forecast"],
    "MAC-27": ["FinLit holds no population projections"],
    "MAC-29": ["$13,109 a tonne in November 2026", "$3,093", "FinLit holds no projection"],
}
SOURCES = {}
LINKS = {
    "B42": ["https://ppac.gov.in"],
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


def test_no_pointer_words_and_no_valuation_labels():
    for rid, doc_id, q, _ in ALL:
        row = _faq_rows(_doc(doc_id))[q]
        assert not POINTER.search(row), (rid, POINTER.search(row).group(0))
        assert not re.search(r"\b(over-?valued|under-?valued|fairly valued|attractively valued)\b", q + " " + row, re.I), rid
