"""Task #958, step 4: each of the 32 ready-made alerts, one function at a time: just below the value, exactly at it, above it, with a figure missing, and the
cases the pack names (a split, a profit that became a loss, a gap far past the level). No database."""
from __future__ import annotations

from datetime import date, datetime

import pytest

from finlit.alerts2 import catalog, facts, rules, words
from finlit.alerts2.text import IST

D, Q = date(2026, 12, 23), date(2026, 9, 30)
AT = datetime(2026, 12, 23, 14, 10, tzinfo=IST)


def day(pct: float, **more):
    return {"price": 100 + pct, "prev": 100.0, "at": AT, **more}


def flat(last: float, n: int = 250, was: float = 100.0):
    return {"closes": [100.0] * (n - 2) + [was, last], "day": D}


def rsi_to(now_up: bool):
    """Closes whose RSI crosses 50 on the last day."""
    base = [100 + (1 if i % 2 else -1) for i in range(60)]
    return {"closes": [float(x) for x in base] + ([99.0, 108.0] if now_up else [101.0, 92.0]), "day": D}


def two(a: str, was, now, **more):
    return {a + "_was": was, a: now, **more}


OWN, RES, SC = {"holders_of": Q, "holders_on": D}, {"quarter": Q, "result_on": D}, {"score_week": D}
# alert: value, last figure, [(facts, fires)], the facts without one figure
CASES = {
    "price_move_day": (5, None, [(day(4.99), False), (day(5.0), True), (day(-5.0), True), (day(7), True)], {"price": 105.0}),
    "price_rise_day": (5, None, [(day(4.99), False), (day(5.0), True), (day(-9), False), (day(7), True)], {"prev": 100.0}),
    "price_fall_day": (5, None, [(day(-4.99), False), (day(-5.0), True), (day(9), False), (day(-7), True)], {"price": 90.0}),
    "price_move_week": (10, None, [({"closes": [100.0] * 6 + [109.99]}, False), ({"closes": [100.0] * 6 + [110.0]}, True), ({"closes": [100.0] * 6 + [85.0]}, True)], {"closes": [100.0] * 5}),
    "price_above": (800, 798, [({"price": 800.0}, False), ({"price": 800.05}, True), ({"price": 950.0}, True)], {}),
    "price_below": (155, 156, [({"price": 155.0}, False), ({"price": 154.6}, True), ({"price": 120.0}, True)], {}),
    "high_52w": (None, None, [({"high": 200.0, "high52": 200.0}, False), ({"high": 200.05, "high52": 200.0, "price": 199.0}, True)], {"high": 200.0}),
    "low_52w": (None, None, [({"low": 90.0, "low52": 90.0}, False), ({"low": 89.95, "low52": 90.0, "price": 91.0}, True)], {"low52": 90.0}),
    "volume_spike": (2, None, [({"volume": 1990.0, "volume20": 1000.0}, False), ({"volume": 2000.0, "volume20": 1000.0}, True), ({"volume": 9000.0, "volume20": 1000.0}, True)], {"volume": 5.0}),
    "circuit_hit": (None, None, [({"price": 119.0, "upper": 120.0, "lower": 80.0, "band": True}, False), ({"price": 120.0, "upper": 120.0, "lower": 80.0, "band": True}, True),
                                 ({"price": 80.0, "upper": 120.0, "lower": 80.0, "band": True}, True)], {"price": 120.0, "upper": 120.0, "band": False}),
    "rsi_above": (50, None, [(rsi_to(False), False), (rsi_to(True), True)], {"closes": [100.0] * 10}),
    "rsi_below": (50, None, [(rsi_to(True), False), (rsi_to(False), True)], {"closes": [100.0] * 10}),
    "dma_50_cross": (None, None, [(flat(100.0), False), (flat(101.0), True), (flat(90.0), True), (flat(102.0, was=101.0), False)], {"closes": [100.0] * 50}),
    "dma_200_cross": (None, None, [(flat(100.0), False), (flat(101.0), True), (flat(99.0), True)], {"closes": [100.0] * 200}),
    "profit_up": (25, None, [({"profit_yoy": 24.99, **RES}, False), ({"profit_yoy": 25.0, **RES}, True), ({"profit_yoy": 90.0, **RES}, True)], RES),
    "profit_down": (25, None, [({"profit_yoy": -24.99, "profit": 5.0, **RES}, False), ({"profit_yoy": -25.0, "profit": 5.0, **RES}, True), ({"profit_yoy": -120.0, "profit": -3.0, **RES}, True)], RES),
    "sales_up": (20, None, [({"sales_yoy": 19.99, **RES}, False), ({"sales_yoy": 20.0, **RES}, True)], RES),
    "pe_below": (15, 15.2, [({"pe": 15.0}, False), ({"pe": 14.9}, True)], {"pe": None}),
    "dividend_yield_above": (4, 3.9, [({"yield": 4.0}, False), ({"yield": 4.1}, True)], {}),
    "prism_below": (50, None, [({**two("prism", 55, 50), "prism_day": D}, False), ({**two("prism", 50, 49), "prism_day": D}, True), ({**two("prism", 48, 40), "prism_day": D}, False)], {"prism": 40}),
    "promoter_sell": (1, None, [({**two("promoters", 60.0, 59.01), **OWN}, False), ({**two("promoters", 60.0, 59.0), **OWN}, True), ({**two("promoters", 60.0, 62.0), **OWN}, False)], OWN),
    "pledge_up": (None, None, [({**two("pledge", 4.0, 4.0), "pledge_of": Q}, False), ({**two("pledge", 4.0, 4.01), "pledge_of": Q}, True)], {"pledge": 4.0, "pledge_of": Q}),
    "fii_buy": (1, None, [({**two("fii", 14.2, 15.19), **OWN}, False), ({**two("fii", 14.2, 15.2), **OWN}, True)], OWN),
    "fii_sell": (1, None, [({**two("fii", 15.2, 14.21), **OWN}, False), ({**two("fii", 15.2, 14.2), **OWN}, True)], OWN),
    "superinvestor_trade": (None, None, [({"moves": []}, False), ({"moves": [{"ref": "a", "on": D, "of": D, "text": "A bought 10 shares at ₹5"}]}, True)], {}),
    "insider_trade": (None, None, [({"trades": []}, False), ({"trades": [{"ref": "a", "on": D, "of": D, "text": "A sold 10 shares"}]}, True)], {}),
    "nav_fall_week": (3, None, [({"navs": [100.0, 1, 1, 1, 1, 97.01], "nav_day": D}, False), ({"navs": [100.0, 1, 1, 1, 1, 97.0], "nav_day": D}, True)], {"navs": [100.0]}),
    "nav_rise_week": (3, None, [({"navs": [100.0, 1, 1, 1, 1, 102.99], "nav_day": D}, False), ({"navs": [100.0, 1, 1, 1, 1, 103.0], "nav_day": D}, True)], {"navs": [100.0]}),
    "fund_score_fall": (5, None, [({**two("score", 71, 67), **SC}, False), ({**two("score", 71, 66), **SC}, True)], SC),
    "fund_score_below": (60, None, [({**two("score", 71, 60), **SC}, False), ({**two("score", 60, 59), **SC}, True), ({**two("score", 58, 55), **SC}, False)], SC),
    "fund_size_fall": (10, None, [({**two("size", 100.0, 90.01), "size_month": D}, False), ({**two("size", 100.0, 90.0), "size_month": D}, True)], {"size": 90.0, "size_month": D}),
    "expense_ratio_up": (None, None, [({**two("ter", 0.5, 0.5), "ter_on": D}, False), ({**two("ter", 0.5, 0.51), "ter_on": D}, True)], {"ter": 0.5, "ter_on": D}),
}
NO_ADVICE = ("buy ", "sell ", "hold ", "target", "recommend", "should", "must ", "best")


