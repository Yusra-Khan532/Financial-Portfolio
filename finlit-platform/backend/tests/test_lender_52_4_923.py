"""Task #923 (the coordinator, 27 Dec): the ratios a lender with listed debt prints with its results in the SEBI Regulation 52(4) disclosure,
read by that table's own shape (kpireg/nbfc_results.read_52_4). Made-up lines in the shapes of the stored filings: the head repeats each
date (the quarter and the half year end on the same day), and a ratio at a date prints one figure per DISTINCT date. The basis is the
table's own title, never borrowed; a figure whose row, date or basis is not clear is never taken."""
from datetime import date

import pytest

from finlit.kpireg import nbfc_results as N

HEAD = ("Example Finance Limited\nDisclosure in compliance with Regulation 52 (4) of the SEBI (Listing Obligation and Disclosure Requirements) "
        "Regulation, 2015 for Standalone financial results\nParticulars For the quarter ended For the half year ended For the quarter ended "
        "For the half year ended\n30 September 2026 30 September 2026 30 September 2025 30 September 2025\n")
LINES = ("1. Debt-Equity ratio {Debt securities+Borrowings (other than debt 3.34 3.18 securities)+ Deposits +Subordinated debts}/ Total Equity\n"
         "6. Net Profit after tax (Rs in crore) 5,536.10 10,881.62 4,250.77 8,383.85\n"
         "9. Net profit margin [Profit after tax/ Total Income] 26.46% 26.72% 25.00% 24.99%\n"
         "10. Sector specific equivalent ratio, as applicable\n(A) Gross NPA (stage 3 asset, gross) ratio 1.33% 1.59%\n"
         "(Bl Net NPA (stage 3 asset. net) ratio 0.53% 0.77%\n"
         "(C) Capital to risk-weighted assets ratio (Calculated as per RBI guidelines) 20.33% 21.23%\n"
         "(DJ Liquidity Coverage Ratio (Calculated as per RBI guidelines) 214.08% 255.65% 290.98% 253.80%\n")
FILED = date(2026, 10, 19)


def _v(vals, basis="standalone"):
    return {(v["kpi"], v["period_end"]): (v["value"], v["basis"], v["unit"], v["page"]) for v in vals if v["basis"] == basis}


def test_the_52_4_table_with_a_repeated_head_is_read_one_figure_per_distinct_date():
    vals, checks = N.read_52_4(["cover", HEAD + LINES], FILED)
    got = _v(vals)
    s26, s25 = date(2026, 9, 30), date(2025, 9, 30)
    assert got[("gnpa", s26)] == (1.33, "standalone", "%", 2) and got[("gnpa", s25)] == (1.59, "standalone", "%", 2)
    assert got[("nnpa", s26)][0] == 0.53 and got[("nnpa", s25)][0] == 0.77
    assert got[("car", s26)][0] == 20.33 and got[("car", s25)][0] == 21.23
    assert got[("debt_equity", s26)] == (3.34, "standalone", "x", 2) and got[("debt_equity", s25)][0] == 3.18
    assert not any(v["kpi"] == "lcr" for v in vals)            # an average over the period: not from this table's columns yet
    assert checks.get("lcr: a flow ratio, not read from this table yet") == 1
    assert "pcr" not in {k for k, _ in got} and checks.get("52(4) table: pcr not in it") == 1
    q = [v for v in vals if v["kpi"] == "gnpa" and v["period_end"] == s26][0]
    assert q["period"] == "Q2 FY27" and q["quote"].startswith("Gross NPA (stage 3 asset, gross) ratio 1.33% 1.59%")


def test_both_bases_are_kept_each_named():
    cons = HEAD.replace("for Standalone financial results", "for Consolidated financial\nresults") + LINES.replace("1.33% 1.59%", "1.06% 1.24%")
    vals, _ = N.read_52_4([HEAD + LINES, cons], FILED)
    assert _v(vals)[("gnpa", date(2026, 9, 30))][:2] == (1.33, "standalone")
    assert _v(vals, "consolidated")[("gnpa", date(2026, 9, 30))][:2] == (1.06, "consolidated")
    full, _ = N.read([HEAD + LINES, cons], FILED)                                 # and through read(): both, the shared reader adds none
    assert {(v["basis"], v["value"]) for v in full if v["kpi"] == "gnpa" and v["period_end"] == date(2026, 9, 30)} == \
        {("standalone", 1.33), ("consolidated", 1.06)}


def test_a_table_whose_title_names_no_basis_is_not_read():
    vals, checks = N.read_52_4([HEAD.replace(" for Standalone financial results", "") + LINES], FILED)
    assert vals == [] and checks.get("52(4) table: basis not printed") == 1


@pytest.mark.parametrize("line", ["(A) Gross NPA (stage 3 asset, gross) ratio 1.33%",                    # one figure for two dates
                                  "(A) Gross NPA (stage 3 asset, gross) ratio 1.33% 1.59% 1.40%",        # three
                                  "(A) Gross NPA (stage 3 asset, gross) ratio 1.33% 1.33% 1.59% 1.60%",  # four that disagree within a date
                                  "(A) Gross NPA (stage 3 asset, gross) ratio 17.0SU/u 1.59%"])          # a scan
