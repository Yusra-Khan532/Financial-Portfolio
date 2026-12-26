"""The shared whole-phrase reader (ask/phrase.py), on the near misses of the train-36 probe (26 Dec 2026): the 17 wrong takes found in seven
cards, and the price-moves card's probe lines. Each line says what the reader sees in it; each card's own tests say what the card then does.
This file is copied unchanged into each card's branch, as phrase.py is."""
from __future__ import annotations

import pytest

from finlit.ask import phrase as F

# (question, mine, abroad, fund, measures)
WRONG_TAKES = [
    ("What is the dividend history of an ITC mutual fund?", False, False, True, ["dividend"]),
    ("What is ITC's dividend payout history versus its debt?", False, False, False, ["dividend", "debt"]),
    ("What is the dividend history of my ITC shares?", True, False, False, ["dividend"]),
    ("What does my pledge of shares for a loan tell the bank?", True, False, False, ["debt"]),
    ("What does pledging gold for a loan mean? Examples?", False, False, False, ["debt"]),
    ("What does a mutual fund's pledge tell investors? Examples", False, False, True, []),
    ("What does pledging shares for margin tell a broker? examples", False, False, False, ["margin"]),
    ("What does promoter pledging tell investors in US companies?", False, True, False, []),
    ("Which Nifty 50 and Nifty Next 50 companies cut debt the most?", False, False, False, ["debt"]),
    ("Did Reliance cut debt the most among Nifty 50 companies?", False, False, False, ["debt"]),
    ("Which Nifty 50 companies cut net debt the most?", False, False, False, ["net debt"]),
    ("Which Nifty 50 companies cut working capital debt the most?", False, False, False, ["working capital"]),
    ("Why does ITC's consolidated debt differ from its standalone debt?", False, False, False, ["debt"]),
    ("ITC standalone vs consolidated dividend", False, False, False, ["dividend"]),
    ("What is Tata Motors Finance's loan book?", False, False, False, ["debt"]),
    ("Compare Tata Power and Tata Motors", False, False, False, []),
    ("Is Asian Paints' dividend yield expensive versus peers?", False, False, False, ["dividend"]),
]


@pytest.mark.parametrize("q, is_mine, is_abroad, is_fund, named", WRONG_TAKES)
def test_the_seventeen_wrong_takes_as_the_reader_sees_them(q, is_mine, is_abroad, is_fund, named):
    assert (F.mine(q), F.abroad(q), F.fund(q), F.measures(q)) == (is_mine, is_abroad, is_fund, named), q


@pytest.mark.parametrize("q, phrases", [
    ("How have IT stocks done over the last three months?", ["it"]),
    ("How did Tata Steel shares do over the last 3 months?", ["tata steel"]),
    ("How did US tech stocks do in the last 3 months?", ["us tech"]),
    ("How have small cap IT stocks done over the last 3 months?", ["small cap it"]),
    ("How have IT and pharma stocks done over the last 3 months?", ["it and pharma"]),
    ("How did bank stocks do compared with IT stocks over the last 3 months?", ["bank", "it"]),
    ("Which IT stocks gained or fell the most in the last three months?", ["it"]),
    ("Why have Indian IT stocks moved the way they have over the last three months?", ["it"]),
    ("How have all listed pharma stocks moved in the last 3 months?", ["pharma"]),
    ("Which Nifty 50 and Nifty Next 50 companies cut debt the most?", ["nifty 50 and nifty next 50"]),
    ("Did Reliance cut debt the most among Nifty 50 companies?", ["cut debt most among nifty 50"]),
])
def test_subject_phrases(q, phrases):
    assert F.subject_phrases(q) == phrases


@pytest.mark.parametrize("q", ["How did US tech stocks do?", "Which S&P 500 companies cut debt?", "How have Chinese tech stocks moved?",
                               "Is Apple in the US expensive?", "How have Japanese auto stocks done this year?", "What do Nasdaq stocks tell us?",
                               "Dividend history for US companies", "Which companies are listed with US exchanges?", "What do promoters do to US firms?"])
def test_another_country(q):
    assert F.abroad(q)


@pytest.mark.parametrize("q", ["Tell us about ITC's dividends", "Show us the IT stocks", "Can you help us read P/E?", "Which Nifty 50 companies cut debt?",
                               "Give us ITC's dividend record", "What does this mean for us as investors?"])
def test_us_the_pronoun_and_india_are_not_another_country(q):
    assert not F.abroad(q)


@pytest.mark.parametrize("q, own, others", [
    ("What is ITC's dividend payout history versus its debt?", ["dividend"], ["debt"]),
    ("Which Nifty 50 companies cut net debt the most?", ["debt"], ["net debt"]),
    ("ITC standalone vs consolidated revenue and profit", ["revenue", "profit"], []),
    ("Why does ITC's consolidated debt differ from its standalone debt?", ["revenue", "profit"], ["debt"]),
])
def test_other_measures(q, own, others):
    assert F.other_measures(q, own) == others


def test_mine_and_fund():
    assert F.mine("How much dividend did I get from ITC?") and F.mine("How did my IT stocks do?") and not F.mine("How did IT stocks do?")
    assert F.fund("ITC mutual fund dividend") and F.fund("Nifty 50 ETF") and not F.fund("ITC dividend history")
