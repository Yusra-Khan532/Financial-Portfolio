"""Task #771 (FinLit AI plan B7, the owner 18 Dec 2026: "I don't want any kind of ways that our model fails or our model didn't work, our model
didn't answer"): no question asked of FinLit AI ends in an error, a blank or "could not answer" (ask/ladder.py, docs/ASK-AI.md "Never a dead end").

One test (or more) per gap found in the code sweep of 18 Dec 2026:
  1  every engine fails                       -> FinLit's own data, sourced (rung "data"), else what FinLit has (rung "have")
  2  a failure after the first words          -> the half answer is cleared; the stand-in (or FinLit's data) writes it whole
  3  a refusal / empty text / deadline        -> handed on like a failure
  4  Redis down                                -> the per-minute limiter lets the question through (fails open for ask:min only)
  5  Postgres down                             -> answered, the question owed in Redis and settled later; both down -> FinLit's data
  6  the month's questions used / Free plan   -> FinLit's data without a model, with the plan's note, nothing used
  7  withdrawn as advice                       -> the facts this answer read are kept (any subject); the advice words never shown
  8  retry on every error                      -> the panel (frontend tests: AssistantNeverDeadEnd771.test.tsx)
  9  failures counted                          -> ask:failed:<day> by reason and rung; the scorecard's "Unanswered" row
 10  a refused API key                         -> a real alert in the team's bell (admin_alerts + notifications)
plus the daily drill (ask/drill.py): every outside engine off, every question still answered.
"""
import asyncio
import json
from datetime import datetime

import anthropic
import httpx
import pytest

from finlit.ask import api as ask_api, drill, ladder, quota, scorecard as SC, service
from finlit.ask import engine as engines
from finlit.ask.service import IST
from finlit.security import RateLimiter
from test_ask import FakeClient, ask, enable, events_of, store_prism, summary  # noqa: F401
from test_auth import anon, app, make_admin, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration
REQ = httpx.Request("POST", "https://api.anthropic.com/v1/messages")


def texts(ev):
    """The answer as the member finally sees it (text pieces, a replace starts it over)."""
    out = ""
    for e, d in ev:
        if e == "text":
            out += d["text"]
        elif e == "replace":
            out = d["text"]
    return out


_DAY0 = {"day": None}


@pytest.fixture(autouse=True)
def _day_at_start():
    """The India day when each test starts: a failure counted just before India's midnight is filed under that day (the coordinator,
    26 Dec 2026: no test may depend on midnight not falling while it runs)."""
    _DAY0["day"] = datetime.now(IST).date().isoformat()
    yield


async def failed_today(app):
    """Today's failure counts, India day; if India's midnight fell during the test, the start day's counts and today's, added: every count
    the test caused, never one from an earlier day."""
    out: dict = {}
    for day in dict.fromkeys([_DAY0["day"] or datetime.now(IST).date().isoformat(), datetime.now(IST).date().isoformat()]):
        h = await app.state.store.redis.hgetall(ladder.FAILED_KEY.format(day=day))
        for k, v in h.items():
            key = k.decode() if isinstance(k, bytes) else k
            out[key] = out.get(key, 0) + int(v)
    return out


CARD = {"tool": "get_company_card", "asOf": "2026-12-17T10:00:00", "data": {
    "symbol": "TCS", "profile": {"name": "Tata Consultancy Services"}, "classification": {"sector": "Information Technology", "industry": "IT - Software"},
    "quote": {"price": 4123.5, "changePct": -0.42, "asOf": "2026-12-17"}, "range52": {"high": 4592.0, "low": 3311.1},
    "keyMetrics": [{"key": "pe", "label": "P/E", "value": 29.4, "unit": "x", "period": "TTM"},
                   {"key": "roe", "label": "ROE", "value": 51.2, "unit": "%", "period": "FY2026"}],
    "returns": [{"period": "1Y", "price": 8.31}], "finlitPrism": {"score": 81.0, "label": "Strong"}}}


