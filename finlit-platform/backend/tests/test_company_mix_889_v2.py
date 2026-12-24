"""Task #889 (the live run of 24 Dec 2026, 16:21Z): the large companies' results filings were read and none gave its segment table. The causes,
measured on their public filings, and what the readers now do (segments-results-2, geography-annual-2):
- the column dates split over two lines ("September 30, June 30, ..." above "2026 2026 2025 ..."): read with bank_results.head_columns, the
  insurers' and banks' reader of the same layout, before which the date reader took "30, June" for a year;
- a scanned filing's thousands comma with a space before it ("11 ,290"): one figure, read as one;
- a footnote marker after a segment's name ("Retail <2>", "Financial Services <1J"): taken out of the name.
A scan whose figures are broken ("241 10.04") or whose row lacks a column is still not read: never guessed. The pages below are made up for
the tests in the layouts measured; no figure is any company's."""
from __future__ import annotations

from datetime import date

from finlit.kpireg import geo_annual as GA
from finlit.kpireg import segments as SG

SPLIT_HEAD = """XYZ CONSULTANCY LIMITED
Audited Consolidated Interim Segment Information
(Rs crore)
Three months ended Six months ended Year ended
September 30, June 30, September 30, September 30, September 30, March 31,
2026 2026 2025 2026 2025 2026
"""
SPLIT = SPLIT_HEAD + """SEGMENT REVENUE
Banking, Financial Services and Insurance 2,000 1,900 1,800 3,900 3,500 7,200
Manufacturing 1,000 950 900 1,950 1,750 3,600
Consumer Business 1,000 1,150 1,300 2,150 2,250 4,700
Total 4,000 4,000 4,000 8,000 7,500 15,500
SEGMENT RESULT
"""

SCAN = """5. Segment reporting (Consolidated - Audited)
(in Rs crore)
Quarter Quarter Quarter Half-year Year ended
Particulars 30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026
Revenue by business segment
Financial Services <1J 3,000 2,900 2,800 5,900 5,500 11,400
Retail <2> 2,000 1,900 1,800 3,900 3,500 7,300
All other segments <5l 1,000 1,100 1,200 2,100 2,250 4,300
Total 6,000 5,900 5,800 11,900 11 ,250 23,000
Less: Inter-segment revenue
Net revenue from operations 6,000 5,900 5,800 11,900 11,250 23,000
Segment Profit:
"""


def test_dates_split_over_two_lines_give_the_columns_and_the_segments_are_read():
    rows, checks = SG.read([SPLIT], date(2026, 10, 9))
    assert checks == {}
    q2 = {r["segment"]: r["share"] for r in rows if r["period"] == "Q2 FY27"}
    assert q2 == {"Banking, Financial Services and Insurance": 50.0, "Manufacturing": 25.0, "Consumer Business": 25.0}
    assert {r["period"] for r in rows} == {"Q2 FY27", "Q1 FY27", "Q2 FY26", "FY26"}
    assert all(r["period_end"].year in (2025, 2026) for r in rows)                                # never a 2030 from "30, June"
    assert SG.READER == "segments-results-2"


def test_a_scans_spaced_thousands_comma_is_one_figure_and_footnote_markers_leave_the_names():
    rows, checks = SG.read([SCAN], date(2026, 10, 23))
    assert checks == {}
    names = {r["segment"] for r in rows}
    assert names == {"Financial Services", "Retail", "All other segments"}                        # no "<1J", "<2>", "<5l"
    h1 = {r["segment"]: r["revenue"] for r in rows if r["period"] == "Q2 FY26"}
    assert h1 == {"Financial Services": 2800, "Retail": 1800, "All other segments": 1200}


def test_a_broken_scan_figure_or_a_row_short_of_a_column_is_still_never_read():
    broken = SCAN.replace("Retail <2> 2,000 1,900", "Retail <2> 2,0 00 1,900")                    # "2,0 00": two pieces, not one figure
    rows, checks = SG.read([broken], date(2026, 10, 23))
    assert rows == [] and checks.get("figures do not match the columns") == 1
    short = SPLIT.replace("Manufacturing 1,000 950 900 1,950 1,750 3,600", "Manufacturing 1,000 950 1,950 1,750 3,600")
    rows, checks = SG.read([short], date(2026, 10, 9))
    assert rows == [] and checks.get("figures do not match the columns") == 1


def test_the_annual_reports_geography_note_with_split_year_dates_is_read():
    note = """Notes to the Consolidated Financial Statements
(Rs crore)
(c) Information about geographical areas
Year ended Year ended
March 31, March 31,
2026 2025
Revenue from external customers
India 4,000 3,600
Outside India 6,000 5,400
Total 10,000 9,000
"""
    rows, checks = GA.read([note], date(2026, 6, 20))
    assert checks == {} and {(r["segment"], r["period"], r["share"]) for r in rows} == {
        ("India", "FY26", 40.0), ("Outside India", "FY26", 60.0), ("India", "FY25", 40.0), ("Outside India", "FY25", 60.0)}
    assert GA.READER == "geography-annual-2"
