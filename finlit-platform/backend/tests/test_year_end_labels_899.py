"""#899 (22 Dec 2026, the coordinator's decision 5): a year is named by the calendar year it ends in, as the company names it.

Before, every year was named by the April-March year its end fell in, so in December 2026 Siemens Energy India's year to 30 Sep 2026 read "FY27"
and Kennametal India's year to 30 Jun 2026 read "FY27": a finished year shown as one still running. Now Sep 2026 is FY26 and Jun 2026 is FY26;
March years are unchanged (a year to 31 Mar 2026 ends in 2026: FY26 either way). The page shows the period end beside every non-March label
("FY26, year to Sep 2026"), so a reader comparing with March-year peers sees it. Dividends' paidInFY (an April-March year by payment date) and
the filing years read from exchange filings are April-March by design and are not changed."""
from datetime import date

from finlit.normalize import ratios, statements
from finlit.normalize.common import fiscal_year_label, year_end_label


def _years(ends):
    rows = [{"period_end": e, "revenueFromOperations": 1e9 * (i + 1)} for i, e in enumerate(ends)]
    return statements._table(rows, "yearly", {"revenue": lambda r: r.get("revenueFromOperations")}, 12)["periods"]


def test_siemens_energy_september_years_are_named_by_the_year_they_end_in():
    assert _years(["2024-09-30", "2025-09-30", "2026-09-30"]) == ["FY24", "FY25", "FY26"]        # was FY25, FY26, FY27


def test_kennametal_june_year_to_jun_2026_is_fy26():
    assert _years(["2024-06-30", "2025-06-30", "2026-06-30"]) == ["FY24", "FY25", "FY26"]        # was FY25, FY26, FY27


def test_a_december_year_is_named_by_its_own_year():
    assert _years(["2022-12-31", "2023-12-31", "2024-12-31", "2025-12-31"]) == ["FY22", "FY23", "FY24", "FY25"]   # was FY23 .. FY26


def test_march_years_are_unchanged():
    ends = [f"{y}-03-31" for y in range(2019, 2027)]
    assert _years(ends) == [fiscal_year_label(e) for e in ends] == [f"FY{y % 100:02d}" for y in range(2019, 2027)]


def test_siemens_moved_from_september_to_march_keeps_one_label_per_year():
    assert _years(["2023-09-30", "2024-09-30", "2025-09-30", "2026-03-31"]) == ["FY23", "FY24", "FY25", "FY26"]


def test_a_year_end_moved_later_within_one_calendar_year_names_the_off_cycle_period_by_its_month():
    """Mar 2025 then Sep 2025 would both be FY25: the FY name goes to the current year end (Sep), the old one is named by its month."""
    assert _years(["2024-03-31", "2025-03-31", "2025-09-30"]) == ["FY24", "Mar 2025", "FY25"]


def test_siemens_energy_balance_sheet_stub_to_feb_2025_never_shares_a_name_and_matches_the_profit_and_loss():
    """Siemens Energy India's stored balance sheet: a period to 28 Feb 2025, then years to Sep 2025 and Sep 2026 (stored names FY25, FY26, FY27).
    Its profit and loss runs Sep 2024, Sep 2025, Sep 2026. The same period gets the same name in both."""
    bs = _years(["2025-02-28", "2025-09-30", "2026-09-30"])
    pl = _years(["2024-09-30", "2025-09-30", "2026-09-30"])
    assert bs == ["Feb 2025", "FY25", "FY26"] and pl == ["FY24", "FY25", "FY26"]
    cf = _years(["2024-09-30", "2025-02-28", "2025-09-30", "2026-09-30"])         # its cash flow held "FY25" twice before
    assert cf == ["FY24", "Feb 2025", "FY25", "FY26"]


def test_gillette_and_nestle_moved_to_march_still_one_label_per_year():
    assert _years(["2022-06-30", "2023-06-30", "2024-06-30", "2025-03-31", "2026-03-31"]) == ["FY22", "FY23", "FY24", "FY25", "FY26"]
    assert _years(["2023-12-31", "2024-03-31", "2025-03-31", "2026-03-31"]) == ["FY23", "FY24", "FY25", "FY26"]


def test_the_ratio_history_names_a_year_as_the_statements_do_even_without_the_map():
    assert ratios._fy({"header": "Sep 2026"}, 9) == "FY26" and ratios._fy({"header": "Dec 2024"}, 12) == "FY24"
    assert ratios._fy({"header": "Mar 2026"}, 3) == "FY26" and ratios._fy({"header": "Dec 2025"}, 3) is None   # an interim row is still dropped


def test_the_label_function():
    assert year_end_label(date(2026, 9, 30)) == "FY26" and year_end_label("2026-03-31") == "FY26" and year_end_label(None, 2024) == "FY24"
    assert year_end_label(None) is None
    assert fiscal_year_label(date(2026, 9, 30)) == "FY27"        # the April-March name stays for what is April-March by design (dividends)


def test_the_tie_out_checks_name_a_year_as_the_table_does():
    rows = [{"period_end": "2026-09-30", "revenueFromOperations": 1e10, "expenses": 5e9, "profitBeforeTax": 1e9}]   # does not tie out
    assert [p["period"] for p in statements.reconcile(rows)][:1] == ["FY26"]
    cons = [{"period_end": "2026-09-30", "revenueFromOperations": 2e10}]
    stand = [{"period_end": "2026-09-30", "revenueFromOperations": 1e10}]
    assert [g["period"] for g in statements.basis_gaps(cons, stand)] == ["FY26"]


def test_the_ratio_history_carries_each_years_end_for_the_page():
    from finlit import snapshot
    view = {"history": {"periods": ["FY25", "FY26", "TTM"], "rows": {}}}
    snapshot._history_ends(view, {"periods": ["FY25", "FY26"], "periodEnds": ["2025-09-30", "2026-09-30"]})
    assert view["history"]["periodEnds"] == ["2025-09-30", "2026-09-30", None]
