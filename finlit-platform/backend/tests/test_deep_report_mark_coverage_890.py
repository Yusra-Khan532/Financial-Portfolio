"""Task #890 (A14; the coordinator's go of 23 Dec 2026): the deep-report audit warns when a report is really thin on figures that can be linked to
a company's own results filing (learn/sourcemarks.py: the marks are added when the report is served, from the filings FinLit stores, so the
audit counts the figures that CAN take one). The floor comes from the 255 reports measured on 23 Dec 2026 (median 55 such figures; 33% of the
sections that hold figures have one): fewer than MARK_FLOOR_SECTIONS sections AND fewer than MARK_FLOOR_FIGURES figures."""
import importlib.util
import json
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
_spec = importlib.util.spec_from_file_location("deep_report_audit", BACKEND / "scripts" / "deep_report_audit.py")
A = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(A)

FACTS = {"companies": [{"symbol": "HDFCBANK", "name": "HDFC Bank Ltd"}, {"symbol": "ICICIBANK", "name": "ICICI Bank Ltd"}]}


def _doc(*bodies):
    return {"doc_id": "x", "sections": [{"key": f"s{i}", "lead": "", "body_html": b} for i, b in enumerate(bodies)]}


def test_a_report_with_linkable_figures_in_enough_sections_gets_no_warning():
    doc = _doc("<p>HDFC Bank earned net profit of ₹20,700 Cr in Jul–Sep 2026.</p>",
               "<p>ICICI Bank earned net profit of ₹13,000 Cr in Jul–Sep 2026.</p>",
               "<p>The group trades at 12.1× earnings.</p>")
    assert A.mark_coverage(doc, FACTS) == []
    assert A.mark_coverage_stats(doc, FACTS) == {"figure_sections": 3, "sections_with_mark": 2, "markable": 2}


def test_a_really_thin_report_is_warned_with_its_counts_and_the_floor():
    doc = _doc("<p>The group trades at 12.1× earnings.</p>", "<p>Revenue grew 9.4% for the industry.</p>",
               "<p>HDFC Bank earned net profit of ₹20,700 Cr in Jul–Sep 2026.</p>")
    got = A.mark_coverage(doc, FACTS)
    assert len(got) == 1 and got[0].startswith("warn: filing marks:")
    assert "1 figure" in got[0] and "1 of 3 sections" in got[0] and f"fewer than {A.MARK_FLOOR_SECTIONS} sections" in got[0]


def test_a_report_with_none_says_so_plainly():
    got = A.mark_coverage(_doc("<p>The group trades at 12.1× earnings.</p>"), FACTS)
    assert got and "no figure in any of its 1 sections" in got[0] and "only 0" not in got[0]


def test_the_glossary_and_method_notes_are_not_counted():
    doc = _doc("<p>HDFC Bank earned net profit of ₹20,700 Cr in Jul–Sep 2026.</p>")
    doc["sections"][0]["key"] = "gloss"
    assert A.mark_coverage_stats(doc, FACTS) == {"figure_sections": 0, "sections_with_mark": 0, "markable": 0}
    assert A.mark_coverage(doc, FACTS) == []                 # nothing that holds figures: nothing to judge


def test_the_floor_flags_only_the_really_thin_reports_on_main():
    flagged = []
    for f in sorted((BACKEND / "finlit" / "learn" / "data" / "deep").glob("*.json")):
        doc = json.loads(f.read_text())
        facts = json.loads((ROOT / doc["facts"].split("finlit-platform/")[-1]).read_text())
        if A.mark_coverage(doc, facts):
            flagged.append(doc["doc_id"])
    assert len(flagged) <= 8, flagged                          # about 2% of the reports (4 of 255 on 23 Dec 2026), never a broad sweep
    assert "A-I-financial-services--banks" not in flagged
