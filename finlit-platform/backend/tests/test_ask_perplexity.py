"""FinLit AI on Perplexity, the three-engine switch and the cost table (ask/perplexity_engine.py, ask/engine.py; the owner, 7 Dec 2026: "i have to
also check the perpexility in our AI ... put option in backend of switching and multipl model working ... also its cost monitoring table" and
"that should also work on our rules which are set over others").

Perplexity is a scripted fake here (no key, no cost). What must hold:
- Perplexity answers under FinLit's rules: the same instructions, FinLit's same tools run as the member, the same limits, the no-advice check;
  its own web search with Indian results first; nothing stored; the exact price it reports is kept.
- A setting Perplexity refuses is dropped and the request asked again; a model that takes no custom tools answers from what was read and the
  web; a stream that fails is an error the fallback can catch.
- The switch: one engine, a split by shares (each member kept on one engine), a route by the kind of question, a fallback order, daily budgets;
  never an engine without its key; administrators only, audited, checked before it is saved.
- The cost table: one row per fresh answer (exact for Perplexity), totals, the month's projection, votes per engine, CSV."""

import dataclasses
import json
from datetime import date
from types import SimpleNamespace as NS
from typing import Any, Dict, List

import httpx
import openai
import pytest

from conftest import TEST_BUDGETS
from finlit.ask import api as ask_api, engine as engines, openai_engine as OE, perplexity_engine as PX, service, tools as T
from test_ask import RATIOS, FakeClient, FakeGateway, ask, events_of  # noqa: F401
from test_ask_answer_v2 import admin_with_mfa
from test_ask_engine import OAClient, bad_request, fresh_switch, oa_usage
from test_auth import anon, app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration
REQ = httpx.Request("POST", "https://api.perplexity.ai/v1/responses")


# ------------------------------------------------------------------------------------------------------------------ a scripted Perplexity

class PXStream:
    """Perplexity's raw event stream for one scripted turn: the words, then response.completed with the finished response (or response.failed)."""

    def __init__(self, turn):
        self.turn = turn

    def __aiter__(self):
        async def gen():
            if self.turn.get("web"):
                yield NS(type="response.web_search_call.in_progress")
            for t in self.turn.get("text", []):
                yield NS(type="response.output_text.delta", delta=t)
            if self.turn.get("failed"):
                yield NS(type="response.failed", response=NS(error=NS(message=self.turn["failed"])))
                return
            out: List[Any] = []
            if self.turn.get("web"):
                out.append(NS(type="search_results", results=[NS(url="https://www.rbi.org.in/x", title="RBI")]))
            if self.turn.get("text"):
                out.append(NS(type="message", content=[NS(type="output_text", text="".join(self.turn["text"]))]))
            out += [NS(type="function_call", call_id=f"call_{i}", name=n, arguments=json.dumps(a)) for i, (n, a) in enumerate(self.turn.get("calls", []))]
            u = oa_usage(*self.turn.get("usage", (1000, 50, 0)))
            if "cost" in self.turn:
                u.cost = NS(total_cost=self.turn["cost"], currency="USD")
            if not self.turn.get("no_completed"):
                yield NS(type="response.completed", response=NS(output=out, status="completed", incomplete_details=None, usage=u))
        return gen()


class PXClient:
    def __init__(self, turns: List[Any]):
        self.turns, self.calls = list(turns), []
        self.responses = self

    async def create(self, **params):
        assert params.pop("stream") is True
        self.calls.append({**params, "input": list(params["input"])})
        turn = self.turns.pop(0)
        if isinstance(turn, Exception):
            raise turn
        return PXStream(turn)


async def px_collect(client, gw, question="What is TCS's ROE?", model="perplexity/sonar"):
    events: List[tuple] = []

    async def emit(e, d):
        events.append((e, d))
    msgs = service.build_messages([], question, None, "silver")
    res = await PX.answer(client, model, gw, msgs, emit)
    return res, events, msgs


