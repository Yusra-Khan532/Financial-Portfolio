"""M9 Q4 (the owner's 25 Dec member run; the coordinator's train-36 queue, item 2): "Compare Maruti Suzuki and Tata Motors: business, growth,
profitability and debt." On live data (B3's reads, 26 Dec 2026) FinLit's company list still names TMCV "Tata Motors Ltd", so "Tata Motors" was
read as that full name: TMCV alone, silently. The demerger alias (TMPV and TMCV) was never tried and the compare card's same-business choice
(#2629) never ran. TMCV, listed since the demerger, also holds no 5-year growth, so the card's theme rule gave no card at all.

Now a full name that is itself a demerged name ("tata motors") is read as the demerger's alias: both companies, or the one the question names
by its business (passenger vehicles, JLR; commercial vehicles, trucks). And a company without 5-year growth shows the growth it holds, its
period stated. Tests on the owner's wording and five others, on the live list's names. Made-up figures."""
from __future__ import annotations

import pytest

from finlit.ask import cards, companies as C, resultscard as RC
from test_ask import FakeGateway

ROWS = [["MARUTI", "Maruti Suzuki India Ltd"], ["TMPV", "Tata Motors Passenger Vehicles Ltd"], ["TMCV", "Tata Motors Ltd"],   # the live names
        ["M&M", "Mahindra & Mahindra Ltd"], ["ASHOKLEY", "Ashok Leyland Ltd"], ["HYUNDAI", "Hyundai Motor India Ltd"]]
NAMES, SYMBOLS = C.index_from(ROWS)
Q4 = "Compare Maruti Suzuki and Tata Motors: business, growth, profitability and debt."
PV = "Passenger Cars & Utility Vehicles"
IND = {"MARUTI": PV, "TMPV": PV, "M&M": PV, "HYUNDAI": PV, "TMCV": "Commercial Vehicles", "ASHOKLEY": "Commercial Vehicles"}
WORDINGS = [(Q4, "TMPV"),
            ("Compare Tata Motors and Mahindra on growth and debt", "TMPV"),
            ("Tata Motors vs Maruti Suzuki profitability and growth", "TMPV"),
            ("How does Tata Motors compare with Hyundai Motor India on debt and growth?", "TMPV"),
            ("Maruti Suzuki versus Tata Motors: business and growth", "TMPV"),
            ("Compare Ashok Leyland and Tata Motors: business and growth", "TMCV")]


@pytest.mark.parametrize("q", ["Tata Motors latest results", "What does Tata Motors do?", "Tata Motors share price"])
def test_tata_motors_alone_is_both_companies_never_a_silent_tmcv(q):
    assert sorted(C.find(q, NAMES, SYMBOLS, limit=3)) == ["TMCV", "TMPV"]


@pytest.mark.parametrize("q, want", [("Tata Motors Passenger Vehicles results", ["TMPV"]), ("Tata Motors passenger vehicle sales", ["TMPV"]),
                                     ("Tata Motors commercial vehicles results", ["TMCV"]), ("Tata Motors trucks business", ["TMCV"]),
                                     ("Tata Motors JLR sales", ["TMPV"])])
def test_the_one_the_question_names_by_its_business(q, want):
    assert C.find(q, NAMES, SYMBOLS, limit=3) == want


def _ratios(sym):
    five = sym != "TMCV"
    latest = {"operating_margin": (8.2, "%", "FY26", "Operating margin"), "net_margin": (6.3, "%", "FY26", "Net margin"),
              "roe": (12.3, "%", "TTM", "ROE"), "debt_to_equity": (0.1, "x", "FY26", "Debt / equity")}
    if five:
        latest.update(revenue_cagr_5y=(21.1, "%", "5Y", "5Y sales CAGR"), profit_cagr_5y=(27.3, "%", "5Y", "5Y profit CAGR"),
                      sales_cagr=(21.1, "%", "5Y", "Sales CAGR"), profit_cagr=(27.3, "%", "5Y", "Profit CAGR"))
    else:                                                    # live TMCV, 26 Dec 2026: one year since the demerger
        latest.update(sales_cagr=(41.9, "%", "1Y", "Sales CAGR"), profit_cagr=(-5.16, "%", "1Y", "Profit CAGR"))
    return {"latest": {k: {"value": v, "unit": u, "period": p, "label": lab} for k, (v, u, p, lab) in latest.items()},
            "meta": {"generatedAt": "2026-12-24T05:21:44+00:00"}, "history": {}}


def _gw():
    routes = {"/api/stocks/search-index": {"rows": ROWS}}
    for sym, name in ROWS:
        routes[f"/api/stocks/{sym}"] = {"profile": {"name": name}, "quote": {"price": 100.0, "marketCapCr": 1000.0, "asOf": "2026-12-24T10:08:33+05:30"}}
        routes[f"/api/stocks/{sym}/ratios"] = _ratios(sym)
        routes[f"/api/taxonomy/company/{sym}"] = {"industry": "Automobiles", "basic_industry": IND[sym]}
    return FakeGateway(routes)


