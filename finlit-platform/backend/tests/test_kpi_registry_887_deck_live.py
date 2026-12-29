"""Task #887 (A14), from the first live run of the deck readers (A13's samples, 23 Dec 2026, /api/kpi-registry/readers/sample):

1. A head of month ranges ("July-Sept, 26  July-Sept, 25  Apr-Sept, 26"): a three-month range is that quarter, a longer one a column read past.
2. A decimal the PDF's text split ("61 .69") is one figure, and "Lac Tonnes" is lakh tonnes.
3. A tile page (a figure above one label and another below it: "9.7 MTPA / Grinding capacity / 6.1 MTPA") is never read: the text alone does
   not say which figure belongs to the label.
"""
from datetime import date

from finlit.kpireg import deck_results as DR

FILED = date(2026, 11, 18)
# JK Lakshmi Cement's results outcome of 18 Nov 2026, page 10 (the exchange's own filing text, as FinLit stores it)
JKL = ("HIGHLIGHTS\nParticulars Units July-Sept, 26 July-Sept, 25 Apr-Sept, 26 Apr-Sept, 25\nQuarter Quarter 6M (FY'27) 6M (FY'26)\n"
       "Sales Volume Lac Tonnes 29.83 28.43 65.81 61 .69\n")


def test_a_head_of_month_ranges_gives_the_quarter_and_reads_past_a_half_year():
    assert DR.head_columns("Particulars Units July-Sept, 26 July-Sept, 25 Apr-Sept, 26 Apr-Sept, 25") == [
        date(2026, 9, 30), date(2025, 9, 30), None, None]
    assert DR.head_columns("Oct-Dec'25 Jan-Mar 2026 Apr-Dec 2025") == [date(2025, 12, 31), date(2026, 3, 31), None]
    assert DR.head_columns("Apr-Jun 26 YoY") == [date(2026, 6, 30), None]


def test_a_split_decimal_is_one_figure_and_lac_tonnes_are_lakh_tonnes():
    vals, checks = DR.read_cement([JKL], FILED)
    got = {(v["kpi"], v["period_end"]): v["value"] for v in vals}
    assert got == {("volume", date(2026, 9, 30)): 2.983, ("volume", date(2025, 9, 30)): 2.843}, (vals, checks)


def test_a_tile_page_with_a_figure_above_and_below_a_label_is_not_read():
    page = "TECHNICAL\n9.7 MTPA\nGrinding capacity\n6.1 MTPA\nClinker capacity\n51 MW\n"
    vals, checks = DR.read_cement([page], FILED)
    assert vals == [] and checks.get("capacity: 0 figures in the line") == 1
