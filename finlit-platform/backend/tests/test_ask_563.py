"""Task #563: FinLit AI's index and USD/INR series and its risk engine (finlit/ask/risk.py, macro step rbi_fx_daily and /api/macro/usdinr/daily).

From the 6 Dec 2026 head-to-head: the AI could not work out a portfolio beta (no Nifty 50 return series) or the Nifty IT vs USD/INR correlation (no
rupee series). What must hold:
  1. The sums are right: checked against figures worked out by hand on series built so the answers are exact (beta 2 and 0, a 50/50 portfolio's
     beta 1, shares of variance 90.91% and 9.09%, the tilted index's beta 0.80), and against numpy on the live site's own closes (prompt N5).
  2. Every result states its lookback, frequency, dates and as-of date; it describes and never suggests weights (no advice words).
  3. The series line up on the dates (or ISO weeks) every series shares; a short history says why; weights are checked.
  4. The daily FBIL rupee series is kept three years back, gently (12 months of the RBI archive a run at most, newest first), and served.
  5. Risk questions are routed to these tools; the tool list stays one fixed list (its hash is recorded in test_ask_sectors.py)."""

import json
import math
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict

import httpx
import numpy as np
import pytest

from finlit import macro
from finlit.ask import risk as K, routing as R, service, tools as T
from finlit.mcp.gateway import ToolError

FIX = Path(__file__).parent / "fixtures" / "ask_risk"
load = lambda n: json.loads((FIX / n).read_text())   # noqa: E731


class Gw:
    def __init__(self, answers: Dict[str, Any]):
        self.answers, self.calls = answers, []

    async def json(self, path, params=None, *, method="GET", body=None, subject="That"):
        self.calls.append((path, dict(params or {})))
        a = self.answers.get(path)
        if a is None:
            raise ToolError(f"{subject} was not found in FinLit's data.")
        return a


async def run(gw, name, args) -> Dict[str, Any]:
    out = await T.run(gw, name, args)
    assert not out["error"], out["text"]
    assert len(out["text"].encode()) <= T.RESULT_CAP
    return json.loads(out["text"])


def weekdays(end: date, n: int):
    out, d = [], end
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return out[::-1]


def prices(rets, start=100.0):
    p = [start]
    for x in rets:
        p.append(p[-1] * (1 + x))
    return p


M = [0.01, -0.01, 0.02, -0.02] * 15          # the benchmark: 60 daily returns, mean 0, sum of squares 0.015
A = [2 * x for x in M]                        # beta 2, correlation 1
B = [0.01, 0.01, -0.01, -0.01] * 15           # covariance with M exactly 0: beta 0
END = date(2026, 12, 4)
DAYS = [d.isoformat() for d in weekdays(END, 61)]


def stock(rets, days=DAYS):
    return {"grain": "daily", "provisionalLastBar": False, "series": {"t": list(days), "c": prices(rets)}}


def index(rets, days=DAYS, name="Nifty 50"):
    return {"name": name, "rows": [{"d": d, "c": c} for d, c in zip(days, prices(rets))]}


def synthetic(**more) -> Gw:
    return Gw({"/api/stocks/AAA/price": stock(A), "/api/stocks/BBB/price": stock(B), "/api/indices/NIF50/history": index(M), **more})


# ------------------------------------------------------------------------------------------------------------------ 1. the sums, by hand

