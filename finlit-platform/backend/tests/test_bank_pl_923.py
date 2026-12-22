"""Task #923 step 1b (A13): a bank's quarterly profit and loss read by rules from its own results filing (finlit/kpireg/bank_pl.py), every
figure tied to the filing's own totals. The filings below are made up for the tests (their rows follow SEBI's results format for banks; no
figure is any bank's)."""
from __future__ import annotations

import time
from datetime import date

from finlit.kpireg import bank_pl as P

FILED = date(2026, 10, 18)
HEAD = """ABC Bank Limited
Standalone Unaudited Financial Results for the quarter and half year ended September 30, 2026
(Rs in crore)
Particulars Quarter ended Half year ended Year ended
30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026
Unaudited Unaudited Unaudited Unaudited Unaudited Audited
"""
ROWS = """1. Interest earned (a)+(b)+(c)+(d) 10,000.00 9,800.00 9,000.00 19,800.00 17,800.00 37,000.00
(a) Interest/discount on advances/bills 7,500.00 7,300.00 6,700.00 14,800.00 13,200.00 27,600.00
(b) Income on investments 2,000.00 2,000.00 1,900.00 4,000.00 3,800.00 7,800.00
(c) Interest on balances with Reserve Bank of India and other inter bank funds 300.00 300.00 250.00 600.00 500.00 1,000.00
(d) Others 200.00 200.00 150.00 400.00 300.00 600.00
2. Other income 1,500.00 1,400.00 1,300.00 2,900.00 2,500.00 5,400.00
3. Total income (1+2) 11,500.00 11,200.00 10,300.00 22,700.00 20,300.00 42,400.00
4. Interest expended 6,000.00 5,900.00 5,400.00 11,900.00 10,700.00 22,200.00
5. Operating expenses (i)+(ii) 2,500.00 2,450.00 2,300.00 4,950.00 4,500.00 9,300.00
(i) Employees cost 1,200.00 1,150.00 1,100.00 2,350.00 2,150.00 4,400.00
(ii) Other operating expenses 1,300.00 1,300.00 1,200.00 2,600.00 2,350.00 4,900.00
6. Total expenditure (4+5) (excluding provisions and contingencies) 8,500.00 8,350.00 7,700.00 16,850.00 15,200.00 31,500.00
7. Operating profit before provisions and contingencies (3-6) 3,000.00 2,850.00 2,600.00 5,850.00 5,100.00 10,900.00
8. Provisions (other than tax) and contingencies 600.00 550.00 700.00 1,150.00 1,300.00 2,500.00
9. Exceptional items - - - - - -
10. Profit / (Loss) from ordinary activities before tax (7-8-9) 2,400.00 2,300.00 1,900.00 4,700.00 3,800.00 8,400.00
11. Tax expense 600.00 580.00 480.00 1,180.00 960.00 2,110.00
12. Net Profit / (Loss) from ordinary activities after tax (10-11) 1,800.00 1,720.00 1,420.00 3,520.00 2,840.00 6,290.00
13. Extraordinary items (net of tax expense) - - - - - -
14. Net Profit / (Loss) for the period (12-13) 1,800.00 1,720.00 1,420.00 3,520.00 2,840.00 6,290.00
15. Paid-up equity share capital (Face value Rs 2 each) 1,000.00 1,000.00 1,000.00 1,000.00 1,000.00 1,000.00
"""


def _by(rows):
    return {(r["line"], r["period"], r["basis"]): r for r in rows}


