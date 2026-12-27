"""B53, the US economy (the coordinator, 27 Dec 2026): CTY-US-01 / its own question "Is the US economy slowing, and which data show it?" now
opens with the answer and its figures, not "The US figures point in different directions."; ECO-14 "Why are US payroll numbers revised so
often?" gets its own FAQ row, from the BLS release of 4 Dec 2026 (its note on why monthly figures are revised, and the revisions it made).
No fact changes in the rewritten row."""
import html
import json
import re

from finlit.learn import pack

Q1 = "Is the US economy slowing, and which data show it?"
Q2 = "Why are US payroll numbers revised so often?"


def _doc():
    return json.loads(pack.concept_files()["B53"].read_text(encoding="utf-8"))


def _rows(d):
    body = next(s for s in d["sections"] if s["key"] == "faq")["body_html"]
    return {html.unescape(q): " ".join(html.unescape(re.sub(r"<[^>]+>", " ", a)).split())
            for q, a in re.findall(r"<summary>(.*?)</summary><div>(.*?)</div></details>", body, re.S)}


def _short(d, q):
    hit = [x for x in d["ai_answers"] if x["q"] == q]
    assert len(hit) == 1, q
    return hit[0]["a"]


def test_the_slowing_question_opens_with_its_answer_and_figures():
    d = _doc()
    row = _rows(d)[Q1]
    assert not row.startswith("The US figures point in different directions")
    first = _short(d, Q1)
    assert row.startswith(first) and len(first.split()) <= 45
    assert first.startswith("Not clearly: real GDP grew at an annual rate of 4.3%") and "(−6,000)" in first
    for fact in ["4.3% in Jul–Sep 2026", "2.2% in Apr–Jun", "BEA, 23 Dec 2026", "revised down by 78,000 together",
                 "4.0% against 4.5% a year earlier", "BLS, 4 Dec 2026"]:
        assert fact in row, fact


def test_the_payroll_revisions_question_has_its_own_row():
    d = _doc()
    assert d["questions"].count(Q2) == 1
    row = _rows(d)[Q2]
    first = _short(d, Q2)
    assert row.startswith(first) and len(first.split()) <= 45
    assert first.startswith("US payroll numbers are revised because")
    for fact in ["more reports arrive", "recalculates seasonal factors", "revised down by 57,000, from +60,000 to +3,000",
                 "by 21,000, from +165,000 to +144,000", "78,000 lower than first reported", "What to watch:"]:
        assert fact in row, fact
    assert not re.search(r"\b(this page|here|above|below)\b", row)
    assert not re.search(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", row, re.I)
    src = next(s for s in d["sections"] if s["key"] == "src")["body_html"]
    assert "https://www.bls.gov/news.release/empsit.nr0.htm" in src
