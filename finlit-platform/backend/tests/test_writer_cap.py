"""The daily cap fails closed (the coordinator, 24 Dec 2026: the cap is the owner's promise, $2 a day; ask/engine.py).

  1. A budget of 0, or none set, for an engine with a key: no outside answer ("no_budget"), never "no limit".
  2. Today's spend cannot be read (Redis down, a counter missing): no outside answer ("spend_unknown"), never "under the cap".
  3. The answers already running count: each attempt reserves its worst cost in Redis before it starts, atomically, so several answers at
     once (on both workers) cannot all slip under the budget; at the budget no new one starts ("budget").
In each case FinLit's own data answers, and the Console says why. Each engine has its own budget, and all engines together have one daily total
(budgets["total"], else the sum of the budgets).
"""
from __future__ import annotations

import asyncio
import dataclasses
import time

import pytest

from finlit.ask import ladder
from finlit.ask import engine as engines
from conftest import TEST_BUDGET
from test_ask import FakeClient, ask, enable  # noqa: F401
from test_ask_771 import failed_today, texts
from test_auth import anon, app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401
from test_writer_w1 import _settings, w1  # noqa: F401

pg = pytest.mark.integration
SMALL = "claude-haiku-5-5"


async def counters(r, **micro):
    """Today's spend counters as the server keeps them: every engine's, each marked as restored from ask_cost_log (engines.seed)."""
    day = engines.today_ist()
    for e in engines.ENGINES:
        await r.hset(f"ask:usage:{day}:{e}", mapping={"spent_micro": micro.get(e, 0), engines.SEED_FIELD: 1})


# ------------------------------------------------------------------------------------------------------------------ the rule

def test_no_budget_or_zero_means_no_outside_answer():
    for budgets in ({}, {"claude": 0}, {"claude": 0.0}, {"openai": 2.0}, None):
        assert engines.blocked({"budgets": budgets}, "claude", {"claude": 0.0}) == "no_budget", budgets
    assert engines.cap_reason(_settings(), {"budgets": {"claude": 0}}, {"claude": 0.0}) == "no_budget"
    assert engines.usable(_settings(), {"budgets": {}}, {"claude": 0.0}) == []


def test_a_spend_that_cannot_be_read_means_no_outside_answer():
    cfg = {"budgets": {"claude": 2.0}}
    assert engines.blocked(cfg, "claude", None) == "spend_unknown"
    assert engines.blocked(cfg, "claude", {"openai": 0.0}) == "spend_unknown"         # this engine's counter missing
    assert engines.cap_reason(_settings(), cfg, None) == "spend_unknown"
    assert engines.blocked(cfg, "claude", {"claude": 0.0, "openai": 0.0, "perplexity": 0.0}) is None


async def test_spent_today_says_unreadable_instead_of_zero():
    class Down:
        async def hget(self, *a, **k):
            raise ConnectionError("redis down")
    engines._spent.update(value={}, at=0.0, day="")
    assert await engines.spent_today(Down()) is None
    engines._spent.update(value={}, at=0.0, day="")


def test_answers_running_and_one_more_count_against_the_budget():
    cfg, rest = {"budgets": {"claude": 2.0}}, {"openai": 0.0, "perplexity": 0.0}
    assert engines.blocked(cfg, "claude", {**rest, "claude": 1.80}, reserved=0.10, one=0.06) is None
    assert engines.blocked(cfg, "claude", {**rest, "claude": 1.80}, reserved=0.15, one=0.06) == "budget"
    assert engines.blocked(cfg, "claude", {**rest, "claude": 2.0}) == "budget"


def test_one_daily_total_for_every_engine_together():
    both = _settings(openai_key=True)
    full = {"claude": 0.0, "openai": 0.0, "perplexity": 0.0}
    # the owner's $2: each engine may have $2, but all together stop at $2
    cfg = {"budgets": {"claude": 2.0, "openai": 2.0, "total": 2.0}}
    assert engines.daily_total(cfg) == 2.0
    assert engines.usable(both, cfg, {**full, "claude": 1.2, "openai": 0.5}) == ["claude", "openai"]
    assert engines.usable(both, cfg, {**full, "claude": 1.5, "openai": 0.5}) == []          # $2.00 in all: neither starts
    assert engines.cap_reason(both, cfg, {**full, "claude": 1.5, "openai": 0.5}) == "budget"
    assert engines.blocked(cfg, "openai", {**full, "claude": 1.5, "openai": 0.45}, one=0.07) == "budget"   # one more answer would pass the total
    # no total set: the total is the sum of the engines' budgets
    cfg = {"budgets": {"claude": 2.0, "openai": 1.0}}
    assert engines.daily_total(cfg) == 3.0
    assert engines.usable(both, {"budgets": cfg["budgets"]}, {**full, "claude": 2.0, "openai": 0.2}) == ["openai"]   # Claude at its $2: ChatGPT answers
    assert engines.capped(both, cfg, {**full, "claude": 2.0, "openai": 1.0})
    assert engines.blocked(cfg, "openai", {"claude": 1.0, "openai": 0.1}) == "spend_unknown"   # another engine's spend unreadable: the total is unknown
    # the coordinator's check: an empty total with empty engine budgets is never "no limit"
    for empty in ({}, {"budgets": {}}, {"budgets": {"total": 5.0}}):
        assert engines.daily_total(empty) == (5.0 if empty.get("budgets", {}).get("total") else 0.0)
        assert engines.capped(both, empty, full) and engines.cap_reason(both, empty, full) == "no_budget"
    assert engines.cap_reason(both, {"budgets": {"claude": 2.0}}, {**full, "claude": 0.5}) is None   # Claude may; ChatGPT, unbudgeted, never
    assert engines.blocked({"budgets": {"claude": 2.0}}, "openai", full) == "no_budget"


