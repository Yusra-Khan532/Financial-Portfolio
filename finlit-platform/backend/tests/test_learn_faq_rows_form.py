"""The coordinator's form rule (27 Dec 2026): AI-CONTENT's FAQ rows are also shown as an answer, away from their page, so none points at its
page: no "this page", no "here", no "above" or "below" used as a pointer ("(above)", "the table above shows", "the industries above,").
"Above" and "below" as comparisons stay ("above 75%", "falls below the line"). Every row in every batch's row test is read."""
import html
import json
import re
from pathlib import Path

from finlit.learn import pack

TESTS = Path(__file__).resolve().parent
POINTER = re.compile(
    r"\bthis page\b|\bhere\b|\((?:above|below)\)"
    r"|\b(?:above|below)\b(?=\s*[).,;:]|\s+(?:show|shows|give|gives|fared|are|is|which)\b)"
    r"|\b(?:listed|worked out|shown|set out) (?:above|below)\b", re.I)
ROW = re.compile(r'\("([A-Z]+(?:-[A-Z]+)?-\d+)", "(B\d+)", (?:"((?:[^"\\]|\\.)*)"|\'((?:[^\'\\]|\\.)*)\')')


def _rows():
    out = []
    for f in sorted(TESTS.glob("test_learn_faq_rows_batch*.py")):
        out += [(a, b, c or d) for a, b, c, d in ROW.findall(f.read_text(encoding="utf-8"))]
    return out


def _answer(doc_id, q):
    d = json.loads(pack.concept_files()[doc_id].read_text(encoding="utf-8"))
    body = next(s for s in d["sections"] if s["key"] == "faq")["body_html"]
    for qq, a in re.findall(r"<summary>(.*?)</summary><div>(.*?)</div></details>", body, re.S):
        if html.unescape(qq) == q:
            return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", a)).split())
    raise AssertionError((doc_id, q))


def test_every_batch_row_is_read():
    assert len(_rows()) >= 53


def test_no_row_points_at_its_page():
    bad = []
    for rid, doc_id, q in _rows():
        m = POINTER.search(_answer(doc_id, q))
        if m:
            bad.append((rid, m.group(0)))
    assert not bad, bad


def test_comparisons_are_not_pointers():
    for ok in ["a stake above 75%, in", "falls below the line joining", "rises above its 200-day average", "though below their record."]:
        assert not POINTER.search(ok), ok
    for no in ["the table above shows", "fees (above) come", "the industries above, while", "on this page", "figure here."]:
        assert POINTER.search(no), no