def test_a_line_whose_figures_do_not_fit_the_dates_is_never_read(line):
    vals, checks = N.read_52_4([HEAD + line + "\n" + "(Bl Net NPA (stage 3 asset. net) ratio 0.53% 0.77%\n"], FILED)                 # the net line makes the page this table's shape
    assert not [v for v in vals if v["kpi"] == "gnpa"] and any(k.startswith("gnpa:") for k in checks)
    assert not [v for v in N.read([HEAD + line + "\n"], FILED)[0] if v["kpi"] == "gnpa"]        # nor by the shared reader


def test_four_figures_that_agree_within_each_date_are_read_once_per_date():
    vals, _ = N.read_52_4([HEAD + "(A) Gross NPA (stage 3 asset, gross) ratio 1.33% 1.33% 1.59% 1.59%\n" + "(Bl Net NPA (stage 3 asset. net) ratio 0.53% 0.77%\n"], FILED)
    assert {(v["period_end"], v["value"]) for v in vals if v["kpi"] == "gnpa"} == {(date(2026, 9, 30), 1.33), (date(2025, 9, 30), 1.59)}


def test_a_head_whose_dates_do_not_repeat_evenly_is_not_paired_by_distinct_date():
    # Q, Q, Q, H1, H1, FY: four distinct dates over six columns; four figures could be any four columns, so nothing is taken
    head = HEAD.replace("30 September 2026 30 September 2026 30 September 2025 30 September 2025",
                        "30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026")
    vals, checks = N.read_52_4([head + "(A) Gross NPA (stage 3 asset, gross) ratio 1.33% 1.40% 1.59% 1.45%\n"], FILED)
    assert vals == [] and checks.get("gnpa: 4 figures for 6 columns of 4 dates") == 1


def test_a_head_of_distinct_dates_is_left_to_the_shared_reader_without_a_check():
    head = HEAD.replace("30 September 2026 30 September 2026 30 September 2025 30 September 2025", "30.09.2026 30.06.2026 30.09.2025")
    assert N.read_52_4([head + "(A) Gross NPA (stage 3 asset, gross) ratio 1.33% 1.40% 1.59%\n"], FILED) == ([], {})


def test_a_date_after_the_filing_or_not_a_quarter_end_is_never_a_column():
    vals, checks = N.read_52_4([HEAD + LINES], date(2026, 9, 1))
    assert vals == [] and checks.get("52(4) table: a date after the filing") == 1


def test_a_subsidiarys_table_inside_the_parents_filing_is_never_the_parents():
    parent = "Example Finance Limited\nStatement of unaudited standalone financial results\n"
    sub = HEAD.replace("Example Finance Limited", "Example Housing Finance Limited").replace("1.33% 1.59%", "0.29% 0.26%")
    vals, checks = N.read_52_4([parent, parent, HEAD + LINES, sub + LINES.replace("1.33% 1.59%", "0.29% 0.26%")], FILED)
    assert {v["page"] for v in vals} == {3} and checks.get("52(4) table: another company's") == 1
    # a head naming no company is the filer's; a head naming the filer beside another is not read
    bare = HEAD.replace("Example Finance Limited\n", "")
    assert _v(N.read_52_4([parent, parent, bare + LINES], FILED)[0])[("gnpa", date(2026, 9, 30))][0] == 1.33
    both = HEAD.replace("Example Finance Limited", "Example Finance Limited and Example Housing Finance Limited")
    assert N.read_52_4([parent, parent, both + LINES], FILED)[0] == []


@pytest.mark.parametrize("cons_line,held", [("(A) Gross NPA (stage 3 asset, gross) ratio 5.06% 1.24%", "held: gnpa standalone and consolidated"),
                                            ("(Bl Net NPA (stage 3 asset. net) ratio 2.53% 0.77%", "held: nnpa above gnpa")])
def test_values_that_fail_a_sanity_check_are_held_and_listed(cons_line, held):
    cons = HEAD.replace("for Standalone financial results", "for Consolidated financial results")
    other = "(A) Gross NPA (stage 3 asset, gross) ratio 1.06% 1.24%\n" if "Net" in cons_line else "(Bl Net NPA (stage 3 asset. net) ratio 0.42% 0.60%\n"
    vals, checks = N.read_52_4([HEAD + LINES, cons + other + cons_line + "\n"], FILED)
    assert any(k.startswith(held) for k in checks)
    gone = ("gnpa",) if "gnpa standalone" in held else ("gnpa", "nnpa")            # the values the check names, both of a pair
    assert not [v for v in vals if v["period_end"] == date(2026, 9, 30) and v["kpi"] in gone and v["basis"] == "consolidated"]


def test_two_lines_of_one_table_that_disagree_are_neither_read():
    vals, checks = N.read_52_4([HEAD + LINES + "(A) Gross NPA (stage 3 asset, gross) ratio 1.40% 1.59%\n"], FILED)
    assert ("gnpa", date(2026, 9, 30)) not in _v(vals) and checks.get("gnpa: two lines of one table disagree") == 1
    assert _v(vals)[("gnpa", date(2025, 9, 30))][0] == 1.59                     # the date both lines agree on is still read


def test_a_capital_ratio_under_ten_percent_is_held():
    vals, checks = N.read_52_4([HEAD + LINES.replace("20.33% 21.23%", "8.10% 21.23%")], FILED)
    assert ("car", date(2026, 9, 30)) not in _v(vals) and checks.get("held: car under 10%, Q2 FY27 standalone") == 1