def test_every_alert_has_a_rule_words_and_cases():
    assert set(rules.RULES) == set(catalog.READY) == set(words.SAY) == set(CASES) and len(CASES) == 32


@pytest.mark.parametrize("alert", CASES)
def test_just_below_at_above_and_missing(alert):
    value, last, cases, missing = CASES[alert]
    fn = rules.RULES[alert]
    for f, fires in cases:
        seen = fn(f, value, last)
        assert seen is not None and seen.on is fires, (alert, f, seen)
        if fires:
            said = words.ready(alert, "Satpura Steel", catalog.READY[alert]["applies_to"][0], value, seen.say, f.get("at") or D, once=True)
            text = f"{said.title} {said.body} {said.line} {said.what} {said.latest}"
            assert said.title.startswith("Satpura Steel") and said.body.endswith(words.ONCE) and "None" not in text and "nan" not in text, text
            assert not any(w in text.lower() for w in NO_ADVICE), text
    assert fn(missing, value, last) is None, "a missing figure says nothing"


def test_a_level_needs_a_figure_before_it_and_a_gap_far_past_it_fires():
    assert rules.price_above({"price": 950.0}, 800, None) == rules.Seen(False, 950.0, {"price": 950.0, "level": 800.0})     # the first look only learns the side
    assert rules.price_above({"price": 950.0}, 800, 640.0).on and rules.price_below({"price": 90.0}, 155, 180.0).on
    assert not rules.price_above({"price": 805.0}, 800, 802.0).on                                                           # staying above is no crossing


