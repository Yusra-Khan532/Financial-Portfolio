"""A company's debt, one measure against its peers, and its P/E against its own past (B3, 22 Dec 2026, items 5, 7 and 6 of B3's no-card list:
COM-15, COM-12, COM-21). Figures only, never a verdict ("can it service it" gets the coverage and what it measures; "expensive" is never said);
the years or periods held always said; the honest line for a bank or finance company."""
from __future__ import annotations

import pytest

from finlit.ask import cards, valuecards as V
from test_ask import FakeGateway


@pytest.mark.parametrize("q, kind", [("How much debt does Adani Enterprises have, and can it service it?", "debt"),
                                     ("How does ITC's operating margin compare with its peers?", "peers"),
                                     ("Is Nestle India expensive compared with its own 10-year average P/E?", "pe_history"),
                                     ("How much debt does it have?", "debt"), ("What is its net debt?", "debt"),
                                     ("How does its ROE stack up against peers?", "peers"), ("Show the company's P/E history", "pe_history")])
def test_the_asks_are_read(q, kind):
    assert V.asks_value(q) == kind


@pytest.mark.parametrize("q", ["Is Nestle undervalued vs its average P/E?", "What is the Nifty average P/E?", "Should I buy ITC given its debt?",
                               "Which peers have the lowest debt?", "How does ITC compare with its peers?",         # no one measure named
                               "Why does Adani Enterprises have so much debt?", "What is the sector's average P/E?"])
def test_views_markets_and_lists_are_not_these_cards(q):
    assert V.asks_value(q) is None


FIN = {"meta": {"statement": "consolidated"},
       "yearly": {"bs": {"periods": ["FY24", "FY25", "FY26"], "rows": {"borrowings": [30000.0, 35000.0, 41000.0], "cash": [4000.0, 5200.0, 6100.0]}}}}
RAT = {"latest": {"debt_to_equity": {"value": 0.85, "unit": "x", "period": "FY26"}, "interest_coverage": {"value": 3.4, "unit": "x", "period": "TTM"},
                  "pe": {"value": 70.0, "unit": "x", "period": "TTM"}},
       "valuationHistory": {"periods": ["FY17", "FY18", "FY19", "FY20", "FY21", "FY22", "FY23", "FY24", "FY25", "FY26"],
                            "rows": {"pe": [48.0, 52.0, None, 60.0, 72.0, 75.0, 68.0, 66.0, 64.0, 62.0]}},
       "meta": {"generatedAt": "2026-12-17T05:21:44+00:00"}}
B = "[FinLit company report, balance sheet · consolidated]"
R = "[FinLit company report, ratios · updated 17 Dec 2026]"
VH = "[FinLit company report, valuation history · updated 17 Dec 2026]"


def test_debt_as_figures_with_net_debt_worked_out_and_the_years_held():
    lines = V.debt_lines(FIN, RAT, service=True)
    assert lines == [f"- Borrowings: ₹41,000 Cr (FY26 balance sheet); ₹35,000 Cr a year earlier (FY25) {B}",
                     f"- Cash and bank balances: ₹6,100 Cr (FY26) {B}",
                     f"- Net debt ₹34,900 Cr = borrowings ₹41,000 Cr - cash and bank balances ₹6,100 Cr (FY26); investments are not taken off (the "
                     f"balance sheet gives them as one total, long-term and current together) {B}",
                     f"- Years held: borrowings for 3 financial years, FY24 to FY26 {B}",
                     f"- Debt to equity: 0.85× (FY26) {R}", f"- Interest coverage: 3.40× (TTM) {R}",
                     "- What interest coverage measures: Operating profit (EBIT) divided by interest expense: how many times over the company can pay its "
                     "interest. [FinLit Glossary: Interest coverage ratio]"]
    assert len(V.debt_lines(FIN, RAT, service=False)) == 6                          # servicing not asked: no definition line
    assert not any(w in " ".join(lines).lower() for w in ("comfortable", "can service", "risky", "safe", "high debt", "manageable"))
    cash_rich = {"yearly": {"bs": {"periods": ["FY26"], "rows": {"borrowings": [100.0], "cash": [900.0]}}}}
    assert V.debt_lines(cash_rich, {}, False)[2].startswith("- Net cash ₹800 Cr = borrowings ₹100 Cr - cash and bank balances ₹900 Cr")


def test_pe_now_by_year_the_average_and_the_distance_never_expensive():
    lines = V.pe_lines(RAT, 10)
    assert lines == [f"- P/E now: 70.00× (TTM) {R}",
                     f"- P/E by financial year: FY17 48.00×, FY18 52.00×, FY20 60.00×, FY21 72.00×, FY22 75.00×, FY23 68.00×, FY24 66.00×, FY25 64.00×, "
                     f"FY26 62.00× {VH}",
                     f"- Average of those 9 years (FY17 to FY26): 63.00×; the P/E now is 11.1% above it {VH}",
                     f"- 10 years were asked; FinLit's company report holds 9 for this company {VH}"]
    assert "expensive" not in " ".join(lines).lower() and "cheap" not in " ".join(lines).lower()
    assert V.pe_lines({"latest": {"pe": {"value": 20.0, "unit": "x", "period": "TTM"}}, "meta": {}}, None)[-1].startswith(
        "- P/E by financial year: FinLit's company report holds none for this company")


def _row(sym, name, shown, period="FY26"):
    return {"symbol": sym, "name": name, "figures": {"operating_margin": ("Operating margin", shown, period, "FinLit company report, ratios")}, "missing": []}


