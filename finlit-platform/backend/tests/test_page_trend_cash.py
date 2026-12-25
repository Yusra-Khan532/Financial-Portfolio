"""A ratio's trend and whether profit turns into cash, for the page's company (B3, 22 Dec 2026, items 3 and 4 of B3's no-card list: COM-13 "What
is the company's ROCE trend over 10 years?", COM-16 "Does the company turn its profit into cash? Compare free cash flow with net profit."). Figures
only, from the company report's own yearly figures (its ratios hold the last ten financial years), the years held always said and plainly fewer
than asked; for a bank or finance company, the honest line where the report leaves the measure out. Never a verdict."""
from __future__ import annotations

import pytest

from finlit.ask import pagecards as PG
from test_ask import FakeGateway


@pytest.mark.parametrize("q, kind", [("What is the company's ROCE trend over 10 years?", "trend"), ("How has its ROE moved over the last five years?", "trend"),
                                     ("What is its operating margin history?", "trend"),
                                     ("Does the company turn its profit into cash? Compare free cash flow with net profit.", "cash"),
                                     ("What is its cash conversion?", "cash")])
def test_trend_and_cash_questions_are_read(q, kind):
    assert PG.asks_page(q) == kind


@pytest.mark.parametrize("q", ["What is the Nifty P/E trend?", "What is the ROCE trend of cement companies?", "Why is its ROCE trending down?",
                               "Will its ROE keep improving over the next five years?", "What is ROCE and how has it trended?",
                               "What is its ROCE and ROE trend?",                       # two ratios: the figures card's, not this one
                               "Is its cash conversion good?"])
def test_other_trend_or_cash_questions_are_not_these_cards(q):
    assert PG.asks_page(q) is None


PER = ["FY17", "FY18", "FY19", "FY20", "FY21", "FY22", "FY23", "FY24", "FY25", "FY26"]
RAT = {"latest": {"roce": {"value": 25.0, "unit": "%", "period": "FY26", "label": "ROCE"},
                  "cfo_to_pat": {"value": 112.4, "unit": "%", "period": "FY26", "label": "CFO / PAT"},
                  "fcf_to_pat": {"value": 61.0, "unit": "%", "period": "FY26", "label": "FCF / PAT"}},
       "history": {"periods": PER, "rows": {"roce": [21.3, 22.0, None, 19.5, 18.0, 20.1, 23.4, 24.0, 24.6, 25.0],
                                            "cfo_to_pat": [None, None, None, None, None, 95.0, 101.2, 88.0, 120.5, 112.4]}},
       "meta": {"generatedAt": "2026-12-17T05:21:44+00:00"}}
FIN = {"meta": {"statement": "consolidated"}, "unit": "Cr",
       "yearly": {"pl": {"periods": ["FY23", "FY24", "FY25", "FY26"], "rows": {"net_profit": [1000.0, 1100.0, 1250.0, 1400.0]}},
                  "cf": {"periods": ["FY23", "FY24", "FY25", "FY26"], "rows": {"free_cash_flow": [600.0, None, 800.0, 854.0]}}}}


def test_the_ratio_by_year_with_the_years_held_and_fewer_than_asked():
    lines = PG.trend_lines(RAT, "roce", 10, "ROCE")
    src = "[FinLit company report, ratios · updated 17 Dec 2026]"
    assert lines == [f"- ROCE by financial year: FY17 21.30%, FY18 22.00%, FY20 19.50%, FY21 18.00%, FY22 20.10%, FY23 23.40%, FY24 24.00%, "
                     f"FY25 24.60%, FY26 25.00% {src}",
                     f"- Years held: 9 financial years, FY17 to FY26 {src}",                     # FY19 blank: never printed, never counted
                     f"- 10 years were asked; FinLit's company report holds 9 for this company, so the earlier years are not shown {src}"]
    assert len(PG.trend_lines(RAT, "roce", 5, "ROCE")) == 2                                    # five asked, nine held: no shortfall line
    assert PG.trend_lines(RAT, "roe", None, "ROE") == [f"- ROE: FinLit's company report holds no yearly figures of it for this company {src}"]


