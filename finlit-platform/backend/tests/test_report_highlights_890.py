"""Task #890 (FinLit AI A14, step b): the Key highlights box, built by code from the night's figures and facts (finlit/learn/highlights.py).
Five to seven figures (eight in a bank box, with its net interest income), each with its period and source; a figure the stores do not hold is left out; fewer than five, no box."""
import asyncio
import json
from pathlib import Path

from finlit.learn import figures, highlights, nightfacts

FACTS = Path(__file__).resolve().parents[2] / "docs" / "learn-deep" / "facts"


def stores(doc_id: str):
    f = json.loads((FACTS / f"{doc_id}.json").read_text())
    res = [{"symbol": r["symbol"], "quarters": r["quarters"], "revenue": r["revenue"], "net_profit": r["net_profit"],
            "net_profit_continuing": r["net_profit"], "operating_profit": r.get("operating_profit"), "discontinued": None, "exceptional": None}
           for r in f["results_top"] if len(r.get("quarters") or []) == 5]
    figs = {"as_of": f["as_of"], "group": figures.group_of(f["companies"]), "companies": figures.companies_of(f["companies"])}
    facts = {"measures": f["measures"], "quarter_sums": nightfacts.quarter_sums(res, [])}
    return figs, facts


def test_quarter_and_day_words():
    assert highlights.quarter_words("Sep 2026") == "Jul–Sep 2026"
    assert highlights.quarter_words("Mar 2026") == "Jan–Mar 2026"
    assert highlights.quarter_words("Dec 2025") == "Oct–Dec 2025"
    assert highlights.quarter_words("Feb 2026") == "Dec 2025–Feb 2026"
    assert highlights.quarter_words("FY26") == "FY26"
    assert highlights.day_words("2026-12-17") == "17 Dec 2026"


def test_banks_box_has_eight_figures_each_with_period_and_source():
    figs, facts = stores("A-I-financial-services--banks")
    # the report's fact file holds no interest expended, so its NII is worked out here from the five banks' own results below (M6-07);
    # interest earned and net profit stay the report's written figures, and the NII is the sum of the banks that filed interest expended
    facts = {**facts, "quarter_sums": {**facts["quarter_sums"], **{k: v for k, v in nightfacts.quarter_sums(bank_results(), []).items()
                                                               if k in ("net_interest_income", "nii_companies", "nii_left_out")}}}
    items = highlights.build(figs, facts, "all")
    assert len(items) == 8 == highlights.MAX_ITEMS + 1
    assert [i["key"] for i in items] == ["size", "top5", "revenue", "nii", "profit", "pe", "rose", "book"]
    for i in items:
        assert i["label"] and i["value"] and i["period"] and i["source"]
    by = {i["key"]: i for i in items}
    assert by["revenue"]["label"] == "Interest earned in the latest quarter"
    # the report's own written figures: ₹6,27,938 Cr of interest at the 24 largest, +12.1%; profit ₹1,22,534 Cr, +22.0% (Jul–Sep 2026)
    assert by["revenue"]["value"] == "₹6,27,938 Cr, +12.1% on a year earlier"
    assert by["profit"]["value"] == "₹1,22,534 Cr, +22.0% on a year earlier"
    assert by["revenue"]["period"] == "Jul–Sep 2026, the 24 largest with five quarters of results"
    assert by["size"]["value"].startswith("41 companies, ₹")
    assert by["size"]["period"] == "Prices of 17 Dec 2026"


def test_a_non_lender_gets_revenue_and_no_below_book_line():
    figs, facts = stores("A-I-construction-materials--cement-cement-products")
    items = highlights.build(figs, facts, "")
    keys = [i["key"] for i in items]
    assert "book" not in keys and "nii" not in keys and keys[2] == "revenue" and len(items) <= highlights.MAX_ITEMS == 7
    assert items[2]["label"] == "Revenue in the latest quarter"


def test_a_figure_not_held_is_left_out_and_fewer_than_five_means_no_box():
    figs, facts = stores("A-I-construction-materials--cement-cement-products")
    # without the night's facts a non-lender has four figures; the median 1-year return fills the fifth place (launch check, 21 Dec 2026)
    items = highlights.build(figs, None, "")
    assert [i["key"] for i in items] == ["size", "top5", "pe", "rose", "median_ret"]
    m = figs["group"]["median_return_1y"]
    assert items[-1]["value"] == (f"+{m:.1f}%" if m >= 0 else f"−{abs(m):.1f}%") and "₹100 Cr or more" in items[-1]["period"]
    no_med = dict(figs, group=dict(figs["group"], median_return_1y=None))
    assert highlights.build(no_med, None, "") == []                     # still four: not enough for a box
    assert highlights.build(None, None, "") == []
    items = highlights.build(figs, {"quarter_sums": None}, "all")       # a lender without facts: size, top5, pe, rose, book (five: no fill-in)
    assert [i["key"] for i in items] == ["size", "top5", "pe", "rose", "book"]
    full = highlights.build(*stores("A-I-construction-materials--cement-cement-products"), "")
    assert "median_ret" not in [i["key"] for i in full]                 # with the facts the quarter lines are there and no fill-in is needed


class FakeConn:
    def __init__(self, figs, facts):
        self.figs, self.facts = figs, facts

    async def fetchval(self, sql, *a):
        return json.dumps(self.facts if "doc_facts" in sql else self.figs)