@pytest.mark.parametrize("q, picked", WORDINGS)
async def test_the_owners_wording_and_five_others_compare_the_company_in_the_same_business(q, picked):
    a = cards.figures_ask(q, NAMES, SYMBOLS)
    assert a is not None and a.demerged == ("TMPV", "TMCV"), q
    rows = [await cards.company_figures(_gw(), s, a.metrics) for s in a.symbols]
    s = cards.settle(a, rows)
    assert s is not None, q
    c = cards.figures_card(list(rows), s)
    head = c["text"].splitlines()[1]
    assert picked in head and ({"TMPV", "TMCV"} - {picked}).pop() not in head, (q, head)
    note = next(l for l in c["text"].splitlines() if l.startswith("Since the Tata Motors demerger"))
    assert "the other is" in note


async def test_a_new_listing_shows_the_growth_it_holds_with_its_period():
    q = "Compare Ashok Leyland and Tata Motors: business and growth"
    a = cards.figures_ask(q, NAMES, SYMBOLS)
    rows = [await cards.company_figures(_gw(), s, a.metrics) for s in a.symbols]
    tmcv = next(r for r in rows if r["symbol"] == "TMCV")
    assert "revenue_cagr_5y" not in tmcv["missing"]
    assert tmcv["figures"]["revenue_cagr_5y"][1] == "41.90% (first year since the demerger; no 5-year figure yet)"   # may be the demerger, not growth
    c = cards.figures_card(list(rows), cards.settle(a, rows))
    row = next(l for l in c["text"].splitlines() if l.startswith("| 5Y sales CAGR"))
    assert "41.90% (first year since the demerger; no 5-year figure yet)" in row and "21.10%" in row


async def test_tata_motors_results_never_answer_for_tmcv_alone():
    C._cache.update(at=0.0, names=[], symbols=set())
    assert await RC.results_card(_gw(), object(), "What were Tata Motors' latest quarterly results?") is None   # two companies: the written answer
    C._cache.update(at=0.0, names=[], symbols=set())


@pytest.mark.parametrize("rows, want", [([["TATAMOTORS", "Tata Motors Ltd"], ["TATASTEEL", "Tata Steel Ltd"]], ["TATAMOTORS"]),   # before the demerger
                                        ([["TMCV", "Tata Motors Ltd"], ["MARUTI", "Maruti Suzuki India Ltd"]], ["TMCV"])])          # one of the two listed
def test_a_list_without_both_companies_keeps_the_one_it_has(rows, want):
    names, syms = C.index_from(rows)
    assert C.find("How is Tata Motors doing?", names, syms, limit=3) == want


@pytest.mark.parametrize("q, picked", WORDINGS)
async def test_no_line_of_the_comparison_ever_compares_the_two_growth_figures(q, picked):
    import re
    a = cards.figures_ask(q, NAMES, SYMBOLS)
    rows = [await cards.company_figures(_gw(), s, a.metrics) for s in a.symbols]
    c = cards.figures_card(list(rows), cards.settle(a, rows))
    assert "parts" not in c and "followups" not in c                      # never shaped: no "What it means" to rank them
    prose = [l for l in c["text"].splitlines() if not l.startswith("|")]
    judged = re.compile(r"\b(?:higher|lower|faster|slower|more|less|better|worse|ahead|behind|beat\w*|rank\w*|outgr\w*|grew|growth)\b", re.I)
    assert not [l for l in prose if judged.search(l)], prose


def test_a_company_that_was_not_demerged_says_years_held():
    import asyncio
    gw = _gw()
    gw.answers["/api/stocks/HYUNDAI/ratios"] = _ratios("TMCV")             # a new listing that is not a demerger: one year held, no demerger said
    r = asyncio.run(cards.company_figures(gw, "HYUNDAI", ["revenue_cagr_5y"]))
    assert r["figures"]["revenue_cagr_5y"][1] == "41.90% (1 year held; no 5-year figure yet)"


# The whole-phrase probe (26 Dec 2026): with a second company both Tata Motors companies are kept (shown apart by the compare card), and the
# pair never takes the other company's place; "Tata Motors Finance" is a subsidiary FinLit does not list: no company (the honest "not held").
@pytest.mark.parametrize("q, want", [("Compare Tata Power and Tata Motors", ["TATAPOWER", "TMPV", "TMCV"]),
                                     ("Maruti vs Tata Motors", ["TMPV", "TMCV", "MARUTI"]),
                                     ("Tata Motors vs Mahindra & Mahindra", ["M&M", "TMPV", "TMCV"])])
def test_with_a_second_company_both_tata_motors_are_kept_and_the_other_too(q, want):
    rows = ROWS + [["TATAPOWER", "Tata Power Company Ltd"]]
    names, symbols = C.index_from(rows)
    assert sorted(C.find(q, names, symbols, limit=2)) == sorted(want)


@pytest.mark.parametrize("q", ["What is Tata Motors Finance's loan book?", "Tata Motors Finance NPA", "Tata Motors Capital results"])
def test_a_subsidiary_finlit_does_not_list_is_not_the_pair(q):
    assert C.find(q, NAMES, SYMBOLS, limit=2) == []


@pytest.mark.parametrize("q", ["Compare Tata Motors commercial vehicles with Ashok Leyland", "Tata Motors trucks vs Ashok Leyland"])
def test_the_business_pick_keeps_the_other_companys_slot(q):
    assert sorted(C.find(q, NAMES, SYMBOLS, limit=2)) == ["ASHOKLEY", "TMCV"]       # the coordinator's read: Ashok Leyland is never dropped