def test_a_scan_damaged_figure_drops_its_line_and_is_never_repaired():
    vals, checks = N.read_52_4([HEAD + LINES.replace("20.33% 21.23%", "2O.33% 21.23%")], FILED)
    assert ("car", date(2026, 9, 30)) not in _v(vals) and ("car", date(2025, 9, 30)) not in _v(vals)


def test_a_subsidiarys_sentence_and_a_page_without_the_disclosure_are_never_read():
    prose = ("PERFORMANCE HIGHLIGHT OF SUBSIDIARIES\nExample Housing Finance Limited - Q2 FY27\n"
             "Gross NPA and Net NPA as of 30 September 2026 stood at 0.29% and 0.12% respectively\n")
    assert N.read_52_4([prose], FILED) == ([], {})


def test_read_takes_the_52_4_figures_first_and_the_shared_reader_only_for_what_they_leave():
    vals, checks = N.read(["cover", HEAD + LINES], FILED)
    got = _v(vals)
    assert got[("gnpa", date(2026, 9, 30))][:2] == (1.33, "standalone") and got[("debt_equity", date(2025, 9, 30))][0] == 3.18
    assert N.READER == "nbfc-results-4"


# ------------------------------------------------------------------------------------------- the same table in column blocks (labels first)
BLOCKS = ("Example Finance Limited\nDisclosure in compliance with Regulation 52 (4) of the SEBI (Listing Obligation and Disclosure Requirements) "
          "Regulation, 2015 for\nStandalone financial results\nParticulars\n1. Debt-Equity ratio {Debt securities+Borrowings (other than debt\n"
          "securities)+Deposits +Subordinated debts}/ Total Equity\n2. Outstanding redeemable preference shares (quantity and value}\n"
          "5. Net Worth(Rs in crore) [Total Equity]\n7. Earnings per share [not annualised]\nDiluted(Rs)\n9. Net profit margin [Profit after tax / Total Income)\n"
          "10. Sector specific equivalent ratio. as applicable\n(A) Gross NPA (stage 3 asset. gross) ratio\n(B) Net NPA (stage 3 asset. net) ratio\n"
          "(C) Capita l to risk - weighted assets ratio (Calculated as per RBI guidelines)\n(D) Liquidity Coverage Ratio (Calculated as per RBI guidelines)\n"
          "Note:\nFor the quarter ended\n30 :June 2026\n3.20\nNil\n108,862.35\n8.60\n8.57\n26.99%\n1.20%\n0.49%\n20.90%\n231.29%\n"
          "For the quarter\nended\n30June2025\n3.09\nNil\n91,763.44\n6.66\n6.64\n24.98 %\n1.28%\n0.63%\n21.96%\n224.49%\nDebt service coverage ratio ...\n")
JUL = date(2026, 7, 30)


def test_column_blocks_pair_the_last_ratios_from_the_end_and_the_first_label_with_the_first_value():
    vals, checks = N.read_52_4(["cover", BLOCKS], JUL)
    got = _v(vals)
    j26, j25 = date(2026, 6, 30), date(2025, 6, 30)
    assert got[("gnpa", j26)][:2] == (1.20, "standalone") and got[("gnpa", j25)][0] == 1.28
    assert got[("nnpa", j26)][0] == 0.49 and got[("car", j26)][0] == 20.90 and got[("car", j25)][0] == 21.96
    assert got[("debt_equity", j26)][0] == 3.20 and got[("debt_equity", j25)][0] == 3.09
    assert not [v for v in vals if v["kpi"] == "lcr"]
    q = [v for v in vals if v["kpi"] == "gnpa" and v["period_end"] == j26][0]
    assert q["quote"] == "Gross NPA (stage 3 asset. gross) ratio | 30 Jun 2026: 1.20%"


def test_column_blocks_whose_last_values_are_not_percentages_or_unequal_are_never_paired():
    bad = BLOCKS.replace("231.29%\n", "231.29\n")
    vals, checks = N.read_52_4([bad], JUL)
    assert not [v for v in vals if v["kpi"] in ("gnpa", "nnpa", "car")]
    assert checks.get("52(4) table: the last values of a column block are not the ratios' (%)") == 1
    short = BLOCKS.replace("0.63%\n", "")
    vals, checks = N.read_52_4([short], JUL)
    assert vals == [] and checks.get("52(4) table: column blocks of unequal length") == 1


def test_a_block_date_line_mends_a_scans_colon_and_spaces_only():
    from finlit.kpireg import lender_ratios as LR
    assert LR.block_date("30 :June 2026") == date(2026, 6, 30) and LR.block_date("30June2025") == date(2025, 6, 30)
    assert LR.block_date("31 March 2026 and 30 June 2026") is None and LR.block_date("Revenue 30 June 2026 100") is None


def test_a_scans_spaces_in_the_title_and_the_head_dates_are_read_through_never_in_a_figure():
    from finlit.kpireg import lender_ratios as LR
    assert LR.unspace_dates("31 March 2026 31 Ma rch 20 2 5") == "31 March 2026 31 March 2025"
    scanned = (HEAD.replace("Regulation 52 (4)", "Regul ati on 52 (4)").replace("for Standalone", "for Standa lone")
               .replace("30 September 2025 30 September 2025", "30 Sep tember 20 2 5 30 September 2025"))
    vals, checks = N.read_52_4([scanned + LINES.replace("0.53% 0.77%", "0.5 3% 0.77%")], FILED)
    got = _v(vals)
    assert got[("gnpa", date(2025, 9, 30))][0] == 1.59 and got[("car", date(2026, 9, 30))][0] == 20.33
    assert ("nnpa", date(2026, 9, 30)) not in got and checks.get("nnpa: 3 figures for 4 columns of 2 dates") == 1   # "0.5 3%" never joined


