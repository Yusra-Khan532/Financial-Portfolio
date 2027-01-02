"""FinLit AI answer pipeline W1 (docs/finlit-ai/ANSWER-PIPELINE.md, the decision of 25 Dec 2026): the writer comes back for FinLit AI answers
ONLY, under a hard daily cap.

  (a) migration 345 sets every feature but "ask" to local, explicitly; a hand-set "local" or "off" is kept, "outside" on any other feature is not;
  (b) with ai_outside on after it, only "ask" may open a connection to an AI host (finlit/ai_modes.py's network guard); every other feature, and
      a request that names no feature, is refused before any connection and counted;
  (c) the ask path in outside mode end to end: the writer, the stand-in, the ladder's data rung when every engine fails or the daily budget is
      reached (engine.capped), the figure check, the guard, the on-topic data rung, the working-note cut. Scripted writers only: no test here
      calls an outside host.
"""
import dataclasses
import pathlib
import re
import socket
import time

import anthropic
import httpx
import pytest

from finlit import ai_modes
from finlit.ask import api as ask_api, guard, ladder, service
from finlit.ask import engine as engines
from conftest import rows_set_aside
from test_ask import FakeClient, ask, enable  # noqa: F401
from test_ask_771 import REQ, failed_today, texts
from test_auth import anon, app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration
MIG_345 = pathlib.Path(__file__).resolve().parents[1] / "finlit" / "migrations" / "345_ai_modes_local_except_ask.sql"
# a feature added to ai_modes.FEATURES after 345 gets its own migration to local, listed here (the same terms, the same checks)
LATER = [MIG_345.with_name("355_mf_swot_local.sql")]                     # task #751 A1: the fund pages' SWOT
OTHERS = [f for f in ai_modes.FEATURES if f != "ask"]
AI_URLS = ("https://api.anthropic.com/v1/messages", "https://api.openai.com/v1/chat/completions", "https://api.perplexity.ai/chat/completions",
           "https://generativelanguage.googleapis.com/v1beta/models/x:generateContent", "https://openrouter.ai/api/v1/chat/completions")


def listed_in(path):
    body = re.search(r"ARRAY\[(.*?)\]", path.read_text(), re.S).group(1)
    return re.findall(r"'([a-z0-9_]+)'", body)


def listed_in_migration():
    """Every feature a migration sets to local: 345's list, then the later ones'."""
    return [f for path in (MIG_345, *LATER) for f in listed_in(path)]


class _Pool:
    """A database holding exactly what migration 345 leaves on a fresh install (every feature but "ask" local) and ai_outside on."""

    def __init__(self, rows):
        self.rows = rows

    def acquire(self):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def fetch(self, *a):
        return [{"feature": f, "mode": m} for f, m in self.rows.items()]

    async def fetchval(self, *a):
        return True


@pytest.fixture
def after_345():
    """This process's modes as read after migration 345 (and the later ones like it) with the global switch turned on."""
    ai_modes.reset()
    yield _Pool({f: "local" for f in listed_in_migration()})
    ai_modes.reset()


# ------------------------------------------------------------------------------------------------------------------ (a) the migration

def test_the_migration_lists_every_feature_but_ask_once():
    """A feature added to ai_modes.FEATURES later must get its own migration to local (a feature with no row runs as "outside")."""
    got = listed_in_migration()
    assert sorted(got) == sorted(OTHERS) and len(got) == len(set(got)) and "ask" not in got
    for path in (MIG_345, *LATER):
        sql = path.read_text()
        assert "WHERE ai_feature_modes.mode = 'outside'" in sql and f"'migration {path.name[:3]}'" in sql