async def test_beta_volatility_and_shares_of_variance_match_the_hand_worked_figures():
    gw = synthetic()
    d = (await run(gw, "portfolio_risk", {"holdings": [{"symbol": "aaa", "weight": 50}, {"symbol": "BBB", "weight": 50}]}))["data"]
    # by hand: var(M) = 0.015 / 59; var(A) = 4 var(M); var(B) = 0.006 / 59; cov(A, B) = 0
    vm, va, vb = 0.015 / 59, 0.06 / 59, 0.006 / 59
    assert d["basis"]["returns"] == 60 and d["basis"]["frequency"] == "daily" and d["basis"]["lookback"] == "1 year"
    assert d["basis"]["from"] == DAYS[0] and d["basis"]["to"] == "2026-12-04" and d["basis"]["asOf"] == "4 Dec 2026"
    h = {x["holding"]: x for x in d["holdings"]}
    assert h["AAA"]["beta"] == 2.0 and h["BBB"]["beta"] == 0.0
    assert h["AAA"]["correlationWithBenchmark"] == 1.0 and h["BBB"]["correlationWithBenchmark"] == 0.0
    assert h["AAA"]["volatilityPct"] == round(math.sqrt(va * 252) * 100, 2) == 50.62
    assert h["BBB"]["volatilityPct"] == round(math.sqrt(vb * 252) * 100, 2) == 16.01
    assert d["benchmark"]["volatilityPct"] == round(math.sqrt(vm * 252) * 100, 2) == 25.31
    # the 50/50 portfolio: beta 0.5 x 2 + 0.5 x 0 = 1; var = 0.25 va + 0.25 vb = 0.0165 / 59
    assert d["portfolio"]["beta"] == 1.0 and d["portfolio"]["betaWorking"] == "0.5 x 2.000 + 0.5 x 0.000 = 1.000"
    assert d["portfolio"]["volatilityPct"] == round(math.sqrt(0.0165 / 59 * 252) * 100, 2) == 26.55
    assert d["portfolio"]["correlationWithBenchmark"] == round(math.sqrt(0.015 / 0.0165), 2) == 0.95
    # shares of variance: 0.25 va / var_p = 0.015 / 0.0165 = 90.91%, and 0.0015 / 0.0165 = 9.09%: they add up to 100
    assert h["AAA"]["shareOfVariancePct"] == 90.91 and h["BBB"]["shareOfVariancePct"] == 9.09
    assert d["correlations"]["labels"] == ["AAA", "BBB", "Nifty 50"] and d["correlations"]["matrix"][0][1] == 0.0
    assert ("/api/stocks/AAA/price", {"range": "1Y"}) in gw.calls and ("/api/indices/NIF50/history", {"years": 1}) in gw.calls


async def test_an_index_with_some_weight_moved_is_compared_before_and_after():
    """The rewritten T4's shape: the Nifty 50 with 10% moved out of AAA (beta 2) into BBB (beta 0): beta 1 - 0.1 x 2 + 0.1 x 0 = 0.80."""
    out = await run(synthetic(), "portfolio_risk", {"holdings": [{"index": "Nifty 50", "weight": 100}],
                                                    "compare_with": [{"index": "NIF50", "weight": 100}, {"symbol": "AAA", "weight": -10}, {"symbol": "BBB", "weight": 10}]})
    d = out["data"]
    assert d["portfolio"]["beta"] == 1.0 and d["compareWith"]["beta"] == 0.8 and d["difference"]["beta"] == -0.2
    # by hand: r = M - 0.1 x 2M + 0.1 B = 0.8 M + 0.1 B; var = 0.64 vm + 0.01 vb
    want = math.sqrt((0.64 * 0.015 + 0.01 * 0.006) / 59 * 252) * 100
    assert d["compareWith"]["volatilityPct"] == round(want, 2)
    assert d["difference"]["volatilityPctPoints"] == round(want - math.sqrt(0.015 / 59 * 252) * 100, 2)
    assert abs(sum(d["compareWith"]["shareOfVariancePct"].values()) - 100) < 0.05
    assert any("Nifty 50 with 5% moved" in n for n in out["notes"])


