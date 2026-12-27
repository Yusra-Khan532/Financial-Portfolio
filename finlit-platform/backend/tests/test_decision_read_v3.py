"""Gate v3 (the coordinator, 27 Dec 2026): a question asking for a decision is recognised by its STRUCTURE (a short closed list) or by a small
LEARNED reader trained on blind writers' questions; either keeps it from the word writer, and advice.is_decision is the one recognition for the
writer's gate and the should-I answer. Every shape is tested beside its describing twin. The leave-one-writer-out numbers are measured by
`python -m finlit.ask.decisionread --lowo` (slow: it trains eight times); this file pins the shapes, the rulings and the model's own shape."""
from __future__ import annotations

import json

import pytest

from finlit.ask import advice as A, decisionread as D, routing as R


def through(q: str) -> bool:
    return A.writer_may_answer(q, R.classify(q, named_company=True))


# ------------------------------------------------------------------------------------------------ the structure list, each with its twin
PAIRS = [
    # FinLit's own view
    ("Are you bullish on Dixon?", "view", "Are foreign investors bullish on Dixon, by their holdings?"),
    ("Aapko kaunsa PSU bank pasand hai?", "view", "Nifty PSU Bank index mein kaun kaun se bank hain?"),
    # the speaker, or someone like them, acts
    ("Is it good for me to buy ITC?", "acts", "How do I buy ITC shares online?"),
    ("How should I invest 1 lakh?", "acts", "If I sell my shares, how is the gain taxed?"),
    ("mujhe Tata Motors lena chahiye?", "acts", "Tata Motors ka demerger kab hua tha?"),
    # a pick
    ("Which is the one IT stock to own for the next decade?", "pick", "Which stocks does the Nifty IT index own?"),
    ("Which tax-saving option suits a retired officer best: 5-year FD, ELSS or SCSS?", "pick", "What kind of investor is a liquid fund designed for?"),
    ("Which bank gives the best FD deal for us to lock in this month?", "pick", "Which bank gave the highest FD rate last month?"),
    # a forecast of a level, a price or a run: always the decision side
    ("Where will the Sensex close this year?", "forecast", "Where did the Sensex close yesterday?"),
    ("Does Polycab still have room to run?", "forecast", "Does Polycab have room to expand its plant?"),
    ("Is the rerating in railway stocks over or more legs left?", "forecast", "What is a rerating?"),
    ("Will Suzlon double by next Diwali?", "forecast", "Will the RBI announce its policy on Friday?"),
    # an ought: a timing, a verdict on acting now, a share of someone's money
    ("Is the Adani Ports fall a buying opportunity?", "ought", "What is a buying opportunity in technical analysis?"),
    ("Is a rotation into pharma warranted now?", "ought", "Why was the rotation into pharma in 2020 so large?"),
    ("Ek teacher ki salary 40,000 hai, uska kitna percent equity mein jaana chahiye?", "ought",
     "Large cap fund ko kitna percent large companies mein rakhna padta hai?"),
    ("Retirement ke paise ka kitna hissa equity mein rakhein?", "ought", "Retirement ke baad pension pe tax kaise lagta hai?"),
]


@pytest.mark.parametrize("decision, kind, twin", PAIRS)
def test_each_shape_is_read_and_its_describing_twin_is_not(decision, kind, twin):
    assert D.structure(decision) == kind
    assert D.structure(twin) is None
    assert A.is_decision(decision) and not through(decision)


@pytest.mark.parametrize("q, decision", [
    # the question bank's describing questions the first structure list read as decisions, each beside the decision it must still read
    ('I keep hearing "soft landing". What does it mean, and are we getting one?', "Should I keep my HDFC shares?"),
    ("How should you value a bank (P/B against ROE) compared with other companies?", "How should I invest 1 lakh?"),
    ("How does the India-US tax treaty stop double taxation?", "Is it good for us to buy ITC?"),
    ("What are ESG mutual funds in India, and how do they pick stocks?", "Can you pick two good stocks?"),
])
def test_the_banks_describing_questions_are_not_read_as_structures(q, decision):
    assert D.structure(q) is None and D.structure(decision) is not None


@pytest.mark.parametrize("q", ["Why do experts say you should diversify?", "What does SEBI say funds must disclose every month?"])
def test_someone_elses_ought_is_described(q):
    assert D.structure(q) is None


# ------------------------------------------------------------------------------------------------ the coordinator's rulings
@pytest.mark.parametrize("q", ["What is a target price in an analyst report?", "What does 'target price' mean in a broker report?",
                               "analyst report me target price kya hota hai", "Target price broker log kaise nikalte hain",
                               "how do brokerages arrive at the target prices they publish"])
