"""Task #923 step 5: the cash flow reader (finlit/resultsread/cf.py), on pages of real filings saved as fixtures."""
import json
from pathlib import Path

from finlit.resultsread import cf
from finlit.normalize import statements as ST

FIX = Path(__file__).parent / "fixtures" / "results_reader_923"


def _pages(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))["pages"]


def test_techm_consolidated_ties_whole_and_feeds_the_sites_fields():
    (tab,) = cf.read(_pages("techm_sep2026_cons_cf_page.json"))
    assert tab["basis"] == "consolidated" and tab["unit"] == "million"
    assert tab["counts"] == {"kept": 12, "dropped": 0}
    h1, prev = tab["columns"]
    assert (h1["periodEnd"], h1["kind"], prev["periodEnd"]) == ("2026-09-30", "H1", "2025-09-30")
    assert h1["ties"]["sections_to_change"] and h1["ties"]["change_to_closing"]
    r = h1["row"]
    assert r["cashFlowsFromOperatingActivities"] == 34697e6 and r["cashFlowsFromInvestingActivities"] == 1886e6
    assert r["cashFlowsFromFinancingActivities"] == -40312e6 and r["netCashFlow"] == -3729e6
    # "Net change in Short-Term Borrowings" is a financing line, never taken for the change in cash
    assert r["dividendsPaidClassifiedAsFinancing"] == -32229e6
    # capex with intangible assets in one line, stored under the name that says so; the site's capex reads it
    assert r["purchaseOfFixed&IntangibleAssets"] == -5960e6 and "purchaseOfPPEClassifiedAsInvesting" not in r
    shown = {k: fn(dict(r, date=h1["periodEnd"])) for k, fn in ST.CF_FIELDS.items()}
    assert shown["capex"] == -596.0 and shown["free_cash_flow"] == 2873.7 and shown["operating"] == 3469.7
    # a nil printed as "-" inside financing (the earlier column's acquisition of non-controlling interest) still ties
    assert prev["ties"]["financing"] is True
    assert tab["definitions"]["capex"].startswith("the filing's purchase of property, plant and equipment")


def test_ultratech_scan_nils_rule_marks_and_exchange_effect_after_opening_cash():
    (tab,) = cf.read(_pages("ultracemco_sep2026_stand_cf_page.json"))
    assert tab["basis"] == "standalone" and tab["unit"] == "crore"
    h1 = tab["columns"][0]
    assert h1["kind"] == "H1"                          # "Six Montha Ended" in the scan
    assert h1["ties"]["change_to_closing"] is True     # -214.24 + 354.48 + 3.56 = 143.80, the exchange effect printed after opening cash
    assert h1["row"]["netCashFlow"] == -2142400000.0 and h1["row"]["purchaseOfPPEClassifiedAsInvesting"] == -57689200000.0
    # financing has a figure with its other column lost ("Proceeds from Non-Current Borrowings 5,090.20"): it cannot tie, so the
    # dividend inside it is dropped with its reason, never guessed; the section total stays, borne out by both grand ties
    assert "dividendsPaidClassifiedAsFinancing" not in h1["row"] and h1["row"]["cashFlowsFromFinancingActivities"] == -26521700000.0
    assert {d["field"] for d in tab["dropped"]} == {"dividendsPaidClassifiedAsFinancing"}
    assert all(d["reason"] == "does not tie (financing)" for d in tab["dropped"])


def test_sections_are_kept_only_when_both_grand_ties_hold():
    page = "\n".join(["Statement of Cash Flows for the six months ended", "(Rs. in crore)", "Particulars 30.09.2026 30.09.2025",
                      "A. Cash flow from operating activities", "Profit before tax 10.00 8.00",
                      "Net cash from operating activities 10.00 8.00",
                      "B. Cash flow from investing activities", "Purchase of property, plant and equipment (4.00) (3.00)",
                      "Net cash used in investing activities (4.00) (3.00)",
                      "C. Cash flow from financing activities", "Dividend paid (2.00) (2.00)",
                      "Net cash used in financing activities (2.00) (2.00)",
                      "Net increase in cash and cash equivalents 4.00 3.00",
                      "Cash and cash equivalents at the beginning of the period 1.00 1.00",
                      "Cash and cash equivalents at the end of the period 6.00 4.00"])   # 4 + 1 is 5, not 6: the first column fails
    tab = cf.read_page(page)
    first, second = tab["columns"]
    assert first["ties"]["change_to_closing"] is False and first["row"] == {}
    assert second["row"]["purchaseOfPPEClassifiedAsInvesting"] == -3e7 and second["row"]["dividendsPaidClassifiedAsFinancing"] == -2e7
    assert second["row"]["netCashFlow"] == 3e7


def test_a_page_without_two_dated_columns_is_not_read():
    assert cf.read_page("Statement of Cash Flows\nCash flow from operating activities\nNet cash from operating activities 10.00\n") is None