async def test_weekly_returns_use_each_iso_weeks_last_close():
    days = [d.isoformat() for d in weekdays(date(2026, 12, 4), 400)]
    up = [0.001 * ((i % 7) - 3) for i in range(399)]
    gw = Gw({"/api/stocks/AAA/price": stock(up, days), "/api/indices/NIF50/history": index(up, days)})
    d = (await run(gw, "portfolio_risk", {"holdings": [{"symbol": "AAA", "weight": 100}], "frequency": "weekly"}))["data"]
    assert d["basis"]["frequency"] == "weekly" and d["basis"]["annualised"] == "volatility x square root of 52"
    assert d["basis"]["to"] == "2026-12-04" and d["basis"]["from"] == "2025-12-05" and d["basis"]["returns"] == 52
    assert d["portfolio"]["beta"] == 1.0
    # the week of 29 Dec 2025 to 2 Jan 2026 is ISO week 1 of 2026; its close is Friday's
    wk = K.weekly({"2025-12-26": 1.0, "2025-12-29": 2.0, "2026-01-02": 3.0, "2026-01-05": 4.0})
    assert wk == {(2025, 52): ("2025-12-26", 1.0), (2026, 1): ("2026-01-02", 3.0), (2026, 2): ("2026-01-05", 4.0)}


def test_series_line_up_on_shared_dates_and_returns_span_a_gap():
    a = {"2026-01-01": 100.0, "2026-01-02": 110.0, "2026-01-05": 121.0}
    b = {"2026-01-01": 50.0, "2026-01-05": 60.0}                   # no 2 Jan: the return runs 1 Jan to 5 Jan for both
    dates, lv = K.align([a, b], "daily", 365)
    assert dates == ["2026-01-01", "2026-01-05"] and lv == [[100.0, 121.0], [50.0, 60.0]]
    assert [round(x, 4) for x in K.returns(lv[0])] == [0.21]


# ------------------------------------------------------------------------------------------------------------------ 2. the live site's closes (prompt N5)

async def test_n5_on_the_live_sites_closes_matches_numpy():
    """40% HDFC Bank, 30% Reliance, 30% Infosys against the Nifty 50, 1 year of daily returns, on the live site's closes of 6 Dec 2026."""
    gw = Gw({f"/api/stocks/{s}/price": load(f"price_{s}_1Y.json") for s in ("HDFCBANK", "RELIANCE", "INFY")} | {"/api/indices/NIF50/history": load("index_NIF50_1y.json")})
    w = {"HDFCBANK": 40, "RELIANCE": 30, "INFY": 30}
    d = (await run(gw, "portfolio_risk", {"holdings": [{"symbol": s, "weight": v} for s, v in w.items()]}))["data"]
    # numpy, independently: the dates all four share, simple returns, sample covariance
    series = [{t: c for t, c in zip(load(f"price_{s}_1Y.json")["series"]["t"], load(f"price_{s}_1Y.json")["series"]["c"])} for s in w]
    series.append({r["d"]: r["c"] for r in load("index_NIF50_1y.json")["rows"]})
    common = sorted(set.intersection(*[set(x) for x in series]))
    common = [x for x in common if x >= (date.fromisoformat(common[-1]) - timedelta(days=365)).isoformat()]
    px = np.array([[x[t] for t in common] for x in series])
    rets = px[:, 1:] / px[:, :-1] - 1
    c = np.cov(rets, ddof=1)
    betas = c[:3, 3] / c[3, 3]
    wv = np.array([0.4, 0.3, 0.3])
    var_p = wv @ c[:3, :3] @ wv
    assert d["basis"]["returns"] == rets.shape[1] and d["basis"]["to"] == common[-1] == "2026-12-04"
    assert d["portfolio"]["beta"] == round(float(wv @ betas), 2)
    assert d["portfolio"]["volatilityPct"] == round(float(np.sqrt(var_p * 252) * 100), 2)
    for i, s in enumerate(w):
        h = next(x for x in d["holdings"] if x["holding"] == s)
        assert h["beta"] == round(float(betas[i]), 3)
        assert h["volatilityPct"] == round(float(np.sqrt(c[i, i] * 252) * 100), 2)
        assert h["shareOfVariancePct"] == round(float(wv[i] * (c[:3, :3] @ wv)[i] / var_p * 100), 2)
    assert abs(sum(x["shareOfVariancePct"] for x in d["holdings"]) - 100) < 0.05
    assert d["correlations"]["matrix"][0][1] == round(float(np.corrcoef(rets)[0, 1]), 2)


