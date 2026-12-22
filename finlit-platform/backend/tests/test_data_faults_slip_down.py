"""The unit slip the other way (22 Dec 2026, found by A3-odd-2; finlit/normalize/sanity.py rule 1): a period about one hundredth of the periods
beside it is served blank with its reason, judged by exactly the tests of the 100-times slip. IMPAL's stored quarterly profit and loss, read from
FinLit's batch route on 21 Dec 2026 (/api/batch/stocks/financials?symbols=IMPAL, standalone, generated 20 Dec 2026 22:29 UTC), is copied exactly
as served. Normal, sparse and swinging companies, a lasting fall and a fall of revenue alone are left as they are. No network, no database."""
import copy

import pytest

from finlit.normalize import sanity, statements
from test_data_faults_789 import AMPVOLTS, DHANI, ENDS12, INDIFRA, NDL, P12, RRP, SIZEMASTERS, _q, _row, _steady, CR

# IMPAL (India Motor Parts & Accessories, standalone): Jun 2026 is about 1/100 of the quarters beside it on every line, EPS included, while its
# results filing of 30 Jul 2026 reports a full quarter (A3-odd-2, 21 Dec 2026)
IMPAL = _q(P12, ENDS12, {
    "revenue": [182.0, 175.08, 193.34, 186.54, 211.67, 188.85, 196.69, 198.71, 230.99, 210.72, 2.34, 221.7],
    "other_income": [None] * 6 + [11.97, 16.72, 6.02, 17.72, 0.1, 16.93],
    "total_income": [None] * 6 + [208.66, 215.43, 237.01, 228.44, 2.44, 238.63],
    "expenses": [None] * 6 + [182.99, 184.52, 213.6, 193.98, 2.17, 205.39],
    "operating_profit": [None] * 6 + [14.06, 14.58, 17.77, 17.14, 0.18, 16.73],
    "finance_costs": [None] * 6 + [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    "depreciation": [None] * 6 + [0.36, 0.39, 0.38, 0.4, 0.0, 0.42],
    "exceptional_items": [None] * 6 + [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    "profit_before_tax": [None] * 6 + [25.67, 30.91, 23.41, 34.46, 0.27, 33.24],
    "tax": [None] * 6 + [5.26, 5.41, 6.23, 1.0, 0.06, 5.57],
    "net_profit": [None] * 6 + [20.41, 25.5, 17.18, 33.46, 0.22, 27.67],
    "eps": [None] * 6 + [16.35, 20.43, 13.77, 26.81, 0.17, 22.17],
    "diluted_shares_cr": [None] * 6 + [1.25] * 6,
})


def test_impal_apr_jun_2026_is_blank_with_its_reason_and_its_neighbours_are_kept():
    raw = copy.deepcopy(IMPAL)
    out, added = sanity.guard_pl(IMPAL)
    i = P12.index("Jun 2026")
    assert sanity.slip_directions(IMPAL) == [(i, True)]
    assert all(v[i] is None for v in out["rows"].values()), "every row of the quarter is blank, EPS included"
    assert out["rows"]["revenue"][i - 1] == 210.72 and out["rows"]["revenue"][i + 1] == 221.7 and out["rows"]["net_profit"][i + 1] == 27.67
    (w,) = out["withheld"]
    assert w["period"] == "Jun 2026" and w["periodEnd"] == "2026-06-30" and w["rule"] == "unit_slip" and w["rows"] == "all"
    assert w["reason"] == "Figures about one hundredth of the quarters beside it; being checked"
    assert added == [w] and IMPAL == raw, "the stored table is never changed; nothing is multiplied back"
    assert sanity.guard_pl(out)[1] == [], "a blank is never judged again"


def test_an_isolated_quarter_one_hundredth_of_its_neighbours_on_every_line_is_blank():
    rows = _steady({4: 0.01})
    t = statements.profit_and_loss(rows, "quarterly")
    i = t["periods"].index("Sep 2025")
    assert all(v[i] is None for v in t["rows"].values())
    assert t["withheld"][0]["reason"] == "Figures about one hundredth of the quarters beside it; being checked"


def test_the_newest_quarter_one_hundredth_is_a_slip_only_when_its_eps_contradicts_it():
    slipped = _steady() + [_row("2026-12-31", 13.0, 0.01)]         # crore lines /100, EPS as filed
    t = statements.profit_and_loss(slipped, "quarterly")
    assert t["rows"]["revenue"][-1] is None and t["withheld"][0]["period"] == "Dec 2026"
    assert t["withheld"][0]["reason"].startswith("Figures about one hundredth")
    shrunk = _steady() + [_row("2026-12-31", 13.0, 0.01, eps=round((13.0 * 0.15 + 0.3) * CR * 0.01 / 5e7, 2))]   # profit and EPS both /100
    t = statements.profit_and_loss(shrunk, "quarterly")
    assert "withheld" not in t and t["rows"]["revenue"][-1] == pytest.approx(0.13)


def test_a_lasting_fall_and_a_fall_of_revenue_alone_are_not_slips():
    rows = _steady({i: 0.01 for i in range(5, 9)})                     # four quarters at the new size: it does not reverse
    for r in rows[5:]:
        r["eps"] = r["eps"] * 0.01
    assert "withheld" not in statements.profit_and_loss(rows, "quarterly")
    assert "withheld" not in statements.profit_and_loss(_steady({5: 0.01, 6: 0.01}), "quarterly")   # two quarters: not isolated
    rows = _steady()
    rows[4]["revenueFromOperations"] *= 0.01                             # revenue /100, the other lines as before (a lost contract)
    rows[4]["income"] = rows[4]["revenueFromOperations"] + rows[4]["otherIncome"]
    assert "withheld" not in statements.profit_and_loss(rows, "quarterly")


def test_the_companies_left_alone_before_are_still_left_alone():
    for t in (SIZEMASTERS, AMPVOLTS, INDIFRA, DHANI, NDL, RRP):
        assert sanity.slip_columns(t) == [], t["periods"][-1]
    # Rrp Semiconductor's 0.01 Cr quarters sit between a 6.0 Cr quarter and a negative one: its neighbours swing, so no size to judge against
    assert sanity.slip_directions({"periods": [], "rows": {}}) == []
    t = statements.profit_and_loss(_steady({4: 100.0}), "quarterly")
    assert t["withheld"][0]["reason"] == "Figures about 100 times the quarters beside it; being checked", "the 100-times slip reads as before"


# Sheela Foam (SFL, consolidated), the second company the new rule found when every stored report was read through the batch route on 21 Dec 2026
# (3,088 reports): FY19 about 1/100 of FY18 and FY20 on every line, EPS included (0.14 against 13.70 and 19.83)
SFL = {"unit": "Cr", "period": "yearly", "periods": ["FY18", "FY19", "FY20", "FY21", "FY22", "FY23", "FY24", "FY25", "FY26"],
       "periodEnds": ["2018-03-31", "2019-03-31", "2020-03-31", "2021-03-31", "2022-03-31", "2023-03-31", "2024-03-31", "2025-03-31", "2026-03-31"], "rows": {
    "revenue": [2004.45, 21.41, 2173.63, 2435.36, 2981.81, 2873.32, 2982.31, 3439.19, 3820.84],
    "other_income": [21.06, 0.29, 39.99, 52.08, 79.16, 86.5, 117.1, 130.92, 54.27],
    "total_income": [2025.51, 21.71, 2213.62, 2487.44, 3060.97, 2959.82, 3099.41, 3570.11, 3875.11],
    "expenses": [1832.02, 19.81, 1945.26, 2163.6, 2764.62, 2686.73, 2866.18, 3492.42, 3701.2],
    "operating_profit": [216.34, 2.09, 300.41, 362.31, 314.94, 297.28, 300.54, 249.92, 393.37],
    "finance_costs": [8.67, 0.1, 13.0, 17.68, 16.97, 21.07, 68.62, 120.54, 95.15],
    "depreciation": [35.24, 0.4, 59.04, 72.87, 80.78, 89.62, 115.79, 182.61, 178.58],
    "exceptional_items": [0.0, 0.0, -11.99, 0.0, 0.0, 0.0, 22.7, 30.59, 7.93],
    "profit_before_tax": [193.49, 1.89, 256.37, 323.84, 296.35, 273.09, 255.93, 108.28, 181.84],
    "tax": [59.78, 0.56, 62.08, 83.69, 77.64, 70.03, 61.42, 12.75, 42.38],
    "net_profit": [133.71, 1.34, 193.43, 240.15, 218.71, 201.15, 182.44, 96.09, 159.61],
    "eps": [13.7, 0.14, 19.83, 24.61, 22.42, 20.62, 16.78, 8.84, 14.68],
    "diluted_shares_cr": [9.76, 9.76, 9.76, 9.76, 9.76, 9.76, 10.87, 10.87, 10.87],
}}


def test_sheela_foam_fy19_is_blank_with_its_reason_and_the_other_years_are_kept():
    out, added = sanity.guard_pl(SFL)
    i = SFL["periods"].index("FY19")
    assert sanity.slip_directions(SFL) == [(i, True)]
    assert all(v[i] is None for v in out["rows"].values())
    assert out["rows"]["revenue"][i - 1] == 2004.45 and out["rows"]["revenue"][i + 1] == 2173.63
    assert added[0]["reason"] == "Figures about one hundredth of the years beside it; being checked"


# ------------------------------------------------------------------------------------------------ every reader of the stored quarters
def _impal_quarterly():
    rows = {k: list(v) for k, v in IMPAL["rows"].items()}
    return {"unit": "Cr", "period": "quarterly", "periods": list(P12), "periodEnds": list(ENDS12), "rows": rows}


def test_the_learn_night_readers_leave_out_the_slipped_quarter():
    """nightfacts.results_of and figures.ttm_stored read the stored quarters straight from the database: no quarter sum, growth rate or
    four-quarter profit takes IMPAL's Apr-Jun 2026 in."""
    import json
    from finlit.learn import figures, nightfacts
    q = _impal_quarterly()
    r = nightfacts.results_of("IMPAL", json.dumps(q))
    assert r["quarters"] == ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]
    assert r["revenue"][3] is None and r["net_profit"][3] is None and r["revenue"][4] == 221.7
    assert figures.ttm_stored(json.dumps(q)) is None                    # four quarters with a blank: no four-quarter profit


def _drf():
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("deep_report_facts", Path(__file__).resolve().parents[1] / "scripts" / "deep_report_facts.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)   # type: ignore[union-attr]
    return m


def test_the_fact_builder_reads_the_slipped_quarter_blank_and_names_each_companys_basis(monkeypatch):
    drf = _drf()
    monkeypatch.setattr(drf.time, "sleep", lambda s: None)
    served = {"meta": {"symbol": "IMPAL", "statement": "standalone"}, "quarterly": {"pl": _impal_quarterly()}}
    monkeypatch.setattr(drf, "get", lambda base, path, *a, **k: {"items": {"IMPAL": served}})
    fin = drf.fetch_financials("http://x", ["IMPAL"], [])
    per, rows = drf.q_rows(fin["IMPAL"])
    assert per[-2] == "Jun 2026" and rows["revenue"][-2] is None and rows["revenue"][-1] == 221.7
    assert drf.basis_of(fin["IMPAL"]) == "standalone" and drf.basis_of({"meta": {"statement": "consolidated"}}) == "consolidated"
    assert drf.basis_of(None) is None and drf.basis_of({}) is None
    agg = drf.standalone_basis([{"symbol": "KAYA", "basis": "standalone"}, {"symbol": "TCS", "basis": "consolidated"}, {"symbol": "X", "basis": None}])
    assert agg["standalone_basis"] == ["KAYA"] and "say 'standalone' when quoting them" in agg["standalone_basis_rule"]
    assert drf.standalone_basis([{"symbol": "TCS", "basis": "consolidated"}]) == {}


def test_sandur_fy19_then_fy23_keeps_only_the_unbroken_years():
    """A3-odd's depth pass (22 Dec 2026): Sandur Manganese's stored tables run FY19, then FY23 to FY26. The rule (#1841, task #789) keeps only
    the latest unbroken run; SANDUMA's stored report was built on 19 Dec, before it, and is rebuilt on its next refresh. Its exact years here."""
    from finlit.normalize import statements
    ends = ["2019-03-31", "2023-03-31", "2024-03-31", "2025-03-31", "2026-03-31"]
    revenue = [702.15, 2125.81, 1252.13, 3135.06, 5088.42]
    rows = [{"period_end": e, "rev": r} for e, r in zip(ends, revenue)]
    t = statements._table(rows, "yearly", {"revenue": lambda r: r["rev"]}, 10)
    assert t["periods"] == ["FY23", "FY24", "FY25", "FY26"] and t["rows"]["revenue"] == revenue[1:]
