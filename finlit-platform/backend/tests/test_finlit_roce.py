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


def run(v, pl, pl_q, bs, lender=False, symbol="TESTCO", today=TODAY, sheet=SHEET, serve=True):
    """The rules as served once the switch is on (feature_flags "roce_finlit"); serve=False is the state as merged."""
    snapshot.finlit_roce(v, pl, pl_q, bs, lender, symbol, today, sheet, serve=serve)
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


def _row(sym, cap, provider, mine=None, c=True):
    m = {"market_cap": cap, "roce": provider, "roce_3y": provider}
    if mine is not None:
        m.update(roce_finlit=1.0, roce_finlit_value=mine, roce_3y_finlit=mine, roce_c=1.0 if c else 0.0, roce_provider=provider, roce_3y_provider=provider)
    return {"symbol": sym, "name": sym, "metrics": json.dumps(m)}


def test_the_screener_column_holds_one_basis_and_moves_whole_at_the_switch(monkeypatch):
    import math
    from finlit.screener import data
    rows = [_row("A", 5000, 51.73, 14.79), _row("B", 5000, 20.0, 21.0, c=False), _row("OLD", 500, 9.0)]
    t = data.Table(rows, {}, {})                                           # the switch off (as merged): the provider's figure in every row
    assert t.roce_basis == "provider" and [t.cols["roce"][t.symbols.index(s)] for s in ("A", "B", "OLD")] == [51.73, 20.0, 9.0]
    assert t.roce_share == 1.0 and t.roce_c_share == 0.5                    # what the switch guard reads
    # a blank leaves nothing to count: a row with no figure (a gap of ours) counts against the share, one blank for a stated reason (a
    # lender) leaves the base
    gap = {"symbol": "GAP", "name": "GAP", "metrics": json.dumps({"market_cap": 5000, "roce": 10.0, "roce_finlit": 1.0, "roce_out": 0.0})}
    lender = {"symbol": "BANK", "name": "BANK", "metrics": json.dumps({"market_cap": 5000, "roce": 12.0, "roce_finlit": 1.0, "roce_out": 1.0})}
    t = data.Table(rows + [gap, lender], {}, {})
    assert t.roce_share == round(2 / 3, 4) and t.roce_out == 1
    monkeypatch.setitem(data.ROCE_SERVE, "on", True)
    t = data.Table(rows, {}, {})                                           # on: FinLit's own in every row at once; a row without it shows none
    assert t.roce_basis == "finlit" and t.cols["roce"][t.symbols.index("A")] == 14.79 and math.isnan(t.cols["roce"][t.symbols.index("OLD")])


def test_merging_changes_nothing_served_the_switch_off():
    v = view()
    before = json.loads(json.dumps(v))
    run(v, *tables(), serve=False)
    mine = v.pop("roceFinlit")
    assert v == before                                                      # latest, history, blanks, groups: the provider's, byte for byte
    assert mine["latest"]["value"] == round(500 / 1500 * 100, 2) and mine["latest"]["roceBasis"] == "C" and mine["blank"] is None
    lv = view()
    run(lv, *tables(), lender=True, serve=False)
    assert lv["latest"]["roce"]["value"] == 7.29 and lv["roceFinlit"]["blank"] == snapshot.ROCE_LENDER


def test_the_providers_figure_is_kept_for_the_change_over_and_never_served():
    from finlit.auth.entitlements import redact_section
    v = run(view(), *tables())
    assert v["roceProvider"] == {"value": 7.29, "period": "TTM", "history": [9.0, 7.29]}          # kept beside once the switch is on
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


