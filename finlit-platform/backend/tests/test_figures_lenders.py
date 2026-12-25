"""A bank or finance company on the figures card (B3, 22 Dec 2026, the coordinator's follow-up to #2219): every measure the company report leaves
out for a lender (snapshot.NOT_FOR_LENDERS: debt to equity, current ratio, interest coverage, EBITDA and operating margin, EV/EBITDA, the
working-capital days) says why on the card instead of a figure or of no card at all; the operating margin is the report's own for a lender
(after interest) when it shows one. A figure the report does show is shown; a company that is not a lender is never given the line."""
from __future__ import annotations

import pytest

from finlit import snapshot
from finlit.ask import cards, companies as C
from test_ask import FakeGateway

ROWS = [["HDFCBANK", "HDFC Bank Ltd"], ["BAJFINANCE", "Bajaj Finance Ltd"], ["TCS", "Tata Consultancy Services Ltd"]]
NAMES, SYMBOLS = C.index_from(ROWS)
LENDERS = (("HDFCBANK", "HDFC Bank Ltd", "Banks"), ("BAJFINANCE", "Bajaj Finance Ltd", "Finance"))
WHY = ("not shown for a bank or finance company: borrowing is its raw material, so FinLit's company report leaves this ratio out "
       "[FinLit company report]")
WC_WHY = ("not worked out for a bank or finance company: its loans and deposits are its business, so it has no working capital in this sense "
          "[FinLit company report]")


def _stock(name):
    return {"profile": {"name": name}, "quote": {"price": 1500.0, "marketCapCr": 100000.0, "high52": 1800.0, "low52": 1200.0, "asOf": "2026-12-18T10:08:33+05:30"}}


def _ratios(**vals):
    return {"latest": {k: {"value": v, "unit": u, "period": "FY26", "label": lab} for k, (v, u, lab) in vals.items()},
            "meta": {"generatedAt": "2026-12-17T05:21:44+00:00"}, "history": {}}


def _gw(sym, name, ind, ratios=None):
    return FakeGateway({f"/api/stocks/{sym}": _stock(name), f"/api/stocks/{sym}/ratios": ratios or _ratios(roe=(16.2, "%", "ROE")),
                        f"/api/taxonomy/company/{sym}": {"industry": ind, "basic_industry": ind}})


def test_every_figures_measure_the_report_leaves_out_for_a_lender_has_its_line():
    ratio_keys = {k for k, w, _ in cards.METRICS if w == "ratios"}
    left_out = (ratio_keys & set(snapshot.NOT_FOR_LENDERS)) | {"wc_days"}
    assert left_out == cards.LENDER_LINES.keys()
    assert {"debt_to_equity", "current_ratio", "interest_coverage", "ebitda_margin", "operating_margin", "ev_ebitda", "debtor_days",
            "inventory_days", "payable_days", "wc_days"} == left_out


@pytest.mark.parametrize("phrase, label, why", [("debt to equity", "Debt to equity", WHY), ("current ratio", "Current ratio", WHY),
                                                ("interest coverage", "Interest coverage", WHY), ("EBITDA margin", "EBITDA margin", WHY),
                                                ("EV/EBITDA", "EV / EBITDA", WHY), ("inventory days", "Inventory days", WC_WHY),
                                                ("debtor days", "Debtor days", WC_WHY), ("payable days", "Payable days", WC_WHY),
                                                ("working capital days", "Working-capital days (cash conversion cycle)", WC_WHY)])
async def test_a_bank_and_a_finance_company_get_the_line_never_a_figure_or_no_card(phrase, label, why):
    for sym, name, ind in LENDERS:
        a = cards.figures_ask(f"What is {name}'s {phrase}?", NAMES, SYMBOLS)
        assert a is not None, phrase
        rows = [await cards.company_figures(_gw(sym, name, ind), s, a.metrics) for s in a.symbols]
        assert rows[0]["missing"] == [], (sym, phrase)
        c = cards.figures_card(rows, cards.settle(a, rows))
        assert c["text"].splitlines()[1] == f"- {label}: {why}", (sym, phrase)


async def test_a_lender_operating_margin_is_the_report_own_after_interest():
    for sym, name, ind in LENDERS:
        gw = _gw(sym, name, ind, _ratios(opm=(38.4, "%", "Operating margin (after interest)")))
        a = cards.figures_ask(f"What is {name}'s operating margin?", NAMES, SYMBOLS)
        rows = [await cards.company_figures(gw, s, a.metrics) for s in a.symbols]
        c = cards.figures_card(rows, cards.settle(a, rows))
        assert c["text"].splitlines()[1] == ("- Operating margin (after interest): 38.40% (FY26) [FinLit company report, ratios · updated 17 Dec 2026]"), sym
        # no such figure in the report: the line
        rows = [await cards.company_figures(_gw(sym, name, ind), s, a.metrics) for s in a.symbols]
        assert cards.figures_card(rows, cards.settle(a, rows))["text"].splitlines()[1] == f"- Operating margin: {WHY}", sym


async def test_a_figure_the_report_shows_for_a_lender_is_shown():
    gw = _gw("BAJFINANCE", "Bajaj Finance Ltd", "Finance", _ratios(debt_to_equity=(3.8, "x", "Debt to equity")))
    a = cards.figures_ask("What is Bajaj Finance's debt to equity?", NAMES, SYMBOLS)
    rows = [await cards.company_figures(gw, s, a.metrics) for s in a.symbols]
    assert cards.figures_card(rows, cards.settle(a, rows))["text"].splitlines()[1].startswith("- Debt to equity: 3.8")


