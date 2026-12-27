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


def _v(vals):
    return {(v["kpi"], v["period_end"]): (v["value"], v["basis"], v["unit"], v["page"]) for v in vals}


def test_the_52_4_table_with_a_repeated_head_is_read_one_figure_per_distinct_date():
    vals, checks = N.read_52_4(["cover", HEAD + LINES], FILED)
    got = _v(vals)
    s26, s25 = date(2026, 9, 30), date(2025, 9, 30)
    assert got[("gnpa", s26)] == (1.33, "standalone", "%", 2) and got[("gnpa", s25)] == (1.59, "standalone", "%", 2)
    assert got[("nnpa", s26)][0] == 0.53 and got[("nnpa", s25)][0] == 0.77
    assert got[("car", s26)][0] == 20.33 and got[("car", s25)][0] == 21.23
    assert got[("debt_equity", s26)] == (3.34, "standalone", "x", 2) and got[("debt_equity", s25)][0] == 3.18
    assert not any(k == "lcr" for k, _ in got)                 # an average over the period: never from this table's columns
    assert "pcr" not in {k for k, _ in got} and checks.get("52(4) table: pcr not in it") == 1
    q = [v for v in vals if v["kpi"] == "gnpa" and v["period_end"] == s26][0]
    assert q["period"] == "Q2 FY27" and q["quote"].startswith("Gross NPA (stage 3 asset, gross) ratio 1.33% 1.59%")


def test_the_consolidated_table_says_so_and_standalone_is_kept_when_both_print_a_date():
    cons = HEAD.replace("for Standalone financial results", "for Consolidated financial\nresults") + LINES.replace("1.33% 1.59%", "1.06% 1.24%")
    vals, _ = N.read_52_4([HEAD + LINES, cons], FILED)
    assert _v(vals)[("gnpa", date(2026, 9, 30))][:2] == (1.33, "standalone")
    only_cons, _ = N.read_52_4([cons], FILED)
    assert _v(only_cons)[("gnpa", date(2026, 9, 30))][:2] == (1.06, "consolidated")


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


def test_a_subsidiarys_sentence_and_a_page_without_the_disclosure_are_never_read():
    prose = ("PERFORMANCE HIGHLIGHT OF SUBSIDIARIES\nExample Housing Finance Limited - Q2 FY27\n"
             "Gross NPA and Net NPA as of 30 September 2026 stood at 0.29% and 0.12% respectively\n")
    assert N.read_52_4([prose], FILED) == ([], {})


def test_read_takes_the_52_4_figures_first_and_the_shared_reader_only_for_what_they_leave():
    vals, checks = N.read(["cover", HEAD + LINES], FILED)
    got = _v(vals)
    assert got[("gnpa", date(2026, 9, 30))][:2] == (1.33, "standalone") and got[("debt_equity", date(2025, 9, 30))][0] == 3.18
    assert N.READER == "nbfc-results-4"