def test_profit_into_cash_as_figures_with_what_free_cash_flow_means_and_the_years():
    lines = PG.cash_lines(RAT, FIN)
    assert lines[0] == ("- Cash from operations as a share of net profit (CFO / PAT): 112.40% (FY26); earlier years FY22 95.00%, FY23 101.20%, "
                        "FY24 88.00%, FY25 120.50% [FinLit company report, ratios · updated 17 Dec 2026]")
    assert lines[1] == "- Free cash flow as a share of net profit (FCF / PAT): 61.00% (FY26) [FinLit company report, ratios · updated 17 Dec 2026]"
    assert lines[2] == ("- Free cash flow and net profit by financial year: FY23 free cash flow ₹600 Cr, net profit ₹1,000 Cr; FY25 free cash flow "
                        "₹800 Cr, net profit ₹1,250 Cr; FY26 free cash flow ₹854 Cr, net profit ₹1,400 Cr "
                        "[FinLit company report, cash flow and profit and loss · consolidated]")
    assert lines[3] == ("- Free cash flow here is cash from operations minus capital expenditure, from the company's cash flow statement; years held: "
                        "3 financial years, FY23 to FY26 [FinLit company report, cash flow and profit and loss · consolidated]")
    assert not any(w in " ".join(lines).lower() for w in ("good", "strong", "weak", "healthy", "poor"))


def gw_for(sym="ZZCO", name="ZZ Co Ltd", industry="Chemicals", ratios=RAT, fin=FIN):
    return FakeGateway({"/api/stocks/search-index": {"rows": [[sym, name], ["TCS", "Tata Consultancy Services Ltd"]]},
                        f"/api/stocks/{sym}": {"profile": {"name": name}}, f"/api/stocks/{sym}/ratios": ratios,
                        f"/api/stocks/{sym}/financials": fin, f"/api/taxonomy/company/{sym}": {"industry": industry, "basic_industry": industry}})


async def test_the_trend_and_cash_cards_for_the_page_company():
    c = await PG.page_card(gw_for(), "What is the company's ROCE trend over 10 years?", "ZZCO")
    assert c["text"].splitlines()[0] == "ZZ Co Ltd (ZZCO), the company of this page: ROCE by year, from its FinLit company report:"
    assert c["sources"] == ["get_ratios"] and c["kind"] == "page"
    c = await PG.page_card(gw_for(), "Does the company turn its profit into cash? Compare free cash flow with net profit.", "ZZCO")
    assert c["text"].splitlines()[0] == "ZZ Co Ltd (ZZCO), the company of this page: its profit and its cash, from its FinLit company report:"
    assert len(c["text"].splitlines()) == 5


async def test_a_lender_gets_the_honest_line_or_its_own_operating_margin():
    bank = {"latest": {"roe": {"value": 16.0, "unit": "%", "period": "FY26"}, "opm": {"value": 38.4, "unit": "%", "period": "FY26",
                                                                                     "label": "Operating margin (after interest)"}},
            "history": {"periods": ["FY25", "FY26"], "rows": {"roe": [15.0, 16.0], "opm": [36.0, 38.4]}}, "meta": {}}
    gw = gw_for("ZZBANK", "ZZ Bank Ltd", "Banks", ratios=bank, fin={})
    c = await PG.page_card(gw, "Does the company turn its profit into cash? Compare free cash flow with net profit.", "ZZBANK")
    assert c["text"].splitlines()[1] == ("- Cash conversion (CFO / PAT, FCF / PAT): not shown for a bank or finance company: its operating cash flow moves "
                                         "with its deposits and loans, so FinLit's company report leaves cash conversion out [FinLit company report]")
    c = await PG.page_card(gw, "What is the bank's interest coverage trend?", "ZZBANK")
    assert c["text"].splitlines()[1] == ("- Interest coverage: not shown for a bank or finance company: borrowing is its raw material, so FinLit's company "
                                         "report leaves this ratio out [FinLit company report]")
    c = await PG.page_card(gw, "What is its operating margin history?", "ZZBANK")
    assert c["text"].splitlines()[1] == "- Operating margin (after interest) by financial year: FY25 36.00%, FY26 38.40% [FinLit company report, ratios]"
    # a company that is not a lender with no figures: plainly none held, never the lender line
    c = await PG.page_card(gw_for(ratios={"latest": {}, "history": {}, "meta": {}}), "What is the company's interest coverage trend?", "ZZCO")
    assert c["text"].splitlines()[1] == "- Interest coverage: FinLit's company report holds no yearly figures of it for this company [FinLit company report, ratios]"


@pytest.mark.parametrize("q", ["How do I turn my profits into cash on Zerodha?", "How can I convert my profit into cash?",
                               "What is cash conversion in trading?"])
def test_cash_questions_about_the_member_or_in_general_are_not_the_company_cash_card(q):
    # B3's check layer (22 Dec): the cash card is the company's; "my profits" are the member's own
    assert PG.asks_page(q) != "cash"


def test_the_company_cash_questions_still_read():
    for q in ("Does the company turn its profit into cash?", "What is its cash conversion?", "Does this business convert profit to cash?"):
        assert PG.asks_page(q) == "cash", q