def test_a_line_a_scan_broke_is_not_read_and_never_called_not_in_the_table():
    vals, checks = N.read_52_4([HEAD + LINES.replace("Capital to risk-weighted assets ratio", "Capital to risk-we ighted asset s ratio")], FILED)
    assert "car" not in {v["kpi"] for v in vals}
    assert checks.get("52(4) table: car line not read") == 1 and "52(4) table: car not in it" not in checks


SHORTQ = ("Example Finance Limited\nDisclosure in compliance with Regulation 52 (4) of the SEBI (Listing Obligation and Disclosure Requirements) "
          "Regulation , 2015 for Standalone financial results\nParticulars\n1. Debi-Equity ratio (Debt securities+Borrowings)+Deposits\n"
          "2. Outstanding redeemable preference shares (quantity and value)\n6. Net Profit after lax (Rs in crore)\n9. Net profit margin\n"
          "10. Sector specific equivalent ratio . as applicable\n(A) Gross NPA (stage 3 asset, gross) ratio\n(BJ Net NPA (stage 3 asset, net) ratio\n"
          "(CJ Capita l to risk-weighted assets ratio (Calculated as per RBI guidelines)\n(D) Liquidity Coverage Ratio (Calculated as per RBI guideli nes)\n"
          "Note :\nFor the quarter ended\n31 December 2025\n4.580.52\n25.35%\n248.30%\nFor the nine months\nended\n31 December 2025\n3.13\nNil\n"
          "12,964.37\n24.95%\n1.56%\n0.61%\n21.45%\n251.87%\nFor the quarter ended\n31 December 2024\n3,705.81\n24.07%\n260.78%\n"
          "For the nine months\nended\n31 December 2024\n3.08\nNil\n12,721 06\n29.17%\n1.41%\n0.61%\n21 .57%\n281 .75%\n")


def test_short_quarter_blocks_and_ocrd_list_marks_never_shift_a_value():
    # 3 Feb 2026's shape: each quarter's block prints only its flows; the nine months' blocks print every line; "(BJ" and "(CJ" are list marks
    vals, checks = N.read_52_4([SHORTQ], date(2026, 2, 3))
    got = _v(vals)
    d25, d24 = date(2025, 12, 31), date(2024, 12, 31)
    assert got[("gnpa", d25)][0] == 1.56 and got[("gnpa", d24)][0] == 1.41 and got[("nnpa", d25)][0] == 0.61
    assert got[("car", d25)][0] == 21.45 and ("car", d24) not in got and checks.get("car: not one figure") == 1     # "21 .57%" never joined
    assert "debt_equity" not in {v["kpi"] for v in vals} and checks.get("52(4) table: debt_equity line not read") == 1   # "Debi-Equity"


def test_a_label_under_the_sector_ratios_that_the_reader_cannot_see_stops_every_pairing_from_the_end():
    # had "(BJ Net NPA" been invisible, gnpa would have taken the capital ratio's 21.45% (the shift this rule exists for)
    hidden = SHORTQ.replace("(BJ Net NPA (stage 3 asset, net) ratio", "(BJ Nel N PA (stage 3 asset, net) rat io")
    vals, checks = N.read_52_4([hidden], date(2026, 2, 3))
    assert not [v for v in vals if v["kpi"] in ("gnpa", "nnpa", "car")]
    assert checks.get("52(4) table: a line under the sector ratios not read") == 1


# ------------------------------------------------------------- a consolidated table whose head a scan jumbled (19 Oct 2026, p.19 and p.14)
JUMBLED = ("Example Finance Limited\nDisclosure in compliance with Regulation 52 (4) of the SEBI (Listing Obligation and Disclosure Requirements) "
           "Regulation . 2015 for Consolidated financial\nresults\nFor the quarter For the Half year For the quarter For the Half year ended "
           "Particulars ended30 ended ended30 30 September September 2026 30 September 2025 September 2025 2026\n"
           "6. Net Profit after tax ({ in crore) 6,366.57 12.447.17 4,947.76 9,713.05\n"
           "10. Sector specific equiva lent ratio. as app licable\n(A) Gross NPA (stage 3 asset. gross) ratio 1.06% 1.24%\n"
           "(BJ Net NPA (stage 3 asset. net) ratio 0.42% 0.60%\nNote:\n")
STATEMENT = ("Example Finance Limited\nStatement of unaudited Consolidated financial results for the Quarter and Half year ended 30 September 2026\n"
             "Quarter ended Half year ended Year ended\nParticulars 30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026\n"
             "8 Profit after tax ( 6-7) 6,366.57 6,080.60 4,947.76 12,447.17 9,713.05 19,332.36\n")


