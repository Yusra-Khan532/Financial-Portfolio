"""FAQ rows, batch 1 (the coordinator, 27 Dec 2026): 15 questions from the general list, each answered by one FAQ row on the Learn page where
it belongs, with no new page. Each row is checked where a member meets it: the FAQ heading in the member's words, the short answer FinLit AI
quotes (the row's first sentence, under 40 words, with its subject), no advice words, and the SEBI text a rule rests on listed in the page's
sources."""
import html
import json
import re
from pathlib import Path

from finlit.learn import pack

TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-1.md"
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)

# id, page, the member's question, and a phrase the first sentence must carry (its subject)
ROWS = [
    ("EDU-20", "B42", "What is the difference between monetary and fiscal policy?", "Monetary policy is"),
    ("PRT-16", "B59", "What happens to returns if an investor moves to cash before a correction instead of keeping the money in the market?", "Moving to cash before a correction"),
    ("PRT-07", "B91", "Am I over-concentrated if one stock is 30% of my portfolio?", "One stock at 30%"),
    ("REG-07", "B44", "What must a listed company disclose to the exchange, and how fast (LODR)?", "A listed company must tell the stock exchanges"),
    ("BND-04", "B92", "Why do bond prices fall when yields rise?", "A bond's price falls when yields rise"),
    ("PEQ-02", "B60", "How does a leveraged buyout create returns (debt, growth, multiple expansion)?", "A leveraged buyout makes money"),
    ("PEQ-16", "B93", "Why do PE-backed IPOs often see large block sales after the lock-in ends?", "Block sales come after a lock-in ends"),
    ("TRD-09", "B94", "What is the max-pain level for this expiry, and does it matter?", "Max pain is"),
    ("TRD-13", "B94", "What is the futures premium (basis) on the Nifty, and what does it signal?", "The futures premium, or basis, is"),
    ("PFT-11", "B69", "Why do advisers prefer term insurance to endowment or ULIP plans?", "all of a term plan's premium buys life cover"),
    ("VCS-07", "B70", "What is a SAFE or a convertible note, and how does it convert?", "A SAFE (simple agreement for future equity)"),
    ("EDU-23", "B87", "What is the impossible trinity in international economics?", "The impossible trinity says"),
    ("EDU-22", "B66", "What is comparative advantage, and why do countries trade?", "Comparative advantage means"),
    ("PRT-09", "B67", "Why do correlations rise in a crisis?", "Correlations rise in a crisis because"),
    ("PEQ-05", "B60", "What are continuation funds and secondaries, and why are they growing?", "A continuation fund is"),
]
# The SEBI text each rule rests on, as the page's source list names it.
SOURCES = {
    "B44": ["LODR Regulations, 2015, amended up to 22 Jan 2026, regulations 30(6) and 33"],
    "B91": ["Master Circular for Mutual Funds, 20 Mar 2026, para 13.1"],
    "B93": ["amended up to 21 Mar 2026, regulations 16 and 17 (lock-in)"],
}
# Facts in the rows, as SEBI's texts and the page's own figures give them.
FACTS = {
    "REG-07": ["30 minutes after the board meeting", "three hours", "12 hours", "24 hours", "within 45 days of each quarter's end"],
    "PEQ-16": ["locked in for six months from allotment", "at least six months from their purchase", "for 18 months"],
    "PRT-07": ["10% of net assets", "index funds, ETFs or sector and thematic schemes"],
    "PRT-16": ["rose 50.2%", "only 11.3% without its 10 best days", "fell 10.2% without its 20 best"],
    "BND-04": ["about ₹99.07", "(₹107 ÷ 1.08)"],
    "PEQ-02": ["about 3.3 times", "₹400 crore comes from profit growth", "₹200 crore from debt paid down", "₹150 crore from the higher multiple"],
    "TRD-13": ["about 24,118", "about 118 points"],
    "VCS-07": ["₹480 a share and the cap ₹400", "25,000 shares"],
}


