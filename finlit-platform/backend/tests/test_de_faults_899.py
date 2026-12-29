"""23 Dec 2026 (for #899; A3-odd-2's read-only check of the live batch, the coordinator's order "find the causes, test-first"). Figures as stored
on the live site, read on 23 Dec 2026 06:25-06:44 UTC (docs/data-faults/2026-12-23-de-lists.json):
  * a latest balance-sheet year in the wrong unit (normalize/sanity.py rule 4b): Navneet Education's FY26 is about one hundredth of FY25 (capital
    0.44 against 44.24, total assets 25.66 against 2,353.87), its FY26 profit and loss too (revenue 17.21 against 1,785.72); East Coast Steel,
    Hittco Tools and Team24 Consumer about 100 times. Rule 4 never judges the latest year; share capital is the witness here;
  * debt / equity below zero (snapshot._de_checks): NDTV's losses since March (Jun and Sep 2026 quarters, 144.91 Cr) are more than its March
    equity (128.26 Cr), so the provider's later balance sheet below zero is explained and said so; Ajwa Fun World's are not (it made money), so
    the note no longer says the provider's equity is below zero; borrowings below zero (Krishanveer Forge: -1.81 Cr) give no debt / equity;
    a year without a borrowings line is not "borrowings Rs 0.00 Cr";
  * normalize/faults.py lists "de_vs_statements" (the provider's figure against the latest year's own, 0.00 counted: MPS 0.00 against 0.07,
    Kokuyo Camlin 0.00 against 0.08, Repro India 0.02 against 0.47) and "borrowings_negative"."""
from finlit import snapshot
from finlit.normalize import faults, ratios, sanity

Y3 = ["FY24", "FY25", "FY26"]
E3 = ["2024-03-31", "2025-03-31", "2026-03-31"]


def _t(period, periods, ends, rows):
    return {"unit": "Cr", "period": period, "periods": periods, "periodEnds": ends, "rows": rows}


def _section(bs_rows, pl_rows, q=None):
    pl_rows = {"tax": [0.0] * 3, **pl_rows}   # a line more, as every full report holds (a table with revenue and net profit alone is the second source's, whose figure is total income: task #944)
    return {"yearly": {"bs": _t("yearly", Y3, E3, bs_rows), "pl": _t("yearly", Y3, E3, pl_rows)}, "quarterly": {"pl": q} if q else {}}


NAVNEET = _section({"equity_capital": [45.24, 44.24, 0.44], "total_equity": [1293.4, 1834.4, 20.42], "borrowings": [245.11, 182.23, 0.36],
                    "total_assets": [1747.22, 2353.87, 25.66]},
                   {"revenue": [1751.27, 1785.72, 17.21], "expenses": [1456.14, 1466.95, 14.51], "net_profit": [251.57, 758.41, 3.52]})
EAST_COAST = _section({"equity_capital": [5.4, 5.4, 539.65], "total_equity": [19.38, 19.23, 1975.15], "total_assets": [28.83, 22.23, 2504.98]},
                      {"revenue": [19.76, 15.52, 1681.87], "net_profit": [-0.03, -0.15, 57.67]})
HITTCO = _section({"equity_capital": [6.32, 6.32, 648.1], "total_equity": [3.46, 3.42, 331.19], "total_assets": [8.35, 10.16, 875.17]},
                  {"revenue": [5.97, 6.95, 8.1], "net_profit": [0.21, 0.04, -0.71]})
TEAM24 = _section({"equity_capital": [11.65, 25.65, 2565.0], "total_equity": [-3.7, 12.84, 1314.99], "total_assets": [0.21, 12.86, 1347.34]},
                  {"revenue": [None, 0.23, 153.97], "net_profit": [-0.38, 2.54, 30.55]})


def _withheld(section, table):
    return [(w["period"], w["rule"]) for w in sanity.withheld_of(section) if w["table"] == table]