# ------------------------------------------------------------------------------------------------------------------ Perplexity under FinLit's rules

def test_perplexity_gets_finlits_own_tools_then_its_web_search_indian_results_first():
    defs = PX.definitions()
    assert [d["name"] for d in defs if d["type"] == "function"] == [d["name"] for d in T.definitions(account=False) if "input_schema" in d]   # W1b
    web = [d for d in defs if d["type"] == "web_search"]
    assert web == [{"type": "web_search", "user_location": {"country": "IN"}, "max_results": 8}]
    assert PX.BASE_URL == "https://api.perplexity.ai/v1" and PX.DEFAULT_MODEL in PX.MODELS


async def test_perplexity_reads_a_tool_as_the_member_then_streams_the_answer_with_finlits_instructions():
    gw = FakeGateway({"/api/stocks/TCS/ratios": RATIOS})
    client = PXClient([{"calls": [("get_ratios", {"symbol": "TCS"})], "cost": 0.0012},
                       {"text": ["TCS's ROE was ", "51.2% in FY26."], "cost": 0.0008}])
    res, events, msgs = await px_collect(client, gw)
    assert res["text"] == "TCS's ROE was 51.2% in FY26." and res["stop"] == "end_turn" and res["tools"] == ["get_ratios"]
    first = client.calls[0]
    assert first["instructions"] == service.SYSTEM and first["store"] is False and first["model"] == "perplexity/sonar"     # the same rules
    assert first["extra_body"] == {"max_steps": PX.MAX_STEPS}
    assert {"type": "web_search", "user_location": {"country": "IN"}, "max_results": 8} in first["tools"]
    assert gw.paths == ["/api/stocks/TCS/ratios"]                                # FinLit's own tool, run as the member
    assert [e for e, _ in events].count("text") == 2
    assert res["usage"]["cost_micro"] == 2000 and engines.exact(res["usage"]) and engines.cost("perplexity/sonar", res["usage"]) == pytest.approx(0.002)
    assert msgs[-2]["content"][0]["type"] == "tool_use" and msgs[-1]["content"][0]["type"] == "tool_result"   # Claude's shape, for the memory


async def test_perplexitys_web_search_is_counted_and_said_while_it_searches():
    res, events, _ = await px_collect(PXClient([{"text": ["The RBI held the repo rate."], "web": 1}]), FakeGateway({}), "What did the RBI do today?")
    assert res["usage"]["web_searches"] == 1 and ("status", {"text": "Searching the web"}) in events


async def test_an_advice_like_perplexity_answer_is_withdrawn_like_every_engines():
    res, events, _ = await px_collect(PXClient([{"text": ["You should buy TCS now, it will go up."]}]), FakeGateway({}))
    assert res["text"] == service.WITHDRAWN and res["stop"] == "withdrawn" and ("replace", {"text": service.WITHDRAWN}) in events


async def test_a_setting_perplexity_refuses_is_dropped_and_the_request_asked_again():
    client = PXClient([bad_request("Unknown parameter: parallel_tool_calls"), bad_request("prompt_cache_key is not supported"),
                       {"text": ["P/E is price over earnings."]}])
    res, _, _ = await px_collect(client, FakeGateway({}), "What is P/E?")
    assert res["text"] == "P/E is price over earnings." and len(client.calls) == 3
    assert "parallel_tool_calls" in client.calls[0] and "parallel_tool_calls" not in client.calls[1]
    assert "prompt_cache_key" in client.calls[1] and "prompt_cache_key" not in client.calls[2] and "parallel_tool_calls" not in client.calls[2]


async def test_a_model_without_custom_tools_answers_from_what_was_read_and_the_web():
    client = PXClient([bad_request("Model perplexity/sonar does not support function tools"), {"text": ["From the web."]}])
    res, _, _ = await px_collect(client, FakeGateway({}), "What is P/E?")
    assert res["text"] == "From the web." and all(d["type"] == "web_search" for d in client.calls[1]["tools"])


