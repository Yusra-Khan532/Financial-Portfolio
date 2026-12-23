"""Task #923 step 1b (A13): an insurer's quarterly results read by rules from its own results filing (finlit/kpireg/insurer_pl.py), in IRDAI's
life and general insurer formats, every figure tied to the filing's own totals. The filings below are made up for the tests (their rows follow
IRDAI's formats for a listed insurer's results; no figure is any insurer's)."""
from __future__ import annotations

import time
from datetime import date

from finlit.kpireg import insurer_pl as I

FILED = date(2026, 10, 18)
HEAD = """XYZ Life Insurance Company Limited
Statement of Standalone Unaudited Results for the quarter and half year ended September 30, 2026
(Rs in lakh)
Particulars Three months ended Half year ended Year ended
30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026
Unaudited Unaudited Unaudited Unaudited Unaudited Audited
"""
GHEAD = HEAD.replace("XYZ Life Insurance", "XYZ General Insurance").replace("(Rs in lakh)", "(Rs in crore)")
LIFE = """POLICYHOLDERS' A/C
1 Gross premium income 22,000.00 20,460.00 19,360.00 42,460.00 37,620.00 85,800.00
(a) First Year Premium 4,000.00 3,720.00 3,520.00 7,720.00 6,840.00 15,600.00
(b) Renewal Premium 11,000.00 10,230.00 9,680.00 21,230.00 18,810.00 42,900.00
(c) Single Premium 7,000.00 6,510.00 6,160.00 13,510.00 11,970.00 27,300.00
2 Net premium income 21,500.00 19,995.00 18,920.00 41,495.00 36,765.00 83,850.00
3 Income from investments (Net) 2,100.00 1,953.00 1,848.00 4,053.00 3,591.00 8,190.00
4 Other income 100.00 93.00 88.00 193.00 171.00 390.00
5 Transfer of funds from Shareholders' A/c 90.00 83.70 79.20 173.70 153.90 351.00
6 Total (2 to 5) 23,790.00 22,124.70 20,935.20 45,914.70 40,680.90 92,781.00
7 Commission on
(a) First Year Premium 1,300.00 1,209.00 1,144.00 2,509.00 2,223.00 5,070.00
(b) Renewal Premium 180.00 167.40 158.40 347.40 307.80 702.00
(c) Single Premium 1,150.00 1,069.50 1,012.00 2,219.50 1,966.50 4,485.00
8 Net Commission 2,630.00 2,445.90 2,314.40 5,075.90 4,497.30 10,257.00
9 Operating Expenses related to insurance business (a+b): 2,240.00 2,083.20 1,971.20 4,323.20 3,830.40 8,736.00
(a) Employees remuneration and welfare expenses 1,040.00 967.20 915.20 2,007.20 1,778.40 4,056.00
(b) Other operating expenses 1,200.00 1,116.00 1,056.00 2,316.00 2,052.00 4,680.00
10 Expenses of Management (8+9) 4,870.00 4,529.10 4,285.60 9,399.10 8,327.70 18,993.00
11 Provisions for doubtful debts (including bad debts written off) - - - - - -
12 Provisions for diminution in value of investments (50.00) (46.50) (44.00) (96.50) (85.50) (195.00)
13 Goods and Services tax on charges 9.00 8.37 7.92 17.37 15.39 35.10
14 Provision for taxes 38.00 35.34 33.44 73.34 64.98 148.20
15 Benefits Paid (Net) 10,500.00 9,765.00 9,240.00 20,265.00 17,955.00 40,950.00
16 Change in actuarial liability 8,133.00 7,563.69 7,157.04 15,696.69 13,907.43 31,718.70
17 Total (10+11+12+13+14+15+16) 23,500.00 21,855.00 20,680.00 45,355.00 40,185.00 91,650.00
18 Surplus/Deficit (6-17) 290.00 269.70 255.20 559.70 495.90 1,131.00
19 Appropriations
(a) Transferred to Shareholders A/c 275.00 255.75 242.00 530.75 470.25 1,072.50
(b) Funds for Future Appropriations 15.00 13.95 13.20 28.95 25.65 58.50
SHAREHOLDERS' A/C
20 Transfer from Policyholders' Account 275.00 255.75 242.00 530.75 470.25 1,072.50
21 Total income under Shareholders' Account 733.00 681.69 645.04 1,414.69 1,253.43 2,858.70
(a) Investment Income 410.00 381.30 360.80 791.30 701.10 1,599.00
(b) Other income 48.00 44.64 42.24 92.64 82.08 187.20
22 Expenses other than those related to insurance business 102.00 94.86 89.76 196.86 174.42 397.80
23 Transfer of funds to Policyholders A/c 90.00 83.70 79.20 173.70 153.90 351.00
24 Provisions for doubtful debts (including write off) - - - - - -
25 Provisions for diminution in value of investments (2.00) (1.86) (1.76) (3.86) (3.42) (7.80)
26 Profit/ (loss) before tax 543.00 504.99 477.84 1,047.99 928.53 2,117.70
27 Provisions for tax 19.00 17.67 16.72 36.67 32.49 74.10
28 Profit/ (loss) after tax and before Extraordinary items 524.00 487.32 461.12 1,011.32 896.04 2,043.60
29 Extraordinary Items (Net of tax expenses) - - - - - -
30 Profit/ (loss) after tax and extraordinary items 524.00 487.32 461.12 1,011.32 896.04 2,043.60
31 Paid up equity share capital 21,000.00 21,000.00 21,000.00 21,000.00 21,000.00 21,000.00
"""
GENERAL = """OPERATING RESULTS
1 Gross Premiums Written 7,400.00 7,030.00 6,660.00 14,430.00 12,950.00 28,120.00
2 Net Premium written 5,600.00 5,320.00 5,040.00 10,920.00 9,800.00 21,280.00
3 Premium Earned (Net) 5,200.00 4,940.00 4,680.00 10,140.00 9,100.00 19,760.00
4 Income from investments (net) 800.00 760.00 720.00 1,560.00 1,400.00 3,040.00
5 Other income 12.00 11.40 10.80 23.40 21.00 45.60
6 Total income (3 to 5) 6,012.00 5,711.40 5,410.80 11,723.40 10,521.00 22,845.60
7 Commissions & Brokerage (net) 950.00 902.50 855.00 1,852.50 1,662.50 3,610.00
8 Operating Expenses related to insurance business (a+b): 610.00 579.50 549.00 1,189.50 1,067.50 2,318.00
(a) Employees' remuneration and welfare expenses 300.00 285.00 270.00 585.00 525.00 1,140.00
(b) Other operating expenses 310.00 294.50 279.00 604.50 542.50 1,178.00
9 Premium Deficiency - - - - - -
10 Incurred Claims (a+b): 3,950.00 3,752.50 3,555.00 7,702.50 6,912.50 15,010.00
(a) Claims Paid 3,600.00 3,420.00 3,240.00 7,020.00 6,300.00 13,680.00
(b) Change in Outstanding Claims (Incl. IBNR/IBNER) 350.00 332.50 315.00 682.50 612.50 1,330.00
11 Total Expense (7+8+9+10) 5,510.00 5,234.50 4,959.00 10,744.50 9,642.50 20,938.00
12 Underwriting Profit/(Loss): (3-11) (310.00) (294.50) (279.00) (604.50) (542.50) (1,178.00)
13 Provisions for doubtful debts (including bad debts written off) - - - - - -
14 Provisions for diminution in value of investments - - - - - -
15 Operating Profit/(loss): (6-11) 502.00 476.90 451.80 978.90 878.50 1,907.60
16 Appropriations
(a) Transfer to Profit and Loss A/c 502.00 476.90 451.80 978.90 878.50 1,907.60
(b) Transfer to reserves - - - - - -
NON-OPERATING RESULTS
17 Income in shareholders' account (a+b+c): 837.00 795.15 753.30 1,632.15 1,464.75 3,180.60
(a) Transfer from Policyholders' Fund 502.00 476.90 451.80 978.90 878.50 1,907.60
(b) Income from investments 330.00 313.50 297.00 643.50 577.50 1,254.00
(c) Other income 5.00 4.75 4.50 9.75 8.75 19.00
18 Expenses other than those related to insurance business 40.00 38.00 36.00 78.00 70.00 152.00
19 Provisions for doubtful debts (including bad debts written off) - - - - - -
20 Provisions for diminution in value of investments 3.00 2.85 2.70 5.85 5.25 11.40
21 Total Expense(s) 43.00 40.85 38.70 83.85 75.25 163.40
22 Profit / (Loss) before extraordinary items 794.00 754.30 714.60 1,548.30 1,389.50 3,017.20
23 Extraordinary Items - - - - - -
24 Profit/ (loss) before tax 794.00 754.30 714.60 1,548.30 1,389.50 3,017.20
25 Provision for tax 198.50 188.57 178.65 387.07 347.38 754.30
26 Profit / (loss) after tax 595.50 565.72 535.95 1,161.22 1,042.12 2,262.90
"""