def test_a_jumbled_consolidated_head_takes_the_standalone_columns_when_its_own_statement_proves_the_order():
    vals, checks = N.read_52_4(["cover", HEAD + LINES, STATEMENT, JUMBLED], FILED)
    cons = {(v["kpi"], v["period_end"]): v for v in vals if v["basis"] == "consolidated"}
    s26, s25 = date(2026, 9, 30), date(2025, 9, 30)
    assert cons[("gnpa", s26)]["value"] == 1.06 and cons[("gnpa", s25)]["value"] == 1.24 and cons[("nnpa", s26)]["value"] == 0.42
    assert cons[("gnpa", s26)]["page"] == 4
    assert checks.get("52(4) table: head taken from the standalone table, its order proven by its own statement") == 1


def test_a_jumbled_head_whose_statement_columns_are_in_another_order_is_refused():
    swapped = STATEMENT.replace("6,366.57 6,080.60 4,947.76 12,447.17", "4,947.76 6,080.60 6,366.57 12,447.17")
    vals, checks = N.read_52_4(["cover", HEAD + LINES, swapped, JUMBLED], FILED)
    assert not [v for v in vals if v["basis"] == "consolidated"]
    assert checks.get("52(4) table: a jumbled head whose column order no line proves") == 1


def test_a_jumbled_head_with_no_line_found_in_its_own_statement_is_refused():
    vals, checks = N.read_52_4(["cover", HEAD + LINES, STATEMENT.replace("6,366.57", "6,366.75"), JUMBLED], FILED)
    assert not [v for v in vals if v["basis"] == "consolidated"]
    assert checks.get("52(4) table: a jumbled head whose column order no line proves") == 1
    other = JUMBLED.replace("30 September 2025 September 2025 2026", "30 September 2025 September 2024 2026")
    vals, checks = N.read_52_4(["cover", HEAD + LINES, STATEMENT, other], FILED)
    assert not [v for v in vals if v["basis"] == "consolidated"]
    assert checks.get("52(4) table: a jumbled head that does not hold the standalone table's dates") == 1


# ------------------------------------------------------------- the sector ratios as a grid, labels after the values (23 Oct 2026, p.15)
_COLS = ["30.09.2026", "30.06.2026", "30.09.2025", "30.09.2026", "30.09.2025", "31.03.2026"]
_GRID = [["33.24%", "4.65%", "2.31%", "51.48%", "303.84%"], ["34.17%", "4.64%", "2.33%", "50.99%", "262.54%"],
         ["20.68%", "4.57%", "2.49%", "46.70%", "297.21%"], ["33.24%", "4.65%", "2.31%", "51.48%", "303.84%"],
         ["20.68%", "4.57%", "2.49%", "46.70%", "297.21%"], ["20.40%", "4.58%", "2.33%", "50.34%", "323.17%"]]


def _grid_page(grid=_GRID, basis="Standalone", labels_after="Capital adequacy ratio (%)`'\nGross NPA ratio (%) 7\nNet NPA ratio (%) 8\n"
               "NPA provision coverage ratio (%) 9\nLiquidity coverage ratio (%) in\n"):
    head = ("Example Finance Limited\nInformation as required by Regulation 52(4) of the Securities and Exchange Board of India (Listing "
            "Obligations and Disclosure Requirements) Regulations,\n2015\nAnnexure I\nSr.\nno.\nParticulars " + basis + "\n"
            "Quarter ended Half-year ended Year ended\n" + "".join(f"{c}\n(Unaudited)\n" for c in _COLS))
    rows = ("I Debt-equity ratio (times) 1 2. I2 2.14 3.88 2.12 3.88 3.82\n15 Total debts 4 to total assets 0.67 0.67 0.78 0.67 0.78 0.78\n"
            "19 Net profit margin (%)' 26.65% 25.68% 19.36% 26.17% 19.02% 20.75%\n20 Sector specific equivalent ratios\n")
    return head + rows + "".join(v + "\n" for col in grid for v in col) + labels_after + "Notes\nI Debt-equity ratio = ...\n"


def test_a_grid_of_ratios_read_column_by_column_when_the_repeated_dates_agree():
    vals, checks = N.read_52_4([_grid_page()], date(2026, 10, 23))
    got = _v(vals)
    s26, j26, s25, m26 = date(2026, 9, 30), date(2026, 6, 30), date(2025, 9, 30), date(2026, 3, 31)
    assert got[("car", s26)][:2] == (33.24, "standalone") and got[("car", j26)][0] == 34.17 and got[("car", m26)][0] == 20.40
    assert got[("gnpa", s25)][0] == 4.57 and got[("nnpa", s26)][0] == 2.31 and got[("pcr", m26)][0] == 50.34
    assert not [v for v in vals if v["kpi"] == "lcr"]
    q = [v for v in vals if v["kpi"] == "gnpa" and v["period_end"] == s26][0]
    assert q["quote"] == "Gross NPA ratio (%) 7 | 30 Sep 2026: 4.65%"


def test_a_grid_whose_repeated_dates_disagree_or_that_does_not_fit_its_labels_is_not_read():
    bad = [list(c) for c in _GRID]
    bad[3][1] = "4.66%"                                   # the half year's column no longer agrees with its quarter's
    vals, checks = N.read_52_4([_grid_page(bad)], date(2026, 10, 23))
    assert not [v for v in vals if v["kpi"] in ("car", "gnpa", "nnpa", "pcr")]
    assert checks.get("52(4) table: the sector ratios' grid order not proven") == 1
    short = [list(c) for c in _GRID]
    short[5] = short[5][:4]
    vals, checks = N.read_52_4([_grid_page(short)], date(2026, 10, 23))
    assert not [v for v in vals if v["kpi"] in ("car", "gnpa", "nnpa", "pcr")]
    assert checks.get("52(4) table: the sector ratios' grid does not fit its labels") == 1