# ------------------------------------------------------------------------------------------------------------------ 3. index and rupee series (prompt N6)

def fx(rets, days=DAYS):
    return {"code": "USDINR", "name": "US dollar in rupees (FBIL reference rate)", "rows": [{"d": d, "c": c} for d, c in zip(days, prices(rets, 90.0))]}


async def test_market_series_gives_correlation_beta_and_the_basis_for_an_index_and_the_rupee():
    gw = Gw({"/api/indices/NIFIT/history": index(A, name="Nifty IT"), "/api/macro/usdinr/daily": fx(M)})
    out = await run(gw, "get_market_series", {"series": ["Nifty IT", "usd/inr"]})
    d = out["data"]
    assert [s["code"] for s in d["series"]] == ["NIFIT", "USDINR"] and d["series"][1]["series"] == "USD/INR"
    assert d["correlations"]["matrix"] == [[1.0, 1.0], [1.0, 1.0]] and d["series"][1]["betaVsFirst"] == 0.5     # USD/INR moves half as much
    assert d["series"][0]["volatilityPct"] == 50.62 and d["series"][1]["volatilityPct"] == 25.31
    assert d["series"][0]["changePct"] == round((prices(A)[-1] / 100 - 1) * 100, 2)
    assert d["basis"]["says"] == "1 year of daily returns, " + K._day(DAYS[0]) + " to 4 Dec 2026 (60 returns), as of 4 Dec 2026"
    assert out["asOf"] == "2026-12-04" and any("FBIL reference rate" in n for n in out["notes"])
    assert ("/api/macro/usdinr/daily", {"years": 1}) in gw.calls


async def test_levels_are_listed_only_when_asked_and_capped():
    gw = Gw({"/api/indices/NIF50/history": index(M), "/api/indices/NIFBAN/history": index(B, name="Nifty Bank")})
    d = (await run(gw, "get_market_series", {"series": ["NIF50", "bank nifty"], "include_levels": True, "lookback": "6m"}))["data"]
    assert len(d["levels"]["dates"]) == 61 and set(d["levels"]) == {"dates", "Nifty 50", "Nifty Bank"}
    d = (await run(gw, "get_market_series", {"series": ["NIF50", "NIFBAN"]}))["data"]
    assert "levels" not in d


def test_names_map_to_codes_and_an_unknown_name_says_what_is_understood():
    assert [K.series_code(x) for x in ("Nifty 50", "nifty", "NIFTY IT", "Bank Nifty", "Nifty PSU Bank", "sensex", "USD/INR", "rupee", "NIFFMC")] == \
        ["NIF50", "NIF50", "NIFIT", "NIFBAN", "NIFPSUBAN", "SNSXSENSEX", "USDINR", "USDINR", "NIFFMC"]
    with pytest.raises(Exception, match="USDINR"):
        K.series_code("the moon & stars!")


# ------------------------------------------------------------------------------------------------------------------ 4. checks and plain reasons

async def test_weights_are_checked_and_scaled_with_a_note():
    out = await run(synthetic(), "portfolio_risk", {"holdings": [{"symbol": "AAA", "weight": 2}, {"symbol": "BBB", "weight": 2}]})
    assert out["data"]["portfolio"]["beta"] == 1.0 and any("added up to 4%" in n for n in out["notes"])
    bad = await T.run(synthetic(), "portfolio_risk", {"holdings": [{"symbol": "AAA", "weight": 60}, {"symbol": "BBB", "weight": -20}]})
    assert bad["error"] and "must add up to 100" in bad["text"]
    both = await T.run(synthetic(), "portfolio_risk", {"holdings": [{"symbol": "AAA", "index": "NIF50", "weight": 100}]})
    assert both["error"] and "either a symbol" in both["text"]
    fxh = await T.run(synthetic(), "portfolio_risk", {"holdings": [{"index": "USDINR", "weight": 100}]})
    assert fxh["error"] and "also_correlate" in fxh["text"]


