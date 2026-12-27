"""FinLit's own ROCE (27 Dec 2026, coordinator): one basis for every company, with its working; blank with its reason where it has no meaning."""
import json
from datetime import date

from finlit import snapshot

TODAY = date(2026, 12, 27)
Q_ENDS = ["2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]


def tables(pbt_q=(100.0, 110.0, 120.0, 130.0), fc_q=(10.0, 10.0, 10.0, 10.0), q_ends=Q_ENDS, ta=(1500.0, 2000.0), cl=(500.0, 600.0)):
    pl = {"periods": ["FY25", "FY26"], "periodEnds": ["2025-03-31", "2026-03-31"], "rows": {"profit_before_tax": [300.0, 420.0], "finance_costs": [30.0, 40.0]}}
    pl_q = {"periods": ["Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"][-len(q_ends):] if len(q_ends) <= 4 else None, "periodEnds": list(q_ends),
            "rows": {"profit_before_tax": list(pbt_q), "finance_costs": list(fc_q)}}
    bs = {"periods": ["FY25", "FY26"], "periodEnds": ["2025-03-31", "2026-03-31"], "rows": {"total_assets": list(ta), "current_liabilities": list(cl)}}
    return pl, pl_q, bs


def view(provider=7.29):
    return {"latest": {"roce": {"value": provider, "period": "TTM", "label": "ROCE", "unit": "%", "better": "higher", "group": "returns", "rule": "finedge"}},
            "history": {"periods": ["FY25", "FY26"], "rows": {"roce": [9.0, 7.29]}}, "groups": [{"id": "returns", "keys": ["roe", "roce"]}], "blanks": {}}


# the half-year balance sheet at 30 Sep 2026 (rupees), as RESULTS-READER stores it: capital Rs 1,500 Cr against 1,400 Cr at 31 Mar (within a third)
SHEET = {"period_end": "2026-09-30", "assets": 2_100 * 1e7, "currentLiabilities": 600 * 1e7, "role": "current"}


def run(v, pl, pl_q, bs, lender=False, symbol="TESTCO", today=TODAY, sheet=SHEET):
    snapshot.finlit_roce(v, pl, pl_q, bs, lender, symbol, today, sheet)
    return v


def test_latest_is_the_last_four_quarters_over_the_newest_capital_with_both_dates():
    v = run(view(), *tables())
    e = v["latest"]["roce"]
    assert e["value"] == round((460 + 40) / 1500 * 100, 2) and e["period"] == "TTM" and e["rule"] == "finlit" and e["roceBasis"] == "C"   # 33.33
    assert e["note"] == ("FinLit's ROCE: profit before tax plus finance costs for the four quarters to Sep 2026 (₹500.00 crore), over total assets "
                         "less current liabilities at 30 Sep 2026 (₹1,500.00 crore).")
    assert e["basis"] == "Four quarters to Sep 2026 · capital at 30 Sep 2026"


def test_without_the_half_year_sheet_the_full_year_stands_profit_and_capital_of_one_date():
    # rule C needs the capital at the four quarters' last half-year end (30 Sep 2026); never four quarters over March capital
    e = run(view(), *tables(), sheet=None)["latest"]["roce"]
    assert e["period"] == "FY26" and e["roceBasis"] == "B" and e["value"] == round(460 / 1400 * 100, 2) and e["basis"] == "FY26 · year to Mar 2026"
    assert e["note"].endswith("FinLit holds no balance sheet for 30 Sep 2026, so the latest full year is shown, profit and capital of the same date.")
    old = {"period_end": "2025-09-30", "assets": 9e10, "currentLiabilities": 1e10}       # older than the year-end sheet: no use
    assert run(view(), *tables(), sheet=old)["latest"]["roce"]["roceBasis"] == "B"


def test_capital_changed_by_more_than_a_third_gives_the_full_year():
    # IKS's shape: an acquisition lifted capital from 1,400 to 2,100 crore between 31 Mar and 30 Sep 2026
    big = {"period_end": "2026-09-30", "assets": 2_800 * 1e7, "currentLiabilities": 700 * 1e7}
    e = run(view(), *tables(), sheet=big)["latest"]["roce"]
    assert e["roceBasis"] == "B" and e["period"] == "FY26"
    assert "Capital changed by more than a third between 31 Mar 2026 and 30 Sep 2026 (₹1,400.00 crore to ₹2,100.00 crore)" in e["note"]
    assert run(view(), *tables(), sheet=None)["history"]["rows"]["roce"] == [33.0, round(460 / 1400 * 100, 2)]   # the year row: each year's own capital


def test_history_is_whole_years_each_over_its_own_year_end_capital():
    v = run(view(), *tables())
    assert v["history"]["rows"]["roce"] == [round(330 / 1000 * 100, 2), round(460 / 1400 * 100, 2)]    # 33.0, 32.86: never the TTM figure


def test_a_half_yearly_filer_counts_two_half_years_as_twelve_months():
    pl, pl_q, bs = tables(pbt_q=(200.0, 260.0), fc_q=(20.0, 20.0), q_ends=["2026-03-31", "2026-09-30"])
    pl_q["periods"] = ["Mar 2026", "Sep 2026"]
    e = run(view(), pl, pl_q, bs)["latest"]["roce"]
    assert e["value"] == round(500 / 1500 * 100, 2) and "two half-years to Sep 2026" in e["note"]


def test_a_gap_of_ours_in_the_quarters_is_blank_with_its_reason_never_a_15_or_24_month_year():
    for pl, pl_q, bs in (tables(q_ends=["2024-12-31", "2025-03-31", "2026-03-31", "2026-09-30"]),          # Dhanuka's shape: a quarter missing
                         tables(pbt_q=(100.0, None, 120.0, 130.0))):                                       # TIMKEN's shape: a blank quarter
        v = run(view(), pl, pl_q, bs)
        assert "roce" not in v["latest"] and v["blanks"]["roce"] == "No ROCE: the quarters FinLit holds are incomplete, so the last twelve months can't be added up."
    pl, pl_q, bs = tables()
    del pl_q["rows"]["profit_before_tax"]                                                                   # HEG's shape: revenue and profit only
    assert run(view(), pl, pl_q, bs)["blanks"]["roce"].startswith("No ROCE: the quarters FinLit holds are incomplete")


def test_an_old_gap_does_not_stop_four_complete_newest_quarters():
    pl, pl_q, bs = tables(pbt_q=(50.0, 60.0, 100.0, 110.0, 120.0, 130.0), fc_q=(5.0, 5.0, 10.0, 10.0, 10.0, 10.0),
                          q_ends=["2024-06-30", "2024-09-30"] + Q_ENDS)                                     # a year missing before the newest four
    pl_q["periods"] = ["Jun 2024", "Sep 2024", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]
    assert run(view(), pl, pl_q, bs)["latest"]["roce"]["period"] == "TTM"


def test_no_quarters_at_all_gives_the_latest_full_year_labelled():
    pl, pl_q, bs = tables(pbt_q=(), fc_q=(), q_ends=[])
    pl_q["periods"] = []
    e = run(view(), pl, pl_q, bs)["latest"]["roce"]
    assert e["period"] == "FY26" and e["value"] == round(460 / 1400 * 100, 2) and e["basis"] == "FY26 · year to Mar 2026"
    assert "FinLit holds fewer than four quarters, so the latest full year is shown." in e["note"]


def test_fewer_than_four_quarters_gives_the_latest_full_year():
    pl, pl_q, bs = tables(pbt_q=(120.0, 130.0), fc_q=(10.0, 10.0), q_ends=["2026-06-30", "2026-09-30"])
    pl_q["periods"] = ["Jun 2026", "Sep 2026"]
    assert run(view(), pl, pl_q, bs)["latest"]["roce"]["period"] == "FY26"


def test_lenders_and_insurers_are_blank_with_their_reason_and_leave_the_groups():
    v = run(view(), *tables(), lender=True)
    assert "roce" not in v["latest"] and "roce" not in v["history"]["rows"] and v["blanks"]["roce"] == snapshot.ROCE_LENDER
    assert v["groups"][0]["keys"] == ["roe"]
    v = run(view(), *tables(), symbol="ICICIGI")
    assert v["blanks"]["roce"] == snapshot.ROCE_INSURER


def test_capital_zero_or_negative_and_old_statements_are_blank_with_their_reason():
    v = run(view(), *tables(ta=(1500.0, 500.0), cl=(500.0, 600.0)), sheet=None)
    assert "roce" not in v["latest"] and v["blanks"]["roce"] == "No ROCE: total assets less current liabilities at 31 Mar 2026 is zero or negative (₹-100.00 crore), so there is no capital to measure against."
    v = run(view(), *tables(), today=date(2028, 6, 1))   # 20 months after the Sep 2026 quarter
    assert v["blanks"]["roce"].startswith("No ROCE: the newest statements FinLit holds end on") and "roce" not in v["latest"]


def test_a_loss_stands_negative():
    e = run(view(), *tables(pbt_q=(-100.0, -110.0, -120.0, -130.0)))["latest"]["roce"]
    assert e["value"] == round((-460 + 40) / 1500 * 100, 2) < 0


def test_one_setting_brings_back_the_providers_figure(monkeypatch):
    monkeypatch.setattr(snapshot, "ROCE_BASIS", "provider")
    v = run(view(), *tables())
    assert v["latest"]["roce"]["value"] == 7.29 and v["latest"]["roce"]["rule"] == "finedge" and v["history"]["rows"]["roce"] == [9.0, 7.29]


def test_the_one_off_check_reads_the_same_four_quarters():
    from finlit import oneoff
    pl, pl_q, bs = tables(pbt_q=(100.0, 300.0, 120.0, 130.0))
    pl_q["rows"]["exceptional_items"] = [0.0, 200.0, 0.0, 0.0]
    v = run(view(), pl, pl_q, bs)
    e = oneoff.one_off(pl, pl_q, bs, v["latest"], None, newer_capital=1500.0)["roce"]
    assert e["level"] == "some" and e["basis"] == "four_quarters_over_latest_capital" and e["exceptionalCr"] == 200.0 and e["period"] == "the four quarters to Sep 2026"


def _row(sym, cap, roce, finlit=None, provider=None, c=True):
    m = {"market_cap": cap, "roce": roce, "roce_3y": roce}
    if finlit is not None:
        m.update(roce_finlit=1.0 if finlit else 0.0, roce_provider=provider, roce_3y_provider=provider, roce_c=1.0 if (finlit and c) else 0.0)
    return {"symbol": sym, "name": sym, "metrics": json.dumps(m)}


def test_the_screener_column_holds_one_basis_and_switches_at_95_percent_of_large_rows():
    import math
    from finlit.screener.data import Table
    # 1 of 2 large rows rebuilt: below 95%, so every row shows the provider's figure (the rebuilt one its kept provider figure)
    t = Table([_row("A", 5000, 14.79, True, 51.73), _row("B", 5000, 20.0), _row("SMALL", 50, 9.0, True, 8.0)], {}, {})
    assert t.roce_basis == "provider" and t.roce_share == 0.5
    assert [t.cols["roce"][t.symbols.index(s)] for s in ("A", "B", "SMALL")] == [51.73, 20.0, 8.0]
    # every large row rebuilt: FinLit's basis; a row not yet rebuilt shows none rather than the other basis
    t = Table([_row("A", 5000, 14.79, True, 51.73), _row("B", 5000, 21.0, True, 20.0), _row("OLD", 500, 9.0)], {}, {})
    assert t.roce_basis == "finlit"
    assert t.cols["roce"][t.symbols.index("A")] == 14.79 and math.isnan(t.cols["roce"][t.symbols.index("OLD")])
    # every large row on FinLit's own, but most on the labelled year (B), not on rule C: the provider's column still serves
    t = Table([_row("A", 5000, 14.79, True, 51.73, c=False), _row("B", 5000, 21.0, True, 20.0, c=False), _row("C", 5000, 30.0, True, 31.0)], {}, {})
    assert t.roce_share == 1.0 and t.roce_c_share == round(1 / 3, 4) and t.roce_basis == "provider" and t.cols["roce"][t.symbols.index("A")] == 51.73


def test_the_providers_figure_is_kept_for_the_change_over_and_never_served():
    from finlit.auth.entitlements import redact_section
    v = run(view(), *tables())
    assert v["roceProvider"] == {"value": 7.29, "period": "TTM", "history": [9.0, 7.29]}
    data = {**v, "valuationHistory": {"rows": {}, "periods": []}, "history": {"periods": ["FY25", "FY26"], "rows": dict(v["history"]["rows"])}}
    for plan in ("free", "gold"):
        assert "roceProvider" not in redact_section("ratios", json.loads(json.dumps(data)), plan)


def test_newest_sheet_takes_a_filed_half_year_newer_than_every_year_held():
    from datetime import date as d
    from finlit.resultsread.statements import newest_sheet
    rows = [{"statement": "bs", "period_end": d(2026, 9, 30), "role": "current", "row": {"assets": 6.7e11, "currentLiabilities": 2.9e11}},
            {"statement": "bs", "period_end": d(2026, 3, 31), "role": "comparative", "row": {"assets": 4.0e11, "currentLiabilities": 2.0e11}}]
    got = newest_sheet(rows, [{"period_end": 20260331}])
    assert got == {"period_end": "2026-09-30", "assets": 6.7e11, "currentLiabilities": 2.9e11, "role": "current"}
    assert newest_sheet(rows, [{"period_end": 20270331}]) is None                                   # a newer year held: nothing
    assert newest_sheet([{**rows[0], "row": {"assets": 6.7e11}}], [{"period_end": 20260331}]) is None   # no current liabilities printed
