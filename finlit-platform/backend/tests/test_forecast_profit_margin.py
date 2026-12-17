"""Known issue "cz" (the owner's request of 15 Dec 2026): on the forecast page, net profit and EPS were the same for every year ahead and grew 0% for
every company, because yearly profit was the latest year held flat. Now each year's net profit is that year's revenue estimate (the tested
combination) x the company's median net margin of its latest 3 reported years (models.rev_margin, backtest.profit_from_revenue), with a flat fallback
that says why; EPS follows it. The nightly accuracy test scores it against holding profit flat, and the ranges come from its own misses."""

import json
import math
from pathlib import Path

import pytest

from finlit.forecast import accuracy as A
from finlit.forecast import backtest as BT
from finlit.forecast import models as M
from finlit.forecast import service as SV
from test_forecast_backtest import payload

FIX = json.loads((Path(__file__).parent / "fixtures" / "forecast_margin" / "public_sections.json").read_text())["companies"]


def rev_fc(*vals):
    return M.Forecast("combination", tuple(float(v) for v in vals), None, "given")


# ------------------------------------------------------------------------------------------------------------- the model, by hand
def test_profit_is_each_years_revenue_estimate_times_the_median_of_the_latest_three_margins():
    # margins: FY22 9/100 = 9%, FY23 10/125 = 8%, FY24 12/150 = 8% (FY21's 8/100 is older than three years); median 8%
    f = M.rev_margin([8, 9, 10, 12], [100, 100, 125, 150], rev_fc(160, 170, 180), 3, ["FY21", "FY22", "FY23", "FY24"])
    assert f.model == "rev_margin" and f.values == pytest.approx((12.8, 13.6, 14.4))           # 160 x 8%, 170 x 8%, 180 x 8%
    assert f.method == ("Each year's revenue estimate times the company's median net margin (net profit without one-off items as a share of revenue) "
                        "over its latest 3 reported years (FY22 to FY24: 9.0%, 8.0%, 8.0%; median 8.0%).")
    assert M.net_margins([8, 9, 10, 12], [100, 100, 125, 150]) == [(1, 0.09), (2, 0.08), (3, 0.08)]


def test_a_year_without_revenue_is_skipped_and_fewer_years_say_so():
    assert M.net_margins([10, 11, 12, 13], [100, None, 0, 130]) == [(0, 0.1), (3, 0.1)]          # missing and zero revenue have no margin
    f = M.rev_margin([10, 11, 12, 13], [100, None, 0, 130], rev_fc(140), 1)
    assert f.values == pytest.approx((14.0,)) and "latest 2 reported years" in f.method
    assert f.method.endswith("Only 2 recent years have both figures reported, so the margin is from those.")
    one = M.rev_margin([5.0], [50.0], rev_fc(60), 1, ["FY24"])
    assert one.values == pytest.approx((6.0,)) and "latest reported year (FY24: 10.0%; median 10.0%)" in one.method


def test_a_latest_loss_year_uses_the_median_margin_when_it_is_above_zero():
    f = M.rev_margin([10, 12, -3], [100, 100, 100], rev_fc(110, 121), 2)                         # margins 10%, 12%, -3%: median 10%
    assert f.model == "rev_margin" and f.values == pytest.approx((11.0, 12.1))
    assert "The latest year's margin was zero or below; the median of the years is above zero, so it is used." in f.method


