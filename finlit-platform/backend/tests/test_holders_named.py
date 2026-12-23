"""The holders card for a NAMED company asked with no page (B3, 23 Dec 2026, the coordinator after closing #2113): "Have FIIs been buying HDFC
Bank?" gets the same lines the page's holders card gives (pagecards.holder_lines): foreign and domestic institutions' share of the company from
its shareholding pattern, the change from the quarter before and over a year, with the quarter and the filing as the source; mutual funds said to
be inside the domestic institutions. Never a judgement; one company only; the page's own case is unchanged (tests/test_page_cards.py)."""
from __future__ import annotations

import pytest

from finlit.ask import cards, companies, pagecards as PG
from test_page_cards import OWN, STOCK, gw_for


@pytest.mark.parametrize("q", ["Have FIIs been buying Reliance Industries?", "Have mutual funds been selling Reliance shares?",
                               "What is the FII holding in Reliance?", "How much do FIIs own of Reliance?", "Has DII stake in TCS increased?"])
def test_a_named_companys_institutional_holding_is_asked(q):
    assert PG.asks_holders(q)


@pytest.mark.parametrize("q", ["Which mutual funds hold the most of Reliance?", "Should I buy Reliance because FIIs are buying?",
                               "How much did FIIs buy or sell this month?", "What is the promoter holding of Reliance, and how much is pledged?",
                               "Why are FIIs selling Reliance?", "Will FIIs buy TCS?", "Have FIIs been buying Nifty stocks?",
                               "What is my FII holding?", "What did mutual funds buy and sell most last month?"])
def test_anything_else_is_not_the_holders_card(q):
    assert not PG.asks_holders(q)


@pytest.fixture
def cards_on(monkeypatch):
    monkeypatch.setenv("ASK_CARDS", "on")
    companies._cache.update(at=0.0, names=[], symbols=set())
    yield
    companies._cache.update(at=0.0, names=[], symbols=set())


async def test_the_named_company_gets_its_holders_lines_with_no_page(cards_on):
    gw = gw_for(**{"/api/stocks/RELIANCE/ownership": OWN})
    c = await cards.holders_card(gw, "Have FIIs or mutual funds been buying Reliance Industries?")
    lines = c["text"].splitlines()
    assert lines[0] == "Reliance Industries Ltd (RELIANCE): what institutions hold, from its shareholding pattern:"
    assert lines[1] == ("- Foreign institutions (FII): 17.2% of the shares (Jun 2026), down 1.47 points from Mar 2026 and down 2.01 points in a year "
                        "[FinLit shareholding pattern · Jun 2026 filing]")
    assert lines[3].startswith("- Mutual funds are part of the domestic institutions")
    assert c["kind"] == "holders" and c["subject"] == {"kind": "company", "id": "RELIANCE"} and c["shared"] is False
    assert c["pages"] == [{"to": "/stocks/RELIANCE", "label": "RELIANCE company report"}]
    assert "buy" not in c["text"].lower().replace("buying", "")                       # no judgement words of its own


async def test_two_companies_or_none_or_no_pattern_gives_no_card(cards_on):
    gw = gw_for(**{"/api/stocks/RELIANCE/ownership": OWN})
    assert await cards.holders_card(gw, "Have FIIs been buying Reliance and TCS?") is None
    assert await cards.holders_card(gw, "Have FIIs been buying this stock?") is None              # the page's card, not this one
    assert await cards.holders_card(gw_for(), "Have FIIs been buying Reliance Industries?") is None    # the pattern not read


class _Redis:
    async def get(self, k):
        return None

    async def set(self, *a, **k):
        return True


class _Store:
    redis = _Redis()


async def test_card_for_gives_it_with_no_page_and_on_another_companys_page(cards_on):
    gw = gw_for(**{"/api/stocks/RELIANCE/ownership": OWN, "/api/stocks/TCS": STOCK})
    c = await cards.card_for(_Store(), gw, "Have FIIs been buying Reliance Industries?", ["gold"])
    assert c["kind"] == "holders" and c["subject"]["id"] == "RELIANCE"
    c2 = await cards.card_for(_Store(), gw, "Have FIIs been buying Reliance Industries?", ["gold"], page_symbol="TCS")
    assert c2["kind"] == "holders" and c2["subject"]["id"] == "RELIANCE"                       # the company named, never the page's
