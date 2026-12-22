"""Task #775 (FinLit AI plan D16): actions from chat, each confirmed by the member with a button, and a clarifying question when a question is ambiguous.

What must hold (the plan's words, docs/finlit-ai/PLAN.md "Never behind", Chat actions):
  1. "add to or remove from a watchlist, set an alert, save a screen, each shown as a button the member confirms": the server proposes (an
     `action` event), never writes the member's lists or alerts itself; the model never sees an action ask; nothing is counted.
  2. "a clarifying question when the question is ambiguous (which company, which period)", answered in one tap (each choice is the question
     again with the doubt removed), only on the first question, never again once `clarified`.
  3. Plan limits respected: an alert outside the plan says which plan has it and offers no button; the site's own routes decide the rest.
  4. CSRF and auth as the site's own routes: the outcome route takes only the member's own proposals, with Origin and CSRF.
  5. Ordinary questions are answered exactly as before (no action, no asking back).
"""
import json
import time
from datetime import date

import pytest

from finlit.ask import actions, clarify, companies


# ------------------------------------------------------------------------------------------------ 1. reading the ask (no model)
@pytest.mark.parametrize("q,kind,what,lst", [
    ("add TCS to my watchlist", "watch_add", "TCS", None),
    ("Add TCS and Infosys to my watchlist", "watch_add", "TCS and Infosys", None),
    ("please put Reliance in my IT watchlist", "watch_add", "Reliance", "IT"),
    ("can you add wipro to the watch list called Tech", "watch_add", "wipro", "Tech"),
    ("add this to my watchlist", "watch_add", "this", None),
    ("remove Wipro from my watchlist", "watch_remove", "Wipro", None),
    ("take HDFC Bank off my banks watchlist", "watch_remove", "HDFC Bank", "banks"),
    ("delete ITC from all my watchlists", "watch_remove", "ITC", None),
])
def test_a_watchlist_ask_is_read_with_its_companies_and_list(q, kind, what, lst):
    i = actions.detect(q)
    assert i and i.kind == kind and i.what == what and i.list_name == lst, (q, i)


@pytest.mark.parametrize("q,metric,op,value", [
    ("alert me when TCS falls below 3,500", "price", "below", 3500),
    ("Notify me if Reliance goes above ₹1,600", "price", "above", 1600),
    ("set an alert for Infosys at 2000", "price", "cross", 2000),
    ("alert me when TCS hits 4000", "price", "cross", 4000),
    ("tell me when ITC's P/E goes below 22", "pe", "below", 22),
    ("alert me if HDFC Bank RSI(14) falls under 30", "rsi14", "below", 30),
    ("alert me if Reliance moves 5% in a day", "move_abs", "above", 5),
    ("notify me when Infosys drops 4% in a day", "change_pct", "below", -4),
    ("tell me when HDFC Bank's results are due", "result_soon", "event", 7),
    ("remind me 3 days before TCS results", "result_soon", "event", 3),
    ("alert me on any new filing by Infosys", "new_filing", "event", None),
    ("alert me when Titan's dividend yield rises above 1.5%", "dividend_yield", "above", 1.5),
])
def test_an_alert_ask_is_read_with_its_measure_side_and_level(q, metric, op, value):
    i = actions.detect(q)
    assert i and i.kind == "alert_set" and (i.metric, i.op, i.value) == (metric, op, value), (q, i)


def test_an_alert_without_a_level_is_marked_missing():
    i = actions.detect("alert me on TCS price")
    assert i and i.metric == "price" and i.missing == ["value"]


@pytest.mark.parametrize("q", [
    "How do I add a stock to my watchlist?", "What is a watchlist?", "Can I set an alert on the P/E?", "How do alerts work?",
    "tell me about TCS", "Tell me the P/E of Reliance", "What is TCS's price?", "Why did TCS fall below 3,500 today?",
    "Show my watchlist", "Which companies on my watchlist reported results?", "Compare TCS and Infosys margins", "Explain ROCE",
    "save money in a fund", "", "a" * 400,
])
def test_an_ordinary_question_is_not_an_action(q):
    assert actions.detect(q) is None, (q, actions.detect(q))