# ------------------------------------------------------------------------------------------------------------------ the ladder, without a database

def test_a_card_becomes_sourced_lines_with_finlits_own_figures_only():
    lines = ladder.card_lines(CARD["data"], CARD["asOf"])
    joined = "\n".join(lines)
    assert lines[0].startswith("**Tata Consultancy Services** (TCS), Information Technology · IT - Software")
    assert "₹4,124" in joined and "-0.42% on the day" in joined and "as of 2026-12-17" in joined
    assert "P/E 29.4x (TTM)" in joined and "ROE 51.2% (FY2026)" in joined and "1Y +8.3%" in joined and "Prism Fundamental (FinLit Prism): 81 of 100 (Strong)" in joined
    assert lines[-1] == "Source: FinLit's TCS company page (finlitventures.com/stocks/TCS), as of 2026-12-17."
    assert ladder.card_lines({"symbol": "X"}) == []                           # nothing to say: no lines, never an empty card


def test_every_card_line_with_a_figure_names_its_source_as_learn_lines_do():
    # A12b's #873 analysis (22 Dec 2026): the card's figures named no source beside them, only the closing line did, so a reader or grader
    # saw an unsourced figure. Each line with a figure now carries "(FinLit's <SYM> company page, finlitventures.com/stocks/<SYM>)".
    lines = ladder.card_lines(CARD["data"], CARD["asOf"])
    figures = [x for x in lines if x.startswith("- ")]
    assert len(figures) == 5
    assert all(x.endswith("(FinLit's TCS company page, finlitventures.com/stocks/TCS)") for x in figures), figures
    assert not lines[0].endswith(")") or "finlitventures.com" not in lines[0]       # the name line holds no figure: no source on it


def test_the_facts_of_what_an_answer_read_for_any_subject():
    learn = {"tool": "search_documents", "data": {"learn": [{"text": "Cement demand follows housing and roads. " * 3, "cite": "Cement (FinLit Learn, 2026-12-01)",
                                                            "link": "/learn/cement"}]}}
    lines, used = ladder.facts_of([("get_company_card", {"symbol": "TCS"}, json.dumps(CARD)), ("search_documents", {"query": "cement"}, json.dumps(learn)),
                                   ("get_ratios", {"symbol": "TCS"}, "not json"), ("get_company_card", {"symbol": "TCS"}, json.dumps(CARD))])
    assert sum(1 for x in lines if x.startswith("**Tata")) == 1                       # one card once
    assert "From FinLit Learn:" in lines and any("finlitventures.com/learn/cement" in x for x in lines)
    assert [n for n, _ in used] == ["get_company_card", "search_documents"]


def test_a_line_that_reads_like_advice_is_never_shown():
    assert ladder.describe_only(["- ROE 51.2%", "You should buy TCS now.", ""]) == ["- ROE 51.2%", ""]


def test_what_finlit_has_says_what_is_missing_why_and_where_the_nearest_figures_are():
    text, links = ladder.have_text("results calendar for TCS this week", ["TCS"])
    assert text.startswith(ladder.HAVE_INTRO) and "Nothing is guessed" in text and "finlitventures.com/stocks/TCS" in text
    assert links[0] == {"to": "/stocks/TCS", "label": "TCS company report"} and any(x["to"] == "/results" for x in links)
    assert any(x["to"].startswith("/learn") for x in links)


def test_reasons_are_read_from_the_error_class():
    assert ladder.reason_of(anthropic.RateLimitError("x", response=httpx.Response(429, request=REQ), body=None)) == "busy"
    assert ladder.reason_of(anthropic.AuthenticationError("x", response=httpx.Response(401, request=REQ), body=None)) == "key_refused"
    assert ladder.reason_of(anthropic.APIConnectionError(request=REQ)) == "unreachable"
    assert ladder.reason_of(anthropic.InternalServerError("x", response=httpx.Response(529, request=REQ), body=None)) == "provider_status"
    assert ladder.reason_of(ValueError("x")) == "failed"
    assert engines.no_answer({"text": "", "stop": "refusal"}) == "declined" and engines.no_answer({"text": " ", "stop": "deadline"}) == "slow"
    assert engines.no_answer({"text": "", "stop": "end_turn"}) == "empty" and engines.no_answer({"text": "ok"}) is None


