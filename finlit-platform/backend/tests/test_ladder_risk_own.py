"""OWN-AI (run 6 of the answer check, 23 Dec 2026, the coordinator's B7): with no model, a portfolio's beta (N-beta) and the correlation of an
index with USD/INR (N-fx) are read from FinLit's own risk tools (task #563), with the working, the window and the source; a share FinLit's list
does not name, or a series too short, said so, never filled; several shares with no weights never given equal weights."""
from __future__ import annotations

import re

import pytest

from finlit.ask import companies, ladder
from test_ask_563 import DAYS, A, B, M, Gw, fx, index, stock

N_BETA = "What is the beta of a portfolio of 40% HDFC Bank, 30% Reliance Industries and 30% Infosys against the Nifty 50?"
N_FX = "What is the correlation between the Nifty IT index and USD/INR over the last year?"
NAMES = {"hdfc bank": "HDFCBANK", "reliance industries": "RELIANCE", "infosys": "INFY", "aaa": "AAA", "bbb": "BBB"}


@pytest.fixture(autouse=True)
def names(monkeypatch):
    async def named_in(gw, words, limit=2, skip=None):
        hit = NAMES.get(words.strip().lower())
        return [hit] if hit else []
    monkeypatch.setattr(companies, "named_in", named_in)


def test_what_the_risk_tools_are_asked():
    assert ladder.risk_ask(N_BETA) == {"kind": "beta", "weights": [(40.0, "HDFC Bank"), (30.0, "Reliance Industries"), (30.0, "Infosys")],
                                       "benchmark": "NIF50", "lookback": "1y"}
    assert ladder.risk_ask(N_FX) == {"kind": "corr", "series": ["NIFIT", "USDINR"], "lookback": "1y"}
    assert ladder.risk_ask("How correlated is USD/INR with the Bank Nifty over 6 months?") is None          # "with" needs "of": no pair read
    assert ladder.risk_ask("What is the correlation of USD/INR with the Nifty Bank over 6 months?") == {
        "kind": "corr", "series": ["NIFBAN", "USDINR"], "lookback": "6m"}
    for q in ("How correlated are Indian stocks with US stocks, gold and bonds?", "Why do correlations rise in a crisis?",
              "What is the beta of a stock against the S&P 500?", "What are smart-beta or factor ETFs (momentum, low volatility, quality)?"):                                       # no series or index FinLit keeps
        assert ladder.risk_ask(q) is None, q


def gw_beta():
    return Gw({"/api/stocks/AAA/price": stock(A), "/api/stocks/BBB/price": stock(B), "/api/indices/NIF50/history": index(M),
               "/api/learn/pieces": {"pieces": []}})


async def test_n_beta_gives_the_portfolios_beta_with_its_working_window_and_source():
    lines = await ladder.risk_read(gw_beta(), ladder.risk_ask("Beta of a portfolio of 50% AAA and 50% BBB against the Nifty 50?"), [])
    assert lines[0].startswith("- Beta of the portfolio (50% AAA, 50% BBB) against the Nifty 50: 1.0, worked as 0.5 x 2.000 + 0.5 x 0.000 = 1.000 "
                               "(1 year of daily returns, ")
    assert "(60 returns), as of 4 Dec 2026" in lines[0] and "finlitventures.com/stocks/AAA" in lines[0]
    assert lines[1] == ("- Each holding's beta against the Nifty 50: AAA 2.0 (volatility 50.62% a year, 90.91% of the portfolio's variance); "
                        "BBB 0.0 (volatility 16.01% a year, 9.09% of the portfolio's variance).")
    assert "26.55% a year, correlation with the Nifty 50 0.95; the Nifty 50's own volatility 25.31% a year" in lines[2]
    assert "not a forecast and not a suggestion of weights" in lines[3]


async def test_a_share_not_named_in_finlits_list_and_several_shares_without_weights_are_never_filled():
    assert await ladder.risk_read(gw_beta(), ladder.risk_ask("Beta of 60% AAA and 40% Zedcorp against the Nifty 50?"), []) == [
        "- FinLit's list of companies does not name \"Zedcorp\", so the portfolio's beta is not worked out."]
    assert await ladder.risk_read(gw_beta(), ladder.risk_ask("What is the beta of AAA and BBB?"), ["AAA", "BBB"]) == []
    one = await ladder.risk_read(gw_beta(), ladder.risk_ask("What is the beta of AAA?"), ["AAA"])
    assert one[0].startswith("- Beta of AAA against the Nifty 50: 2.0, worked as 1 x 2.000 = 2.000")


