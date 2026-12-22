"""Page-company cards (B3, 22 Dec 2026; OWN-AI's handover from B3's launch run: the bank's company questions that name no company, asked on a
company's page, fell to the data answer although FinLit holds the figures). With the page's company (card_for's page_symbol) and a question that
names no other company: dividends (COM-38), the 52-week range (COM-43, beta not held), insider trades (COM-32) and what foreign and domestic
institutions hold (COM-31). Every line with its source and date; never advice; None for anything FinLit does not hold."""
from __future__ import annotations

import pytest

from finlit.ask import cards, pagecards as PG
from test_ask import FakeGateway


@pytest.mark.parametrize("q, kind", [("What is the dividend yield and payout history?", "dividends"),
                                     ("How volatile is the stock (beta, 52-week range) compared with the market?", "range52"),
                                     ("Have insiders bought or sold shares recently?", "insiders"),
                                     ("Have FIIs or mutual funds been buying or selling this stock?", "holders"),
                                     ("What is its 52-week high and low?", "range52"), ("How much dividend does it pay?", "dividends")])
def test_page_questions_are_read(q, kind):
    assert PG.asks_page(q) == kind


@pytest.mark.parametrize("q", ["Which mutual funds hold the most of this stock?",                  # a fund-level list: not held
                               "When are the next results, and what is the record date for the dividend?",   # next results: not held here
                               "What is the Nifty's dividend yield?", "Should I buy it for the dividend?", "Will insiders sell?",
                               "What is the promoter holding, and how much of it is pledged?",        # the holding card's (#2113)
                               # the bank's other questions with these words, asked on a company's page, are not about the page's company
                               "How much did foreign investors (FIIs) buy or sell this month?", "Who is buying when FIIs sell: domestic funds or retail?",
                               "Which stocks hit a 52-week high with above- average volume?",
                               "What is a mutual fund, and how is it different from buying stocks directly?",
                               "What did mutual funds buy and sell most last month?",
                               "How are REIT distributions taxed (interest, dividend, repayment of capital)?",
                               "How are dividends, interest and F&O profits taxed?", "What are the insider trading rules, including the trading window?"])
def test_what_is_not_held_or_not_these_cards_is_none(q):
    assert PG.asks_page(q) is None


RATIOS = {"latest": {"dividend_yield": {"value": 0.51, "unit": "%", "period": "TTM", "label": "Dividend yield"},
                     "dividend_payout": {"value": 18.52, "unit": "%", "period": "FY26", "label": "Dividend payout"}},
          "history": {"periods": ["FY23", "FY24", "FY25", "FY26"], "rows": {"dividend_payout": [12.24, 14.48, 19.19, 16.98]}},
          "meta": {"generatedAt": "2026-12-17T05:21:44+00:00"}}
EVENTS = {"dividendsByFY": {"periods": ["FY24", "FY25", "FY26"], "dps": [5.0, 5.5, 6.0], "basis": "Declared for each financial year, adjusted for later splits and bonuses"},
          "dividendYieldTtm": 0.51, "meta": {"generatedAt": "2026-12-17T05:21:44+00:00"}}
STOCK = {"profile": {"name": "Reliance Industries Ltd"}, "quote": {"price": 1431.3, "high52": 1608.8, "low52": 1114.85, "asOf": "2026-12-18T10:08:33+05:30"}}


def gw_for(**extra):
    return FakeGateway({"/api/stocks/search-index": {"rows": [["RELIANCE", "Reliance Industries Ltd"], ["TCS", "Tata Consultancy Services Ltd"]]},
                        "/api/stocks/RELIANCE": STOCK, "/api/stocks/RELIANCE/ratios": RATIOS, "/api/stocks/RELIANCE/events": EVENTS, **extra})


async def test_dividends_yield_payout_by_year_and_per_share_each_with_its_source():
    c = await PG.page_card(gw_for(), "What is the dividend yield and payout history?", "RELIANCE")
    lines = c["text"].splitlines()
    assert lines[0] == "Reliance Industries Ltd (RELIANCE), the company of this page: dividends, from its FinLit company report:"
    assert lines[1] == "- Dividend yield: 0.51% (TTM) [FinLit company report, ratios · updated 17 Dec 2026]"
    assert lines[2] == "- Dividend payout: 18.52% (FY26); earlier years FY23 12.24%, FY24 14.48%, FY25 19.19% [FinLit company report, ratios · updated 17 Dec 2026]"
    assert lines[3] == ("- Dividend per share by financial year: FY24 ₹5, FY25 ₹5.5, FY26 ₹6 (declared for each financial year, adjusted for later "
                        "splits and bonuses) [FinLit company report, dividends · updated 17 Dec 2026]")
    assert c["kind"] == "page" and c["subject"] == {"kind": "company", "id": "RELIANCE"} and c["shared"] is False


async def test_the_52_week_range_says_plainly_that_beta_is_not_held():
    c = await PG.page_card(gw_for(), "How volatile is the stock (beta, 52-week range) compared with the market?", "RELIANCE")
    lines = c["text"].splitlines()
    assert lines[1] == "- 52-week range: ₹1,114.85 to ₹1,608.80; price ₹1,431.30 [FinLit quote · 18 Dec 2026, 10:08 am IST]"
    assert lines[2] == "- Beta, and the stock's moves against the market: not held by FinLit, so not shown [FinLit company report]"


