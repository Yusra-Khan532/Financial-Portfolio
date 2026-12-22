"""Task #794 (FinLit AI plan F2, docs/finlit-ai/NO-API.md "The switch"): one mode per outside-AI feature (outside / local / off) and one global
switch `ai_outside`; local mode never calls an outside AI host (the network guard, finlit/ai_modes.py); the daily drill runs with outside AI off
and compares its correctness with outside mode; the head-to-head job is skipped (not failed) with no key; the weekly retrieval test asks its
frozen questions with no Anthropic key."""
import pathlib
import re

import anthropic
import httpx
import pytest

from finlit import ai_modes
from finlit.ask import drill, irisjob, passages
from test_ask import FakeClient, ask, enable  # noqa: F401
from test_ask_answer_v2 import admin_with_mfa
from test_auth import anon, app, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401

pg = pytest.mark.integration
ROOT = pathlib.Path(__file__).resolve().parents[1] / "finlit"


@pytest.fixture(autouse=True)
def fresh_modes():
    ai_modes.reset()
    yield
    ai_modes.reset()


def test_the_ai_hosts_and_only_them():
    for u in ("https://api.anthropic.com/v1/messages", "https://api.openai.com/v1/responses", "https://api.perplexity.ai/embeddings",
              "https://generativelanguage.googleapis.com/v1beta/models/x:generateContent", "https://api.groq.com/openai/v1/chat/completions",
              "https://openrouter.ai/api/v1/chat/completions", "https://api.cloudflare.com/client/v4/accounts/abc/ai/v1/chat"):
        assert ai_modes.is_ai_host(httpx.URL(u)), u
    for u in ("https://www.nseindia.com/api/x", "https://api.cloudflare.com/client/v4/zones/x", "https://openrouter.ai/docs", "http://test/api/stocks/TCS",
              "https://data.finlitventures.com/compat/finedge/v1/x"):
        assert not ai_modes.is_ai_host(httpx.URL(u)), u


def test_modes_the_global_switch_forces_local_and_off_stays_off():
    assert ai_modes.mode_of("ask") == "local" and not ai_modes.outside("rerank")        # nothing read yet: off (the owner, 22 Dec 2026; it was on)
    ai_modes._state.update(outside=True, modes={"rerank": "local", "doc_kpis": "off"}, loaded=True)      # the switch read as on
    assert ai_modes.mode_of("rerank") == "local" and ai_modes.mode_of("doc_kpis") == "off" and ai_modes.outside("ask")
    ai_modes._state.update(outside=False)
    assert [ai_modes.mode_of(f) for f in ("ask", "rerank", "doc_kpis")] == ["local", "local", "off"]


def test_every_feature_of_the_audit_is_tagged_at_its_entry():
    """Each feature key is named where its outside call starts (the decorator), or set by the ask route; none is left untagged."""
    src = "\n".join(p.read_text() for p in ROOT.rglob("*.py"))
    tagged = set(re.findall(r'@_ai_feature\("([a-z0-9_]+)"\)', src)) | set(re.findall(r'feature = "([a-z_]+)" if kind == "summary" else "([a-z_]+)"', src)[0])
    assert set(ai_modes.FEATURES) <= tagged, set(ai_modes.FEATURES) - tagged


async def test_local_mode_never_calls_an_outside_host_the_real_sdk_is_refused_before_connecting(monkeypatch):
    """The network guard: the real Anthropic SDK, with a key, in local mode: refused before any connection (no socket is opened)."""
    ai_modes.install()
    opened = []
    import socket
    real = socket.socket.connect
    monkeypatch.setattr(socket.socket, "connect", lambda self, *a: opened.append(a) or real(self, *a))
    ai_modes._state.update(outside=False, loaded=True)
    client = anthropic.AsyncAnthropic(api_key="sk-test", max_retries=0)
    with ai_modes.using("ask"):
        with pytest.raises(anthropic.APIConnectionError):
            await client.messages.create(model="claude-haiku-5-5", max_tokens=5, messages=[{"role": "user", "content": "hi"}])
    assert ai_modes.blocked == {"ask": 1} and opened == []
    import openai                                                         # the OpenAI SDK (httpx2 too) and FinLit's own httpx clients
    with ai_modes.using("answer_check"):
        with pytest.raises(openai.APIConnectionError):
            await openai.AsyncOpenAI(api_key="sk-test", max_retries=0).responses.create(model="gpt-6-luna", input="hi")
        async with httpx.AsyncClient() as c:
            with pytest.raises(httpx.ConnectError):
                await c.post("https://generativelanguage.googleapis.com/v1beta/models/x:generateContent", json={})
    assert ai_modes.blocked == {"ask": 1, "answer_check": 2} and {"httpx", "httpx2"} <= set(ai_modes._installed)
    # a feature still in outside mode while another is local: only the local one is refused
    ai_modes._state.update(outside=True, modes={"rerank": "local"})
    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    with ai_modes.using("rerank"):
        assert ai_modes.allowed(req.url) is False
    with ai_modes.using("ask"):
        assert ai_modes.allowed(req.url) is True
    assert ai_modes.allowed(httpx.URL("https://www.nseindia.com/x")) is True


