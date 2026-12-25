"""22 Dec 2026 (A3-odd's depth pass and a read of every stored report, for #899's data list; the coordinator's decisions of 01:20 UTC):
  * debt / equity against the company's own balance sheet (snapshot._de_checks): the provider's trailing figure is kept with a note naming both
    periods and figures when it and the latest year's own differ widely (Tega 3.59 against 0.09); below zero it is the provider's equity that
    is negative, so it is not shown, with the reason and the March figure (NDTV -19.27 against 1.45); insurers show none (ICICI Lombard);
  * a days figure over ten years is not shown, with its reason (snapshot._days_bound; Nk Industries 47,512);
  * a balance-sheet year in the wrong unit (normalize/sanity.py rule 4; Tamilnadu Telecommunication, Everest Organics) is withheld.
Figures as stored on the live site, read on 22 Dec 2026."""
from finlit import snapshot
from finlit.normalize import ratios, sanity


def _bs(periods, ends, borrowings, equity, total_assets=None):
    rows = {"borrowings": borrowings, "total_equity": equity}
    if total_assets is not None:
        rows["total_assets"] = total_assets
    return {"period": "yearly", "periods": periods, "periodEnds": ends, "rows": rows}


def _view(de):
    return {"latest": {"debt_to_equity": {"value": de, "period": "TTM", "rule": ratios.RULE_PROVIDER, "label": "Debt / equity"}},
            "history": {"periods": [], "rows": {}}, "groups": [{"keys": ["debt_to_equity", "roe"]}], "blanks": {}}


TEGA = _bs(["FY25", "FY26"], ["2025-03-31", "2026-03-31"], [261.93, 317.61], [1396.69, 3407.18])
NDTV = _bs(["FY25", "FY26"], ["2025-03-31", "2026-03-31"], [261.05, 186.02], [58.73, 128.26])


def test_tega_keeps_the_providers_later_figure_with_a_note_naming_both():
    v = _view(3.59)
    snapshot._de_checks(v, TEGA, "TEGA")
    e = v["latest"]["debt_to_equity"]
    assert e["value"] == 3.59 and e["rule"] == ratios.RULE_PROVIDER               # never replaced: it may be the later, true figure
    assert e["note"] == ("Debt / equity 3.59 is from the latest balance sheet the data provider holds (after Mar 2026); the FY26 balance sheet in "
                         "the tables gives 0.09 (borrowings Rs 317.61 Cr against equity Rs 3,407.18 Cr).")


def test_ndtv_negative_provider_equity_is_not_shown_and_the_reason_names_the_march_figure():
    v = _view(-19.27)
    # 23 Dec 2026: with its quarters since March (the losses that explain the provider's equity below zero; without them the note no longer
    # claims it: tests/test_de_faults_899.py)
    q = {"period": "quarterly", "periods": ["Mar 2026", "Jun 2026", "Sep 2026"], "periodEnds": ["2026-03-31", "2026-06-30", "2026-09-30"],
         "rows": {"net_profit": [-97.84, -81.64, -63.27]}}
    snapshot._de_checks(v, NDTV, "NDTV", q)
    assert "debt_to_equity" not in v["latest"]
    assert v["blanks"]["debt_to_equity"].startswith("Debt / equity is not shown: the latest balance sheet the data provider holds (after Mar 2026) "
                                                    "has shareholders' equity below zero")
    assert ("The FY26 balance sheet in the tables gives 1.45 (borrowings Rs 186.02 Cr against equity Rs 128.26 Cr)."
            " Losses since then (Rs 144.91 Cr in the 2 quarters to Sep 2026) are more than that equity.") in v["blanks"]["debt_to_equity"]
    assert v["blanks"]["debt_to_equity"].endswith("are more than that equity.")


def test_an_insurer_shows_no_debt_to_equity_with_its_reason():
    v = _view(3.52)
    v["latest"]["lt_debt_to_equity"] = {"value": 0.1, "rule": ratios.RULE_PROVIDER}
    snapshot._de_checks(v, _bs(["FY26"], ["2026-03-31"], [0.0], [15000.0]), "ICICIGI")
    assert "debt_to_equity" not in v["latest"] and "lt_debt_to_equity" not in v["latest"]
    assert v["groups"][0]["keys"] == ["roe"] and v["blanks"]["debt_to_equity"] == snapshot.DE_INSURER


def test_a_third_party_administrator_in_the_insurance_industry_keeps_its_figure():
    v = _view(0.2)
    snapshot._de_checks(v, _bs(["FY26"], ["2026-03-31"], [20.0], [100.0]), "MEDIASSIST")
    assert v["latest"]["debt_to_equity"]["value"] == 0.2 and v["blanks"] == {} and "MEDIASSIST" in snapshot.NOT_UNDERWRITERS


