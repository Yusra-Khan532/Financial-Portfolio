"""The cards answer for the right subject and period (B3's sector probe, 22 Dec 2026, the coordinator's check layer): across banks, NBFCs, IT,
pharma, cement, autos, insurance, FMCG and metals, a question about a past period (a card shows the latest), the member's own money, a regulator
or the government, or a related company is never answered by a latest-only card for the page's or the named company. History cards (a ratio's
trend, P/E against its own past) still take a past span. The questions are the probe's own; the controls must still be caught."""
from __future__ import annotations

import pytest

from finlit.ask import pagecards as PG, resultscard as RC, valuecards as V

PAST = ["What was the bank's CASA ratio in FY20?", "What was the bank's net interest margin in Q1 FY24?", "What was its gross NPA five years ago?",
        "What was the company's attrition in FY20?", "What was the company's R&D spend in Q1 FY24?", "What was its EBITDA per tonne five years ago?",
        "What was the company's vehicles sold in FY20?", "What was the company's solvency ratio in Q1 FY24?",
        "What was the company's capital adequacy ratio in FY20?",
        "Did insiders sell its shares in 2021?", "Have FIIs been buying this stock in 2020?", "What was its 52-week high last year?",
        "What was its dividend yield in 2019?", "When were its results in 2023?", "What did management say about demand on the 2022 earnings call?",
        "What did its 2019 annual report say about contingent liabilities?", "Did the company turn its profit into cash in FY18?"]
MEMBER = ["What is my portfolio's dividend yield?", "What are my contingent liabilities?", "When are my results?", "What is my CASA ratio?",
          "Have I bought or sold shares recently?"]
REGULATOR = ["What guidance did SEBI give on dividends?", "What are the contingent liabilities of the government?", "What CASA ratio does the RBI require?"]


@pytest.mark.parametrize("q", PAST + MEMBER + REGULATOR)
def test_no_page_card_for_another_period_the_member_or_a_regulator(q):
    assert PG.asks_page(q) is None and PG.asks_page_kpi(q) is None


@pytest.mark.parametrize("q", ["What were its results in Q1 FY24?", "What were Infosys's results in FY22?", "How were its results last year?",
                               "What were my latest results?"])
def test_no_results_card_for_a_past_quarter_or_the_member(q):
    assert not RC.asks_results(q)


@pytest.mark.parametrize("q", ["How much debt did it have in FY15?", "How much debt does Vedanta's parent have?", "How much debt does its subsidiary have?",
                               "How much debt do I have?"])
def test_no_debt_card_for_a_past_year_a_related_company_or_the_member(q):
    assert V.asks_value(q) is None


@pytest.mark.parametrize("q, kind", [("What is the bank's CASA ratio?", "kpi"), ("What is its dividend yield?", "dividends"),
                                     ("When are the next results?", "dates"), ("What did management say about demand on the last earnings call?", "call"),
                                     ("What are the contingent liabilities?", "doc"), ("Does the company turn its profit into cash?", "cash"),
                                     ("What is the company's ROCE trend over 10 years?", "trend"),                    # a history card: the span is its own
                                     ("Have insiders bought or sold shares recently?", "insiders"), ("Tell me its dividend yield", "dividends")])
def test_the_page_company_controls_are_still_caught(q, kind):
    got = PG.asks_page(q) or ("kpi" if PG.asks_page_kpi(q) else None)
    assert got == kind, q


def test_the_other_cards_controls_and_their_history_asks_still_read():
    assert RC.asks_results("How were its latest results?") and RC.asks_results("Show me Reliance's Q2 results")
    assert V.asks_value("How much debt does it have?") == "debt"
    assert V.asks_value("Is Nestle India expensive compared with its own 10-year average P/E?") == "pe_history"   # a history card


# ---------------------------------------------------------------------------------------------------- recognition gaps the probe found
@pytest.mark.parametrize("q, ids", [("What is the company's gross stage 3?", ["gnpa"]), ("What is the company's net stage 3?", ["nnpa"]),
                                    ("What is the company's liquidity coverage ratio?", ["lcr"]), ("What is the company's debt to equity?", ["debt_equity"])])
def test_nbfc_kpi_words_the_registry_holds_are_read(q, ids):
    from finlit.ask import kpicards as KC
    from finlit.kpireg import registry as R
    nbfc = [i for i in R.INDUSTRIES if i.key == "nbfc"][0]
    assert PG.asks_page_kpi(q) is not None
    assert KC.kpis_asked(PG.asks_page_kpi(q)[0], nbfc.kpi_ids) == ids


def test_us_revenue_is_a_pharma_kpi_not_the_country():
    assert PG.asks_page_kpi("What is the company's US revenue?") is not None
    assert PG.asks_page_kpi("What is the US government's debt to equity?") is None