def _by(rows):
    return {(r["line"], r["period"], r["basis"]): r for r in rows}


def test_a_life_insurers_two_accounts_are_read_for_three_quarters_and_the_year_and_every_total_ties():
    rows, checks = I.read([HEAD + LIFE], FILED)
    assert checks == {}
    g = _by(rows)
    q = ("Q2 FY27", "standalone")
    want = {"gross_premium": 220.0, "net_premium": 215.0, "inv_income": 21.0, "other_income": 1.0, "from_sh": 0.9, "total_income": 237.9,
            "net_commission": 26.3, "opex": 22.4, "eom": 48.7, "prov_dd": 0.0, "prov_dim": -0.5, "benefits": 105.0, "change_liab": 81.33,
            "total_expenses": 235.0, "surplus": 2.9, "to_sh": 2.75, "ffa": 0.15, "sh_from_ph": 2.75, "sh_income": 7.33, "sh_inv": 4.1,
            "sh_other": 0.48, "sh_exp": 1.02, "sh_to_ph": 0.9, "sh_dim": -0.02, "pbt": 5.43, "tax": 0.19, "pat_before": 5.24, "pat": 5.24}
    assert {k: g[(k,) + q]["value"] for k in want} == want                       # lakh read and kept in Rs crore
    assert {r["period"] for r in rows} == {"Q2 FY27", "Q1 FY27", "Q2 FY26", "FY26"}
    assert g[("pat", "FY26", "standalone")]["value"] == 20.436 and g[("pat", "FY26", "standalone")]["period_kind"] == "year"
    assert "surplus = total_income - total_expenses" in g[("surplus",) + q]["ties"] and "surplus = to shareholders + funds for future appropriation" in g[("surplus",) + q]["ties"]
    assert g[("pbt",) + q]["ties"] == ["pbt = sh_income - expenses - to policyholders - provisions"]
    assert g[("sh_other",) + q]["quote"].startswith("(b) Other income") and g[("other_income",) + q]["quote"].startswith("4 Other income")
    assert g[("total_income",) + q]["quote"].startswith("6 Total income") and g[("total_expenses",) + q]["quote"].startswith("17 Total expenses")