async def test_a_company_that_is_not_a_lender_never_gets_the_line():
    a = cards.figures_ask("What is TCS's debt to equity?", NAMES, SYMBOLS)
    rows = [await cards.company_figures(_gw("TCS", "Tata Consultancy Services Ltd", "IT - Software"), s, a.metrics) for s in a.symbols]
    assert rows[0]["missing"] == ["debt_to_equity"] and cards.settle(a, rows) is None          # blank: the written answer says why
    # the classification cannot be read: never called a lender
    gw = FakeGateway({"/api/stocks/HDFCBANK": _stock("HDFC Bank Ltd"), "/api/stocks/HDFCBANK/ratios": _ratios(roe=(16.2, "%", "ROE"))})
    a = cards.figures_ask("What is HDFC Bank's debt to equity?", NAMES, SYMBOLS)
    assert (await cards.company_figures(gw, "HDFCBANK", a.metrics))["missing"] == ["debt_to_equity"]


async def test_a_lender_in_a_comparison_says_why_in_its_own_row():
    gws = {"TCS": _gw("TCS", "Tata Consultancy Services Ltd", "IT - Software", _ratios(debt_to_equity=(0.1, "x", "Debt to equity"))),
           "HDFCBANK": _gw("HDFCBANK", "HDFC Bank Ltd", "Banks")}
    a = cards.figures_ask("Compare TCS and HDFC Bank on debt to equity", NAMES, SYMBOLS)
    assert a is not None and a.compare
    rows = [await cards.company_figures(gws[s], s, a.metrics) for s in a.symbols]
    c = cards.figures_card(rows, cards.settle(a, rows))
    lines = c["text"].splitlines()
    assert lines[3] == "| Debt to equity | 0.10× | not shown for a lender | TCS: FY26 |"
    assert lines[4] == ("Not shown for a lender (a bank or finance company): Debt to equity: borrowing is its raw material, so FinLit's company "
                        "report leaves this ratio out.")


async def test_the_standard_comparison_with_a_bank_names_what_a_lender_has_no_figure_for():
    tcs = _ratios(debt_to_equity=(0.1, "x", "Debt to equity"), pe=(25.0, "x", "P/E"), roe=(50.0, "%", "ROE"))
    bank = _ratios(pe=(19.0, "x", "P/E"), roe=(16.0, "%", "ROE"))
    gws = {"TCS": _gw("TCS", "Tata Consultancy Services Ltd", "IT - Software", tcs), "HDFCBANK": _gw("HDFCBANK", "HDFC Bank Ltd", "Banks", bank)}
    a = cards.figures_ask("Compare TCS and HDFC Bank", NAMES, SYMBOLS)
    rows = [await cards.company_figures(gws[s], s, a.metrics) for s in a.symbols]
    text = cards.figures_card(rows, cards.settle(a, rows))["text"]
    assert "| P/E | 25.00× | 19.00× | FY26 |" in text and "| Debt to equity | 0.10× | not shown for a lender | TCS: FY26 |" in text
    assert "Not shown for a lender (a bank or finance company): Debt to equity: borrowing is its raw material" in text


# ---------------------------------------------------------------------------------------------------- an NBFC's own filed debt to equity (Reg 52)
def _kpi_block(cells):
    from finlit.kpireg import registry as R
    return {"symbol": "BAJFINANCE", "industry": "Finance (NBFC and housing finance)", "kpis": R.public([i for i in R.INDUSTRIES if i.key == "nbfc"][0])["kpis"],
            "company": {"symbol": "BAJFINANCE", "name": "Bajaj Finance Ltd", "kpis": {"debt_equity": cells}}}


async def test_a_lender_debt_to_equity_comes_from_its_own_filing_when_the_registry_holds_it():
    # the coordinator (22 Dec): the figures card hands a lender's D/E to the KPI registry's filed (Reg 52) value, with the filing as its source
    cell = {"quarter": "Q2 FY27", "status": "filed", "value": 3.81, "valueText": "3.81x", "label": "Debt to equity",
            "document": {"kind": "Results filing", "filed": "2026-10-28", "page": 9, "link": "https://x/r.pdf"}, "quote": None}
    gw = _gw("BAJFINANCE", "Bajaj Finance Ltd", "Finance")
    gw.answers["/api/kpi-registry/company/BAJFINANCE"] = _kpi_block([cell])
    a = cards.figures_ask("What is Bajaj Finance's debt to equity?", NAMES, SYMBOLS)
    rows = [await cards.company_figures(gw, s, a.metrics) for s in a.symbols]
    line = cards.figures_card(rows, cards.settle(a, rows))["text"].splitlines()[1]
    assert line == "- Debt to equity, as the company files it (SEBI Regulation 52): 3.81x (Q2 FY27) [Results filing, filed 28 Oct 2026, p.9]"
    # no filed value in the registry (or no registry answer): the lender line as before
    gw2 = _gw("BAJFINANCE", "Bajaj Finance Ltd", "Finance")
    gw2.answers["/api/kpi-registry/company/BAJFINANCE"] = _kpi_block([{"quarter": "Q2 FY27", "status": "not_filed", "value": None}])
    rows2 = [await cards.company_figures(gw2, s, a.metrics) for s in a.symbols]
    assert cards.figures_card(rows2, cards.settle(a, rows2))["text"].splitlines()[1] == f"- Debt to equity: {WHY}"
    gw3 = _gw("HDFCBANK", "HDFC Bank Ltd", "Banks")
    a3 = cards.figures_ask("What is HDFC Bank's debt to equity?", NAMES, SYMBOLS)
    rows3 = [await cards.company_figures(gw3, s, a3.metrics) for s in a3.symbols]
    assert cards.figures_card(rows3, cards.settle(a3, rows3))["text"].splitlines()[1] == f"- Debt to equity: {WHY}"