async def test_the_members_own_portfolio_is_weighted_by_quantity_times_price():
    state = {"portfolio": {"holdings": [{"symbol": "AAA", "owned": True, "qty": 10}, {"symbol": "BBB", "owned": True, "qty": 15},
                                        {"symbol": "CCC", "owned": False, "qty": 0}]}}
    ov = {"holdings": [{"symbol": "AAA", "price": 150.0}, {"symbol": "BBB", "price": 100.0}, {"symbol": "CCC", "price": 50.0}]}
    gw = synthetic(**{"/api/me/state": state, "/api/portfolio/overview": ov})
    out = await run(gw, "portfolio_risk", {"use_my_portfolio": True})
    h = {x["holding"]: x for x in out["data"]["holdings"]}
    assert h["AAA"]["weightPct"] == 50.0 and h["BBB"]["weightPct"] == 50.0 and "CCC" not in h                # 10 x 150 and 15 x 100
    assert out["data"]["portfolio"]["beta"] == 1.0 and h["AAA"]["shareOfVariancePct"] == 90.91
    assert any("saved quantities x the latest price" in n for n in out["notes"]) and any("Left out" in n and "CCC" in n for n in out["notes"])
    # task #867 (the owner's check of 22 Dec 2026): with no quantities saved, each share is weighted equally and said so (it was "cannot be measured")
    none = await run(synthetic(**{"/api/me/state": {"portfolio": {"holdings": [{"symbol": "AAA", "owned": False}, {"symbol": "BBB"}]}},
                                  "/api/portfolio/overview": ov}), "portfolio_risk", {"use_my_portfolio": True})
    h = {x["holding"]: x for x in none["data"]["holdings"]}
    assert h["AAA"]["weightPct"] == 50.0 and h["BBB"]["weightPct"] == 50.0
    assert any("No quantities are saved" in n and "weighted equally" in n and "not the member's own amounts" in n for n in none["notes"])
    unpriced = await T.run(synthetic(**{"/api/me/state": {"portfolio": {"holdings": [{"symbol": "ZZZ"}]}}, "/api/portfolio/overview": {"holdings": []}}),
                           "portfolio_risk", {"use_my_portfolio": True})
    assert unpriced["error"] and "No prices are held" in unpriced["text"]
    neither = await T.run(synthetic(), "portfolio_risk", {})
    assert neither["error"] and "use_my_portfolio" in neither["text"]


async def test_a_short_history_is_said_never_filled():
    late = DAYS[-30:]
    gw = synthetic(**{"/api/stocks/NEW/price": stock(A[-29:], late)})
    out = await T.run(gw, "portfolio_risk", {"holdings": [{"symbol": "AAA", "weight": 50}, {"symbol": "NEW", "weight": 50}]})
    assert out["error"] and "share only 29 daily returns" in out["text"] and "at least 60" in out["text"] and "NEW" in out["text"]
    missing = await T.run(synthetic(), "portfolio_risk", {"holdings": [{"symbol": "NOPE", "weight": 100}]})
    assert missing["error"] and "NOPE" in missing["text"]


async def test_the_window_starting_late_is_said():
    days = [d.isoformat() for d in weekdays(END, 200)]
    r = [0.001 * ((i % 5) - 2) for i in range(199)]
    gw = Gw({"/api/stocks/AAA/price": stock(r, days), "/api/indices/NIF50/history": index(r, days)})
    out = await run(gw, "portfolio_risk", {"holdings": [{"symbol": "AAA", "weight": 100}]})
    assert any("later than a full 1 year" in n and "AAA (from" in n for n in out["notes"])