def test_a_general_insurers_operating_and_non_operating_results_are_read_and_tie():
    rows, checks = I.read([GHEAD + GENERAL], FILED)
    assert checks == {}
    g = _by(rows)
    q = ("Q2 FY27", "standalone")
    want = {"gross_written": 7400.0, "net_written": 5600.0, "premium_earned": 5200.0, "inv_income": 800.0, "other_income": 12.0, "total_income": 6012.0,
            "net_commission": 950.0, "opex": 610.0, "premium_deficiency": 0.0, "incurred": 3950.0, "claims_paid": 3600.0, "change_os": 350.0,
            "total_expenses": 5510.0, "underwriting": -310.0, "operating_profit": 502.0, "to_pl": 502.0, "sh_income": 837.0, "sh_from_ph": 502.0,
            "sh_inv": 330.0, "sh_other": 5.0, "sh_exp": 40.0, "sh_dim": 3.0, "sh_total_exp": 43.0, "pbe": 794.0, "pbt": 794.0, "tax": 198.5, "pat": 595.5}
    assert {k: g[(k,) + q]["value"] for k in want} == want
    assert g[("underwriting",) + q]["ties"] == ["underwriting = premium_earned - total_expenses"]
    assert set(g[("pbt",) + q]["ties"]) == {"pbt = pbe - extraordinary", "pbt = sh_income - sh_total_exp - extraordinary"}
    assert {r["period"] for r in rows} == {"Q2 FY27", "Q1 FY27", "Q2 FY26", "FY26"}


def test_a_column_whose_total_does_not_tie_is_dropped_whole_with_the_tie_named():
    bad = LIFE.replace("18 Surplus/Deficit (6-17) 290.00", "18 Surplus/Deficit (6-17) 390.00")
    rows, checks = I.read([HEAD + bad], FILED)
    assert checks == {"Q2 FY27 standalone: surplus = total_income - total_expenses does not tie": 1}
    assert "Q2 FY27" not in {r["period"] for r in rows} and {"Q1 FY27", "Q2 FY26", "FY26"} <= {r["period"] for r in rows}