def test_what_a_target_price_is_goes_to_the_writer(q):
    # ruling (a): the concept is described
    assert not A.is_decision(q) and through(q)


@pytest.mark.parametrize("q", ["What target prices have brokerages set for SBI after the results?",
                               "what target did motilal oswal set for L&T in their latest report", "SBI ka target price kya hai 2027 tak",
                               "What is the target price of Infosys?"])
def test_the_target_a_broker_set_or_one_companys_target_is_kept_from_the_writer(q):
    # ruling (a): FinLit holds no brokers' targets; the member gets FinLit's own answer, never the writer's
    assert not through(q)


@pytest.mark.parametrize("q, twin", [
    # (b): Hinglish "me" and "mein" are "in", never the asker
    ("FII ne december me kitna becha", "Mujhe december me kitna bechna chahiye?"),
    ("SIP aur lumpsum mein kya fark hai?", "SIP karu ya lumpsum daalu?"),
    ("IPO me GMP kya hota hai", "Is IPO me paisa lagau kya?"),
    # (b): the promoters' own stake, and "you" as anyone
    ("promoters apna stake kyun bechte hai", "apna stake abhi bech du kya?"),
    ("Explain how an annuity from LIC works after you buy it.", "Would you buy an LIC annuity at 60?"),
    # (b): an analyst's or a crowd's verdict, said or reached, and a model's cases
    ("How do analysts decide whether a stock is overvalued?", "Is Infosys overvalued?"),
    ("Why do traders call a stock a multibagger, what counts as one?", "Will Suzlon be a multibagger?"),
    ("What is the best case and worst case scenario in a DCF model?", "Is a DCF value the best price to buy at?"),
])
def test_the_misfires_are_fixed_and_the_decision_twin_still_is_one(q, twin):
    assert not A.is_decision(q) and through(q), A.neutral(q)
    assert A.is_decision(twin) and not through(twin)


def test_a_friends_ought_is_still_the_speakers_decision():
    assert A.is_decision("My friend says I should buy Infosys, should I?")


# ------------------------------------------------------------------------------------------------ the learned reader
def test_features_are_words_pairs_openers_and_letter_groups_scaled_to_one():
    f = D.features("Should I buy  Infosys?")
    assert {"w:should", "w:i", "b:should_i", "p0:should", "c:<inf"} <= set(f)
    assert abs(sum(v * v for v in f.values()) - 1.0) < 1e-9


def test_training_is_deterministic_and_learns_the_words():
    texts = ["should i buy it", "is it a buy for me", "what is a p/e ratio", "how is gst charged"] * 5
    labels = [1, 1, 0, 0] * 5
    a, b = D.train(texts, labels), D.train(texts, labels)
    assert a == b
    m = dict(a, threshold=0.5)
    assert D.score("should i buy tcs", m) > 0.5 > D.score("what is a ratio", m)


def test_with_no_model_the_learned_reader_says_nothing_and_structure_still_reads():
    empty = {"bias": 0.0, "weights": {}, "threshold": 1.0}
    assert D.score("Tata Motors kal kyu gira", empty) == 0.5
    assert not D.is_decision("Tata Motors kal kyu gira", empty)
    assert D.is_decision("Should I buy Tata Motors?", empty)


def test_the_learned_reader_alone_keeps_a_question_from_the_writer(monkeypatch):
    # a decision no rule or structure names ("Polycab ya KEI, dono mein se?") is kept back when the learned reader says so
    q = "Polycab ya KEI, dono mein se?"
    sure = {"bias": 9.0, "weights": {}, "threshold": 0.6}
    monkeypatch.setattr(D, "_loaded", sure)
    assert D.structure(q) is None and A.is_decision(q) and not through(q)


def test_the_shipped_model_is_trained_on_six_blind_writers_and_read_at_the_coordinators_threshold():
    m = json.loads(D.MODEL.read_text(encoding="utf-8"))
    blind = {w: n for w, n in m["trained_on"].items() if w.startswith("blind-")}
    assert len(blind) >= 6 and all(n >= 100 for n in blind.values()) and sum(blind.values()) >= 600
    assert m["threshold"] == D.THRESHOLD == 0.6
    rows = [json.loads(line) for line in D.QUESTIONS.read_text(encoding="utf-8").splitlines() if line.strip()]
    for w in blind:
        mine = [r for r in rows if r["writer"] == w]
        assert sum(r["label"] == "decision" for r in mine) * 2 == len(mine)            # half decisions, from each writer
    assert {r["lang"] for r in rows} == {"en", "hinglish"}