async def test_every_result_describes_and_never_advises():
    for name, args in (("portfolio_risk", {"holdings": [{"symbol": "AAA", "weight": 50}, {"symbol": "BBB", "weight": 50}], "also_correlate": ["NIF50"]}),
                       ("get_market_series", {"series": ["NIF50"]})):
        out = await T.run(synthetic(), name, args)
        assert not out["error"]
        assert not service.ADVICE.search(out["text"]), service.ADVICE.search(out["text"])
        assert "not a suggestion of weights" in out["text"] and '"lookback":"1 year"' in out["text"] and '"frequency":"daily"' in out["text"]
        assert '"asOf":"2026-12-04"' in out["text"]
    for t in K.TOOLS:
        assert not service.ADVICE.search(t.description)


# ------------------------------------------------------------------------------------------------------------------ 5. routing and the tool list

@pytest.mark.parametrize("q", ["What is the weighted beta of a 40/30/30 HDFC Bank, Reliance, Infosys portfolio against the Nifty 50?",
                               "What is the correlation between Nifty IT and USD/INR over the last year?",
                               "Move 5% from TCS, Infosys and HCLTech equally into SBI, Bank of Baroda and PNB equally. Using 1-year weekly returns, "
                               "how do beta and volatility change? Show the inputs.", "how volatile is my portfolio?"])
def test_risk_questions_are_routed_to_the_risk_tools(q):
    kinds = R.classify(q)
    assert "risk" in kinds and "concept" not in kinds
    assert "portfolio_risk" in R.note(kinds) and "never from memory" in R.note(kinds)


def test_a_question_for_a_meaning_stays_a_concept():
    assert R.classify("what is beta?") == ["concept"] and R.classify("TCS ROE") == []


def test_the_risk_patterns_stay_fast_on_long_runs_of_digits():
    import time
    # this thread's own CPU time, not the wall clock: a busy CI runner cannot fail it, a slow (polynomial) pattern still does (CI, 21 Dec 2026)
    t = time.thread_time()
    R.classify("beta " + "0" * 50_000 + " x")
    assert time.thread_time() - t < 1.0
    assert "risk" in R.classify("beta of a 60 / 40 split") and "risk" in R.classify("volatility of 50 % in NIFBEES")


def test_the_two_tools_are_in_the_one_fixed_list_with_labels():
    names = [d["name"] for d in T.definitions()]
    assert names[-3:] == ["get_market_series", "portfolio_risk", "read_finlit_page"] and len(names) == len(set(names))   # task #614: the page reader after them; WRITER PR 2: no web search after it
    assert T.label("portfolio_risk", {}) == "Working out the portfolio's risk" and T.label("get_market_series", {}) == "Reading index and rupee prices"


# ------------------------------------------------------------------------------------------------------------------ 6. the daily rupee series

def test_the_months_to_read_newest_first_only_what_is_missing():
    today = date(2026, 12, 6)
    todo = macro.fx_daily_months({}, today)
    assert todo[0] == (date(2026, 12, 1), today) and todo[-1][0] == date(2023, 11, 1) and len(todo) == 38      # 1,130 days back: 2 Nov 2023
    full = {date(2026, 11, d): 90.0 for d in range(1, 28)} | {date(2026, 10, d): 90.0 for d in (1, 2, 3)}     # Oct: too few days
    todo = macro.fx_daily_months(full, today)
    assert (date(2026, 11, 1), date(2026, 11, 30)) not in todo and (date(2026, 10, 1), date(2026, 10, 31)) in todo and todo[0][0] == date(2026, 12, 1)
    early = {date(2026, 11, d): 90.0 for d in range(1, 20)}                     # read before November ended: read again once
    assert (date(2026, 11, 1), date(2026, 11, 30)) in macro.fx_daily_months(early, today)


