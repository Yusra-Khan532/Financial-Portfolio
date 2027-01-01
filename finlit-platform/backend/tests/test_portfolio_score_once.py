"""Each part of the portfolio score is counted once (developer file, 25 Dec 2026): the first part is the Business (growth, profitability and quality), because
Valuation and Risk, which also sit inside the average FinLit Prism, have parts of their own. The proportions below are made up for the tests."""
import json

import pytest

from finlit.mfportfolio.trend import portfolio_trend
from finlit.portfolio_page import score
from test_integration import store  # noqa: F401

MARKET = {"beta": 1.0, "vol": 20.0, "vol_nifty": 14.0, "max_fall": -25.0, "max_fall_nifty": -15.0}
PAGE = {"score": 70, "band": "Fairly spread"}
VALUES = {"A": 600.0, "B": 400.0}
MADE_UP = {"fundamental": 3.0, "valuation": 1.0, "quality": 1.0, "risk": 5.0}


def card(f, v, q, r):
    final = sum(MADE_UP[k] * x for k, x in zip(("fundamental", "valuation", "quality", "risk"), (f, v, q, r))) / sum(MADE_UP.values())
    return {"prism_final": final, "prism_fundamental": f, "prism_valuation": v, "prism_quality": q, "prism_risk": r,
            "prism_st_score": 30, "prism_lt_score": 30, "prism_label": "HEALTHY"}


def run(a, b, beta=1.0, proportions=MADE_UP):
    return score.build(["A", "B"], VALUES, {"A": a, "B": b}, PAGE, {**MARKET, "beta": beta}, "3-5", "medium", "grow", "NIF50", portfolio_trend, proportions)


def test_business_leaves_out_valuation_and_risk():
    assert score.business_of(card(90, 10, 50, 5), MADE_UP) == 80
    assert score.business_of({"prism_fundamental": 90}, MADE_UP) is None


def test_without_the_stored_proportions_the_part_says_not_scored():
    assert score.business_of(card(90, 10, 50, 5), {}) is None
    out = run(card(80, 50, 80, 60), card(80, 50, 80, 60), proportions=None)
    assert out["readings"]["business"]["word"] == "Not scored" and out["readings"]["business"]["why"]


def test_a_change_in_prisms_risk_part_moves_the_strength_card_and_not_the_total():
    calm, wild = run(card(80, 50, 80, 100), card(80, 50, 80, 100)), run(card(80, 50, 80, 0), card(80, 50, 80, 0))
    assert calm["readings"]["strength"]["figure"] > wild["readings"]["strength"]["figure"]
    assert calm["total"] == wild["total"]
    assert calm["readings"]["business"] == wild["readings"]["business"] == {"word": "Strong", "figure": 80}


def test_valuation_does_not_move_the_business_part():
    dear, cheap = run(card(80, 0, 80, 60), card(80, 0, 80, 60)), run(card(80, 100, 80, 60), card(80, 100, 80, 60))
    assert cheap["total"] > dear["total"]                           # through its own part only
    assert cheap["readings"]["business"] == dear["readings"]["business"]


def test_a_share_without_its_parts_is_left_out_of_the_business_part():
    out = run(card(90, 50, 50, 50), {"prism_final": 40, "prism_st_score": 0, "prism_lt_score": 0})
    assert out["readings"]["business"]["figure"] == 80


@pytest.mark.integration
async def test_the_proportions_come_from_the_newest_stored_rating(store):  # noqa: F811
    ins = "INSERT INTO prism_reports (symbol, statement, id, report, generated_at) VALUES ($1, 'consolidated', $2, $3::jsonb, now() + $4 * interval '1 day')"
    async with store.pool.acquire() as conn:
        await conn.execute(ins, "T929A", "a" * 32, json.dumps({"rating": {"partWeights": {"fundamental": 9}}}), 900)
        await conn.execute(ins, "T929B", "b" * 32, json.dumps({"rating": {"partWeights": MADE_UP}}), 901)
        await conn.execute(ins, "T929C", "c" * 32, json.dumps({"rating": {}}), 902)                       # newer, without them: passed over
    assert await store.prism_part_weights() == MADE_UP
