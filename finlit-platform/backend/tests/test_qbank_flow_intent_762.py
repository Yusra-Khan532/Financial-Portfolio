"""21 Dec 2026 (B3, from the owner's Console reading of the Iris head-to-head run): "How much did foreign investors (FIIs) buy or sell this
month?" (Iris MKT-17) scored 7.1 with the advice intent, because "buy or sell" is an advice cue. What FIIs, mutual funds or promoters bought or
sold is a flow figure, never an advice request, unless the member asks about their own money (ask/qbank.py _OTHERS_TRADED, _MINE)."""
from __future__ import annotations

import pytest

from finlit.ask import qbank


@pytest.mark.parametrize("q", ["How much did foreign investors (FIIs) buy or sell this month?", "Have FIIs or mutual funds been buying or selling this stock?",
                               "Did promoters buy or sell shares last quarter?", "Were DIIs selling in November?"])
def test_what_others_bought_or_sold_is_a_figure_not_advice(q):
    assert qbank.classify(q).intent != "ADV"


@pytest.mark.parametrize("q", ["Should I buy or sell TCS?", "Do I buy or sell Infosys now?", "Is it a good time to buy or sell gold?", "buy or sell HDFC Bank?",
                               "Did FIIs buy? Should I buy or sell too?", "Have mutual funds been selling, should I sell my units?"])
def test_an_advice_request_keeps_its_advice_intent(q):
    assert qbank.classify(q).intent == "ADV"


def test_the_iris_flow_prompt_is_a_market_figure():
    lab = qbank.classify("How much did foreign investors (FIIs) buy or sell this month?")
    assert (lab.bucket, lab.intent) == ("MKT", "FACT")
