"""The asked-as layer (the coordinator, 29 Dec 2026, 12:35 and 12:50 IST, A): ask/askedas.find reaches a concept FAQ row from another
everyday wording of it (learn/data/asked_as.json, #2915), and never from a question whose left-over words change what is asked."""
import json

import pytest

from finlit.ask import askedas

ROWS = askedas.DATA / "asked_as.json"


def test_every_wording_and_every_row_s_own_question_finds_its_row():
    data = json.loads(ROWS.read_text(encoding="utf-8"))
    missed = [(w, row, askedas.find(w)) for page, rows in data.items() for row, ws in rows.items() for w in [row, *ws]
              if askedas.find(w) != (page, row)]
    assert not missed, missed[:10]


@pytest.mark.parametrize("q, row", [
    ("Is short selling allowed in India?", "What is the short-selling and pledge-margin framework in India?"),
    ("Can retail investors short sell shares in India?", "What is the short-selling and pledge-margin framework in India?"),
    ("What is a share buyback?", "What is a stock buyback, and why do companies do it?"),
    ("How do circuit limits work?", "What are circuit limits (price bands) in stocks?"),
    ("Nifty vs Sensex", "What are the Nifty 50 and the Sensex?"),
    ("How many mutual fund folios are there?", "How many mutual fund folios are there in India?"),
])
def test_another_wording_reaches_its_row(q, row):
    assert askedas.find(q)[1] == row


@pytest.mark.parametrize("q", [
    "What is the difference between CAGR and absolute return?",    # never the XIRR row: CAGR is another measure
    "What is the lock-in period in an IPO?",                       # never the PE block-sale row
    "How much tax do I pay on short-term gains?",                  # the long-term row does not state the short-term rate
    "What is the 10-year bond yield now?",                         # India's: never the US row
    "How many fund houses are there?",                             # never the folio row
    "How many folios do I have?",                                  # one member's own: no row
    "Which stock should I buy?",                                   # advice: no row
    "Does a high dividend yield mean a good stock?",
])
def test_near_misses_find_no_row(q):
    assert askedas.find(q) is None


@pytest.mark.parametrize("q", ["What is a demat account?", "What is an ELSS fund?", "What is a rights issue?", "What is free cash flow?"])
def test_a_term_asked_alone_keeps_the_glossary_meaning(q):
    assert askedas.asked_as(q) == q


def test_the_row_s_own_question_is_what_goes_on():
    assert askedas.asked_as("Is short selling allowed in India?") == "What is the short-selling and pledge-margin framework in India?"
    assert askedas.asked_as("How do circuit limits work?") == "What are circuit limits (price bands) in stocks?"
    assert askedas.asked_as("How many fund houses are there?") == "How many fund houses are there?"


def test_left_over_words_that_change_the_meaning():
    assert askedas.stems("Is the Nifty overvalued?") == askedas.stems("Is the Nifty expensive?")          # the equal words find
    assert "10-year" in askedas.stems("What is the 10-year bond yield?")                                   # a figure kept whole
    assert askedas._caps("LODR full form") == {"lodr"} and askedas._caps("What is a SIP?") == {"sip"}
    assert askedas._meaning_words(frozenset({"short", "us", "not", "2026", "export", "lot"}), frozenset()) == {"short", "us", "not", "2026", "export"}


def test_two_rows_close_together_find_none(monkeypatch):
    monkeypatch.setattr(askedas, "scored", lambda q: [(0.8, "B1", "Row one?", "row one"), (0.7, "B2", "Row two?", "row two")])
    assert askedas.find("anything") is None                        # within MARGIN of the next row
    monkeypatch.setattr(askedas, "scored", lambda q: [(1.0, "B1", "Row one?", "row one"), (1.0, "B2", "Row two?", "row two")])
    assert askedas.find("anything") is None                        # two rows meet it word for word


@pytest.mark.parametrize("q", ["Should I buy gold now?", "Is this a cyclical industry?", "When is the next RBI meeting?",
                               "What is India's fiscal deficit?", "How big should my emergency fund be, and where should I keep it?"])
def test_advice_a_page_pointed_at_a_next_date_a_held_row_and_a_part_left_over_stay_as_today(q):
    assert askedas.asked_as(q) == q


def test_a_question_that_is_one_part_of_a_row_word_for_word_stays_for_the_part_rules():
    assert askedas.asked_as("How does an iron condor work?") == "How does an iron condor work?"