def test_one_answers_worst_cost_is_reserved():
    # the small model, a heavy question's 7 rounds plus the writing round, 6,000 tokens of room: about $0.07 (two web searches are $0.02 of it)
    usd = engines.reserve_usd(SMALL, 7, 6000)
    assert 0.05 < usd < 0.10, usd
    assert engines.reserve_usd("claude-opus-5-5", 7, 6000) > 40 * usd / 2       # a large model reserves far more, so fewer start under a cap


# ------------------------------------------------------------------------------------------------------------------ the reservation (real Redis)

@pg
async def test_several_answers_at_once_cannot_all_slip_under_the_budget(app):  # noqa: F811
    r = app.state.store.redis
    day = engines.today_ist()
    await r.delete(f"ask:reserved:{day}:claude", f"ask:usage:{day}:claude")
    await counters(r, claude=1_850_000)                                                  # $1.85 spent of $2
    cfg = {"budgets": {"claude": 2.0}}
    got = await asyncio.gather(*[engines.reserve(r, cfg, "claude", 0.04) for _ in range(8)])
    started = [k for why, k in got if why is None]
    assert len(started) == 3 and all(why == "budget" for why, k in got if k is None)     # 1.85 + 3 x 0.04 = 1.97; a fourth would pass $2
    for k in started:
        await engines.release(r, k, 40_000)
    assert int(await r.get(f"ask:reserved:{day}:claude") or 0) == 0                     # every reservation given back
    assert int(await r.get(f"ask:reserved:{day}:total") or 0) == 0
    why, k = await engines.reserve(r, cfg, "claude", 0.04)
    assert why is None
    await engines.release(r, k, 40_000)
    await r.delete(f"ask:reserved:{day}:claude", f"ask:reserved:{day}:total", f"ask:usage:{day}:claude")


@pg
async def test_answers_on_two_engines_at_once_share_one_total(app):  # noqa: F811
    r, day = app.state.store.redis, engines.today_ist()
    names = [f"ask:reserved:{day}:{e}" for e in (*engines.ENGINES, "total")] + [f"ask:usage:{day}:{e}" for e in engines.ENGINES]
    await r.delete(*names)
    await counters(r, claude=1_000_000, openai=850_000)                                  # $1.00 on Claude, $0.85 on ChatGPT: $1.85 of the $2 total
    cfg = {"budgets": {"claude": 2.0, "openai": 2.0, "total": 2.0}}
    got = await asyncio.gather(*[engines.reserve(r, cfg, e, 0.04) for e in ("claude", "openai") * 4])
    assert sum(1 for why, _ in got if why is None) == 3                                   # 1.85 + 3 x 0.04 = 1.97; each engine alone had room for more
    for why, k in got:
        await engines.release(r, k, 40_000)
    await r.delete(*names)


async def test_a_redis_that_does_not_answer_starts_nothing():
    class Down:
        def pipeline(self, **k):
            raise ConnectionError("redis down")
    assert await engines.reserve(Down(), {"budgets": {"claude": 2.0}}, "claude", 0.04) == ("spend_unknown", None)
    assert await engines.reserve(Down(), {"budgets": {}}, "claude", 0.04) == ("no_budget", None)


@pg
async def test_an_attempt_thrown_away_is_still_added_to_the_spend(app, monkeypatch):  # noqa: F811
    r = app.state.store.redis
    day = engines.today_ist()
    await r.delete(f"ask:reserved:{day}:claude", f"ask:usage:{day}:claude")
    await counters(r)
    pool = app.state.store.pool
    async with pool.acquire() as c:
        before = await c.fetchval("SELECT count(*) FROM ask_cost_log WHERE kind = 'extra' AND engine = 'claude'")
    usage = {"input": 10_000, "output": 2_000, "cache_read": 0, "cache_write": 0, "web_searches": 0}

    async def empty(*a, **k):
        return {"text": "", "stop": "end_turn", "usage": usage}
    monkeypatch.setattr(engines, "_run_one", empty)
    st = _settings()

    async def emit(*a):
        return None
    out = await engines.answer("claude", st, {"mode": "claude", "budgets": {"claude": 2.0}, "fallback": False}, None, [], emit, [], "low",
                               None, allow_fallback=True, redis=r, pool=pool)
    assert not out["text"]
    async with pool.acquire() as c:                     # and in ask_cost_log, so it survives Redis
        assert await c.fetchval("SELECT count(*) FROM ask_cost_log WHERE kind = 'extra' AND engine = 'claude'") == before + 1
    assert int(await r.hget(f"ask:usage:{day}:claude", "spent_micro") or 0) == int(round(engines.cost(st.ask_model, usage) * 1e6)) > 0
    assert int(await r.get(f"ask:reserved:{day}:claude") or 0) == 0
    await r.delete(f"ask:reserved:{day}:claude", f"ask:usage:{day}:claude")


