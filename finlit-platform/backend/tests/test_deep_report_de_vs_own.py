"""A stored debt-to-equity that disagrees with the company's own stored statements of the same year (A3-even-2's finding, checked by
A3-odd-2, 23 Dec 2026; a new class for C2's fault lists, key "de_vs_statements": [symbol, stored D/E, own D/E, year]). Such a ratio is never
quoted as a plain figure: the sentence says it disagrees with FinLit's own balance sheet, or the report gives the own-statement ratio instead.

Fixtures are the five companies found on 23 Dec (stored screener D/E against borrowings over total equity in FinLit's stored statements):
MPS 0.00 against 0.07 (FY26); Kokuyo Camlin 0.00 against 0.08; Repro India 0.02 against 0.47; NDTV −19.27 with equity positive in every
stored year (1.45 in FY26); Navneet Education 0.02 against 0.10 (FY25; its FY26 statements carry a unit slip).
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


LISTS = {"de_vs_statements": [["MPSLTD", 0.0, 0.07, "FY26"], ["KOKUYOCMLN", 0.0, 0.08, "FY26"], ["REPRO", 0.02, 0.47, "FY26"],
                              ["NDTV", -19.27, 1.45, "FY26"], ["NAVNETEDUL", 0.02, 0.10, "FY25"]]}
FACTS = {"companies": [
    {"symbol": "MPSLTD", "name": "MPS Ltd", "basic_industry": "Printing & Publication"},
    {"symbol": "KOKUYOCMLN", "name": "Kokuyo Camlin Ltd", "basic_industry": "Stationary"},
    {"symbol": "REPRO", "name": "Repro India Ltd", "basic_industry": "Printing & Publication"},
    {"symbol": "NDTV", "name": "New Delhi Television Ltd", "basic_industry": "TV Broadcasting & Software Production"},
    {"symbol": "NAVNETEDUL", "name": "Navneet Education Ltd", "basic_industry": "Printing & Publication"},
]}


def _faults(html: str, lists=LISTS):
    return _audit().stored_faults({"sections": [{"key": "bs", "lead": "", "body_html": html}]}, FACTS, lists)


def test_a_stored_de_that_disagrees_with_the_own_statements_is_flagged():
    assert any("REPRO" in h for h in _faults("<p>Repro India's debt to equity is 0.02, among the lowest here.</p>"))
    assert any("KOKUYOCMLN" in h for h in _faults("<p>Kokuyo Camlin carries no debt (debt to equity 0.00).</p>"))
    assert any("NDTV" in h for h in _faults("<p>New Delhi Television's debt to equity reads −19.27.</p>"))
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
