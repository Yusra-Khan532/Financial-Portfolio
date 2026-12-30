"""The coordinator's next list (30 Dec 2026, 13:30 IST): what is asked must be what the row is about.

A. A row the meaning search finds is taken only when every content word asked (the thing and what happens to it) is in the row's question,
   its listed wordings or its answer's first sentence; else the reply is honest and the row is offered. The sector IT written in capitals is
   never the pronoun "it" the word table drops."""
import pytest

pytest.importorskip("numpy")

from finlit.ask import askedas, ladder  # noqa: E402


@pytest.fixture(autouse=True)
def _on(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    monkeypatch.setattr(ladder, "branch_rules", lambda: True)


def _row(question, score, page="B91"):
    return [("asked_as", page, question, score)]


def test_a_row_without_the_thing_asked_is_not_taken():
    # "lock in for a normal mutual fund" is not the ELSS row: "normal" is the ordinary kind, not ELSS
    got, why = askedas.meaning_why("lock in for a normal mutual fund", _row("What is the lock-in for ELSS funds?", 0.876), None)
    assert got is None
    assert askedas._head_missing("lock in for a normal mutual fund", "B91", "What is the lock-in for ELSS funds?")


def test_a_row_saying_every_word_asked_is_still_taken():
    assert not askedas._head_missing("what is the lock in for elss funds", "B91", "What is the lock-in for ELSS funds?")


def test_the_it_sector_is_never_the_pronoun():
    assert askedas.asked_as("how does a weak rupee affect me") == "how does a weak rupee affect me"
    assert askedas.asked_as("why does a weak rupee help IT companies") == "What does a weak rupee do to IT companies?"
    assert askedas.asked_as("how does a weak rupee affect it companies") == "What does a weak rupee do to IT companies?"


# ---- B1. the row holding every word asked is not refused by a nearer-looking one

def test_the_row_holding_every_word_beats_the_held_row_that_lacks_one():
    assert askedas.asked_as("why do share prices fall after good results") == "Why do some good companies' shares fall after good results?"


def test_the_gap_does_not_refuse_a_row_whose_question_holds_every_word():
    rows = [("asked_as", "B98", "Why do some good companies' shares fall after good results?", 0.935),
            ("asked_as", "B42", "Why do share prices fall on bad news?", 0.906)]
    assert not askedas._question_lacks("why do share prices fall after good results", rows[0][2])
    assert askedas._question_lacks("why do share prices fall after good results", rows[1][2])
    got, why = askedas.meaning_why("why do share prices fall after good results", rows, None)
    assert got == ("B98", rows[0][2]), why


# ---- B2. "is X -er than Y": both sides in the row

def test_a_comparison_needs_both_sides_in_the_row():
    assert askedas._than_unsaid("are government bonds safer than fixed deposits", "B92",
                                "How do government bonds compare with company bonds?")
    assert not askedas._than_unsaid("Are factor ETFs costlier than a Nifty 50 ETF?", "B91", "Do factor ETFs cost more than a Nifty 50 ETF?")
    assert not askedas._than_unsaid("what is a government bond", "B92", "How do government bonds compare with company bonds?")


# ---- B5. a meaning that already says what something is is never put after "X is"

def test_a_meaning_saying_what_it_is_stands_as_it_is():
    from finlit.ask import answergeneral
    ltp = {"term": "Last traded price (LTP) and closing price", "text": "The LTP is the price of the most recent trade. The closing price is ..."}
    nav = {"term": "Net asset value (NAV)", "text": "The value of one unit of a mutual fund, calculated at the end of each business day."}
    assert answergeneral._side_said(ltp) == "The LTP is the price of the most recent trade"
    assert answergeneral._side_said(nav).startswith("NAV is the value of one unit")


def test_the_it_row_is_not_taken_on_the_meaning_path_for_a_question_naming_no_sector():
    rows = [("asked_as", "B70", "What does a weak rupee do to IT companies?", 0.925)]
    assert askedas.meaning_why("how does a weak rupee affect me", rows, None)[0] is None
    assert "rupee" in askedas._head_words("rupee dollar rate and why it matters")       # a money word counts unless an amount is given


# ---- corrections on #2948 (the coordinator, 30 Dec 2026, 14:08 IST)

def test_only_a_small_sum_is_a_small_amount():
    assert askedas._amount_of("how do i start investing with 500 rupees a month") == 500
    assert askedas._amount_of("how do i start investing with 5 crore rupees") == 5e7
    rows = [("asked_as", "B91", "How do I start investing with a small amount?", 0.937)]
    assert askedas.meaning_why("how do i start investing with 5 crore rupees", rows, None)[0] is None
    assert askedas.meaning_why("how do i start investing with 500 rupees a month", rows, None)[0] is not None


def test_a_product_asked_must_be_in_the_row_on_the_words_path():
    assert askedas.find("why was my loan application rejected") is None
    assert askedas.find("how is interest on my home loan taxed") is None


def test_the_attribute_is_found_through_a_cell():
    doc = {"v": 1, "type": "concept", "subject": {"kind": "concept", "id": "sgb", "name": "What is a sovereign gold bond?"}, "private": False,
           "cells": {"held.1": {"value": "2.50%", "unit": "text", "period": "as of 23 Dec 2026", "basis": None, "source": "s1",
                                "display": "2.50%"}},
           "blocks": [{"kind": "verdict", "text": "A sovereign gold bond is a government security that pays a fixed interest rate.",
                       "sources": ["s1"]},
                      {"kind": "scope", "text": "From FinLit's Learn pages, as of 23 Dec 2026."},
                      {"kind": "points", "title": "What it means", "sources": ["s1"], "items": [
                          {"claim": "Under the 2022-23 scheme a bond paid {held.1} a year on its nominal value.", "plain": True},
                          {"claim": "Later tranches are held nowhere on FinLit.", "plain": True}]},
                      {"kind": "sources", "items": [{"id": "s1", "name": "FinLit Learn: Gold", "link": "/learn/economy/gold#faq"}]}]}
    out = ladder.attribute_doc(doc, "what is sovereign gold bond interest rate", "What is a sovereign gold bond?")
    assert out["blocks"][0]["text"].startswith("Under the 2022-23 scheme a bond paid {held.1} a year")
