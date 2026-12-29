"""FAQ rows, batch 10 (the coordinator, 27 Dec 2026). Half A, mechanisms: each explained without claiming what will happen, its
first sentence within 45 words naming what FinLit has no figure for, every real figure from a FinLit page with its date. Each is
checked as a member meets it: the question once, a short answer with its subject, no advice words, its facts and sources."""
import html
import json
import re
from pathlib import Path

import pytest

from finlit.learn import pack

TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-10.md"
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)
POINTER = re.compile(r"\b(this page|here)\b|\b(see|shown|listed|mentioned|as) (above|below)\b|\b(above|below)\.", re.I)   # "above ₹1.25 lakh" compares, it does not point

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
    # half B: rules and comparisons
    ("ETF-08", "B58", "Compare gold ETFs, gold funds and sovereign gold bonds.", "A gold ETF is a mutual fund scheme that invests primarily in gold"),
    ("ETF-13", "B58", "Why have some international funds stopped taking new money in India?", "SEBI caps Indian mutual funds' overseas investment"),
    ("ETF-14", "B58", "How can an Indian investor buy US ETFs directly (LRS), and what does it cost?", "under the RBI's Liberalised Remittance Scheme"),
    ("ALT-06", "B90", "Rent or buy: compare the cost of owning a home with renting over 10 years.", "owning beats renting only if"),
    ("ALT-13", "B60", "Compare PMS and mutual funds on cost, tax, transparency and minimums.", "needs at least ₹50 lakh"),
    ("ESG-05", "B46", "What governance red flags matter most for Indian companies?", "Governance red flags in Indian companies include"),
    ("REG-09", "B46", "What do the related-party transaction rules require shareholders to approve?", "need shareholders' prior approval by resolution"),
    ("REG-16", "B84", "What is MiFID II, and how does it affect research and costs in Europe?", "MiFID II is the EU's directive on markets in financial instruments"),
    ("XIM-16", "B66", "What are anti-dumping duties, and which products does India apply them to?", "Anti-dumping duties are extra import duties"),
]
FACTS = {
    "CMD-04": ["146.6 million tonnes of crude in April–October 2026 (PPAC)", "about 1.83 billion barrels", "about $18.3 billion", "about ₹1.75 lakh crore", "₹95.51 a dollar (PPAC)", "88.7%",
               "FinLit gives no estimate of either"],
    "CMD-07": ["nil on 3–5 Dec 2026", "FinLit shows no Asian LNG price"],
    "CMD-09": ["$698.59 billion on 4 Dec 2026", "$95.93 billion", "FinLit has no world total of central-bank gold purchases"],
    "CMD-11": ["$3,821 an ounce", "no silver price", "0.931 ÷ 0.83 ≈ 1.12"],
    "CMD-14": ["11.5% until 20 Apr 2027", "12% from 21 Apr 2025", "on FinLit's Ferrous Metals page", "65.8% higher"],
    "BND-18": ["After tax the gap between the three narrows", "bought from 1 Apr 2023", "about 4.8%", "about 5.5%", "about 5.2%", "₹5 lakh"],
    "BNK-04": ["FinLit has no figure for their bad-loan rate"],
    "CBK-16": ["Since October 2019", "6.00% from 4 Dec 2026", "6.11% from 5.88%", "FinLit has no series measuring how long transmission takes"],
    "CTY-KR-01": ["FinLit holds no record of the Value-up programme's terms or results", "since 31 Mar 2023"],
    "CTY-KR-05": ["through holding companies and cross-shareholdings", "an economic stake of 12%", "FinLit holds no Korean company or valuation data"],
    "CTY-EM-03": ["FinLit gives no country ranking", "$698.59 billion on 4 Dec 2026"],
    "CTY-US-04": ["FinLit holds no study of how markets moved around past elections"],
    "MAC-22": ["23.4% in yuan terms in the year to November 2026", "FinLit makes no forecast"],
    "MAC-27": ["FinLit holds no population projections"],
    "ETF-08": ["as amended up to 10 Oct 2026, regulation 2", "explained in the answer on what a sovereign gold bond is", "as on 12 Nov 2021"],
    "ETF-13": ["Master Circular for Mutual Funds, 20 Mar 2026, para 13.11.2", "US$50 million", "US$300 million"],
    "ETF-14": ["US$250,000", "updated 6 Apr 2023", "FinLit shows no table of the costs or of the 2026-27 TCS rates", "₹10,000 each way"],
    "ALT-06": ["₹69,426", "about ₹6.74 lakh", "about 5.6%", "about ₹56 lakh", "₹1.63 crore", "₹1.34 crore"],
    "ALT-13": ["regulation 23(2), as amended up to 3 Sep 2025", "from 1 Apr 2027", "regulations 66 and 43", "12.5% above ₹1.25 lakh"],
    "ESG-05": ["regulation 23, as amended up to 15 Oct 2026", "no related party allowed to vote"],
    "REG-09": ["in force since 19 Dec 2025", "₹2,000 crore plus 5%", "₹5,000 crore, whichever is lower", "₹2,500 crore", "above 5% of turnover"],
    "REG-16": ["2014/65/EU", "8 Apr 2025", "EUR 1 billion", "14 Nov 2024"],
    "XIM-16": ["on the Gold and Platinum plans", "FinLit's Ferrous Metals page shows", "rather than a complete list"],
    "MAC-29": ["$13,109 a tonne in November 2026", "$3,093", "FinLit holds no projection"],
}
SOURCES = {
    "B58": ["Mutual Funds Regulations, 2026, as amended up to 10 Oct 2026"],
    "B60": ["Mutual Funds Regulations, 2026, as amended up to 10 Oct 2026"],
    "B46": ["Listing Obligations and Disclosure Requirements Regulations, 2015, as amended up to 15 Oct 2026"],
    "B84": ["technical advice on the research provisions of the MiFID II Delegated Directive"],
}
LINKS = {
    "B42": ["https://ppac.gov.in"],
    "B58": ["1792659909505.pdf"],
    "B46": ["1792664915776.pdf"],
    "B84": ["ESMA35-335435667-6290"],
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


# The coordinator's read of 27 Dec 2026: figures and words that left the rows, and B58's overseas limits now cited from the 2026 master circular.
GONE = {"CMD-04": ["$18.4 billion", "1.84 billion", "₹1.76 lakh"], "BND-18": ["differ less than they seem"],
        "BNK-04": ["15.1%", "19.3%", "home and vehicle loans"], "CTY-KR-05": ["chains of cross-shareholdings"]}


@pytest.mark.parametrize("rid", sorted(GONE))
def test_the_coordinators_changes_hold(rid):
    doc_id, q = next((d, q) for r, d, q, _ in ROWS if r == rid)
    ans = _faq_rows(_doc(doc_id))[q]
    assert not [w for w in GONE[rid] if w in ans], rid


def test_b58_cites_the_2026_master_circular_not_the_2024_one():
    text = json.dumps(_doc("B58"), ensure_ascii=False)
    assert "27 Jun 2024" not in text and "para 12.19" not in text
    assert "1774024028162.pdf" in text and text.count("20 Mar 2026, para 13.11.2") >= 4