async def test_any_other_refusal_or_a_failed_stream_reaches_the_caller():
    with pytest.raises(openai.BadRequestError):
        await px_collect(PXClient([bad_request("Your input is too long.")]), FakeGateway({}))
    with pytest.raises(openai.APIError):
        await px_collect(PXClient([{"failed": "overloaded"}]), FakeGateway({}))
    with pytest.raises(openai.APIError):
        await px_collect(PXClient([{"text": [], "no_completed": True}]), FakeGateway({}))


def test_the_openai_engine_still_sends_its_own_settings():
    assert OE.OPENAI.name == "openai" and not OE.OPENAI.raw_stream and OE.OPENAI.cache_key and OE.OPENAI.optional == ()


# ------------------------------------------------------------------------------------------------------------------ the switch (no database)

def settings(claude=True, openai_key=True, px=True):
    return NS(anthropic_api_key="sk-a" if claude else "", openai_api_key="sk-o" if openai_key else "", perplexity_api_key="pplx-1" if px else "",
              ask_model="claude-haiku-5-5", ask_openai_model="gpt-6-luna", ask_perplexity_model="", ask_max_tokens=6000)


def test_perplexity_only_and_never_without_its_key():
    assert engines.choose(settings(), {"mode": "perplexity"}, "u") == "perplexity"
    assert engines.choose(settings(px=False), {"mode": "perplexity"}, "u") == "claude"
    assert engines.choose(settings(), {"mode": "claude"}, "u", override="perplexity") == "perplexity"
    assert engines.choose(settings(px=False), {"mode": "claude"}, "u", override="perplexity") == "claude"
    assert engines.keys(settings()) == {"claude": True, "openai": True, "perplexity": True}


def test_split_keeps_each_member_on_one_engine_by_the_shares():
    st, cfg = settings(), {"mode": "split", "shares": {"claude": 40, "openai": 30, "perplexity": 30}}
    ids = [f"member-{i}" for i in range(600)]
    picks = {u: engines.choose(st, cfg, u) for u in ids}
    assert all(engines.choose(st, cfg, u) == picks[u] for u in ids)
    share = {e: sum(1 for v in picks.values() if v == e) / len(ids) for e in engines.ENGINES}
    assert 0.32 < share["claude"] < 0.48 and 0.22 < share["openai"] < 0.38 and 0.22 < share["perplexity"] < 0.38
    assert {engines.choose(st, {"mode": "split", "shares": {"perplexity": 100}}, u) for u in ids} == {"perplexity"}


def test_route_sends_each_kind_of_question_to_its_engine():
    st, cfg = settings(), {"mode": "route", "routes": {"news": "perplexity", "economy": "perplexity", "financials": "openai", "default": "claude"}}
    assert engines.choose(st, cfg, "u", qtypes=["news"]) == "perplexity"
    assert engines.choose(st, cfg, "u", qtypes=["financials", "news"]) == "openai"          # the first type that has a route
    assert engines.choose(st, cfg, "u", qtypes=["concept"]) == "claude"
    assert engines.choose(settings(px=False), cfg, "u", qtypes=["news"]) == "claude"        # no key: the fallback order
    assert engines.clean_routes({"news": "perplexity", "nonsense": "claude", "funds": "gemini"}) == {"news": "perplexity"}