# ------------------------------------------------------------------------------------------------------------------ the ask route

@pg
async def test_with_no_budget_set_the_switch_alone_spends_nothing(w1):  # noqa: F811
    TEST_BUDGET["on"] = False                     # the switch as the database holds it: no budget
    client = FakeClient([{"text": ["P/E is the share price divided by the earnings per share."]}])
    enable(w1, client)
    m = await signed_in(w1, "cap-none@example.com", plan="gold")
    _, ev = await ask(m, "How is Reliance doing?", symbol="RELIANCE")
    done = ev[-1][1]
    assert client.calls == [] and done["reason"] == "no_budget" and done["engine"] == "finlit-data" and texts(ev).strip()
    assert "set a daily budget first" in ladder.REASONS["no_budget"]
    assert (await failed_today(w1)).get("reason:no_budget") == 1


@pg
async def test_a_spend_that_cannot_be_read_spends_nothing(w1, monkeypatch):  # noqa: F811
    client = FakeClient([{"text": ["P/E is the share price divided by the earnings per share."]}])
    enable(w1, client)

    async def unreadable(redis, pool=None):
        return None
    monkeypatch.setattr(engines, "spent_today", unreadable)
    m = await signed_in(w1, "cap-unknown@example.com", plan="gold")
    _, ev = await ask(m, "How is Reliance doing?", symbol="RELIANCE")
    assert client.calls == [] and ev[-1][1]["reason"] == "spend_unknown" and ev[-1][1]["engine"] == "finlit-data"


@pg
async def test_the_reservation_stops_an_answer_the_slow_spend_figure_would_let_through(w1):  # noqa: F811
    """spent_today() is read at most every 30 s; the check before the answer cards reads the spend fresh (engines.headroom), with one answer's
    worst cost. Here the 30-second figure says $0 while $1.99 has been spent: the writer is off from that check on (over_cap, so the card gate
    opens), no writer is called, and FinLit's own data answers with the reason "budget"."""
    client = FakeClient([{"text": ["P/E is the share price divided by the earnings per share."]}])
    enable(w1, client)
    r, day = w1.state.store.redis, engines.today_ist()
    engines._cfg.update(value={**engines.DEFAULT, "mode": "claude", "budgets": {"claude": 2.0}}, at=1e12)
    engines._spent.update(value={"claude": 0.0, "openai": 0.0, "perplexity": 0.0}, at=time.monotonic(), day=day)
    await r.delete(f"ask:reserved:{day}:claude")
    await r.hset(f"ask:usage:{day}:claude", "spent_micro", 1_990_000)
    try:
        m = await signed_in(w1, "cap-fresh@example.com", plan="gold")
        _, ev = await ask(m, "How is Reliance doing?", symbol="RELIANCE")
        done = ev[-1][1]
        assert client.calls == [] and done["reason"] == "budget" and done["engine"] == "finlit-data" and texts(ev).strip()
        assert int(await r.get(f"ask:reserved:{day}:claude") or 0) == 0
    finally:
        await r.delete(f"ask:reserved:{day}:claude", f"ask:usage:{day}:claude")


@pg
async def test_the_console_says_why_an_engine_does_not_answer(w1):  # noqa: F811
    from test_ask_answer_v2 import admin_with_mfa
    TEST_BUDGET["on"] = False
    engines.reset()
    enable(w1, FakeClient([]))                     # Claude's key is on the server; no budget is set for it
    a = await admin_with_mfa(w1, "cap-admin@example.com")
    s = (await a.get("/api/admin/ask-engine")).json()
    assert s["blocked"].get("claude") == "no_budget" and "claude" not in s["usable"]


@pg
async def test_over_cap_is_decided_before_the_answer_cards_for_the_total_too(w1, monkeypatch):  # noqa: F811
    """B3's depth gate (#2679) reads over_cap to let a card answer under Detailed: so the all-engines total used up must make over_cap true at
    that point, not only later at the reservation (which is never reached here)."""
    client = FakeClient([{"text": ["x"]}])
    enable(w1, client)
    r, day = w1.state.store.redis, engines.today_ist()

    async def never(*a, **k):
        raise AssertionError("the reservation is not reached: the writer was off before the answer cards")
    monkeypatch.setattr(engines, "reserve", never)
    engines._cfg.update(value={**engines.DEFAULT, "mode": "claude", "budgets": {"claude": 2.0, "openai": 2.0, "total": 2.0}}, at=1e12)
    engines._spent.update(value={"claude": 0.0, "openai": 0.0, "perplexity": 0.0}, at=time.monotonic(), day=day)
    await r.delete(f"ask:reserved:{day}:claude", f"ask:reserved:{day}:total")
    await r.hset(f"ask:usage:{day}:claude", "spent_micro", 1_000_000)
    await r.hset(f"ask:usage:{day}:openai", "spent_micro", 990_000)                # $1.99 of the $2 total, Claude alone at half its budget
    try:
        m = await signed_in(w1, "cap-gate@example.com", plan="gold")
        _, ev = await ask(m, "How is Reliance doing?", symbol="RELIANCE")
        assert client.calls == [] and ev[-1][1]["reason"] == "budget" and ev[-1][1]["engine"] == "finlit-data"
    finally:
        await r.delete(f"ask:usage:{day}:claude", f"ask:usage:{day}:openai")


