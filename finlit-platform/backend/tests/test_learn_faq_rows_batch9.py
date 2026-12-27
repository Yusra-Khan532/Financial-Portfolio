"""FAQ rows, batch 9 (the coordinator, 27 Dec 2026): questions still "not held" or wrong in run 6 that need an explanation, not new data,
each one FAQ row on an existing Learn page. A two-part question's first sentence answers the part FinLit can and names the part it has no
figure for; it never judges "overvalued" itself. Each is checked as a member meets it: the question once, a first sentence within 45 words
with its subject, no advice words, its facts and sources."""
import html
import json
import re
from pathlib import Path

from finlit.learn import pack

TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-9.md"
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)

REWRITES = [   # older rows that opened on "not held": they now open on what the page holds (the coordinator, 27 Dec 2026)
    ("CTY-CN-03", "B56", "What stimulus has Beijing announced this year, and how big is it?", "The European Commission's Autumn 2026 forecast describes China's growth"),
    ("PEQ-11", "B60", "How have PE returns compared with public markets over 10 and 20 years?", "through a public market equivalent"),
]
ROWS = [
    ("BND-05", "B92", "What is the term premium, and why does it matter now?", "The term premium is the extra yield"),
    ("BNK-11", "B77", "How should you value a bank (P/B against ROE) compared with other companies?", "A bank is usually valued on price to book value (P/B)"),
    ("EDU-08", "B90", "What is opportunity cost, with an investing example?", "Opportunity cost is the value of the alternative"),
    ("MKT-27", "B59", "What is the difference between price-return and total-return indices?", "A price-return index tracks share prices alone"),
    ("PEQ-04", "B60", "What are GPs, LPs, capital calls and distributions?", "the general partner (GP)"),
    ("PEQ-12", "B71", "What are IRR, TVPI, DPI and PME, and why can IRR mislead?", "IRR is a fund's yearly return"),
    ("VCS-08", "B70", "What do liquidation preference, anti-dilution and pro-rata rights mean in a term sheet?", "A liquidation preference sets who is paid first"),
    ("VCS-12", "B70", "What is an ESOP pool, and how big should it be?", "An ESOP pool is the block of shares"),
    ("CUR-19", "B42", "How do interest-rate differences between India and the US affect the rupee?", "Interest-rate differences affect the rupee"),
    ("MAC-19", "B72", "What happens to emerging markets when US bond yields rise?", "When US bond yields rise, emerging markets"),
    ("MAC-21", "B42", "How would oil at $120 a barrel affect inflation and growth?", "Oil at $120 a barrel pushes up prices and slows growth"),
    ("ALT-04", "B60", "What are small and medium REITs and fractional ownership platforms, and how are they regulated?", "Small and medium REITs (SM REITs) are SEBI-registered trusts"),
    ("BNK-16", "B49", "Is my bank deposit insured, and up to how much?", "covered by the Deposit Insurance and Credit Guarantee Corporation (DICGC) up to ₹5 lakh"),
    ("DEA-18", "B93", "How do tender-offer and open-market buybacks differ, and how are they taxed now?", "A tender-offer buyback takes shares from all holders in proportion"),
    ("PFT-18", "B82", "How are dividends, interest and F&O profits taxed?", "Dividends and interest are added to your other income and taxed at your slab rate"),
    ("PFT-20", "B82", "What is tax-loss harvesting, and is it allowed in India?", "Tax-loss harvesting means selling an investment that has fallen in value"),
    ("CUR-09", "B75", "What is the real effective exchange rate (REER), and what does it say about the rupee?", "The real effective exchange rate (REER) is"),
    ("REG-06", "B84", "What is the difference between a SEBI-registered investment adviser and a research analyst?", "A SEBI-registered investment adviser gives advice"),
]
FACTS = {
    "ALT-04": ["at least ₹50 crore and less than ₹500 crore", "as amended up to 15 Oct 2026", "at least ₹10 lakh", "at least 200 unitholders", "regulation 26N"],
    "BNK-16": ["principal and interest together", "same right and capacity", "foreign banks' branches", "within 90 days", "97.4%", "39.7%",
               "(DICGC Annual Report 2025-26)"],
    "DEA-18": ["from 1 Apr 2025 to 31 Jul 2026", "from 1 Aug 2026", "less than 15% of the company's paid-up capital and free reserves",
               "as amended up to 6 Jul 2026", "announced in the Budget of 1 Feb 2026", "about 30% in effect for non-corporate promoters"],
    "PFT-18": ["FinLit's F&O Academy describes F&O gains and losses as generally treated as non-speculative business income",
               "carried forward for up to eight years against business income", "about ₹15,600", "0.05% on futures"],
    "PFT-20": ["FinLit holds no record of India's rules on setting off capital losses", "if the rules allow the set-off", "12.5% above ₹1.25 lakh"],
    "CTY-CN-03": ["FinLit holds no official list of Beijing's stimulus measures or their sizes", "of November 2026", "4.5% in 2026 and 4.4% in 2027"],
    "PEQ-11": ["FinLit holds no official record of that comparison over 10 or 20 years", "such comparisons depend on the index chosen"],
    "CUR-09": ["FinLit shows no REER index for the rupee", "36.1%", "(Federal Reserve H.10)"],
    "REG-06": ["as amended up to 25 Nov 2025", "trading calls are not investment advice", "as amended up to 10 Oct 2026", "1,119", "2,510"],
    "BND-05": ["FinLit has no estimate of it", "about 0.8 points", "but no term premium"],
    "BNK-11": ["(15 − 6) ÷ (12 − 6) = 1.5 times book", "(10 − 6) ÷ (12 − 6) = 0.67 times", "provision coverage ratio"],
    "EDU-08": ["about ₹5.66 lakh against ₹7.01 lakh", "about ₹1.36 lakh before tax"],
    "MKT-27": ["about 11.3% a year", "about 2.6 times", "about 2.9 times"],
    "PEQ-04": ["the limited partners (LPs)", "a capital call is", "J-curve"],
    "PEQ-12": ["an IRR of 100% but a TVPI of only 2.0", "about 11.6% with a TVPI of 3.0", "a TVPI of 1.8 and a DPI of 0.3", "A PME above 1"],
    "VCS-08": ["so ₹20 crore, leaving ₹20 crore", "it takes 25%, ₹50 crore", "Full-ratchet", "falls to 8%"],
    "VCS-12": ["FinLit has no survey of pool sizes", "the investor gets 20%, the pool 10% and the founders 70%", "against 72%"],
    "CUR-19": ["6.00% from 4 Dec 2026", "4.00–4.25% from 9 Dec 2026", "about 1.75 to 2 points", "36.1% more rupees"],
    "MAC-19": ["about ₹1.17 lakh crore in March 2026", "$698.59 bn on 4 Dec 2026"],
    "MAC-21": ["$119.91 in October 2026, against $65.08 a year earlier (PPAC)", "88.7%", "$19.5 bn", "87.5%", "$16 bn", "₹95.51 a dollar",
               "FinLit gives no estimate of the effect on consumer prices or GDP"],
}
SOURCES = {
    "B72": ["Annual Report 2025-26, Chapter 6", "India's foreign exchange reserves, week to 4 Dec 2026 (RBI data)"],
    "B42": ["monthly crude prices and import data"],
    "B49": ["FAQs for depositors"],
    "B60": ["Real Estate Investment Trusts Regulations, 2014, as amended up to 15 Oct 2026"],
    "B84": ["Investment Advisers Regulations, 2013, as amended up to 25 Nov 2025", "Research Analysts Regulations, 2014, as amended up to 10 Oct 2026"],
}
LINKS = {
    "B72": ["Chapter%2006.pdf", "newsonair.gov.in"],
    "B42": ["https://ppac.gov.in"],
    "B49": ["https://www.dicgc.org.in/FAQs"],
    "B84": ["1792127227860.pdf"],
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


def test_two_part_rows_name_what_finlit_has_no_figure_for_in_line_one():
    for rid, needle in (("BND-05", "FinLit has no estimate"), ("VCS-12", "FinLit has no survey")):
        _, doc_id, q, _ = next(r for r in ROWS if r[0] == rid)
        a = next(x for x in _doc(doc_id)["ai_answers"] if x["q"] == q)["a"]
        assert needle in a, rid
    assert "What is the real effective exchange rate (REER), and is the rupee overvalued?" not in _faq_rows(_doc("B75"))   # CUR-09's page question leaves out task #872's valuation label
    for rid in ("CUR-09", "PFT-20"):
        _, doc_id, q, _ = next(r for r in ROWS if r[0] == rid)
        row = _faq_rows(_doc(doc_id))[q]
        assert not re.search(r"\b(over-?valued|under-?valued|fairly valued|attractively valued)\b", q + " " + row, re.I), rid


def test_rewrites_open_on_what_the_page_holds():
    for rid, doc_id, q, _ in REWRITES:
        a = next(x for x in _doc(doc_id)["ai_answers"] if x["q"] == q)["a"]
        assert not re.match(r"(FinLit holds no|China's stimulus measures are not covered)", a), rid
        assert "FinLit holds no official" in a, rid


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
