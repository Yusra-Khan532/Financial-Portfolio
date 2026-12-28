"""FAQ rows, batch 6 (the coordinator, 27 Dec 2026): eleven questions from the general list that explain themselves (a definition, a mechanism
or arithmetic), each one FAQ row on an existing Learn page, each saying what FinLit doesn't hold. Worked examples are on assumed figures.
Each is checked as a member meets it: the question once, a first sentence within 45 words with its subject, no advice words, its facts."""
import html
import json
import re
from pathlib import Path

from finlit.learn import pack

TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-6.md"
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)

REWRITES = []
ROWS = [
    ("PRT-02", "B91", "What is a 60/40 portfolio, and how has it performed over time?", "A 60/40 portfolio keeps 60% of its money in shares"),
    ("PRT-06", "B91", "How correlated are Indian stocks with US stocks, gold and bonds?", "Correlation measures how closely"),
    ("PEQ-11", "B60", "How have PE returns compared with public markets over 10 and 20 years?", "through a public market equivalent"),   # batch 9 rewrite
    ("PEQ-13", "B60", "What is the spread between top-quartile and median PE funds?", "The spread is the gap"),
    ("VCS-11", "B70", "What metrics do investors expect at Series A for a SaaS company?", "No rule sets the metrics"),
    ("VCS-19", "B70", "What returns do VC funds earn, and how skewed are they?", "Venture capital returns are highly skewed"),
    ("ALT-18", "B92", "What are invoice-discounting platforms, and what risks do they carry?", "Invoice-discounting platforms let investors"),
    ("CUR-13", "B87", "How do currency futures on NSE work?", "A currency future is"),
    ("ECO-06", "B54", "Has the euro area entered a technical recession?", "No, not on the latest figures"),
    ("BND-24", "B42", "Do bond markets expect rates to fall over the next year?", "Treasury bill yields rose with term"),
    ("ALT-11", "B87", "What is a central bank digital currency, and how does the e-rupee work?", "A central bank digital currency is"),
]
FACTS = {
    "PRT-02": ["ends at ₹9.0 lakh (₹4.8 lakh + ₹4.2 lakh)", "about ₹0.6 lakh from bonds", "FinLit holds no official record"],
    "PRT-06": ["FinLit hasn't worked out the figures"],
    "PEQ-11": ["public market equivalent"],
    "PEQ-13": ["the spread is 8 points", "FinLit holds no official figure"],
    "VCS-11": ["burn multiple of 1.5 (6 ÷ 4)", "FinLit holds no official survey"],
    "VCS-19": ["gets back ₹235 crore", "FinLit holds no official figure"],
    "ALT-18": ["about 8.3% a year before fees", "FinLit holds no regulator's text"],
    "CUR-13": ["₹500 (1,000 × 0.50)", "FinLit has no copy of the exchange's contract terms"],
    "ECO-06": ["grew 0.4% in Jul–Sep 2026 on the quarter before and 1.3% on a year earlier (Eurostat, 7 Dec 2026)", "two quarters in a row"],
    "BND-24": ["from 6.11% for 91 days to 6.64% for 182 days and 6.75% for 364 days", "6.00% repo rate", "about 5.6% (1.058² ÷ 1.06 − 1)",
               "7.34% the same day (FBIL)", "so this is a reading, not a measure"],
    "ALT-11": ["FinLit holds no RBI text on how"],
}
SOURCES = {"B42": ["Weekly Statistical Supplement, 11 Dec 2026 (Treasury bill yields and the FBIL 10-year par yield to 4 Dec 2026)"]}
LINKS = {}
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
