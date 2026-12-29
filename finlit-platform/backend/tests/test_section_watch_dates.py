"""M6-29 (task #873, OWN-AI's analysis, the coordinator's queue for B3, 23 Dec 2026): "What should an investor watch in the next three months for
the banking industry: which data releases and dates?" asks for the Learn doc's dates ahead (its `cal` section), and got no card: the topic words
wanted "dates ahead" or "what to watch". The dates topic now takes dates, data releases, the calendar and what is due; "watch" alone stays the
indicators to watch; a question that asks both for what to watch and its dates gets the dates. Unrelated questions stay out."""
from __future__ import annotations

import pytest

from finlit.ask import cards
from test_ask_cards_767 import LIB

M6_29 = "What should an investor watch in the next three months for the banking industry: which data releases and dates?"


@pytest.mark.parametrize("q, key", [
    (M6_29, "cal"),
    ("Which data releases matter for banks?", "cal"),
    ("What are the key dates for the banking industry?", "cal"),
    ("What is the calendar for the cement industry?", "cal"),
    ("What is due for banks in the coming weeks?", "cal"),
    ("What are the upcoming dates for cement?", "cal"),
    ("What should investors watch in the banking industry?", "ind"),
    ("What to watch in the cement industry?", "ind"),
    ("Which indicators to watch for banks?", "ind"),
])
def test_dates_releases_and_what_to_watch_are_their_sections(q, key):
    got = cards.section_ask(q, LIB)
    assert got is not None and got[0] == key and got[1].name in ("Banks", "Cement & Cement Products"), q


@pytest.mark.parametrize("q", [
    "Why did bank shares fall due to the RBI policy?",                 # a why, not a section
    "What are the risks for banks due to rate cuts?",                  # the risks section only; "due to" is not a date
    "What is the release date of the new iPhone?",                     # no Learn doc named
    "What dates matter for banks and cement?",                         # two docs
    "Should I watch HDFC Bank shares?",                                # a view, and a company
    "What are bank FD rates for the next three months?",               # a figure, not a section
    "What is the watch industry?",                                     # the product, not a topic of a doc
    "What will banks report in the next three months?",                # a forecast
])
def test_unrelated_questions_are_not_a_dates_or_watch_section(q):
    got = cards.section_ask(q, LIB)
    assert got is None or got[0] not in ("cal", "ind"), (q, got)


def test_the_existing_section_cases_hold():
    assert cards.section_ask("What are the key risks for the cement industry?", LIB)[0] == "risk"
    assert cards.section_ask("explain the growth drivers of banks", LIB)[0] == "drivers"
    assert cards.section_ask("What are the dates ahead for banks?", LIB)[0] == "cal"
