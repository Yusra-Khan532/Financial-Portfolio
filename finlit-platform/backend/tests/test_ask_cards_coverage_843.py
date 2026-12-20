"""Task #843 (FinLit AI plan B3 follow-up, Track F): more of the question bank answered by a no-model card, same quality bar.

Every question below is a real question of the team's bank (finlit/ask/qbank.json) or one of the near misses it must not catch.
  1. Calculation cards (finlit/ask/calc.py): each result matches the same sum worked out another way (month by month, by bisection), the
     formula and the assumptions are on the card, and a question without every figure the sum needs (no rate) or asking for advice gets none.
  2. Glossary shapes: "A and how is it different from B", a shared last word ("growth and IDCW options"), three or four terms side by side,
     "with an example" only when the Glossary keeps one.
  3. Company comparisons by theme ("on growth, margins and valuation"), the 5-year growth wording, "HCL Tech on ..."; a theme FinLit does not
     carry ("asset quality") gets no card.
  4. India economy wording ("last month", "in the latest labour force survey").
  5. Through POST /api/ask: a calculation card needs no model and no key.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

import pytest

from finlit.ask import cards, companies as C
from finlit.ask.calc import calc_card, rupees
from test_ask import ask, pg
from test_auth import app, signed_in  # noqa: F401
from test_ask_cards_767 import FakeGateway, ratios, stock
from test_integration import ingested, store  # noqa: F401

BANK = {q["question"] for q in json.loads((Path(__file__).resolve().parents[1] / "finlit" / "ask" / "qbank.json").read_text())["questions"]}
ROWS = [["TCS", "Tata Consultancy Services Ltd", "532540"], ["INFY", "Infosys Ltd", "500209"], ["HCLTECH", "HCL Technologies Ltd", "532281"],
        ["HDFCBANK", "HDFC Bank Ltd", "500180"], ["ICICIBANK", "ICICI Bank Ltd", "532174"], ["AXISBANK", "Axis Bank Ltd", "532215"],
        ["RELIANCE", "Reliance Industries Ltd", "500325"]]
NAMES, SYMBOLS = C.index_from(ROWS)


def bank(q: str) -> str:
    assert q in BANK, f"not a bank question: {q}"
    return q


# ------------------------------------------------------------------------------------------------ 1. calculation cards
def _again(shape: str, x: Dict[str, float]) -> float:
    """The same sum, worked out step by step (no closed formula)."""
    if shape == "sip":
        bal = 0.0
        for _ in range(int(x["years"]) * 12):
            bal = (bal + x["p"]) * (1 + x["rate"] / 1200)
        return bal
    if shape == "emi":
        lo, hi = 0.0, x["p"]
        for _ in range(200):
            pay, b = (lo + hi) / 2, x["p"]
            for _ in range(int(x["years"]) * 12):
                b = b * (1 + x["rate"] / 1200) - pay
            lo, hi = (pay, hi) if b > 0 else (lo, pay)
        return lo
    if shape == "pv":
        v = x["fv"]
        for _ in range(int(x["years"])):
            v /= 1 + x["rate"] / 100
        return v
    raise AssertionError(shape)


@pytest.mark.parametrize("q,shape,result,lead", [
    ("How much will a ₹10,000 monthly SIP grow to in 15 years at 12% a year?", "sip", 5045760,
     "A monthly SIP of ₹10,000 for 15 years at 12% a year grows to about ₹50,45,760 (about ₹50.46 lakh)."),
    ("What is the EMI on a ₹50 lakh loan at 8.5% for 20 years?", "emi", 43391,
     "The EMI on a loan of ₹50 lakh at 8.5% a year for 20 years is about ₹43,391 a month."),
    ("What is the present value of ₹10 lakh received in 10 years at 7%?", "pv", 508349,
     "₹10 lakh received in 10 years, discounted at 7% a year, is worth about ₹5,08,349 (about ₹5.08 lakh) today."),
])
def test_money_sums_match_the_step_by_step_working(q, shape, result, lead):
    c = calc_card(bank(q))
    assert c["kind"] == "calc" and c["calc"]["shape"] == shape and round(c["calc"]["result"]) == result
    assert abs(_again(shape, c["calc"]["inputs"]) - c["calc"]["result"]) < 0.01
    assert c["text"].startswith(lead + " [FinLit calculator, worked out from the figures in your question]")
    assert "Formula:" in c["text"] and "Assumes" in c["text"] and "it is not a forecast" in c["text"]
    assert cards.passes_guard(c) is c


@pytest.mark.parametrize("q,shape,result,words", [
    ("What is the CAGR if ₹1 lakh grew to ₹3 lakh in 8 years?", "cagr", 14.72, "Growing from ₹1 lakh to ₹3 lakh in 8 years is a CAGR of about 14.72% a year."),
    ("Calculate the IRR and multiple for a deal bought at ₹500 crore and sold for ₹1,500 crore in 5 years.", "deal", 24.57,
     "a multiple of 3.00x and an IRR of about 24.57% a year"),
    ("How much do I need to earn after a 50% loss to get back to where I started?", "recover", 100.0,
     "After a 50% loss, a gain of about 100.0% is needed to get back to where you started."),
    ("What is the real return if my fund earned 12% and inflation was 6%?", "real", 5.66, "a real return of about 5.66% a year"),
    ("Use the rule of 72: how long does money take to double at 9%?", "double", 8.04, "The rule of 72 gives 72 ÷ 9 = 8.0 years"),
    ("What is the yield to maturity of a bond priced at 98 with a 7% coupon and 5 years left?", "ytm", 7.49, "yield to maturity of about 7.49% a year"),
    ("If yields fall 1%, how much does a bond with a duration of 7 years gain?", "duration", 7.0, "gains about 7% in price"),
])
def test_rate_sums_from_the_bank(q, shape, result, words):
    c = calc_card(bank(q))
    assert c["calc"]["shape"] == shape and round(c["calc"]["result"], 2) == result and words in c["text"]


def test_the_ytm_and_cagr_solve_back_to_the_price():
    y = calc_card("What is the yield to maturity of a bond priced at 98 with a 7% coupon and 5 years left?")["calc"]["result"] / 100
    assert abs(sum(7 / (1 + y) ** t for t in range(1, 6)) + 100 / (1 + y) ** 5 - 98) < 1e-6
    g = calc_card("What is the CAGR if ₹1 lakh grew to ₹3 lakh in 8 years?")["calc"]["result"] / 100
    assert abs(100000 * (1 + g) ** 8 - 300000) < 1e-3


@pytest.mark.parametrize("q", [
    bank("How much do I need to save each month to have ₹2 crore in 20 years?"),       # no rate given: no assumed return, no card
    bank("How much do I need to retire at 50, given my expenses and inflation?"),
    bank("What is this fund's expense ratio, and what does it cost me over 20 years?"),
    bank("Rent or buy: compare the cost of owning a home with renting over 10 years."),
    bank("What is my portfolio's XIRR, given these dated cash flows?"),
    "Should I start a ₹10,000 monthly SIP for 15 years at 12%?",                         # advice
    "Which is better: a ₹10,000 SIP at 12% for 15 years or a lump sum?",
    "What is the EMI on a ₹50 lakh loan?",                                                # a figure missing
    "What will my portfolio be worth in 10 years at 12%?",
])
def test_no_calculation_card_without_every_figure_or_for_advice(q):
    assert calc_card(q) is None


def test_rupees_are_written_the_indian_way():
    assert rupees(5e6) == "₹50 lakh" and rupees(5e9) == "₹500 crore" and rupees(2e7) == "₹2 crore"
    assert rupees(5045759.99) == "₹50,45,760 (about ₹50.46 lakh)" and rupees(43391.16) == "₹43,391"


# ------------------------------------------------------------------------------------------------ 2. Glossary shapes
def test_a_and_how_it_differs_from_b_is_a_side_by_side_card():
    c = cards.glossary_card(bank("What is private equity, and how is it different from venture capital?"))
    assert c["kind"] == "terms" and "| | Private equity | Venture capital |" in c["text"]
    c = cards.glossary_card(bank("What is market capitalisation, and how is it different from enterprise value?"))
    assert "| | Market capitalisation (market cap) | Enterprise value (EV) |" in c["text"]


def test_a_shared_last_word_names_both_terms():
    c = cards.glossary_card(bank("What is the difference between growth and IDCW options?"))
    assert c["kind"] == "terms" and "| | Growth option | IDCW (income distribution cum capital withdrawal) |" in c["text"]
    c = cards.glossary_card(bank("What is the difference between point-to-point and rolling returns?"))
    assert "| | Trailing return | Rolling returns |" in c["text"]


def test_three_or_four_terms_side_by_side():
    c = cards.glossary_card(bank("What is the difference between revenue, EBITDA, operating profit and net profit?"))
    assert c["kind"] == "terms" and c["text"].startswith("Revenue (sales), EBITDA, Operating profit and Net income (net profit, PAT), side by side")
    assert "|---|---|---|---|---|" in c["text"] and len(c["pages"]) == 4
    c = cards.glossary_card(bank("What is the difference between a stock exchange, a broker and a depository?"))
    assert "| | Stock exchange (NSE, BSE) | Broker and trading account | Depository |" in c["text"]


@pytest.mark.parametrize("q", [
    bank("Compare gold ETFs, gold funds and sovereign gold bonds."),          # gold funds and SGBs are not Glossary entries: no half card
    bank("Compare PPF, EPF, NPS and ELSS on return, lock-in and tax."),
    bank("What is compounding, explained with a simple example?"),            # an example asked for; the Glossary entry keeps none
    bank("What is a mutual fund, and how is it different from buying stocks directly?"),
    "Compare TCS, Infosys and HCL Tech",                                       # companies are not Glossary entries
])
def test_no_glossary_card_when_part_of_the_question_is_not_in_the_glossary(q):
    assert cards.glossary_card(q) is None


# ------------------------------------------------------------------------------------------------ 3. company comparisons by theme
def test_a_comparison_on_named_themes_takes_the_report_measures_in_the_order_asked():
    a = cards.figures_ask(bank("Compare TCS, Infosys and HCL Tech on growth, margins and valuation."), NAMES, SYMBOLS)
    assert a.symbols == ["TCS", "INFY", "HCLTECH"] and a.compare
    assert a.metrics == ["revenue_cagr_5y", "profit_cagr_5y", "operating_margin", "net_margin", "pe", "pb", "ev_ebitda"]
    a = cards.figures_ask(bank("What were HDFC Bank's revenue and profit growth over the last five years?"), NAMES, SYMBOLS)
    assert a.symbols == ["HDFCBANK"] and a.metrics == ["revenue_cagr_5y", "profit_cagr_5y"]


def test_a_theme_finlit_does_not_carry_gets_no_card():
    assert cards.figures_ask(bank("Compare HDFC Bank, ICICI Bank and Axis Bank on margin, ROA and asset quality."), NAMES, SYMBOLS) is None
    assert cards.figures_ask("Compare TCS and Infosys on growth and culture", NAMES, SYMBOLS) is None


def test_a_two_word_name_before_on_is_the_company():
    assert sorted(C.find("Compare TCS, Infosys and HCL Tech on growth", NAMES, SYMBOLS, limit=3)) == ["HCLTECH", "INFY", "TCS"]


async def test_a_theme_measure_blank_for_one_company_is_left_out_and_named():
    full = dict(revenue_cagr_5y=(10.22, "%", "5Y"), profit_cagr_5y=(8.7, "%", "5Y"), operating_margin=(25.83, "%", "TTM"), net_margin=(17.92, "%", "TTM"),
                pe=(17.49, "x", "TTM"), pb=(7.59, "x", "TTM"), ev_ebitda=(11.88, "x", "TTM"))
    bankish = {k: v for k, v in full.items() if k != "ev_ebitda"}
    gw = FakeGateway({"/api/stocks/TCS": stock("Tata Consultancy Services Ltd"), "/api/stocks/HDFCBANK": stock("HDFC Bank Ltd", 980.0, 1348510.0),
                      "/api/stocks/TCS/ratios": ratios(**full), "/api/stocks/HDFCBANK/ratios": ratios(**bankish)})
    a = cards.figures_ask("Compare TCS and HDFC Bank on growth and valuation", NAMES, SYMBOLS)
    rows = [await cards.company_figures(gw, s, a.metrics) for s in a.symbols]
    kept = cards.settle(a, rows)
    assert kept.metrics == ["revenue_cagr_5y", "profit_cagr_5y", "pe", "pb"] and kept.dropped == ("ev_ebitda",)
    c = cards.figures_card(rows, kept)
    assert "EV/EBITDA" not in c["text"].split("Not shown")[0] and "Not shown: ev ebitda (FinLit's report has no figure for HDFCBANK)." in c["text"]
    only = cards.figures_ask("Compare TCS and HDFC Bank on valuation", NAMES, SYMBOLS)
    gw2 = FakeGateway({"/api/stocks/TCS": stock("Tata Consultancy Services Ltd"), "/api/stocks/HDFCBANK": stock("HDFC Bank Ltd", 980.0, 1348510.0),
                       "/api/stocks/TCS/ratios": ratios(**full), "/api/stocks/HDFCBANK/ratios": ratios(revenue_cagr_5y=(22.08, "%", "5Y"))})
    rows2 = [await cards.company_figures(gw2, s, only.metrics) for s in only.symbols]
    assert cards.settle(only, rows2) is None, "a theme with no measure left for every company: no card"


# ------------------------------------------------------------------------------------------------ 4. India economy wording
def test_economy_wording_from_the_bank():
    assert cards.economy_ask(bank("What was India's industrial production (IIP) growth last month?")) == ["iip"]
    assert cards.economy_ask(bank("What is India's unemployment rate in the latest labour force survey?")) == ["unemployment"]
    assert cards.economy_ask(bank("What was India's GDP growth last quarter, and what drove it?")) == []      # a reason asked: written answer
    assert cards.economy_ask("How big is India's growth?") == []


# ------------------------------------------------------------------------------------------------ 5. through the API
@pg
async def test_a_calculation_card_needs_no_model(app, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ASK_CARDS", "on")
    m = await signed_in(app, "calc843@example.com", plan="gold")
    r, ev = await ask(m, "What is the EMI on a ₹50 lakh loan at 8.5% for 20 years?")
    text = "".join(d["text"] for e, d in ev if e == "text")
    done = next(d for e, d in ev if e == "done")
    assert r.status_code == 200 and done["engine"] == "card" and done["card"] == "calc"
    assert text.startswith("The EMI on a loan of ₹50 lakh at 8.5% a year for 20 years is about ₹43,391 a month.")


# ------------------------------------------------------------------------------------------------ 6. Glossary entries the bank asked for (20 Dec)
# The bank asked for these terms and the Glossary lacked them, so the questions went to the written answer. Each entry now answers its question.
@pytest.mark.parametrize("question,ids", [
    ("What is the time value of money?", ["time-value-of-money"]),
    ("What is the 50/30/20 budgeting rule?", ["50-30-20-budgeting-rule"]),
    ("What are contango and backwardation?", ["contango", "backwardation"]),
    ("What is the difference between NRE and NRO accounts?", ["nre-account", "nro-account"]),
])
def test_the_new_glossary_entries_answer_their_bank_questions(question, ids):
    assert question in BANK
    c = cards.glossary_card(question)
    assert c is not None and [p["to"] for p in c["pages"]] == [f"/glossary#{i}" for i in ids], question
    assert cards.passes_guard(c) is not None                                          # no advice wording on the card


def test_three_deficits_side_by_side():
    q = "What is the difference between fiscal deficit, revenue deficit and primary deficit?"
    assert q in BANK
    ts = cards.many_terms(q)
    assert [t["id"] for t in ts] == ["fiscal-deficit", "revenue-deficit", "primary-deficit"]
    text = cards.terms_card(*ts)["text"]
    assert "Fiscal deficit = Total expenditure − (Revenue receipts + Non-debt capital receipts)" in text
    assert "Primary deficit = Fiscal deficit − Interest payments" in text


def test_the_worked_examples_are_kept_steps_with_their_result():
    for q, result in (("What is the time value of money?", "**₹1,00,000**"), ("What is the 50/30/20 budgeting rule?", "**₹16,000**")):
        line = next(x for x in cards.glossary_card(q)["text"].splitlines() if x.startswith("- Example: "))
        assert result in line and "['" not in line


def test_what_are_a_and_b_needs_two_glossary_entries_and_a_single_entry_wins():
    assert cards.two_terms("What are contango and backwardation?") is not None
    assert cards.two_terms("What are contango and the weather?") is None              # both must be Glossary entries
    c = cards.glossary_card("What is CPI and WPI?")                                     # one entry of that name: its definition
    assert c is not None and c["kind"] == "define"
    assert cards.glossary_card("What are REITs and InvITs, and how do they pay investors?") is None   # a second question asked: no card
    assert cards.glossary_card("What is value at risk, and what are its limits?") is None


def test_a_reit_and_an_invit_say_what_they_distribute_and_var_its_limits():
    reit, invit, var = (cards.glossary_card(q) for q in ("What is a REIT?", "What is an InvIT?", "What is VaR?"))
    assert "at least 90% of its net distributable cash flows" in reit["text"] and "at least 90% of its net distributable cash flows" in invit["text"]
    assert "says nothing about how large the loss can be" in var["text"]
    assert cards.glossary_card("What is the time value?")["pages"][0]["to"] != "/glossary#time-value-of-money"   # an option's time value is another entry
