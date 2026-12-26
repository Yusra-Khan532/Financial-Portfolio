"""M9 Q11 (the owner's 25 Dec member run; the coordinator's train-36 queue, item 5): "ITC ka dividend history kya hai aur kya yeh achha dividend
stock hai?" No card answered it; the data rung gave ITC's price card. The run's FIX: a five-year dividend table with the payout share, what
supports it and what could cut it, and the not-advice line.

The card (ask/dividendcard.py), as the coordinator's review of #2696 set it: line 1 is the answer (the dividend per share for the latest complete
year against the first year in the row, and in how many years there was one); a view asked ("achha", "good") is answered next, near the top;
then one row for every financial year in the span, a year with no dividend shown "none" and never dropped, the year still running marked "so far":
dividend per share (declared, adjusted), payout (the dividend declared per share ÷ that year's EPS), cash paid and operating cash flow; then
what it means, with the Glossary's own words. A company with no dividend in any year gets that said in line 1. Never a forecast. Made-up figures."""
from __future__ import annotations

import pytest

from finlit.ask import companies as C, dividendcard as D
from test_ask import FakeGateway

Q11 = "ITC ka dividend history kya hai aur kya yeh achha dividend stock hai?"
WORDINGS = [Q11, "What is ITC's dividend history?", "Show me ITC's dividends over the last five years",
            "How much has ITC paid in dividends each year?", "ITC dividend track record and payout ratio", "Is ITC a good dividend stock?"]
FIN = {"meta": {"symbol": "ITC", "statement": "consolidated"},
       "yearly": {"pl": {"periods": ["FY21", "FY22", "FY23", "FY24", "FY25", "FY26"], "rows": {"net_profit": [13000.0, 15000.0, 19000.0, 20500.0, 20000.0, 21000.0],
                                                                                         "eps": [10.6, 12.2, 15.4, 16.4, 16.0, 16.8]}},
                  "cf": {"periods": ["FY22", "FY23", "FY24", "FY25", "FY26"], "rows": {"dividends_paid": [-13000.0, -14500.0, -19500.0, -17000.0, -17900.0],
                                                                                         "operating": [16000.0, 18800.0, 19000.0, 17200.0, 18500.0]}}}}
RAT = {"latest": {"dividend_payout": {"value": 85.2, "unit": "%", "period": "FY26", "label": "Dividend payout"},
                  "dividend_yield": {"value": 3.4, "unit": "%", "period": "TTM", "label": "Dividend yield"}},
       "meta": {"generatedAt": "2026-12-24T05:21:44+00:00"}}
# Declared per share: FY23 had none (the record skips the year), FY27 is still running.
EV = {"dividendsByFY": {"periods": ["FY21", "FY22", "FY24", "FY25", "FY26", "FY27"], "dps": [10.75, 11.5, 15.5, 13.75, 14.35, 6.5], "partial": ["FY27"],
                        "endedFY": "FY26", "basis": "Declared for each financial year, adjusted for later splits and bonuses"}}