def month_archive(counter):
    """rbi.org.in's Reference Rate Archive as the step sees it: the form (GET), and for the dates posted one USD row a weekday (POST)."""
    form = '<form><input type="hidden" name="__VIEWSTATE" value="vs" /><input type="hidden" name="__VIEWSTATEGENERATOR" value="g" /><input type="hidden" name="__EVENTVALIDATION" value="ev" /></form>'

    def handler(req):
        if "ReferenceRateArchive" not in str(req.url):
            return httpx.Response(404)
        if req.method == "GET":
            return httpx.Response(200, text=form)
        q = dict(x.split("=", 1) for x in req.content.decode().split("&"))
        a, b = [date(int(v[-4:]), int(v[3:5]), int(v[:2])) for v in (q["txtFromDate"].replace("%2F", "/"), q["txtToDate"].replace("%2F", "/"))]
        counter.append((a, b))
        rows, d = [], a
        while d <= b:
            if d.weekday() < 5:
                rows.append(f"<tr><td>{d:%d/%m/%Y}</td><td>{80 + d.toordinal() % 100 / 10:.4f}</td></tr>")
            d += timedelta(days=1)
        return httpx.Response(200, text="<table>" + "".join(rows) + "</table>")
    return httpx.MockTransport(handler)


@pytest.mark.integration
async def test_the_daily_step_fills_three_years_twelve_months_a_run_and_the_route_serves_it(mstore, monkeypatch):
    monkeypatch.setattr(macro, "PAUSE", 0)
    asked: list = []
    today = date(2026, 12, 4)
    res = await macro.refresh(mstore, transport=month_archive(asked), today=today, only=["rbi_fx_daily"])
    step = res["steps"]["rbi_fx_daily"]
    assert step["status"] == "ok" and step["months_read"] == 12 and step["months_left"] == 27, step
    assert asked[0] == (date(2026, 12, 1), today) and asked[-1][0] == date(2026, 1, 1)                    # newest first, 12 months
    for _ in range(3):
        res = await macro.refresh(mstore, transport=month_archive(asked), today=today, only=["rbi_fx_daily"])
    assert res["steps"]["rbi_fx_daily"]["months_left"] == 0
    asked.clear()
    res = await macro.refresh(mstore, transport=month_archive(asked), today=today, only=["rbi_fx_daily"])
    assert asked == [(date(2026, 12, 1), today)]                                                          # filled: only the month in progress
    async with mstore.pool.acquire() as conn:
        n = await conn.fetchval("SELECT count(*) FROM macro_points WHERE series = 'usdinr_fbil'")
        await conn.execute("INSERT INTO macro_points (series, d, v) VALUES ('usdinr_d', $1, 91.2345)", date(2026, 12, 4))
        assert await conn.fetchval("SELECT count(*) FROM macro_points WHERE series LIKE 'usdinr_d%'") == 1   # the macro page's daily card is untouched
    assert n > 700
    broken = await macro.refresh(mstore, transport=httpx.MockTransport(lambda r: httpx.Response(503)), today=today, only=["rbi_fx_daily"])
    assert broken["steps"]["rbi_fx_daily"]["status"] == "failed"

    from finlit.api import create_app
    from finlit.config import Settings
    s = Settings(finedge_api_key="t", finedge_mode="fixtures", database_url="x", redis_url="redis://localhost:6379/15")
    app = create_app(s, store=mstore)
    monkeypatch.setattr(macro, "datetime", type("FixedDT", (macro.datetime,), {"now": classmethod(lambda cls, tz=None: macro.datetime(2026, 12, 6, 12, tzinfo=tz))}))
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api:
            r = await api.get("/api/macro/usdinr/daily", params={"years": 1})
            assert r.status_code == 200 and "max-age" in r.headers["cache-control"]
            b = r.json()
            assert b["code"] == "USDINR" and b["to"] == "2026-12-04" and b["rows"][-1] == {"d": "2026-12-04", "c": 91.2345}   # the home page's reading wins
            assert b["from"] >= "2025-12-04" and 240 <= len(b["rows"]) <= 270 and "FBIL" in b["source"]
            assert all(date.fromisoformat(x["d"]).weekday() < 5 for x in b["rows"])
            assert len((await api.get("/api/macro/usdinr/daily", params={"years": 3})).json()["rows"]) > 700
            assert (await api.get("/api/macro/usdinr/daily", params={"years": 9})).status_code == 422