def test_navneet_latest_year_about_one_hundredth_is_withheld_balance_sheet_and_profit_and_loss():
    out, changed = sanity.guard_financials(NAVNEET, sanity.today_ist())
    assert changed
    assert _withheld(out, "yearly balance sheet") == [("FY26", "unit_slip_bs")]
    assert _withheld(out, "yearly") == [("FY26", "unit_slip")]
    bs, pl = out["yearly"]["bs"], out["yearly"]["pl"]
    assert bs["rows"]["total_assets"] == [1747.22, 2353.87, None] and bs["rows"]["equity_capital"] == [45.24, 44.24, None]
    assert pl["rows"]["revenue"] == [1751.27, 1785.72, None] and pl["rows"]["net_profit"] == [251.57, 758.41, None]
    assert bs["withheld"][0]["reason"] == "Balance sheet about one hundredth of the year before, share capital too; being checked"
    assert pl["withheld"][0]["reason"] == "Figures about one hundredth of the year before, as is that year's balance sheet; being checked"
    again, changed2 = sanity.guard_financials(out, sanity.today_ist())
    assert not changed2 and again is out                                               # twice changes nothing more
    assert NAVNEET["yearly"]["bs"]["rows"]["total_assets"][2] == 25.66                  # the stored section is never changed


def test_east_coast_steel_hittco_and_team24_about_100_times_are_withheld():
    out = sanity.guard_financials(EAST_COAST, sanity.today_ist())[0]
    assert _withheld(out, "yearly balance sheet") == [("FY26", "unit_slip_bs")] and _withheld(out, "yearly") == [("FY26", "unit_slip")]
    assert out["yearly"]["bs"]["withheld"][0]["reason"] == "Balance sheet about 100 times the year before, share capital too; being checked"
    out = sanity.guard_financials(HITTCO, sanity.today_ist())[0]                       # revenue 8.10 against 6.95: the profit and loss stays
    assert _withheld(out, "yearly balance sheet") == [("FY26", "unit_slip_bs")] and _withheld(out, "yearly") == []
    assert out["yearly"]["pl"]["rows"]["revenue"] == [5.97, 6.95, 8.1]
    out = sanity.guard_financials(TEAM24, sanity.today_ist())[0]                       # FY25 revenue 0.23: 669 times, out of the band
    assert _withheld(out, "yearly balance sheet") == [("FY26", "unit_slip_bs")] and _withheld(out, "yearly") == []


def test_real_changes_of_size_are_never_judged():
    def bs(capital, assets, equity):
        return _t("yearly", Y3, E3, {"equity_capital": capital, "total_assets": assets, "total_equity": equity})
    assert sanity.guard_bs(bs([10.0, 10.0, 1000.0], [50.0, 52.0, 150.0], [40.0, 41.0, 140.0]))[1] == []      # capital x100, assets x3: a share issue
    assert sanity.guard_bs(bs([10.0, 10.0, 12.0], [50.0, 52.0, 5200.0], [40.0, 41.0, 4100.0]))[1] == []      # assets x100, capital the same: a merger
    assert sanity.guard_bs(bs([10.0, 10.0, 0.1], [50.0, 52.0, 0.5], [40.0, 41.0, 140.0]))[1] == []           # equity did not move with them
    assert sanity.guard_bs(bs([None, None, 1000.0], [None, None, 5200.0], [None, None, 4100.0]))[1] == []    # one year: nothing to compare
    one = _t("yearly", ["FY26"], ["2026-03-31"], {"equity_capital": [0.44], "total_assets": [25.66], "total_equity": [20.42]})
    assert sanity.guard_bs(one)[1] == []


def test_the_build_path_withholds_the_same_profit_and_loss_year():
    bs, added = sanity.guard_bs(NAVNEET["yearly"]["bs"], NAVNEET["yearly"]["pl"])
    assert [a["period"] for a in added] == ["FY26"]
    pl, more = sanity.guard_latest_pl(NAVNEET["yearly"]["pl"], bs)
    assert [m["period"] for m in more] == ["FY26"] and pl["rows"]["revenue"][2] is None
    assert sanity.guard_latest_pl(pl, bs)[1] == []                                     # twice changes nothing more
    clean = _t("yearly", Y3, E3, {"revenue": [100.0, 110.0, 121.0]})
    assert sanity.guard_latest_pl(clean, NAVNEET["yearly"]["bs"]) == (clean, [])      # a balance sheet with nothing withheld: untouched


