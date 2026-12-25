"""Task #923 step 1b (A13): an NBFC's quarterly profit and loss in Schedule III Division III, read by rules (finlit/kpireg/nbfc_pl.py) and
tied to the filing's own totals. The filing below is made up for the tests (its rows follow Division III; no figure is any company's)."""
from __future__ import annotations

from datetime import date

from finlit.kpireg import nbfc_pl as N

FILED = date(2026, 10, 25)
HEAD = """XYZ Finance Limited
Statement of Consolidated Unaudited Financial Results for the quarter and six months ended 30 September 2026
(Rs in crore)
Particulars Quarter ended Six months ended Year ended
30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026
"""
ROWS = """Revenue from operations
(i) Interest income 9,000.00 8,700.00 7,600.00 17,700.00 14,900.00 31,000.00
(ii) Fees and commission income 300.00 280.00 250.00 580.00 480.00 1,000.00
(iii) Net gain on fair value changes 100.00 120.00 90.00 220.00 170.00 400.00
(I) Total revenue from operations 9,400.00 9,100.00 7,940.00 18,500.00 15,550.00 32,400.00
(II) Other income 20.00 15.00 10.00 35.00 20.00 60.00
(III) Total income (I+II) 9,420.00 9,115.00 7,950.00 18,535.00 15,570.00 32,460.00
Expenses
(i) Finance costs 3,600.00 3,500.00 3,000.00 7,100.00 5,900.00 12,300.00
(ii) Impairment on financial instruments 1,100.00 1,000.00 800.00 2,100.00 1,500.00 3,400.00
(iii) Employee benefits expenses 900.00 880.00 780.00 1,780.00 1,540.00 3,200.00
(iv) Depreciation, amortisation and impairment 120.00 115.00 100.00 235.00 195.00 410.00
(v) Others expenses 500.00 470.00 420.00 970.00 830.00 1,750.00
(IV) Total expenses 6,220.00 5,965.00 5,100.00 12,185.00 9,965.00 21,060.00
(V) Profit before exceptional items and tax (III-IV) 3,200.00 3,150.00 2,850.00 6,350.00 5,605.00 11,400.00
(VI) Exceptional items - - - - - -
(VII) Profit before tax (V-VI) 3,200.00 3,150.00 2,850.00 6,350.00 5,605.00 11,400.00
(VIII) Tax expense
(1) Current tax 850.00 830.00 760.00 1,680.00 1,500.00 3,000.00
(2) Deferred tax (40.00) (20.00) (30.00) (60.00) (60.00) (100.00)
(IX) Profit for the period (VII-VIII) 2,390.00 2,340.00 2,120.00 4,730.00 4,165.00 8,500.00
"""


def _by(rows):
    return {(r["line"], r["period"]): r for r in rows}


def test_the_division_iii_lines_are_read_and_tax_is_worked_out_from_its_printed_parts():
    rows, checks = N.read([HEAD + ROWS], FILED)
    assert checks == {}
    g = _by(rows)
    want = {"revenue_ops": 9400, "interest_income": 9000, "fee_income": 300, "other_income": 20, "total_income": 9420, "finance_cost": 3600,
            "impairment": 1100, "employee_cost": 900, "depreciation": 120, "total_expenses": 6220, "pbe": 3200, "exceptional": 0, "pbt": 3200,
            "tax": 810, "pat": 2390}
    assert {k: g[(k, "Q2 FY27")]["value"] for k in want} == want
    assert g[("tax", "Q2 FY27")]["derived"] is True and g[("tax", "Q2 FY27")]["quote"] == "current tax + deferred tax"
    assert g[("pat", "Q2 FY27")]["ties"] == ["pat = pbt - tax"] and g[("pat", "Q2 FY27")]["basis"] == "consolidated"
    assert {r["period"] for r in rows} == {"Q2 FY27", "Q1 FY27", "Q2 FY26", "FY26"}
    assert g[("current_tax", "Q2 FY27")]["value"] == 850 and g[("deferred_tax", "Q2 FY27")]["value"] == -40   # FinEdge stores the parts too


def test_a_break_in_any_division_iii_tie_drops_that_quarter():
    bad = (HEAD + ROWS).replace("(IV) Total expenses 6,220.00", "(IV) Total expenses 6,320.00")
    rows, checks = N.read([bad], FILED)
    assert not any(r["period"] == "Q2 FY27" for r in rows) and checks == {"Q2 FY27 consolidated: pbe = total_income - total_expenses does not tie": 1}
    bad = (HEAD + ROWS).replace("(1) Current tax 850.00", "(1) Current tax 950.00")
    rows, checks = N.read([bad], FILED)
    assert not any(r["period"] == "Q2 FY27" for r in rows) and checks == {"Q2 FY27 consolidated: pat = pbt - tax does not tie": 1}


def test_a_printed_tax_total_is_checked_against_its_parts():
    printed = (HEAD + ROWS).replace("(VIII) Tax expense\n", "(VIII) Total tax expense 810.00 810.00 730.00 1,620.00 1,440.00 2,900.00\n")
    rows, checks = N.read([printed], FILED)
    g = _by(rows)
    assert checks == {} and g[("tax", "Q2 FY27")]["derived"] is False
    assert "tax = current + deferred + earlier" in g[("tax", "Q2 FY27")]["ties"]


def test_the_tables_are_in_results_readers_shape_with_finedges_division_iii_fields_in_rupees():
    t = N.nbfc_tables([HEAD + ROWS], filed=FILED)
    assert len(t) == 1 and t[0]["reader"] == "nbfc-pl-1" and t[0]["basis"] == "consolidated" and t[0]["counts"]["labelInferred"] == 0
    q = next(c for c in t[0]["columns"] if c["periodEnd"] == "2026-09-30" and c["kind"] == "Q")
    assert q["row"]["profitLossForPeriod"] == 2390 * 10_000_000 and q["row"]["impairmentOnFinancialInstruments"] == 1100 * 10_000_000
    assert q["row"]["taxExpense"] == 810 * 10_000_000 and q["row"]["deferredTax"] == -40 * 10_000_000
    assert "profitOrLossAttributableToOwners" not in q["row"]                         # consolidated: owners' share not read yet, never copied
    assert q["ties"]["pat = pbt - tax"] is True
