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


# ---- 5. under 0.86 only with part A and the next row well behind (the coordinator, 30 Dec 2026, 15:41 IST)

def test_a_row_under_the_score_is_taken_only_with_part_a_and_a_gap():
    row = ("asked_as", "B99", "What are the risks of small caps?")
    q = "what are the risks of small company shares"
    assert askedas.meaning_why(q, [(*row, 0.80), ("asked_as", "B93", "Another row?", 0.60)], None)[0] == row[1:]
    assert askedas.meaning_why(q, [(*row, 0.77), ("asked_as", "B93", "Another row?", 0.60)], None)[0] is None      # under the floor
    near = ("asked_as", "B93", "What risks do small company shares carry?", 0.79)
    assert askedas.meaning_why(q, [(*row, 0.80), near], None)[0] is None          # the next row within 0.03 and it carries the words too
    lacks = ("asked_as", "B92", "What is a corporate FD (fixed deposit)?", 0.79)
    assert askedas.meaning_why(q, [(*row, 0.80), lacks], None)[0] == row[1:]      # the next row fails part A: no gap refusal
    assert askedas.meaning_why("what are the risks of small company shares in a crash",
                               [(*row, 0.80), ("asked_as", "B93", "Another row?", 0.60)], None)[0] is None   # part A fails: "crash"


def test_better_than_names_only_the_side_the_row_does_not_cover():
    assert ladder.better_line("is an fd better than a debt fund",
                              "What is a fixed deposit, and how is it different from a debt fund?") == "FinLit doesn't say which is better."


# ---- (a) and (b) of 16:33 IST

def test_a_big_sum_never_takes_the_small_amount_row():
    row = "How do I start investing with a small amount?"
    assert askedas.big_for_small("how do i start investing with 5 crore rupees", row)
    assert not askedas.big_for_small("how do i start investing with 500 rupees a month", row)
    assert askedas.meaning_why("how do i start investing with 5 crore rupees", [("asked_as", "B91", row, 0.95)], None)[0] is None


def test_a_point_leaning_on_the_one_before_never_leads_and_a_line_one_with_the_figure_stands():
    doc = {"v": 1, "type": "concept", "subject": {"kind": "concept", "id": "ppf", "name": "What is PPF?"}, "private": False,
           "cells": {"held.1": {"value": "7.1%", "unit": "text", "period": "as of 23 Dec 2026", "basis": None, "source": "s1", "display": "7.1%"},
                     "held.2": {"value": "6.7%", "unit": "text", "period": "as of 23 Dec 2026", "basis": None, "source": "s1", "display": "6.7%"}},
           "blocks": [{"kind": "verdict", "text": "The PPF pays {held.1} a year, set each quarter by the government.", "sources": ["s1"]},
                      {"kind": "scope", "text": "From FinLit's Learn pages, as of 23 Dec 2026."},
                      {"kind": "points", "title": "What it means", "sources": ["s1"], "items": [
                          {"claim": "It also lists the Recurring Deposit at {held.2} compounded quarterly.", "plain": True},
                          {"claim": "The rates change each quarter.", "plain": True}]},
                      {"kind": "sources", "items": [{"id": "s1", "name": "FinLit Learn: Small savings", "link": "/learn/economy/x#faq"}]}]}
    assert ladder.attribute_doc(doc, "what is ppf interest rate", "What is PPF?") is doc
    doc2 = {**doc, "blocks": [{**doc["blocks"][0], "text": "The PPF is a government savings scheme."}, *doc["blocks"][1:]]}
    assert ladder.attribute_doc(doc2, "what is ppf interest rate", "What is PPF?") is doc2     # "It also ..." never leads