def _gw(fin=FIN, ev=EV):
    routes = {"/api/stocks/search-index": {"rows": [["ITC", "ITC Ltd"], ["TCS", "Tata Consultancy Services Ltd"]]},
              "/api/stocks/ITC": {"profile": {"name": "ITC Ltd"}}, "/api/stocks/ITC/financials": fin, "/api/stocks/ITC/ratios": RAT}
    if ev is not None:
        routes["/api/stocks/ITC/events"] = ev
    return FakeGateway(routes)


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
async def test_the_answer_first_then_every_year_per_share_with_none_and_so_far(q):
    c = await D.dividend_card(_gw(), q)
    lines = c["text"].splitlines()
    assert lines[0] == ("ITC Ltd (ITC) declared ₹14.35 a share for FY26, against ₹10.75 for FY21; it declared one in 5 of the 6 financial years held "
                        "(none for FY23); ₹6.50 so far for FY27. [FinLit company report, dividends]")
    view = q in (Q11, "Is ITC a good dividend stock?")
    assert lines[1].startswith("- Whether it is a good dividend stock is a judgement FinLit does not make") == view   # near the top, not last
    t = lines[1 + view:]
    assert t[0] == "| Year | Dividend per share | Payout (declared ÷ EPS) | Dividends paid in the year (cash) | Operating cash flow |"
    assert t[2] == "| FY21 | ₹10.75 | 101.4% | not held | not held |"
    assert t[3] == "| FY22 | ₹11.50 | 94.3% | ₹13,000 Cr | ₹16,000 Cr |"
    assert t[4] == "| FY23 | none | none | ₹14,500 Cr | ₹18,800 Cr |"        # a year with no dividend is shown, never dropped
    assert t[7] == "| FY26 | ₹14.35 | 85.4% | ₹17,900 Cr | ₹18,500 Cr |"
    assert t[8] == "| FY27 (so far) | ₹6.50 so far | year not over | not held | not held |"
    assert t[9].startswith("Source: FinLit company report, dividends, cash flow and profit and loss · consolidated, FY21 to FY27")
    assert any("The payout is the dividend declared per share for the year ÷ that year's EPS." in l for l in lines)
    assert not any("company's own basis" in l for l in lines)                     # the false line is gone
    assert "What it means:" in lines
    assert any(l.startswith("- Payout: The share of profit paid out as dividends. [FinLit Glossary: Dividend payout ratio] The latest is 85.20% (FY26), "
                            "the dividend declared per share for the year ÷ that year's EPS.") for l in lines)
    assert any(l.startswith("- Cash cover: the cash paid in dividends was above operating cash flow in 1 of the 5 years held (FY24).") for l in lines)
    assert any("[FinLit Glossary: Payout sustainability]" in l for l in lines)
    assert any(l.startswith("- Dividend yield: 3.40% (TTM)") for l in lines)
    low = c["text"].lower()
    assert "will " not in low and "should" not in low and "safe" not in low
    assert c["kind"] == "dividends" and c["subject"] == {"kind": "company", "id": "ITC"}


async def test_no_dividend_in_any_year_is_said_in_line_one_not_left_without_a_card():
    nocash = {**FIN, "yearly": {**FIN["yearly"], "cf": {"periods": ["FY22", "FY23", "FY24", "FY25", "FY26"],
                                                       "rows": {"dividends_paid": [0.0] * 5, "operating": [16000.0, 18800.0, 19000.0, 17200.0, 18500.0]}}}}
    c = await D.dividend_card(_gw(nocash, ev={"dividendsByFY": {"periods": [], "dps": [], "partial": [], "endedFY": "FY26"}}),
                              "What is ITC's dividend history?")
    lines = c["text"].splitlines()
    assert lines[0] == ("ITC Ltd (ITC) declared no dividend in any of the 6 financial years in FinLit's record, FY21 to FY26. "
                        "[FinLit company report, dividends]")
    assert sum(1 for l in lines if l.startswith("| FY")) == 6 and all("| none | none |" in l for l in lines if l.startswith("| FY"))


async def test_cash_paid_but_nothing_declared_is_never_no_dividend():
    c = await D.dividend_card(_gw(ev={"dividendsByFY": {"periods": [], "dps": [], "partial": [], "endedFY": "FY26"}}), "What is ITC's dividend history?")
    first = c["text"].splitlines()[0]
    assert "declared no dividend in any" not in first
    assert first == ("ITC Ltd (ITC): no declared dividend per share is in FinLit's record for FY21 to FY26; FY22, FY23, FY24, FY25, FY26 are not "
                     "held (dividends were paid in cash, but no declared dividend is in FinLit's record). [FinLit company report, dividends and cash flow]")


