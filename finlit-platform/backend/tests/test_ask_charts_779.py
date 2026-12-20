"""Task #779 (FinLit AI plan D17): charts in answers, drawn from the figures the answer's tools returned, never from the model's words.

What must hold (the plan's words, docs/finlit-ai/PLAN.md "Never behind", Chat actions: "charts drawn from the answer's own data"; D17: "a chart
drawn from the figures the answer read (never from the model's words), with its source"):
  1. Every value of a chart is a value of a tool result the answer read, in its period, and a gap stays a gap (null).
  2. Each chart carries its source and date (the tool's own source and asOf) and the company page.
  3. The question decides which chart comes first; at most two; nothing drawn from fewer than three figures, from an error, or from the words.
  4. The `charts` event comes before `done`, also for an answer repeated from the cache.
"""
import json

from finlit.ask import charts
from finlit.mcp.server import envelope
from finlit.mcp.tools import Out


def text(name, data, as_of="2026-09-30", source=None):
    return json.dumps(envelope(name, Out(data, as_of=as_of, source=source, routes=["/api/stocks/TCS/financials"]), [], 12_000))


FIN = {"symbol": "TCS", "period": "quarterly", "unit": "Cr", "statementBasis": "consolidated",
       "profitAndLoss": {"periods": ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"], "periodEnds": [],
                         "rows": {"revenue": [64259, 65361, 64479, 63437, 65799], "net_profit": [12075, 10657, 12224, 12760, None], "eps": [33.4, 29.5, 33.8, 35.3, 36.0]}}}
PX = {"symbol": "TCS", "interval": "daily", "from": "2026-06-01", "to": "2026-12-17",
      "prices": [{"date": f"2026-{6 + i // 30:02d}-{1 + i % 28:02d}", "close": 3000 + i} for i in range(140)]}
RAT = {"symbol": "TCS", "latest": {}, "history": {"periods": ["FY22", "FY23", "FY24", "FY25", "FY26"],
                                                  "rows": {"roe": [43.1, 46.6, 50.7, 52.4, 51.2], "roce": [54.0, 59.1, 64.3, 64.6, 63.0], "opm": [26.0, 24.1, 26.0, 24.6, 24.3]}}}
OWN = {"symbol": "TCS", "unit": "% of shares", "periods": ["Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"],
       "series": {"promoters": [71.77, 71.77, 71.77, 71.77], "fii": [12.4, 12.1, 11.9, 11.5], "dii": [10.9, 11.3, 11.6, 12.0], "public": [4.9, 4.8, 4.7, 4.7]}}


def test_every_value_is_the_tool_results_own_in_its_period_and_a_gap_stays_a_gap():
    c = charts.build([("get_financials", {"symbol": "TCS", "period": "quarterly"}, text("get_financials", FIN))], "TCS quarterly results")
    assert len(c) == 1
    f = c[0]
    assert f["kind"] == "bar" and f["unit"] == "₹ Cr" and f["x"] == FIN["profitAndLoss"]["periods"]
    assert f["series"] == [{"name": "Revenue", "values": [64259.0, 65361.0, 64479.0, 63437.0, 65799.0]},
                           {"name": "Net profit", "values": [12075.0, 10657.0, 12224.0, 12760.0, None]}]
    assert f["title"] == "TCS: Revenue and net profit, quarterly"
    assert f["source"].endswith("financials (consolidated)") and f["asOf"] == "2026-09-30" and f["link"] == "/stocks/TCS"


def test_a_long_price_series_keeps_every_nth_close_and_the_last_and_says_so():
    c = charts.build([("get_price_history", {"symbol": "TCS", "days": 200}, text("get_price_history", PX, "2026-12-17"))], "how has TCS's price moved?")[0]
    closes = c["series"][0]["values"]
    assert len(closes) <= charts.MAX_POINTS + 1 and closes[-1] == 3139.0 and set(closes) <= {3000.0 + i for i in range(140)}
    assert "last close is always shown" in c["note"] and c["unit"] == "₹" and c["asOf"] == "2026-12-17"