def test_every_line_of_the_bank_format_is_read_for_three_quarters_and_the_year_and_ties():
    rows, checks = P.read([HEAD + ROWS], FILED)
    assert checks == {}
    g = _by(rows)
    q = ("Q2 FY27", "standalone")
    want = {"interest_earned": 10000, "other_income": 1500, "total_income": 11500, "interest_expended": 6000, "opex": 2500, "employee_cost": 1200,
            "total_expenditure": 8500, "operating_profit": 3000, "provisions": 600, "exceptional": 0, "pbt": 2400, "tax": 600, "pat": 1800,
            "net_profit": 1800, "nii": 4000}
    assert {k: g[(k,) + q]["value"] for k in want} == want
    assert g[("nii",) + q]["derived"] is True and g[("pat",) + q]["derived"] is False and g[("exceptional",) + q]["quote"].startswith("9. Exceptional")
    assert g[("pbt",) + q]["ties"] == ["pbt = operating_profit - provisions - exceptional"]
    assert {r["period"] for r in rows} == {"Q2 FY27", "Q1 FY27", "Q2 FY26", "FY26"}          # the half years are neither quarters nor years
    assert g[("pat", "FY26", "standalone")]["period_kind"] == "year" and g[("pat", "Q1 FY27", "standalone")]["period_kind"] == "quarter"
    assert g[("pat",) + q]["page"] == 1 and g[("pat",) + q]["unit_printed"] == "crore" and g[("pat",) + q]["period_end"] == date(2026, 9, 30)
    assert not any(r["line"] == "share_capital" for r in rows)                          # not a P&L line


def test_a_figure_that_breaks_a_tie_drops_that_quarter_whole_and_says_which_tie():
    bad = (HEAD + ROWS).replace("10. Profit / (Loss) from ordinary activities before tax (7-8-9) 2,400.00", "10. Profit / (Loss) from ordinary activities "
                                                                                                       "before tax (7-8-9) 2,500.00")
    rows, checks = P.read([bad], FILED)
    assert not any(r["period"] == "Q2 FY27" for r in rows) and any(r["period"] == "Q1 FY27" for r in rows)
    assert checks == {"Q2 FY27 standalone: pbt = operating_profit - provisions - exceptional does not tie": 1}


def test_lakh_and_thousand_units_are_converted_to_crore_and_whole_number_rounding_is_tolerated():
    lakh = HEAD.replace("(Rs in crore)", "(Rs in lakh)") + ROWS.replace(".00", "")
    rows, checks = P.read([lakh], FILED)
    g = _by(rows)
    assert g[("pat", "Q2 FY27", "standalone")]["value"] == 18.0 and g[("pat", "Q2 FY27", "standalone")]["unit_printed"] == "lakh"
    rounded = (HEAD + ROWS).replace("3. Total income (1+2) 11,500.00", "3. Total income (1+2) 11,500.01")
    assert any(r["period"] == "Q2 FY27" for r in P.read([rounded], FILED)[0])          # a rounding difference of one paisa ties


def test_no_unit_no_dates_or_a_short_row_is_dropped_and_counted():
    rows, checks = P.read([HEAD.replace("(Rs in crore)", "") + ROWS], FILED)
    assert rows == [] and checks == {"unit not clear": 1}
    assert P.read([ROWS], FILED) == ([], {"no column dates": 1})
    short = (HEAD + ROWS).replace("2. Other income 1,500.00 1,400.00 1,300.00 2,900.00 2,500.00 5,400.00", "2. Other income 1,500.00 1,400.00")
    rows, checks = P.read([short], FILED)
    assert rows == [] and checks == {"other_income: 2 figures for 6 columns": 1}


def test_standalone_and_consolidated_are_kept_apart_with_their_own_basis():
    cons = HEAD.replace("Standalone", "Consolidated") + ROWS.replace("1,800.00 1,720.00", "1,850.00 1,720.00").replace(
        "12. Net Profit / (Loss) from ordinary activities after tax (10-11) 1,850.00", "12. Net Profit / (Loss) from ordinary activities after tax (10-11) 1,850.00")
    cons = cons.replace("11. Tax expense 600.00", "11. Tax expense 550.00")
    rows, _ = P.read([HEAD + ROWS, cons], FILED)
    g = _by(rows)
    assert g[("pat", "Q2 FY27", "standalone")]["value"] == 1800 and g[("pat", "Q2 FY27", "consolidated")]["value"] == 1850
    assert g[("pat", "Q2 FY27", "consolidated")]["page"] == 2


def test_a_table_running_over_two_pages_takes_its_dates_from_the_earlier_page():
    first, second = ROWS.split("8. Provisions")
    rows, checks = P.read([HEAD + first, "8. Provisions" + second], FILED)
    g = _by(rows)
    assert checks == {} and g[("pat", "Q2 FY27", "standalone")]["page"] == 2 and g[("interest_earned", "Q2 FY27", "standalone")]["page"] == 1


