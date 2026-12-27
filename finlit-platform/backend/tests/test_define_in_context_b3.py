"""The coordinator's check (27 Dec 2026, via OWN-AI): "What is beta in stocks?" gave no card though the Glossary holds Beta; the "in Y" tail
stopped the definition. "What is X in Y?" gives X's card when X is held whole and Y is a plain context (stocks, mutual funds, a portfolio, the
market, trading). Where X in Y names another thing than the held X ("turnover in a mutual fund" is portfolio turnover, not traded value), no
card until such an entry exists. Pure: the Glossary as the repository holds it."""
from __future__ import annotations

import pytest

from finlit.ask import cards as C


@pytest.mark.parametrize("q, term", [("What is beta in stocks?", "Beta"), ("What is beta in the stock market?", "Beta"),
                                     ("What is P/E in stocks?", None), ("What is NAV in mutual funds?", None),
                                     ("What is market cap in the share market?", None)])
def test_x_in_a_plain_context_is_xs_card(q, term):
    bare = C.define_term(q.replace(q[q.lower().rindex(" in "):], "?"))
    got = C.define_term(q)
    assert got is not None and got.get("term") == (term or bare.get("term"))


@pytest.mark.parametrize("q", ["What is turnover in a mutual fund?", "What is turnover in a portfolio?", "What is the expense in a mutual fund?"])
def test_x_that_means_another_thing_in_a_fund_gives_no_card(q):
    assert C.define_term(q) is None


@pytest.mark.parametrize("q", ["What is inflation in India?", "What is the market cap of Reliance?", "What is the price of gold in Delhi?",
                               "What is the P/E of the market?"])
def test_a_figure_asked_of_a_place_a_company_or_the_market_is_never_a_definition(q):
    assert C.define_term(q) is None          # India's inflation, Reliance's market cap, the market's P/E are figures, not the terms