def _view(de):
    return {"latest": {"debt_to_equity": {"value": de, "period": "TTM", "rule": ratios.RULE_PROVIDER, "label": "Debt / equity"}},
            "history": {"periods": [], "rows": {}}, "groups": [{"keys": ["debt_to_equity", "roe"]}], "blanks": {}}


def _bs(periods, ends, borrowings, equity):
    rows = {"total_equity": equity}
    if borrowings is not None:
        rows["borrowings"] = borrowings
    return {"period": "yearly", "periods": periods, "periodEnds": ends, "rows": rows}


def _q(net_profit, periods=("Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"), ends=("2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30")):
    return {"period": "quarterly", "periods": list(periods), "periodEnds": list(ends), "rows": {"net_profit": list(net_profit)}}


NDTV = _bs(["FY25", "FY26"], ["2025-03-31", "2026-03-31"], [261.05, 186.02], [58.73, 128.26])


def test_ndtv_losses_since_march_explain_the_providers_equity_below_zero_and_are_named():
    v = _view(-19.27)
    snapshot._de_checks(v, NDTV, "NDTV", _q([-80.25, -97.84, -81.64, -63.27]))
    assert "debt_to_equity" not in v["latest"]
    assert v["blanks"]["debt_to_equity"] == (
        "Debt / equity is not shown: the latest balance sheet the data provider holds (after Mar 2026) has shareholders' equity below zero, "
        "where the ratio says the opposite of the truth. The FY26 balance sheet in the tables gives 1.45 (borrowings Rs 186.02 Cr against equity "
        "Rs 128.26 Cr). Losses since then (Rs 144.91 Cr in the 2 quarters to Sep 2026) are more than that equity.")


def test_ajwa_and_a_report_without_later_quarters_do_not_claim_the_providers_equity_is_below_zero():
    ajwa = _bs(["FY25", "FY26"], ["2025-03-31", "2026-03-31"], [4.49, 0.92], [-1.88, 47.37])
    v = _view(-0.02)
    snapshot._de_checks(v, ajwa, "526628", _q([54.59, 0.04, 0.27, -0.40]))   # Jun 0.27, Sep -0.40: a loss of 0.13, far under 47.37
    assert "debt_to_equity" not in v["latest"]
    reason = v["blanks"]["debt_to_equity"]
    assert reason == ("Debt / equity is not shown: the data provider's figure (-0.02) is below zero, which only equity below zero gives, but "
                      "the FY26 balance sheet in the tables has equity of Rs 47.37 Cr and the results since do not explain a fall below zero. "
                      "The FY26 balance sheet in the tables gives 0.02 (borrowings Rs 0.92 Cr against equity Rs 47.37 Cr).")
    assert "has shareholders' equity below zero" not in reason
    v = _view(-19.27)
    snapshot._de_checks(v, NDTV, "NDTV")                                                 # no quarters read: not explained either
    assert v["blanks"]["debt_to_equity"].startswith("Debt / equity is not shown: the data provider's figure (-19.27) is below zero")
    v = _view(-3.0)
    snapshot._de_checks(v, _bs(["FY26"], ["2026-03-31"], [50.0], [-10.0]), "X")          # its own March equity is below zero too: as before
    assert v["blanks"]["debt_to_equity"] == snapshot.DE_NEGATIVE.format(month="the latest year in the tables")