async def test_no_model_never_raises_and_never_returns_empty():
    class Broken:
        async def json(self, *a, **k):
            raise RuntimeError("down")
    got = await ladder.no_model(Broken(), "What is the outlook for cement?", named=["ACC"], seconds=1.0)
    assert got["rung"] == "have" and got["text"].startswith(ladder.HAVE_INTRO) and got["pages"]
    got = await ladder.no_model(None, "x?", reads=[("get_company_card", {"symbol": "TCS"}, json.dumps(CARD))], read_more=False)
    assert got["rung"] == "data" and "**Tata Consultancy Services**" in got["text"] and got["text"].startswith(ladder.DATA_INTRO)


async def test_the_b3_answer_cards_plug_in_as_the_data_rung(monkeypatch):
    async def card(gw, question, symbol, reads):
        return {"text": "TCS: revenue ₹2,55,324 Cr (FY2026). Source: FinLit", "tools": ["get_company_card"], "pages": [{"to": "/stocks/TCS", "label": "TCS"}]}
    monkeypatch.setattr(ladder, "card_hook", card)
    got = await ladder.no_model(None, "TCS revenue?", read_more=False)
    assert got == {"rung": "data", "text": "TCS: revenue ₹2,55,324 Cr (FY2026). Source: FinLit", "calls": [], "tools": ["get_company_card"],
                   "pages": [{"to": "/stocks/TCS", "label": "TCS"}]}

    async def broken(*a):
        raise RuntimeError("card fault")
    monkeypatch.setattr(ladder, "card_hook", broken)                               # a broken card never ends the ladder
    assert (await ladder.no_model(None, "TCS revenue?", read_more=False))["rung"] == "have"


def test_the_unanswered_row_targets_zero_and_names_reasons_and_rungs():
    r = SC.unanswered_row({"total": 5, "reason:busy": 3, "reason:key_refused": 2, "rung:standin": 4, "rung:data": 1}, 7,
                          {"day": "2026-12-18", "asked": 40, "useful": 38, "usefulPct": 95.0, "byRung": {"data": 36, "have": 2, "guard": 2}})
    assert r["key"] == "unanswered" and r["name"] == "Unanswered" and r["target"] == "0 questions without an answer"
    assert r["status"] == "met" and r["numbers"]["deadEnds"] == 0 and r["numbers"]["byRung"] == {"standin": 4, "data": 1}
    assert "the stand-in engine 4" in " ".join(r["lines"]) and "the provider was busy (rate limit) 3" in " ".join(r["lines"])
    assert "38 of 40" in " ".join(r["lines"]) and r["asOf"] == "2026-12-18"
    assert SC.unanswered_row({"total": 1, "rung:none": 1, "reason:failed": 1}, 1, None)["status"] == "short"
    assert SC.unanswered_row({}, 0, None)["status"] == "not_measured"


def test_the_drill_samples_rotate_through_the_bank_and_name_each_rung():
    a, b = drill.sample(1000, 40), drill.sample(1001, 40)
    assert len(a) == 40 and len(b) == 40 and a[-1]["id"] != b[0]["id"] and {x["id"] for x in a}.isdisjoint({x["id"] for x in b})
    assert drill.rung_of({"text": "x", "done": {"fallback": "data"}}) == "data"
    assert drill.rung_of({"text": "x", "done": {"engine": "refusal"}}) == "refusal"
    assert drill.rung_of({"text": "", "done": {"fallback": "data"}}) == "none" and drill.rung_of({"text": "x", "done": None}) == "none"
    s = drill.summarise(["data", "data", "have", "guard", "none"], 61.0, 210.0, "2026-12-18")
    assert s == {"day": "2026-12-18", "asked": 5, "useful": 3, "usefulPct": 60.0, "answered": 4, "byRung": {"data": 2, "have": 1, "guard": 1, "none": 1}, "workingNotes": 0,
                 "seconds": 61.0, "peakMb": 210.0}