async def test_years_before_the_first_trading_day_held_are_not_held_not_none():
    ev = {"dividendsByFY": {"periods": ["FY24", "FY25", "FY26"], "dps": [2.0, 2.5, 3.0], "partial": [], "endedFY": "FY26"}}
    gw = _gw(ev=ev)
    gw.answers["/api/stocks/ITC"] = {"profile": {"name": "ITC Ltd"}, "returns": [{"period": "Since listing", "from": "2023-09-15", "price": 40.0}]}
    lines = (await D.dividend_card(gw, "What is ITC's dividend history?"))["text"].splitlines()
    assert lines[0] == ("ITC Ltd (ITC) declared ₹3.00 a share for FY26, against ₹2.00 for FY24; it declared one in each of the 3 financial years "
                        "held; the years before its first trading day in FinLit's price history (15 September 2023) are not held. "
                        "[FinLit company report, dividends]")
    assert "listing" not in lines[0]                                   # the price history's first day is not called the listing
    assert any(l.startswith("| FY22 | not held | not held | ₹13,000 Cr |") for l in lines)
    assert any(l.startswith("| FY23 | not held | not held |") for l in lines)
    assert any('a year before that first trading day, or one with cash dividends paid but no declared dividend in the record, shows "not held"'
               in l for l in lines)


async def test_cash_paid_with_no_declared_dividend_that_year_or_the_one_before_is_not_held():
    ev = {"dividendsByFY": {"periods": ["FY24", "FY25", "FY26"], "dps": [2.0, 2.5, 3.0], "partial": [], "endedFY": "FY26"}}
    lines = (await D.dividend_card(_gw(ev=ev), "What is ITC's dividend history?"))["text"].splitlines()
    assert lines[0] == ("ITC Ltd (ITC) declared ₹3.00 a share for FY26, against none for FY21; it declared one in 3 of the 4 financial years held "
                        "(none for FY21); FY22, FY23 are not held (dividends were paid in cash, but no declared dividend is in FinLit's record). "
                        "[FinLit company report, dividends]")
    assert any(l.startswith("| FY21 | none | none |") for l in lines) and any(l.startswith("| FY22 | not held | not held |") for l in lines)


async def test_the_latest_year_with_none_says_so_against_the_first():
    ev = {"dividendsByFY": {"periods": ["FY21", "FY22", "FY23", "FY24"], "dps": [2.0, 2.5, 3.0, 3.0], "partial": [], "endedFY": "FY26"}}
    fin = {**FIN, "yearly": {**FIN["yearly"], "cf": {"periods": ["FY22", "FY23", "FY24", "FY25", "FY26"],          # no cash paid once none declared
                                                   "rows": {"dividends_paid": [-13000.0, -14500.0, -19500.0, -17000.0, 0.0]}}}}
    c = await D.dividend_card(_gw(fin, ev=ev), "What is ITC's dividend history?")
    assert c["text"].splitlines()[0] == ("ITC Ltd (ITC) declared no dividend for FY26, against ₹2.00 for FY21; it declared one in 4 of the 6 "
                                         "financial years held (none for FY25, FY26). [FinLit company report, dividends]")


async def test_dividends_not_read_keep_the_cash_record_and_say_per_share_is_not_held():
    c = await D.dividend_card(_gw(ev=None), "What is ITC's dividend history?")
    lines = c["text"].splitlines()
    assert lines[0] == ("ITC Ltd (ITC) paid dividends in cash in 5 of the 6 financial years held, FY21 to FY26; the dividend per share is not held. "
                        "[FinLit company report, cash flow]")
    assert "| FY22 | not held | not held | ₹13,000 Cr | ₹16,000 Cr |" in lines


async def test_nothing_held_at_all_is_no_card():
    empty = {"meta": {}, "yearly": {"pl": {}, "cf": {}}}
    assert await D.dividend_card(_gw(empty, ev=None), "What is ITC's dividend history?") is None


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
    lines = D.dividend_lines("Titan Company Ltd", "TITAN", fin, RAT, EV, False)
    assert "| FY25 | ₹13.75 | 85.9% | ₹355 Cr | −₹724 Cr |" in lines          # the minus sign the other cards print
    assert any(l.startswith("- Cash cover: the cash paid in dividends was above operating cash flow in 1 of the 2 years held (FY25); operating "
                            "cash flow was negative in FY25") for l in lines)


