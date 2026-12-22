"""The coordinator's data-quality sweep of 22 Dec 2026: a deep report never quotes a company's figure that C2's fault lists mark as wrong
without the handling agreed for its class (scripts/deep_report_audit.py, stored_faults()).

    ttm_de_vs_year      the provider's D/E carries the two-period note ("the provider's figure, from the latest balance sheet it holds ...")
    insurer D/E         not quoted at all for an insurer, or quoted only with "not meaningful for an insurer"
    neg_equity_de       says negative equity; a negative ratio is never shown as a plain ratio
    exact/near copies   a copied period is named as a copy (identical, repeats, same figures) wherever its figures or change are quoted
    unit_years          a unit-faulted year is named as such wherever a figure of that year is quoted
    one_missing_year    a growth rate across the gap names the gap
    days_*              receivable or inventory days of a listed company are not quoted
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

AUDIT = Path(__file__).resolve().parents[1] / "scripts" / "deep_report_audit.py"


def _audit():
    spec = importlib.util.spec_from_file_location("deep_report_audit_sf", AUDIT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


LISTS = {
    "ttm_de_vs_year": [["VEDL", 2.37, 0.54, "FY26", False], ["ICICIGI", 3.52, 0.0, "FY26", False]],
    "neg_equity_de": [["NDTV", -19.27]],
    "exact_copies": [["TIMKEN", "quarterly pl", "Mar 2026", "Mar 2025"], ["DHANUKA", "yearly pl", "FY26", "FY25"]],
    "near_copies": [],
    "unit_years": {"LOTUSCHO": ["FY22"]},
    "one_missing_year": [["NMDC", "2024-03-31", "2026-03-31"]],
    "days_over_3650": {"POLOHOTEL": ["FY26"]},
    "days_rev_under_1cr": {},
}
FACTS = {"companies": [
    {"symbol": "VEDL", "name": "Vedanta Ltd", "basic_industry": "Diversified Metals"},
    {"symbol": "ICICIGI", "name": "ICICI Lombard General Insurance Company Ltd", "basic_industry": "General Insurance"},
    {"symbol": "NDTV", "name": "New Delhi Television Ltd", "basic_industry": "TV Broadcasting & Software Production"},
    {"symbol": "TIMKEN", "name": "Timken India Ltd", "basic_industry": "Abrasives & Bearings"},
    {"symbol": "DHANUKA", "name": "Dhanuka Agritech Ltd", "basic_industry": "Pesticides & Agrochemicals"},
    {"symbol": "LOTUSCHO", "name": "Lotus Chocolate Company Ltd", "basic_industry": "Packaged Foods"},
    {"symbol": "NMDC", "name": "NMDC Ltd", "basic_industry": "Industrial Minerals"},
    {"symbol": "POLOHOTEL", "name": "Polo Hotels Ltd", "basic_industry": "Hotels & Resorts"},
]}


def _doc(*sentences: str) -> dict:
    return {"sections": [{"key": "bs", "lead": "", "body_html": "<p>" + " ".join(sentences) + "</p>"}]}


def _hits(*sentences: str):
    return _audit().stored_faults(_doc(*sentences), FACTS, LISTS)


def test_a_provider_de_without_the_two_period_note_is_flagged_and_with_it_passes():
    assert _hits("Vedanta's debt is 2.37 times its equity, the highest here.")
    assert not _hits("Vedanta's debt is 2.37 times its equity (the provider's figure, from the latest balance sheet it holds, after March 2026; "
                     "FinLit's own March 2026 balance sheet gives a far lower ratio).")


def test_an_insurers_de_is_not_quoted_even_with_the_note():
    assert _hits("Debt to equity runs to 3.52 at ICICI Lombard (the provider's figure, from the latest balance sheet it holds).")
    assert not _hits("Debt to equity is not meaningful for an insurer, so it is not compared for ICICI Lombard.")


def test_a_negative_equity_ratio_says_negative_equity():
    assert _hits("New Delhi Television's debt to equity reads −19.27.")
    assert not _hits("New Delhi Television's equity is negative, so its debt to equity reads −19.27 and carries no meaning.")


def test_a_copied_period_quoted_without_naming_the_copy_is_flagged():
    assert _hits("Jan–Mar 2026 was the strongest quarter for Timken India (revenue ₹1,090 Cr).")
    assert not _hits("Timken India's Jan–Mar 2026 quarter repeats its Jan–Mar 2025 figures exactly, so no change is read from it.")
    assert _hits("Dhanuka Agritech's FY26 revenue was ₹2,035 Cr.")
    assert not _hits("Dhanuka Agritech's FY25 and FY26 years read the same in FinLit's data.")


def test_a_unit_faulted_year_is_named():
    assert _hits("Lotus Chocolate's FY22 revenue was ₹22 Cr.")
    assert not _hits("Lotus Chocolate's FY22 figures carry a unit fault in FinLit's data and are not used.")


def test_growth_across_a_missing_year_names_the_gap():
    assert _hits("NMDC's revenue grew 7.1% a year over five years.")
    assert not _hits("NMDC's yearly series skips FY25, so its five-year growth is not given.")


def test_days_of_a_listed_company_are_never_quoted():
    assert _hits("Polo Hotels' receivable days were 4,200.")
    assert not _hits("Polo Hotels' revenue was ₹1 Cr.")
    assert not _hits("Wonderla Holidays and Polo Hotels are the smallest.")      # "Holidays" is not "days"


def test_a_company_not_in_the_lists_or_not_named_is_never_flagged():
    assert not _hits("Hindustan Zinc's debt is 0.08 times its equity.")
    assert not _hits("The median debt is 0.3 times equity.")


def test_the_loader_reads_c2s_lists():
    lists = _audit().fault_lists()
    assert {"ttm_de_vs_year", "neg_equity_de", "exact_copies", "unit_years", "one_missing_year"} <= set(lists)
    assert any(r[0] == "VEDL" for r in lists["ttm_de_vs_year"])


def test_a_name_inside_another_name_or_word_is_not_the_company():
    facts = {"companies": FACTS["companies"] + [{"symbol": "NSLNISP", "name": "NMDC Steel Ltd", "basic_industry": "Iron & Steel"},
                                                 {"symbol": "WSI", "name": "W S Industries (India) Ltd", "basic_industry": "Civil Construction"}]}
    lists = dict(LISTS, days_over_3650={"WSI": ["FY26"]})
    a = _audit()
    assert not a.stored_faults(_doc("NMDC Steel and SG Mart grew 30% a year over five years."), facts, lists)
    assert not a.stored_faults(_doc("FinLit's data hold no cash-flow statements or receivable days yet."), facts, lists)


def test_a_unit_year_of_another_company_in_the_sentence_is_not_this_companys():
    assert not _hits("The thinnest margins were Lotus Chocolate (2.6%) and Godrej Agrovet, whose margin fell to 5.6% in FY22.")


def test_a_name_that_is_also_a_groups_name_needs_the_full_name():
    facts = {"companies": FACTS["companies"] + [{"symbol": "GICRE", "name": "General Insurance Corporation of India", "basic_industry": "General Insurance"}]}
    lists = dict(LISTS, ttm_de_vs_year=[["GICRE", 2.09, 0.0, "FY26", False]])
    a = _audit()
    assert not a.stored_faults(_doc("New India Assurance (General Insurance) wrote premium of ₹12,601 Cr, D/E 2.09 across the group."), facts, lists)
    assert a.stored_faults(_doc("General Insurance Corporation of India carries debt of 2.09 times equity."), facts, lists)


def test_a_percent_or_a_non_de_column_never_matches_a_de_figure():
    facts = {"companies": FACTS["companies"] + [{"symbol": "GICRE", "name": "General Insurance Corporation of India", "basic_industry": "General Insurance"}]}
    lists = dict(LISTS, ttm_de_vs_year=[["GICRE", 2.09, 0.0, "FY26", False]])
    table = ("<table><tr><th>Company</th><th>Revenue ₹ Cr</th><th>Change</th></tr>"
             "<tr><td>General Insurance Corporation of India</td><td>12,601</td><td>+2.1%</td></tr></table>")
    doc = {"sections": [{"key": "quarter", "lead": "", "body_html": table}]}
    assert not _audit().stored_faults(doc, facts, lists)
    de_table = ("<table><tr><th>Company</th><th>Debt / equity</th></tr>"
                "<tr><td>General Insurance Corporation of India</td><td>2.09</td></tr></table>")
    assert _audit().stored_faults({"sections": [{"key": "bs", "lead": "", "body_html": de_table}]}, facts, lists)
    assert not _audit().stored_faults(_doc("General Insurance Corporation of India's premium rose 2.1% and its debt is low."), facts, lists)


def test_a_list_of_insurers_ratios_after_a_de_word_is_still_caught():
    facts = {"companies": FACTS["companies"] + [{"symbol": "HDFCLIFE", "name": "HDFC Life Insurance Company Ltd", "basic_industry": "Life Insurance"}]}
    lists = dict(LISTS, ttm_de_vs_year=[["HDFCLIFE", 0.71, 0.17, "FY26", False]])
    assert _audit().stored_faults(_doc("FinLit's debt-to-equity ratio for them differs from a manufacturer's: LIC 0.18, SBI Life 0.36, HDFC Life 0.71."), facts, lists)
