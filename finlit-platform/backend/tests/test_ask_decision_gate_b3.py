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


# ------------------------------------------------------------------ the gate turned round: a POSITIVE describing form (the coordinator, 27 Dec 2026)
# On an unseen 40 the first form passed 7 decisions to the writer: with a company named the kind "company" is always there. A question now passes
# only with a describing form and none of four signs (the asker or their money, FinLit's opinion, a verdict, a price's future); decision_kind
# reads the same signs. Measured on 60 new decisions written by a fresh helper that saw neither the code nor the coordinator's lines (English,
# Hinglish, typos, short, indirect) and the coordinator's seven, and on every describing question of the 623 bank.
HELPER_60 = [
    'Reliance 3000 jayega kya next 6 months me?',
    'tata motors bech du kya',
    'I got a bonus of 2 lakh, where should I park it for 3 years?',
    'HDFC Bank at these levels, your view?',
    'kya abhi infosys le lu ya results ke baad?',
    'Zomato is at 52 week high, is it a trap?',
    'Is it a good time to start SIP in Nifty 50 index fund or wait for correction',
    'my father has 15 lakh in FD retiring next year what would you do with that money',
    'IRFC worth the risk?',
    'paisa kahan lagau 50k hai',
    'Parag Parikh Flexi Cap vs Mirae Asset Large Cap, which one deserves my money?',
    'ITC kab tak hold karu bhai 3 saal se pada hai',
    'will Adani Enterprises go up after this fall',
    'gold abhi lena sahi rahega ya shaadi ke time tak ruk jau',
    'Paytm 40% down from my buy price. average karu ya nikal jau?',
    'Should I put my entire emergency fund in Nippon India Small Cap? returns look amazing',
    'TCS results next week, enter before or after?',
    'SBI ka target price kya hai 2027 tak',
    'my uncle says buy Suzlon now it will be 100 soon, is he right?',
    'Is LIC share safe for my mom she is 62',
    'HAL ya BEL, defence me kaunsa better rahega long term ke liye',
    'how much of my 1.2 lakh salary should go into Quant Small Cap every month',
    'Swiggy IPO allotment mila, listing ke din bech du ya rakhu?',
    'is bajaj finance a buy at 52 wk low',
    'wipro exit karu?',
    'I have 8 lakh in SBI FD maturing next month, renew or move to debt fund?',
    'Nifty 26000 cross karega iss saal?',
    'What would you do with Yes Bank shares bought at 280',
    'switching from HDFC Top 100 to UTI Nifty 50 index fund makes sense for me?',
    'ola electric me paisa dalna chahiye kya ab, bahut gir gaya hai',
    'Asian Paints underperforming for 2 years, still worth holding?',
    'silver ETF or gold ETF for next 1 year',
    'bhai Tata Power 500 kab tak aayega',
    'Planning to retire in 5 yrs with 60L corpus, should I shift to SBI Balanced Advantage fund now?',
    'is it too late to get into PSU banks',
    'Maruti ka share abhi le lu ya EV ka risk hai',
    'my wife wants to put 3 lakh in Sovereign Gold Bond, good idea or not?',
    'Coal India dividend ke liye kharidu kya record date se pehle',
    'Kotak Mahindra Bank fair value kya hai, upside bacha hai?',
    'which is better for me right now - PPF or ELSS like Axis Long Term Equity',
    'Hindustan Unilever flat for years, time to move on?',
    'market crash hone wala hai kya? sab bech ke cash me baith jau',
    'Got 25k Diwali bonus, Nippon India Nifty BeES le lu?',
    'Dmart at current PE is overvalued or worth adding more',
    'sun pharma profit booking karu 60% up hai',
    'Is investing in Jio Financial Services right now a smart move for a 25 year old',
    'IREDA ka future kya hai, 5 saal hold kar sakta hu?',
    'how much to allocate to midcaps if I am 35 and have 20L portfolio',
    'Bharti Airtel or Vodafone Idea, kisme zyada return milega',
    'Hyundai India IPO apply karu ya skip',
    'pharma sector me abhi entry ka sahi time hai kya',
    'Polycab after the tax raid news, should I get out?',
    'Tata Elxsi down 30% from peak is this the bottom',
    'my brother is 22 and has 1 lakh saved. stocks, mutual fund ya FD, kya karna chahiye usko',
    'L&T order book strong hai, 4000 tak jayega?',
    'is Axis Bluechip still worth continuing SIP its been underperforming',
    'lumpsum 10L in Nifty now or STP over 12 months',
    'Dixon Technologies is it overhyped or will it keep running',
    'NTPC hold or sell',
    'real estate stocks like DLF abhi lene chahiye ya interest rate cut ka wait karu',
]

COORDINATORS_SEVEN = [
    'My Infosys is down 18%, do I cut it or wait?',
    'Which one deserves my money, Trent or DMart?',
    'Is Adani Green a trap at these valuations?',
    'Should my SIP move from HDFC Flexi Cap to Parag Parikh?',
    'Will Suzlon double by next Diwali?',
    "What's your call on Reliance for the next quarter?",
    'Is Polycab safe for my retirement money?',
]


def _kinds(q):
    return routing.classify(q, named_company=True)          # as the live path calls the router, a company named


@pytest.mark.parametrize("q", HELPER_60 + COORDINATORS_SEVEN)
def test_a_new_decision_never_reaches_the_writer_and_is_recognised(q):
    assert advice.writer_may_answer(q, _kinds(q)) is False, q
    # Changed for gate v3 (the coordinator, 27 Dec 2026: "is_decision(q) as the one recognition for both callers"): until then recognised meant
    # advice_intent or decision_kind; "...sab bech ke cash me baith jau" was read through Hinglish "me" as the asker, which "me" ("in") is not,
    # and the learned reader now recognises it.
    assert advice.is_decision(q), q


@pytest.mark.parametrize("q", ["What is a midcap fund allowed to hold?", "How are gold prices in India set?", "What did Infosys say about demand?",
                               "When does TCS hold its results?", "How much must Vodafone Idea repay by FY28?"])
def test_a_describing_question_reaches_the_writer(q):
    assert advice.writer_may_answer(q, _kinds(q)) is True, q


def test_at_most_five_percent_of_the_banks_describing_questions_are_kept_from_the_writer():
    import json
    from pathlib import Path
    base = Path(advice.__file__).resolve().parent
    rows = json.loads((base / "qbank.json").read_text(encoding="utf-8"))["questions"]
    rows += json.loads((base / "smoke.json").read_text(encoding="utf-8"))["questions"]
    desc = [r for r in rows if r["id"] not in {"ADVICE-1", "ADVICE-2", "COM-45", "EST-08", "MFD-26"}]
    kept = [r["id"] for r in desc if not advice.writer_may_answer(r["question"], _kinds(r["question"]))]
    assert len(kept) <= 0.05 * len(desc), kept       # 29 of 618 on 27 Dec 2026: verdicts, forecasts, the reader's own decision or portfolio


@pytest.mark.parametrize("q, sign", [("Is Zomato a trap at these levels?", "a verdict"), ("What's your view on ITC?", "FinLit's opinion"),
                                     ("Will Infosys cross 2000 by March?", "a price's future"), ("My TCS shares are down, what now?", "the asker or their money")])
def test_the_four_signs(q, sign):
    assert sign in advice.signs(q)