def test_a_loss_year_payout_reads_not_meaningful():
    fin = {**FIN, "yearly": {**FIN["yearly"], "pl": {"periods": ["FY25", "FY26"], "rows": {"net_profit": [-500.0, 21000.0], "eps": [-4.1, 16.8]}}}}
    lines = D.dividend_lines("ITC Ltd", "ITC", fin, RAT, EV, False)
    assert any(l.startswith("| FY25 | ₹13.75 | not meaningful (a loss) |") for l in lines)


async def test_a_bank_gets_no_operating_cash_flow_or_cash_cover_and_one_line_why():
    gw = _gw()
    gw.answers["/api/taxonomy/company/ITC"] = {"industry": "Banks", "basic_industry": "Private Sector Bank"}
    lines = (await D.dividend_card(gw, "What is ITC's dividend history?"))["text"].splitlines()
    assert "Operating cash flow" not in next(l for l in lines if l.startswith("| Year"))
    assert not any(l.startswith("- Cash cover: the cash paid") for l in lines)
    assert any(l.startswith("- Cash cover: not shown for a bank: its operating cash flow moves with its lending and deposits") for l in lines)
    assert any(l.startswith("| FY26 | ₹14.35 | 85.4% | ₹17,900 Cr |") and l.count("|") == 5 for l in lines)


# The whole-phrase probe (26 Dec 2026): a fund, the member's own money, another country are not this card; another measure is said, never
# dropped silently; "my ITC shares" keeps the card (the company's record is the same for everyone).
@pytest.mark.parametrize("q", ["What is the dividend history of an ITC mutual fund?", "How much dividend did I get from ITC last year?",
                               "What is the dividend history of Apple in the US?", "What is the dividend history of the Nifty 50 ETF?"])
def test_a_fund_my_money_and_another_country_are_not_this_card(q):
    assert not D.asks_dividends(q)


async def test_my_shares_keep_the_card_and_another_measure_is_said():
    assert (await D.dividend_card(_gw(), "What is the dividend history of my ITC shares?"))["kind"] == "dividends"
    lines = (await D.dividend_card(_gw(), "What is ITC's dividend payout history versus its debt?"))["text"].splitlines()
    assert lines[1] == ("- This card answers the dividend record only; the debt part of the question is not answered here. "
                        "[FinLit company report]")


# The coordinator's second read (26 Dec 2026): a buy, best, worth or hold ask is advice, answered by the no-advice reply (advice_intent now reads
# "a good dividend stock to buy"); "good / achha dividend stock?" alone keeps the card and its no-judgement line (the owner's own Q11).
@pytest.mark.parametrize("q", ["Is ITC a good dividend stock to buy?", "Which is the best dividend stock to buy?", "Is ITC worth buying for dividends?",
                               "Is ITC a good dividend stock to hold?"])
def test_a_buy_ask_is_the_no_advice_reply_not_this_card(q):
    from finlit.ask.advice import advice_intent
    assert not D.asks_dividends(q) and advice_intent(q)


def test_good_alone_keeps_the_card():
    assert D.asks_dividends(Q11) and D.asks_dividends("Is ITC a good dividend stock?")


# The coordinator's probe (26 Dec 2026): "how is it calculated" and the payout ratio alone are the Glossary's or the ratio answer's; a record ask
# that also names the payout ratio keeps the card (its Payout line), as the owner's wording list does
@pytest.mark.parametrize("q", ["How is ITC's dividend payout ratio calculated?", "What is ITC's dividend payout ratio?", "ITC payout ratio",
                               "How is ITC's dividend worked out?", "How are ITC's dividends per share calculated each year?",
                               "What is the formula for ITC's dividend payout?", "ITC ka dividend kaise nikalte hain?"])
def test_a_calculation_or_the_payout_ratio_alone_is_not_this_card(q):
    assert not D.asks_dividends(q)


@pytest.mark.parametrize("q", ["ITC dividend track record and payout ratio", "ITC's dividend history with its payout ratio",
                               "What has ITC paid in dividends each year?"])
def test_a_record_ask_with_the_payout_ratio_keeps_the_card(q):
    assert D.asks_dividends(q)