def test_the_drill_switches_every_outside_engine_off():
    from test_integration import make_settings
    off = drill.engines_off(make_settings(anthropic_api_key="sk-a", openai_api_key="sk-o", perplexity_api_key="pk", gemini_api_key="g"))
    assert (off.anthropic_api_key, off.openai_api_key, off.perplexity_api_key, off.gemini_api_key) == ("", "", "", "")
    assert not any(engines.keys(off).values())


# ------------------------------------------------------------------------------------------------------------------ the endpoint

@pg
async def test_gap1_every_engine_fails_and_the_company_figures_answer_with_their_source(app):
    enable(app, FakeClient([], fail=anthropic.APIConnectionError(request=REQ)))
    m = await signed_in(app, "g1-771@example.com", plan="gold")
    r, ev = await ask(m, "How is Reliance doing?", symbol="RELIANCE")
    done = ev[-1][1]
    assert ev[-1][0] == "done" and "error" not in [e for e, _ in ev] and done["fallback"] == "data" and done["reason"] == "unreachable"
    text = texts(ev)
    assert text.startswith(ladder.DATA_INTRO) and "(RELIANCE)" in text and "Source: FinLit's RELIANCE company page" in text
    assert any(p["to"].startswith("/stocks/RELIANCE") for p in done["pages"]) and done["counted"] is False
    assert (await m.get("/api/ask/quota")).json()["used"] == 0
    f = await failed_today(app)                                                     # gap 9: counted by reason and rung
    assert f["total"] == 1 and f["reason:unreachable"] == 1 and f["rung:data"] == 1


@pg
async def test_gap2_a_failure_after_the_first_words_is_cleared_never_a_half_answer_with_an_error(app):
    class HalfThenFail(FakeClient):
        def stream(self, **params):
            outer = self

            class S:
                async def __aenter__(self):
                    return self

                async def __aexit__(self, *a):
                    return False

                def __aiter__(self):
                    async def gen():
                        from types import SimpleNamespace as NS
                        yield NS(type="text", text="Reliance's margins were ")
                        raise anthropic.APIConnectionError(request=REQ)
                    return gen()
            outer.calls.append(params)
            return S()
    enable(app, HalfThenFail([]))
    m = await signed_in(app, "g2-771@example.com", plan="gold")
    _, ev = await ask(m, "How is Reliance doing?", symbol="RELIANCE")
    names = [e for e, _ in ev]
    assert "error" not in names and ev[-1][1]["reason"] == "after_words" and ("replace", {"text": ""}) in ev
    assert "Reliance's margins were" not in texts(ev) and texts(ev).startswith(ladder.DATA_INTRO)


@pg
async def test_gap3_a_refusal_with_no_text_is_handed_on(app):
    enable(app, FakeClient([{"stop": "refusal"}]))
    m = await signed_in(app, "g3-771@example.com", plan="gold")
    _, ev = await ask(m, "What is P/E?")
    assert ev[-1][0] == "done" and ev[-1][1]["reason"] == "declined" and texts(ev).strip()
    assert (await failed_today(app))["reason:declined"] == 1