def test_borrowings_below_zero_give_no_debt_to_equity():
    krishanveer = _bs(Y3, E3, [-1.14, -3.42, -1.81], [39.08, 42.42, 51.44])
    v = _view(-0.02)
    snapshot._de_checks(v, krishanveer, "513369", _q([1.0, 1.0, 1.0, 0.96]))
    assert "debt_to_equity" not in v["latest"]
    assert v["blanks"]["debt_to_equity"] == ("Debt / equity is not shown: the FY26 balance sheet as the data provider sends it has borrowings "
                                             "below zero (Rs -1.81 Cr), which no balance sheet can have.")
    v = _view(0.05)
    snapshot._de_checks(v, krishanveer, "513369")
    assert "debt_to_equity" not in v["latest"] and v["blanks"]["debt_to_equity"].startswith("Debt / equity is not shown: the FY26 balance sheet")


def test_a_year_without_a_borrowings_line_is_never_borrowings_rs_0():
    v = _view(1.03)
    snapshot._de_checks(v, _bs(["FY26"], ["2026-03-31"], None, [120.0]), "EVONILE")
    assert v["latest"]["debt_to_equity"]["value"] == 1.03 and "note" not in v["latest"]["debt_to_equity"] and v["blanks"] == {}
    v = _view(-2.0)
    snapshot._de_checks(v, _bs(["FY26"], ["2026-03-31"], None, [120.0]), "EVONILE")
    assert "Rs 0.00 Cr" not in v["blanks"]["debt_to_equity"] and "balance sheet in the tables gives" not in v["blanks"]["debt_to_equity"]
    assert snapshot._own_de(_bs(["FY26"], ["2026-03-31"], [None], [120.0])) is None


def _fin(borrowings, equity):
    return {"yearly": {"bs": _t("yearly", ["FY25", "FY26"], ["2025-03-31", "2026-03-31"], {"borrowings": borrowings, "total_equity": equity})}}


def _ratios(de):
    return {"latest": {"debt_to_equity": {"value": de, "period": "TTM", "rule": ratios.RULE_PROVIDER}}, "blanks": {}}


def test_faults_list_the_providers_figure_against_the_latest_years_own():
    mps = faults.faults_of(_fin([0.0, 40.25], [478.44, 596.33]), _ratios(0.0))
    assert [(g["fault"], g["table"], g["period"], g["periodEnd"]) for g in mps] == [("de_vs_statements", "ratios", "debt_to_equity", "2026-03-31")]
    assert mps[0]["reason"] == ("Debt / equity 0.00 (the data provider's latest) against 0.07 from the FY26 balance sheet "
                                "(borrowings Rs 40.25 Cr against equity Rs 596.33 Cr)")
    assert [g["fault"] for g in faults.faults_of(_fin([41.11, 26.48], [302.45, 321.98]), _ratios(0.0))] == ["de_vs_statements"]    # Kokuyo Camlin
    assert [g["fault"] for g in faults.faults_of(_fin([71.45, 165.97], [382.2, 349.62]), _ratios(0.02))] == ["de_vs_statements"]   # Repro India
    assert faults.faults_of(_fin([20.0, 27.0], [100.0, 100.0]), _ratios(0.25)) == []          # 0.25 against 0.27: agree
    assert faults.faults_of(_fin([0.0, 0.0], [100.0, 100.0]), _ratios(0.03)) == []            # 0.03 against 0.00: under 0.05 apart
    no_line = {"yearly": {"bs": _t("yearly", ["FY26"], ["2026-03-31"], {"total_equity": [120.0]})}}
    assert faults.faults_of(no_line, _ratios(1.03)) == []                                     # own figure unknown: not compared
    assert faults.faults_of(_fin([0.0, 40.25], [478.44, 596.33]), {"latest": {}, "blanks": {}}) == []


def test_faults_list_borrowings_below_zero():
    got = faults.faults_of({"yearly": {"bs": _t("yearly", Y3, E3, {"borrowings": [-1.14, -3.42, -1.81], "total_equity": [39.08, 42.42, 51.44]})}})
    assert [(g["fault"], g["period"]) for g in got] == [("borrowings_negative", "FY24"), ("borrowings_negative", "FY25"), ("borrowings_negative", "FY26")]
    assert got[2]["reason"] == "Borrowings below zero (Rs -1.81 Cr) as the data provider sends them; debt / equity is not shown"
