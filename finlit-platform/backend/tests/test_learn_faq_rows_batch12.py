"""FAQ rows, batch 12 (the coordinator, 27 Dec 2026): own rows for the questions run 7 answered with a neighbour's piece. Each first
sentence, within 45 words, opens on what FinLit holds and names what it does not; a law, date or figure carries its source; a mechanism or
worked arithmetic needs none; no day's live figure is written into a row, which says where it stands instead. PRT-16's question is reworded
so the answer guard ("stay invested") no longer takes it, the guard untouched. CTY-CN-03 already had its own row (batch 9), named for
routing (HELD). M6-10 and M6-13 came out on review (paid figures; routed). CMD-17 asks about "food prices": "food inflation" pushed B42's fiscal-policy answer out of its own search."""
import html
import json
import re
from pathlib import Path

from finlit.ask.service import ADVICE as ANSWER_GUARD
from finlit.learn import pack

TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-12.md"
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)
POINTER = re.compile(r"\b(this page|here)\b|\b(see|shown|listed|mentioned|as) (above|below)\b|\b(above|below)\.", re.I)

ROWS = [
    ("ALT-15", "B60", "What are the three categories of AIFs, and what does each do?", "SEBI's AIF Regulations set three categories"),
    ("PEQ-18", "B60", "How can an individual invest in private equity in India (AIF Category II, minimums)?", "at least ₹1 crore"),
    ("ALT-02", "B60", "Compare the distribution yields of India's listed REITs.", "FinLit holds no distribution or yield figures for India's listed REITs"),
    ("ALT-16", "B60", "How have hedge funds performed against a 60/40 portfolio?", "FinLit holds no record of hedge-fund returns"),
    ("BNK-02", "B49", "Which sectors are getting the most new bank credit (retail, industry, services)?", "Services credit grew fastest"),
    ("CUR-16", "B87", "Where do banks expect the rupee to be at the end of next year?", "FinLit holds no bank's forecast"),
    ("CMD-17", "B64", "How will the monsoon affect food prices and rural demand?", "87% of the long-period average"),
    ("CMD-23", "B80", "How are commodity funds positioned in oil and gold futures?", "FinLit holds no positioning data"),
    ("ETF-16", "B79", "What are the largest ETFs in the world by assets?", "FinLit holds no ranking of the world's ETFs"),
    ("MKT-12", "B67", "How many Nifty 500 stocks are above their 200-day average?", "Sector Pulse page, on the Gold and Platinum plans"),
    ("REG-11", "B43", "What are the RBI's KYC rules for opening an account?", "FinLit holds no text of the RBI's KYC directions"),
    ("PEQ-15", "B71", "How are PE funds exiting Indian investments: IPOs, block deals or sales to strategics?", "FinLit holds no record of how PE funds exit"),
    ("EDU-11", "B90", "How does a discounted cash flow model work, step by step?", "add a terminal value"),
    ("MFD-24", "B91", "How do I switch from a regular plan to a direct plan, and is it taxed?", "FinLit holds no Income-tax Act text"),
    ("BND-02", "B53", "What is the US 10-year Treasury yield, and why has it moved this week?", "world markets screen"),
    ("MAC-08", "B56", "How exposed is the world economy to a slowdown in China?", "4.5%"),
    ("FIS-03", "B85", "How much is the government spending on capital expenditure, and how much has it spent so far?", "₹12.22 lakh crore"),
    ("VCS-15", "B70", "Which startups did a down round this year, and why?", "FinLit holds no list of this year's down rounds"),
    ("MKT-13", "B74", "What was today's advance-decline ratio?", "FinLit doesn't give a daily advance-decline ratio"),
    ("ECO-20", "B64", "Which data releases are due this week, and what is expected?", "results calendar lists companies' results by date"),
]
FACTS = {
    "ALT-15": ["Regulation 3(4)", "15 Oct 2026", "₹4.78 lakh crore", "₹4.28 lakh crore", "₹17.53 lakh crore", "hedge funds"],
    "PEQ-18": ["₹25 lakh", "accredited investor", "regulation 10(c)", "FinLit holds no record of individual Indian PE funds' returns"],
    "ALT-02": ["regulation 18(16)", "at least 90%", "once every six months", "yields 6.0%", "the yield is 6.7%"],
    "ALT-16": ["Category III AIFs", "\"2 and 20\"", "funds that close stop reporting"],
    "BNK-02": ["19.3% at end-October", "11.1%", "41 large banks", "not the rupee amounts each sector added"],
    "CUR-16": ["36.1%", "18 Dec 2026", "The forward rate is not a forecast"],
    "CMD-17": ["167.14 million tonnes", "26 Nov 2026", "121.91 million tonnes", "8.64% in November 2026", "39.68% in November"],
    "CMD-23": ["Commitments of Traders, which FinLit does not carry", "not where prices will go"],
    "ETF-16": ["free ETF list", "assets under management"],
    "MKT-12": ["200 trading days", "breadth", "golden cross"],
    "REG-11": ["CKYC", "video KYC", "rbiretaildirect.org.in", "SCORES"],
    "PEQ-15": ["six-month lock-in", "at least six months before the issue", "ICDR"],
    "EDU-11": ["₹146.41 crore", "₹430.77 crore", "₹2,196.15 crore", "₹1,246.15 crore", "₹1,676.92 crore", "₹150 each", "74.3%",
               "about ₹1,963 crore"],
    "MFD-24": ["20% on gains", "12.5% above ₹1.25 lakh", "exit load", "₹60,000 gain"],
    "BND-02": ["no figure is given", "term premium", "FinLit does not explain a given week's move"],
    "MAC-08": ["4.3% in the second quarter", "13 Oct 2026", "64.1% to $2.63 billion", "29.5%"],
    "FIS-03": ["57.7%", "₹17.15 lakh crore", "1 Feb 2027"],
    "VCS-15": ["16.7% (60 ÷ 360)", "25% less", "anti-dilution"],
    "MKT-13": ["after every close", "advance-decline line"],
    "ECO-20": ["results calendar", "India macro page"],
}
LINKS = {
    "B60": ["attachdocs/oct-2026/1792668513871.pdf", "real-estate-investment-trusts-regulations-2014-last-amended-on-october-15-2026"],
    "B56": ["world-economic-outlook-october-2026"],
}
HELD = {"CTY-CN-03": ("B56", "What stimulus has Beijing announced this year, and how big is it?")}
# The coordinator's review of 28 Dec 2026: M6-10 and M6-13 printed figures from paid sections of the IT and pharma pages in a free FAQ, so
# they are out; WRITER routes both questions to the industry pages, which apply the plan.
ROUTED_OUT = ["Which IT services companies grew revenue fastest in the latest quarter, and which shrank?",
              "What share of Indian pharma companies' revenue comes from US generics, and how has it changed?"]