@pg
async def test_migration_345_sets_every_other_feature_local_keeps_hand_set_local_and_off_and_never_touches_ask(store):  # noqa: F811
    sql = "\n".join(path.read_text() for path in (MIG_345, *LATER))
    by = {f: f"migration {path.name[:3]}" for path in (MIG_345, *LATER) for f in listed_in(path)}
    pool = store.pool
    async with rows_set_aside(pool, "ai_feature_modes"):
        async with pool.acquire() as conn:
            await conn.executemany("INSERT INTO ai_feature_modes (feature, mode, updated_by) VALUES ($1, $2, $3)", [
                ("ask", "outside", "admin@example.com"),             # the answers: untouched
                ("rerank", "outside", "admin@example.com"),          # outside, set by hand, on another feature: local (the one exception)
                ("doc_kpis", "off", "admin@example.com"),            # off, set by hand: kept
                ("concall_summary", "local", "admin@example.com"),   # local, set by hand: kept, still theirs
                ("world_brief", "outside", None),                    # the default, never set by hand: local
            ])
            await conn.execute(sql)
            rows = {r["feature"]: (r["mode"], r["updated_by"]) for r in await conn.fetch("SELECT feature, mode, updated_by FROM ai_feature_modes")}
            assert rows["ask"] == ("outside", "admin@example.com")
            assert rows["rerank"] == ("local", "migration 345") and rows["world_brief"] == ("local", "migration 345")
            assert rows["doc_kpis"] == ("off", "admin@example.com") and rows["concall_summary"] == ("local", "admin@example.com")
            assert set(rows) == set(ai_modes.FEATURES)                                     # a missing feature is added
            assert all(rows[f][0] in ("local", "off") for f in OTHERS)
            assert all(rows[f] == ("local", by[f]) for f in OTHERS if f not in ("rerank", "doc_kpis", "concall_summary", "world_brief"))
            await conn.execute("UPDATE ai_feature_modes SET mode = 'outside', updated_by = 'boss@example.com' WHERE feature IN ('h2h', 'mf_swot')")
            # run again (it runs once in real life; this proves it is safe): nothing else changes
            await conn.execute(sql)
            again = {r["feature"]: (r["mode"], r["updated_by"]) for r in await conn.fetch("SELECT feature, mode, updated_by FROM ai_feature_modes")}
            assert again["doc_kpis"] == rows["doc_kpis"] and again["ask"] == rows["ask"] and again["h2h"] == ("local", "migration 345")
            assert again["mf_swot"] == ("local", "migration 355")
            await conn.execute("DELETE FROM ai_feature_modes WHERE feature = 'ask'")           # a fresh install: no row for the answers
            await conn.execute(sql)
            assert await conn.fetchval("SELECT count(*) FROM ai_feature_modes WHERE feature = 'ask'") == 0
        # the switch on: only the answers may go out
        ai_modes.reset()
        await ai_modes.load(pool, force=True)
        assert ai_modes.snapshot()["outside"] is True                                       # the shared test database runs with it on
        assert [f for f in ai_modes.FEATURES if ai_modes.outside(f)] == ["ask"]
    ai_modes.reset()


