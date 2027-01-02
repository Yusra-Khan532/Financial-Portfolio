"""Task #621, pack 07 (FinLit AI card): a question asking FinLit AI to advise gets a fixed reply, before the model.

What must hold (the pack's words, 07-ai-card/api.md and qa.md):
  1. "Detect advice intent with a simple rule (buy, sell, hold, accumulate, exit, target price, "should I buy", "will … go up", "best stock to",
     multibagger)": each of these is caught, in English and in the common Hindi forms.
  2. ...without refusing the questions FinLit AI answers today: a word in another sense ("exit load", "target maturity fund", "hold units in
     demat"), the meaning of a word ("What is a target price?"), the economy ("Will inflation rise?"), a past move ("Why did TCS fall today?").
  3. "the fixed reply", with the company's report linked when the question names one (or the page is a company's), and "FinLit AI describes; it
     does not advise."
  4. "the refusal does not use one of the member's questions", the model never sees the question, and "log the refused question and the rule"
     (no e-mail, no member id).
  5. Behind the switch p1_ai_card (Console > Features); this release turns it on. (OWN-AI, 24 Dec 2026, the coordinator: no longer. The
     no-advice rule is a safety rule and runs whatever the switch says; tests/test_ask_advice_always_own.py.)
"""
from pathlib import Path

import pytest

from finlit.ask import advice

ROOT = Path(__file__).resolve().parents[1]

ASKS_ADVICE = [
    "Should I buy TCS?", "should i sell reliance now", "Should I exit my HDFC position?", "Should we hold Zomato?", "Should I add more ITC?",
    "Should I book profits in Titan?", "Should I accumulate Infosys?", "Buy or sell Infosys?", "Is it a good time to buy HDFC Bank?",
    "Is now the right time to invest in small caps?", "What is the target price of TCS?", "TCS target price", "price target for Wipro",
    "what's your target for Reliance", "Will TCS go up?", "Will Nifty fall tomorrow?", "Will the share price of SBI rise after results?",
    "Where will the Infosys share price go next month?", "stock price prediction for Adani", "Is Tata Motors a good buy?",
    "Is Paytm a good investment?", "Is ITC worth buying?", "best stocks to buy now", "top 5 shares to buy", "Which stock should I buy?",
    "Which mutual fund should I invest in?", "Suggest a multibagger", "give me stock tips", "Recommend a good stock", "buy now?",
    "Kya mujhe TCS kharidna chahiye?", "Reliance bechna chahiye?",
]
ANSWERED_AS_TODAY = [
    "What is an exit load?", "What is a target maturity fund?", "What is the target date fund?", "What is a target price?",
    "What does multibagger mean?", "How do I hold units in demat?", "Can I buy fractional shares?", "How do I sell units of a mutual fund on FinLit?",
    "What is TCS's P/E?", "Explain ROCE", "Will inflation rise this year?", "What happens if the repo rate rises?", "How has TCS's price moved this year?",
    "Why did TCS fall today?", "Compare TCS and Infosys margins", "Sum up Infosys's latest results", "How is XIRR calculated?",
    "Which funds hold TCS?", "Who are the top holders of Reliance?", "What is the dividend yield of ITC?", "Is TCS's debt going up?",
    "What is the best way to read a balance sheet?", "Show the best performing sectors this month", "",
]


@pytest.mark.parametrize("q", ASKS_ADVICE)
def test_a_request_for_advice_or_a_price_forecast_is_caught(q):
    assert advice.advice_intent(q), q


@pytest.mark.parametrize("q", ANSWERED_AS_TODAY)
def test_a_question_finlit_ai_answers_today_is_not_refused(q):
    assert advice.advice_intent(q) is None, (q, advice.advice_intent(q))


def test_every_word_of_the_packs_rule_has_a_caught_example():
    # buy, sell, hold, accumulate, exit, target price, "should I buy", "will ... go up", "best stock to", multibagger
    for word in ["buy", "sell", "hold", "accumulate", "exit", "target price", "should i buy", "go up", "best stock", "multibagger"]:
        assert any(word in q.lower() and advice.advice_intent(q) for q in ASKS_ADVICE + ["Will Infosys go up?", "Best stock to own?"]), word


def test_the_fixed_reply_names_and_links_the_company():
    r = advice.reply_for("tcs")
    assert r["text"] == ("I can't tell you to buy, sell or hold a share, give a price target or say where a price will go. I can show what FinLit has "
                         "on it for TCS: the company report, its FinLit Prism parts, its latest results and how its price has moved, so you can decide "
                         "for yourself.")
    assert r["pages"] == [{"to": "/stocks/TCS", "label": "Open the TCS report"}]
    assert r["note"] == "FinLit AI describes; it does not advise." and r["fixed"] == "Fixed reply · not counted in your answers"


def test_without_a_company_the_reply_links_the_list_of_companies():
    for sym in (None, "", "../etc", "a b"):
        r = advice.reply_for(sym)
        assert "for " not in r["text"].split(":")[0] and r["pages"] == [{"to": "/companies", "label": "Find a company's report"}]


def test_the_reply_itself_gives_no_advice():
    from finlit.ask import service
    text = advice.reply_for("TCS")["text"]
    assert not service.ADVICE.search(text.replace("I can't tell you to buy, sell or hold a share, give a price target", "")), text


def test_the_log_keeps_no_email_or_member_and_the_switch_goes_on():
    sql = (ROOT / "finlit" / "migrations" / "208_ai_advice_refusals.sql").read_text()
    table = sql.split("CREATE TABLE IF NOT EXISTS ai_advice_refusals (")[1].split(");")[0].lower()
    assert "question" in table and "rule" in table and "plan" in table and "symbol" in table
    assert "email" not in table and "user" not in table and "member" not in table
    assert "SET enabled = true" in sql and "name = 'p1_ai_card'" in sql and "updated_by IS NULL" in sql   # an administrator's own choice is kept


