"""FinLit AI on Claude, ChatGPT or both (ask/engine.py, ask/openai_engine.py; Console > FinLit AI > Engine; the owner, 3 Dec 2026).

Both providers are scripted fakes here (no key, no cost). What must hold:
- ChatGPT gets the same instructions, FinLit's same tools (run as the member) and the same limits, and its answer comes back in the same shape as
  Claude's (events, result, the tool rounds written in Claude's shape for the question memory); nothing is stored at OpenAI.
- The switch: Claude only by default; "both" keeps each member on one engine; an engine without its key is never chosen; members cannot pick an
  engine, administrators can (the Answer check does).
- The other engine answers when one fails before any word reached the member, and only then.
- Administrators change the switch (audited); ChatGPT cannot be switched on without its key. Votes and daily counters say which engine answered."""

import dataclasses
import json
from types import SimpleNamespace as NS
from typing import Any, Dict, List

import httpx
import openai
import pytest

from finlit.ask import api as ask_api, engine as engines, openai_engine as OE, service, tools as T
from finlit.ask.writercheck import GENERAL_LABEL
from test_ask import RATIOS, FakeClient, FakeGateway, ask, events_of  # noqa: F401
from test_ask_answer_v2 import admin_with_mfa
from test_auth import anon, app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration
REQ = httpx.Request("POST", "https://api.openai.com/v1/responses")


# ------------------------------------------------------------------------------------------------------------------ a scripted ChatGPT

def oa_usage(i=1000, o=50, cached=0):
    return NS(input_tokens=i, output_tokens=o, input_tokens_details=NS(cached_tokens=cached), total_tokens=i + o)


class OAStream:
    def __init__(self, turn):
        self.turn = turn

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    def __aiter__(self):
        async def gen():
            if self.turn.get("web"):
                yield NS(type="response.web_search_call.in_progress")
            for t in self.turn.get("text", []):
                yield NS(type="response.output_text.delta", delta=t)
            if self.turn.get("fail_after_text"):
                raise self.turn["fail_after_text"]
        return gen()

    async def get_final_response(self):
        out: List[Any] = [NS(type="reasoning", id="rs_1")]
        out += [NS(type="web_search_call", id="ws_1")] * int(self.turn.get("web", 0))
        if self.turn.get("text"):
            out.append(NS(type="message", content=[NS(type="output_text", text="".join(self.turn["text"]))]))
        if self.turn.get("refusal"):
            out.append(NS(type="message", content=[NS(type="refusal", refusal="no")]))
        out += [NS(type="function_call", call_id=f"call_{i}", name=n, arguments=a if isinstance(a, str) else json.dumps(a))
                for i, (n, a) in enumerate(self.turn.get("calls", []))]
        status = "incomplete" if self.turn.get("incomplete") else "completed"
        return NS(output=out, status=status, incomplete_details=NS(reason=self.turn.get("incomplete")) if self.turn.get("incomplete") else None,
                  usage=oa_usage(*self.turn.get("usage", (1000, 50, 0))))


class OAClient:
    """Answers each request with the next scripted turn (or raises the scripted error) and keeps every request's parameters."""

    def __init__(self, turns: List[Any]):
        self.turns, self.calls = list(turns), []
        self.responses = self

    def stream(self, **params):
        self.calls.append({**params, "input": list(params["input"])})
        turn = self.turns.pop(0)
        if isinstance(turn, Exception):
            raise turn
        return OAStream(turn)


def bad_request(text: str) -> openai.BadRequestError:
    return openai.BadRequestError(text, response=httpx.Response(400, request=REQ), body=None)


async def oa_collect(client, gw, question="What is TCS's ROE?", **kw):
    events: List[tuple] = []

    async def emit(e, d):
        events.append((e, d))
    msgs = service.build_messages([], question, None, "silver")
    res = await OE.answer(client, "gpt-6-luna", gw, msgs, emit, **kw)
    return res, events, msgs


# ------------------------------------------------------------------------------------------------------------------ the ChatGPT engine (no database)