def test_save_this_screen_is_an_ask_with_help_when_no_screen_ran():
    assert actions.detect("save this screen").kind == "screen_save"
    assert actions.detect("Please save these filters").kind == "screen_save"
    assert "Save screen" in actions.SAVE_SCREEN_HELP


def test_the_screen_to_save_comes_from_the_answers_own_screener_call_never_its_words():
    calls = [("get_company_card", {"symbol": "TCS"}),
             ("screen_stocks", {"filters": {"roe": {"min": 20}, "debt_to_equity": {"max": 0.5}}, "cap": "Mid", "sector": "IT - Software",
                                "sort_by": "market_cap", "order": "desc", "limit": 10})]
    s = actions.screen_from_calls(calls)
    assert s["state"] == {"ranges": {"roe": {"min": 20.0}, "debt_to_equity": {"max": 0.5}, "market_cap": {"min": 25000.0, "max": 75000.0}},
                          "sectors": ["IT - Software"], "bands": []}
    assert s["name"].startswith("IT - Software, ROE > 20") and len(s["name"]) <= 40
    assert actions.screen_from_calls([("screen_stocks", {"filters": {}, "sort_by": "pe"})]) is None       # nothing a screen can keep
    assert actions.screen_from_calls([("get_ratios", {"symbol": "TCS"})]) is None
    assert actions.screen_from_calls([("screen_stocks", {"filters": {"roe": {"min": True}, "x;drop": {"min": 1}}})]) is None
    assert actions.screen_from_calls([("screen_stocks", {"filters": {"pe": {"max": 15}}, "index": "NIFTY 50"})])["leftOut"] == ["index"]


def test_the_condition_is_said_in_plain_words_without_advice():
    from finlit.ask import service
    for args in [("price", "below", 3500.0), ("pe", "above", 30.0), ("move_abs", "above", 5.0), ("change_pct", "below", -4.0),
                 ("result_soon", "event", 7.0), ("new_filing", "event", None), ("market_cap", "above", 100000.0)]:
        t = actions.condition_text(*args)
        assert t and not service.ADVICE.search(t), t
    assert actions.condition_text("price", "below", 3500.0) == "the price falls below ₹3,500"
    assert actions.condition_text("market_cap", "above", 100000.0) == "Market cap rises above ₹1,00,000 Cr".replace("1,00,000", "100,000")


# ------------------------------------------------------------------------------------------------ 2. asking back
def test_a_period_that_reads_two_ways_is_asked_with_one_tap_choices():
    d = date(2026, 12, 18)
    c = clarify.period("How has TCS's profit grown this year?", d)
    assert c["question"] == "Which period do you mean?" and len(c["options"]) == 3
    assert c["options"][0]["label"].startswith("Financial year so far (FY27, April 2026 to December)")
    assert c["options"][0]["ask"] == "How has TCS's profit grown in FY27 so far (April 2026 to now)?"
    assert c["options"][1]["ask"] == "How has TCS's profit grown in calendar year 2026 so far (January 2026 to now)?"
    assert c["skip"] == {"label": clarify.SKIP_LABEL, "ask": "How has TCS's profit grown this year?"}
    last = clarify.period("Infosys revenue last year", d)
    assert last["options"][0]["ask"] == "Infosys revenue in FY26 (April 2025 to March 2026)" and "calendar year 2025" in last["options"][1]["ask"]
    assert clarify.period("How has Reliance performed recently?", d)["options"][0]["label"] == "The latest quarter"
    assert clarify.fy_of(date(2027, 3, 31)) == 2027 and clarify.fy_of(date(2027, 4, 1)) == 2028


