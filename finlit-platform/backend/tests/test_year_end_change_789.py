"""Task #789, point 2 (18 Dec 2026): Siemens' yearly results showed "FY26" twice. A year label names the April-March year the period ends in, so
when Siemens moved its year end from September to March, the year to 30 Sep 2025 and the period to 31 Mar 2026 were both FY26, and anything
keyed by the label (ratio history, growth) kept only one of them. One rule now, for the results tables and the ratio history together: only when a
label would repeat, each year under the old year end is named by the year it ended in, as the company names it (Sep 2025 -> FY25), and a yearly
ratio row takes the name of the results year with the same end. Every other company's labels are unchanged."""

from datetime import date

from finlit.normalize import ratios, statements
from finlit.normalize.common import fiscal_year_label


def _labels(ends):
    return statements.unique_years([fiscal_year_label(str(e)) for e in ends], ends)


def test_a_company_that_moved_its_year_end_has_one_label_per_year():
    ends = [date(y, 9, 30) for y in range(2019, 2026)] + [date(2026, 3, 31)]
    assert [fiscal_year_label(str(e)) for e in ends][-2:] == ["FY26", "FY26"]           # the fault
    got = _labels(ends)
    assert got == ["FY19", "FY20", "FY21", "FY22", "FY23", "FY24", "FY25", "FY26"] and len(set(got)) == len(got)


def test_every_other_company_keeps_its_labels():
    march = [date(y, 3, 31) for y in range(2021, 2027)]
    december = [date(y, 12, 31) for y in range(2020, 2026)]
    september = [date(y, 9, 30) for y in range(2020, 2026)]
    for ends in (march, december, september):
        assert _labels(ends) == [fiscal_year_label(str(e)) for e in ends]


def test_the_results_table_and_the_ratio_history_name_the_same_year_alike():
    rows = [{"period_end": f"{y}-09-30", "revenueFromOperations": 1e9 * y, "profitLossForPeriod": 1e8} for y in range(2023, 2026)]
    rows.append({"period_end": "2026-03-31", "revenueFromOperations": 9e11, "profitLossForPeriod": 1e8})
    t = statements._table(rows, "yearly", {"revenue": lambda r: r.get("revenueFromOperations")}, 10)
    assert t["periods"] == ["FY23", "FY24", "FY25", "FY26"]
    m = statements.year_label_map(t)
    assert m == {"2023-09": "FY23", "2024-09": "FY24", "2025-09": "FY25", "2026-03": "FY26"}
    assert ratios._fy({"header": "Sep 2025"}, 9, m) == "FY25" and ratios._fy({"header": "Mar 2026"}, 9, m) == "FY26"
    assert ratios._fy({"header": "Sep 2025"}, 9) == "FY25"                                 # without the map: the year it ends in (#899; was FY26)
    assert ratios._fy({"header": "Dec 2025"}, 3, {"2026-03": "FY26"}) is None              # an interim row of a March company is still dropped


def test_june_and_december_year_ends_that_moved_to_march_have_one_label_per_year():
    """Found by the odd A3 session (18 Dec 2026), measured on the live financials: Gillette India and P&G Hygiene ended their year in June until
    June 2024 and then in March (FY25 twice: June 2024 and March 2025); Nestle India ended in December until December 2023 (FY24 twice)."""
    unique_years = statements.unique_years
    gillette = [date(2022, 6, 30), date(2023, 6, 30), date(2024, 6, 30), date(2025, 3, 31), date(2026, 3, 31)]
    assert unique_years(["FY23", "FY24", "FY25", "FY25", "FY26"], gillette) == ["FY22", "FY23", "FY24", "FY25", "FY26"]
    nestle = [date(2023, 12, 31), date(2024, 3, 31), date(2025, 3, 31), date(2026, 3, 31)]
    assert unique_years(["FY24", "FY24", "FY25", "FY26"], nestle) == ["FY23", "FY24", "FY25", "FY26"]