def test_the_flat_fallbacks_each_say_why():
    no_rev = M.rev_margin([10, 11, 12, 13], [100, 110, 120, 130], M.Forecast("combination", None, "Needs estimates from two models."), 2)
    assert no_rev.model == "naive" and no_rev.values == (13.0, 13.0)
    assert no_rev.method == M.REV_MARGIN_FLAT + "there is no revenue estimate to multiply by a margin: Needs estimates from two models."
    no_margin = M.rev_margin([10, 11, 12, 13], [None, 0, -5, None], rev_fc(1, 2), 2)
    assert no_margin.model == "naive" and no_margin.values == (13.0, 13.0) and no_margin.method == M.REV_MARGIN_FLAT + M.FLAT_NO_MARGIN
    loss = M.rev_margin([10, -4, -3, 2], [100, 100, 100, 100], rev_fc(110, 120), 2)              # margins -4%, -3%, 2%: median -3%
    assert loss.model == "naive" and loss.values == (2.0, 2.0)
    assert loss.method.endswith("the median net margin of the latest 3 reported years is -3.0% (zero or below), so revenue times that margin would "
                                "give a loss for every year ahead.")
    assert not M.rev_margin([], [], rev_fc(1), 1).ok                                              # no profit at all: no estimate


# ------------------------------------------------------------------------------------------------------------- the revenue it may use
def company(rev, prof, fy0=19):
    return BT.from_financials("X", payload(rev, prof, fy0=fy0))


def test_the_revenue_window_ends_at_the_origin_and_says_why_when_it_cannot():
    c = company([100, 110, 121, 133.1, 146.41, 161.05], [10, 11, 12, 13, 14, 15])
    rw = BT.revenue_window(c.annual["revenue"], 1, 4, c.annual["profit"].labels)
    assert rw.train == [100, 110, 121, 133.1, 146.41] and rw.aligned == [110, 121, 133.1, 146.41] and rw.why is None
    short = BT.revenue_window(c.annual["revenue"], 0, 2)
    assert short.train is None and short.why == ("Needs at least 4 years of revenue reported one after another for a tested estimate; the latest "
                                                 "unbroken run has 3.")
    gap = company([100, 110, 121, None, 146.41, 161.05], [10, 11, 12, 13, 14, 15])
    assert BT.revenue_window(gap.annual["revenue"], 0, 3).why == "The revenue of FY22 is not stored."
    assert BT.revenue_window(None, 0, 3).why == "No yearly revenue is stored for this company."
    assert BT.revenue_window(c.annual["revenue"], 0, 3, ["FY01"] * 6).why == "The revenue and profit years do not match."


# ------------------------------------------------------------------------------------------------------------- the nightly test scores it
def test_the_walk_forward_scores_revenue_x_margin_against_holding_profit_flat():
    rev = [100 * 1.1 ** k for k in range(8)]                    # FY19..FY26, 10% a year, a steady 10% margin
    c = company(rev, [r * 0.1 for r in rev])
    fns, comb = A.models_for("profit", "annual")
    assert set(fns) == {"naive", "rev_margin"} and comb is False
    rows = BT.walk_forward(c, "annual", "profit", fns, combine=comb)
    rm = [r for r in rows if r.model == "rev_margin"]
    assert len(rm) == len([r for r in rows if r.model == "naive"]) > 0                          # one estimate per origin and horizon, as naive
    first = next(r for r in rm if r.origin == "FY22" and r.h == 1)
    assert first.naive == pytest.approx(13.31) and first.actual == pytest.approx(14.641)         # FY22's 133.1 x 10% held flat; FY23 reported
    assert first.estimate == pytest.approx(A.estimate("revenue", "annual", rev[:4], 1).values[0] * 0.1)
    assert first.estimate == pytest.approx(14.641, rel=0.01)                                     # revenue 146.41 x 10%, within 1%
    assert BT.metrics(rm)["beat_naive"] == 100.0                                                 # every estimate closer than flat here
    # no later figure is used: changing every value after FY22 leaves the FY22 estimates as they were
    later = company(rev[:4] + [999, 1, 999, 1], [r * 0.1 for r in rev[:4]] + [5, 50, 5, 50])
    again = {(r.origin, r.h): r.estimate for r in BT.walk_forward(later, "annual", "profit", fns, combine=False) if r.model == "rev_margin"}
    assert again[("FY22", 1)] == pytest.approx(first.estimate)