def test_a_daily_budget_skips_an_engine_until_midnight_but_never_leaves_members_without_an_answer():
    st = settings()
    # since 24 Dec 2026 an engine with no budget never answers (tests/test_writer_cap.py): ChatGPT and Claude have budgets here to stand in
    cfg = {"mode": "perplexity", "budgets": {"perplexity": 2.0, "openai": 2.0, "claude": 2.0}, "order": ["perplexity", "openai", "claude"]}
    assert engines.choose(st, cfg, "u", spent={"perplexity": 1.99, "openai": 0.0, "claude": 0.0}) == "perplexity"
    assert engines.choose(st, cfg, "u", spent={"perplexity": 2.0, "openai": 0.0, "claude": 0.0}) == "openai"
    cfg_all = {**cfg, "budgets": {"perplexity": 1, "openai": 1, "claude": 1}}
    assert engines.choose(st, cfg_all, "u", spent={"perplexity": 5, "openai": 5, "claude": 5}) == "perplexity"
    assert engines.clean_budgets({"perplexity": 0, "openai": -3, "claude": 2.555, "x": 1}) == {"claude": 2.56}


def test_the_fallback_order_is_each_engine_once_in_the_order_given():
    assert engines.clean_order(["perplexity", "perplexity", "gemini"]) == ["perplexity", "claude", "openai"]
    assert engines.usable(settings(openai_key=False), {"order": ["openai", "perplexity", "claude"], "budgets": dict(TEST_BUDGETS)},
                          {e: 0.0 for e in engines.ENGINES}) == ["perplexity", "claude"]      # each with a budget (the cap fails closed since 24 Dec)


def test_the_perplexity_model_is_the_consoles_choice_else_the_servers_default_else_sonar():
    st = settings()
    assert engines.perplexity_model(st, {"perplexityModel": "openai/gpt-6-luna"}) == "openai/gpt-6-luna"
    assert engines.perplexity_model(st, {"perplexityModel": "made-up"}) == "perplexity/sonar"
    assert engines.perplexity_model(dataclasses.replace(Box(), ask_perplexity_model="anthropic/claude-haiku-5-5"), {}) == "anthropic/claude-haiku-5-5"
    assert engines.model_of("perplexity", st, {}) == "perplexity/sonar"


@dataclasses.dataclass
class Box:
    ask_perplexity_model: str = ""


def test_cost_is_perplexitys_own_price_else_the_price_tables():
    u = {"input": 10000, "cache_read": 0, "cache_write": 0, "output": 1000, "web_searches": 2}
    assert engines.cost("perplexity/sonar", u) == pytest.approx((10000 * .25 + 1000 * 2.50) / 1e6 + 2 * 0.0025)
    assert engines.cost("perplexity/sonar", {**u, "cost_micro": 4321}) == pytest.approx(0.004321)
    assert engines.cost("gpt-6-luna", u) == pytest.approx((10000 * .10 + 1000 * .50) / 1e6 + 2 * 0.01)


def test_the_switch_is_checked_before_it_is_saved():
    have = {"claude": True, "openai": True, "perplexity": False}
    ok = engines.EngineIn(mode="split", shares={"claude": 60, "openai": 40, "perplexity": 0})
    assert engines.problems(ok, have) is None
    assert engines.problems(engines.EngineIn(mode="split", shares={"claude": 60, "openai": 30, "perplexity": 0}), have)[1]["status"] == "bad_shares"
    bad = engines.problems(engines.EngineIn(mode="split", shares={"claude": 50, "openai": 0, "perplexity": 50}), have)
    assert bad[0] == 409 and "PERPLEXITY_API_KEY" in bad[1]["detail"]
    assert engines.problems(engines.EngineIn(mode="perplexity"), have)[1]["status"] == "no_perplexity_key"
    assert engines.problems(engines.EngineIn(mode="route", routes={"news": "perplexity"}), have)[0] == 409
    assert engines.problems(engines.EngineIn(mode="route", routes={"gossip": "claude"}), have)[1]["status"] == "bad_routes"
    assert engines.problems(engines.EngineIn(mode="claude", perplexityModel="made-up"), have)[1]["status"] == "unknown_model"
    assert engines.problems(engines.EngineIn(mode="claude", order=["claude", "claude"]), have)[1]["status"] == "bad_order"
    assert engines.problems(engines.EngineIn(mode="claude", budgets={"claude": 20000}), have)[1]["status"] == "bad_budget"