@pytest.mark.parametrize("q", [
    "How has TCS's profit grown in FY26?", "TCS revenue in the last 3 years", "Infosys results for Q2 this year", "What is a P/E ratio?",
    "What happened this year in the budget?", "TCS profit in 2025", "Reliance revenue over the last 12 months", "How did TCS do in the September quarter?",
])
def test_a_clear_period_or_a_question_without_figures_is_not_asked_back(q):
    assert clarify.period(q, date(2026, 12, 18)) is None, q


TATA = [["TATASTEEL", "Tata Steel Ltd"], ["TMCV", "Tata Motors Ltd"], ["TCS", "Tata Consultancy Services Ltd"], ["TATAPOWER", "Tata Power Company Ltd"],
        ["RELIANCE", "Reliance Industries Ltd"], ["INFY", "Infosys Ltd"], ["WIPRO", "Wipro Ltd"], ["ITC", "ITC Ltd"], ["HDFCBANK", "HDFC Bank Ltd"],
        ["TITAN", "Titan Company Ltd"], ["ADANIPORTS", "Adani Ports and Special Economic Zone Ltd"], ["ADANIGREEN", "Adani Green Energy Ltd"]]


def _index(rows=TATA):
    names, symbols = companies.index_from(rows)
    companies._cache.update(at=time.monotonic(), names=names, symbols=symbols)


class _Pool:
    """No database: names and market values cannot be read, so the index's own order and the symbols are used."""
    def acquire(self):
        raise RuntimeError("no database here")


async def test_a_business_group_is_asked_back_with_its_companies():
    _index()
    c = await clarify.ask_back(None, _Pool(), "tata results", None, date(2026, 12, 18))
    assert c["kind"] == "company" and c["question"] == "Which Tata company do you mean?"
    assert {o["label"] for o in c["options"]} == {"TATASTEEL", "TMCV", "TCS", "TATAPOWER"} or len(c["options"]) == 4
    assert all("tata" not in o["ask"].split()[0].lower() or o["ask"] != "tata results" for o in c["options"])
    assert c["skip"]["ask"] == "tata results"
    assert await clarify.ask_back(None, _Pool(), "tata group companies", None) is None          # about the group itself
    assert await clarify.ask_back(None, _Pool(), "tata steel results", None) is None            # a company named
    assert await clarify.ask_back(None, _Pool(), "tata results", "TATASTEEL") is None           # on Tata Steel's page "tata" is that company
    assert await clarify.ask_back(None, _Pool(), "What is ROCE?", None) is None


async def test_each_choice_names_the_company_so_it_is_never_asked_back_again():
    _index()
    c = await clarify.ask_back(None, _Pool(), "how were adani q2 numbers", None)
    for o in c["options"]:
        assert companies.find(o["ask"], *companies.index_from(TATA)), o


# ------------------------------------------------------------------------------------------------ 3. the endpoint
from test_ask import FakeClient, ask, enable  # noqa: E402
from test_auth import anon, app, signed_in  # noqa: E402,F401
from test_integration import ingested, store  # noqa: E402,F401


async def _companies(app):
    async with app.state.store.pool.acquire() as conn:
        for sym, name in TATA:
            await conn.execute("INSERT INTO companies (symbol, name) VALUES ($1, $2) ON CONFLICT (symbol) DO UPDATE SET name = EXCLUDED.name", sym, name)
    _index()


async def _uid(m):
    return (await m.get("/api/auth/me")).json()["user"]["id"]


