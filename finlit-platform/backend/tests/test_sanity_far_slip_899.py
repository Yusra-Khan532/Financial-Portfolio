"""23 Dec 2026 (for #899; C2's measure of A3-odd's #2434 data notes, the coordinator's yes): normalize/sanity.py rule 5, a run of years in a
FAR unit. Glittek Granites (513528, standalone) as served on 23 Dec 2026 (tests/fixtures/sanity/glittek_513528_yearly.json): FY19-FY21 are about
100,000 times FY22-FY26 in every table (share capital 1,329,085 "Cr" against 13.29, total assets 3,791,453 against 33.38, revenue 2,101,057
against 9.17), while the share count stays 2.6 crore. Rules 1, 4 and 4b judge only "about 100 times", and rule 4's "revenue grew with it" lets a
year through when its profit and loss is in the same wrong unit, so the three years reached 5-year growth rates and history (a deep report's
"Sales 5-yr" of -96.8%). The guard withholds such years in the balance sheet, the profit and loss and the cash flow, with the reason; nothing is
multiplied back, and the 40-250 times rules are unchanged."""
import copy
import json
from pathlib import Path

from finlit.normalize import sanity

FIX = json.loads((Path(__file__).parent / "fixtures" / "sanity" / "glittek_513528_yearly.json").read_text())
GLITTEK = {"yearly": FIX["yearly"], "quarterly": {}}
Y6 = ["FY21", "FY22", "FY23", "FY24", "FY25", "FY26"]
E6 = [f"20{y}-03-31" for y in range(21, 27)]


def _t(rows, periods=Y6, ends=E6):
    return {"unit": "Cr", "period": "yearly", "periods": list(periods), "periodEnds": list(ends), "rows": rows}


def _withheld(section, table):
    return [(w["period"], w["rule"]) for w in sanity.withheld_of(section) if w["table"] == table]


def test_glittek_fy19_to_fy21_are_withheld_in_every_yearly_table_and_later_years_stay():
    before = copy.deepcopy(GLITTEK)
    out, changed = sanity.guard_financials(GLITTEK, sanity.today_ist())
    assert changed
    far = [("FY19", "unit_slip_far"), ("FY20", "unit_slip_far"), ("FY21", "unit_slip_far")]
    assert _withheld(out, "yearly balance sheet") == far
    assert _withheld(out, "yearly") == far
    assert _withheld(out, "yearly cash flow") == [("FY21", "unit_slip_far")]
    y = out["yearly"]
    assert y["pl"]["rows"]["revenue"] == [None, None, None, 9.17, 13.42, 6.9, 2.04, 0.05]
    assert y["pl"]["rows"]["eps"][:3] == [None, None, None] and y["pl"]["rows"]["diluted_shares_cr"][:3] == [None, None, None]
    assert y["bs"]["rows"]["total_assets"] == [None, None, None, 33.38, 35.28, 26.89, 13.2, 10.99]
    assert y["bs"]["rows"]["equity_capital"][3:] == [13.29] * 5
    assert y["cf"]["rows"]["capex"] == [None, -0.01, -0.04, -0.01, -1.52, -2.72]
    reasons = {w["reason"] for t in ("pl", "bs", "cf") for w in y[t]["withheld"]}
    assert reasons == {"Figures about 100,000 times the years beside them, share capital too; being checked"}
    assert GLITTEK == before                                                              # the stored section is never changed
    again, changed2 = sanity.guard_financials(out, sanity.today_ist())
    assert not changed2 and again is out                                                  # twice changes nothing more


def test_the_build_path_withholds_the_same_years():
    pl, bs, cf = (copy.deepcopy(FIX["yearly"][k]) for k in ("pl", "bs", "cf"))
    bs2, added = sanity.guard_bs(bs, pl)
    assert [a["period"] for a in added] == ["FY19", "FY20", "FY21"]
    pl2, more = sanity.guard_far_years(pl, bs2)
    cf2, more_cf = sanity.guard_far_years(cf, bs2)
    assert [m["period"] for m in more] == ["FY19", "FY20", "FY21"] and [m["period"] for m in more_cf] == ["FY21"]
    assert pl2["rows"]["net_profit"][:4] == [None, None, None, -2.31] and cf2["rows"]["operating"][0] is None
    assert sanity.guard_far_years(pl2, bs2)[1] == []                                     # twice changes nothing more


