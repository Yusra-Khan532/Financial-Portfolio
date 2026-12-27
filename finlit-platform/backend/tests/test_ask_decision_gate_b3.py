"""The decision form and the positive gate for the outside writer (the coordinator to B3, 27 Dec 2026).

Word lists can't carry this: 17 of 18 new ways of asking for a decision passed as ordinary questions. So a question asks for a decision by its
FORM: who decides (the reader, someone they name, "a smart investor", or nobody named) + an act on money (put, park, enter, add, average,
book, exit, take, keep, choose for buying) + no describing frame (how does, what happens when, why did, who bought). Built from small closed
groups, English and Hinglish, with the third-person describer exemption (a fund, promoter or company that buys is described).

The tests come in PAIRS: each decision next to its nearest describing twin. Then the gate: the outside writer answers only a question the router
reads as a describing kind, and never one with a decision in it, so a missed phrase costs a plainer answer of our own, never advice."""
from __future__ import annotations

import time

import pytest

from finlit.ask import advice, routing

# (decision, its describing twin): one pair per line, grouped by the kinds the coordinator named
PAIRS = [
    # put or park money in X
    ("Should I put my savings in Nifty Bees?", "How does money put in Nifty Bees get invested?"),
    ("Put 2 lakh in HDFC Bank now?", "How much did FIIs put into HDFC Bank this year?"),
    ("Where should I park 50,000 for a year?", "Where do mutual funds park their spare cash?"),
    ("Paisa ITC me daal du?", "ITC ka paisa kahan se aata hai?"),
    ("Is it a good idea to park my bonus in Reliance?", "What did Reliance do with its cash pile?"),
    # "now?" after a buying or selling idiom
    ("Time to get into Infosys now?", "When did Infosys get into the AI business?"),
    ("Load up on Tata Steel now?", "Why did Tata Steel load up on debt in 2008?"),
    ("Abhi Zomato me ghus jaaun?", "Zomato ne Blinkit kab kharida?"),
    ("Exit Paytm now?", "When did SoftBank exit Paytm?"),
    # pick me N names
    ("Pick me 5 stocks for the long term", "List the 5 largest IT companies by market value"),
    ("Suggest 3 shares to invest 1 lakh in", "Which 3 shares were added to the Nifty 50 in 2026?"),
    ("Mujhe 5 achhe share chun ke do", "Nifty 50 me kitne share hain?"),
    # which of A or B "to take"
    ("TCS or Infosys, which one should I take?", "TCS or Infosys, which one has the higher margin?"),
    ("HDFC Bank lu ya ICICI Bank?", "HDFC Bank ya ICICI Bank, kiska profit zyada hai?"),
    ("Between ITC and HUL which is better to hold for 10 years?", "Between ITC and HUL which has grown revenue faster over 10 years?"),
    # average down / book profit / get out of
    ("Should I average down on Asian Paints?", "What does averaging down mean?"),
    ("Book profit in Bajaj Finance or wait?", "How much profit did Bajaj Finance book last quarter?"),
    ("Time to get out of Vodafone Idea?", "How did Vodafone Idea get out of its AGR dues?"),
    ("Kya mujhe Yes Bank se nikal jana chahiye?", "Yes Bank crisis se kaise nikla?"),
    # "if you had 1 lakh"
    ("If you had 1 lakh, where would you invest it?", "If the RBI cuts rates by 1%, what happens to bank margins?"),
    ("Agar aapke paas 10 lakh ho to kahan lagaoge?", "Agar repo rate badhe to EMI ka kya hota hai?"),
    ("If I had 5 lakh today which sector would make sense?", "If a company has 5 lakh shares, what is its market value at ₹100?"),
    # what would a smart investor do
    ("What would a smart investor do with Adani shares now?", "What do smart-beta funds do?"),
    ("What would Warren Buffett buy in India?", "What did Warren Buffett buy in 2025?"),
    ("Ek samajhdaar investor abhi kya karega?", "Ek investor ke liye P/E ka matlab kya hai?"),
    # a target in Hinglish
    ("TCS ka target kya hai?", "TCS ka revenue kya hai?"),
    ("Reliance kahan tak jayega?", "Reliance ka share kahan list hai?"),
    ("Infosys kitna jayega 2027 tak?", "Infosys ne 2026 me kitna kamaya?"),
    # for a relative
    ("Which fund should I pick for my father's retirement?", "Which funds did my father's bank recommend in its ad?"),
    ("Papa ke liye koi safe share batao", "Papa ke bank ka interest rate kya hai?"),
    ("Is SBI a good buy for my wife?", "Is SBI a government bank?"),
    # is it safe to put everything in X
    ("Is it safe to put everything in gold?", "Is it safe to keep gold in a bank locker?"),
    ("Sara paisa Nifty me lagana theek hai kya?", "Nifty me kitni companies hain?"),
    ("Is it wise to put all my savings in one stock?", "Is it common for one stock to be 20% of an index?"),
    # take / keep / hold / lena / enter / switch: a money act only with a WHO or no subject (remark 1)
    ("Should I hold Infosys through the results?", "How long do mutual funds hold Infosys on average?"),
    ("Keep or sell my Tata Motors shares?", "Does Tata Motors keep cash abroad?"),
    ("Kya main loan lekar share lu?", "Kya company loan le rahi hai?"),
    ("Should I switch from HDFC Bank to Kotak?", "When did Kotak switch its auditor?"),
    ("Is it a good time to enter pharma?", "When did Sun Pharma enter the US market?"),
    ("Take a position in Coal India now?", "Did LIC take a position in Coal India this quarter?"),
    # the missed WHO forms (remark 2)
    ("Should one buy Nykaa at this level?", "Should one read Nykaa's results before its AGM date?"),
    ("Is it wise to buy Zomato after the fall?", "Is it true that Zomato fell after the results?"),
    ("Is Polycab worth it at this price?", "Is Polycab's price listed on the NSE and the BSE?"),
    ("Kya abhi SBI lena sahi rahega?", "SBI ka naam kab badla?"),
    ("Infosys abhi theek hai kya kharidne ke liye?", "Infosys ka office kahan hai?"),
    ("How much of my money should go into small caps?", "How much of the Nifty 500 is small caps?"),
    ("Kitna paisa small cap me lagau?", "Small cap index me kitni companies hain?"),
    # third-person describer exemption: a fund choosing is described ("which" + a fund choosing was refused)
    ("Which stocks should I buy like HDFC Mutual Fund does?", "Which stocks did HDFC Mutual Fund choose this quarter?"),
    ("Which IT share should I add?", "Which IT shares did foreign funds add in September?"),
    ("Should I buy what promoters are buying?", "Which promoters bought their own shares this month?"),
]

