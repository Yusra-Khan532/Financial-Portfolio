"""Working-capital days and cash and investments on the figures card (B3, 22 Dec 2026, from B3's launch run on the question bank: COM-14
"How long does Pidilite take to collect cash from customers (working-capital days)?" and COM-18 "How much cash and investments does Infosys
hold?" had no card although FinLit's company report holds the inputs).

- Working-capital days (the cash conversion cycle) = debtor days + inventory days - payable days, from the report's ratios (the same figures
  the efficiency table shows), with the formula and its period; each of the three can be asked on its own. Never for a bank or finance company
  (its loans and deposits are its business, so the report leaves these out): the card says so instead of a figure.
- Cash and investments: the balance sheet's cash and bank balances; the investments line is one total (long-term and current together), so it
  is named and not added to cash (an honest gap, never a made-up "current investments").
"""
from __future__ import annotations

import pytest

from finlit.ask import cards, companies as C
from test_ask import FakeGateway

ROWS = [["PIDILITIND", "Pidilite Industries Ltd"], ["INFY", "Infosys Ltd"], ["HDFCBANK", "HDFC Bank Ltd"], ["BAJFINANCE", "Bajaj Finance Ltd"]]
NAMES, SYMBOLS = C.index_from(ROWS)


@pytest.mark.parametrize("q, metrics", [
    ("How long does Pidilite take to collect cash from customers (working-capital days)?", ["debtor_days", "wc_days"]),
    ("Pidilite working capital days", ["wc_days"]), ("Pidilite cash conversion cycle", ["wc_days"]),
    ("Pidilite debtor days, inventory days and payable days", ["debtor_days", "inventory_days", "payable_days"]),
    ("How much cash and investments does Infosys hold?", ["cash_investments"]), ("Infosys cash and cash equivalents", ["cash_investments"])])
def test_the_new_measures_are_asked(q, metrics):
    a = cards.figures_ask(q, NAMES, SYMBOLS)
    assert a is not None and a.metrics == metrics and not a.compare


@pytest.mark.parametrize("q", ["Why are Pidilite's working capital days rising?", "Infosys cash flow from operations", "Is Infosys's cash too high?"])
def test_anything_beyond_the_figure_is_not_a_figures_card(q):
    a = cards.figures_ask(q, NAMES, SYMBOLS)
    assert a is None or not {"wc_days", "cash_investments"} & set(a.metrics)


def _stock(name):
    return {"profile": {"name": name}, "quote": {"price": 1500.0, "marketCapCr": 100000.0, "high52": 1800.0, "low52": 1200.0, "asOf": "2026-12-18T10:08:33+05:30"}}


def _ratios(**vals):
    lab = {"debtor_days": "Debtor days", "inventory_days": "Inventory days", "payable_days": "Payable days"}
    return {"latest": {k: {"value": v, "unit": "days", "period": "TTM", "label": lab[k]} for k, v in vals.items()},
            "meta": {"generatedAt": "2026-12-17T05:21:44+00:00"}, "history": {}}


def _fin(cash, inv):
    return {"meta": {"statement": "standalone"}, "unit": "Cr", "yearly": {"bs": {"periods": ["FY25", "FY26"], "periodEnds": ["2025-03-31", "2026-03-31"],
                                                                            "rows": {"cash": cash, "investments": inv}}}}


async def test_working_capital_days_show_the_formula_and_period():
    gw = FakeGateway({"/api/stocks/PIDILITIND": _stock("Pidilite Industries Ltd"),
                      "/api/stocks/PIDILITIND/ratios": _ratios(debtor_days=48.0, inventory_days=97.0, payable_days=61.0)})
    a = cards.figures_ask("How long does Pidilite take to collect cash from customers (working-capital days)?", NAMES, SYMBOLS)
    rows = [await cards.company_figures(gw, s, a.metrics) for s in a.symbols]
    c = cards.figures_card(rows, cards.settle(a, rows))
    lines = c["text"].splitlines()
    assert lines[0] == "Pidilite Industries Ltd (PIDILITIND), from its FinLit company report:"
    assert lines[1] == "- Debtor days: 48 days (TTM) [FinLit company report, ratios · updated 17 Dec 2026]"
    assert lines[2] == ("- Working-capital days (cash conversion cycle): 84 days = debtor days 48 + inventory days 97 - payable days 61 (TTM) "
                        "[FinLit company report, ratios · updated 17 Dec 2026]")


async def test_a_missing_input_gives_no_working_capital_figure():
    gw = FakeGateway({"/api/stocks/PIDILITIND": _stock("Pidilite Industries Ltd"),
                      "/api/stocks/PIDILITIND/ratios": _ratios(debtor_days=48.0, inventory_days=97.0),          # payable days not in the report
                      "/api/taxonomy/company/PIDILITIND": {"industry": "Chemicals", "basic_industry": "Specialty Chemicals"}})
    a = cards.figures_ask("Pidilite working capital days", NAMES, SYMBOLS)
    rows = [await cards.company_figures(gw, s, a.metrics) for s in a.symbols]
    assert rows[0]["missing"] == ["wc_days"] and cards.settle(a, rows) is None                    # the written answer says why it is blank


async def test_never_for_a_bank_or_finance_company():
    for sym, name, ind in (("HDFCBANK", "HDFC Bank Ltd", "Banks"), ("BAJFINANCE", "Bajaj Finance Ltd", "Finance")):
        gw = FakeGateway({f"/api/stocks/{sym}": _stock(name), f"/api/stocks/{sym}/ratios": _ratios(),
                          f"/api/taxonomy/company/{sym}": {"industry": ind, "basic_industry": ind}})
        a = cards.figures_ask(f"{name} working capital days", NAMES, SYMBOLS)
        rows = [await cards.company_figures(gw, s, a.metrics) for s in a.symbols]
        c = cards.figures_card(rows, cards.settle(a, rows))
        assert c["text"].splitlines()[1] == ("- Working-capital days (cash conversion cycle): not worked out for a bank or finance company: its loans "
                                             "and deposits are its business, so it has no working capital in this sense [FinLit company report]"), sym
        assert " = debtor days" not in c["text"]


async def test_cash_and_investments_from_the_balance_sheet_with_the_investments_total_named_not_added():
    gw = FakeGateway({"/api/stocks/INFY": _stock("Infosys Ltd"), "/api/stocks/INFY/financials": _fin([24455.0, 27815.0], [38120.0, 41214.0])})
    a = cards.figures_ask("How much cash and investments does Infosys hold?", NAMES, SYMBOLS)
    rows = [await cards.company_figures(gw, s, a.metrics) for s in a.symbols]
    c = cards.figures_card(rows, cards.settle(a, rows))
    assert c["text"].splitlines()[1] == ("- Cash and investments: ₹27,815 Cr in cash and bank balances (FY26 balance sheet); investments ₹41,214 Cr "
                                         "are one total, long-term and current together, so they are not added to cash "
                                         "[FinLit company report, balance sheet · standalone]")
    gw2 = FakeGateway({"/api/stocks/INFY": _stock("Infosys Ltd"), "/api/stocks/INFY/financials": _fin([24455.0, None], [38120.0, 41214.0])})
    rows2 = [await cards.company_figures(gw2, "INFY", a.metrics)]
    assert rows2[0]["missing"] == ["cash_investments"]                                            # no cash figure: no card, never a guess
