"""M9 Q11 (the owner's 25 Dec member run; the coordinator's train-36 queue, item 5): "ITC ka dividend history kya hai aur kya yeh achha dividend
stock hai?" No card answered it; the data rung gave ITC's price card. The run's FIX: a five-year dividend table with the payout share, what
supports it and what could cut it, and the not-advice line.

The card (ask/dividendcard.py), from FinLit's company report: each year's dividends paid (the cash-flow statement), net profit, the share of that
year's profit paid out (cash paid in the year against the year's profit: said as that), and operating cash flow beside the dividends; then the
latest declared payout ratio and the dividend yield from the ratios. A question that asks a view ("achha", "good", "safe") gets one line: FinLit
describes the record and does not judge it. Never a forecast. Made-up figures."""
from __future__ import annotations

import pytest

from finlit.ask import companies as C, dividendcard as D
from test_ask import FakeGateway

Q11 = "ITC ka dividend history kya hai aur kya yeh achha dividend stock hai?"
WORDINGS = [Q11, "What is ITC's dividend history?", "Show me ITC's dividends over the last five years",
            "How much has ITC paid in dividends each year?", "ITC dividend track record and payout ratio", "Is ITC a good dividend stock?"]
FIN = {"meta": {"symbol": "ITC", "statement": "consolidated"},
       "yearly": {"pl": {"periods": ["FY21", "FY22", "FY23", "FY24", "FY25", "FY26"], "rows": {"net_profit": [13000.0, 15000.0, 19000.0, 20500.0, 20000.0, 21000.0]}},
                  "cf": {"periods": ["FY22", "FY23", "FY24", "FY25", "FY26"], "rows": {"dividends_paid": [-13000.0, -14500.0, -19500.0, -17000.0, -17900.0],
                                                                                         "operating": [16000.0, 18800.0, 19000.0, 17200.0, 18500.0]}}}}
RAT = {"latest": {"dividend_payout": {"value": 85.2, "unit": "%", "period": "FY26", "label": "Dividend payout"},
                  "dividend_yield": {"value": 3.4, "unit": "%", "period": "TTM", "label": "Dividend yield"}},
       "meta": {"generatedAt": "2026-12-24T05:21:44+00:00"}}


def _gw(fin=FIN):
    return FakeGateway({"/api/stocks/search-index": {"rows": [["ITC", "ITC Ltd"], ["TCS", "Tata Consultancy Services Ltd"]]},
                        "/api/stocks/ITC": {"profile": {"name": "ITC Ltd"}}, "/api/stocks/ITC/financials": fin, "/api/stocks/ITC/ratios": RAT})


@pytest.fixture(autouse=True)
def _fresh():
    C._cache.update(at=0.0, names=[], symbols=set())
    yield
    C._cache.update(at=0.0, names=[], symbols=set())


@pytest.mark.parametrize("q", WORDINGS)
def test_the_owners_wording_and_five_others_are_read(q):
    assert D.asks_dividends(q)


@pytest.mark.parametrize("q", ["When is ITC's next dividend?", "Which stocks pay the highest dividends?", "What is a dividend?",
                               "What is dividend yield?", "Will ITC raise its dividend next year?"])
def test_dates_lists_definitions_and_forecasts_are_not_this_card(q):
    assert not D.asks_dividends(q)


@pytest.mark.parametrize("q", WORDINGS)
async def test_the_five_years_with_the_share_paid_out_and_cash_beside_it(q):
    c = await D.dividend_card(_gw(), q)
    lines = c["text"].splitlines()
    assert lines[0] == "ITC Ltd (ITC): dividends paid in each of the last 5 financial years, from its FinLit company report (consolidated):"
    assert lines[1] == "| Year | Dividends paid | Net profit | Share of the year's profit paid out | Operating cash flow |"
    assert lines[3] == "| FY22 | ₹13,000 Cr | ₹15,000 Cr | 86.7% | ₹16,000 Cr |"
    assert lines[7] == "| FY26 | ₹17,900 Cr | ₹21,000 Cr | 85.2% | ₹18,500 Cr |"
    assert lines[8].startswith("Source: FinLit company report, cash flow and profit and loss · consolidated")
    assert any(l.startswith("- How the share is worked out: dividends paid in the year (cash) divided by that year's net profit") for l in lines)
    assert any(l.startswith("- Latest declared payout ratio: 85.20% (FY26); dividend yield: 3.40% (TTM)") for l in lines)
    assert any(l.startswith("- Paid out of operating cash flow: dividends were above operating cash flow in 1 of the 5 years (FY24)") for l in lines)
    view = [l for l in lines if l.startswith("- Whether it is a good dividend stock")]
    assert bool(view) == (q in (Q11, "Is ITC a good dividend stock?"))
    low = c["text"].lower()
    assert "will " not in low and "should" not in low and "safe" not in low
    assert c["kind"] == "dividends" and c["subject"] == {"kind": "company", "id": "ITC"}


async def test_fewer_years_held_are_said_and_none_held_is_no_card():
    short = {**FIN, "yearly": {**FIN["yearly"], "cf": {"periods": ["FY25", "FY26"], "rows": {"dividends_paid": [-17000.0, -17900.0]}}}}
    c = await D.dividend_card(_gw(short), "What is ITC's dividend history?")
    assert c["text"].splitlines()[0].startswith("ITC Ltd (ITC): dividends paid in each of the last 2 financial years")
    assert "Operating cash flow" not in c["text"].splitlines()[1]
    none = {**FIN, "yearly": {**FIN["yearly"], "cf": {"periods": ["FY26"], "rows": {"dividends_paid": [None]}}}}
    assert await D.dividend_card(_gw(none), "What is ITC's dividend history?") is None


class _Redis:
    async def get(self, k):
        return None

    async def set(self, *a, **k):
        return True


class _Store:
    redis, pool = _Redis(), None


@pytest.mark.parametrize("explain", ["off", "on"])
@pytest.mark.parametrize("q", WORDINGS)
async def test_the_card_chain_answers_each_wording_with_it(monkeypatch, q, explain):
    from finlit.ask import cards
    monkeypatch.setenv("ASK_CARDS", "on")
    monkeypatch.setenv("ASK_EXPLAIN", explain)
    got = await cards.card_for(_Store(), _gw(), q, ["free"])
    assert got is not None and got["kind"] == "dividends", q


def test_a_negative_operating_cash_flow_shows_its_sign_and_is_said():
    fin = {**FIN, "yearly": {**FIN["yearly"], "cf": {"periods": ["FY25", "FY26"], "rows": {"dividends_paid": [-355.0, -976.0], "operating": [-724.0, 5590.0]}}}}
    lines = D.dividend_lines("Titan Company Ltd", "TITAN", fin, RAT, False)
    assert "| FY25 | ₹355 Cr | ₹20,000 Cr | 1.8% | -₹724 Cr |" in lines
    assert any(l.startswith("- Paid out of operating cash flow: dividends were above operating cash flow in 1 of the 2 years (FY25); operating "
                            "cash flow was negative in FY25") for l in lines)
