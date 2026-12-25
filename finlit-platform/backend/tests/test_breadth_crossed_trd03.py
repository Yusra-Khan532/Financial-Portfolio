"""TRD-03 (h2h run 6, the coordinator's queue for B3, 23 Dec 2026): "Which stocks crossed above their 200-day moving average today?" FinLit's
breadth counts name no stock and no store keeps the day each stock crossed (B7: the 200-DMA cross scan is a post-freeze item), so the honest
partial stays. The card now also says where the stocks above a 200-day average are listed now, and that it is a different average (the Stock
screener's exponential one, the breadth counts' simple one), never presented as the crossers. B7's breadth pins are unchanged
(tests/test_ask_technicals_card.py)."""
from __future__ import annotations

from finlit.ask import cards
from test_ask_technicals_card import BREADTH

SCREENER = ("- The Stock screener lists the stocks now above their 200-day exponential average (its \"Price against 200-day average\" filter "
            "above 0), a different average from the simple one counted above; it keeps no record of the day each stock crossed. [FinLit Stock screener]")


def test_which_stocks_crossed_says_where_the_stocks_above_are_listed_now_and_what_differs():
    lines = cards.breadth_lines(BREADTH, crossed=True)
    assert lines[-1] == SCREENER
    assert lines[-2].startswith("- FinLit's breadth counts do not name the stocks, so which ones crossed above the 200-day average is not held")


def test_a_count_question_gets_no_screener_line():
    assert SCREENER not in cards.breadth_lines(BREADTH, crossed=False)