@pytest.mark.parametrize("mtd,today,want", [
    (0.004, date(2026, 12, 25), 0.005),            # 0.00496: rounded to 2 places it was 0.0, below the 0.004 already spent
    (0.00412345, date(2026, 12, 31), 0.00412345),   # the last day of a 31-day month: the month to date itself, never rounded below it
    (0.00412345, date(2026, 2, 28), 0.00412345),    # and of a 28-day month
    (0.004, date(2026, 12, 1), 0.124),              # day 1: the day's pace for 31 days
    (0.0, date(2026, 12, 25), 0.0)])
def test_the_projection_is_never_below_the_month_to_date(mtd, today, want):
    got = engines.project_month(mtd, today)
    assert got == pytest.approx(want) and got >= mtd


def test_the_months_projection_and_the_csv():
    assert engines.project_month(10.0, date(2026, 12, 10)) == 31.0
    assert engines.project_month(3.0, date(2026, 2, 28)) == 3.0
    text = engines.to_csv([{"day": "2026-12-07", "engine": "perplexity", "model": "perplexity/sonar", "answers": 3, "input": 10, "output": 5,
                            "cacheRead": 0, "cacheWrite": 0, "webSearches": 2, "cost": 0.0123, "exact": 3, "seconds": 4.5, "fellBack": 0, "members": 2}])
    lines = text.strip().splitlines()
    assert lines[0].startswith("Day (IST),Engine,Model,Answers") and lines[1] == "2026-12-07,Perplexity,perplexity/sonar,3,10,5,0,0,2,0.0123,3,4.5,0,2"


async def test_when_perplexity_fails_before_any_word_the_next_engine_in_the_order_answers():
    st = settings()
    PX._clients["pplx-1"] = PXClient([openai.APIConnectionError(request=REQ)])
    engines._openai_clients["sk-o"] = OAClient([openai.APIConnectionError(request=REQ)])
    events: List[tuple] = []

    async def emit(e, d):
        events.append((e, d))
    msgs = service.build_messages([], "What is P/E?", None, "silver")
    claude = FakeClient([{"text": ["P/E is price over earnings."]}])
    res = await engines.answer("perplexity", st, {"fallback": True, "order": ["perplexity", "openai", "claude"], "budgets": dict(TEST_BUDGETS)},
                               FakeGateway({}), msgs, emit, None, "low", lambda key: claude, spent={e: 0.0 for e in engines.ENGINES})
    assert res["engine"] == "claude" and res["fellBack"] == "perplexity" and res["text"] == "P/E is price over earnings."
    assert events.count(("status", {"text": "Answering another way"})) == 2           # ChatGPT tried, then Claude


async def test_an_engine_at_its_budget_does_not_stand_in():
    st = settings()
    PX._clients["pplx-1"] = PXClient([openai.APIConnectionError(request=REQ)])
    oa = OAClient([{"text": ["x"]}])
    engines._openai_clients["sk-o"] = oa
    claude = FakeClient([{"text": ["From Claude."]}])
    msgs = service.build_messages([], "What is P/E?", None, "silver")

    async def emit(e, d):
        pass
    res = await engines.answer("perplexity", st, {"fallback": True, "order": ["perplexity", "openai", "claude"],
                                                  "budgets": {"openai": 1, "perplexity": 5, "claude": 5}}, FakeGateway({}),
                               msgs, emit, None, "low", lambda key: claude, spent={"openai": 3, "perplexity": 0.0, "claude": 0.0})
    assert res["engine"] == "claude" and oa.calls == []


# ------------------------------------------------------------------------------------------------------------------ with the database

def enable_all(app, claude, oa, px, px_key=True):
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="sk-test", openai_api_key="sk-oa",
                                             perplexity_api_key="pplx-test" if px_key else "")
    ask_api._clients["sk-test"] = claude
    engines._openai_clients["sk-oa"] = oa
    PX._clients["pplx-test"] = px
    engines.reset()
    engines._spent["at"] = 0.0