@pytest.mark.integration
async def test_the_rupee_route_says_it_is_being_filled_when_empty(mstore):
    from finlit.api import create_app
    from finlit.config import Settings
    app = create_app(Settings(finedge_api_key="t", finedge_mode="fixtures", database_url="x", redis_url="redis://localhost:6379/15"), store=mstore)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api:
            r = await api.get("/api/macro/usdinr/daily")
            assert r.status_code == 503 and "being filled" in r.json()["detail"]


@pytest.fixture
async def mstore():
    import os
    from finlit.config import Settings
    from finlit.store import Store
    s = Settings(finedge_api_key="t", finedge_mode="fixtures", database_url=os.getenv("TEST_DATABASE_URL", "postgresql://finlit:finlit@localhost:5432/finlit_test"),
                 redis_url=os.getenv("TEST_REDIS_URL", "redis://localhost:6379/15"))
    try:
        st = await Store.connect(s)
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"postgres/redis not available: {exc}")
    async with st.pool.acquire() as conn:
        await conn.execute("DROP TABLE IF EXISTS macro_points, macro_meta, schema_migrations CASCADE")
    await st.redis.flushdb()
    await st.migrate()
    yield st
    await st.close()


async def test_the_members_own_portfolio_is_measured_on_up_to_25_shares():
    # task #867 (the owner's check of 22 Dec 2026): the member's own portfolio is no longer cut to 12 shares
    syms = [f"S{i:02d}" for i in range(30)]
    state = {"portfolio": {"holdings": [{"symbol": s, "owned": True, "qty": 30 - i} for i, s in enumerate(syms)]}}
    ov = {"holdings": [{"symbol": s, "price": 100.0} for s in syms]}
    routes = {"/api/me/state": state, "/api/portfolio/overview": ov, **{f"/api/stocks/{s}/price": stock(A, DAYS) for s in syms}}
    out = await run(synthetic(**routes), "portfolio_risk", {"use_my_portfolio": True})
    held = [x["holding"] for x in out["data"]["holdings"]]
    assert len(held) == K.MY_MAX_HOLDINGS == 25 and held[0] == "S00" and "S29" not in held
    assert any("The 25 largest of the 30 holdings by value" in n for n in out["notes"])
    many = await T.run(synthetic(), "portfolio_risk", {"holdings": [{"symbol": s, "weight": 100 / 13} for s in syms[:13]]})
    assert many["error"] and "At most 12 shares" in many["text"]                          # weights given by hand: the limit is as before


def test_an_equal_mix_is_said_in_the_answer_and_gets_no_stance():
    # task #867 (the coordinator's conditions, 22 Dec 2026): the label in the answer itself, and no "Stance:" line
    import inspect
    from finlit.ask import api
    reads = [("portfolio_risk", {"use_my_portfolio": True}, json.dumps({"notes": ["No quantities are saved in the member's Equity portfolio, so each "
                                                                                  "of its 5 shares is weighted equally."]}))]
    text = "Your portfolio's beta is 0.92 against the Nifty 50.\n- TCS has the highest volatility\n\n**Stance: Mixed (moderate risk).**\nIt moves less than the market."
    out = K.equal_mix_said(text, reads)
    assert out.split("\n")[2] == K.EQUAL_LABEL and "Stance" not in out and out.endswith("It moves less than the market.")
    said = "With equal weights, your portfolio's beta is 0.92.\n**Stance: Mixed.**"
    assert K.equal_mix_said(said, reads) == "With equal weights, your portfolio's beta is 0.92."      # said already: no second label
    weighted = [("portfolio_risk", {"use_my_portfolio": True}, json.dumps({"notes": ["Weights are the member's saved quantities x the latest price."]}))]
    assert K.equal_mix_said(text, weighted) == text and K.equal_mix_said(text, []) == text
    assert "risk.equal_mix_said(result[\"text\"]" in inspect.getsource(api)