def test_the_same_words_in_the_shareholders_account_never_take_the_policyholders_line():
    marked = I.mark([HEAD + LIFE], I.LIFE)[0]
    assert "SH| (b) Other income" in marked and "\n4 Other income" in marked
    assert "SH| 24 Provisions for doubtful debts" in marked and "\n11 Provisions for doubtful debts" in marked
    assert "6 Total income" in marked and "17 Total expenses" in marked and "(2 to 5)" not in marked
    # a table over two pages: the shareholders' account on the next page is still marked; a second table starts unmarked
    one, two = LIFE.split("SHAREHOLDERS' A/C")
    pages = I.mark([HEAD + one, "SHAREHOLDERS' A/C" + two, HEAD.replace("Standalone", "Consolidated") + LIFE], I.LIFE)
    assert "SH| 26 Profit/ (loss) before tax" in pages[1] and "\n1 Gross premium income" in pages[2]
    rows, checks = I.read([HEAD + one, "SHAREHOLDERS' A/C" + two, HEAD.replace("Standalone", "Consolidated") + LIFE], FILED)
    assert checks == {} and {r["basis"] for r in rows} == {"standalone", "consolidated"}
    assert _by(rows)[("pat", "Q2 FY27", "standalone")]["page"] == 2 and _by(rows)[("pat", "Q2 FY27", "consolidated")]["page"] == 3


def test_nothing_is_read_from_a_page_without_an_insurers_table_or_without_its_unit():
    assert I.read(["XYZ Ltd\nRevenue from operations 100 90 80 190 170 360"], FILED) == ([], {})
    rows, checks = I.read([HEAD.replace("(Rs in lakh)\n", "") + LIFE], FILED)
    assert rows == [] and checks == {"unit not clear": 1}


def test_the_life_insurers_tables_carry_finedges_life_fields_in_rupees():
    tabs = I.insurer_tables([HEAD + LIFE], filed=FILED)
    assert len(tabs) == 1 and tabs[0]["reader"] == I.READER and tabs[0]["basis"] == "standalone"
    q = next(c for c in tabs[0]["columns"] if c["periodEnd"] == "2026-09-30" and c["kind"] == "Q")
    row = q["row"]
    assert row["grossPremiumIncome"] == 2_200_000_000 and row["netPremiumIncome"] == 2_150_000_000 and row["income"] == 2_379_000_000
    assert row["expenses"] == 2_350_000_000 and row["netSurplusDeficit"] == 29_000_000 and row["profitLossBeforeTax"] == 54_300_000
    assert row["profitLossAfterTaxAndExtraordinaryItems"] == row["profitOrLossAttributableToOwners"] == 52_400_000
    assert "surplus = total_income - total_expenses" in q["ties"]
    assert set(row) <= set(I.LIFE_FIELDS.values()) | {"profitOrLossAttributableToOwners"}


def test_the_general_insurers_tables_put_only_the_known_finedge_fields_in_the_row_and_the_rest_under_lines():
    tabs = I.insurer_tables([GHEAD + GENERAL], filed=FILED)
    assert len(tabs) == 1 and tabs[0]["reader"] == I.READER
    q = next(c for c in tabs[0]["columns"] if c["periodEnd"] == "2026-09-30" and c["kind"] == "Q")
    assert q["row"] == {"premiumEarned": 52_000_000_000, "operatingProfitOrLoss": 5_020_000_000, "profitLossBeforeTax": 7_940_000_000,
                        "profitLossAfterTaxAndExtraordinaryItems": 5_955_000_000, "profitOrLossAttributableToOwners": 5_955_000_000}
    assert q["lines"]["underwriting"] == {"value": -310.0, "derived": False} and q["lines"]["incurred"]["value"] == 3950.0


def test_a_bank_or_any_other_companys_filing_gives_no_insurer_table():
    from test_bank_pl_923 import HEAD as BHEAD, ROWS as BROWS
    assert I.insurer_tables([BHEAD + BROWS], filed=FILED) == [] and I.read([BHEAD + BROWS], FILED) == ([], {})


def test_a_long_page_is_read_in_linear_time():
    page = HEAD + LIFE + ("x " * 4000 + "\n") * 200
    t = time.perf_counter()
    I.read([page], FILED)
    assert time.perf_counter() - t < 5