async def test_n_fx_gives_the_correlation_with_the_window_and_the_rupees_timing():
    gw = Gw({"/api/indices/NIFIT/history": index(A, name="Nifty IT"), "/api/macro/usdinr/daily": fx(M)})
    lines = await ladder.risk_read(gw, ladder.risk_ask(N_FX), [])
    assert lines[0].startswith("- Correlation of the Nifty IT's daily returns with USD/INR's: 1.0 (1 year of daily returns, ")
    assert "volatility 50.62% a year" in lines[1] and "USD/INR's beta against the Nifty IT 0.5" in lines[1]
    assert "FBIL reference rate, set at about 1:30 pm IST" in lines[2] and "not a forecast" in lines[2]
    short = Gw({"/api/indices/NIFIT/history": index(A[:10], days=DAYS[:11], name="Nifty IT"),
                "/api/macro/usdinr/daily": fx(M)})
    said = await ladder.risk_read(short, ladder.risk_ask(N_FX), [])
    assert said and said[0].startswith("- FinLit's index and USD/INR series: These series share only")          # read, and too short: a finding


async def test_a_failed_load_is_said_as_not_read_right_now_never_as_a_finding():
    """B7's dry run (the coordinator's (D)): N-fx with the index not loadable read as if FinLit had found something."""
    gw = Gw({"/api/macro/usdinr/daily": fx(M)})                                       # the Nifty IT history cannot be read
    said = await ladder.risk_read(gw, ladder.risk_ask(N_FX), [])
    assert said == ["- FinLit could not read the index and USD/INR series right now, so this is not worked out; nothing is guessed. Ask again in "
                    "a few minutes."]
    gw = Gw({"/api/indices/NIF50/history": index(M)})                                 # no share prices
    said = await ladder.risk_read(gw, ladder.risk_ask("What is the beta of AAA?"), ["AAA"])
    assert said[0].startswith("- FinLit could not read the share and index prices right now")


async def test_with_no_model_n_fx_is_answered_from_the_risk_tool_first():
    gw = Gw({"/api/indices/NIFIT/history": index(A, name="Nifty IT"), "/api/macro/usdinr/daily": fx(M), "/api/learn/pieces": {"pieces": []}})
    got = await ladder.no_model(gw, N_FX, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data" and "Correlation of the Nifty IT's daily returns with USD/INR's: 1.0" in got["text"], got["text"]


# ------------------------------------------------------------------------------------------------ CodeQL (23 Dec 2026): linear on any input
_OLD_WEIGHT_END = re.compile(r" (?:and|plus|&)$| (?:and|plus|&) .*$| against .*$| versus .*$| vs\.? .*$| relative to .*$", re.I)
_OLD_SERIES_END = re.compile(r" (?:index|over|in|during|for|since|across|from|this|last|past)\b.*$", re.I)


@pytest.mark.parametrize("name", ["Reliance", "HDFC Bank and 30% Infosys", "TCS plus 20% ITC", "Infosys & 10% Wipro", "ITC and", "Wipro &",
                                  "HDFC Bank against the Nifty 50", "SBI versus Sensex", "SBI vs. Nifty Bank", "TCS vs Nifty IT",
                                  "Infosys relative to the Nifty 50", "Andhra Paper", "Sandur Manganese", "M&M", "Bharti Airtel overall"])
def test_the_weighted_names_cut_is_the_old_patterns_cut_on_one_line(name):
    assert ladder._cut(ladder._WEIGHT_CUT, name) == _OLD_WEIGHT_END.sub("", name)


@pytest.mark.parametrize("name", ["Nifty 50", "Nifty 50 index over the last year", "gold over 3 years", "USD/INR in 2026", "Sensex since March",
                                  "Nifty Bank this year", "crude oil for the past year", "Nifty Midcap 150 across years", "Nifty IT from 2024", "Indigo"])
def test_the_series_names_cut_is_the_old_patterns_cut_on_one_line(name):
    assert ladder._cut(ladder._SERIES_CUT, name) == _OLD_SERIES_END.sub("", name)


@pytest.mark.parametrize("rx, unit", [(ladder._WEIGHT_CUT, " & "), (ladder._WEIGHT_CUT, " and"), (ladder._SERIES_CUT, " over")])
def test_the_cuts_are_linear_on_many_repetitions_of_a_separator_that_the_old_patterns_took_quadratic_time_on(rx, unit):
    import time
    text = unit * 20000 + "\nx"                       # the old ".*$" failed at the line break and rescanned from every separator: seconds here
    t = time.perf_counter()
    for _ in range(5):
        ladder._cut(rx, text)
    assert time.perf_counter() - t < 0.05
    t = time.perf_counter()
    for _ in range(20):
        ladder.risk_ask("What is the beta of 10% Reliance" + unit * 5000)       # and the whole parse, past the scan cap and at it
        ladder.risk_ask(("What is the beta of 10% Reliance" + unit * 5000)[:ladder.RISK_SCAN])
    assert time.perf_counter() - t < 0.5