@pg
async def test_perplexity_answers_a_member_when_switched_on_and_the_cost_table_keeps_its_exact_price(app):
    await fresh_switch(app)
    px = PXClient([{"text": ["P/E is the price ", "over the earnings per share."], "cost": 0.0031}])
    enable_all(app, FakeClient([]), OAClient([]), px)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE ask_engine SET mode = 'perplexity' WHERE id = 1")
        await conn.execute("DELETE FROM ask_cost_log")
    engines.reset()
    m = await signed_in(app, "px1@example.com", plan="silver")
    r, ev = await ask(m, "What is a P/E ratio, in one line?")
    assert r.status_code == 200 and ev[-1][0] == "done" and ev[-1][1]["engine"] == "perplexity"
    assert "".join(d["text"] for e, d in ev if e == "text") == "P/E is the price over the earnings per share."
    assert px.calls[0]["instructions"] == service.SYSTEM                       # Perplexity answers under FinLit's own instructions
    async with app.state.store.pool.acquire() as conn:
        row = await conn.fetchrow("SELECT engine, model, cost_usd::float AS cost_usd, exact, kind, plan, user_id IS NOT NULL AS member FROM ask_cost_log")
    assert dict(row) == {"engine": "perplexity", "model": "perplexity/sonar", "cost_usd": pytest.approx(0.0031), "exact": True, "kind": "question",
                         "plan": "silver", "member": True}
    from datetime import datetime
    day = datetime.now(service.IST).date().isoformat()
    per = {(k.decode() if isinstance(k, bytes) else k): int(v) for k, v in (await app.state.store.redis.hgetall(f"ask:usage:{day}:perplexity")).items()}
    assert per["questions"] >= 1 and per["spent_micro"] >= 3100 and per["model:perplexity/sonar"] >= 1
    m2 = await signed_in(app, "px2@example.com", plan="silver")                 # the same question again: from the cache, nothing logged
    r2, ev2 = await ask(m2, "What is a P/E ratio, in one line?")
    assert ev2[0][1]["cached"] is True and len(px.calls) == 1
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM ask_cost_log") == 1
        await conn.execute("UPDATE ask_engine SET mode = 'claude' WHERE id = 1")
    engines.reset()


@pg
async def test_the_console_saves_split_route_order_and_budgets_audited_and_needs_perplexitys_key(app):
    await fresh_switch(app)
    enable_all(app, FakeClient([]), OAClient([]), PXClient([]), px_key=False)
    a = await admin_with_mfa(app, "px-admin@example.com")
    g = (await a.get("/api/admin/ask-engine")).json()
    assert g["keys"]["perplexity"] is False and g["perplexityModels"][0] == "perplexity/sonar" and "news" in g["routeTypes"]
    assert g["shares"] == {"claude": 50, "openai": 50, "perplexity": 0} and g["order"] == ["claude", "openai", "perplexity"]
    r = await a.put("/api/admin/ask-engine", json={"mode": "perplexity"})
    assert r.status_code == 409 and "PERPLEXITY_API_KEY" in r.json()["detail"]
    enable_all(app, FakeClient([]), OAClient([]), PXClient([]))
    body = {"mode": "route", "routes": {"news": "perplexity", "economy": "perplexity", "default": "claude"}, "order": ["claude", "perplexity", "openai"],
            "budgets": {"perplexity": 3.5}, "perplexityModel": "openai/gpt-6-luna", "shares": {"claude": 34, "openai": 33, "perplexity": 33}}
    s = (await a.put("/api/admin/ask-engine", json=body)).json()
    assert (s["mode"], s["routes"], s["order"], s["budgets"], s["perplexityModelInUse"]) == (
        "route", {"news": "perplexity", "economy": "perplexity", "default": "claude"}, ["claude", "perplexity", "openai"], {"perplexity": 3.5}, "openai/gpt-6-luna")
    async with app.state.store.pool.acquire() as conn:
        audit = await conn.fetchrow("SELECT meta FROM audit_events WHERE action = 'ask.engine' ORDER BY id DESC LIMIT 1")
    meta = json.loads(audit["meta"]) if isinstance(audit["meta"], str) else audit["meta"]
    assert meta["after"]["routes"]["news"] == "perplexity" and meta["after"]["budgets"] == {"perplexity": 3.5}
    m = await signed_in(app, "px3@example.com", plan="gold")
    assert (await m.get("/api/admin/ask-engine/costs")).status_code in (401, 403)
    await fresh_switch(app)