@pg
async def test_gap3_the_stand_in_answers_a_refusal_of_the_first_engine(app):
    from test_ask_engine import OAClient
    app.state.settings = __import__("dataclasses").replace(app.state.settings, anthropic_api_key="sk-test", openai_api_key="sk-oa")
    ask_api._clients["sk-test"] = FakeClient([{"stop": "refusal"}])
    engines._openai_clients["sk-oa"] = OAClient([{"text": ["P/E is the price over earnings per share."]}])
    engines._cfg.update(value={**engines.DEFAULT, "mode": "claude", "fallback": True, "order": ["claude", "openai", "perplexity"]}, at=1e12)
    try:
        m = await signed_in(app, "g3b-771@example.com", plan="gold")
        _, ev = await ask(m, "What is P/E?")
        assert ev[-1][0] == "done" and ev[-1][1]["engine"] == "openai" and ev[-1][1]["fallback"] == "standin" and ev[-1][1]["reason"] == "declined"
        assert texts(ev) == "P/E is the price over earnings per share."
        assert (await m.get("/api/ask/quota")).json()["used"] == 1                 # a written answer: counted as always
    finally:
        engines._cfg.update(at=0.0)


class DownRedis:
    def pipeline(self, *a, **k):
        raise ConnectionError("redis down")


@pg
async def test_gap4_redis_down_lets_the_question_through_the_per_minute_limiter(app):
    enable(app, FakeClient([{"text": ["P/E is price over earnings."]}]))
    m = await signed_in(app, "g4-771@example.com", plan="gold")
    app.state.limiter = RateLimiter(DownRedis())                                    # every limiter call fails
    r, ev = await ask(m, "What is P/E?")
    assert r.status_code == 200 and ev[-1][0] == "done" and texts(ev) == "P/E is price over earnings."
    allowed, _ = await app.state.limiter.hit("other", "k", 1, 60, fail_open=False)
    assert allowed is False                                                         # only ask:min opens; other costly paths still close


@pg
async def test_gap5_postgres_down_answers_and_settles_the_question_later(app, monkeypatch):
    enable(app, FakeClient([{"text": ["First."]}, {"text": ["Second."]}]))
    m = await signed_in(app, "g5-771@example.com", plan="gold")
    real_take = quota.take

    async def down(*a, **k):
        raise ConnectionError("postgres down")
    monkeypatch.setattr(quota, "take", down)
    r, ev = await ask(m, "What is P/E?")
    assert r.status_code == 200 and texts(ev) == "First." and ev[-1][0] == "done"
    assert (await failed_today(app))["reason:db_down"] == 1
    monkeypatch.setattr(quota, "take", real_take)
    _, ev = await ask(m, "What is ROE?")
    assert ev[0][1]["used"] == 2 and (await m.get("/api/ask/quota")).json()["used"] == 2   # the owed one settled with the next


@pg
async def test_gap5_both_stores_down_still_answers_from_finlits_data(app, monkeypatch):
    client = FakeClient([{"text": ["never"]}])
    enable(app, client)
    m = await signed_in(app, "g5b-771@example.com", plan="gold")

    async def down(*a, **k):
        raise ConnectionError("down")
    monkeypatch.setattr(quota, "take", down)
    monkeypatch.setattr(quota, "owe", down)
    r, ev = await ask(m, "What is P/E?")
    assert r.status_code == 200 and ev[-1][1]["engine"] == "finlit-data" and ev[-1][1]["reason"] == "db_down" and client.calls == []


@pg
async def test_gap6_allowance_used_and_free_plan_are_counted_as_fallbacks(app):
    enable(app, FakeClient([]))
    m = await signed_in(app, "g6-771@example.com")                                  # Free
    _, ev = await ask(m, "What is Reliance's ROE?")
    assert ev[-1][1]["upgrade"] is True and texts(ev).startswith(ladder.FREE_NOTE)
    assert (await failed_today(app))["reason:free_plan"] == 1


@pg
async def test_gap7_an_answer_withdrawn_as_advice_keeps_the_facts_it_read(app):
    enable(app, FakeClient([{"text": ["You should buy Reliance now, it is a strong buy."]}]))
    m = await signed_in(app, "g7-771@example.com", plan="gold")
    _, ev = await ask(m, "Tell me about Reliance", symbol="RELIANCE")
    text = texts(ev)
    assert text.startswith(service.WITHDRAWN) and ladder.FACTS_AFTER_WITHDRAWN in text and "(RELIANCE)" in text
    assert "You should buy" not in text and ev[-1][1].get("facts") is True and not service.reads_like_advice(text.split(ladder.FACTS_AFTER_WITHDRAWN, 1)[1])


