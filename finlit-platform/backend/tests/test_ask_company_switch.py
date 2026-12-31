"""The company questions' own release switch, ask_explain_company (ask/explainswitch.py, 29 Dec 2026): with ask_explain off it gives the explained
answers to a question about a listed company and leaves every other question as it was, word for word."""
import asyncio

import pytest

from finlit.ask import advice, cards, companies, explain
from finlit.ask import explainswitch as X
from finlit.mcp.gateway import ToolError
from test_ask import ask, pg
from test_auth import app, signed_in  # noqa: F401
from test_crawlers_678 import admin_with_mfa
from test_integration import ingested, store  # noqa: F401

LIST = [["TITAN", "Titan Company Limited"], ["INFY", "Infosys Limited"], ["TCS", "Tata Consultancy Services Limited"], ["HDFCBANK", "HDFC Bank Limited"],
        ["MCX", "Multi Commodity Exchange of India Limited"], ["ICICIBANK", "ICICI Bank Limited"], ["ICICIGI", "ICICI Lombard General Insurance Company Limited"]]


class Gw:
    app = None

    def __init__(self, fail=None, slow=0.0):
        self.fail, self.slow = fail, slow

    async def json(self, path, params=None, **k):
        await asyncio.sleep(self.slow)
        if self.fail:
            raise self.fail
        if path.endswith("/search-index"):
            return {"rows": LIST}
        raise ToolError("not held")


class Pool:
    """feature_flags as {name: enabled}; the names read, in order."""

    def __init__(self, flags, fail=()):
        self.flags, self.fail, self.read = flags, fail, []

    def acquire(self):
        pool = self

        class C:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            async def fetchval(self, sql, name):
                pool.read.append(name)
                if name in pool.fail:
                    raise OSError("db down")
                return pool.flags.get(name)
        return C()


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)
    monkeypatch.setattr(companies, "_cache", {"at": 0.0, "names": [], "symbols": set(), "codes": {}})
    X.reset()
    X._request.set(None)
    yield
    X.reset()
    X._request.set(None)


def after(*asked):
    return [t for q in asked for t in ({"role": "user", "content": q}, {"role": "assistant", "content": "An answer."})]


# ------------------------------------------------------------------------------------------------ the switch
@pytest.mark.parametrize("both, about, on", [((False, False), True, False), ((False, True), True, True), ((False, True), False, False),
                                             ((True, False), False, True), ((True, True), False, True)])
async def test_the_two_switches_in_every_state(both, about, on):
    calls = []

    async def company():
        calls.append(1)
        return about
    pool = Pool({"ask_explain": both[0], "ask_explain_company": both[1]})
    assert await X.enter(pool, company) is on and explain.on() is on
    assert len(calls) == (1 if both == (False, True) else 0)          # what the question is about is worked out only when it decides
    assert cards.version() == cards.VERSION + ("s" if on else "")     # a kept card never crosses the two shapes


async def test_an_unread_database_or_no_company_reader_is_off():
    async def company():
        return True
    assert await X.enter(Pool({}, fail=("ask_explain", "ask_explain_company")), company) is False
    X.reset()
    assert await X.enter(Pool({"ask_explain_company": True})) is False


async def test_the_company_switch_is_kept_for_the_answer_and_read_again_when_moved():
    async def company():
        return True
    pool = Pool({"ask_explain_company": True})
    assert await X.enter(pool, company) is True
    pool.flags["ask_explain_company"] = False
    assert explain.on() is True                                       # moved while the answer is written: this answer keeps what it read
    assert await X.enter(pool, company) is True and pool.read == ["ask_explain", "ask_explain_company"]          # each at most every 20 seconds
    X.reset()
    assert await X.enter(pool, company) is False


# ------------------------------------------------------------------------------------------------ what a question is about
@pytest.mark.parametrize("q", ["What is Infosys's business model?", "Compare TCS and Infosys on growth.", "What does Titan do?"])
async def test_a_company_named_is_a_company_question_anywhere(q):
    assert await X.about_company(Gw(), q) is True and await X.about_company(Gw(), q, "HDFCBANK") is True


@pytest.mark.parametrize("q", ["Is the company's growth coming from volume, price or acquisitions?", "What are the main risks?", "And its debt?", "Who is the CEO?", "Why did it fall?",
                               "What growth is built into the current share price (a reverse DCF)?", "What is the dividend yield and payout history?", "What is the bank's CASA ratio, and why does it matter?",
                               "How many analysts cover this stock?", "What did management say about demand on the last earnings call?"])
async def test_the_page_s_company_is_meant(q):
    assert await X.about_company(Gw(), q, "TITAN") is True
    assert await X.about_company(Gw(), q) is False                    # no page and no company: nobody's
    assert await X.about_company(Gw(), q, "NOTLISTED") is False       # what the browser sent is checked against the list


@pytest.mark.parametrize("q", ["What is inflation?", "What does a bank earn on its loans?", "What is a dividend yield?", "What is TCS on a foreign tour?", "How do commodity futures on MCX work, and what are the margins?",
                               "How do I send money abroad?", "How far is the Nifty from its all-time high?", "What is quantitative tightening, and how fast is the Fed shrinking its balance sheet?",
                               "How has Nvidia's data-centre revenue grown each quarter?", "What do analysts expect S&P 500 earnings per share to be next year?", "What are the main risks of small companies?",
                               "Is there an exit load, and when does it end?", "Is it better to stay invested or move to cash before a correction?", "What does the bank rate mean?", "How does the stock market work?",
                               "What happens to the stock when a company splits it?", "What is my portfolio worth?", "Hi", "Why did the Bank of Japan's rate move shake global markets?"])