GONE = {"PEQ-15": ["licensed feed"], "VCS-15": ["licensed feed"], "ALT-15": ["Category II is the largest", "of ₹17.53 lakh crore committed"],
        "REG-11": ["must identify each customer", "central KYC registry"], "MAC-08": ["For India, India's"],
        "ECO-20": ["not open to members yet", "Global Desk"]}
PRT16_OLD = "Is it better to stay invested or move to cash before a correction?"
PRT16_NEW = "What happens to returns if an investor moves to cash before a correction instead of keeping the money in the market?"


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
        assert len(a["a"].split()) <= 45, (rid, len(a["a"].split()))
        assert subject in a["a"], rid
        assert "&" not in a["a"].replace("F&O", ""), rid
        assert a["src"].endswith("› Questions people ask · FinLit"), rid
        assert "What to watch:" in row, rid


def test_no_advice_words_no_pointers_no_valuation_labels():
    for rid, doc_id, q, _ in ROWS:
        row = _faq_rows(_doc(doc_id))[q]
        assert not ADVICE.search(row), (rid, ADVICE.search(row).group(0))
        assert not ANSWER_GUARD.search(q + " " + row), rid
        assert not POINTER.search(row), (rid, POINTER.search(row).group(0))
        assert not re.search(r"\b(over-?valued|under-?valued|fairly valued|attractively valued)\b", q + " " + row, re.I), rid