def test_the_question_picks_the_first_chart_and_at_most_two_are_drawn():
    reads = [("get_financials", {"symbol": "TCS"}, text("get_financials", FIN)), ("get_price_history", {"symbol": "TCS"}, text("get_price_history", PX)),
             ("get_ratios", {"symbol": "TCS"}, text("get_ratios", RAT)), ("get_shareholding", {"symbol": "TCS"}, text("get_shareholding", OWN))]
    assert [c["id"] for c in charts.build(reads, "why did TCS's share price fall?")][:1] == ["px-TCS"]
    assert [c["id"] for c in charts.build(reads, "TCS promoter holding")][:1] == ["own-TCS"]
    r = charts.build(reads, "TCS operating margin trend")
    assert r[0]["id"] == "ratio-TCS" and [s["name"] for s in r[0]["series"]] == ["Operating margin"]
    assert len(charts.build(reads, "tell me about TCS")) == 2
    own = charts.build(reads, "TCS shareholding")[0]
    assert [s["name"] for s in own["series"]] == ["Promoters", "Foreign institutions (FII)", "Domestic institutions (DII)"]


def test_nothing_is_drawn_from_too_few_figures_an_error_the_words_or_other_tools():
    short = {**FIN, "profitAndLoss": {"periods": ["Jun 2026", "Sep 2026"], "rows": {"revenue": [1, 2]}}}
    gaps = {**FIN, "profitAndLoss": {**FIN["profitAndLoss"], "rows": {"revenue": [None, None, 3, None, 4]}}}
    assert charts.build([("get_financials", {}, text("get_financials", short))], "results") == []
    assert charts.build([("get_financials", {}, text("get_financials", gaps))], "results") == []
    assert charts.build([("get_financials", {}, "The data service took too long to answer.")], "results") == []
    assert charts.build([("get_company_card", {"symbol": "TCS"}, text("get_company_card", {"symbol": "TCS", "returns": [1, 2, 3]}))], "x") == []
    assert charts.build([("get_financials", {}, '{"data": {"profitAndLoss": {"periods": ["a","b","c"], "rows": {"revenue": ["1", true, NaN]}}}}')], "x") == []
    assert charts.build([], "anything") == []


# ------------------------------------------------------------------------------------------------ the endpoint
import pytest  # noqa: E402

from test_ask import FakeClient, ask, enable  # noqa: E402
from test_auth import anon, app, signed_in  # noqa: E402,F401
from test_integration import ingested, store  # noqa: E402,F401


@pytest.mark.integration
async def test_the_charts_event_comes_before_done_from_the_tools_the_answer_ran(app, monkeypatch):  # noqa: F811
    from finlit.ask import tools as T

    async def fake_run(gw, name, args):
        data = {"get_financials": FIN, "get_ratios": RAT}.get(name)
        return {"text": text(name, data), "error": False} if data else {"text": "not here", "error": True}
    monkeypatch.setattr(T, "run", fake_run)
    client = FakeClient([{"tools": [("get_financials", {"symbol": "TCS", "period": "quarterly", "limit": 5})]},
                         {"text": ["TCS's revenue was ₹65,799 Cr in the September 2026 quarter."]}])
    enable(app, client)
    m = await signed_in(app, "chart779@example.com", plan="gold")
    r, ev = await ask(m, "How have TCS's quarterly revenue and profit moved?")
    assert r.status_code == 200, r.text
    names = [e for e, _ in ev]
    assert "charts" in names and names.index("charts") < names.index("done")
    got = dict(ev)["charts"]["charts"]
    assert got[0]["id"] == "fin-TCS-quarterly" and got[0]["series"][0]["values"][-1] == 65799.0
    # the same first question again comes from the cache, with the same charts
    r2, ev2 = await ask(m, "How have TCS's quarterly revenue and profit moved?")
    assert dict(ev2)["meta"]["cached"] is True and dict(ev2)["charts"]["charts"] == got
    await m.aclose()