@pytest.mark.integration
async def test_a_watchlist_ask_is_proposed_with_a_button_without_the_model_and_nothing_changes(app):  # noqa: F811
    await _companies(app)
    client = FakeClient([{"text": ["should never be asked"]}])
    enable(app, client)
    m = await signed_in(app, "act775@example.com", plan="gold")
    before = (await m.get("/api/me/state")).json()["watchlist"]
    r, ev = await ask(m, "add TCS and Wipro to my IT watchlist")
    assert r.status_code == 200, r.text
    names = [e for e, _ in ev]
    assert names == ["meta", "text", "action", "done"], names
    act = dict(ev)["action"]
    assert act["kind"] == "watch_add" and act["symbols"] == ["TCS", "WIPRO"] and act["list"] == {"name": "IT"}
    assert act["text"] == "Add Tata Consultancy Services (TCS) and Wipro to your watchlist “IT”?" and act["confirm"] == "Add to watchlist"
    assert act["note"] == actions.NOTE and len(act["id"]) == 32
    done = dict(ev)["done"]
    assert done["counted"] is False and done["engine"] == "action" and done["pages"] == [{"to": "/watchlist", "label": "Open your watchlists"}]
    assert client.calls == []                                                          # the model never saw it
    assert (await m.get("/api/me/state")).json()["watchlist"] == before                # proposed, not done
    assert (await m.get("/api/ask/quota")).json().get("used", 0) == 0                  # not one of the member's questions
    async with app.state.store.pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM ask_actions WHERE id = $1", act["id"])
    assert row["status"] == "proposed" and row["kind"] == "watch_add" and str(row["user_id"]) == await _uid(m)
    # the outcome: only the member's own proposal, with Origin and CSRF (secure_ctx)
    assert (await m.post(f"/api/ask/actions/{act['id']}", json={"outcome": "done"})).status_code == 200
    other = await signed_in(app, "act775b@example.com", plan="gold")
    assert (await other.post(f"/api/ask/actions/{act['id']}", json={"outcome": "cancelled"})).status_code == 404
    bare = await signed_in(app, "act775c@example.com", plan="gold")
    bare.headers.pop("X-CSRF-Token")
    assert (await bare.post(f"/api/ask/actions/{act['id']}", json={"outcome": "cancelled"})).status_code == 403
    assert (await m.post("/api/ask/actions/nothex", json={"outcome": "done"})).status_code == 404
    assert (await m.post(f"/api/ask/actions/{act['id']}", json={"outcome": "deleted"})).status_code == 422
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT status FROM ask_actions WHERE id = $1", act["id"]) == "done"
    for c in (m, other, bare):
        await c.aclose()


@pytest.mark.integration
async def test_the_free_plan_gets_actions_too_but_no_written_answers(app):  # noqa: F811
    await _companies(app)
    enable(app, FakeClient([]))
    m = await signed_in(app, "act775free@example.com")
    r, ev = await ask(m, "remove Wipro from my watchlist")
    assert r.status_code == 200 and dict(ev)["action"]["kind"] == "watch_remove"
    r2, ev2 = await ask(m, "What is ROCE?")                                                # written answers stay on the paid plans: task #771,
    assert r2.status_code == 200 and ev2[-1][1]["engine"] == "finlit-data" and ev2[-1][1]["upgrade"] is True   # FinLit's data, no model
    await m.aclose()


@pytest.mark.integration
async def test_an_alert_is_proposed_with_its_condition_and_outside_the_plan_says_which_plan(app):  # noqa: F811
    await _companies(app)
    client = FakeClient([])
    enable(app, client)
    m = await signed_in(app, "alert775@example.com", plan="gold")
    _, ev = await ask(m, "alert me when TCS falls below 3,500")
    act = dict(ev)["action"]
    assert act["kind"] == "alert_set" and act["alert"] == {"symbol": "TCS", "metric": "price", "op": "below", "value": 3500.0, "channels": ["app"],
                                                           "repeat": "once", "note": "Set from FinLit AI"}
    assert act["text"].startswith("Set an alert on Tata Consultancy Services (TCS): tell you when the price falls below ₹3,500?")
    # the body is exactly what the site's own alert route takes: the panel posts it as it is
    assert (await m.post("/api/alerts", json=act["alert"])).status_code == 201
    assert (await m.post("/api/alerts", json=act["alert"])).status_code == 409           # the route's own duplicate check
    free = await signed_in(app, "alert775f@example.com")
    _, ev = await ask(free, "tell me when ITC's P/E goes below 22")
    assert "action" not in dict(ev) and "part of" in dict(ev)["text"]["text"] and dict(ev)["done"]["pages"] == [{"to": "/plans", "label": "See the plans"}]
    _, ev = await ask(m, "alert me on TCS price")                                           # no level: asked back
    assert "clarify" in dict(ev) and "action" not in dict(ev)
    assert client.calls == []
    await m.aclose()
    await free.aclose()