@pg
async def test_a_reservation_refused_after_the_check_still_gives_the_answer_card(w1, monkeypatch):  # noqa: F811
    """Two members at once: the check before the answer cards passed, then the other answer took the last of the budget, so the reservation is
    refused when the writer would start. The member gets the answer card (here under Detailed, which skips the card gate while the writer can
    answer), never the bare figures line; not counted."""
    monkeypatch.setenv("ASK_CARDS", "on")
    client = FakeClient([{"text": ["x"]}])
    enable(w1, client)

    async def room(*a, **k):
        return None

    async def full(*a, **k):
        return "budget", None
    monkeypatch.setattr(engines, "headroom", room)
    monkeypatch.setattr(engines, "reserve", full)
    m = await signed_in(w1, "cap-race@example.com", plan="gold")
    _, ev = await ask(m, "What is ROE?", depth="deep")
    done = ev[-1][1]
    assert client.calls == [] and done["engine"] == "card" and done["reason"] == "budget" and done["counted"] is False
    assert (await failed_today(w1)).get("reason:budget") == 1


# ------------------------------------------------------------------------------------------------------------------ the coordinator's holes (26 Dec)
async def _log_spend(pool, usd: float) -> int:
    async with pool.acquire() as c:
        return await c.fetchval("INSERT INTO ask_cost_log (day, engine, model, kind, cost_usd) VALUES ($1, 'claude', $2, 'question', $3) RETURNING id",
                                __import__("datetime").date.fromisoformat(engines.today_ist()), SMALL, usd)


@pg
async def test_a_redis_restart_mid_day_does_not_give_another_budget(w1):  # noqa: F811
    """Hole 1: Redis keeps nothing on disk on the server; after a restart the day's counters are gone. $1.95 is in ask_cost_log: the counters
    are restored from it before the check, and the next answer does not start."""
    client = FakeClient([{"text": ["x"]}])
    enable(w1, client)
    r, day, pool = w1.state.store.redis, engines.today_ist(), w1.state.store.pool
    engines._cfg.update(value={**engines.DEFAULT, "mode": "claude", "budgets": {"claude": 2.0}}, at=1e12)
    row = await _log_spend(pool, 1.95)
    await r.delete(*[f"ask:usage:{day}:{e}" for e in engines.ENGINES], f"ask:reserved:{day}:claude", f"ask:reserved:{day}:total")   # the restart
    engines.reset()
    engines._cfg.update(value={**engines.DEFAULT, "mode": "claude", "budgets": {"claude": 2.0}}, at=1e12)
    try:
        m = await signed_in(w1, "cap-restart@example.com", plan="gold")
        _, ev = await ask(m, "How is Reliance doing?", symbol="RELIANCE")
        assert client.calls == [] and ev[-1][1]["reason"] == "budget" and ev[-1][1]["engine"] == "finlit-data"
        assert int(await r.hget(f"ask:usage:{day}:claude", "spent_micro")) >= 1_950_000           # restored, marked
        assert await r.hget(f"ask:usage:{day}:claude", engines.SEED_FIELD)
    finally:
        async with pool.acquire() as c:
            await c.execute("DELETE FROM ask_cost_log WHERE id = $1", row)
        await r.delete(*[f"ask:usage:{day}:{e}" for e in engines.ENGINES])


@pg
async def test_redis_counters_gone_and_postgres_unreadable_start_nothing(w1, monkeypatch):  # noqa: F811
    client = FakeClient([{"text": ["x"]}])
    enable(w1, client)
    r, day = w1.state.store.redis, engines.today_ist()
    await r.delete(*[f"ask:usage:{day}:{e}" for e in engines.ENGINES])
    engines.reset()

    async def down(pool):
        raise OSError("postgres is down")
    monkeypatch.setattr(engines, "logged_today", down)
    assert await engines.seed(r, w1.state.store.pool) is False
    assert await engines.spent_today(r, w1.state.store.pool) is None
    m = await signed_in(w1, "cap-bothdown@example.com", plan="gold")
    _, ev = await ask(m, "How is Reliance doing?", symbol="RELIANCE")
    assert client.calls == [] and ev[-1][1]["reason"] == "spend_unknown"


@pg
async def test_a_counter_that_vanishes_after_the_check_stops_the_reservation(app):  # noqa: F811
    r, day = app.state.store.redis, engines.today_ist()
    await counters(r)
    await r.hdel(f"ask:usage:{day}:openai", engines.SEED_FIELD)                     # evicted between the check and the start
    assert (await engines.reserve(r, {"budgets": {"claude": 2.0}}, "claude", 0.04))[0] == "spend_unknown"
    assert await engines.headroom(r, {"budgets": {"claude": 2.0}}, "claude", 0.04) == "spend_unknown"
    assert int(await r.get(f"ask:reserved:{day}:claude") or 0) == 0
    await r.delete(*[f"ask:usage:{day}:{e}" for e in engines.ENGINES])