def _doc(doc_id):
    return json.loads(pack.concept_files()[doc_id].read_text(encoding="utf-8"))


def _text(h):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", h)).split())


def _faq_rows(d):
    body = next(s for s in d["sections"] if s["key"] == "faq")["body_html"]
    return {_text(q): _text(a) for q, a in re.findall(r"<summary>(.*?)</summary><div>(.*?)</div></details>", body, re.S)}


def test_each_row_is_one_faq_on_an_existing_page():
    files = pack.concept_files()
    for rid, doc_id, q, _ in ROWS:
        assert doc_id in files, rid
        d = _doc(doc_id)
        assert list(_faq_rows(d)).count(q) == 1, rid
        assert d["questions"].count(q) == 1, rid
        assert [x["q"] for x in d["ai_answers"]].count(q) == 1, rid
    # No new page: every row sits on one of the 13 pages already on main, and each holds its earlier FAQ rows too.
    assert len({r[1] for r in ROWS}) == 13
    assert all(len(_faq_rows(_doc(doc_id))) >= 2 for doc_id in {r[1] for r in ROWS})


def test_the_short_answer_is_the_first_sentence_with_its_subject():
    for rid, doc_id, q, subject in ROWS:
        d = _doc(doc_id)
        a = next(x for x in d["ai_answers"] if x["q"] == q)
        row = _faq_rows(d)[q]
        assert row.startswith(a["a"]), rid
        assert a["a"].endswith("."), rid
        assert len(a["a"].split()) <= 40, (rid, len(a["a"].split()))
        assert subject in a["a"], rid
        assert a["src"].endswith("› Questions people ask · FinLit"), rid
        assert "What to watch:" in row, rid


def test_no_advice_words_in_the_rows():
    for rid, doc_id, q, _ in ROWS:
        row = _faq_rows(_doc(doc_id))[q]
        if doc_id == "B59":  # the page's own subject, the market's best days
            row = row.replace("best days", "").replace("10 best", "").replace("20 best", "")
        assert not ADVICE.search(row), (rid, ADVICE.search(row).group(0))
    # "describe, never advise": the term-insurance row says FinLit doesn't choose
    assert "FinLit doesn't say which to choose" in _faq_rows(_doc("B69"))[ROWS[9][2]]


def test_the_rows_carry_their_facts_and_sources():
    by_id = {r[0]: r for r in ROWS}
    for rid, needles in FACTS.items():
        _, doc_id, q, _ = by_id[rid]
        row = _faq_rows(_doc(doc_id))[q]
        for n in needles:
            assert n in row, (rid, n)
    for doc_id, needles in SOURCES.items():
        src = _text(next(s for s in _doc(doc_id)["sections"] if s["key"] == "src")["body_html"])
        for n in needles:
            assert n in src, (doc_id, n)
    raw = next(s for s in _doc("B91")["sections"] if s["key"] == "src")["body_html"]
    assert "https://www.sebi.gov.in/sebi_data/attachdocs/mar-2026/1774024028162.pdf" in raw
    # What FinLit doesn't hold is said, not guessed
    assert "FinLit holds no official figure on the size of the secondary market" in _faq_rows(_doc("B60"))[ROWS[14][2]]
    assert "FinLit holds no official text on that" in _faq_rows(_doc("B70"))[ROWS[10][2]]


def test_the_texts_file_lists_every_row():
    t = TEXTS.read_text(encoding="utf-8")
    for rid, doc_id, q, _ in ROWS:
        assert f"## {rid}: {q}" in t, rid
    assert t.count("\n## ") == len(ROWS)


def test_the_pack_still_loads_every_page():
    keys = pack.keys()
    assert len(keys) > 500
    for doc_id in {r[1] for r in ROWS}:
        assert pack.doc(doc_id, "quick") is not None, doc_id
