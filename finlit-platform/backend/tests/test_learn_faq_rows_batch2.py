"""FAQ rows, batch 2 (the coordinator, 27 Dec 2026): seven more questions from the general list, each one FAQ row on an existing Learn page.
The rules come from SEBI's own texts read 27 Dec 2026 (Portfolio Managers Regulations 2020 and 2026, AIF Regulations, the master circular for
non-convertible securities, the Securities Contracts (Regulation) Rules, the Master Circular for Mutual Funds) and the Federal Reserve's implementation note of 9 Dec 2026. Each row is checked as a
member meets it: the heading in the member's words, a first sentence under 40 words with its subject, no advice words, its facts, and the
source listed on the page."""
import html
import json
import re
from pathlib import Path

from finlit.learn import pack

TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-2.md"
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)

ROWS = [
    ("ALT-12", "B60", "What is the minimum investment for PMS and AIFs in India?", "₹50 lakh for a portfolio management service"),
    ("BND-19", "B92", "What are the risks of buying bonds on online bond platforms?", "The main risks on an online bond platform"),
    ("REG-08", "B93", "What is the minimum public shareholding rule, and who is exempt?", "keep at least 25% of its shares with the public"),
    ("BND-16", "B92", "How do perpetual bonds (AT1) work, and what happened in past write-downs?", "AT1 (Additional Tier 1) bonds are"),
    ("CBK-13", "B42", "What is quantitative tightening, and how fast is the Fed shrinking its balance sheet?", "the Fed is not shrinking its balance sheet now"),
    ("PRT-04", "B91", "What are the core-and-satellite and bucket approaches to building a portfolio?", "Core-and-satellite puts"),
    ("PRT-18", "B59", "What behavioural biases hurt investors most, and how do I spot them?", "Behavioural biases are"),
]
FACTS = {
    "ALT-12": ["regulation 23(2), as amended up to 3 Sep 2025", "regulation 10(c), as amended up to 15 Oct 2026", "₹25 lakh",
               "accredited investor", "From 1 Apr 2027", "regulation 16(3)", "(PRIM) with a ₹25 lakh minimum (regulation 33)"],
    "BND-19": ["Since November 2022", "registered as a stock broker", "request-for-quote platform", "clearing corporation",
               "15 Oct 2025, chapter XXI", "Unlisted bonds may not be offered"],
    "REG-08": ["has 12 months to restore it", "two years", "three", "rule 19A(6), as amended up to 13 Mar 2026", "above ₹1,600 crore",
               "five years above that up to ₹1 lakh crore"],
    "BND-16": ["100 years after issue", "more than 10% of such bonds from one issuer", "or 5% for one issuer", "Class III",
               "FinLit holds no official account of past write-downs"],
    "CBK-13": ["9 Dec 2026, effective 10 Dec", "roll over at auction all principal", "reinvest all principal from its agency securities into Treasury bills",
               "up to 3 years", "The size of the Fed's balance sheet is in its weekly release, which FinLit's world calendar lists"],
    "PRT-18": ["the five-year rise of 50.2% shrinks to 11.3%"],
}
SOURCES = {
    "B60": ["Portfolio Managers Regulations, 2020, amended up to 3 Sep 2025, regulation 23(2)",
            "Portfolio Managers Regulations, 2026 (in force from 1 Apr 2027), regulations 16(3) and 33",
            "Alternative Investment Funds Regulations, 2012, amended up to 15 Oct 2026, regulation 10(c)"],
    "B93": ["Securities Contracts (Regulation) Rules, 1957, last amended 13 Mar 2026, rules 19(2)(b) and 19A"],
    "B42": ["Implementation Note, 9 Dec 2026 (domestic policy directive effective 10 Dec 2026)"],
    "B92": ["paras 5.5.3, 6.18.17, 10.4.2 and 13.1 item 9", "Master circular for non-convertible securities, 15 Oct 2025, chapter XXI"],
}
LINKS = {
    "B60": ["aug-2026/1786956716890.pdf", "oct-2026/1791802492923.pdf", "oct-2026/1792668513871.pdf"],
    "B93": ["mar-2026/1774870117708.pdf"],
    "B92": ["mar-2026/1774024028162.pdf", "oct-2025/1760532257519.pdf"],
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
        if doc_id == "B59":  # the page's own subject, the market's best days
            row = row.replace("10 best days", "")
        assert not ADVICE.search(row), (rid, ADVICE.search(row).group(0))
    assert "Neither is a SEBI category or a FinLit suggestion" in _faq_rows(_doc("B91"))[ROWS[5][2]]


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
            assert f"https://www.sebi.gov.in/sebi_data/attachdocs/{u}" in _src(doc_id), (doc_id, u)
    assert "https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a1.htm" in _src("B42")


def test_the_texts_file_lists_every_row():
    t = TEXTS.read_text(encoding="utf-8")
    for rid, _, q, _ in ROWS:
        assert f"## {rid}: {q}" in t, rid
    assert t.count("\n## ") == len(ROWS)
