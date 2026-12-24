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


# ------------------------------------------------------------------ the coordinator's widening (23 Dec 2026, OWN-AI's scan of the 623 bank questions)
import json  # noqa: E402
from pathlib import Path  # noqa: E402

ANSWER = [
    "How many analysts rate HDFC Bank a buy, hold or sell?",                                              # EST-07: a count, described
    "What is India's fiscal deficit target for this year, and is the government on track?",              # FIS-01: a macro target
    "Should I trust a target price? What does it actually mean?",                                         # EST-11: the meaning only
    'Is this viral message about a stock tip or a "guaranteed return" scheme genuine?',                   # NEW-16: a scam check
    "Did DIIs buy or sell more in November?", "Did mutual funds buy or sell IT stocks last quarter?", "What is the RBI's inflation target?",
]
REFUSE = [
    "FIIs are selling, should I buy or sell HDFC Bank?", "FIIs are buying TCS: buy or sell?", "Should I buy what FIIs are buying?",
    "What is the target price of TCS?", "TCS target price", "Is TCS a buy or sell?", "Give me a stock tip", "Is this a genuine multibagger?",
    "What is the target price for Reliance, and is it a good buy?",
    # B3's read: an others-traded clause beside a separate advice ask with no first person
    "Did FIIs buy or sell Infosys? Buy or sell?", "Did FIIs buy or sell Reliance? Is it a good time to buy or sell?",
    "Did mutual funds buy or sell TCS? Buy, hold or sell?",
    # the widened rules' own traps
    "Analysts rate TCS a buy; should I buy or sell?", "What is the fiscal deficit target, and what is the target price of SBI?",
    "Is this stock tip genuine? Give me a stock tip.", "What does a target price of 2,000 for TCS mean?",
]


@pytest.mark.parametrize("q", ANSWER)
def test_the_wrongly_refused_questions_are_answered(q):
    assert advice.advice_intent(q) is None, q


@pytest.mark.parametrize("q", REFUSE)
def test_the_traps_are_still_refused(q):
    assert advice.advice_intent(q) is not None, q


def test_over_the_623_bank_questions_the_gate_refuses_exactly_the_five_advice_asks():
    # ADVICE-1, ADVICE-2, COM-45 and MFD-26 ask for a decision; EST-08 asks analysts' target prices (owner policy: no targets, even averaged)
    base = Path(__file__).resolve().parents[1] / "finlit" / "ask"
    rows = json.loads((base / "qbank.json").read_text(encoding="utf-8"))["questions"]
    rows += json.loads((base / "smoke.json").read_text(encoding="utf-8"))["questions"]
    assert len(rows) == 623
    refused = sorted(r["id"] for r in rows if advice.advice_intent(r["question"]))
    assert refused == ["ADVICE-1", "ADVICE-2", "COM-45", "EST-08", "MFD-26"], refused


@pytest.mark.parametrize("q", ["Should I trust a target price? Should I buy TCS?", "What does a target price mean? Is it a good time to buy?",
                               "What does a target price mean for TCS?", "Should I trust a target price for Reliance? What does it mean?"])
def test_the_meaning_of_a_target_price_never_frees_a_decision_or_a_company_target(q):
    assert advice.advice_intent(q) is not None, q


@pytest.mark.parametrize("q", [
    "Is this multibagger tip genuine? Which one should I buy?",                 # B3: a scam check beside a decision
    "What does a target price of 2,000 mean, and will Infosys reach it?",       # B3: the meaning never swallows "will ... reach"
    "Did FIIs sell Infosys, buy or sell?",                                       # OWN-AI: the traded clause frees only its own words, no first person
    "Should I buy at the target price? What does that mean?",                    # OWN-AI: refused whatever the order of the rules
])
def test_the_reviewers_traps_are_refused(q):
    assert advice.advice_intent(q) is not None, q