INSIDER = {"symbol": "RELIANCE", "total": 2, "since": "2024-01-02", "note": "x", "rows": [
    {"person": "A Person", "category": "Promoter Group", "direction": "Buy", "shares": 120000, "valueRs": 171756000.0, "beforePct": 0.5, "afterPct": 0.52,
     "mode": "Market Purchase", "formName": "Form C (insider trading)", "filed": "2026-11-20", "tradeTo": "2026-11-18"},
    {"person": "B Person", "category": "Director", "direction": "Sell", "shares": 5000, "valueRs": None, "beforePct": None, "afterPct": None,
     "mode": "Market Sale", "formName": "Form C (insider trading)", "filed": "2026-10-02", "tradeTo": "2026-09-30"}]}


async def test_insider_trades_newest_first_with_the_form_and_filing_date():
    c = await PG.page_card(gw_for(**{"/api/insider/RELIANCE": INSIDER}), "Have insiders bought or sold shares recently?", "RELIANCE")
    lines = c["text"].splitlines()
    assert lines[1] == ("- 18 Nov 2026: A Person (Promoter Group) bought 1,20,000 shares, ₹17 Cr, Market Purchase; holding 0.5% to 0.52% "
                        "[Form C (insider trading), filed 20 Nov 2026]")
    assert lines[2] == "- 30 Sep 2026: B Person (Director) sold 5,000 shares, Market Sale [Form C (insider trading), filed 2 Oct 2026]"
    none = await PG.page_card(gw_for(**{"/api/insider/RELIANCE": {**INSIDER, "rows": [], "total": 0}}), "Have insiders bought or sold shares recently?", "RELIANCE")
    assert none is None                                                                           # nothing filed in FinLit's records: the written answer


OWN = {"periods": ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026"], "asOf": "Jun 2026",
       "series": {"fii": [19.21, 18.65, 18.67, 17.2], "dii": [19.8, 20.1, 20.6, 21.19]},
       "latest": [{"key": "fii", "label": "Foreign institutions (FII)", "value": 17.2, "change1yPts": -2.01},
                  {"key": "dii", "label": "Domestic institutions (DII)", "value": 21.19, "change1yPts": 1.39}]}


async def test_fii_and_dii_holdings_with_the_quarter_and_year_changes_mutual_funds_named_inside_dii():
    c = await PG.page_card(gw_for(**{"/api/stocks/RELIANCE/ownership": OWN}), "Have FIIs or mutual funds been buying or selling this stock?", "RELIANCE")
    lines = c["text"].splitlines()
    assert lines[1] == "- Foreign institutions (FII): 17.2% of the shares (Jun 2026), down 1.47 points from Mar 2026 and down 2.01 points in a year [FinLit shareholding pattern · Jun 2026 filing]"
    assert lines[2] == "- Domestic institutions (DII): 21.19% of the shares (Jun 2026), up 0.59 points from Mar 2026 and up 1.39 points in a year [FinLit shareholding pattern · Jun 2026 filing]"
    assert lines[3] == "- Mutual funds are part of the domestic institutions; the shareholding pattern FinLit holds does not show them on their own [FinLit shareholding pattern]"


async def test_card_for_uses_the_page_company_only_when_the_question_names_none(monkeypatch):
    monkeypatch.setenv("ASK_CARDS", "on")
    from finlit.ask import companies
    companies._cache.update(at=0.0, names=[], symbols=set())

    class R:
        async def get(self, k):
            return None

        async def set(self, *a, **k):
            return True

    class Conn:
        async def fetchrow(self, *a):
            return None

        async def fetch(self, *a):
            return []

        async def fetchval(self, *a):
            return None

    class Pool:
        def acquire(self):
            return self

        async def __aenter__(self):
            return Conn()

        async def __aexit__(self, *a):
            return False

    class S:
        redis, pool = R(), Pool()

    gw = gw_for()
    c = await cards.card_for(S(), gw, "What is the dividend yield and payout history?", ["free"], page_symbol="RELIANCE")
    assert c["kind"] == "page" and c["subject"]["id"] == "RELIANCE"
    assert await cards.page_card(gw, "What is TCS's dividend yield?", "RELIANCE") is None          # another company named: never the page's
    other = await cards.card_for(S(), gw, "What is the dividend yield and payout history?", ["free"])   # no page company: never a page card
    assert other is None or other["kind"] != "page"
    companies._cache.update(at=0.0, names=[], symbols=set())


@pytest.mark.parametrize("q", ["What is Adani's dividend yield and payout history?", "Have insiders bought or sold Tata's shares recently?",
                               "What is HDFC’s dividend yield?"])
async def test_a_company_the_index_does_not_resolve_is_never_answered_for_the_page_company(q):
    # B3's check layer (22 Dec): "Adani's" names a company FinLit's index does not resolve on its own; the page's company must not answer it
    assert PG.asks_page(q) is not None
    assert await PG.page_card(gw_for(), q, "RELIANCE") is None


async def test_the_page_company_own_words_still_get_the_card():
    for q in ("What is the company's dividend yield and payout history?", "What is the bank's dividend yield?", "What is its dividend yield?"):
        assert await PG.page_card(gw_for(), q, "RELIANCE") is not None, q


def test_plural_possessives_of_holders_are_not_another_company():
    assert not PG.OTHER_NAME.search("What is the FIIs' stake in this stock?") and not PG.OTHER_NAME.search("Have DIIs’ holdings risen in this stock?")