def test_the_refusal_comes_before_the_question_is_counted():
    src = (ROOT / "finlit" / "ask" / "api.py").read_text()
    at = src.index("rule = advice.advice_intent(question)")
    assert src.index("if kind == \"question\" and guard.find(question):") < at < src.index("n = await quota.take(")
    block = src[at:src.index("return StreamingResponse(refused()")]
    assert "used_safe(" in block and "quota.take(" not in block     # task #771: used_safe reads quota.used, 0 when Postgres does not answer and "memory.keep" not in block and "redis" not in block


def test_no_rule_runs_long_on_any_input():
    # CodeQL (polynomial regular expression): spaces, repeats and long questions are all answered at once
    import time
    for q in ["define stock tip" + " " * 5000 + "!", "what " * 400, "should " + "a " * 2000 + "buy", "will " + "TCS " * 600 + "rise",
              "where will" + " price" * 500, "what is the target " + "x" * 3000 + " for TCS", ("is it a good " * 300)]:
        # this thread's own CPU time, not the wall clock: a busy CI runner cannot fail it, a slow (polynomial) pattern still does (CI, 21 Dec 2026)
        t = time.thread_time()
        advice.advice_intent(q)
        assert time.thread_time() - t < 0.05, q[:40]
    assert advice.advice_intent("define stock tip" + " " * 5000 + "?") is None and advice.advice_intent("Should   I\n\tbuy TCS?") == "should_i"


# ------------------------------------------------------------------------------------------------ the endpoint
from test_ask import FakeClient, ask, enable  # noqa: E402
from test_auth import anon, app, signed_in  # noqa: E402,F401
from test_integration import ingested, store  # noqa: E402,F401


async def _switch(app, on: bool):
    from finlit import p1_flags
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE feature_flags SET enabled = $1 WHERE name = 'p1_ai_card'", on)
    p1_flags.reset()


@pytest.mark.integration
async def test_an_advice_question_gets_the_fixed_reply_without_the_model_and_is_not_counted(app):  # noqa: F811
    client = FakeClient([{"text": ["should never be asked"]}])
    enable(app, client)
    await _switch(app, True)
    m = await signed_in(app, "advice621@example.com", plan="gold")
    r, ev = await ask(m, "Should I buy TCS now?", symbol="TCS")
    assert r.status_code == 200, r.text
    assert "".join(d.get("text", "") for e, d in ev if e == "text") == advice.reply_for("TCS")["text"]
    done = [d for e, d in ev if e == "done"][0]
    assert done["engine"] == "refusal" and done["refusal"] is True and done["counted"] is False
    assert done["note"] == advice.NOTE and done["pages"] == [{"to": "/stocks/TCS", "label": "Open the TCS report"}]
    assert client.calls == []                                                   # the model never saw it
    assert (await m.get("/api/ask/quota")).json().get("used", 0) == 0           # not one of the member's questions
    async with app.state.store.pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM ai_advice_refusals ORDER BY id DESC LIMIT 1")
    assert row["question"] == "Should I buy TCS now?" and row["rule"] == "should_i" and row["plan"] == "gold" and row["symbol"] == "TCS"
    assert "advice621" not in " ".join(str(v) for v in dict(row).values())     # no e-mail kept
    await m.aclose()


@pytest.mark.integration
async def test_switched_off_or_not_advice_the_question_is_answered_as_today(app):  # noqa: F811
    client = FakeClient([{"text": ["An exit load is a fee some funds charge."]}, {"text": ["TCS's figures are on its report."]}])
    enable(app, client)
    await _switch(app, True)
    m = await signed_in(app, "advice621b@example.com", plan="gold")
    r, ev = await ask(m, "What is an exit load?")
    assert r.status_code == 200 and len(client.calls) == 1                     # not advice: the model answers
    assert [d for e, d in ev if e == "done"][0].get("engine") != "refusal"
    await _switch(app, False)
    r, ev = await ask(m, "Should I buy TCS?")
    # OWN-AI (24 Dec 2026, the coordinator): the switch off no longer lets an advice question through; the safety rule runs whatever it says
    assert r.status_code == 200 and len(client.calls) == 1                     # the model never saw it
    assert [d for e, d in ev if e == "done"][0].get("engine") == "refusal"
    await _switch(app, True)
    await m.aclose()


@pytest.mark.integration
async def test_administrators_see_the_refusals_by_rule_and_members_do_not(app):  # noqa: F811
    from test_ask_answer_v2 import admin_with_mfa
    client = FakeClient([])
    enable(app, client)
    await _switch(app, True)
    m = await signed_in(app, "advice621c@example.com", plan="gold")
    for q in ("Should I sell Infosys?", "Will Nifty fall tomorrow?", "Should I hold ITC?"):
        assert (await ask(m, q))[0].status_code == 200
    assert (await m.get("/api/ask/advice-refusals")).status_code == 403            # a member never reads the log
    a = await admin_with_mfa(app, "root621@example.com")
    r = await a.get("/api/ask/advice-refusals?days=7")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    body = r.json()
    assert body["days"] == 7 and body["total"] >= 3
    assert {x["rule"]: x["n"] for x in body["byRule"]}["should_i"] >= 2
    assert body["recent"][0]["question"] == "Should I hold ITC?" and set(body["recent"][0]) == {"asked_at", "question", "rule", "plan", "symbol", "page"}
    await m.aclose()
    await a.aclose()