def test_a_march_quarter_gives_the_quarter_and_both_years():
    head = HEAD.replace("for the quarter and half year ended September 30, 2026", "for the quarter and year ended March 31, 2027").replace(
        "30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026", "31.03.2027 31.12.2026 31.03.2026 31.03.2027 31.03.2026")
    body = "\n".join(" ".join(ln.split()[:-1]) if ln and ln[0].isdigit() or ln.startswith("(") else ln for ln in ROWS.splitlines())
    rows, checks = P.read([head + body], date(2027, 4, 25))
    assert {r["period"] for r in rows} == {"Q4 FY27", "Q3 FY27", "Q4 FY26", "FY27", "FY26"} and checks == {}


def test_a_hostile_line_is_read_in_linear_time():
    t = time.perf_counter()
    P.read([HEAD + "1. Interest earned " + "1,0 " * 100_000, HEAD + "14. Net Profit " + "(" * 50_000], FILED)
    assert time.perf_counter() - t < 2.0


def test_label_variants_rbi_abbreviated_and_the_parts_tie_when_all_are_printed():
    v = (HEAD + ROWS).replace("Interest on balances with Reserve Bank of India and other inter bank funds", "Interest on balances with RBI and other inter-bank funds")
    rows, checks = P.read([v], FILED)
    g = _by(rows)
    assert checks == {} and "interest_earned = (a)+(b)+(c)+(d)" in g[("interest_earned", "Q2 FY27", "standalone")]["ties"]
    broken = v.replace("(d) Others 200.00 200.00", "(d) Others 900.00 200.00")
    rows, checks = P.read([broken], FILED)
    assert not any(r["period"] == "Q2 FY27" for r in rows) and checks == {"Q2 FY27 standalone: interest_earned = (a)+(b)+(c)+(d) does not tie": 1}


def test_the_tables_are_in_results_readers_shape_with_finedges_bank_fields_in_rupees():
    t = P.bank_tables([HEAD + ROWS], filed=FILED)
    assert len(t) == 1 and t[0]["reader"] == "bank-pl-1" and t[0]["unit"] == "crore" and t[0]["counts"] == {"kept": 17 * 4, "dropped": 0, "labelInferred": 0, "labelInferredBy": {"layout": 0, "ties": 0}}   # 17 FinEdge fields x 4 columns
    q = next(c for c in t[0]["columns"] if c["periodEnd"] == "2026-09-30" and c["kind"] == "Q")
    cr = 10_000_000
    assert q["row"]["interestEarned"] == 10000 * cr and q["row"]["expenditureExcludingProvisions"] == 8500 * cr
    assert q["row"]["provisionsForLoanLoss"] == 600 * cr and q["row"]["profitLossForThePeriod"] == 1800 * cr
    assert q["row"]["revenueOnInvestments"] == 2000 * cr and q["row"]["profitOrLossAttributableToOwners"] == 1800 * cr   # standalone: owners = all
    assert q["lines"]["nii"]["value"] == 4000.0 and q["lines"]["nii"]["derived"] is True and "operatingProfit" not in q["row"]   # derived, never in the FinEdge row
    assert {c["kind"] for c in t[0]["columns"]} == {"Q", "FY"}
    bad = (HEAD + ROWS).replace("11. Tax expense 600.00", "11. Tax expense 700.00")
    t = P.bank_tables([bad], filed=FILED)
    assert t[0]["counts"]["dropped"] == 1 and "pat = pbt - tax" in t[0]["dropped"][0]["reason"]


def test_the_table_lists_its_labelled_rows_in_order_and_takes_the_previous_filings_list_without_needing_it():
    t = P.bank_tables([HEAD + ROWS], known=["interestEarned"], filed=FILED)[0]
    assert t["labelled"][:3] == ["interestEarned", "interestOrDiscountOnAdvancesOrBills", "revenueOnInvestments"]
    assert t["labelled"][-1] == "profitLossForThePeriod" and t["counts"]["labelInferredBy"] == {"layout": 0, "ties": 0}