def test_the_rows_carry_their_facts_and_sources():
    by_id = {r[0]: r for r in ROWS}
    for rid, needles in FACTS.items():
        _, doc_id, q, _ = by_id[rid]
        row = _faq_rows(_doc(doc_id))[q]
        for n in needles:
            assert n in row, (rid, n)
    for doc_id, links in LINKS.items():
        for u in links:
            assert u in _src(doc_id), (doc_id, u)


def test_the_texts_file_lists_every_row():
    t = TEXTS.read_text(encoding="utf-8")
    for rid, _, q, _ in ROWS:
        assert f"## {rid}: {q}" in t, rid
    assert t.count("\n## ") == len(ROWS)


def test_the_question_already_answered_keeps_its_one_row():
    for rid, (doc_id, q) in HELD.items():
        assert list(_faq_rows(_doc(doc_id))).count(q) == 1, rid
        assert rid not in {r[0] for r in ROWS}


def test_the_review_wording_is_gone_and_the_paid_rows_are_out():
    by_id = {r[0]: r for r in ROWS}
    for rid, needles in GONE.items():
        _, doc_id, q, _ = by_id[rid]
        row = _faq_rows(_doc(doc_id))[q]
        for n in needles:
            assert n not in row, (rid, n)
    first = next(x["a"] for x in _doc("B56")["ai_answers"] if x["q"] == by_id["MAC-08"][2])
    assert first.startswith("The IMF projects China's growth")
    for doc_id, f in pack.concept_files().items():
        d = json.loads(f.read_text(encoding="utf-8"))
        for q in ROUTED_OUT:
            assert q not in _faq_rows(d) and q not in d["questions"], (doc_id, q)


def test_prt16_is_reworded_past_the_answer_guard_and_keeps_its_answer():
    d = _doc("B59")
    rows = _faq_rows(d)
    assert PRT16_OLD not in rows and PRT16_OLD not in d["questions"]
    assert PRT16_NEW in rows and d["questions"].count(PRT16_NEW) == 1
    assert [x["q"] for x in d["ai_answers"]].count(PRT16_NEW) == 1
    assert ANSWER_GUARD.search(PRT16_OLD) and not ANSWER_GUARD.search(PRT16_NEW)
    assert rows[PRT16_NEW].startswith("Moving to cash before a correction")


def test_the_worked_arithmetic_holds():
    f = [100 * 1.1 ** i for i in range(5)]
    pv = sum(x / 1.12 ** (i + 1) for i, x in enumerate(f))
    tv = f[-1] * 1.05 / 0.07
    ptv = tv / 1.12 ** 5
    assert round(f[-1], 2) == 146.41 and round(pv, 2) == 430.77 and round(tv, 2) == 2196.15 and round(ptv, 2) == 1246.15
    assert round(pv + ptv, 2) == 1676.92 and round((pv + ptv - 177) / 10) == 150 and round(ptv / (pv + ptv) * 100, 1) == 74.3
    pv11 = sum(x / 1.11 ** (i + 1) for i, x in enumerate(f)) + f[-1] * 1.05 / 0.06 / 1.11 ** 5
    assert round(pv11) == 1963
    assert round(24 / 400 * 100, 1) == 6.0 and round(24 / 360 * 100, 1) == 6.7
    assert round(60 / 360 * 100, 1) == 16.7 and 300 / 400 == 0.75