def test_a_rebuild_before_the_switch_serves_every_roce_exactly_as_before(reliance_bundle):
    # the recorded Reliance bundle, built as merged (switch off): the page, the screener row, presets, SWOT and FinLit AI's card all read the
    # provider's figure; FinLit's own is stored beside and never served
    from finlit.auth.entitlements import redact_section
    from finlit.screener import data as sdata
    from finlit.snapshot import build
    from finlit.swot.data import _roce3
    s = build(reliance_bundle)
    r = s["ratios"]
    assert r["latest"]["roce"]["value"] == 7.29 and r["latest"]["roce"]["period"] == "FY26" and r["latest"]["roce"].get("rule") != "finlit"
    assert r["roceFinlit"]["latest"]["value"] == round(57918 / 836029 * 100, 2) and "roceProvider" not in r
    from finlit.screener.compute import compute
    metrics = compute(s)
    assert metrics["roce"] == 7.29 and metrics["roce_provider"] == 7.29 and metrics["roce_finlit_value"] == 6.93 and metrics.get("roce_basis") is None
    t = sdata.Table([{"symbol": "RELIANCE", "name": "Reliance", "metrics": json.dumps(metrics)}], {}, {})
    assert t.roce_basis == "provider" and t.cols["roce"][0] == 7.29                           # screener column, presets and medians
    assert _roce3(metrics, False) == metrics["roce_3y"]                                       # SWOT
    for plan in ("free", "gold"):                                                            # the page and FinLit AI's card read the served section
        served = redact_section("ratios", json.loads(json.dumps(r)), plan)
        assert "roceFinlit" not in served and "roceProvider" not in served
        assert served["latest"].get("roce", {}).get("value") in (7.29, None)               # None: a plan that can't see ROCE


# Four companies read from their own Q2 FY27 filings stored by FinLit (27 Dec 2026): the provider's ROCE is the last four quarters' PBT +
# finance costs over total assets less current liabilities at 30 Sep 2026, to the hundredth. Each bought, raised or split off capital since
# March, so FinLit shows the labelled year for them until the capital line no longer applies (rule C needs capital within a third of the year end).
FOUR = {   # symbol: (four quarters' PBT, finance costs, capital at 31 Mar 2026 in Rs Cr, filed 30 Sep 2026 sheet in rupees, provider's ROCE)
    "IKS": ([231.77, 258.36, 256.25, 273.21], [23.34, 12.68, 10.11, 101.92], 3297.83, (109938.94e6, 14005.51e6), 12.17),
    "CPPLUS": ([127.24, 227.92, 190.63, 251.86], [5.08, 7.69, 4.31, 5.96], 2013.06, (67244.81e6, 28934.98e6), 21.42),
    "VEDL": ([4746.0, 5908.0, 7189.0, 8390.0], [989.0, 737.0, 662.0, 696.0], 198214.0, (88445e7, 31771e7), 51.73),
    "GABRIEL": ([71.92, 91.79, 90.52, 99.87], [3.2, 5.29, 5.98, 14.73], 2182.83, (50398.09e6, 11843.74e6), 9.94),
}


def test_four_filed_september_sheets_reproduce_the_providers_roce_and_the_capital_line_sends_them_to_the_year():
    for sym, (pbt, fc, mar_cap, (ta, cl), provider) in FOUR.items():
        sheet = {"period_end": "2026-09-30", "assets": ta, "currentLiabilities": cl}
        sep_cap = (ta - cl) / 1e7
        # the same capital at the year end: rule C, and the provider's figure exactly
        pl, pl_q, bs = tables(pbt_q=tuple(pbt), fc_q=tuple(fc), ta=(sep_cap * 2, sep_cap + 1000.0), cl=(sep_cap, 1000.0))
        e = run(view(), pl, pl_q, bs, symbol=sym, sheet=sheet)["latest"]["roce"]
        assert e["roceBasis"] == "C" and e["value"] == provider, sym
        # the real March capital: moved by more than a third, so the labelled year, with both capitals in the note
        pl, pl_q, bs = tables(pbt_q=tuple(pbt), fc_q=tuple(fc), ta=(mar_cap * 2, mar_cap + 1000.0), cl=(mar_cap, 1000.0))
        e = run(view(), pl, pl_q, bs, symbol=sym, sheet=sheet)["latest"]["roce"]
        assert e["roceBasis"] == "B" and "Capital changed by more than a third" in e["note"], sym