@pg
async def test_the_reservation_is_held_until_the_cost_is_recorded(app, monkeypatch):  # noqa: F811
    """Hole 2: between the end of an answer and record() writing its cost, its reservation still counts; a rewrite reserves its own."""
    r, day = app.state.store.redis, engines.today_ist()
    await r.delete(f"ask:reserved:{day}:claude", f"ask:reserved:{day}:total")
    await counters(r)
    usage = {"input": 1_000, "output": 200, "cache_read": 0, "cache_write": 0, "web_searches": 0}

    async def ok(*a, **k):                      # one request, through the meter, as the engines' loops do
        from finlit.ask import meter
        await meter.before([{"role": "user", "content": "What is P/E?"}], 6000)
        meter.spent(usage)
        return {"text": "An answer.", "stop": "end_turn", "usage": usage, "tools": [], "calls": []}
    monkeypatch.setattr(engines, "_run_one", ok)

    async def emit(*a):
        return None
    cfg, holds = {"mode": "claude", "budgets": {"claude": 2.0}, "fallback": False}, []
    await engines.answer("claude", _settings(), cfg, None, [], emit, [], "low", None, redis=r, holds=holds)
    first = int(await r.get(f"ask:reserved:{day}:claude") or 0)
    assert len(holds) == 1 and first > 0                                             # still held: the cost is not recorded yet
    await engines.answer("claude", _settings(), cfg, None, [], emit, [], "low", None, allow_fallback=False, redis=r, holds=holds)   # a rewrite
    assert len(holds) == 2 and int(await r.get(f"ask:reserved:{day}:claude")) == 2 * first
    await engines.release_holds(r, holds)
    assert holds == [] and int(await r.get(f"ask:reserved:{day}:claude") or 0) == 0
    await counters(r, claude=1_999_000)                                              # a rewrite that may not start raises the cap's reason
    with pytest.raises(engines.Capped):
        await engines.answer("claude", _settings(), cfg, None, [], emit, [], "low", None, allow_fallback=False, redis=r, holds=holds)
    assert holds == []
    await r.delete(*[f"ask:usage:{day}:{e}" for e in engines.ENGINES])


@pg
async def test_after_an_answer_nothing_stays_reserved_and_its_cost_is_counted(w1):  # noqa: F811
    client = FakeClient([{"text": ["P/E is the share price divided by the earnings per share."]}])
    enable(w1, client)
    r, day = w1.state.store.redis, engines.today_ist()
    await r.delete(f"ask:reserved:{day}:claude", f"ask:reserved:{day}:total")
    m = await signed_in(w1, "cap-held@example.com", plan="gold")
    await ask(m, "What is P/E?")
    assert len(client.calls) == 1
    await asyncio.sleep(0.2)
    assert int(await r.get(f"ask:reserved:{day}:claude") or 0) == 0 and int(await r.get(f"ask:reserved:{day}:total") or 0) == 0


@pg
async def test_a_reservation_given_back_after_it_expired_never_goes_below_zero(app):  # noqa: F811
    """Hole 3: release() after the key expired (RESERVE_TTL) made it negative, which let extra answers through."""
    r, day = app.state.store.redis, engines.today_ist()
    await counters(r, claude=1_850_000)
    cfg = {"budgets": {"claude": 2.0}}
    why, k = await engines.reserve(r, cfg, "claude", 0.04)
    assert why is None
    await r.delete(*k)                                                               # expired
    await engines.release(r, k, 40_000)
    assert int(await r.get(f"ask:reserved:{day}:claude") or 0) == 0
    got = await asyncio.gather(*[engines.reserve(r, cfg, "claude", 0.04) for _ in range(8)])
    assert sum(1 for w, _ in got if w is None) == 3                                  # as many as before, not more
    for _, kk in got:
        await engines.release(r, kk, 40_000)
    await r.delete(*[f"ask:usage:{day}:{e}" for e in engines.ENGINES])


@pg
async def test_a_failed_counter_write_makes_the_next_check_restore_from_postgres(app):  # noqa: F811
    from finlit.ask import api as ask_api
    r, day = app.state.store.redis, engines.today_ist()
    await counters(r)

    class Half:
        def __getattr__(self, n):
            return getattr(r, n)

        def pipeline(self, *a, **k):
            raise OSError("the counter write failed")

    class S:
        redis, pool = Half(), None
    await ask_api.record(S(), {"usage": {"input": 10, "output": 5}, "engine": "claude", "model": SMALL})
    assert not await r.hget(f"ask:usage:{day}:claude", engines.SEED_FIELD)           # marks gone: the next check restores from ask_cost_log
    await r.delete(*[f"ask:usage:{day}:{e}" for e in engines.ENGINES])



# ------------------------------------------------------------------------------------------------------------------ request by request (B, 26 Dec)
def _fake_loop(requests: int, usage_each: dict, chars_each: int = 30_000):
    """An engine's request loop as ask/service.py runs it: the meter before each request, the usage so far after it."""
    async def run(*a, **k):
        from finlit.ask import meter
        total = {key: 0 for key in usage_each}
        for _ in range(requests):
            await meter.before([{"role": "user", "content": "x" * chars_each}], 6000)
            for key, v in usage_each.items():
                total[key] += v
            meter.spent(total)
            await asyncio.sleep(0)
        return {"text": "An answer.", "stop": "end_turn", "usage": total, "tools": [], "calls": []}
    return run


