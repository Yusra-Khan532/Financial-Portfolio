"""OWN-AI (the coordinator's C5, 27 Dec 2026, from WRITER's 252 not-held list): two data sets FinLit keeps that no no-model answer read. AMFI's
monthly category report (/api/mf/insights) answers which categories took in or lost the most money (MFD-28); the option chain (/api/options/*,
Gold) answers where the highest call and put open interest sit, the put-call ratio and max pain (TRD-08, TRD-09). Figures below are made up."""
import json
import time

import pytest

from finlit.ask import ladder
from test_auth import app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

MF = {"status": "ok", "month": "2026-11", "sourceUrl": "https://portal.amfiindia.com/spages/amnov2026repo.xls", "kpis": {"netFlow": {"value": 41250.4}},
      "groups": [{"key": "equity", "items": [{"name": "Flexi Cap Fund", "netFlow": 8123.0}, {"name": "Small Cap Fund", "netFlow": 4010.5},
                                             {"name": "Sectoral/Thematic Funds", "netFlow": -1200.0}]},
                 {"key": "debt", "items": [{"name": "Liquid Fund", "netFlow": 30111.2}, {"name": "Overnight Fund", "netFlow": -9050.0},
                                           {"name": "Credit Risk Fund", "netFlow": -80.3}, {"name": "Gilt Fund", "netFlow": None}]}]}


def test_the_categories_question_is_asked_and_others_are_not():
    assert ladder.mf_flow_ask("Which categories saw the largest inflows and outflows last month?") == {"side": "both"}
    assert ladder.mf_flow_ask("Which fund categories had the biggest net inflows in November?") == {"side": "in"}
    assert ladder.mf_flow_ask("Which scheme types saw redemptions last month?") == {"side": "out"}
    for q in ("Which sectors saw FII outflows last month?", "Will small cap categories see outflows next month?",
              "Why did liquid fund categories see outflows?", "What is a net inflow in a fund category?", "Which ETF categories saw inflows?",
              "How much did mutual funds take in last month?", ""):
        assert ladder.mf_flow_ask(q) is None, q


def test_the_lines_name_the_largest_in_and_out_with_month_and_source():
    [line] = ladder.mf_flow_lines({"side": "both"}, MF)
    assert line.startswith("- In November 2026, AMFI's monthly report by scheme category shows that the largest net inflows went to Liquid Fund "
                           "(₹30,111 Cr), Flexi Cap Fund (₹8,123 Cr), Small Cap Fund (₹4,010 Cr) and the largest net outflows came from "
                           "Overnight Fund (₹9,050 Cr), Sectoral/Thematic Funds (₹1,200 Cr), Credit Risk Fund (₹80 Cr).")      # no minus: "outflows came from" says it
    assert "net flow across all categories was ₹41,250 Cr" in line and "amnov2026repo.xls" in line and "finlitventures.com/funds/insights" in line
    [only_in] = ladder.mf_flow_lines({"side": "in"}, MF)
    assert "outflows came" not in only_in and "Liquid Fund" in only_in


def test_a_report_not_loaded_says_so_as_a_not_held_line():
    for data in (None, {"status": "empty"}, {"status": "ok", "month": "2026-11", "groups": []}):
        [line] = ladder.mf_flow_lines({"side": "both"}, data)
        assert ladder._NOT_HELD_LINE.match(line), line


ROWS = [{"strike": 25800.0, "ce": {"oi": 120000}, "pe": {"oi": 310000}}, {"strike": 26000.0, "ce": {"oi": 450000}, "pe": {"oi": 200000}},
        {"strike": 26200.0, "ce": {"oi": 450000}, "pe": {"oi": 90000}}, {"strike": 26400.0, "ce": None, "pe": {"oi": None}}]
CHAIN = {"expiry": "2026-12-30", "asOf": "2026-12-27T11:05:00+05:30", "marketOpen": False, "spot": 25921.8, "rows": ROWS,
         "summary": {"pcrOi": 0.6, "maxPain": {"strike": 25900.0}}}


def test_an_index_option_chain_question_is_asked():
    assert ladder.options_ask("Where is the highest call and put open interest for this week's Nifty expiry?") == {"u": "NIFTY", "said": True}
    assert ladder.options_ask("What is the max-pain level for this expiry, and does it matter?") == {"u": "NIFTY", "said": False}
    assert ladder.options_ask("What is the Bank Nifty put-call ratio today?") == {"u": "BANKNIFTY", "said": True}
    assert ladder.options_ask("Show the Sensex option chain") == {"u": "SENSEX", "said": True}
    for q in ("What is max pain?", "Should I buy the 26000 call given the open interest?", "Where will the Nifty settle, given put open interest?",
              "How did the market react to the RBI?", ""):
        assert ladder.options_ask(q) is None, q
    assert ladder.options_ask("What is the PCR of Reliance?", ["RELIANCE"]) is None          # a stock's chain: not this read


def test_the_lines_give_the_strikes_ratio_and_max_pain_with_the_time_read():
    [line] = ladder.options_lines({"u": "NIFTY", "said": True}, CHAIN)
    assert line.startswith("- Nifty 50 options expiring 30 Dec 2026, from FinLit's option chain (Dhan's data, read 27 Dec 2026, 11:05 am IST, market "
                           "closed): the highest call open interest is at the 26,000 strike (450,000) and the highest put open interest at the "
                           "25,800 strike (310,000).")         # a tie goes to the lower strike
    assert "put-call ratio by open interest is 0.60" in line and "Max pain" in line and "25,900" in line and "25,921.80" in line
    assert "does not say where the index will settle" in line
    [unnamed] = ladder.options_lines({"u": "NIFTY", "said": False}, CHAIN)
    assert "(no index was named, so the Nifty 50's nearest expiry)" in unnamed
    assert "Above 1" not in line                                              # the ratio's meaning only when asked what it tells
    [means] = ladder.options_lines(ladder.options_ask("What is the put-call ratio telling us about the Nifty?"), CHAIN)
    assert "0.60. Above 1, more put than call contracts are open. It is a ratio of positions, not a forecast" in means   # the Glossary's words