@pg
async def test_the_cost_table_by_day_engine_model_and_kind_with_votes_projection_and_csv(app):
    await fresh_switch(app)
    enable_all(app, FakeClient([]), OAClient([]), PXClient([]))
    m = await signed_in(app, "px4@example.com", plan="gold")
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ask_cost_log")
        await conn.execute("DELETE FROM ai_feedback")
        uid = await conn.fetchval("SELECT id FROM users WHERE email = 'px4@example.com'")
    ctx = NS(user_id=str(uid), plan="gold")
    await ask_api.record(app.state.store, {"engine": "perplexity", "model": "perplexity/sonar", "stop": "end_turn",
                                           "usage": {"input": 900, "output": 100, "web_searches": 1, "cost_micro": 2500}}, ctx=ctx, qtypes=["news"], seconds=3.2)
    await ask_api.record(app.state.store, {"engine": "claude", "model": "claude-haiku-5-5", "stop": "end_turn", "fellBack": "perplexity",
                                           "usage": {"input": 10000, "output": 1000}}, ctx=ctx, qtypes=["financials", "company"], seconds=8.0)
    from test_ai_feedback_366 import vote
    assert (await m.post("/api/ai-feedback", json=vote(engine="perplexity", rating=1))).status_code == 201
    a = await admin_with_mfa(app, "px-admin2@example.com")
    c = (await a.get("/api/admin/ask-engine/costs?days=7")).json()
    rows = {r["engine"]: r for r in c["byDay"]}
    assert rows["perplexity"]["cost"] == pytest.approx(0.0025) and rows["perplexity"]["exact"] == 1 and rows["perplexity"]["webSearches"] == 1
    assert rows["claude"]["fellBack"] == 1 and rows["claude"]["cost"] == pytest.approx((10000 * .10 + 1000 * .50) / 1e6)
    assert c["totals"]["perplexity"]["today"]["answers"] == 1 and c["all"]["today"]["answers"] == 2 and c["all"]["projectedMonth"] >= c["all"]["month"]["cost"]
    assert {(t["engine"], t["type"]) for t in c["byType"]} == {("perplexity", "news"), ("claude", "financials")}
    assert c["votes"] == {"perplexity": {"up": 1, "down": 0}} and c["heaviest"][0]["member"] == "px4@example.com"
    assert (await a.get("/api/admin/ask-engine/costs?days=0")).status_code == 422
    csv_r = await a.get("/api/admin/ask-engine/costs.csv?days=7")
    assert csv_r.status_code == 200 and csv_r.headers["content-type"].startswith("text/csv") and "Perplexity,perplexity/sonar,1" in csv_r.text
    assert "attachment" in csv_r.headers["content-disposition"]


@pg
async def test_the_answer_check_asks_perplexity_only_with_its_key(app):
    await fresh_switch(app)
    enable_all(app, FakeClient([]), OAClient([]), PXClient([]), px_key=False)
    a = await admin_with_mfa(app, "px-admin3@example.com")
    r = await a.post("/api/admin/ask-check", json={"style": "v1", "engine": "perplexity"})
    assert r.status_code == 503 and "PERPLEXITY_API_KEY" in r.json()["detail"]