def test_a_grid_with_no_basis_on_its_head_or_title_is_not_read():
    vals, checks = N.read_52_4([_grid_page(basis="")], date(2026, 10, 23))
    assert not [v for v in vals if v["kpi"] in ("car", "gnpa")] and checks.get("52(4) table: basis not printed") == 1


# ------------------------------------------------------------- a 52(4) table whose basis is printed nowhere (30 Apr 2026, p.15)
NOBASIS = ("EXAMPLE FINANCE LIMITED\nAppendix3\nRatios disclosed pursuant to regulation 52(4) of SEBI (Listing Obligations and Disclosure "
           "Requirements) Regulations 2015.\nQuarter ended Year ended\n31.03.2026 31.12.2025 31.03.2025 31.03.2026 31.03.2025\n"
           "Particulars Audited Un-audited Audited Audited Audited\nDebt Equity Ratio 6.94 7.17 7.40 6.94 7.40\nSector Specific Ratios\n"
           "Capital Adequacy ratio (as per RBI 19.21% 19.16% guidelines) 19.75% 19.21% 19.75%\n"
           "Gross Stage 3 % 3.05% 3.36% 2.81% 3.05% 2.81%\nNet Stage 3 % 1.63% 1.94% 1.56% 1.63% 1.56%\n")
COVER = ("Example Finance Limited\nPlease find enclosed the unaudited standalone and consolidated financial results together with the "
         "disclosures in accordance with Regulation 52(4) and 54(3) of the Listing Regulations.\n")


def test_a_52_4_table_whose_basis_is_printed_nowhere_is_read_by_neither_reader():
    # the shared reader once paired the capital ratio's last three figures with three dates and called them consolidated
    vals, checks = N.read(["Example Finance Limited\nStatement of consolidated financial results", NOBASIS], filed=date(2026, 4, 30))
    assert vals == [] and checks.get("52(4) table: basis not printed, its page not read") == 1


def test_a_letter_naming_the_regulation_is_no_table_and_a_scanned_head_basis_counts():
    from finlit.kpireg import lender_ratios as LR
    assert LR.unnamed_52_4([COVER, NOBASIS]) == [2]
    assert LR.unnamed_52_4([NOBASIS.replace("Particulars Audited", "Pa hien la rs Consolidated\nAudited")]) == []


def test_a_row_with_figures_inside_its_label_is_never_read():
    assert N.figure_in_label("Capital Adequacy ratio (as per RBI 19.21% 19.16% guidelines) 19.75% 19.21% 19.75%")
    assert not N.figure_in_label("1 Debt-equity ratio (times) I 2.12 2.14 3.87 2.12 3.87 3.80")
    assert not N.figure_in_label("Liquidity Coverage Ratio (as per RBI guidelines) (refer note x) 287% 281% 346% 267% 346% 224% Notes :")
    assert not N.figure_in_label("Gross Stage 3 % 3.25% 3.29% 3.35% 3.25% 3.35% 3.05%")
    named = NOBASIS.replace("Requirements) Regulations 2015.", "Requirements) Regulations 2015 for Standalone financial results.")
    vals, checks = N.read([named], filed=date(2026, 4, 30))
    assert not [v for v in vals if v["kpi"] == "car"] and checks.get("car: figures inside its label") == 1
    assert {v["value"] for v in vals if v["kpi"] == "gnpa"} == {3.05, 3.36, 2.81}


def test_a_row_whose_figures_are_all_inside_a_wrapped_formula_is_not_a_figure_in_its_label():
    assert not N.figure_in_label("1. Debt-Equity ratio {Debt securities+Borrowings (other than debt 3.34 3.18 securities)+ Deposits}/ Total Equity")


def test_a_figure_ten_times_off_or_a_line_of_one_repeated_figure_proves_no_order():
    from finlit.kpireg import lender_ratios as LR
    assert LR._fig("12.447.17") == LR._fig("12,447.17") != LR._fig("1,244.717")
    tenth = STATEMENT.replace("12,447.17", "1,244.717")                       # the same digits, the decimal point elsewhere
    vals, checks = N.read_52_4(["cover", HEAD + LINES, tenth, JUMBLED], FILED)
    assert not [v for v in vals if v["basis"] == "consolidated"]
    assert checks.get("52(4) table: a jumbled head whose column order no line proves") == 1
    same = JUMBLED.replace("6,366.57 12.447.17 4,947.76 9,713.05", "6,366.57 6,366.57 4,947.76 4,947.76")
    stmt = STATEMENT.replace("6,366.57 6,080.60 4,947.76 12,447.17 9,713.05", "6,366.57 6,080.60 4,947.76 6,366.57 4,947.76")
    vals, checks = N.read_52_4(["cover", HEAD + LINES, stmt, same], FILED)
    assert not [v for v in vals if v["basis"] == "consolidated"]


