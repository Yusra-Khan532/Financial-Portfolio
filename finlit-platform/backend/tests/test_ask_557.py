"""Task #557 (the 6 Dec FinLit vs Multibagg head-to-head, prompt Q5): "Asked for Reliance's FY21-FY26 EPS CAGR adjusted for the 2024 1:1 bonus,
FinLit AI took FY21 EPS of Rs 36.33 (already bonus-adjusted in FinLit's annual financials) and halved it again to Rs 18.17, giving 26.9%."

What should happen: the financials tool says per-share figures are already adjusted for splits and bonuses, the model never re-adjusts them, and
any CAGR is recomputed from the tool's own numbers before the answer is sent (ask/growth.py, ask/api.growth_checked)."""
from types import SimpleNamespace as NS

from finlit.ask import notes, growth, service
from finlit.ask import tools as T
from finlit.mcp.tools import Out
from test_ask import FakeClient, FakeGateway, ask, enable, pg  # noqa: F401
from test_auth import anon, app, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401

Q5 = "What is Reliance Industries' 5-year EPS CAGR from FY21 to FY26, adjusted for the October 2024 1:1 bonus issue? Show the calculation."
# FinLit's annual financials for Reliance on 6 Dec 2026 (/api/stocks/RELIANCE/financials): per-share figures already adjusted for the 2024 bonus.
PERIODS = ["FY19", "FY20", "FY21", "FY22", "FY23", "FY24", "FY25", "FY26"]
EPS = [29.28, 29.1, 36.33, 44.86, 49.29, 51.45, 51.47, 59.69]
FIN = {"profitAndLoss": {"periods": PERIODS, "rows": {"eps": EPS, "revenue": [100, 110, 120, 130, 140, 150, 160, 170],
                                                      "net_profit": [10, 11, -2, 12, 13, 14, 15, 16]}}}
# The answer the head-to-head got: FY21 halved again for the bonus.
WRONG = """**Reliance EPS CAGR, FY21 to FY26 (adjusted for the 1:1 bonus)**
- FY21 EPS: Rs 36.33, adjusted for the 1:1 bonus: Rs 18.17
- FY26 EPS: Rs 59.69
- CAGR = (59.69 / 18.17)^(1/5) - 1 = 26.9%
Stance: Positive"""
RIGHT = """**Reliance EPS CAGR, FY21 to FY26**
FinLit's EPS figures are already adjusted for the October 2024 1:1 bonus, so they are used as they are.
- FY21 EPS: Rs 36.33; FY26 EPS: Rs 59.69
- CAGR = (59.69 / 36.33)^(1/5) - 1 = 10.4% a year"""


def test_the_head_to_head_answer_is_caught_and_worked_out_from_the_tools_figures():
    found = growth.claims(WRONG, Q5)
    assert [(c.metric, c.start, c.end, c.stated) for c in found] == [("eps", 21, 26, 26.9)]
    wrong = growth.problems(found, {"RELIANCE": growth.series(FIN)})
    assert len(wrong) == 1 and wrong[0].first == 36.33 and wrong[0].last == 59.69 and wrong[0].years == 5 and round(wrong[0].right, 1) == 10.4
    note = growth.retry_note(wrong)
    assert "already adjusted for every later split, bonus and rights issue" in note and "never adjusted again" in note
    assert "(59.69 / 36.33)^(1/5) - 1 = 10.4% a year" in note and "The answer said 26.9%" in note and "do not add a stance" in note
    assert growth.correction(wrong).strip().startswith("Checked against FinLit's figures: RELIANCE EPS went from Rs 36.33 in FY21 to Rs 59.69 in FY26")


def test_a_right_or_rounded_figure_and_an_unclear_line_are_left_alone():
    s = {"RELIANCE": growth.series(FIN)}
    assert growth.problems(growth.claims(RIGHT, Q5), s) == []
    assert growth.problems(growth.claims("EPS CAGR FY21-FY26: 10.0%", ""), s) == []                 # within half a point
    assert growth.claims("The CAGR was 12% over the period.", "How has the company done?") == []      # no years, nothing grew: not checked
    assert growth.claims("Revenue and EPS CAGR FY21 to FY26 were 7% and 10%.", "") == []                # two things in one line: not guessed
    # the years from the question when the line does not give them
    assert [(c.start, c.end) for c in growth.claims("The EPS CAGR works out to 18%.", "EPS growth FY2021 to FY2026?")] == [(21, 26)]
    assert len(growth.problems(growth.claims("The EPS CAGR works out to 18%.", "EPS growth FY2021 to FY2026?"), s)) == 1
    # a loss at either end has no CAGR; a year the tool does not hold is not checked
    assert growth.problems(growth.claims("Net profit CAGR FY21 to FY26: 40%", ""), s) == []
    assert growth.problems(growth.claims("EPS CAGR FY16 to FY26: 40%", ""), s) == []