async def _emit(*a):
    return None


@pg
async def test_each_request_is_topped_up_and_a_refused_one_is_not_sent(app, monkeypatch):  # noqa: F811
    r, day = app.state.store.redis, engines.today_ist()
    await r.delete(f"ask:reserved:{day}:claude", f"ask:reserved:{day}:total")
    usage = {"input": 12_000, "output": 600, "cache_read": 21_000, "cache_write": 0, "web_searches": 0}
    model = engines.model_of("claude", _settings(), {"mode": "claude"})
    one = int(round(engines.cost(model, usage) * 1e6))
    from finlit.ask import meter
    worst = int(round(engines.request_usd(model, meter.chars([{"role": "user", "content": "x" * 30_000}]) // engines.TOKEN_CHARS, 6000) * 1e6))
    seen = []

    async def run(*a, **k):
        from finlit.ask import meter
        total = {key: 0 for key in usage}
        for _ in range(3):
            await meter.before([{"role": "user", "content": "x" * 30_000}], 6000)
            seen.append(int(await r.get(f"ask:reserved:{day}:claude") or 0))
            for key, v in usage.items():
                total[key] += v
            meter.spent(total)
        return {"text": "An answer.", "stop": "end_turn", "usage": total, "tools": [], "calls": []}
    monkeypatch.setattr(engines, "_run_one", run)
    await counters(r)
    holds = []
    await engines.answer("claude", _settings(), {"mode": "claude", "budgets": {"claude": 2.0}, "fallback": False}, None, [], _emit, [], "low",
                         None, redis=r, holds=holds)
    assert seen == [worst, one + worst, 2 * one + worst]               # what it cost so far + the worst of the next request, never the whole answer
    await engines.release_holds(r, holds)
    # the budget leaves room for one request only: the second is refused and not sent; the first's cost is added to the spend
    await counters(r, claude=2_000_000 - worst - one // 2)
    monkeypatch.setattr(engines, "_run_one", _fake_loop(3, usage))
    with pytest.raises(engines.Capped):
        await engines.answer("claude", _settings(), {"mode": "claude", "budgets": {"claude": 2.0}, "fallback": False}, None, [], _emit, [], "low",
                             None, redis=r, holds=[])
    assert int(await r.hget(f"ask:usage:{day}:claude", "spent_micro")) == 2_000_000 - worst - one // 2 + one
    assert int(await r.get(f"ask:reserved:{day}:claude") or 0) == 0
    await r.delete(*[f"ask:usage:{day}:{e}" for e in engines.ENGINES])


@pg
async def test_answers_at_once_on_a_costly_and_a_small_model_and_never_past_the_cap(app, monkeypatch):  # noqa: F811
    """The coordinator's finding B: reserving the heaviest whole answer ($1.83 at 2.00 / 10.00 per million) let one member at a time be answered
    under $2. Request by request: on that model two members at once are both answered; on the small model ten at once are; and however many
    run, the day's spend never passes the cap (every request's real cost is under its estimate). Near the cap a running answer can be refused
    at a later request: its finished requests are added to the spend, and the member gets the answer card or the no-model answer."""
    r, day = app.state.store.redis, engines.today_ist()
    big = "claude-sonnet-5-5"
    await r.delete(f"ask:reserved:{day}:claude", f"ask:reserved:{day}:total")
    await counters(r)
    usage = {"input": 9_000, "output": 900, "cache_read": 21_000, "cache_write": 0, "web_searches": 0}     # one request: about $0.03
    monkeypatch.setattr(engines, "_run_one", _fake_loop(4, usage))
    st = dataclasses.replace(_settings(), ask_model=big)
    cfg = {"mode": "claude", "claudeSelected": big, "budgets": {"claude": 2.0}, "fallback": False}

    async def member():
        holds = []
        try:
            res = await engines.answer("claude", st, cfg, None, [], _emit, [], "low", None, redis=r, holds=holds)
            await r.hincrby(f"ask:usage:{day}:claude", "spent_micro", int(round(engines.cost(big, res["usage"]) * 1e6)))   # record()
            return "answered"
        except engines.Capped:
            return "capped"
        finally:
            await engines.release_holds(r, holds)
    assert (await asyncio.gather(member(), member())) == ["answered", "answered"]      # two at once (the old reservation: one)
    for _ in range(20):                                                # the rest of the day, ten at a time, until the cap stops them
        await asyncio.gather(*[member() for _ in range(10)])
    spent = int(await r.hget(f"ask:usage:{day}:claude", "spent_micro"))
    assert 1_500_000 < spent <= 2_000_000                              # used, and never past the cap
    assert int(await r.get(f"ask:reserved:{day}:claude") or 0) == 0
    # the small model: ten at once, all answered
    await counters(r)
    st, cfg = dataclasses.replace(_settings(), ask_model=SMALL), {**cfg, "claudeSelected": SMALL}
    assert (await asyncio.gather(*[member() for _ in range(10)])).count("answered") == 10
    await r.delete(*[f"ask:usage:{day}:{e}" for e in engines.ENGINES])


# ------------------------------------------------------------------------------------------------------------------ a stopped answer is counted
def _held_loop(first_usage=None, text: str = ""):
    """request 1 (when first_usage is given) finishes; the next request is sent and hangs until it is cancelled (the member presses Stop)."""
    async def run(*a, **k):
        from finlit.ask import meter
        emit = a[5]
        if first_usage:
            await meter.before([{"role": "user", "content": "x" * 3_000}], 6000)
            meter.spent(dict(first_usage))
        await meter.before([{"role": "user", "content": "x" * 3_000}], 6000)
        if text:
            await emit("text", {"text": text})
        await asyncio.sleep(30)
    return run


async def _extra_rows(pool):
    async with pool.acquire() as c:
        return await c.fetchval("SELECT coalesce(sum(cost_usd), 0) FROM ask_cost_log WHERE kind = 'extra' AND engine = 'claude' AND day = $1",
                                __import__("datetime").date.fromisoformat(engines.today_ist()))


@pg
@pytest.mark.parametrize("case", ["before the first word", "mid-answer", "in request 2"])
async def test_a_member_who_presses_stop_is_counted(app, monkeypatch, case):  # noqa: F811
    r, day, pool = app.state.store.redis, engines.today_ist(), app.state.store.pool
    await r.delete(f"ask:reserved:{day}:claude", f"ask:reserved:{day}:total")
    await counters(r)
    usage1 = {"input": 4_000, "output": 300, "cache_read": 21_000, "cache_write": 0, "web_searches": 0}
    monkeypatch.setattr(engines, "_run_one", _held_loop(usage1 if case == "in request 2" else None, "word " * 60 if case == "mid-answer" else ""))
    st = _settings()
    model = engines.model_of("claude", st, {"mode": "claude"})
    before_pg = float(await _extra_rows(pool))
    task = asyncio.ensure_future(engines.answer("claude", st, {"mode": "claude", "budgets": {"claude": 2.0}, "fallback": False}, None, [], _emit, [],
                                                "low", None, redis=r, pool=pool, holds=[]))
    await asyncio.sleep(0.2)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    await asyncio.sleep(0.3)                                                           # the settle runs in a task of its own
    from finlit.ask import meter
    p, _ = engines.prices_of(model)
    est = meter.tokens([{"role": "user", "content": "x" * 3_000}])
    out = (len("word " * 60) // engines.TOKEN_CHARS + 1) if case == "mid-answer" else 6000
    flight = int(round(est * p[0] + engines.RESERVE_PREFIX * p[0] * 1.25 + out * p[2]))
    want = flight + (int(round(engines.cost(model, usage1) * 1e6)) if case == "in request 2" else 0)
    assert int(await r.hget(f"ask:usage:{day}:claude", "spent_micro")) == want > 0             # in Redis
    assert round(float(await _extra_rows(pool)) - before_pg, 6) == round(want / 1e6, 6)       # and in ask_cost_log
    assert int(await r.get(f"ask:reserved:{day}:claude") or 0) == 0                            # nothing stays reserved
    await r.delete(*[f"ask:usage:{day}:{e}" for e in engines.ENGINES])


@pg
async def test_a_provider_error_counts_what_is_known(app, monkeypatch):  # noqa: F811
    """The coordinator's decision: an error in the first request adds nothing (an outage cannot stop answers); after a finished request, that
    request's real cost is added."""
    import anthropic
    import httpx
    r, day, pool = app.state.store.redis, engines.today_ist(), app.state.store.pool
    usage1 = {"input": 4_000, "output": 300, "cache_read": 21_000, "cache_write": 0, "web_searches": 0}
    st = _settings()
    model = engines.model_of("claude", st, {"mode": "claude"})
    for finished in (0, 1):
        await r.delete(f"ask:reserved:{day}:claude", f"ask:reserved:{day}:total")
        await counters(r)

        async def run(*a, **k):
            from finlit.ask import meter
            for _ in range(finished):
                await meter.before([{"role": "user", "content": "x"}], 6000)
                meter.spent(dict(usage1))
            await meter.before([{"role": "user", "content": "x"}], 6000)
            raise anthropic.APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com"))
        monkeypatch.setattr(engines, "_run_one", run)
        with pytest.raises(anthropic.APIConnectionError):
            await engines.answer("claude", st, {"mode": "claude", "budgets": {"claude": 2.0}, "fallback": False}, None, [], _emit, [], "low", None,
                                 allow_fallback=False, redis=r, pool=pool, holds=[])
        got = int(await r.hget(f"ask:usage:{day}:claude", "spent_micro") or 0)
        assert got == (int(round(engines.cost(model, usage1) * 1e6)) if finished else 0)
        assert int(await r.get(f"ask:reserved:{day}:claude") or 0) == 0
    await r.delete(*[f"ask:usage:{day}:{e}" for e in engines.ENGINES])


def test_hindi_counts_a_token_a_character():
    from finlit.ask import meter
    hindi = "रिलायंस का मुनाफा कैसा रहा?"
    assert meter.tokens(hindi) == (len(hindi) - hindi.count(" ") - 1) + (hindi.count(" ") + 1) // 3        # Devanagari: one each; spaces and "?": three a token
    assert meter.tokens(hindi) > 3 * meter.tokens("How did Reliance profit do?") / 2
    assert meter.tokens("₹" * 30) == 30 and meter.tokens("x" * 30) == 10


async def test_a_model_with_no_price_never_answers():
    m = engines.Meter(None, {"budgets": {"claude": 2.0}}, "claude", "claude-made-up-9")
    with pytest.raises(engines.Capped) as e:
        await m.before([{"role": "user", "content": "x"}], 6000)
    assert e.value.reason_code == "no_price" and "no_price" in engines.CAP_REASONS and "no_price" in ladder.REASONS
    assert engines.price_known("claude-haiku-5-5") and not engines.price_known("claude-made-up-9")


# ------------------------------------------------------------------------------------------- the request in flight: script, thinking, searches
def _flying(model="claude-haiku-5-5", thinking=False, held_usd=1.0):
    m = engines.Meter(None, {"budgets": {"claude": 2.0}}, "claude", model)
    m.flight, m.held, m.cost = (1_000, 6_000, thinking), int(held_usd * 1e6), 0
    return m


def _flight_usd(model, est, out, searches=0):
    p = engines.long_prices(model, est + engines.RESERVE_PREFIX)
    return int(round(est * p[0] + engines.RESERVE_PREFIX * p[0] * 1.25 + out * p[2] + searches * engines.WEB_PRICES[engines.engine_of_model(model)] * 1e6))


def test_a_stopped_hindi_answer_counts_its_script():
    from finlit.ask import meter
    hindi = "मुनाफा पिछले साल से बारह प्रतिशत बढ़ा। " * 20
    m = _flying()
    m.streamed = [hindi[:50], hindi[50:]]
    assert m.in_flight() == _flight_usd(m.model, 1_000, meter.tokens(hindi) + 1)
    assert meter.tokens(hindi) > 2 * (len(hindi) // engines.TOKEN_CHARS)          # the old count, three characters a token, was under half


def test_a_stopped_answer_sent_with_thinking_counts_its_whole_room():
    m = _flying(thinking=True)
    m.streamed = ["word " * 60]
    assert m.in_flight() == _flight_usd(m.model, 1_000, 6_000)


def test_a_stopped_answer_counts_its_searches_but_never_above_its_reservation():
    from finlit.ask import meter
    m = _flying()
    m.streamed = ["word " * 60]
    tok = meter.METER.set(m)
    try:
        meter.searched()
        meter.searched()
    finally:
        meter.METER.reset(tok)
    assert m.searches == 2 and m.in_flight() == _flight_usd(m.model, 1_000, 101, searches=2)
    m.held = 5_000                                                                  # $0.005 reserved: the count stops there
    assert m.in_flight() == 5_000


# --------------------------------------------------------------------------------------------------------------------------------- long prompts
@pytest.mark.parametrize("model", ["claude-haiku-5-5", "gpt-6-luna"])
def test_long_prompts_cost_the_long_rate_one_token_past_the_threshold(model):
    from finlit.ask import meter
    thr, q = engines.LONG_PROMPT[model]
    p, _ = engines.prices_of(model)
    # the reservation's estimate
    under = engines.request_usd(model, thr - engines.RESERVE_PREFIX, 1_000)
    over = engines.request_usd(model, thr - engines.RESERVE_PREFIX + 1, 1_000)
    web = 2 * engines.WEB_PRICES[engines.engine_of_model(model)]
    assert under == round(((thr - engines.RESERVE_PREFIX) * p[0] + engines.RESERVE_PREFIX * p[0] * 1.25 + 1_000 * p[2]) / 1e6 + web, 6)
    assert over == round(((thr - engines.RESERVE_PREFIX + 1) * q[0] + engines.RESERVE_PREFIX * q[0] * 1.25 + 1_000 * q[2]) / 1e6 + web, 6)
    # the real cost, one request at a time: cached prefix included in the whole input
    for extra, rate in ((0, p), (1, q)):
        u = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0, "web_searches": 0}
        u["input"], u["output"], u["cache_read"] = 20_000 + extra, 500, thr - 20_000
        meter.long_round(u, model, u["input"], u["output"], u["cache_read"])
        assert engines.cost(model, u) == round(((20_000 + extra) * rate[0] + (thr - 20_000) * rate[1] + 500 * rate[2]) / 1e6, 6)
    # two short requests whose sum passes the threshold stay at the usual rate
    u = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0, "web_searches": 0}
    for _ in range(2):
        u["input"] += thr - 10
        meter.long_round(u, model, thr - 10, 0)
    assert engines.cost(model, u) == round(2 * (thr - 10) * p[0] / 1e6, 6)


# ------------------------------------------------------------------------------------------------------------------------- a rate with an end date
async def test_a_rate_stated_until_a_date_gives_no_price_after_it(monkeypatch):
    model = "google/gemini-3.8-flash"
    assert engines.PRICE_UNTIL[model].isoformat() == "2026-12-31"
    monkeypatch.setattr(engines, "today_ist", lambda: "2026-12-31")
    assert engines.price_known(model)
    monkeypatch.setattr(engines, "today_ist", lambda: "2027-01-01")
    assert not engines.price_known(model) and engines.price_known("perplexity/sonar")
    m = engines.Meter(None, {"budgets": {"perplexity": 2.0}}, "perplexity", model)
    with pytest.raises(engines.Capped) as e:
        await m.before([{"role": "user", "content": "x"}], 6000)
    assert e.value.reason_code == "no_price"