# ------------------------------------------------------------- a basis proven by the table's own figures (the coordinator, 27 Dec 2026):
# Cholamandalam's filing of 28 Oct 2026, its pages cut to the lines that matter (p.4, p.8, p.15, p.16)
CHOLA_ST = (
    "CHOlAMANOAlAM INVESTMENT ANO FINANCE COMPANY LIMITED\n"
    "CIN - L65993TN1978PLC007576\n"
    "Registered Office : Chola Crest, C54, C55,Super B -4 Thiru Vi Ka Industrial Estate, Guindy ,Chennal -600032\n"
    "Statement of Standalone Audited Financial Results for the period ended September 30, 2026\n"
    "\"crores\n"
    "Quarter ended Six months ended Year ended\n"
    "Particulars 30.09 .2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026\n"
    "Audited Un-audited Audited Audited Audited Audited\n"
    "(Refer note 7) (Refer note 7)\n"
    "7. Profit for the period/year (5-6) 1,630.07 1,653.59 1,155 .31 3,283.66 2,291.22 5,219.59\n")
CHOLA_CO = (
    "CHOLAMANDALAM INVESTMENT AND FINANCE COMPANY LIMITED\n"
    "CIN \u2022 l65993TN1978PLC007576\n"
    "Registered Office: Cho la Crest, C54, CSS,Super B -4 Thiru VI Ka Industrial Estate, Guindy ,Chennal -600032\n"
    "Statement of Consolidated Audited Financial Results for the period ended September 30, 2026\n"
    "~ crores\n"
    "Quarter ended Six months ended Year ended\n"
    "Particulars 30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026 Audited Un-audited Audited Audited Audited Audited\n"
    "(Refer note 7) (Refer note 7)\n"
    "\u2022 Owners of the Company 1,630.34 1,656.22 1,159.61 3,286 .56 2,297.44 5,232.61\n")
CHOLA_SEG = (
    "CHOLAMANDALAM INVESTMENT AND FINANCE COMPANY l lMITED\n"
    "CIN \u2022 l65993TN1978PlC007576\n"
    "Registered Office : Chola Crest, C54, C55,Super B -4 Thlru Vi Ka Industr ial Estate, Gulndy ,Chennal -600032\n"
    "Segment wise Revenue, Results and Capital Employed for Standalone Audited financial Results\n"
    "Standalone\n"
    "Appendix 1\n"
    "9' crores\n"
    "Quarter ended Six months ended Year ended\n"
    "Partltulars 30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025\n"
    "Audited Un-audited Audited Audit ed Audited\n"
    "5. Capital Employed (Segment Assets - Segment llabllltles)\n"
    "Total 34,474.15 32,078.39 25,894 .64 34,474.15 25,894.64\n")
CHOLA_TABLE = (
    "CHOLAMANDALAM INVESTMENT AND FINANCE COMPANY LIMITED\n"
    "CIN - L65993TN1978PLC007576\n"
    "Registered Office: Chola Crest, C54, CSS,Super B \u00b74 Thlru Vi Ka Industrial Estate, Gulndy ,Chennal \u00b7600032.\n"
    "Appendix 3\n"
    "Ratios disclosed pursuant to regulation 52(4) of SEBI (Listing Obligations and Disclosure Requirements) Regulations 2015.\n"
    "Quarter ended Six Months ended Year ended\n"
    "30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026\n"
    "Partlcu la rs Audited Un-audited Audited Audited Audited Audited\n"
    "Debt Equity Ratio 6.72 6.87 7.24 6.72 7.24 6.94\n"
    "Networth (~ in c:ro,e) 34,474.15 32.078.39 25,894.64 34,474.15 25,894.64 30,404.02\n"
    "Capital Redemption Reserve(~ in Crore) 33.00 33.00 33.00 33.00 33.00 33.00\n"
    "Net profit after tax (~ in Crore) 1,630.07 1,653.59 1,155.31 3,283.66 2,291.22 5,219.59\n"
    "Outstanding redeemable preference\n"
    "Shares (Quantity and Value) Nil Nil NII Nil NII NII\n"
    "Earnings per Share - (~ 2/\u00b7 per share)\n"
    "(i)Sasic 19.09 19.40 13.73 38.49 27.24 61.83\n"
    "(ii)Oiluted 19.05 19.36 13.70 38.42 27.17 61.68\n"
    "Total Debts to Total Assets 0.86 0.86 0.87 0.86 0.87 0.86\n"
    "Net profit Margin (%) 17.63% 18.72% 15.47% 18.16% 15.57% 1685%\n"
    "Sector Specific Ratios\n"
    "Capital Adequacy rat io (as per RBI 20.62% 19.81% 20.00% 20.62% 20.00% 19.21% guidelines)\n"
    "Liquidity Coverage Ratio(as per RBI\n"
    "guidelines) 171.32% 193.61% 245.30% 171.32% 2 45.30% 156.77%\n"
    "As eer Ind AS\n"
    "Gross Stage 3 % 3.25% 3.29% 3.35% 3.25% 3.35% 3.05%\n"
    "Net Stage 3 % 1.80% 1.81% 1.93% 1.80% 1.93% 1.63%\n"
    "Provision Coverage Ratio 45.32% 45.73% 43.23% 45.32% 43.23% 47.29%\n"
    "A.s 12.er RBI asset classitl.cotion norms\n"
    "Gross NPA (%) 4.44% 4.50% 4.57% 4.44% 4.57% 4.36%\n"
    "Net NPA(%) 2.92% 2.95% 3.07% 2.92% 3.07% 2.87%\n"
    "Provision Coverage Ratio 35.18% 35.49% 33.88% 35.18% 33.88% 35.36%\n"
    "Note\n")
