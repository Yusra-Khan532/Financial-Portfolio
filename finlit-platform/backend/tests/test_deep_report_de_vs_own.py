"""A stored debt-to-equity that disagrees with the company's own stored statements of the same year (A3-even-2's finding, checked by
A3-odd-2, 23 Dec 2026; a new class for C2's fault lists, key "de_vs_statements": [symbol, stored D/E, own D/E, year]). Such a ratio is never
quoted as a plain figure: the sentence says it disagrees with FinLit's own balance sheet, or the report gives the own-statement ratio instead.

Fixtures are from C2's list of 23 Dec (live read of every stored report): MPS 0.00 against 0.07 (FY26); Kokuyo Camlin 0.00 against 0.08;
Repro India 0.02 against 0.47; Inventurus Knowledge Solutions 1.74 against 0.23; Navneet Education 0.02 against 0.10 (FY25; its FY26
statements carry a unit slip). NDTV, first suspected, is not one: its losses since March exceed its March equity, so the negative ratio is right.
A company with no borrowings row ("own_de_unknown_no_borrowings_row") has an unknown own D/E, never "no debt".
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

AUDIT = Path(__file__).resolve().parents[1] / "scripts" / "deep_report_audit.py"


def _audit():
    spec = importlib.util.spec_from_file_location("deep_report_audit_devsown", AUDIT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


LISTS = {"own_de_unknown_no_borrowings_row": [["VMARCIND", 0.99, "FY26"]], "de_equals_earlier_year": [["REPRO", 0.02, "FY25"]],
         "de_vs_statements": [["MPSLTD", 0.0, 0.07, "FY26"], ["KOKUYOCMLN", 0.0, 0.08, "FY26"], ["REPRO", 0.02, 0.47, "FY26"],
                              ["IKS", 1.74, 0.23, "FY26"], ["NAVNETEDUL", 0.02, 0.10, "FY25"]]}
FACTS = {"companies": [
    {"symbol": "MPSLTD", "name": "MPS Ltd", "basic_industry": "Printing & Publication"},
    {"symbol": "KOKUYOCMLN", "name": "Kokuyo Camlin Ltd", "basic_industry": "Stationary"},
    {"symbol": "REPRO", "name": "Repro India Ltd", "basic_industry": "Printing & Publication"},
    {"symbol": "IKS", "name": "Inventurus Knowledge Solutions Ltd", "basic_industry": "IT Enabled Services"},
    {"symbol": "VMARCIND", "name": "V Marc India Ltd", "basic_industry": "Cables - Electricals"},
    {"symbol": "NAVNETEDUL", "name": "Navneet Education Ltd", "basic_industry": "Printing & Publication"},
]}


def _faults(html: str, lists=LISTS):
    return _audit().stored_faults({"sections": [{"key": "bs", "lead": "", "body_html": html}]}, FACTS, lists)


def test_a_stored_de_that_disagrees_with_the_own_statements_is_flagged():
    assert any("REPRO" in h for h in _faults("<p>Repro India's debt to equity is 0.02, among the lowest here.</p>"))
    assert any("KOKUYOCMLN" in h for h in _faults("<p>Kokuyo Camlin carries no debt (debt to equity 0.00).</p>"))
    assert any("IKS" in h for h in _faults("<p>Inventurus Knowledge Solutions, at 1.74 times, is the most indebted of the 15 largest.</p>"))
    tbl = "<table><tr><th>Company</th><th>D/E</th></tr><tr><td>Navneet Education</td><td>0.02</td></tr></table>"
    assert any("NAVNETEDUL" in h for h in _faults(tbl))


def test_the_disagreement_said_or_the_own_ratio_passes():
    assert not _faults("<p>Repro India's stored debt to equity of 0.02 disagrees with FinLit's own March 2026 balance sheet, "
                       "where borrowings are 0.47 times equity.</p>")
    assert not _faults("<p>On FinLit's own March 2026 balance sheet, Repro India's borrowings are 0.47 times its equity.</p>")
    assert not _faults("<p>MPS had borrowings of ₹40 Cr against equity of ₹596 Cr at March 2026.</p>")


def test_a_company_not_on_the_list_or_another_ratio_is_never_flagged():
    assert not _faults("<p>Repro India trades at 0.02× its sales.</p>")
    assert not _faults("<p>Repro India's debt to equity is 0.02.</p>", lists={})


def test_a_stale_ratio_may_be_named_as_the_earlier_years():
    assert not _faults("<p>Repro India's stored debt to equity, 0.02, is its FY25 figure, a stale ratio.</p>")


def test_a_company_without_a_borrowings_row_is_never_called_debt_free():
    assert any("VMARCIND" in h for h in _faults("<p>V Marc India has no debt.</p>"))
    assert any("VMARCIND" in h for h in _faults("<p>V Marc India's borrowings were ₹0.00 Cr at March 2026.</p>"))
    assert not _faults("<p>V Marc India's statements hold no borrowings line, so its own debt to equity is not known.</p>")


def test_the_loader_reads_the_de_lists_beside_the_fault_lists(tmp_path, monkeypatch):
    a = _audit()
    (tmp_path / "a.json").write_text('{"neg_equity_de": [["NDTV", -19.27]]}', encoding="utf-8")
    (tmp_path / "b.json").write_text('{"de_vs_statements": [["REPRO", 0.02, 0.47, "FY26"]]}', encoding="utf-8")
    monkeypatch.setattr(a, "FAULT_LISTS", tmp_path / "a.json")
    monkeypatch.setattr(a, "FAULT_LISTS_DE", tmp_path / "b.json")
    got = a.fault_lists()
    assert got["neg_equity_de"] == [["NDTV", -19.27]] and got["de_vs_statements"] == [["REPRO", 0.02, 0.47, "FY26"]]
    monkeypatch.setattr(a, "FAULT_LISTS_DE", tmp_path / "missing.json")
    assert "de_vs_statements" not in a.fault_lists()


def test_the_own_statement_ratio_from_cs_list_is_a_known_figure_for_the_reports_own_companies(monkeypatch):
    """The sweep gives the own-statement D/E beside the stored one; the number audit accepts it from C2's dated D/E list, only for a company
    in the report's own fact file (another company's ratio stays unknown)."""
    a = _audit()
    monkeypatch.setattr(a, "fault_lists", lambda: {"de_vs_statements": [["ELGIRUBCO", 1.92, 4.13, "FY26"], ["OTHER", 0.5, 7.77, "FY26"]]})
    facts = {"companies": [{"symbol": "ELGIRUBCO", "name": "Elgi Rubber Company Ltd"}]}
    doc = {"sections": [{"key": "bs", "lead": "", "body_html": "<p>Elgi Rubber carries 1.92 times equity (stored figure, against 4.13 on "
                                                             "FinLit's own March 2026 balance sheet).</p>"}]}
    assert not [b for b in a.audit_numbers(doc, facts) if "4.13" in b]
    doc["sections"][0]["body_html"] = "<p>Another company's own ratio is 7.77.</p>"
    assert [b for b in a.audit_numbers(doc, facts) if "7.77" in b]


def test_a_net_debt_multiple_or_the_start_of_a_decimal_is_not_the_stored_de():
    """23 Dec 2026, from the sweep: a stored 0.00 matched the 0 of "0.2× EBITDA", and Coforge's 0.25 (as 0.2) matched MphasiS's net
    debt of 0.2 times a year's operating profit in a sentence that also names Coforge."""
    lists = {"de_vs_statements": [["COFORGE", 0.25, 0.04, "FY26"], ["FRACTAL", 0.0, 0.09, "FY26"]]}
    facts = {"companies": [{"symbol": "COFORGE", "name": "Coforge Ltd"}, {"symbol": "FRACTAL", "name": "Fractal Analytics Ltd"}]}
    a = _audit()
    run = lambda h: a.stored_faults({"sections": [{"key": "bs", "lead": "", "body_html": h}]}, facts, lists)
    assert not run("<p>Fractal Analytics (net debt 0.2× EBITDA) follows.</p>")
    assert not run("<p>MphasiS's net debt was 0.2 times a year's operating profit, while Coforge still held more cash than debt.</p>")
    assert run("<p>Coforge's debt to equity is 0.25.</p>")
    assert run("<p>Fractal Analytics carries no debt: debt to equity 0.00.</p>")