@pytest.mark.integration
async def test_an_ambiguous_first_question_is_asked_back_once_and_never_counted(app):  # noqa: F811
    await _companies(app)
    client = FakeClient([{"text": ["Tata Steel's results."]}, {"text": ["Both."]}, {"text": ["A follow-up."]}])
    enable(app, client)
    m = await signed_in(app, "clar775@example.com", plan="gold")
    _, ev = await ask(m, "tata results")
    c = dict(ev)["clarify"]
    assert c["kind"] == "company" and len(c["options"]) == 4 and dict(ev)["done"]["engine"] == "clarify" and client.calls == []
    assert (await m.get("/api/ask/quota")).json().get("used", 0) == 0
    _, ev = await ask(m, c["options"][0]["ask"])                                              # one tap: answered
    assert len(client.calls) == 1 and "clarify" not in dict(ev)
    _, ev = await ask(m, "tata results", clarified=True)                                    # "Answer without choosing"
    assert len(client.calls) == 2 and "clarify" not in dict(ev)
    hist = [{"role": "user", "content": "how is tata steel"}, {"role": "assistant", "content": "Tata Steel ..."}]
    _, ev = await ask(m, "and tata results this year?", history=hist)                       # a follow-up has its context
    assert len(client.calls) == 3 and "clarify" not in dict(ev)
    await m.aclose()


@pytest.mark.integration
async def test_an_answer_that_ran_a_screen_offers_to_save_it(app):  # noqa: F811
    await _companies(app)
    client = FakeClient([{"tools": [("screen_stocks", {"filters": {"roe": {"min": 25}}})]}, {"text": ["12 companies have ROE above 25%."]}])
    enable(app, client)
    m = await signed_in(app, "scr775@example.com", plan="gold")
    r, ev = await ask(m, "which companies have ROE above 25%?")
    act = dict(ev)["action"]
    assert act["kind"] == "screen_save" and act["screen"]["state"]["ranges"] == {"roe": {"min": 25.0}}
    assert [e for e, _ in ev].index("action") < [e for e, _ in ev].index("done")
    await m.aclose()


def test_the_table_is_the_members_own_and_goes_with_the_account():
    from pathlib import Path
    sql = (Path(__file__).resolve().parents[1] / "finlit" / "migrations" / "274_ask_actions.sql").read_text()
    assert "REFERENCES users(id) ON DELETE CASCADE" in sql and "question" not in sql.split("CREATE TABLE")[1]
    assert json.dumps(actions.KINDS) and set(actions.KINDS) == {"watch_add", "watch_remove", "alert_set", "screen_save"}


def test_no_rule_runs_long_on_any_input():
    """CodeQL (PR #1754): no pattern may run long on many repeated spaces or words; the question is cut to single spaces first."""
    for q in ["save" + " " * 5000 + "screen", "add " + "a " * 140 + "to my watchlist", "remove " + "x " * 140 + "from", "alert me " + "1 " * 140,
              "set " + "the " * 70 + "alert", "please " * 40 + "add TCS to my watchlist"]:
        # this thread's own CPU time, not the wall clock: a busy CI runner cannot fail it, a slow (polynomial) pattern still does (CI, 21 Dec 2026)
        t = time.thread_time()
        actions.detect(q)
        clarify.period(q, date(2026, 12, 18))
        assert time.thread_time() - t < 0.05, q[:40]
    assert actions.detect("save   this    screen").kind == "screen_save" and actions.detect("add TCS to my watch-list").kind == "watch_add"
