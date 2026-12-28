"""An exchange named as the exchange is no company of the question (CMD-21: "commodity futures on MCX"), 28 Dec 2026. The rule itself is
ladder.exchange_as_exchange; here only that the company finder asks it, and what happens while ladder.py has none."""
import re

import pytest

from finlit.ask import companies as C
from finlit.ask import ladder

NAMES = [("multi commodity exchange of india", "MCX", False), ("tata consultancy services", "TCS", False), ("reliance industries", "RELIANCE", False), ("itc", "ITC", False)]
SYMBOLS = {"MCX", "TCS", "RELIANCE", "ITC", "BSE"}
Q = "How do commodity futures on MCX work, and what are the margins?"


@pytest.fixture
def listed(monkeypatch):
    async def load(gw):
        return NAMES, SYMBOLS

    async def settle(gw, q):
        return None
    monkeypatch.setattr(C, "load", load)
    monkeypatch.setattr(C.fundnames, "settle", settle)


@pytest.fixture
def rule(monkeypatch):
    if not hasattr(ladder, "exchange_as_exchange"):        # a stand-in for the test only, until the rule is in ladder.py
        monkeypatch.setattr(ladder, "exchange_as_exchange", lambda text, s: s in ("MCX", "BSE", "NSE") and not re.search(rf"\b{s}(?:'s)? (?:share|stock|results)", text), raising=False)


async def test_the_exchange_is_no_company_of_the_question(listed, rule):
    assert await C.named_in(None, Q) == []


@pytest.mark.parametrize("q,want", [("What is the MCX share price?", ["MCX"]), ("How were MCX's results?", ["MCX"]), ("What does ITC do?", ["ITC"])])
async def test_the_company_stays_where_it_is_meant(listed, rule, q, want):
    assert await C.named_in(None, q) == want


async def test_the_companies_beside_an_exchange_are_all_found(listed, rule):
    assert set(await C.named_in(None, "Do ITC and Reliance Industries hedge on MCX?", limit=2)) == {"ITC", "RELIANCE"}
    assert await C.named_in(None, "Do ITC and Reliance Industries hedge on MCX?", limit=2, skip="ITC") == ["RELIANCE"]


async def test_without_the_rule_nothing_changes(listed, monkeypatch):
    monkeypatch.delattr(ladder, "exchange_as_exchange", raising=False)
    assert await C.named_in(None, Q) == ["MCX"]