def test_about_100_times_stays_with_rules_1_4_and_4b_not_rule_5():
    bs = _t({"equity_capital": [1329.0, 1329.0, 13.29, 13.29, 13.29, 13.29], "total_assets": [3400.0, 3500.0, 33.0, 35.0, 27.0, 26.0],
             "total_equity": [1100.0, 1150.0, 11.0, 11.5, 11.2, 10.9]})
    out, added = sanity.guard_bs(bs)
    assert all(a["rule"] != "unit_slip_far" for a in added)


def test_a_far_year_whose_share_count_moved_with_it_is_a_real_change():
    # a capital reduction of 99.9%: capital, assets and equity fall about 1,000 times, but so does the share count
    pl = _t({"revenue": [9000.0, 9100.0, 9.0, 9.5, 9.2, 9.4], "diluted_shares_cr": [2600.0, 2600.0, 2.6, 2.6, 2.6, 2.6]})
    bs = _t({"equity_capital": [13290.0, 13290.0, 13.29, 13.29, 13.29, 13.29], "total_assets": [33000.0, 34000.0, 33.0, 35.0, 27.0, 26.0],
             "total_equity": [11000.0, 11400.0, 11.0, 11.5, 11.2, 10.9]})
    assert [a for a in sanity.guard_bs(bs, pl)[1] if a["rule"] == "unit_slip_far"] == []


def test_capital_alone_far_away_is_never_enough():
    bs = _t({"equity_capital": [13290.0, 13.29, 13.29, 13.29, 13.29, 13.29], "total_assets": [33.0, 34.0, 33.0, 35.0, 27.0, 26.0],
             "total_equity": [11.0, 11.4, 11.0, 11.5, 11.2, 10.9]})
    assert sanity.guard_bs(bs)[1] == []


def test_a_far_year_below_needs_a_steady_share_count_to_be_judged():
    bs = _t({"equity_capital": [0.0133, 0.0133, 13.29, 13.29, 13.29, 13.29], "total_assets": [0.034, 0.035, 33.0, 35.0, 27.0, 26.0],
             "total_equity": [0.011, 0.0115, 11.0, 11.5, 11.2, 10.9]})
    assert sanity.guard_bs(bs)[1] == []                                                   # no share count: a tiny early shell may be real
    steady = _t({"revenue": [0.009, 0.0095, 9.0, 9.5, 9.2, 9.4], "expenses": [0.008, 0.0085, 8.0, 8.4, 8.1, 8.3],
                 "diluted_shares_cr": [2.6] * 6})
    bs2, added = sanity.guard_bs(bs, steady)
    assert [(a["period"], a["rule"]) for a in added] == [("FY21", "unit_slip_far"), ("FY22", "unit_slip_far")]
    assert added[0]["reason"] == "Figures about one thousandth of the years beside them, share capital too; being checked"
    pl2, more = sanity.guard_far_years(steady, bs2)
    assert [m["period"] for m in more] == ["FY21", "FY22"] and pl2["rows"]["revenue"][2:] == [9.0, 9.5, 9.2, 9.4]


def test_a_profit_and_loss_that_does_not_agree_on_the_factor_is_kept():
    bs = copy.deepcopy(FIX["yearly"]["bs"])
    pl = copy.deepcopy(FIX["yearly"]["pl"])
    pl["rows"] = {k: list(v) for k, v in pl["rows"].items()}
    for k in ("revenue", "total_income", "expenses"):
        pl["rows"][k][:3] = [v / 100000 for v in pl["rows"][k][:3]]                     # this table's years are in crore
    bs2 = sanity.guard_bs(bs, pl)[0]
    assert [w["period"] for w in bs2["withheld"]] == ["FY19", "FY20", "FY21"]            # the balance sheet alone is still withheld
    assert sanity.guard_far_years(pl, bs2)[1] == []                                     # but this profit and loss is not