def test_for_doc_only_for_deep_reports():
    figs, facts = stores("A-I-financial-services--banks")
    got = asyncio.run(highlights.for_doc(FakeConn(figs, facts), {"doc_id": "A-I-financial-services--banks", "industry": "Banks"}))
    assert got["as_of"] == "2026-12-17" and len(got["items"]) == 7
    assert asyncio.run(highlights.for_doc(FakeConn(figs, facts), {"doc_id": "A-I-not-a-deep-report"})) is None


# ---------------------------------------------------------------- M6-07 (run 6, 23 Dec 2026): the banks' combined net interest income
# Five banks' standalone results as FinLit holds them (live, read 23 Dec 2026), in Rs Cr: revenue is a bank's interest earned, finance costs its
# interest expended. Interest earned less interest expended is each bank's NII as the bank itself publishes it for Jul-Sep 2025 (HDFC Bank
# 31,551; SBI 42,984; ICICI Bank 21,529; Axis Bank 13,745; Kotak Mahindra Bank 7,311).
BANK_Q = ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]
BANKS = {
    "HDFCBANK": ([76690.7, 76751.16, 76610.02, 79362.78, 83426.6], [45139.2, 44136.16, 43528.45, 45828.83, 48807.42]),
    "SBIN": ([119653.93, 122556.12, 123097.67, 127896.46, 132018.55], [76669.87, 77365.76, 78717.67, 80904.02, 82875.7]),
    "ICICIBANK": ([41757.95, 41965.84, 43275.39, 45670.78, 49110.0], [20228.49, 20033.6, 20296.32, 21286.43, 23771.31]),
    "AXISBANK": ([30970.23, 32274.4, 32724.09, 33985.63, 36418.77], [17225.68, 17987.84, 18266.91, 19339.53, 21047.35]),
    "KOTAKBANK": ([13649.41, 13903.25, 14174.77, 14477.49, 15947.73], [6338.67, 6338.68, 6299.3, 6549.06, 7488.76]),
}


def bank_results(missing_costs=()):
    q = {s: {"periods": BANK_Q, "rows": {"revenue": rev, "net_profit": [1000.0] * 5, "tax": [300.0] * 5, "finance_costs": None if s in missing_costs else fc}}
         for s, (rev, fc) in BANKS.items()}
    return [nightfacts.results_of(s, q[s]) for s in BANKS]


def test_a_banks_results_keep_its_interest_expended():
    r = bank_results()[0]
    assert r["finance_costs"] == BANKS["HDFCBANK"][1]
    assert round(r["revenue"][0] - r["finance_costs"][0], 1) == 31551.5          # HDFC Bank's own Jul-Sep 2025 NII: Rs 31,551 Cr


def test_the_quarter_sums_hold_the_same_banks_net_interest_income():
    qs = nightfacts.quarter_sums(bank_results(), [])
    nii = [round(sum(rev[i] - fc[i] for rev, fc in BANKS.values()), 1) for i in range(5)]
    assert qs["net_interest_income"] == nii and qs["nii_companies"] == 5 and qs["nii_left_out"] == []
    assert nii[0] == 117120.3                                                    # 31,551.5 + 42,984.1 + 21,529.5 + 13,744.6 + 7,310.7


def test_a_bank_without_interest_expended_is_left_out_of_the_nii_only_and_named():
    qs = nightfacts.quarter_sums(bank_results(missing_costs=("KOTAKBANK",)), [])
    assert qs["companies"] == 5                                                  # interest earned and profit still sum all five
    assert qs["nii_companies"] == 4 and qs["nii_left_out"] == ["KOTAKBANK"]
    assert qs["net_interest_income"][0] == round(117120.3 - 7310.74, 1)
    none = nightfacts.quarter_sums(bank_results(missing_costs=tuple(BANKS)), [])
    assert none["net_interest_income"] is None and none["nii_companies"] == 0


def test_the_banks_box_shows_the_combined_nii_after_interest_earned():
    figs, _ = stores("A-I-financial-services--banks")
    items = highlights.build(figs, {"quarter_sums": nightfacts.quarter_sums(bank_results(), [])}, "all")
    keys = [i["key"] for i in items]
    assert keys == ["size", "top5", "revenue", "nii", "profit", "pe", "rose", "book"]   # a lender keeps its below-book line: eight figures
    nii = items[3]
    assert nii["label"] == "Net interest income in the latest quarter (interest earned less interest expended)"
    assert nii["value"] == "₹1,32,931 Cr, +13.5% on a year earlier"             # 132,931.1 against 117,120.3 (Jul-Sep 2025)
    assert nii["period"] == "Jul–Sep 2026, the same 5 banks as the interest earned line" and nii["source"] == highlights.SRC_RESULTS


def test_the_nii_line_names_a_bank_left_out_and_is_never_shown_for_a_non_lender():
    figs, _ = stores("A-I-financial-services--banks")
    qs = nightfacts.quarter_sums(bank_results(missing_costs=("KOTAKBANK",)), [])
    nii = {i["key"]: i for i in highlights.build(figs, {"quarter_sums": qs}, "all")}["nii"]
    assert nii["period"] == "Jul–Sep 2026, 4 of the 5 banks in the interest earned line (left out, interest expended not filed: KOTAKBANK)"
    for lender in ("", "some"):
        assert "nii" not in [i["key"] for i in highlights.build(figs, {"quarter_sums": nightfacts.quarter_sums(bank_results(), [])}, lender)]
    assert len(highlights.build(*stores("A-I-construction-materials--cement-cement-products"), "")) <= highlights.MAX_ITEMS == 7