def test_the_peers_table_names_a_peer_without_the_figure_and_says_why_for_a_lender():
    rows = [_row("ITC", "ITC Ltd", "36.10%"), _row("HINDUNILVR", "Hindustan Unilever Ltd", "23.50%"),
            {"symbol": "NESTLEIND", "name": "Nestle India Ltd", "figures": {}, "missing": ["operating_margin"]},
            _row("BAJFINANCE", "Bajaj Finance Ltd", cards.LENDER_RATIO_WHY, "")]
    assert V.peers_table(rows, "operating_margin") == [
        "| Company | Operating margin | Period |", "|---|---|---|",
        "| ITC Ltd (ITC) | 36.10% | FY26 |", "| Hindustan Unilever Ltd (HINDUNILVR) | 23.50% | FY26 |",
        "| Bajaj Finance Ltd (BAJFINANCE) | not shown for a lender |  |",
        "Not shown for a lender (a bank or finance company): BAJFINANCE: borrowing is its raw material, so FinLit's company report leaves this ratio out.",
        "Not shown: NESTLEIND (FinLit's report has no figure for it).", "Source: FinLit company report, ratios"]


def _stock(name):
    return {"profile": {"name": name}, "quote": {"price": 100.0, "marketCapCr": 1000.0, "high52": 120.0, "low52": 80.0, "asOf": "2026-12-18T10:08:33+05:30"}}


def _ratios(v):
    return {"latest": {"operating_margin": {"value": v, "unit": "%", "period": "FY26", "label": "Operating margin"}}, "meta": {}, "history": {}}


def gw():
    rows = [["ADANIENT", "Adani Enterprises Ltd"], ["ITC", "ITC Ltd"], ["NESTLEIND", "Nestle India Ltd"], ["HINDUNILVR", "Hindustan Unilever Ltd"],
            ["HDFCBANK", "HDFC Bank Ltd"]]
    return FakeGateway({"/api/stocks/search-index": {"rows": rows},
                        "/api/stocks/ADANIENT": _stock("Adani Enterprises Ltd"), "/api/stocks/ADANIENT/financials": FIN, "/api/stocks/ADANIENT/ratios": RAT,
                        "/api/taxonomy/company/ADANIENT": {"industry": "Metals & Mining", "basic_industry": "Trading"},
                        "/api/stocks/NESTLEIND": _stock("Nestle India Ltd"), "/api/stocks/NESTLEIND/ratios": RAT,
                        "/api/stocks/ITC": _stock("ITC Ltd"), "/api/stocks/ITC/ratios": _ratios(36.1),
                        "/api/stocks/ITC/peers": {"symbols": ["ITC", "HINDUNILVR", "NESTLEIND"]},
                        "/api/stocks/HINDUNILVR": _stock("Hindustan Unilever Ltd"), "/api/stocks/HINDUNILVR/ratios": _ratios(23.5),
                        "/api/stocks/HDFCBANK": _stock("HDFC Bank Ltd"), "/api/taxonomy/company/HDFCBANK": {"industry": "Banks", "basic_industry": "Banks"},
                        "/api/taxonomy/company/ITC": {"industry": "FMCG", "basic_industry": "Diversified FMCG"},
                        "/api/taxonomy/company/HINDUNILVR": {"industry": "FMCG", "basic_industry": "Personal Care"},
                        "/api/taxonomy/company/NESTLEIND": {"industry": "FMCG", "basic_industry": "Packaged Foods"}})


@pytest.fixture(autouse=True)
def _fresh_names():
    from finlit.ask import companies
    companies._cache.update(at=0.0, names=[], symbols=set())


async def test_the_three_cards_end_to_end():
    d = await V.value_card(gw(), "How much debt does Adani Enterprises have, and can it service it?")
    assert d["text"].splitlines()[0] == "Adani Enterprises Ltd (ADANIENT): its debt, from its FinLit company report:" and "What interest coverage measures" in d["text"]
    p = await V.value_card(gw(), "Is Nestle India expensive compared with its own 10-year average P/E?")
    assert p["text"].splitlines()[0] == "Nestle India Ltd (NESTLEIND): its P/E now and in earlier years, from its FinLit company report:"
    c = await V.value_card(gw(), "How does ITC's operating margin compare with its peers?")
    lines = c["text"].splitlines()
    assert lines[0] == "ITC Ltd (ITC) and the peers its FinLit company report lists, side by side from each one's report:"
    assert "| ITC Ltd (ITC) | 36.10% | FY26 |" in lines and "| Hindustan Unilever Ltd (HINDUNILVR) | 23.50% | FY26 |" in lines
    assert c["kind"] == "value" and c["subject"] == {"kind": "company", "id": "ITC"}


async def test_a_lender_debt_card_says_why_and_card_for_reaches_these_cards(monkeypatch):
    d = await V.value_card(gw(), "How much debt does HDFC Bank have?")
    assert d["text"].splitlines()[1] == ("- Borrowings, debt to equity and interest coverage: not shown for a bank or finance company: borrowing is its raw "
                                         "material, so FinLit's company report leaves these out [FinLit company report]")
    assert await V.value_card(gw(), "How much debt does it have?") is None                     # no company and no page
    p = await V.value_card(gw(), "How much debt does it have?", page_symbol="ADANIENT")
    assert p["subject"]["id"] == "ADANIENT"
    monkeypatch.setenv("ASK_CARDS", "on")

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

    class Store:
        redis, pool = R(), Pool()
    c = await cards.card_for(Store(), gw(), "How much debt does Adani Enterprises have, and can it service it?", ["free"])
    assert c["kind"] == "value"


@pytest.mark.parametrize("q", ["How much debt does the Indian government have?", "How much debt does India have?", "What is the US government's net debt?",
                               "How much debt does the country have?", "How leveraged is the economy?"])
def test_a_country_or_government_debt_is_not_the_company_debt_card(q):
    # B3's check layer (22 Dec): a country's or a government's debt is not a company's
    assert V.asks_value(q) is None
