"""MKT-27: two things compared keep their generic words (ask/ontopic.compared)."""
import pytest

from finlit.ask import ontopic as O


# MKT-27 (the coordinator, 26 Dec 2026): a generic word that is part of one of the two things compared is the question's own, and one of the
# two must then be in the line whole. Before / after on the 623-question bank's stored replies (three runs): MKT-27's not-held reply 0.5 -> 0
# (it only repeated the question), MFD-13's Glossary side-by-side of rolling returns 0 -> 0.4; nothing else moved.
def test_two_things_compared_keep_their_generic_words():
    q = "What is the difference between price-return and total-return indices?"
    assert O.compared(q) == [{"price", "return"}, {"total", "return", "indice"}]
    line = "A price return index tracks only the change in share prices; a total return index also adds back the dividends paid."
    assert O.on_topic(q, line) >= O.ON_TOPIC
    assert O.on_topic(q, "Prices rose in total this year.") == 0.0                 # the generic words alone, no compared thing whole
    assert O.on_topic(q, "The world's largest index by value is the S&P 500.") == 0.0
    # one side only reads as main reads it (the coordinator, 27 Dec 2026): no generic word kept for it
    assert O.on_topic("What is the difference between point-to-point and rolling returns?",
                      "Rolling returns are measured over every window of a fixed length instead of one start and end date.") == 0.0
    assert O.on_topic("What is the difference between point-to-point and rolling returns?",
                      "A point-to-point return runs from one start date to one end date; rolling returns take every window of a fixed length.") >= O.ON_TOPIC


def test_a_question_comparing_nothing_keeps_the_generic_rule():
    assert O.compared("Which is the largest company in the world?") == [] and O.compared_generic("What is the price of gold today?") == set()
    assert O.on_topic("Which is the largest ocean in the world?", "The world's largest company by market value is listed in the US.") == 0.0
    long_q = "difference between " + "a" * 400 + " and b"
    assert O.compared(long_q) == []


# The coordinator's near misses (27 Dec 2026): a compared thing that kept a generic word must stand in the line together, its words side by
# side in the question's order with at most one word between, not only somewhere in it
def test_a_compared_thing_must_stand_together():
    q = "What is the difference between a market order and a limit order?"
    assert O.on_topic(q, "L&T won an order worth ₹2,500 crore in the Middle East market.") == 0.0
    assert O.on_topic(q, "A market order buys at the best price now; a limit order waits for your price.") >= O.ON_TOPIC
    q = "What is the difference between book value and market value?"
    assert O.on_topic(q, "The company's order book stood at ₹4,200 crore, and its value rose.") == 0.0
    assert O.on_topic(q, "The bond market fell as the value of older bonds dropped.") == 0.0
    assert O.on_topic(q, "Book value is what the balance sheet says the equity is worth; market value is what the shares trade for.") >= O.ON_TOPIC
    assert O.stands_together(["market", "value"], "its market value") and O.stands_together(["market", "value"], "the market's fair value")
    assert not O.stands_together(["market", "value"], "the market fell as the value dropped")


# The coordinator's fresh near misses (27 Dec 2026): one of the two things as a phrase, nothing on the comparison, read as main reads it
@pytest.mark.parametrize("q,line", [
    ("What is the difference between book value and market value?", "The market value of all listed companies in India was ₹470 lakh crore."),
    ("What is the difference between fixed rate and floating rate?", "The RBI's fixed rate repo window took ₹20,000 crore."),
    ("What is the difference between total return and price return indices?", "Total returns filed for income tax rose 7%."),
])
def test_one_compared_thing_alone_gets_no_generic_word(q, line):
    assert not O.both_stand(q, line) and O.on_topic(q, line) == 0.0


def test_both_things_standing_in_the_reply_keep_their_generic_words():
    q = "What is the difference between book value and market value?"
    assert O.both_stand(q, "Book value is the equity in the books; market value is what the shares trade for.")
    assert not O.both_stand(q, "Book value is the equity in the books.")
