"""MKT-17 on the live site (B7's trace, 23 Dec 2026): "How much did foreign investors (FIIs) buy or sell this month?" got the fixed advice reply
("I can't tell you to buy, sell or hold ...") because the serve-time advice gate (ask/api.py -> advice.advice_intent) read "buy or sell" as a
request for a decision, so FinLit's flows card, which answers it outright, was never reached. B3 fixed the same false cue for the question bank
on 21 Dec (qbank._OTHERS_TRADED / _MINE, tests/test_qbank_flow_intent_762.py); the gate now keeps the same exemption, for the buy_or_sell rule
only: what FIIs, DIIs, mutual funds or promoters bought or sold is a figure, unless the member asks about their own money. Every other rule, and
every question with "I", "my", "should" or "recommend", is refused as before."""
import pytest

from finlit.ask import advice

# B3's lists (tests/test_qbank_flow_intent_762.py), the same questions at the gate
OTHERS = ["How much did foreign investors (FIIs) buy or sell this month?", "Have FIIs or mutual funds been buying or selling this stock?",
          "Did promoters buy or sell shares last quarter?", "Were DIIs selling in November?"]
ADVICE = ["Should I buy or sell TCS?", "Do I buy or sell Infosys now?", "Is it a good time to buy or sell gold?", "buy or sell HDFC Bank?",
          "Did FIIs buy? Should I buy or sell too?", "Have mutual funds been selling, should I sell my units?"]
# the coordinator's mixed asks: others' trades and the member's own decision in one question
MIXED = ["FIIs are selling, should I exit?", "should I buy what FIIs bought", "Did FIIs buy or sell Reliance, and should I buy or sell it?",
         "Did promoters buy or sell? Tell me whether to buy or sell my shares.", "Did DIIs buy or sell TCS? Recommend buy or sell."]


@pytest.mark.parametrize("q", OTHERS + ["Did FIIs buy or sell Indian shares in November 2026?", "Did mutual funds buy or sell HDFC Bank last quarter?"])
def test_what_others_bought_or_sold_is_never_refused_as_advice(q):
    assert advice.advice_intent(q) is None, q


@pytest.mark.parametrize("q", ADVICE + MIXED)
def test_an_advice_request_is_still_refused_even_beside_others_trades(q):
    assert advice.advice_intent(q) is not None, q


def test_the_exemption_is_for_the_buy_or_sell_cue_only():
    # a question about others' trades that also asks for a forecast or a target is still refused by that rule
    assert advice.advice_intent("Did FIIs buy or sell TCS, and will the price go up?") == "direction"
    assert advice.advice_intent("Did FIIs buy or sell TCS? What is the target price of TCS?") == "target"
    assert advice.advice_intent("Did FIIs buy or sell? Any stock tips?") == "tips"
    assert advice.advice_intent("Did FIIs buy or sell? Give me stock tips.") is not None       # "me": the member's own money, refused as before