@pg
async def test_gap10_a_refused_key_alerts_the_team_and_the_member_still_gets_an_answer(app):
    await make_admin(app, "boss-771@example.com")
    enable(app, FakeClient([], fail=anthropic.AuthenticationError("invalid x-api-key", response=httpx.Response(401, request=REQ), body=None)))
    m = await signed_in(app, "g10-771@example.com", plan="gold")
    _, ev = await ask(m, "What is P/E?")
    assert ev[-1][0] == "done" and ev[-1][1]["reason"] == "key_refused"
    for _ in range(50):                                                             # the alert is raised in the background
        async with app.state.store.pool.acquire() as conn:
            n = await conn.fetchval("SELECT count(*) FROM admin_alerts WHERE key = 'ask:key_refused:claude' AND resolved_at IS NULL")
            bell = await conn.fetchval("SELECT count(*) FROM notifications WHERE kind = 'system' AND title LIKE 'FinLit AI: the Anthropic API key was refused%'")
        if n and bell:
            break
        await asyncio.sleep(0.1)
    assert n == 1 and bell == 1
    _, ev = await ask(m, "What is ROE?")                                            # a second refusal within 6 hours: no second alert
    await asyncio.sleep(0.3)
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT sent_count FROM admin_alerts WHERE key = 'ask:key_refused:claude'") == 1


@pg
async def test_the_scorecard_shows_the_unanswered_row(app):
    enable(app, FakeClient([], fail=anthropic.APIConnectionError(request=REQ)))
    m = await signed_in(app, "sc-771@example.com", plan="gold")
    await ask(m, "What is P/E?")
    body = await SC.build(app)
    r = {x["key"]: x for x in body["rows"]}["unanswered"]
    assert r["numbers"]["failures"] == 1 and r["numbers"]["deadEnds"] == 0 and r["numbers"]["byReason"] == {"unreachable": 1}


@pg
async def test_the_drill_answers_every_question_with_every_engine_off(app):
    await make_admin(app, "drill-771@example.com")
    st = __import__("dataclasses").replace(app.state.settings, anthropic_api_key="sk-must-not-be-used")
    ask_api._clients["sk-must-not-be-used"] = FakeClient([], fail=AssertionError("the drill called a model"))
    # one fixed moment for run and has_work: India's midnight falling while the test runs can't change the day compared (train 35, shard 3)
    from datetime import datetime, timedelta
    from finlit.ask.service import IST
    now = datetime.now(IST)
    res = await drill.run(st, app.state.store, n=6, gap=0.0, now=now)
    assert res["asked"] == 6 and res["byRung"].get("none", 0) == 0 and res["answered"] == 6, res
    assert sum(res["byRung"].values()) == 6 and res["peakMb"] > 0
    assert (await drill.last(app.state.store.redis))["asked"] == 6 and not await drill.has_work(app.state.store, now=now)
    assert await drill.has_work(app.state.store, now=now + timedelta(days=1))      # the next India day has work again
    assert await failed_today(app) == {}                                            # the drill's test questions are not counted as failures


def test_learn_pieces_on_the_questions_own_words_come_first():
    pieces = [{"doc": "Other Consumer Services", "heading": "By business", "text": "a b c"},
              {"doc": "Global growth and China", "heading": "At a glance", "text": "The IMF expects world growth of 3.1% in 2026."}]
    assert [p["doc"] for p in ladder.on_topic(pieces, "What is the global growth outlook for 2027?")] == ["Global growth and China", "Other Consumer Services"]
    assert ladder.piece_lines(pieces, "global growth")[0].startswith("- The IMF expects world growth")
