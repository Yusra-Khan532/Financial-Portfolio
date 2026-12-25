"""Three gaps in the stored-report checks that A12b's writers found (the coordinator, 22 Dec 2026, 21:21 UTC), each a failing test first:

1. a provider D/E on C2's ttm_de list written as a bare ratio ("0.76×") with no debt word beside it was missed (Torrent);
2. an insurer's D/E was flagged only when the insurer was on C2's lists; it is now flagged for every company whose own sector or industry
   data say insurance (ICICI Lombard's 3.52 and New India's 3.16 in sector prose);
3. a live mark whose company or field does not match its sentence (JSW Steel's net debt wrapped in Tata Steel's P/B mark) would be
   overwritten by the nightly fill with the wrong company's figure.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

AUDIT = Path(__file__).resolve().parents[1] / "scripts" / "deep_report_audit.py"


def _audit():
    spec = importlib.util.spec_from_file_location("deep_report_audit_gaps", AUDIT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


LISTS = {"ttm_de_vs_year": [["TORNTPOWER", 0.76, 0.41, "FY26", False]], "neg_equity_de": [], "exact_copies": [], "near_copies": [],
         "unit_years": {}, "one_missing_year": [], "days_over_3650": {}, "days_rev_under_1cr": {}}
FACTS = {"companies": [
    {"symbol": "TORNTPOWER", "name": "Torrent Power Ltd", "basic_industry": "Integrated Power Utilities"},
    {"symbol": "ICICIGI", "name": "ICICI Lombard General Insurance Company Ltd", "basic_industry": "General Insurance"},
    {"symbol": "NIACL", "name": "The New India Assurance Company Ltd", "basic_industry": "General Insurance"},
    {"symbol": "LICI", "name": "Life Insurance Corporation of India", "basic_industry": "Life Insurance", "cls_industry": "Insurance"},
    {"symbol": "TATASTEEL", "name": "Tata Steel Ltd", "basic_industry": "Iron & Steel Products"},
    {"symbol": "JSWSTEEL", "name": "JSW Steel Ltd", "basic_industry": "Iron & Steel Products"},
]}


def _doc(html: str) -> dict:
    return {"sections": [{"key": "bs", "lead": "", "body_html": html}]}


def _faults(*sentences: str):
    return _audit().stored_faults(_doc("<p>" + " ".join(sentences) + "</p>"), FACTS, LISTS)


# ---------------------------------------------------------------------------------------------- 1. a bare provider D/E
def test_a_listed_provider_de_written_as_a_bare_ratio_is_caught():
    assert _faults("Torrent Power carries the most borrowing against its equity in the group, at 0.76×.")
    assert _faults("Torrent Power 0.76×, the highest of the five on the provider's balance-sheet ratio.")
    assert not _faults("Torrent Power stands at 0.76× (the provider's figure, from the latest balance sheet it holds, after March 2026; "
                       "FinLit's own March 2026 balance sheet gives a lower ratio).")


def test_the_same_number_as_another_ratio_is_not_a_de():
    assert not _faults("Torrent Power trades at 0.76× book value.")
    assert not _faults("Torrent Power's P/B is 0.76×.")
    assert not _faults("Torrent Power trades at 0.76× its sales.")
    assert not _faults("Torrent Power's revenue grew 0.76% in the quarter.")


# ---------------------------------------------------------------------------------------------- 2. an insurer's D/E, by its own industry
def test_an_insurers_de_is_flagged_without_any_list():
    lists = dict(LISTS, ttm_de_vs_year=[])          # neither insurer is on C2's lists
    hit = _audit().stored_faults(_doc("<p>Debt to equity reads 3.52 at ICICI Lombard and 3.16 at New India Assurance.</p>"), FACTS, lists)
    assert any("ICICIGI" in h for h in hit) and any("NIACL" in h for h in hit)
    hit = _audit().stored_faults(_doc("<p>Life Insurance Corporation's debt to equity is 0.12.</p>"), FACTS, {})
    assert any("LICI" in h for h in hit)            # cls_industry Insurance, and no lists at all


def test_an_insurers_de_said_to_be_not_meaningful_passes_and_other_ratios_are_free():
    lists = dict(LISTS, ttm_de_vs_year=[])
    a = _audit()
    assert not a.stored_faults(_doc("<p>Debt to equity is not meaningful for an insurer, so it is not compared for ICICI Lombard.</p>"), FACTS, lists)
    assert not a.stored_faults(_doc("<p>ICICI Lombard trades at 6.2× book and New India Assurance at 1.1×.</p>"), FACTS, lists)
    assert not a.stored_faults(_doc("<p>Tata Steel's debt to equity is 0.95.</p>"), FACTS, lists)     # not an insurer, not listed


def test_an_insurers_de_column_is_flagged():
    lists = dict(LISTS, ttm_de_vs_year=[])
    tbl = ("<table><tr><th>Company</th><th>P/B</th><th>D/E</th></tr><tr><td>New India Assurance</td><td>1.1×</td><td>3.16</td></tr>"
           "<tr><td>Tata Steel</td><td>2.0×</td><td>0.95</td></tr></table>")
    hit = _audit().stored_faults(_doc(tbl), FACTS, lists)
    assert any("NIACL" in h for h in hit) and not any("TATASTEEL" in h for h in hit)
    tbl_dash = tbl.replace("<td>3.16</td>", "<td>–</td>")
    assert not _audit().stored_faults(_doc(tbl_dash), FACTS, lists)


# ---------------------------------------------------------------------------------------------- 3. a live mark that is not its sentence's
def _lv(sym: str, field: str, text: str) -> str:
    return f'<span class="lv" data-lv="c:{sym}:{field}:1">{text}</span>'


def test_a_live_mark_of_another_company_or_another_field_is_flagged():
    a = _audit()
    wrong = _doc(f"<p>JSW Steel's net debt was ₹{_lv('TATASTEEL', 'pb', '76,312')} Cr at March 2026.</p>")
    assert a.live_mark_faults(wrong, FACTS)
    other_co = _doc(f"<p>JSW Steel trades at {_lv('TATASTEEL', 'pb', '2.4')}× book.</p>")
    assert a.live_mark_faults(other_co, FACTS)
    other_field = _doc(f"<p>Tata Steel's net debt was ₹{_lv('TATASTEEL', 'pb', '76,312')} Cr.</p>")
    assert a.live_mark_faults(other_field, FACTS)


def test_a_live_mark_that_matches_its_sentence_or_column_passes():
    a = _audit()
    ok = _doc(f"<p>Tata Steel trades at {_lv('TATASTEEL', 'pb', '2.0')}× book and {_lv('TATASTEEL', 'pe_ttm', '24.1')}× earnings; "
              f"JSW Steel is worth ₹{_lv('JSWSTEEL', 'market_cap', '2,51,000')} Cr.</p>")
    assert a.live_mark_faults(ok, FACTS) == []
    tbl = (f"<table><tr><th>Company</th><th>P/E</th><th>P/B</th></tr><tr><td>Tata Steel</td><td>{_lv('TATASTEEL', 'pe_ttm', '24.1')}×</td>"
           f"<td>{_lv('TATASTEEL', 'pb', '2.0')}×</td></tr></table>")
    assert a.live_mark_faults(_doc(tbl), FACTS) == []
    swapped = tbl.replace("<th>P/E</th><th>P/B</th>", "<th>P/B</th><th>P/E</th>")
    assert a.live_mark_faults(_doc(swapped), FACTS)
    wrong_row = tbl.replace("<td>Tata Steel</td>", "<td>JSW Steel</td>")
    assert a.live_mark_faults(_doc(wrong_row), FACTS)


def test_the_audit_reports_the_new_checks():
    a = _audit()
    doc = {"id": "X", "sections": [{"key": "bs", "lead": "", "body_html": f"<p>JSW Steel's net debt was ₹{_lv('TATASTEEL', 'pb', '76,312')} Cr.</p>"}]}
    assert a.live_mark_faults(doc, FACTS)
    assert "live_mark_faults" in Path(AUDIT).read_text(encoding="utf-8").split("def audit", 1)[-1] or \
        "live_mark_faults(doc, facts)" in Path(AUDIT).read_text(encoding="utf-8")


def test_the_house_pe_written_as_a_bare_multiple_passes_but_not_beside_book():
    a = _audit()
    assert a.live_mark_faults(_doc(f"<p>Tata Steel trades at {_lv('TATASTEEL', 'pe_ttm', '24.1')}× and JSW Steel at "
                                   f"{_lv('JSWSTEEL', 'pe_ttm', '31.0')}×.</p>"), FACTS) == []
    assert a.live_mark_faults(_doc(f"<p>Tata Steel trades at {_lv('TATASTEEL', 'pe_ttm', '2.0')}× book.</p>"), FACTS)


def test_a_copied_quarter_said_to_be_not_held_is_handled():
    """A12b, 22 Dec 2026: the fact builder blanks a copied quarter, so a report that says FinLit holds no result for it, and leaves the
    company out of the sums, has named the copy; a sentence about another period still needs the note."""
    lists = dict(LISTS, ttm_de_vs_year=[], exact_copies=[["TATASTEEL", "quarterly pl", "Jun 2026", "Jun 2024"]])
    a = _audit()
    ok = "Tata Steel is left out of the sums: FinLit holds no Apr–Jun 2026 result for it."
    assert not a.stored_faults(_doc(f"<p>{ok}</p>"), FACTS, lists)
    assert a.stored_faults(_doc("<p>Tata Steel's Apr–Jun 2026 revenue was its highest.</p>"), FACTS, lists)
    assert a.stored_faults(_doc("<p>FinLit holds no Jan–Mar 2026 result for Tata Steel, and its Apr–Jun 2026 revenue rose.</p>"), FACTS, lists)
