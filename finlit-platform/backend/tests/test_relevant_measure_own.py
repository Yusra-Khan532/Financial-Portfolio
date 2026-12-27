"""ladder.relevant: time and quantity filler is not one of the question's own words, and a measure the question names must be in the piece
(B3's finding from the owner's 35, 27 Dec 2026; the coordinator: the reply must hold the question's particular subject and its measure)."""
from __future__ import annotations

import pytest

from finlit.ask import ladder

DRAWDOWN = {"doc": "Nifty 50", "heading": "Falls", "cite": "FinLit Learn: Nifty 50 › Falls",
            "text": "In FinLit's five years of Nifty 50 closes, three falls of 10% or more came over the last years."}
DEBT = {"doc": "Balance sheets", "heading": "Debt", "cite": "FinLit Learn: Balance sheets › Debt",
        "text": "Nifty 50 companies that cut their net debt most over three years did it from operating cash, not equity."}
NPA = {"doc": "Banks", "heading": "Asset quality", "cite": "FinLit Learn: Banks › Asset quality",
       "text": "Gross NPAs of listed banks fell to a decade low as bad loans were written off and recovered."}


def test_filler_words_do_not_carry_a_piece_and_the_named_measure_must_be_there():
    q = "Which Nifty 50 companies have reduced their debt the most over the last three years?"
    assert ladder.relevant([DRAWDOWN, DEBT], q) == [DEBT]


def test_a_measure_is_found_by_its_family():
    assert ladder.relevant([NPA, DRAWDOWN], "How have bad loans at banks moved?") == [NPA]
    assert ladder.relevant([NPA], "What is the GNPA trend of listed banks?") == [NPA]
    assert ladder.relevant([DEBT], "Which Nifty 50 companies are deleveraging?") == [DEBT]


def test_a_question_with_no_measure_is_as_before():
    q = "How many Nifty 50 falls of 10% came in five years?"
    assert ladder.relevant([DRAWDOWN], q) == [DRAWDOWN]


def test_only_filler_left_keeps_every_piece_as_before():
    assert ladder.relevant([DRAWDOWN, DEBT], "And over the last three years?") == [DRAWDOWN, DEBT]


def test_a_measure_after_the_first_clause_is_secondary_and_debt_funds_are_not_debt():
    loans = {"doc": "Banks", "heading": "Questions people ask", "cite": "FinLit Learn: Banks › Are bank loans growing faster than deposits?",
             "text": "Bank loans have grown faster than deposits for two years; banks lean on certificates of deposit."}
    assert ladder.relevant([loans], "Why is deposit growth lagging loan growth at banks, and what does it do to bank margins?") == [loans]
    funds = {"doc": "Mutual fund categories explained", "heading": "Equity categories", "cite": "FinLit Learn: Mutual fund categories",
             "text": "Equity mutual funds are taxed as listed shares; debt mutual funds bought after April 2023 at the slab rate."}
    assert ladder.relevant([funds], "How are equity and debt mutual funds taxed now?") == [funds]


def test_a_snapshot_of_the_named_company_is_kept_without_the_measures_word():
    snap = {"doc": "Paints", "heading": "Company snapshots › Asian Paints", "cite": "FinLit Learn: Paints › Company snapshots › Asian Paints",
            "text": "Asian Paints is India's largest paint maker, with revenue of ₹34,000 crore in FY26."}
    assert ladder.relevant([snap], "What is Asian Paints' market share, and how has it changed?") == [snap]


def test_with_no_piece_on_the_measure_the_list_stays_and_the_guard_holds_the_answer_back():
    q = "Which Nifty 50 companies have reduced their debt the most over the last three years?"
    assert ladder.relevant([DRAWDOWN], q) == [DRAWDOWN]
    assert ladder.topic_score(q, "From FinLit Learn:\n- " + DRAWDOWN["text"]) == 0.0
    assert ladder.topic_score(q, "From FinLit Learn:\n- " + DEBT["text"]) != 0.0


@pytest.mark.parametrize("q,text", [
    # the coordinator's pieces, 27 Dec 2026: right pieces in the trade's other words are on the measure
    ("What is the bank's asset quality trend?", "Gross stage 3 loans fell to 2.1%"),
    ("How are bad loans at microfinance lenders?", "PAR 30 rose to 6.2% and write-offs doubled"),
    ("How have margins moved at Infosys?", "EBIT was 24.5% of revenue"),
    ("Which companies have the most debt?", "The company owes ₹2.1 lakh crore"),
    ("Which companies have the most debt?", "Net gearing stood at 4.1 times"),
    ("Which companies have the most debt?", "This is what a company has borrowed"),
    ("Which PSUs pay the highest dividends?", "It paid ₹26.5 a share, a yield of 6%"),
    ("Who has the highest market share in two-wheelers?", "It sold 38% of all two-wheelers, the most"),
    ("What is L&T's order book?", "Its unexecuted orders were ₹8,53,514 crore"),
    ("What is the railway capex this year?", "₹2.62 lakh crore of capital outlay"),
    ("Which promoters have pledged shares?", "4.0% of promoters' shares are encumbered"),
])
def test_the_trades_other_words_are_on_the_measure(q, text):
    assert ladder.measure_held({"text": text}, q)


def test_the_guard_says_nothing_is_held_only_when_the_registry_holds_no_such_kpi_for_the_industry_named(monkeypatch):
    assert not ladder.registry_holds("Which Nifty 50 companies have reduced their debt the most over the last three years?")
    assert ladder.registry_holds("Which banks have the lowest NPAs?")                 # a bank KPI: in doubt, the reply stays as today
    assert ladder.registry_holds("What is the cement industry's margin trend?")
    assert not ladder.registry_holds("Why is the rupee weak?")                         # no measure named
    q, text = "Which banks have the lowest NPAs?", "From FinLit Learn:\n- Banks' loans grew 12% in the year as deposits rose."
    from finlit.ask import ontopic
    assert ladder.topic_score(q, text) == float(ontopic.on_topic(q, text, ""))       # B7's test decides, as today
    monkeypatch.setattr(ladder, "registry_holds", lambda question: False)
    assert ladder.topic_score(q, text) == 0.0                                         # no such KPI held: the measure rule says nothing is