async def test_a_tagged_feature_runs_on_its_own_behalf_and_its_tasks_inherit_it():
    import asyncio

    @ai_modes.feature("doc_kpis")
    async def job():
        inner = asyncio.create_task(_who())
        return ai_modes.current(), await inner

    async def _who():
        return ai_modes.current()
    assert await job() == ("doc_kpis", "doc_kpis") and ai_modes.current() is None


async def test_the_reranker_and_the_question_vector_do_not_even_try_in_local_mode():
    from finlit.ask import rerank
    ai_modes._state.update(modes={"rerank": "local", "query_vector": "local"}, loaded=True)
    order, info = await rerank.rerank("q", [{"text": "a"}, {"text": "b"}], 2, "sk-test", client=FakeClient([]))
    assert order is None and "local" in info["why"]
    assert await passages.embed_query("pk-test", "TCS revenue") is None


def test_drill_correctness_against_outside_mode():
    c = drill.correctness({"a": 80.0, "b": 60.0, "c": 50.0}, {"a": 90.0, "b": 70.0}, 12)
    assert c == {"localAll": 63.3, "overlap": 2, "outsideRun": 12, "local": 70.0, "outside": 80.0, "gap": 10.0, "within5": False}
    assert drill.correctness({"a": 100.0}, {}, None) == {"localAll": 100.0, "overlap": 0, "outsideRun": None}


async def test_the_head_to_head_is_skipped_not_failed_without_a_key(app):  # noqa: F811
    st = make_settings(anthropic_api_key="", openai_api_key="")
    from test_auth import make_admin
    await make_admin(app, "h2h794@example.com")
    got = await irisjob.run(st, app.state.store, force=True)
    assert got["status"] == "skipped" and "no Claude or ChatGPT key" in got["reason"]
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE feature_flags SET enabled = false WHERE name = 'ai_outside'")
    try:
        got = await irisjob.run(make_settings(anthropic_api_key="sk-test"), app.state.store, force=True)
        assert got["status"] == "skipped" and "outside AI is local" in got["reason"]
    finally:
        async with app.state.store.pool.acquire() as conn:
            await conn.execute("UPDATE feature_flags SET enabled = true WHERE name = 'ai_outside'")


async def test_the_retrieval_test_writes_no_question_without_a_writer(app):  # noqa: F811
    # its own starting state: no frozen set kept by an earlier run (a shared test database may hold one)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM mf_meta WHERE key = $1", passages.TESTSET_KEY)
    items, made = await passages.frozen_questions(app.state.store, None, "claude-haiku-5-5", 5)
    assert made == 0 and items == []


@pg
async def test_the_console_sets_a_mode_and_the_global_switch_and_the_chat_follows(app):
    client = FakeClient([{"text": ["P/E is price over earnings."]}])
    enable(app, client)
    m = await signed_in(app, "m794@example.com", plan="gold")
    assert (await m.get("/api/admin/ai-modes")).status_code in (401, 403)
    a = await admin_with_mfa(app, "boss794@example.com")
    body = (await a.get("/api/admin/ai-modes")).json()
    assert body["outside"] is True and [f["key"] for f in body["features"]] == list(ai_modes.FEATURES)
    assert all(f["mode"] == "outside" and f["now"] == "outside" for f in body["features"])
    assert (await a.put("/api/admin/ai-modes/ask", json={"mode": "sideways"})).status_code == 422
    assert (await a.put("/api/admin/ai-modes/nope", json={"mode": "local"})).status_code == 404
    r = await a.put("/api/admin/ai-modes/ask", json={"mode": "local"})
    assert r.status_code == 200 and r.json()["now"] == "local"
    _, ev = await ask(m, "What is P/E?")
    assert ev[-1][1]["engine"] == "finlit-data" and ev[-1][1]["reason"] == "local_mode" and client.calls == []
    await a.put("/api/admin/ai-modes/ask", json={"mode": "outside"})
    _, ev = await ask(m, "What is P/E?")
    assert ev[-1][1].get("engine") == "claude" and len(client.calls) == 1
    r = await a.put("/api/admin/ai-modes/outside", json={"enabled": False})               # the global switch: every feature local
    assert r.status_code == 200
    body = (await a.get("/api/admin/ai-modes")).json()
    assert body["outside"] is False and {f["now"] for f in body["features"]} == {"local"} and body["outsideBy"] == "boss794@example.com"
    _, ev = await ask(m, "What is ROE?")
    assert ev[-1][1]["reason"] == "local_mode" and len(client.calls) == 1
    await a.put("/api/admin/ai-modes/outside", json={"enabled": True})


@pg
async def test_the_drill_runs_with_outside_ai_off_and_compares_correctness(app):
    from test_auth import make_admin
    await make_admin(app, "drill794@example.com")
    await ai_modes.load(app.state.store.pool, force=True)          # this process reads the switch: on in the shared test database
    assert ai_modes.mode_of("ask") == "outside"
    res = await drill.run(make_settings(anthropic_api_key="sk-x"), app.state.store, n=4, gap=0.0)
    assert res["asked"] == 4 and res["byRung"].get("none", 0) == 0 and res["outsideCallsRefused"] == 0
    assert res["correct"]["overlap"] == 0 and res["correct"]["localAll"] is not None
    assert ai_modes.mode_of("ask") == "outside"                    # the drill's local switch does not outlive the drill