CHOLA_FILED = date(2026, 10, 28)


def test_a_table_printing_no_basis_reads_as_standalone_when_net_worth_and_profit_match_the_standalone_statements_alone():
    vals, checks = N.read(["cover", CHOLA_ST, CHOLA_CO, CHOLA_SEG, CHOLA_TABLE], CHOLA_FILED)
    got = {(v["kpi"], v["period"]): v["value"] for v in vals if v["kpi"] not in (N.RBI_GNPA, N.NET_WORTH)}
    assert got == {("gnpa", "Q2 FY27"): 3.25, ("gnpa", "Q1 FY27"): 3.29, ("gnpa", "Q2 FY26"): 3.35,        # the twelve A13 read by eye
                   ("nnpa", "Q2 FY27"): 1.80, ("nnpa", "Q1 FY27"): 1.81, ("nnpa", "Q2 FY26"): 1.93,
                   ("pcr", "Q2 FY27"): 45.32, ("pcr", "Q1 FY27"): 45.73, ("pcr", "Q2 FY26"): 43.23,
                   ("debt_equity", "Q2 FY27"): 6.72, ("debt_equity", "Q1 FY27"): 6.87, ("debt_equity", "Q2 FY26"): 7.24}
    assert {v["basis"] for v in vals} == {"standalone"} and {v["page"] for v in vals} == {5}
    assert not [v for v in vals if v["kpi"] == N.NET_WORTH]                    # kept only beside a capital ratio read (none here)
    assert checks.get("52(4) table: basis not printed, proven by its own figures") == 1
    rbi = {v["period"]: v["value"] for v in vals if v["kpi"] == N.RBI_GNPA}                            # RBI's norms: kept apart, never gnpa
    assert rbi == {"Q2 FY27": 4.44, "Q1 FY27": 4.50, "Q2 FY26": 4.57, "Q4 FY26": 4.36}


def test_one_matching_line_or_figures_both_bases_print_prove_no_basis():
    from finlit.kpireg import lender_ratios as LR
    pages = ["cover", CHOLA_ST, CHOLA_CO, CHOLA_TABLE]                                  # net worth matches nothing: profit alone is not enough
    assert LR.proven_basis(CHOLA_TABLE, pages, 4) is None
    vals, checks = N.read(pages, CHOLA_FILED)
    assert vals == [] and checks.get("52(4) table: basis not printed, its page not read") == 1
    both = CHOLA_CO.replace("1,630.34 1,656.22 1,159.61 3,286 .56 2,297.44 5,232.61", "1,630.07 1,653.59 1,155.31 3,283.66 2,291.22 5,219.59")
    assert LR.proven_basis(CHOLA_TABLE, ["cover", CHOLA_ST, both, CHOLA_SEG, CHOLA_TABLE], 5) is None


def test_the_rbi_norms_block_is_taken_out_also_under_a_garbled_heading_and_an_rbi_guideline_label_is_not_it():
    table = CHOLA_TABLE.replace("A.s 12.er RBI asset classitl.cotion norms", "As-r!.f!T RBI a.s.set classifjcarfr:m")
    text, at = N.rbi_norms(table)
    assert "Gross NPA (%)" not in text and "Net NPA(%)" not in text and "Gross Stage 3 %" in text and "Liquidity Coverage Ratio" in text
    assert at[date(2026, 9, 30)] == "4.44" and at[date(2026, 3, 31)] == "4.36"
    assert N.rbi_norms(HEAD + LINES) == (HEAD + LINES, {})


def test_a_label_calculated_as_per_rbi_guidelines_is_no_rbi_norms_heading():
    page = BLOCKS
    lines = ["Disclosure under Regulation 52(4)", "Gross Stage 3 assets ratio 1.20%", "(C) Capital to risk-weighted assets ratio "
             "(Calculated as per RBI guidelines)", "(D) Liquidity Coverage Ratio (Calculated as per RBI guidelines)", "20.90%"]
    assert N.rbi_norms("\n".join(lines)) == ("\n".join(lines), {}) and N.rbi_norms(page)[0] == page


def test_the_net_worth_beside_a_capital_ratio_is_kept_column_by_column():
    from finlit.kpireg import lender_ratios as LR
    page = ("Statement of standalone results\nRegulation 52(4)\nParticulars 30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026\n"
            "8 Net worth 3 (Rs. in crores) 110,563.29 108,297.48 60,610.02 110,563.29 60,610.02 65,244.09\n"
            "3 Net worth = Total equity - Capital reserve\n")
    assert LR.net_worth(page) == [(date(2026, 9, 30), 110563.29, page.splitlines()[3]), (date(2026, 6, 30), 108297.48, page.splitlines()[3]),
                                  (date(2025, 9, 30), 60610.02, page.splitlines()[3]), (date(2026, 3, 31), 65244.09, page.splitlines()[3])]
    assert LR.net_worth(page.replace("60,610.02 65,244.09", "60,610.03 65,244.09")) == []          # columns of one date disagree
    assert LR.net_worth(page.replace("108,297.48", "108.297.48")) == []                            # a scan-damaged figure