def test_a_close_figure_is_untouched():
    v = _view(0.25)
    snapshot._de_checks(v, _bs(["FY26"], ["2026-03-31"], [30.0], [100.0]), "TCS")           # own 0.30: within 0.5
    assert "note" not in v["latest"]["debt_to_equity"] and v["blanks"] == {}
    v = _view(1.2)
    snapshot._de_checks(v, _bs(["FY26"], ["2026-03-31"], [80.0], [100.0]), "TCS")           # own 0.80: 0.4 apart, under 2 times
    assert "note" not in v["latest"]["debt_to_equity"]


def test_nk_industries_receivable_days_over_ten_years_are_not_shown():
    v = {"latest": {"debtor_days": {"value": 47512.0, "label": "Debtor days"}, "inventory_days": {"value": 40.0, "label": "Inventory days"}},
         "history": {"periods": ["FY25", "FY26"], "rows": {"debtor_days": [36665.0, 47512.0], "inventory_days": [38.0, 40.0]}}, "blanks": {}}
    snapshot._days_bound(v)
    assert "debtor_days" not in v["latest"] and v["latest"]["inventory_days"]["value"] == 40.0
    assert v["blanks"]["debtor_days"].startswith("Debtor days is not shown: over ten years (47,512 days)")
    assert v["history"]["rows"]["debtor_days"] == [None, None] and v["history"]["rows"]["inventory_days"] == [38.0, 40.0]
    assert v["notMeaningful"]["debtor_days"]["periods"] == ["FY25", "FY26"]


def _bs_ta(ta, revenue=None):
    periods = [f"FY{19 + i}" for i in range(len(ta))]
    bs = {"period": "yearly", "periods": periods, "periodEnds": [f"20{19 + i}-03-31" for i in range(len(ta))],
          "rows": {"total_assets": list(ta), "total_equity": [x / 2 if x else x for x in ta]}}
    pl = {"periods": periods, "rows": {"revenue": list(revenue or [None] * len(ta))}}
    return bs, pl


def test_tamilnadu_telecommunication_five_years_in_the_wrong_unit_are_withheld():
    bs, pl = _bs_ta([20.63, 18768.35, 18669.02, 18775.21, 17982.11, 16681.85, 16.71], [0.0, 0.02, 0.07, None, 0.18, 0.03, 0.0])
    out, added = sanity.guard_bs(bs, pl)
    assert [a["period"] for a in added] == ["FY20", "FY21", "FY22", "FY23", "FY24"] and all(a["rule"] == "unit_slip_bs" for a in added)
    assert added[0]["reason"] == "Balance sheet about 900 times the years beside it; being checked"
    assert out["rows"]["total_assets"] == [20.63, None, None, None, None, None, 16.71] and out["rows"]["total_equity"][1] is None
    assert sanity.guard_bs(out, pl)[1] == []                                          # twice changes nothing more


def test_everest_organics_crore_crore_years_are_withheld():
    bs, pl = _bs_ta([10727777.73, 12029170.08, 13537800.27, 178.0, 201.85, 226.72, 224.48, 239.8])
    assert [a["period"] for a in sanity.guard_bs(bs, pl)[1]] == ["FY19", "FY20", "FY21"]


def test_real_growth_and_tiny_early_years_are_never_judged():
    elitecon, _ = _bs_ta([3.76, 4.17, 250.94, 1963.45])                               # the latest year has no partner: nothing is judged
    assert sanity.guard_bs(elitecon)[1] == []
    shell, pl = _bs_ta([0.02, 0.01, 0.03, 109.32, 20.03, 121.14, 52.96, 11.39])       # tiny early years of a shell that grew: never judged
    assert sanity.guard_bs(shell, pl)[1] == []
    bs2, pl2 = _bs_ta([300.0, 320.0, 0.5, 0.6], [90.0, 95.0, 0.1, 0.12])              # years far above whose revenue was as large: real
    assert sanity.guard_bs(bs2, pl2)[1] == []
    bs3, pl3 = _bs_ta([300.0, 320.0, 0.5, 0.6], [0.1, 0.1, 0.1, 0.12])                # the same years with revenue that did not move: withheld
    assert [a["period"] for a in sanity.guard_bs(bs3, pl3)[1]] == ["FY19", "FY20"]


def test_a_stored_section_is_served_with_the_year_withheld_and_listed():
    bs, pl = _bs_ta([20.63, 18768.35, 18669.02, 16.71])
    section = {"yearly": {"bs": bs, "pl": {**pl, "period": "yearly"}}, "quarterly": {}}
    out, changed = sanity.guard_financials(section, sanity.today_ist())
    assert changed and out["yearly"]["bs"]["rows"]["total_assets"] == [20.63, None, None, 16.71]
    assert [w["period"] for w in sanity.withheld_of(out) if w["table"] == "yearly balance sheet"] == ["FY20", "FY21"]
