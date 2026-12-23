"""MKT-13 (OWN-AI's finding; the coordinator's queue for B3, 23 Dec 2026): "What was today's advance-decline ratio?" got no card, though FinLit's
market breadth holds each session's rose and fell counts: breadth_ask wanted the words stocks, shares, companies or breadth. The advance-decline
words are now a breadth question, and its card leads with the ratio (rose ÷ fell) for the latest counted session, dated. Every other breadth
answer and B7's pins are unchanged (tests/test_ask_technicals_card.py)."""
from __future__ import annotations

import pytest

from finlit.ask import cards
from test_ask_technicals_card import BREADTH

MKT_13 = "What was today's advance-decline ratio?"


@pytest.mark.parametrize("q", [MKT_13, "advance decline ratio", "How many advances and declines were there today?", "What is the A/D ratio?",
                               "advances vs declines today", "What's the advance/decline ratio?"])
def test_the_advance_decline_words_are_a_breadth_question(q):
    assert cards.breadth_ask(q) == {"crossed": False, "ad": True}, q


@pytest.mark.parametrize("q", ["What is the Nifty's advance-decline ratio?", "Will the advance-decline ratio improve?", "Why did declines beat advances?"])
def test_an_index_a_forecast_or_a_reason_is_not(q):
    assert cards.breadth_ask(q) is None, q


def test_other_breadth_questions_are_as_before():
    assert cards.breadth_ask("How many stocks are above their 200-day average?") == {"crossed": False}
    assert cards.breadth_ask("Which stocks crossed above their 200-day moving average today?") == {"crossed": True}


def test_the_card_leads_with_the_ratio_and_its_date():
    lines = cards.breadth_lines(BREADTH, False, ad=True)
    assert lines[0] == ("On 21 Dec 2026, 700 stocks rose and 450 fell: an advance-decline ratio of 1.56 (rose ÷ fell). "
                        "[FinLit market breadth, Sector Pulse's stocks]")
    assert lines[1].startswith("On 21 Dec 2026, 640 of the 1,152 stocks with 200 sessions of prices")
    assert cards.breadth_lines(BREADTH, False) == cards.breadth_lines(BREADTH, False, ad=True)[1:]      # nothing else changes


def test_no_fell_count_gives_no_ratio_line():
    days = [dict(d, fell=0) for d in BREADTH["days"]]
    lines = cards.breadth_lines(dict(BREADTH, days=days), False, ad=True)
    assert lines[0] == "On 21 Dec 2026, 700 stocks rose and none fell, so there is no advance-decline ratio to work out. [FinLit market breadth, Sector Pulse's stocks]"


class _Gw:
    def __init__(self, body):
        self.body, self.paths = body, []

    async def json(self, path, params=None, subject=""):
        self.paths.append(path)
        return self.body


async def test_live_card_answers_mkt_13_from_the_breadth_route():
    gw = _Gw(BREADTH)
    c = await cards.live_card(gw, MKT_13)
    assert gw.paths == ["/api/sectors/breadth"] and c["kind"] == "breadth" and "advance-decline ratio of 1.56" in c["text"].splitlines()[0]