async def test_a_general_question_stays_as_it_was_on_a_company_s_page_and_after_a_company(q):
    assert await X.about_company(Gw(), q) is False
    assert await X.about_company(Gw(), q, "TITAN") is False
    assert await X.about_company(Gw(), q, None, after("How is Infosys doing?")) is False


@pytest.mark.parametrize("q", ["Should I buy Titan now?", "Should I buy, hold or sell this stock?", "What is the target price of Infosys?"])
async def test_a_question_for_advice_is_left_to_the_fixed_reply(q):
    assert await X.about_company(Gw(), q, "TITAN") is False


async def test_a_follow_up_is_about_the_company_the_chat_was_about():
    said = after("How is Infosys doing?")
    for q in ("And its debt?", "Why did it fall?", "And margins?", "What are the main risks of this company?"):
        assert await X.about_company(Gw(), q, None, said) is True, q
    assert await X.about_company(Gw(), "And why?", "TITAN", after("What is inflation?")) is False
    assert await X.about_company(Gw(), "And its debt?", None, after("Compare TCS and Infosys on growth.")) is True          # asked back which of the two


@pytest.mark.parametrize("gw", [Gw(fail=ToolError("down")), Gw(fail=RuntimeError("down")), Gw(slow=0.2)])
async def test_a_company_list_that_can_t_be_read_in_time_is_off(gw, monkeypatch):
    monkeypatch.setattr(X, "DECIDE_SECONDS", 0.05)
    assert await X.about_company(gw, "What does Titan do?", "TITAN") is False


# ------------------------------------------------------------------------------------------------ the whole way, over the route
async def turn(app, main, company):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        for name, v in (("ask_explain", main), ("ask_explain_company", company)):
            assert (await conn.execute("UPDATE feature_flags SET enabled = $2 WHERE name = $1", name, v)) == "UPDATE 1"
    X.reset()


async def said(app, m, q, **kw):  # noqa: F811
    """The answer's events, less what a second asking changes: the month's count, and whether this one counted (a repeat is free)."""
    for pattern in ("ask:min*", "*ask:min*", "ask:cards:*"):
        keys = [k async for k in app.state.store.redis.scan_iter(pattern)]
        if keys:
            await app.state.store.redis.delete(*keys)
    r, ev = await ask(m, q, **kw)
    assert r.status_code == 200, r.text
    return [(e, {k: v for k, v in d.items() if k != "counted"} if e == "done" else d) for e, d in ev if e != "meta"]


RESULTS = "What were Reliance Industries' latest quarterly results?"
PAGE = {"symbol": "RELIANCE", "page": "/stocks/RELIANCE"}


@pg
async def test_company_questions_get_the_new_answers_and_the_others_stay_word_for_word(app):  # noqa: F811
    m = await signed_in(app, "co@example.com", plan="gold")
    company = [(RESULTS, {}), ("What are the main risks?", PAGE), ("And its debt?", {"history": after("How is Reliance Industries doing?")})]
    general = [("What is inflation?", PAGE), ("What does a bank earn on its loans?", PAGE), ("What is a dividend yield?", PAGE), ("What is TCS on a foreign tour?", PAGE), ("What is P/E?", {})]
    got = {}
    for state in ((False, False), (False, True), (True, False), (True, True)):
        await turn(app, *state)
        got[state] = [await said(app, m, q, **kw) for q, kw in company + general]
    n = len(company)
    assert got[False, True][:n] == got[True, False][:n] == got[True, True][:n]
    assert got[False, True][n:] == got[False, False][n:] and got[True, True][n:] == got[True, False][n:]
    assert "doc" in [e for e, _ in got[False, True][0]] and all(a != b for a, b in zip(got[False, True][:n], got[False, False][:n]))
    assert not any(e == "doc" for one in got[False, False] + got[False, True][n:] for e, _ in one)


@pg
async def test_an_advice_question_keeps_the_fixed_reply(app):  # noqa: F811
    m = await signed_in(app, "adv@example.com", plan="gold")
    for q, kw in (("Should I buy Reliance Industries now?", {}), ("Should I buy, hold or sell this stock?", PAGE)):
        await turn(app, False, False)
        before = await said(app, m, q, **kw)
        await turn(app, False, True)
        assert await said(app, m, q, **kw) == before
        assert "".join(d["text"] for e, d in before if e == "text") == advice.reply_for("RELIANCE")["text"] and before[-1][1]["refusal"] is True


@pg
async def test_each_plan_sees_only_what_its_plan_shows(app):  # noqa: F811
    q = "Is Reliance Industries expensive compared with its own history?"
    for plan in ("free", "gold", "platinum"):
        m = await signed_in(app, f"{plan}@example.com", plan=plan)
        await turn(app, True, False)
        whole = [await said(app, m, t) for t in (q, RESULTS)]
        await turn(app, False, True)
        assert [await said(app, m, t) for t in (q, RESULTS)] == whole, plan          # the gates are the reads' own: the switch moves none


@pg
async def test_the_console_moves_the_company_switch_and_it_ships_off(app):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = 'ask_explain_company'") is False
    admin = await admin_with_mfa(app, "switch2@example.com")
    pool = app.state.store.pool
    assert await X.company_flag_on(pool) is False
    assert (await admin.put("/api/admin/features/ask_explain_company", json={"enabled": True})).status_code == 200
    assert await X.company_flag_on(pool) is True and await X.flag_on(pool) is False          # read again at once
    await admin.aclose()