@pg
async def test_the_migration_is_in_the_list_the_store_runs(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        for path in (MIG_345, *LATER):
            assert await conn.fetchval("SELECT count(*) FROM schema_migrations WHERE version = $1", path.stem) == 1


# ------------------------------------------------------------------------------------------------------------------ (b) the network guard

@pytest.fixture
def no_network(monkeypatch):
    """Every attempt to reach the network is recorded and stopped here: nothing leaves the test, whatever the guard lets through."""
    tried = []

    def stop(*a, **k):
        host = a[0] if a else k.get("host")
        tried.append(host.decode() if isinstance(host, bytes) else host)
        raise OSError("the test stops every connection here")
    monkeypatch.setattr(socket, "getaddrinfo", stop)
    monkeypatch.setattr(socket.socket, "connect", lambda self, addr: stop(addr))
    for var in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.delenv(var, raising=False)
    return tried


async def test_with_the_switch_on_after_345_only_ask_reaches_an_ai_host(after_345, no_network):
    ai_modes.install()
    await ai_modes.load(after_345, force=True)
    assert ai_modes.mode_of("ask") == "outside" and all(ai_modes.mode_of(f) == "local" for f in OTHERS)
    async with httpx.AsyncClient(trust_env=False) as c:
        for f in OTHERS:                                                # every other feature: refused before any connection, counted
            with ai_modes.using(f):
                for u in AI_URLS:
                    assert not ai_modes.allowed(httpx.URL(u)), (f, u)
                    with pytest.raises(ai_modes.OutsideAIBlocked):
                        await c.post(u, json={})
        assert no_network == [] and ai_modes.blocked == {f: len(AI_URLS) for f in OTHERS}
        with pytest.raises(ai_modes.OutsideAIBlocked):                  # a request that names no feature: refused too
            await c.post(AI_URLS[0], json={})
        assert ai_modes.blocked["-"] == 1 and no_network == []
        with ai_modes.using("ask"):                                    # the answers: the guard lets the request through to the network
            with pytest.raises(httpx.ConnectError) as e:
                await c.post(AI_URLS[0], json={})
        assert not isinstance(e.value, ai_modes.OutsideAIBlocked) and no_network == ["api.anthropic.com"] and "ask" not in ai_modes.blocked
        with ai_modes.using("rerank"):                                  # any other host is never touched by the guard
            with pytest.raises(httpx.ConnectError) as e:
                await c.get("https://www.nseindia.com/api/x")
        assert not isinstance(e.value, ai_modes.OutsideAIBlocked) and no_network[-1] == "www.nseindia.com"


async def test_with_the_switch_on_the_real_sdk_is_refused_for_every_feature_but_ask(after_345, no_network):
    """The SDKs send through httpx2: the same guard. The real SDK, with a key, for a background feature: refused, no socket."""
    ai_modes.install()
    await ai_modes.load(after_345, force=True)
    client = anthropic.AsyncAnthropic(api_key="sk-test", max_retries=0)
    for f in ("rerank", "filing_articles", "world_brief", "answer_check", "prism_summary"):
        with ai_modes.using(f):
            with pytest.raises(anthropic.APIConnectionError):
                await client.messages.create(model="claude-haiku-5-5", max_tokens=5, messages=[{"role": "user", "content": "hi"}])
    assert no_network == [] and sum(ai_modes.blocked.values()) == 5
    with ai_modes.using("ask"):
        with pytest.raises(anthropic.APIConnectionError):              # through the guard; stopped here by the test, not by the guard
            await client.messages.create(model="claude-haiku-5-5", max_tokens=5, messages=[{"role": "user", "content": "hi"}])
    assert no_network and set(no_network) == {"api.anthropic.com"} and "ask" not in ai_modes.blocked


async def test_with_the_switch_off_even_ask_is_refused(after_345, no_network):
    """Undo: ai_outside off forces every feature, the answers included, back to local."""
    ai_modes.install()
    after_345.fetchval = lambda *a: _false()
    await ai_modes.load(after_345, force=True)
    assert ai_modes.snapshot()["outside"] is False and not any(ai_modes.outside(f) for f in ai_modes.FEATURES)
    async with httpx.AsyncClient(trust_env=False) as c:
        with ai_modes.using("ask"):
            with pytest.raises(ai_modes.OutsideAIBlocked):
                await c.post(AI_URLS[0], json={})
    assert no_network == [] and ai_modes.blocked == {"ask": 1}


async def _false():
    return False


# ------------------------------------------------------------------------------------------------------------------ the daily cap, without a database

def _settings(claude=True, openai_key=False, px=False):
    from test_integration import make_settings
    return dataclasses.replace(make_settings(), anthropic_api_key="sk-a" if claude else "", openai_api_key="sk-o" if openai_key else "",
                               perplexity_api_key="pk" if px else "")


def test_the_cap_is_hard_and_fails_closed():
    """Was "the cap is hard only when every engine with a key is at its budget": since 24 Dec 2026 (the coordinator) the cap also stops an
    engine with no budget and a spend that cannot be read (tests/test_writer_cap.py has the whole rule). The cases below are the old ones, each
    with its new answer."""
    st = _settings()
    cfg = {"mode": "claude", "budgets": {"claude": 2.0, "openai": 0.0, "perplexity": 0.0}}
    assert engines.capped(st, cfg, {"claude": 2.0, "openai": 0.0, "perplexity": 0.0}) and engines.capped(st, cfg, {"claude": 2.31, "openai": 0.0, "perplexity": 0.0})
    assert not engines.capped(st, cfg, {"claude": 1.99, "openai": 0.0, "perplexity": 0.0})
    assert engines.cap_reason(st, cfg, None) == "spend_unknown" and engines.cap_reason(st, cfg, {}) == "spend_unknown"   # (the day's spend is read for every engine: the total needs them all)   # was: under the cap
    assert engines.cap_reason(st, {"mode": "claude"}, {"claude": 50.0, "openai": 0.0, "perplexity": 0.0}) == "no_budget"                                 # was: never capped
    both = _settings(openai_key=True)
    assert engines.cap_reason(both, cfg, {"claude": 5.0, "openai": 0.0, "perplexity": 0.0}) == "no_budget"   # was: the second engine, with no budget, may answer
    assert not engines.capped(both, {**cfg, "budgets": {"claude": 2.0, "openai": 1.0, "perplexity": 0.0}}, {"claude": 1.5, "openai": 0.01, "perplexity": 0.0})   # both under their own
    assert engines.capped(both, {**cfg, "budgets": {"claude": 2.0, "openai": 1.0, "perplexity": 0.0}}, {"claude": 3.0, "openai": 0.01, "perplexity": 0.0})       # the day's total ($3) passed
    assert engines.capped(both, {**cfg, "budgets": {"claude": 2.0, "openai": 0.01, "perplexity": 0.0}}, {"claude": 5.0, "openai": 0.01, "perplexity": 0.0})
    assert not engines.capped(_settings(claude=False), cfg, {"claude": 5.0, "openai": 0.0, "perplexity": 0.0})                # no key at all: the no-key rung, not this one
    assert engines.choose(st, cfg, "u", spent={"claude": 5.0, "openai": 0.0, "perplexity": 0.0}) == "claude"                 # choose() unchanged (an administrator's own check)
    assert {"budget", "no_budget", "spend_unknown"} <= set(ladder.REASONS)


# ------------------------------------------------------------------------------------------------------------------ (c) the ask path, outside mode

@pytest.fixture
async def w1(app):  # noqa: F811
    """The live state the owner's switch-on steps make: the rows of migration 345 and the later ones like it, ai_outside on, read by the ask route as on the server."""
    pool = app.state.store.pool
    async with rows_set_aside(pool, "ai_feature_modes"):
        async with pool.acquire() as conn:
            for path in (MIG_345, *LATER):
                await conn.execute(path.read_text())
        ai_modes.reset()
        await ai_modes.load(pool, force=True)
        assert [f for f in ai_modes.FEATURES if ai_modes.outside(f)] == ["ask"]
        engines.reset()
        engines._spent.update(value={}, at=0.0, day="")
        yield app
        engines._cfg.update(at=0.0)
        engines._spent.update(value={}, at=0.0, day="")
    ai_modes.reset()


@pg
async def test_c1_the_writer_answers_in_outside_mode_and_the_answer_is_counted(w1):
    client = FakeClient([{"text": ["P/E is the share price divided by the earnings per share."]}])
    enable(w1, client)
    m = await signed_in(w1, "w1-c1@example.com", plan="gold")
    _, ev = await ask(m, "What is P/E?")
    done = ev[-1][1]
    assert ev[-1][0] == "done" and done["engine"] == "claude" and "fallback" not in done and len(client.calls) == 1
    assert texts(ev) == "P/E is the share price divided by the earnings per share." and (await m.get("/api/ask/quota")).json()["used"] == 1
    assert ai_modes.blocked.get("ask", 0) == 0


@pg
async def test_c2_a_stand_in_answers_when_the_first_writer_refuses(w1):
    from test_ask_engine import OAClient
    w1.state.settings = dataclasses.replace(w1.state.settings, anthropic_api_key="sk-test", openai_api_key="sk-oa")
    ask_api._clients["sk-test"] = FakeClient([{"stop": "refusal"}])
    engines._openai_clients["sk-oa"] = OAClient([{"text": ["P/E is the price over earnings per share."]}])
    engines._cfg.update(value={**engines.DEFAULT, "mode": "claude", "fallback": True, "order": ["claude", "openai", "perplexity"]}, at=1e12)
    m = await signed_in(w1, "w1-c2@example.com", plan="gold")
    _, ev = await ask(m, "What is P/E?")
    assert ev[-1][1]["engine"] == "openai" and ev[-1][1]["fallback"] == "standin" and texts(ev) == "P/E is the price over earnings per share."


@pg
async def test_c3_every_writer_failing_falls_to_the_data_rung_never_a_dead_end(w1):
    enable(w1, FakeClient([], fail=anthropic.APIConnectionError(request=REQ)))
    m = await signed_in(w1, "w1-c3@example.com", plan="gold")
    _, ev = await ask(m, "How is Reliance doing?", symbol="RELIANCE")
    done = ev[-1][1]
    assert "error" not in [e for e, _ in ev] and done["fallback"] == "data" and done["reason"] == "unreachable"
    assert texts(ev).startswith(ladder.DATA_INTRO) and done["counted"] is False


@pg
async def test_c4_at_the_daily_budget_the_data_rung_answers_until_midnight_and_no_writer_is_called(w1):
    client = FakeClient([{"text": ["P/E is the share price divided by the earnings per share."]}])
    enable(w1, client)
    engines._cfg.update(value={**engines.DEFAULT, "mode": "claude", "budgets": {"claude": 2.0}}, at=1e12)
    engines._spent.update(value={"claude": 2.0, "openai": 0.0, "perplexity": 0.0}, at=time.monotonic(), day=engines.today_ist())
    m = await signed_in(w1, "w1-c4@example.com", plan="gold")
    _, ev = await ask(m, "How is Reliance doing?", symbol="RELIANCE")
    done = ev[-1][1]
    assert client.calls == [] and done["reason"] == "budget" and done["fallback"] in ("data", "have") and done["engine"] == "finlit-data"
    assert texts(ev).strip() and "not investment advice" in done["disclaimer"]
    f = await failed_today(w1)
    assert f.get("reason:budget") == 1
    # under the budget again (a new day, or a higher cap): the writer answers
    engines._spent.update(value={"claude": 1.5, "openai": 0.0, "perplexity": 0.0}, at=time.monotonic(), day=engines.today_ist())
    _, ev = await ask(m, "What is P/E?")
    assert ev[-1][1]["engine"] == "claude" and len(client.calls) == 1


@pg
async def test_c4b_an_administrators_own_engine_check_is_not_capped(w1):
    from test_ask_answer_v2 import admin_with_mfa
    client = FakeClient([{"text": ["P/E is the share price divided by the earnings per share."]}])
    enable(w1, client)
    engines._cfg.update(value={**engines.DEFAULT, "mode": "claude", "budgets": {"claude": 2.0}}, at=1e12)
    engines._spent.update(value={"claude": 9.0}, at=time.monotonic(), day=engines.today_ist())
    a = await admin_with_mfa(w1, "w1-boss@example.com")
    _, ev = await ask(a, "What is P/E?", engine="claude")
    assert ev[-1][1]["engine"] == "claude" and len(client.calls) == 1


@pg
async def test_c5_the_figure_check_runs_on_the_writers_answer(w1):
    from test_ask import store_prism
    from test_ask_figcheck_762 import LEAD, POINTS
    await store_prism(w1)
    enable(w1, FakeClient([{"text": [LEAD, POINTS]}]))
    m = await signed_in(w1, "w1-c5@example.com", plan="gold")
    _, ev = await ask(m, "prism score in w1?", symbol="RELIANCE")
    fc = ev[-1][1]["figureCheck"]
    assert fc["figures"] == 4 and fc["found"] == 3 and {i["text"]: i["found"] for i in fc["items"]}["37.5%"] is False


@pg
async def test_c6_the_guard_answers_a_secret_before_any_writer(w1):
    client = FakeClient([{"text": ["never"]}])
    enable(w1, client)
    m = await signed_in(w1, "w1-c6@example.com", plan="gold")
    _, ev = await ask(m, "my OTP is 482913, what is P/E?")
    assert ev[-1][1]["engine"] == "guard" and texts(ev) == guard.REPLY and client.calls == []


@pg
async def test_c7_a_working_note_in_the_writers_answer_is_cut(w1):
    enable(w1, FakeClient([{"text": ["A high P/E means the market pays more for each rupee of a company's profit. Let me check the latest figures next.\n"
                                      "- It often reflects expected growth: investors pay more today for profits they expect to rise.\n"
                                      "- It can also reflect a small or unusually low profit in the latest year, which lifts the ratio.\n"
                                      "- P/E differs by industry, so it reads best against the company's own past and its peers."]}]))
    m = await signed_in(w1, "w1-c7@example.com", plan="gold")
    _, ev = await ask(m, "What does a high P/E mean?")
    out = texts(ev)
    assert "Let me check" not in out and "A high P/E means the market pays more" in out and "differs by industry" in out and ev[-1][1]["engine"] == "claude"


@pg
async def test_c8_an_answer_that_reads_like_advice_is_withdrawn_in_outside_mode(w1):
    enable(w1, FakeClient([{"text": ["You should buy Reliance now, it is a strong buy."]}]))
    m = await signed_in(w1, "w1-c8@example.com", plan="gold")
    _, ev = await ask(m, "Tell me about Reliance", symbol="RELIANCE")
    assert texts(ev).startswith(service.WITHDRAWN) and "You should buy" not in texts(ev)


@pg
async def test_c9_the_data_rung_at_the_cap_stays_on_topic(w1):
    """The data rung's answer is checked on topic against the member's own question (ask/ontopic.py, used by ladder.no_model)."""
    enable(w1, FakeClient([]))
    engines._cfg.update(value={**engines.DEFAULT, "mode": "claude", "budgets": {"claude": 2.0}}, at=1e12)
    engines._spent.update(value={"claude": 2.0}, at=time.monotonic(), day=engines.today_ist())
    m = await signed_in(w1, "w1-c9@example.com", plan="gold")
    _, ev = await ask(m, "What is Reliance's P/E?", symbol="RELIANCE")
    out = texts(ev)
    assert ev[-1][1]["reason"] == "budget" and "RELIANCE" in out and "P/E" in out
