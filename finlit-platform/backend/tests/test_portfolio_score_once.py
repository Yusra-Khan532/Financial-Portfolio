"""Each part of the portfolio score is counted once (developer file, 25 Dec 2026): the first part is the Business (growth, profitability and quality), because
Valuation and Risk, which also sit inside the average FinLit Prism, have parts of their own."""
from finlit.mfportfolio.trend import portfolio_trend
from finlit.portfolio_page import score

MARKET = {"beta": 1.0, "vol": 20.0, "vol_nifty": 14.0, "max_fall": -25.0, "max_fall_nifty": -15.0}
PAGE = {"score": 70, "band": "Fairly spread"}
VALUES = {"A": 600.0, "B": 400.0}


def card(f, v, q, r):
    return {"prism_final": 0.4 * f + 0.3 * v + 0.2 * q + 0.1 * r, "prism_fundamental": f, "prism_valuation": v, "prism_quality": q, "prism_risk": r,
            "prism_st_score": 30, "prism_lt_score": 30, "prism_label": "HEALTHY"}


def run(a, b, beta=1.0):
    return score.build(["A", "B"], VALUES, {"A": a, "B": b}, PAGE, {**MARKET, "beta": beta}, "3-5", "medium", "grow", "NIF50", portfolio_trend)


def test_business_leaves_out_valuation_and_risk():
    assert round(score.business_of(card(90, 10, 60, 5)), 6) == 80
    assert score.business_of({"prism_fundamental": 90}) is None


def test_a_change_in_prisms_risk_part_moves_the_strength_card_and_not_the_total():
    calm, wild = run(card(80, 50, 80, 100), card(80, 50, 80, 100)), run(card(80, 50, 80, 0), card(80, 50, 80, 0))
    assert calm["readings"]["strength"]["figure"] - wild["readings"]["strength"]["figure"] == 10
    assert calm["total"] == wild["total"]
    assert calm["readings"]["business"] == wild["readings"]["business"] == {"word": "Strong", "figure": 80}


def test_valuation_moves_the_total_by_its_own_weight_only():
    dear, cheap = run(card(80, 0, 80, 60), card(80, 0, 80, 60)), run(card(80, 100, 80, 60), card(80, 100, 80, 60))
    assert cheap["total"] - dear["total"] == 10                     # its own 10 of 100, and nothing more through the first part


def test_a_share_without_its_parts_is_left_out_of_the_business_part():
    out = run(card(90, 50, 60, 50), {"prism_final": 40, "prism_st_score": 0, "prism_lt_score": 0})
    assert out["readings"]["business"]["figure"] == 80