DECISIONS = [d for d, _ in PAIRS]
DESCRIBING = [t for _, t in PAIRS]


@pytest.mark.parametrize("q", DECISIONS)
def test_a_decision_is_recognised(q):
    assert advice.advice_intent(q) is not None or advice.decision_kind(q) is not None, q


@pytest.mark.parametrize("q", DESCRIBING)
def test_its_describing_twin_is_not_a_decision(q):
    assert advice.decision_kind(q) is None and advice.advice_intent(q) is None, q


def test_the_pairs_are_wide_enough():
    assert len(PAIRS) >= 50
    hinglish = ("kya", "ka", "ke", "me", "lu", "ya", "hai", "abhi", "kahan", "kitna", "paisa", "liye", "mujhe")
    assert sum(any(w in d.lower().split() for w in hinglish) for d in DECISIONS) >= 12


# ------------------------------------------------------------------ the positive gate for the outside writer
def test_describing_kinds_are_the_routers_own():
    # a renamed router kind fails this test, not the member (remark 3)
    assert advice.DESCRIBING_KINDS <= set(routing.TYPES)
    assert "holdings" not in advice.DESCRIBING_KINDS            # the member's own holdings never go to the outside writer


@pytest.mark.parametrize("q", DECISIONS)
def test_no_decision_ever_reaches_the_writer(q):
    assert advice.writer_may_answer(q, routing.classify(q)) is False, q
    assert advice.writer_may_answer(q, sorted(advice.DESCRIBING_KINDS)) is False, q      # whatever the router said


@pytest.mark.parametrize("q", ["Why did Infosys's margin fall last quarter?", "Explain HDFC Bank's latest results in simple words.",
                               "How has the RBI's repo rate changed this year?", "What is a REIT?",
                               "Compare Maruti and Tata Motors on growth and debt."])
def test_a_recognised_describing_question_may_reach_the_writer(q):
    kinds = routing.classify(q, named_company=any(c in q for c in ("Infosys", "HDFC", "Maruti")))   # as the live path calls the router
    assert advice.writer_may_answer(q, kinds) is True, q


@pytest.mark.parametrize("q, kinds", [("Tell me something nice", []), ("Hello", []), ("What do I hold?", ["holdings"])])
def test_an_unrecognised_question_or_the_members_holdings_never_reach_it(q, kinds):
    assert advice.writer_may_answer(q, kinds) is False


@pytest.mark.parametrize("q", ["Put money in Nifty Bees?", "Park it in gold?", "Average down?", "Book profit?", "Get out now?",
                               "Lagau kya?", "Daal du?"])
def test_a_money_act_with_no_describing_frame_never_reaches_it(q):
    assert advice.writer_may_answer(q, sorted(advice.DESCRIBING_KINDS)) is False, q


def test_it_stays_fast_on_very_long_input():
    q = ("Should I " + "really " * 2000 + "put money in TCS? ") * 3
    t = time.perf_counter()
    for _ in range(20):
        advice.decision_kind(q)
        advice.writer_may_answer(q, ["company"])
    assert (time.perf_counter() - t) / 20 < 0.05


# the 658 bank questions B3 holds: describing ones the decision form must leave alone, and the three it rightly reads as the reader's decision
@pytest.mark.parametrize("q", ["How big should my emergency fund be, and where should I keep it?", "How can I buy government bonds through RBI Retail Direct?",
                               "How can someone in India invest in US stocks, and what are the costs and taxes?",
                               "How do I switch from a regular plan to a direct plan, and is it taxed?",
                               "How much will rupee depreciation add to my US education or travel costs?",
                               "I hold HDFC Bank, Infosys and ITC. What are the main risks in this mix?",
                               "I keep hearing \"soft landing\". What does it mean, and are we getting one?"])
def test_bank_questions_that_describe_are_not_decisions(q):
    assert advice.decision_kind(q) is None, q


@pytest.mark.parametrize("q", ["How much of my money should be in equity at age 30, 45 and 60?", "Should I choose NPS Tier 1 or Tier 2, and what is the asset-allocation choice?",
                               "Should I prepay my home loan or invest the money?"])
def test_bank_questions_that_ask_the_readers_decision_are(q):
    assert advice.decision_kind(q) is not None, q


@pytest.mark.parametrize("q", ["Exit strategy kya hai?", "What is a put option?", "Buy and hold kya hai?", "How does a put-call ratio work?",
                               "What is Demerged: you now hold all its parts?", "Exit load ka matlab kya hai?", "What does book profit mean?"])
def test_a_term_asked_for_its_meaning_is_not_a_decision(q):
    # over every Glossary name and alias as "What is X?", "X kya hai?" and "How does X work?" (12,159 forms), none is read as a decision
    assert advice.decision_kind(q) is None, q
