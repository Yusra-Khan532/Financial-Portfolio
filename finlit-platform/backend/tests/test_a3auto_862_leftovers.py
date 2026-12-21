"""Task #862 (A3-auto), for the coordinator, 21 Dec 2026: the deep report audit fails a report on any template text left unrendered.
A3-even-2 found `{pe("SIGNPOST")}` in a written report and the audit let it through (backend/scripts/deep_report_audit.py leftovers()).
The check runs for every report: the sessions' (scripts/deep_report_audit.py) and the pipeline's (learn/autowrite/audit.py runs the same)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import deep_report_audit as A  # noqa: E402

DEEP = Path(__file__).resolve().parents[1] / "finlit" / "learn" / "data" / "deep"


def _doc(body: str, **more) -> dict:
    return {"doc_id": "A-I-x", "sections": [dict({"key": "money", "title": "t", "lead": "", "body_html": body}, **more)]}


@pytest.mark.parametrize("left", [
    '<p>The leaders trade at {pe("SIGNPOST")} times earnings.</p>',      # the one A3-even-2 found
    "<p>The median P/E is {median_pe}.</p>",
    "<p>Revenue rose to {{g.revenue|cr}} in the quarter.</p>",              # a handle the renderer never filled
    "<p>The quarter's margin was 12.4%.}}</p>",
    "<p>TODO: the second paragraph on deposits.</p>",
    "<p>Net profit XXX in the quarter.</p>",
    "<p>&lt;placeholder for the chart&gt;</p>",
    "<p><placeholder></placeholder></p>",
])
def test_template_text_left_unrendered_fails_the_report(left):
    errs = A.leftovers(_doc(left))
    assert errs and all(e.startswith("error: unrendered template text") and "sections.body_html" in e for e in errs)


def test_it_is_found_in_every_part_of_the_report_not_only_the_body():
    assert A.leftovers(_doc("<p>Fine.</p>", lead="{lead_line}"))
    assert A.leftovers({"doc_id": "A-I-x", "sections": [], "faq": [{"q": "Why?", "a": "{{g.answer}}"}]})


def test_a_company_whose_symbol_looks_like_a_placeholder_word_passes():
    # SIGNPOST is Signpost India's NSE symbol: a link to it and its name are not template text, nor a word that merely contains "todo"
    ok = ('<p><a class="kd-lk2" href="/stocks/SIGNPOST">Signpost India</a> and Todos Medical, '
          'with figures in <span class="lv" data-lv="c:SIGNPOST:pe">22.1×</span>.</p>')
    assert A.leftovers(_doc(ok)) == []


def test_no_merged_report_has_template_text_left():
    hits = {p.name: A.leftovers(json.loads(p.read_text(encoding="utf-8"))) for p in sorted(DEEP.glob("*.json"))}
    assert len(hits) >= 100 and {k: v for k, v in hits.items() if v} == {}