def test_chatgpt_gets_finlits_own_tools_and_openais_web_search_indian_results_first(monkeypatch):
    assert not any(d["type"] == "web_search" for d in OE.definitions())     # WRITER PR 2: no web search; its settings, for when it is back on:
    monkeypatch.setattr(T, "WEB_ON", True)
    defs = OE.definitions()
    names = [d["name"] for d in defs if d["type"] == "function"]
    assert names == [d["name"] for d in T.definitions(account=False) if "input_schema" in d]   # W1b: never the account tools
    assert all(set(d) == {"type", "name", "description", "parameters", "strict"} for d in defs if d["type"] == "function")
    assert defs[-1] == {"type": "web_search", "user_location": {"type": "approximate", "country": "IN", "timezone": "Asia/Kolkata"}}


def test_the_conversation_in_claudes_shape_becomes_responses_input():
    msgs = service.build_messages([{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Hello."}], "And TCS?", None, "gold")
    service.with_prefetches(msgs, [("get_company_card", {"symbol": "TCS"}, {"text": "card text", "error": False})])
    items = OE.to_input(msgs)
    assert items[0] == {"role": "user", "content": "Hi"} and items[1] == {"role": "assistant", "content": "Hello."}
    assert items[2]["role"] == "user" and "And TCS?" in items[2]["content"]
    assert items[3] == {"type": "function_call", "call_id": service.PREFETCH_ID, "name": "get_company_card", "arguments": '{"symbol": "TCS"}'}
    assert items[4] == {"type": "function_call_output", "call_id": service.PREFETCH_ID, "output": "card text"}
    claude_web = [{"role": "assistant", "content": [{"type": "server_tool_use", "id": "s"}, {"type": "web_search_tool_result", "tool_use_id": "s"},
                                                     {"type": "text", "text": "From the web."}]}]
    assert OE.to_input(claude_web) == [{"role": "assistant", "content": "From the web."}]      # Claude's own web blocks are left out


async def test_chatgpt_reads_a_tool_as_the_member_then_streams_the_answer_with_the_same_settings():
    client = OAClient([{"text": ["Let me check."], "calls": [("get_ratios", {"symbol": "tcs"})]}, {"text": ["TCS's ROE was ", "41.2% in FY2026."]}])
    gw = FakeGateway({"/api/stocks/TCS/ratios": RATIOS})
    res, events, msgs = await oa_collect(client, gw)
    assert res["text"] == "TCS's ROE was 41.2% in FY2026." and res["tools"] == ["get_ratios"] and res["stop"] == "end_turn"
    assert ("status", {"text": "Reading the ratios (TCS)"}) in events and ("replace", {"text": ""}) in events      # the lead-in is cleared
    p = client.calls[0]
    assert p["model"] == "gpt-6-luna" and p["instructions"] == service.SYSTEM and p["store"] is False and p["prompt_cache_key"] == OE.CACHE_KEY
    assert p["reasoning"] == {"effort": "low"} and p["max_output_tokens"] == service.MAX_TOKENS and "max_tool_calls" not in p   # WRITER PR 2: no web search to bound
    assert "tool_choice" not in p
    second = client.calls[1]["input"]
    assert second[-2] == {"type": "function_call", "call_id": "call_0", "name": "get_ratios", "arguments": '{"symbol": "tcs"}'}
    assert second[-1]["type"] == "function_call_output" and second[-1]["call_id"] == "call_0" and "41.2" in second[-1]["output"]
    assert not any(i.get("type") in ("reasoning", "web_search_call") for i in second)                # nothing that needs storing at OpenAI
    # the round is also kept in Claude's shape, for the question memory
    assert msgs[-2]["content"][0] == {"type": "tool_use", "id": "call_0", "name": "get_ratios", "input": {"symbol": "tcs"}}
    assert msgs[-1]["content"][0]["type"] == "tool_result" and "41.2" in msgs[-1]["content"][0]["content"]
    assert gw.paths == ["/api/stocks/TCS/ratios"]


async def test_usage_is_counted_as_claudes_is_fresh_input_apart_from_cache_reads_and_web_searches():
    client = OAClient([{"text": ["From the web."], "web": 2, "usage": (5000, 120, 4000)}])
    res, events, _ = await oa_collect(client, FakeGateway({}), "What happened at the RBI meeting?")
    assert res["usage"] == {"input": 1000, "output": 120, "cache_read": 4000, "cache_write": 0, "web_searches": 2, "cost_micro": 0}
    assert ("status", {"text": "Searching the web"}) in events


async def test_out_of_room_before_the_answer_writes_from_what_was_read_with_no_tools():
    client = OAClient([{"incomplete": "max_output_tokens"}, {"text": ["Written from what was read."]}])
    res, _, _ = await oa_collect(client, FakeGateway({}))
    assert res["text"] == "Written from what was read." and client.calls[1]["tool_choice"] == "none"


async def test_a_cut_answer_ends_with_the_plain_marker():
    res, _, _ = await oa_collect(OAClient([{"text": ["Half an answer"], "incomplete": "max_output_tokens"}]), FakeGateway({}))
    assert res["text"].endswith(service.CUT_SHORT) and res["stop"] == "max_tokens"


async def test_a_model_that_refuses_the_reasoning_setting_or_the_web_search_is_asked_again_without_it(monkeypatch):
    monkeypatch.setattr(T, "WEB_ON", True)       # WRITER PR 2: the web is off; the refusal path is kept for when it is turned back on
    client = OAClient([bad_request("Unsupported parameter: 'reasoning.effort' is not supported with this model."),
                       bad_request("Tool 'web_search' is not supported with this model."), {"text": ["P/E is price over earnings."]}])
    res, _, _ = await oa_collect(client, FakeGateway({}), "What is P/E?")
    assert res["text"] == "P/E is price over earnings."
    assert "reasoning" not in client.calls[1] and "reasoning" not in client.calls[2]
    assert not any(d["type"] == "web_search" for d in client.calls[2]["tools"]) and "max_tool_calls" not in client.calls[2]


async def test_any_other_refused_request_reaches_the_caller():
    with pytest.raises(openai.BadRequestError):
        await oa_collect(OAClient([bad_request("Invalid input item.")]), FakeGateway({}))


async def test_bad_tool_arguments_are_an_error_the_model_sees_not_a_crash():
    client = OAClient([{"calls": [("get_ratios", "{not json")]}, {"text": ["Could not read it."]}])
    res, _, _ = await oa_collect(client, FakeGateway({}))
    out = client.calls[1]["input"][-1]
    assert out["type"] == "function_call_output" and "not valid JSON" in out["output"] and res["text"] == "Could not read it."


async def test_an_advice_like_chatgpt_answer_is_withdrawn_like_claudes():
    res, events, _ = await oa_collect(OAClient([{"text": ["You should buy TCS now."]}]), FakeGateway({}))
    assert res["stop"] == "withdrawn" and res["text"] == service.WITHDRAWN and ("replace", {"text": service.WITHDRAWN}) in events


async def test_a_refusal_with_no_words_returns_refusal():
    res, _, _ = await oa_collect(OAClient([{"refusal": True}]), FakeGateway({}))
    assert res["stop"] == "refusal" and res["text"] == ""


# ------------------------------------------------------------------------------------------------------------------ the switch (no database)

def settings(claude=True, openai_key=True, model="claude-haiku-5-5"):
    return NS(anthropic_api_key="sk-a" if claude else "", openai_api_key="sk-o" if openai_key else "", ask_model=model,
              ask_openai_model="gpt-6-luna", ask_max_tokens=6000)


def test_claude_only_by_default_and_an_engine_without_its_key_is_never_chosen():
    st = settings()
    assert engines.choose(st, dict(engines.DEFAULT), "u1") == "claude"
    assert engines.choose(st, {"mode": "openai"}, "u1") == "openai"
    assert engines.choose(settings(openai_key=False), {"mode": "openai"}, "u1") == "claude"
    assert engines.choose(settings(claude=False), {"mode": "claude"}, "u1") == "openai"
    assert engines.choose(settings(claude=False, openai_key=False), {"mode": "claude"}, "u1") is None


def test_both_keeps_each_member_on_one_engine_by_the_share():
    st = settings()
    ids = [f"user-{i}" for i in range(400)]
    picks = {u: engines.choose(st, {"mode": "both", "share": 30}, u) for u in ids}
    assert all(engines.choose(st, {"mode": "both", "share": 30}, u) == picks[u] for u in ids)          # the same every time
    share = sum(1 for v in picks.values() if v == "openai") / len(ids)
    assert 0.22 < share < 0.38
    assert {engines.choose(st, {"mode": "both", "share": 0}, u) for u in ids} == {"claude"}
    assert {engines.choose(st, {"mode": "both", "share": 100}, u) for u in ids} == {"openai"}


def test_an_administrator_may_ask_one_engine_on_purpose_but_never_one_without_its_key():
    assert engines.choose(settings(), {"mode": "claude"}, "u", override="openai") == "openai"
    assert engines.choose(settings(openai_key=False), {"mode": "claude"}, "u", override="openai") == "claude"


def test_the_chatgpt_model_is_the_consoles_choice_from_the_list_else_the_servers_default():
    st = settings()
    assert engines.openai_model(st, {"openaiModel": "gpt-6.2-sol"}) == "gpt-6.2-sol"
    assert engines.openai_model(st, {"openaiModel": "gpt-unknown"}) == "gpt-6-luna"
    assert engines.openai_model(st, {"openaiModel": ""}) == "gpt-6-luna"


def test_cost_per_engine_from_the_price_tables():
    u = {"input": 15000, "cache_read": 25000, "cache_write": 2000, "output": 2000, "web_searches": 1}
    assert engines.cost("claude-haiku-5-5", u) == pytest.approx((15000 * .10 + 25000 * .01 + 2000 * .125 + 2000 * .50) / 1e6 + 0.01, abs=1e-4)
    assert engines.cost("gpt-6-luna", u) == pytest.approx((15000 * .10 + 25000 * .01 + 2000 * .50) / 1e6 + 0.01, abs=1e-4)   # no cache-write price


async def run_engine(engine, cfg, claude, oa, st=None):
    st = st or settings()
    engines._openai_clients["sk-o"] = oa
    events: List[tuple] = []

    async def emit(e, d):
        events.append((e, d))
    msgs = service.build_messages([], "What is P/E?", None, "silver")
    res = await engines.answer(engine, st, cfg, FakeGateway({}), msgs, emit, None, "low", lambda key: claude)
    return res, events


async def test_the_other_engine_answers_when_one_fails_before_any_word_reached_the_member():
    oa = OAClient([openai.APIConnectionError(request=REQ)])
    res, events = await run_engine("openai", {"fallback": True}, FakeClient([{"text": ["P/E is price over earnings."]}]), oa)
    assert res["engine"] == "claude" and res["fellBack"] == "openai" and res["model"] == "claude-haiku-5-5"
    assert res["text"] == "P/E is price over earnings." and ("status", {"text": "Answering another way"}) in events


async def test_a_stand_in_answers_whole_even_after_words_reached_the_member_task_771():
    """Task #771 (gap 2): words already on the member's screen and then a failure: the half answer is cleared and the stand-in writes it whole,
    never a half answer with an error under it."""
    res, events = await run_engine("openai", {"fallback": True}, FakeClient([{"text": ["Whole answer."]}]),
                                   OAClient([{"text": ["Half"], "fail_after_text": openai.APIConnectionError(request=REQ)}]))
    assert res["engine"] == "claude" and res["fellBack"] == "openai" and res["text"] == "Whole answer."
    names = [e for e, _ in events]
    assert ("replace", {"text": ""}) in events and names.index("replace") > names.index("text")     # cleared after the half, before the whole


async def test_without_a_stand_in_a_passing_fault_is_asked_once_more_then_reaches_the_caller_task_771():
    """Switched off, or no other key: no stand-in; a passing fault (connection) is retried once on the same engine, then the error reaches the
    caller (ask/api.py answers from FinLit's own data, ask/ladder.py)."""
    oa = OAClient([openai.APIConnectionError(request=REQ), {"text": ["Second try."]}])
    res, events = await run_engine("openai", {"fallback": False}, FakeClient([{"text": ["x"]}]), oa)
    assert res["engine"] == "openai" and res["text"] == "Second try." and res["fellBack"] == "openai"
    with pytest.raises(openai.APIConnectionError):
        await run_engine("openai", {"fallback": False}, FakeClient([{"text": ["x"]}]),
                         OAClient([openai.APIConnectionError(request=REQ), openai.APIConnectionError(request=REQ)]))
    with pytest.raises(openai.APIConnectionError):
        await run_engine("openai", {"fallback": True}, FakeClient([{"text": ["x"]}]),
                         OAClient([openai.APIConnectionError(request=REQ), openai.APIConnectionError(request=REQ)]), st=settings(claude=False))


async def test_claude_answers_through_the_switch_as_before():
    res, _ = await run_engine("claude", dict(engines.DEFAULT), FakeClient([{"text": ["P/E is price over earnings."]}]), OAClient([]))
    assert res["engine"] == "claude" and res["text"] == "P/E is price over earnings." and "fellBack" not in res


# ------------------------------------------------------------------------------------------------------------------ with the database

def enable_both(app, claude, oa, openai_key=True):
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="sk-test", openai_api_key="sk-oa" if openai_key else "")
    ask_api._clients["sk-test"] = claude
    engines._openai_clients["sk-oa"] = oa
    engines.reset()


async def set_mode(app, mode, share=50, fallback=True):
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE ask_engine SET mode = $1, openai_share = $2, fallback = $3, openai_model = '' WHERE id = 1", mode, share, fallback)
    engines.reset()


async def fresh_switch(app):
    """The switch as migration 164 leaves it (column defaults), whatever an earlier test or run on the same database stored."""
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ask_engine")
        await conn.execute("INSERT INTO ask_engine (id) VALUES (1)")
    engines.reset()


@pg
async def test_claude_only_until_an_administrator_changes_it(app):
    await fresh_switch(app)
    async with app.state.store.pool.acquire() as conn:
        r = await conn.fetchrow("SELECT mode, openai_share, fallback, openai_model FROM ask_engine WHERE id = 1")
    assert dict(r) == {"mode": "claude", "openai_share": 50, "fallback": True, "openai_model": ""}
    claude, oa = FakeClient([{"text": ["From Claude."]}]), OAClient([])
    enable_both(app, claude, oa)
    m = await signed_in(app, "e1@example.com", plan="silver")
    r, ev = await ask(m, "What is P/E?", engine="openai")                       # a member cannot pick an engine
    assert r.status_code == 200 and ev[-1][0] == "done" and ev[-1][1]["engine"] == "claude" and oa.calls == []


@pg
async def test_chatgpt_answers_when_switched_on_and_the_counters_and_cache_say_so(app):
    await fresh_switch(app)
    await set_mode(app, "openai")
    claude, oa = FakeClient([]), OAClient([{"text": ["P/E is price divided by earnings per share."]}])
    enable_both(app, claude, oa)
    m = await signed_in(app, "e2@example.com", plan="silver")
    r, ev = await ask(m, "What is P/E ratio exactly?")
    assert r.status_code == 200 and "".join(d["text"] for e, d in ev if e == "text") == "P/E is price divided by earnings per share.\n\n" + GENERAL_LABEL   # WRITER PR 2: labelled
    assert ev[-1][1]["engine"] == "openai" and claude.calls == [] and len(oa.calls) == 1
    from datetime import datetime
    day = datetime.now(service.IST).date().isoformat()
    per = await app.state.store.redis.hgetall(f"ask:usage:{day}:openai")
    per = {(k.decode() if isinstance(k, bytes) else k): int(v) for k, v in per.items()}
    assert per["questions"] >= 1 and per["model:gpt-6-luna"] >= 1
    m2 = await signed_in(app, "e3@example.com", plan="silver")                 # the same question, same plan, same day: from the cache
    r2, ev2 = await ask(m2, "What is P/E ratio exactly?")
    assert ev2[0][1]["cached"] is True and ev2[-1][1]["engine"] == "openai" and len(oa.calls) == 1
    await set_mode(app, "claude")


@pg
async def test_administrators_ask_one_engine_on_purpose(app):
    await fresh_switch(app)
    await set_mode(app, "claude")
    claude, oa = FakeClient([]), OAClient([{"text": ["From ChatGPT."]}])
    enable_both(app, claude, oa)
    a = await admin_with_mfa(app, "eng-admin@example.com")
    r, ev = await ask(a, "What is a P/B ratio?", engine="openai", check=True)
    done = ev[-1][1]
    assert done["engine"] == "openai" and done["check"]["engine"] == "openai" and done["check"]["model"] == "gpt-6-luna"


@pg
async def test_the_console_switch_is_for_administrators_audited_and_needs_the_chatgpt_key(app):
    await fresh_switch(app)
    enable_both(app, FakeClient([]), OAClient([]), openai_key=False)
    m = await signed_in(app, "e4@example.com", plan="gold")
    assert (await m.get("/api/admin/ask-engine")).status_code in (401, 403)
    a = await admin_with_mfa(app, "eng-admin2@example.com")
    g = (await a.get("/api/admin/ask-engine")).json()
    assert g["mode"] == "claude" and g["keys"] == {"claude": True, "openai": False, "perplexity": False} and g["openaiModels"][0] == "gpt-6-luna"
    r = await a.put("/api/admin/ask-engine", json={"mode": "both", "share": 30, "fallback": True, "openaiModel": ""})
    assert r.status_code == 409 and "OPENAI_API_KEY" in r.json()["detail"]
    enable_both(app, FakeClient([]), OAClient([]))
    assert (await a.put("/api/admin/ask-engine", json={"mode": "both", "share": 30, "fallback": True, "openaiModel": "gpt-x"})).status_code == 422
    r = await a.put("/api/admin/ask-engine", json={"mode": "both", "share": 30, "fallback": False, "openaiModel": "gpt-5.6-luna"})
    s = r.json()
    assert r.status_code == 200 and (s["mode"], s["share"], s["fallback"], s["openaiModelInUse"]) == ("both", 30, False, "gpt-5.6-luna")
    async with app.state.store.pool.acquire() as conn:
        audit = await conn.fetchrow("SELECT meta FROM audit_events WHERE action = 'ask.engine' ORDER BY id DESC LIMIT 1")
    meta = json.loads(audit["meta"]) if isinstance(audit["meta"], str) else audit["meta"]
    assert meta["after"]["mode"] == "both" and meta["before"]["mode"] == "claude"
    await set_mode(app, "claude")


@pg
async def test_a_thumbs_vote_on_an_answer_keeps_the_engine_that_wrote_it(app):
    await fresh_switch(app)
    from test_ai_feedback_366 import vote
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ai_feedback")
    m = await signed_in(app, "e5@example.com", plan="silver")
    assert (await m.post("/api/ai-feedback", json=vote(engine="openai", rating=-1))).status_code == 201
    assert (await m.post("/api/ai-feedback", json=vote(surface="prism_summary", engine="openai"))).status_code == 201
    async with app.state.store.pool.acquire() as conn:
        rows = {r["surface"]: r["engine"] for r in await conn.fetch("SELECT surface, engine FROM ai_feedback")}
    assert rows == {"ask": "openai", "prism_summary": None}                      # only an Ask answer has an engine
    assert (await m.post("/api/ai-feedback", json=vote(engine="gemini"))).status_code == 422
    a = await admin_with_mfa(app, "eng-admin3@example.com")
    by = (await a.get("/api/admin/ai-feedback")).json()["byEngine"]
    assert by == [{"engine": "openai", "up": 0, "down": 1}]


@pg
async def test_the_answer_check_cannot_ask_chatgpt_without_its_key(app):
    await fresh_switch(app)
    enable_both(app, FakeClient([]), OAClient([]), openai_key=False)
    a = await admin_with_mfa(app, "eng-admin4@example.com")
    r = await a.post("/api/admin/ask-check", json={"style": "v1", "engine": "openai"})
    assert r.status_code == 503 and "OPENAI_API_KEY" in r.json()["detail"]
    assert (await a.get("/api/admin/ask-check")).json()["engines"] == {"claude": True, "openai": False, "perplexity": False}


# ------------------------------------------------------------------------------------------------------------------ the Claude model (5 Dec 2026)
# The founder: "upgrade it to Sonnet". Console > FinLit AI > Engine picks Haiku, Sonnet or Opus; the server default (ASK_MODEL unset) is Sonnet.

def test_the_server_default_claude_model_is_sonnet(monkeypatch):
    from finlit.config import Settings
    monkeypatch.delenv("ASK_MODEL", raising=False)
    assert Settings().ask_model == "claude-sonnet-5-5"
    monkeypatch.setenv("ASK_MODEL", "claude-haiku-5-5")
    assert Settings().ask_model == "claude-haiku-5-5"


def test_the_claude_model_is_the_consoles_choice_from_the_list_else_the_servers_default():
    st = settings(model="claude-sonnet-5-5")
    assert engines.claude_model(st, {"claudeSelected": "claude-haiku-5-5"}) == "claude-haiku-5-5"
    assert engines.claude_model(st, {"claudeSelected": "claude-opus-5-5"}) == "claude-opus-5-5"
    assert engines.claude_model(st, {"claudeSelected": "claude-unknown"}) == "claude-sonnet-5-5"
    assert engines.claude_model(st, {"claudeSelected": ""}) == engines.claude_model(st, dict(engines.DEFAULT)) == "claude-sonnet-5-5"
    assert engines.model_of("claude", st, {"claudeSelected": "claude-opus-5-5"}) == "claude-opus-5-5"
    assert engines.cost("claude-sonnet-5-5", {"input": 1_000_000}) == pytest.approx(2.0)


async def test_claude_answers_with_the_consoles_model():
    claude = FakeClient([{"text": ["P/E is price over earnings."]}])
    res, _ = await run_engine("claude", {**engines.DEFAULT, "claudeSelected": "claude-opus-5-5"}, claude, OAClient([]),
                              st=settings(model="claude-sonnet-5-5"))
    assert res["model"] == "claude-opus-5-5" and claude.calls[0]["model"] == "claude-opus-5-5"


@pg
async def test_administrators_pick_the_claude_model_and_members_answers_use_it(app):
    await fresh_switch(app)
    async with app.state.store.pool.acquire() as conn:
        r = await conn.fetchrow("SELECT claude_model FROM ask_engine WHERE id = 1")
    assert r["claude_model"] == ""                                               # migration 168: the server's default until someone picks
    claude = FakeClient([{"text": ["From Haiku."]}])
    enable_both(app, claude, OAClient([]), openai_key=False)
    a = await admin_with_mfa(app, "eng-admin3@example.com")
    g = (await a.get("/api/admin/ask-engine")).json()
    assert g["claudeSelected"] == "" and g["claudeModel"] == g["claudeDefault"] == app.state.settings.ask_model
    assert g["claudeModels"] == ["claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"]
    bad = await a.put("/api/admin/ask-engine", json={"mode": "claude", "share": 50, "fallback": True, "openaiModel": "", "claudeSelected": "claude-x"})
    assert bad.status_code == 422 and "claude-haiku-5-5" in bad.json()["detail"]
    r = await a.put("/api/admin/ask-engine", json={"mode": "claude", "share": 50, "fallback": True, "openaiModel": "", "claudeSelected": "claude-haiku-5-5"})
    assert r.status_code == 200 and (r.json()["claudeSelected"], r.json()["claudeModel"]) == ("claude-haiku-5-5", "claude-haiku-5-5")
    async with app.state.store.pool.acquire() as conn:
        audit = await conn.fetchrow("SELECT meta FROM audit_events WHERE action = 'ask.engine' ORDER BY id DESC LIMIT 1")
    meta = json.loads(audit["meta"]) if isinstance(audit["meta"], str) else audit["meta"]
    assert meta["after"]["claudeSelected"] == "claude-haiku-5-5" and meta["before"]["claudeSelected"] == ""
    m = await signed_in(app, "e9@example.com", plan="silver")
    r, ev = await ask(m, "What is a Haiku-written P/E answer?")
    assert r.status_code == 200 and claude.calls[0]["model"] == "claude-haiku-5-5" and ev[-1][1]["engine"] == "claude"
    await fresh_switch(app)