def test_with_two_companies_a_line_is_checked_only_against_the_one_it_names():
    other = growth.series({"profitAndLoss": {"periods": PERIODS, "rows": {"eps": [1, 1, 10, 1, 1, 1, 1, 20]}}})
    both = {"RELIANCE": growth.series(FIN), "TCS": other}
    assert growth.problems(growth.claims("EPS CAGR FY21 to FY26: 26.9%", ""), both) == []           # which company? not guessed
    named = growth.problems(growth.claims("TCS EPS CAGR FY21 to FY26: 30%", ""), both)
    assert len(named) == 1 and named[0].symbol == "TCS" and round(named[0].right, 1) == 14.9


async def test_the_financials_tool_says_per_share_figures_are_already_adjusted():
    route = {"yearly": {"pl": {"periods": PERIODS, "periodEnds": PERIODS, "rows": {"eps": EPS}}}, "unit": "Cr", "meta": {"statement": "consolidated"}}
    out = await T.run(FakeGateway({"/api/stocks/RELIANCE/financials": route}), "get_financials", {"symbol": "RELIANCE", "period": "annual"})
    assert not out["error"]
    assert "Per-share figures (eps) are already adjusted for every later split, bonus and rights issue" in out["text"]
    assert "Never adjust them again for a split or bonus." in out["text"] and '"perShareBasis":"adjusted for every later split, bonus and rights issue"' in out["text"]


def test_the_instructions_say_never_adjust_again_and_how_a_cagr_is_worked_out():
    assert "are already adjusted for every later split, bonus and rights issue" in service.SYSTEM and "Never adjust them again" in service.SYSTEM
    assert "(end / start)^(1 / years) - 1" in service.SYSTEM


def fake_financials(monkeypatch, seen):
    async def handler(gw, a):
        seen.append(a)
        return Out({"symbol": a["symbol"], **FIN})
    monkeypatch.setitem(T.BY_NAME, "get_financials", NS(handler=handler))


@pg
async def test_a_wrong_cagr_is_asked_again_once_and_the_rewrite_is_shown(app, monkeypatch):
    seen = []
    fake_financials(monkeypatch, seen)
    client = FakeClient([{"tools": [("get_financials", {"symbol": "RELIANCE", "period": "annual"})]}, {"text": [WRONG]}, {"text": [RIGHT]}])
    enable(app, client)
    m = await signed_in(app, "g557a@example.com", plan="gold")
    r, ev = await ask(m, Q5)
    assert r.status_code == 200 and len(client.calls) == 3
    retry = client.calls[2]["messages"]
    assert retry[-2] == {"role": "assistant", "content": WRONG} and "(59.69 / 36.33)^(1/5) - 1 = 10.4% a year" in retry[-1]["content"]
    assert retry[-1]["content"].endswith(notes.CLEAN_REWRITE)                         # task #866: the rewrite reads as one finished answer
    assert ("status", {"text": "Checking the growth figures"}) in ev and ("replace", {"text": RIGHT}) in ev and ev[-1][0] == "done"
    assert {"symbol": "RELIANCE", "period": "annual", "limit": 12} in seen
    assert (await m.get("/api/ask/quota")).json()["used"] == 1                     # one question, however many tries


@pg
async def test_a_rewrite_still_off_gets_the_checked_figure_under_it(app, monkeypatch):
    fake_financials(monkeypatch, [])
    client = FakeClient([{"tools": [("get_financials", {"symbol": "RELIANCE", "period": "annual"})]}, {"text": [WRONG]}, {"text": [WRONG]}])
    enable(app, client)
    m = await signed_in(app, "g557b@example.com", plan="gold")
    _, ev = await ask(m, Q5)
    shown = [d["text"] for e, d in ev if e == "replace"][-1]
    # task #961, fix 2: the points whose figure is in no read (18.17 and the wrong 26.9%) are left out, and the checked figure stands under the rest
    assert shown.startswith(WRONG.splitlines()[0]) and "26.9%" not in shown and "Checked against FinLit's figures: RELIANCE EPS went from Rs 36.33 in FY21 to Rs 59.69 in FY26" in shown
    assert "10.4% a year" in shown and ev[-1][0] == "done"


@pg
async def test_an_answer_with_no_growth_rate_is_not_checked(app, monkeypatch):
    seen = []
    fake_financials(monkeypatch, seen)
    client = FakeClient([{"text": ["P/E is the share price divided by earnings per share."]}])
    enable(app, client)
    m = await signed_in(app, "g557c@example.com", plan="gold")
    _, ev = await ask(m, "What is P/E?")
    assert len(client.calls) == 1 and seen == [] and not [e for e, _ in ev if e == "replace"] and ev[-1][0] == "done"