def test_a_split_day_says_nothing_about_the_move_and_nothing_about_the_level():
    halved = {"price": 50.0, "prev": 100.0, "split": True, "high": 51.0, "low": 49.0, "high52": 120.0, "low52": 80.0, "volume": 9.0, "volume20": 1.0}
    for a in ("price_move_day", "price_fall_day", "low_52w", "high_52w", "volume_spike"):
        assert rules.RULES[a](halved, 5, None) is None
    seen = rules.price_below(halved, 80, 100.0)
    assert seen and not seen.on and seen.now == 50.0                 # the level is judged from the new price from now on
    q = {"price": 50.0, "previousClose": 100.0, "asOf": AT.isoformat()}
    assert facts.join_market(q, {}, AT, 15)["split"]                 # a price that halves over night is taken for a split, with or without the filing


def test_profit_that_became_a_loss():
    seen = rules.profit_down({"profit_yoy": -10.0, "profit": -2.0, **RES}, 25, None)
    assert seen.on and seen.say["loss"]
    said = words.ready("profit_down", "Satpura Steel", "stock", 25, seen.say, D)
    assert said.title == "Satpura Steel: a loss this quarter" and "A loss of ₹2 Cr in July to September." in said.body, said.body
    assert rules.profit_up({"profit_yoy": None, "profit": 4.0, **RES}, 25, None) is None       # last year was a loss: no growth figure


def test_old_price_and_a_price_without_its_time_are_not_used():
    q = {"price": 105.0, "previousClose": 100.0}
    late = datetime(2026, 12, 23, 14, 26, tzinfo=IST)
    assert facts.join_market({**q, "asOf": AT.isoformat()}, {}, late, 15) is None and facts.join_market({**q, "asOf": AT.isoformat()}, {}, late, 20)
    assert facts.join_market(q, {}, AT, 15) is None
    assert facts.join_market({**q, "asOf": datetime(2026, 12, 22, 15, 29, tzinfo=IST).isoformat()}, {}, datetime(2026, 12, 23, 9, 16, tzinfo=IST), 15) is None
    close = {**q, "asOf": datetime(2026, 12, 23, 15, 29, tzinfo=IST).isoformat()}
    assert facts.join_market(close, {}, datetime(2026, 12, 23, 15, 44, 50, tzinfo=IST), 15)     # after 3:30 pm the age is counted to the close


def test_market_hours_and_holidays():
    at = lambda d, h, m: datetime(2026, 12, d, h, m, tzinfo=IST)   # noqa: E731
    assert facts.in_session(at(23, 9, 15)) and facts.in_session(at(23, 15, 44)) and not facts.in_session(at(23, 9, 14)) and not facts.in_session(at(23, 15, 45))
    assert not facts.in_session(at(25, 11, 0)) and not facts.in_session(at(26, 11, 0))         # Christmas, Saturday
    assert facts.last_session(at(25, 20, 15)) == date(2026, 12, 24) and facts.last_session(at(23, 15, 0)) == date(2026, 12, 22)


def test_lists_and_templates():
    assert words.listed(["a", "b", "c"]) == "a, b, c" and words.listed(list("abcdefg")) == "a, b, c and 4 more"
    one = {"rule_id": 1, "kind": "stock", "title": "T", "facts": {"name": "Malabar Shipping", "line": "Malabar Shipping up 5.4%", "move": ["up", "5.4%"], "latest": "₹412", "value": "5%", "what": "x", "as_of": "23 Dec", "label": "Moves 5%"}}
    assert words.template([one]) == ("finlit_price_move", ["Malabar Shipping", "up", "5.4%", "₹412", "5%"])
    assert words.template([one] * 12) == ("finlit_price_moves_many", ["12", "5%", "Malabar Shipping up 5.4%, Malabar Shipping up 5.4%, Malabar Shipping up 5.4% and 9 more"])
    other = {**one, "rule_id": 2}
    assert words.template([one, other])[0] == "finlit_held"
    plain = {**one, "facts": {**one["facts"], "move": None}}
    assert words.template([plain]) == ("finlit_ready_alert", ["Malabar Shipping", "x", "₹412", "23 Dec"])
    assert words.template([plain, plain])[1][0] == "2 of your stocks"
    assert words.quarter(date(2026, 12, 31)) == "October to December" and words.quarter(date(2027, 3, 31)) == "January to March"
