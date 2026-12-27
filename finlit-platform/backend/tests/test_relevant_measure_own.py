"""ladder.relevant: time and quantity filler is not one of the question's own words, and a measure the question names must be in the piece
(B3's finding from the owner's 35, 27 Dec 2026; the coordinator: the reply must hold the question's particular subject and its measure)."""
from __future__ import annotations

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