def test_the_test_and_the_page_use_one_rule():
    rev, prof = [100, 120, 115, 140, 150, 170], [9, 10, 12, 11, 15, 14]
    c = company(rev, prof)
    rows = BT.walk_forward(c, "annual", "profit", {"naive": lambda y, h, ctx: M.naive(y, h), "rev_margin": BT.rev_margin_model}, combine=False)
    r = next(x for x in rows if x.model == "rev_margin" and x.origin == "FY23" and x.h == 1)
    page = SV.build_response("X", "consolidated", {"summary": {}, "financials": payload(rev[:5], prof[:5])}, None, {}, None)
    assert page["kinds"]["profit"]["annual"]["points"][0]["value"] == pytest.approx(r.estimate, abs=0.01)


# ------------------------------------------------------------------------------------------------------------- real companies
SYMS = ("RELIANCE", "TCS", "ITC", "MARUTI", "HDFCBANK")


def real(sym):
    s = FIX[sym]
    return SV.build_response(sym, s["summary"]["dataQuality"]["statement"] or "consolidated", s, "Large", {}, None)


def test_profit_and_eps_differ_by_company_and_move_year_by_year_on_real_results():
    """The fault as the team saw it: the profit and EPS estimates were the latest year for every year ahead (RELIANCE 80,775 Cr and Rs 59.69 for
    FY27 to FY31). On the public results of five companies they now differ by company and change every year, by the company's own margin."""
    growth = {}
    for sym in SYMS:
        r = real(sym)
        pa, e, ra = r["kinds"]["profit"]["annual"], r["eps"]["annual"], r["kinds"]["revenue"]["annual"]
        p = [x["value"] for x in pa["points"]]
        eps = [x["value"] for x in e["points"]]
        assert pa["available"] and pa["model"] == "rev_margin" and pa["heldFlat"] is None and len(p) == 5 == len(eps)
        assert len(set(p)) == 5 and len(set(eps)) == 5, sym                                    # a different figure every year
        assert p[0] != pa["history"][-1]["value"], sym                                         # not the latest year held flat
        margin = p[0] / ra["points"][0]["value"]
        assert all(pv / rv["value"] == pytest.approx(margin, rel=1e-3) for pv, rv in zip(p, ra["points"])), sym   # one margin, revenue's path
        sh = e["shares"]["value"]
        assert all(ev == pytest.approx(pv / sh, abs=0.01) for ev, pv in zip(eps, p)), sym      # EPS = profit / the latest diluted shares
        growth[sym] = round((p[-1] / p[0]) ** 0.25 - 1, 4)
        assert all(x["rangeReason"] == SV.NO_CALIBRATION for x in pa["points"])                # no range before the nightly test has scored it
        assert pa["note"] == SV.PROFIT_NOTE_NO_TABLE and "came closer" not in pa["note"]
    assert len(set(growth.values())) == len(SYMS)                                               # each company its own growth
    rel = real("RELIANCE")["kinds"]["profit"]["annual"]                                         # the worked example: FY24..FY26 margins
    assert rel["method"].endswith("(FY24 to FY26: 7.6%, 7.1%, 7.5%; median 7.5%).")            # 69,621/9,14,472, 69,648/9,80,136, 80,775/10,75,675
    assert rel["points"][0]["value"] == pytest.approx(1132432.06 * 80775 / 1075675, abs=0.5)   # FY27 revenue estimate x FY26's 7.51%
    bank = real("HDFCBANK")
    assert bank["isLender"] and bank["kinds"]["profit"]["annual"]["method"].endswith(SV.LENDER_MARGIN.strip())


def test_quarterly_profit_already_moves_quarter_by_quarter():
    """Quarterly profit keeps its tested model (Theta without the quarterly pattern): it was not flat, so it is unchanged."""
    for sym in ("RELIANCE", "TCS"):
        q = real(sym)["kinds"]["profit"]["quarterly"]
        assert q["model"] == "theta_nsa" and len({x["value"] for x in q["points"]}) == 4
