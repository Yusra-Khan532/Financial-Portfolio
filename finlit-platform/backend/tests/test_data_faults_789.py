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
    assert out is NDL and added == []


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


# ------------------------------------------------------------------------------------------------ rule 2: a negative revenue
def test_rrp_semiconductor_negative_revenue_is_blank_with_its_reason_and_the_reported_lines_stay():
    out, added = sanity.guard_pl(RRP)
    i = RRP["periods"].index("Sep 2025")
    (w,) = added
    assert w["rule"] == "negative_revenue" and w["period"] == "Sep 2025" and w["rows"] == ["revenue", "total_income", "operating_profit"]
    assert "\u22126.82 Cr as received" in w["reason"] and w["reason"].endswith("being checked")
    for k in ("revenue", "total_income", "operating_profit"):
        assert out["rows"][k][i] is None
    for k in ("expenses", "profit_before_tax", "net_profit", "eps", "tax"):
        assert out["rows"][k][i] == RRP["rows"][k][i], k
    assert RRP["rows"]["revenue"][i] == -6.82, "the input table is never changed"
    assert out["rows"]["revenue"][-1] == 0.0 and out["rows"]["revenue"][0] is None, "zero and missing revenues are not negative"


def test_a_negative_yearly_revenue_is_blank_on_the_build_path_too():
    years = [{"period_end": f"20{y}-03-31", "year": 2000 + y, "revenueFromOperations": v * CR, "income": v * CR, "expenses": 1.0 * CR,
              "profitBeforeTax": (v - 1) * CR, "profitLossForPeriod": (v - 1) * CR} for y, v in ((24, 0.38), (25, 31.59), (26, -6.82))]
    t = statements.profit_and_loss(years, "yearly")
    assert t["rows"]["revenue"] == [0.38, 31.59, None] and t["rows"]["net_profit"][-1] == pytest.approx(-7.82)
    assert t["withheld"][0]["period"] == "FY26"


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
    assert got["rows"]["revenue"][7] is None and got["withheld"][0]["rule"] == "negative_revenue"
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
    assert fin[1] != '"f1"' and jsonx.loads(fin[0])["quarterly"]["pl"]["withheld"]
    assert asyncio.run(Store.get_section(fake, "504346", "consolidated", "summary")) == stored["summary"]
    assert asyncio.run(Store.get_section(fake, "504346", "consolidated", "events")) is None
    assert stored["financials"][0] == jsonx.dumps(_section(pl=RRP)), "the stored bytes are never changed"


# ------------------------------------------------------------------------------------------------ FinLit AI (the MCP tool's notes)
def test_finlit_ai_is_told_why_a_figure_is_blank_and_that_a_stale_quarter_is_not_current():
    from finlit.mcp.tools import sanity_notes
    guarded, _ = sanity.guard_pl(RRP)
    (line,) = sanity_notes(guarded, 8)
    assert "Sep 2025: revenue, total income, operating profit" in line and "never work a growth rate" in line
    assert sanity_notes(guarded, 2) == [], "a withheld period outside the periods shown is not named"
    stale = {**DHANI, "stale": sanity.stale_quarters(DHANI, TODAY)}
    (line,) = sanity_notes(stale, 4)
    assert "ended 30 Jun 2025" in line and "never call it the current or latest quarter" in line
    assert sanity_notes(SIZEMASTERS, 8) == [] and sanity_notes(None, 8) == []


def test_the_six_live_tables_change_only_where_expected():
    """The batch answer read on 21 Dec 2026, guarded as a stored section would be: Rrp's negative revenue, Dhani's and Indifra's stale quarter;
    NDL Ventures, Sizemasters and Ampvolts unchanged."""
    expect = {"NDL": (NDL, False), "RRP": (RRP, True), "DHANI": (DHANI, True), "SIZEMASTERS": (SIZEMASTERS, False), "AMPVOLTS": (AMPVOLTS, False),
              "INDIFRA": (INDIFRA, True)}
    for name, (table, changed) in expect.items():
        assert sanity.guard_financials(_section(pl=table), TODAY)[1] is changed, name
