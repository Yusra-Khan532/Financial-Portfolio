"""Task #789, the data-faults points (21 Dec 2026; docs/DATA-MISMATCHES.md): the guard of finlit/normalize/sanity.py.

Each rule is shown catching its shape (a likely unit slip, a revenue below zero, a stale newest quarter) and leaving normal companies alone: sparse
and small companies, wild but real swings, a genuine jump from an acquisition or merger that lasts, and a big order that moves revenue alone. The
real stored tables read from FinLit's batch route on 21 Dec 2026 (quarterly profit and loss, the lines copied exactly as served) are used where they exist."""
import copy
from datetime import date, datetime, timezone

import pytest

from finlit.normalize import sanity, statements

CR = 1e7   # the provider sends rupees; the tables are in crore


# ------------------------------------------------------------------------------------------------ the real stored tables (21 Dec 2026)
def _q(periods, ends, rows):
    return {"unit": "Cr", "period": "quarterly", "periods": periods, "periodEnds": ends, "rows": rows}


ENDS12 = ["2023-12-31", "2024-03-31", "2024-06-30", "2024-09-30", "2024-12-31", "2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31",
          "2026-03-31", "2026-06-30", "2026-09-30"]
P12 = ["Dec 2023", "Mar 2024", "Jun 2024", "Sep 2024", "Dec 2024", "Mar 2025", "Jun 2025", "Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]

# NDL Ventures (NDLVENTURE, standalone): Jul-Sep 2026 is the first quarter after Hinduja Leyland Finance merged into it (appointed date 1 Apr 2026,
# NCLT order Nov 2026, as reported); its EPS agrees with its profit, so it is a real change of size, not a unit slip.
NDL = _q(P12, ENDS12, {
    "revenue": [1.41, 1.5, 1.4, 1.24, 1.17, 1.14, 1.16, 1.2, 1.26, 1.27, 1.27, 1745.14],
    "other_income": [1.41, 1.5, 1.4, 1.24, 1.17, 1.14, 1.16, 1.2, 1.26, 1.27, 1.27, 84.7],
    "total_income": [1.41, 1.5, 1.4, 1.24, 1.17, 1.14, 1.16, 1.2, 1.26, 1.27, 1.27, 1829.84],
    "expenses": [0.93, 1.22, 0.93, 0.99, 1.07, 0.93, 0.84, 0.82, 0.95, 1.06, 1.15, 1629.01],
    "operating_profit": [-0.93, -1.22, -0.93, -0.99, -1.07, -0.93, -0.84, -0.82, -0.95, -1.06, -1.15, 1158.23],
    "finance_costs": [0.0] * 11 + [1001.89],
    "depreciation": [0.0] * 11 + [40.21],
    "profit_before_tax": [0.49, 0.28, 0.47, 0.26, 0.1, 0.21, 0.32, 0.38, 0.31, 0.21, 0.12, 200.83],
    "tax": [0.13, -0.04, 0.29, 0.05, 0.03, 0.07, 0.08, 0.1, 0.08, 0.06, 0.03, 61.73],
    "net_profit": [0.36, 0.32, 0.18, 0.21, 0.07, 0.14, 0.24, 0.28, 0.23, 0.15, 0.09, 139.1],
    "eps": [0.11, 0.1, 0.05, 0.06, 0.02, 0.04, 0.07, 0.08, 0.07, 0.05, 0.03, 41.31],
    "diluted_shares_cr": [3.37] * 12,
})
# Rrp Semiconductor (504346): Jul-Sep 2025 revenue -6.82 Cr, as its results filing printed it (by the reports read on 21 Dec 2026)
RRP = _q(P12, ENDS12, {
    "revenue": [None, 0.38, 5.11, 5.66, 14.82, 6.0, 0.01, -6.82, 0.03, 0.03, 0.02, 0.0],
    "other_income": [0.0, 0.0, 0.0, 0.19, 0.14, 0.04, 0.01, 0.02, 0.03, 0.03, 0.02, 0.0],
    "total_income": [0.0, 0.38, 5.11, 5.85, 14.96, 6.04, 0.01, -6.8, 0.03, 0.03, 0.02, 0.0],
    "expenses": [0.01, 0.3, 3.44, 4.03, 8.4, 4.63, 0.3, 0.35, 0.18, 0.21, 0.13, 0.11],
    "operating_profit": [-0.01, 0.08, 1.81, 1.63, 6.42, 1.46, -0.14, -6.93, -0.05, -0.14, -0.05, -0.06],
    "finance_costs": [0.0, 0.0, 0.14, 0.0, 0.0, 0.09, 0.16, 0.24, 0.12, 0.07, 0.07, 0.05],
    "profit_before_tax": [-0.01, 0.08, 1.68, 1.82, 6.56, 1.41, -0.29, -7.15, -0.14, -0.18, -0.11, -0.11],
    "tax": [0.0, 0.0, 0.0, 0.0, 0.0, 3.0, 0.0, 0.0, 0.0, 0.0, 0.22, 0.0],
    "net_profit": [-0.01, 0.08, 1.68, 1.82, 6.56, -1.59, -0.29, -7.15, -0.14, -0.18, -0.33, -0.11],
    "eps": [-0.57, 8.18, 1.23, 1.34, 4.81, -1.16, -0.21, -5.21, -0.1, -0.13, -0.24, -0.08],
    "diluted_shares_cr": [0.01, 0.01, 1.36, 1.36, 1.36, 1.37, 1.36, 1.37, 1.36, 1.36, 1.36, 1.36],
})
# Dhani Services (DHANI, consolidated): newest stored quarter Apr-Jun 2025 (it merged into Yaari Digital, now Indiabulls Ltd, on 14 Oct 2025)
DHANI_ENDS = ["2022-09-30", "2022-12-31", "2023-03-31", "2023-06-30", "2023-09-30", "2023-12-31", "2024-03-31", "2024-06-30", "2024-09-30",
              "2024-12-31", "2025-03-31", "2025-06-30"]
DHANI = _q(["Sep 2022", "Dec 2022", "Mar 2023", "Jun 2023", "Sep 2023", "Dec 2023", "Mar 2024", "Jun 2024", "Sep 2024", "Dec 2024", "Mar 2025",
            "Jun 2025"], DHANI_ENDS, {
    "revenue": [130.16, 147.69, 84.29, 119.53, 98.58, 87.11, 117.56, 107.37, 102.63, 94.91, 89.85, 85.93],
    "expenses": [280.68, 267.11, 345.8, 207.68, 202.23, 194.66, 209.21, 196.81, 102.96, 78.3, 122.81, 81.44],
    "net_profit": [-87.82, -94.3, -196.05, -94.79, -105.49, -89.41, -85.51, -82.57, 15.91, 4.66, 7.18, 6.16],
})
# Sizemasters Technology (513496) and Ampvolts (535719): small companies whose quarters move a great deal (Ampvolts: 0.11 to 17.74 Cr). Only the
# lines the tests need are copied; each is exactly as served.
SIZEMASTERS = _q(P12, ENDS12, {
    "revenue": [2.76, 3.59, 3.03, 3.49, 4.86, 5.51, 6.28, 12.72, 7.32, 9.68, 8.79, 12.75],
    "expenses": [2.31, 3.06, 2.51, 2.35, 4.89, 4.59, 5.14, 10.87, 6.18, 8.45, 7.69, 12.39],
    "net_profit": [0.4, 0.49, 0.5, 1.02, 0.21, 0.69, 0.96, 1.47, 1.04, 0.89, 0.75, 0.1],
    "tax": [0.17, 0.17, 0.17, 0.3, 0.34, 0.07, 0.32, 0.52, 0.27, 0.39, 0.46, 0.33],
    "eps": [0.4, 0.49, 0.5, 1.02, 0.21, 0.69, 0.96, 1.47, 1.04, 0.89, 0.75, 0.1],
    "diluted_shares_cr": [1.0] * 12,
})
AMPVOLTS = _q(P12, ENDS12, {
    "revenue": [0.13, 0.87, 0.11, 0.54, 0.4, 0.93, 1.02, 1.45, 6.88, 11.28, 13.01, 17.74],
    "expenses": [0.74, 1.15, 0.47, 0.9, 0.88, 1.44, 1.49, 2.12, 6.15, 11.93, 12.12, 16.57],
    "net_profit": [-0.6, -0.18, -0.33, -0.29, -0.12, 1.2, -0.32, 0.21, 1.53, 0.13, 1.1, 1.15],
})
INDIFRA = _q(["Jun 2023"], ["2023-06-30"], {"revenue": [0.64], "net_profit": [0.04]})

TODAY = date(2026, 12, 21)


# ------------------------------------------------------------------------------------------------ provider rows, for the build path
def _row(end, revenue, scale=1.0, eps=None, shares=5e7, **over):
    """One quarter of a steady small company (revenue ~10 Cr), every money line multiplied by `scale` (a unit slip: 100) and EPS left as it was."""
    r = {"period_end": end, "revenueFromOperations": revenue * CR * scale, "otherIncome": 0.4 * CR * scale, "income": (revenue + 0.4) * CR * scale,
         "expenses": revenue * 0.8 * CR * scale, "financeCosts": 0.3 * CR * scale, "depreciationAndAmortisation": 0.5 * CR * scale,
         "profitBeforeTax": (revenue * 0.2 + 0.4) * CR * scale, "taxExpense": (revenue * 0.05 + 0.1) * CR * scale,
         "profitLossForPeriod": (revenue * 0.15 + 0.3) * CR * scale, "dilutedOutstandingShares": shares,
         "eps": eps if eps is not None else round((revenue * 0.15 + 0.3) * CR / shares, 2)}
    r.update(over)
    return r


QE = ["2024-09-30", "2024-12-31", "2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]
REV = [10.0, 11.0, 10.5, 12.0, 11.5, 12.5, 13.0, 12.0, 13.5]


def _steady(scales=None, **kw):
    scales = scales or {}
    return [_row(e, r, scales.get(i, 1.0)) for i, (e, r) in enumerate(zip(QE, REV))]


# ------------------------------------------------------------------------------------------------ rule 1: a likely unit slip
def test_an_isolated_quarter_100_times_its_neighbours_on_every_line_is_blank_with_its_reason():
    rows = _steady({4: 100.0})
    raw = copy.deepcopy(rows)
    t = statements.profit_and_loss(rows, "quarterly")
    i = t["periods"].index("Sep 2025")
    assert all(v[i] is None for v in t["rows"].values()), "every row of the slipped quarter is blank, EPS included"
    assert all(v[i - 1] is not None and v[i + 1] is not None for k, v in t["rows"].items() if k in ("revenue", "net_profit", "eps"))
    (w,) = t["withheld"]
    assert w["period"] == "Sep 2025" and w["periodEnd"] == "2025-09-30" and w["rule"] == "unit_slip" and w["rows"] == "all"
    assert w["reason"] == "Figures about 100 times the quarters beside it; being checked"
    assert rows == raw, "the provider's rows are never changed"


def test_the_newest_quarter_is_a_slip_only_when_its_eps_contradicts_its_money_lines():
    slipped = _steady() + [_row("2026-12-31", 13.0, 100.0)]          # crore lines x100, EPS as filed (rupees per share)
    t = statements.profit_and_loss(slipped, "quarterly")
    assert t["periods"][-1] == "Dec 2026" and t["rows"]["revenue"][-1] is None and t["withheld"][0]["period"] == "Dec 2026"
    merged = _steady() + [_row("2026-12-31", 13.0, 100.0, eps=round((13.0 * 0.15 + 0.3) * CR * 100 / 5e7, 2))]   # profit and EPS both 100x
    t = statements.profit_and_loss(merged, "quarterly")
    assert "withheld" not in t and t["rows"]["revenue"][-1] == pytest.approx(1300.0)
    no_eps = _steady() + [_row("2026-12-31", 13.0, 100.0, eps=None, dilutedOutstandingShares=None)]
    no_eps[-1]["eps"] = None
    assert "withheld" not in statements.profit_and_loss(no_eps, "quarterly"), "no EPS and shares: an edge quarter is never judged"


def test_ndl_ventures_merger_quarter_is_left_as_stored():
    """Point 1: NDL Ventures' Jul-Sep 2026 is about 1,400 times its earlier quarters (outside "about 100"), and its EPS x shares equals its
    profit (41.31 x 3.37 Cr = 139.2 Cr against 139.1 Cr), the shape of a merger (Hinduja Leyland Finance), not of a lakh-as-crore slip."""
    out, added = sanity.guard_pl(NDL)
    # task #940: its earlier quarters had no revenue from operations (their other income was shown as Revenue); the merger quarter is as stored
    assert {e["rule"] for e in added} == {"no_sales"} and "withheld" not in out
    assert all(v[-1] == NDL["rows"][k][-1] for k, v in out["rows"].items())
    assert all(v == NDL["rows"][k] for k, v in out["rows"].items() if k != "revenue")


def test_a_lasting_jump_from_an_acquisition_is_not_a_slip():
    rows = _steady({i: 100.0 for i in range(5, 9)})                     # four quarters at the new size: it does not reverse
    for r in rows[5:]:
        r["eps"] = r["eps"] * 100                                       # an acquisition moves EPS with profit
    t = statements.profit_and_loss(rows, "quarterly")
    assert "withheld" not in t
    rows = _steady({5: 100.0, 6: 100.0})                                 # two quarters at the new size: still not isolated
    assert "withheld" not in statements.profit_and_loss(rows, "quarterly")


def test_a_big_order_that_moves_revenue_alone_is_not_a_slip():
    rows = _steady()
    rows[4]["revenueFromOperations"] *= 100                              # revenue 100x, the other lines as before
    rows[4]["income"] = rows[4]["revenueFromOperations"] + rows[4]["otherIncome"]
    assert "withheld" not in statements.profit_and_loss(rows, "quarterly")


def test_small_sparse_and_swinging_companies_are_left_alone():
    for t in (SIZEMASTERS, AMPVOLTS, INDIFRA, DHANI, NDL):
        assert sanity.slip_columns(t) == [], t["periods"][-1]
    assert sanity.guard_pl(_q(["Jun 2026", "Sep 2026"], ENDS12[-2:], {"revenue": [0.01, 1.0], "expenses": [0.01, 1.0]}))[1] == []
    assert sanity.guard_pl({"periods": [], "rows": {}})[1] == [] and sanity.guard_pl(None) == (None, [])
    # neighbours that swing more than five times between themselves: no steady size to judge against
    swing = _q(P12[:5], ENDS12[:5], {"revenue": [1.0, 9.0, 300.0, 1.2, 8.0], "expenses": [1.0, 9.0, 300.0, 1.2, 8.0],
                                     "net_profit": [0.1, 0.9, 30.0, 0.1, 0.8]})
    assert sanity.slip_columns(swing) == []


def test_the_reliance_report_is_unchanged(reliance_sections):
    fin = reliance_sections["financials"]
    for part in ("yearly", "quarterly"):
        assert "withheld" not in fin[part]["pl"]
    assert reliance_sections["summary"]["dataQuality"]["withheldFigures"] == []
    assert reliance_sections["summary"]["dataQuality"]["flaggedFigures"] == [] and "notMeaningful" not in reliance_sections["ratios"]


# ------------------------------------------------------------------------------------------------ rule 2: a negative revenue
# The coordinator's decision on the PR (21 Dec 2026): the revenue is SHOWN as reported, with the note "negative revenue as reported by the company";
# every ratio built on it (margins, revenue growth as current value or base, CAGR) is blank with "not meaningful with negative revenue".
NOTE, NM = "negative revenue as reported by the company", "not meaningful with negative revenue"


def test_rrp_semiconductor_negative_revenue_is_shown_as_reported_with_its_note():
    out, added = sanity.guard_pl(RRP)
    i = RRP["periods"].index("Sep 2025")
    (f,) = [e for e in added if e["rule"] == "negative_revenue"]
    assert f == {"period": "Sep 2025", "periodEnd": "2025-09-30", "rule": "negative_revenue", "note": NOTE, "ratios": NM}
    assert f in out["flagged"] and "withheld" not in out, "a negative revenue is noted, never withheld"
    # task #940: three later quarters (and the first one, blank until then) held no revenue from operations: 0, never the other income of 0.02 or 0.03
    assert [e["period"] for e in added if e["rule"] == "no_sales"] == ["Dec 2023", "Dec 2025", "Mar 2026", "Jun 2026"]
    assert out["rows"]["revenue"] == [0.0, *RRP["rows"]["revenue"][1:8], 0.0, 0.0, 0.0, 0.0]
    assert {k: v for k, v in out["rows"].items() if k != "revenue"} == {k: v for k, v in RRP["rows"].items() if k != "revenue"}, "every figure as reported: revenue -6.82, total income -6.80, operating profit -6.93"
    assert out["rows"]["revenue"][i] == -6.82 and out["rows"]["total_income"][i] == -6.8 and out["rows"]["operating_profit"][i] == -6.93
    assert sanity.negative(-6.82) and not sanity.negative(0.0) and not sanity.negative(None) and not sanity.negative(14.82)
    assert sanity.ratio_revenue([5.66, -6.82, 0.0, None]) == [5.66, None, None, None], "nor on a revenue of zero (task #940)"


def test_a_negative_yearly_revenue_is_shown_and_noted_on_the_build_path_too():
    years = [{"period_end": f"20{y}-03-31", "year": 2000 + y, "revenueFromOperations": v * CR, "income": v * CR, "expenses": 1.0 * CR,
              "profitBeforeTax": (v - 1) * CR, "profitLossForPeriod": (v - 1) * CR} for y, v in ((24, 0.38), (25, 31.59), (26, -6.82))]
    t = statements.profit_and_loss(years, "yearly")
    assert t["rows"]["revenue"] == [0.38, 31.59, -6.82] and t["rows"]["net_profit"][-1] == pytest.approx(-7.82)
    assert t["flagged"][0]["period"] == "FY26" and t["flagged"][0]["note"] == NOTE and "withheld" not in t


def _years_with(last_revenue):
    return [{"period_end": f"20{y}-03-31", "year": 2000 + y, "revenueFromOperations": v * CR, "income": (v + 0.1) * CR, "otherIncome": 0.1 * CR,
             "expenses": 2.0 * CR, "profitBeforeTax": (v - 1.9) * CR, "taxExpense": 0, "profitLossForPeriod": (v - 1.9) * CR}
            for y, v in ((21, 10.0), (22, 12.0), (23, 14.0), (24, 15.0), (25, 31.59), (26, last_revenue))]


def test_derived_margins_and_growth_are_blank_for_a_negative_revenue_and_unchanged_otherwise():
    from finlit.analytics import derived
    neg = statements.profit_and_loss(_years_with(-6.82), "yearly")
    out = derived.compute(neg, {}, {}, {}, None, None, None)
    assert out["opm"] is None and out["npm"] is None and out["sales_growth_latest"] is None
    assert "revenue_cagr_3y" not in out and "revenue_cagr_5y" not in out and out["sales_cagr"] is None
    pos = derived.compute(statements.profit_and_loss(_years_with(40.0), "yearly"), {}, {}, {}, None, None, None)
    assert pos["opm"] is not None and pos["npm"] is not None and pos["sales_growth_latest"] == pytest.approx(26.62, abs=0.01)
    assert pos["revenue_cagr_5y"] is not None
    # a negative base gives no growth either (that was already so: the base must be above zero)
    base_neg = statements.profit_and_loss(_years_with(-6.82) + [{**_years_with(20.0)[-1], "period_end": "2027-03-31", "year": 2027}], "yearly")
    assert base_neg["rows"]["revenue"][-2:] == [-6.82, 20.0]
    assert derived.compute(base_neg, {}, {}, {}, None, None, None)["sales_growth_latest"] is None
    # a single year and five quarters: the quarter fallback gives no growth when the latest quarter's revenue is negative, and is as before otherwise
    one = {"rows": {"revenue": [10.0]}, "periods": ["FY26"]}
    q = {"rows": {"revenue": [5.0, 5.0, 5.0, 5.0, -1.0], "net_profit": [1.0] * 5}, "periodEnds": []}
    assert derived.compute(one, {}, {}, {}, None, None, None, pl_q=q)["sales_growth_latest"] is None
    q["rows"]["revenue"][-1] = 6.0
    assert derived.compute(one, {}, {}, {}, None, None, None, pl_q=q)["sales_growth_latest"] == 20.0


def test_the_ratio_view_says_not_meaningful_for_each_ratio_it_takes_out():
    pl = statements.profit_and_loss(_years_with(-6.82), "yearly")
    view = {"latest": {"opm": {"value": 106.0, "period": "FY26"}, "net_margin": {"value": 113.0, "period": "FY26"},
                       "sales_growth_latest": {"value": -121.6, "period": "FY26"}, "revenue_cagr_5y": {"value": 1.0, "period": "5Y"},
                       "roe": {"value": -10.0, "period": "FY26"}, "pe": {"value": 12.0, "period": "Latest"}},
            "history": {"periods": pl["periods"], "rows": {"net_margin": [10.0, 11.0, 12.0, 13.0, 14.0, 113.0], "roe": [1.0] * 6}}, "blanks": {}}
    keys = sanity.blank_ratio_view(view, pl)
    assert {"opm", "npm", "net_margin", "sales_growth_latest", "revenue_cagr_5y"} <= set(keys)
    assert view["history"]["rows"]["net_margin"] == [10.0, 11.0, 12.0, 13.0, 14.0, None] and view["history"]["rows"]["roe"] == [1.0] * 6
    assert set(view["latest"]) == {"roe", "pe"}, "only ratios over revenue go; return on equity and P/E stay"
    assert view["notMeaningful"]["net_margin"] == {"periods": ["FY26"], "reason": NM} and view["blanks"]["opm"] == NM
    clean = {"latest": {"opm": {"value": 10.0, "period": "FY26"}}, "history": {"periods": [], "rows": {}}, "blanks": {}}
    assert sanity.blank_ratio_view(clean, statements.profit_and_loss(_years_with(40.0), "yearly")) == [] and "notMeaningful" not in clean


def test_the_screener_shows_the_revenue_and_leaves_its_ratios_out():
    from finlit.screener import compute as sc
    q = sanity.guard_pl(RRP)[0]
    at = sc.quarter_block(q, date(2025, 9, 30))
    assert at["q_revenue"] == -6.82 and at["q_net_profit"] == -7.15
    assert at["q_sales_yoy"] is None and at["q_sales_qoq"] is None and at["q_opm"] is None and at["q_npm"] is None
    nxt = sc.quarter_block(q, date(2025, 12, 31))     # Dec 2025 against Sep 2025 (-6.82): the base is negative
    assert nxt["q_revenue"] == 0.0 and nxt["q_sales_qoq"] is None
    fine = sc.quarter_block(SIZEMASTERS)              # a positive company: exactly as before
    assert fine["q_sales_yoy"] == pytest.approx((12.75 / 12.72 - 1) * 100) and fine["q_sales_qoq"] == pytest.approx((12.75 / 8.79 - 1) * 100)
    pl = statements.profit_and_loss(_years_with(-6.82), "yearly")
    m = sc.compute({"financials": {"yearly": {"pl": pl, "bs": {}, "cf": {}}, "quarterly": {"pl": q}},
                    "ratios": {"latest": {"operating_margin": {"value": 106.0}, "net_margin": {"value": 113.0}, "sales_growth_latest": {"value": -121.6}}}},
                   today=TODAY)
    assert m["revenue"] == -6.82, "the revenue figure is as reported"
    for k in ("operating_margin", "net_margin", "sales_growth", "sales_cagr_3y", "sales_cagr_5y", "opm_change", "asset_turnover", "ev_sales",
              "sales_ps", "capex_to_sales", "working_capital_to_sales", "interest_to_revenue"):
        assert m.get(k) is None, k
    mp = sc.compute({"financials": {"yearly": {"pl": statements.profit_and_loss(_years_with(40.0), "yearly"), "bs": {}, "cf": {}}, "quarterly": {"pl": SIZEMASTERS}},
                     "ratios": {"latest": {"operating_margin": {"value": 50.0}}}}, today=TODAY)
    assert mp["operating_margin"] == 50.0 and mp["sales_growth"] == pytest.approx(26.62, abs=0.01) and mp["opm_change"] is not None


def test_the_results_page_row_names_the_note_and_the_reason():
    from finlit import results
    decl = results.Decl(date=date(2025, 11, 14), confirmed=True, company="Rrp Semiconductor Ltd")
    m = {"q_revenue": -6.82, "q_net_profit": -7.15, "q_operating_profit": -6.93, "q_eps": -5.21, "q_sales_yoy": -220.5, "q_profit_yoy": None,
         "q_sales_qoq": None, "q_profit_qoq": None, "q_opm": 101.6, "q_npm": 104.8}
    row = results.build_row("504346", decl, {"name": "Rrp Semiconductor Ltd"}, m, date(2025, 9, 30), date(2025, 12, 1), None, [])
    assert row["revenue"] == -6.82 and row["revenueNote"] == NOTE and row["ratiosWhy"] == NM
    assert row["revenueYoY"] is None and row["opm"] is None and row["npm"] is None and row["npmChange"] is None and row["gap"] is None
    assert results.not_judged_why({**row, "verdict": None}) == "Negative revenue as reported by the company"
    ok = results.build_row("X", decl, {"name": "X"}, {**m, "q_revenue": 12.75, "q_sales_yoy": 0.2, "q_opm": 5.6, "q_npm": 0.8}, date(2026, 9, 30), date(2026, 12, 1), None, [])
    assert ok["revenueYoY"] == 0.2 and ok["opm"] == 5.6 and "revenueNote" not in ok


def test_the_advanced_charts_say_neg_revenue():
    from finlit.advanced.catalog import REASONS
    from finlit.advanced.derive import history
    pl = statements.profit_and_loss(_years_with(-6.82), "yearly")
    h = history({"financials": {"yearly": {"pl": pl, "bs": {}, "cf": {}}, "quarterly": {"pl": {}}}}, TODAY)
    vals, miss = h["values"], h["miss"]
    assert vals["revenue"][-1] == -6.82
    for k in ("opm", "npm", "g_rev", "ebit_margin"):
        assert vals[k][-1] is None and miss[k][-1] == "neg_revenue", k
    assert vals["opm"][-2] is not None and vals["g_rev"][-2] is not None, "the years before are unchanged"
    assert REASONS["neg_revenue"].startswith("Not meaningful with negative revenue")


def test_a_report_built_with_a_negative_latest_revenue_end_to_end(reliance_bundle):
    """snapshot.build: the revenue is shown as reported, dataQuality names the note, and the ratio view leaves out the margins and revenue growth of
    that year with the reason (the score and the screener read the same view); every other year and ratio stays."""
    from finlit.snapshot import build
    b = copy.deepcopy(reliance_bundle)
    rows = b["pl_annual"]["financials"] if isinstance(b["pl_annual"], dict) else b["pl_annual"]
    last = max(rows, key=lambda r: str(r.get("period_end") or r.get("year")))
    last["revenueFromOperations"] = -abs(last["revenueFromOperations"]) / 1000   # a small negative revenue, as a reversal would print it
    s = build(b)
    pl = s["financials"]["yearly"]["pl"]
    fy = pl["periods"][-1]
    assert pl["rows"]["revenue"][-1] < 0 and pl["flagged"][-1]["period"] == fy
    dq = s["summary"]["dataQuality"]
    assert any(f["table"] == "yearly" and f["period"] == fy and f["note"] == NOTE for f in dq["flaggedFigures"])
    r = s["ratios"]
    for k in ("opm", "npm"):
        assert k not in r["latest"] and r["notMeaningful"][k]["reason"] == NM and r["blanks"][k] == NM, k
    # the yearly growth is not worked out (FY26 is negative); the latest quarter against a year earlier, which is not built on FY26, is kept as labelled
    assert r["latest"]["sales_growth_latest"]["period"] == "Latest quarter vs year ago"
    hp = r["history"]["periods"]
    for k in ("net_margin", "operating_margin", "pretax_margin"):
        if k in r["history"]["rows"] and fy in hp:
            assert r["history"]["rows"][k][hp.index(fy)] is None, k
            assert r["history"]["rows"][k][hp.index(fy) - 1] is not None, k
    assert "roe" in r["latest"] and "pe" in r["latest"], "ratios not built on revenue stay"
    clean = build(reliance_bundle)
    assert "notMeaningful" not in clean["ratios"] and clean["ratios"]["latest"]["opm"]["value"] == 10.38


def test_finlit_ai_is_told_the_revenue_is_as_reported_and_its_ratios_are_not_meaningful():
    from finlit.mcp.tools import sanity_notes
    lines = sanity_notes(sanity.guard_pl(RRP)[0], 8)
    assert len(lines) == 2 and "no revenue from operations" in lines[1] and "Sep 2025" not in lines[1]   # task #940
    assert "Sep 2025" in lines[0] and NOTE in lines[0] and NM in lines[0]
    assert "Sep 2025" not in " ".join(sanity_notes(sanity.guard_pl(RRP)[0], 2)), "a period outside the ones shown is not named"


def test_the_guard_runs_twice_without_changing_anything_more():
    once, _ = sanity.guard_pl(RRP)
    twice, added = sanity.guard_pl(once)
    assert twice is once and added == []
    rows = _steady({4: 100.0})
    t = statements.profit_and_loss(rows, "quarterly")
    assert sanity.guard_pl(t) == (t, [])


# ------------------------------------------------------------------------------------------------ rule 3: a stale newest quarter
@pytest.mark.parametrize("today,due", [
    (date(2026, 12, 21), date(2026, 9, 30)), (date(2026, 11, 14), date(2026, 9, 30)), (date(2026, 11, 13), date(2026, 6, 30)),
    (date(2026, 5, 30), date(2026, 3, 31)), (date(2026, 5, 29), date(2025, 12, 31)), (date(2026, 2, 14), date(2025, 12, 31)),
    (date(2026, 1, 1), date(2025, 9, 30)),
])
def test_the_latest_quarter_with_results_due(today, due):
    assert sanity.due_quarter_end(today) == due


def test_dhani_services_newest_quarter_is_flagged_stale_with_its_date():
    s = sanity.stale_quarters(DHANI, TODAY)
    assert s["newestQuarter"] == "Jun 2025" and s["newestQuarterEnd"] == "2025-06-30" and s["resultsDueTo"] == "2026-09-30"
    assert s["monthsBehind"] == 15
    assert "ended 30 Jun 2025" in s["reason"] and "not the current quarter" in s["reason"]
    assert sanity.stale_quarters(INDIFRA, TODAY)["monthsBehind"] == 39


def test_a_quarter_or_two_behind_is_not_stale_and_three_is():
    for t in (NDL, RRP, SIZEMASTERS, AMPVOLTS):
        assert sanity.stale_quarters(t, TODAY) is None
    two_behind = _q(["Mar 2026"], ["2026-03-31"], {"revenue": [1.0]})          # six months: a half-yearly SME filer on time, or one late quarter
    three_behind = _q(["Dec 2025"], ["2025-12-31"], {"revenue": [1.0]})
    assert sanity.stale_quarters(two_behind, TODAY) is None
    assert sanity.stale_quarters(three_behind, TODAY)["monthsBehind"] == 9
    assert sanity.stale_quarters({"periods": [], "periodEnds": []}, TODAY) is None and sanity.stale_quarters(None, TODAY) is None


def test_the_summary_says_when_the_newest_quarter_is_stale(reliance_bundle):
    """dataQuality.staleQuarters is built with the report: Reliance's fixture quarters end years before a 2030 build date."""
    from finlit.snapshot import build
    late = build(reliance_bundle, now=datetime(2030, 1, 10, tzinfo=timezone.utc))["summary"]["dataQuality"]
    assert late["staleQuarters"]["monthsBehind"] >= 9 and late["staleQuarters"]["newestQuarterEnd"]


# ------------------------------------------------------------------------------------------------ the read path: a stored section (store.get_section)
def _section(**q):
    return {"meta": {"symbol": "X"}, "unit": "Cr", "yearly": {"pl": {"period": "yearly", "periods": [], "periodEnds": [], "rows": {}}},
            "quarterly": {"pl": q.get("pl", SIZEMASTERS)}}


def test_a_stored_section_is_guarded_on_read_with_a_new_etag_and_a_clean_one_keeps_its_bytes():
    from finlit import jsonx
    sanity._SEEN.clear()
    clean = jsonx.dumps(_section())
    assert sanity.guard_body(clean, '"abc"', TODAY) == (clean, '"abc"')
    body, etag = sanity.guard_body(jsonx.dumps(_section(pl=RRP)), '"rrp"', TODAY)
    assert etag.startswith('"rrp-s') and etag.endswith('"')
    got = jsonx.loads(body)["quarterly"]["pl"]
    assert got["rows"]["revenue"][7] == -6.82 and NOTE in [e["note"] for e in got["flagged"]]
    body, etag = sanity.guard_body(jsonx.dumps(_section(pl=DHANI)), '"dh"', TODAY)
    assert jsonx.loads(body)["quarterly"]["pl"]["stale"]["newestQuarter"] == "Jun 2025" and etag != '"dh"'
    # the stale flag follows the date: the same stored bytes read in July 2025 carry none
    early, tag = sanity.guard_body(jsonx.dumps(_section(pl=DHANI)), '"dh"', date(2025, 7, 20))
    assert "stale" not in jsonx.loads(early)["quarterly"]["pl"] and tag == '"dh"'
    assert sanity.guard_body(b"not json", '"x"', TODAY) == (b"not json", '"x"'), "never fail a read over this check"


def test_store_get_section_guards_only_the_financials_section():
    from finlit import jsonx
    from finlit.store import Store
    import asyncio
    sanity._SEEN.clear()
    stored = {"financials": (jsonx.dumps(_section(pl=RRP)), '"f1"'), "summary": (b'{"revenue":-6.82}', '"s1"')}

    class Fake:
        async def _section_stored(self, symbol, statement, section):
            return stored.get(section)

    fake = Fake()
    fin = asyncio.run(Store.get_section(fake, "504346", "consolidated", "financials"))
    assert fin[1] != '"f1"' and jsonx.loads(fin[0])["quarterly"]["pl"]["flagged"]
    assert asyncio.run(Store.get_section(fake, "504346", "consolidated", "summary")) == stored["summary"]
    assert asyncio.run(Store.get_section(fake, "504346", "consolidated", "events")) is None
    assert stored["financials"][0] == jsonx.dumps(_section(pl=RRP)), "the stored bytes are never changed"


# ------------------------------------------------------------------------------------------------ FinLit AI (the MCP tool's notes)
def test_finlit_ai_is_told_why_a_figure_is_blank_and_that_a_stale_quarter_is_not_current():
    from finlit.mcp.tools import sanity_notes
    guarded = statements.profit_and_loss(_steady({4: 100.0}), "quarterly")
    (line,) = sanity_notes(guarded, 8)
    assert "Sep 2025: every figure" in line and "never work a growth rate" in line
    assert sanity_notes(guarded, 2) == [], "a withheld period outside the periods shown is not named"
    stale = {**DHANI, "stale": sanity.stale_quarters(DHANI, TODAY)}
    (line,) = sanity_notes(stale, 4)
    assert "ended 30 Jun 2025" in line and "never call it the current or latest quarter" in line
    assert sanity_notes(SIZEMASTERS, 8) == [] and sanity_notes(None, 8) == []


def test_the_six_live_tables_change_only_where_expected():
    """The batch answer read on 21 Dec 2026, guarded as a stored section would be: Rrp's negative revenue, Dhani's and Indifra's stale quarter,
    NDL Ventures' quarters without revenue from operations (task #940); Sizemasters and Ampvolts unchanged."""
    expect = {"NDL": (NDL, True), "RRP": (RRP, True), "DHANI": (DHANI, True), "SIZEMASTERS": (SIZEMASTERS, False), "AMPVOLTS": (AMPVOLTS, False),
              "INDIFRA": (INDIFRA, True)}
    for name, (table, changed) in expect.items():
        assert sanity.guard_financials(_section(pl=table), TODAY)[1] is changed, name
