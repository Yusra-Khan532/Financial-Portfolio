"""Provider ratios that contradict the company's own statements (22 Dec 2026, found by A3-odd-2; finlit/snapshot.py _roe_sign and _pe_basis).

Lloyds Luxuries (LLOYDS, standalone) was served with ROE 2.13% and P/E 186 while every stored year is a loss (FY23 -4.30, FY24 -8.01, FY25 -6.66,
FY26 -34.37 Cr) and no quarter is stored. A read of every stored report on 21 Dec 2026 (2,462 with a positive screener ROE or P/E) found 101 with a
loss in the latest year: 87 have four profitable quarters (a P/E on those quarters is right and stays), 6 show a positive ROE on a loss (NDTV
+2,110% on a 322.6 Cr loss), and 8 hold no four quarters (Lloyds among them). Return on equity now carries the sign of the profit it is earned on,
as EPS does; a provider P/E with no four quarters behind it is not shown when the latest full year is a loss. Nothing else changes."""
from finlit import snapshot
from finlit.normalize import ratios

YEARS = ["FY23", "FY24", "FY25", "FY26"]


def _pl(np_):
    return {"period": "yearly", "periods": YEARS, "rows": {"net_profit": np_}}


def _bs(eq):
    return {"period": "yearly", "periods": YEARS, "rows": {"total_equity": eq}}


def _view(roe_hist, roe_latest, pe=None):
    latest = {"roe": {"value": roe_latest, "period": "FY26", "rule": ratios.RULE_PROVIDER}}
    if pe is not None:
        latest["pe"] = {"value": pe, "period": "Latest", "rule": ratios.RULE_PROVIDER}
    return {"latest": latest, "history": {"periods": YEARS, "rows": {"roe": list(roe_hist)}}, "groups": []}


LLOYDS_NP = [-4.3, -8.01, -6.66, -34.37]          # as served by the batch route on 21 Dec 2026


def test_lloyds_roe_follows_its_losses_and_says_so():
    v = _view([1.5, 2.0, 2.4, 2.13], 2.13)
    snapshot._roe_sign(v, _pl(LLOYDS_NP), _bs([30.0, 32.0, 31.0, 33.0]))
    assert v["history"]["rows"]["roe"] == [round(-4.3 / 30 * 100, 2), round(-8.01 / 32 * 100, 2), round(-6.66 / 31 * 100, 2), round(-34.37 / 33 * 100, 2)]
    e = v["latest"]["roe"]
    assert e["value"] == round(-34.37 / 33 * 100, 2) and e["rule"] == ratios.RULE_OVERRIDE and e["period"] == "FY26"
    assert "positive while the company reported a loss" in e["note"] and "FY23, FY24, FY25, FY26" in e["note"]


def test_a_wrong_signed_roe_on_a_loss_with_no_positive_equity_shows_no_figure():
    v = _view([None, None, None, 2109.73], 2109.73)                 # NDTV's shape: a 322.6 Cr loss
    snapshot._roe_sign(v, _pl([10.0, 5.0, -50.0, -322.6]), _bs([200.0, 150.0, 60.0, -15.0]))
    assert "roe" not in v["latest"] and v["history"]["rows"]["roe"][-1] is None


def test_an_agreeing_roe_is_never_touched():
    v = _view([12.0, -3.0, 8.0, 9.5], 9.5)
    before = {"latest": dict(v["latest"]["roe"]), "hist": list(v["history"]["rows"]["roe"])}
    snapshot._roe_sign(v, _pl([20.0, -5.0, 15.0, 19.0]), _bs([160.0, 165.0, 180.0, 200.0]))
    assert v["latest"]["roe"] == before["latest"] and v["history"]["rows"]["roe"] == before["hist"] and "notes" not in v


def test_lloyds_pe_is_not_shown_with_no_quarters_and_a_loss_year_and_the_blank_says_why():
    v = _view([None] * 4, -1.0, pe=186.0)
    snapshot._pe_basis(v, {"rows": {}}, "standalone", _pl(LLOYDS_NP))
    assert "pe" not in v["latest"] and v["_pe_loss_year"] == ("FY26", -34.37)
    blanks = snapshot._valuation_blanks(v, {"pe": 186.0}, 130.57, False, 33.0)
    assert blanks["pe"].startswith("No P/E: FinLit holds no four quarters") and "(FY26) is a loss (Rs -34 Cr)" in blanks["pe"]


def test_a_provider_pe_on_four_profitable_quarters_stays_after_a_loss_year():
    v = _view([None] * 4, 5.0, pe=40.0)
    q = {"rows": {"net_profit": [1.0, 2.0, 1.5, 2.5]}}                # 87 of the 101: profitable last four quarters
    snapshot._pe_basis(v, q, "standalone", _pl([3.0, 4.0, 5.0, -1.0]))
    assert v["latest"]["pe"]["value"] == 40.0 and "_pe_loss_year" not in v


def test_a_provider_pe_with_no_quarters_after_a_profitable_year_stays():
    v = _view([None] * 4, 5.0, pe=25.0)
    snapshot._pe_basis(v, {"rows": {}}, "standalone", _pl([3.0, 4.0, 5.0, 6.0]))
    assert v["latest"]["pe"]["value"] == 25.0 and v["latest"]["pe"]["basis"].startswith("Data provider's figure")