def test_a_chain_not_read_is_a_not_held_line_with_its_reason():
    [line] = ladder.options_lines({"u": "NIFTY", "said": True}, None, "The option chain is not included in this member's plan")
    assert ladder._NOT_HELD_LINE.match(line) and "not included in this member's plan" in line
    [empty] = ladder.options_lines({"u": "NIFTY", "said": True}, {"expiry": "2026-12-30", "rows": [{"strike": 1.0, "ce": None, "pe": None}]})
    assert ladder._NOT_HELD_LINE.match(empty)


class GW:
    def __init__(self, fail=None):
        self.calls, self.fail = [], fail

    async def json(self, path, params=None, **k):
        self.calls.append((path, dict(params or {})))
        if path.startswith("/api/options/") and self.fail:
            raise self.fail
        if path == "/api/options/expiries":
            return {"expiries": ["2026-12-30", "2027-01-06"]}
        if path == "/api/options/chain":
            return CHAIN
        if path == "/api/mf/insights":
            return MF
        return {"pieces": []}


async def test_the_reads_run_in_the_quick_reads_and_become_lines():
    gw = GW()
    reads = await ladder._quick_reads(gw, "Where is the highest call and put open interest for this week's Nifty expiry?", [], until=time.monotonic() + 5)
    assert ("/api/options/chain", {"u": "NIFTY", "expiry": "2026-12-30"}) in gw.calls
    lines, used = ladder.facts_of(reads, "x")
    assert any("highest call open interest" in x for x in lines) and ("get_option_chain", {"u": "NIFTY"}) in used
    reads = await ladder._quick_reads(GW(), "Which categories saw the largest inflows and outflows last month?", [], until=time.monotonic() + 5)
    lines, used = ladder.facts_of(reads, "x")
    assert any("AMFI's monthly report by scheme category" in x for x in lines) and used[0][0] == "get_mf_category_flows"


async def test_a_plan_without_the_option_chain_gets_the_reason():
    from finlit.mcp.gateway import ToolError
    plan = ToolError("The option chain is part of the Gold plan. It is not included in this member's plan.")
    lines = await ladder.options_read(GW(fail=plan), {"u": "NIFTY", "said": True})
    assert lines == ["- FinLit could not read the Nifty 50 option chain: the option chain is part of the Gold plan, which this member's plan does "
                     "not include; nothing is guessed (finlitventures.com/premium/options)."]


async def test_a_provider_that_does_not_answer_is_never_quoted_to_a_member():
    from finlit.mcp.gateway import ToolError
    for e in (ToolError("Option chain is temporarily unavailable. Please try again shortly."), RuntimeError("Dhan 502 Bad Gateway: upstream")):
        [line] = await ladder.options_read(GW(fail=e), {"u": "NIFTY", "said": True})
        assert line == "- FinLit could not read the Nifty 50 option chain right now; nothing is guessed (finlitventures.com/premium/options)."


def test_the_patterns_are_quick_on_long_input():
    t = time.monotonic()
    for q in ("categories " + "x " * 5000 + "inflows" * 2000, "open interest " * 3000 + "?", "call " * 4000 + "oi"):
        ladder.mf_flow_ask(q), ladder.options_ask(q)
    assert time.monotonic() - t < 3.0



def test_the_member_dates_and_times():
    assert ladder._member_day("2026-12-29") == "29 Dec 2026"
    assert ladder._member_time("2026-12-24T15:30:00+05:30") == "24 Dec 2026, 3:30 pm IST"
    assert ladder._member_time("2026-12-24 09:05") == "24 Dec 2026, 9:05 am IST"


@pytest.mark.integration
async def test_a_member_without_gold_gets_the_plans_line_only(app):  # noqa: F811
    """Through the real member gateway and options.py's own Gold check: a Silver member's answer has no strike, no ratio, no max pain."""
    from finlit.ask.gateway import MemberGateway
    from finlit.auth.routes import cookie_name
    st = app.state.settings
    c = await signed_in(app, "silver2843@example.com", plan="silver")
    me = (await c.get("/api/auth/me")).json()
    gw = MemberGateway(app, "test", "127.0.0.1", cookie_name=cookie_name(st), cookie=c.cookies.get(cookie_name(st)), csrf=me["csrf"], origin="http://test")
    try:
        [line] = await ladder.options_read(gw, ladder.options_ask("Where is the highest call and put open interest for this week's Nifty expiry?"))
    finally:
        await gw.aclose()
    assert ladder._NOT_HELD_LINE.match(line) and "Gold plan" in line, line
    assert not any(w in line for w in ("strike", "put-call ratio", "Max pain", "open interest is"))


def test_a_gold_answer_is_never_served_from_the_cache_to_another_plan():
    """The shared answer cache's key holds the member's plan: the same question on the same page is another entry for Gold and for Free."""
    from finlit.ask import api as ask_api
    body = ask_api.AskIn(question="Where is the highest call and put open interest for this week's Nifty expiry?")
    gold = ask_api.cache_key("m", ask_api.Ctx(user_id="g", plan="gold"), body)
    assert gold != ask_api.cache_key("m", ask_api.Ctx(user_id="f", plan="free"), body)
    assert gold != ask_api.cache_key("m", ask_api.Ctx(user_id="s", plan="silver"), body)
    assert gold == ask_api.cache_key("m", ask_api.Ctx(user_id="g2", plan="gold"), body)        # another Gold member: the same answer
