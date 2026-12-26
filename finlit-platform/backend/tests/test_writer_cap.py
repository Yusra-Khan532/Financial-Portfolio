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
    await r.hset(f"ask:usage:{day}:claude", "spent_micro", 1_850_000)                  # $1.85 spent of $2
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
    await r.hset(f"ask:usage:{day}:claude", "spent_micro", 1_000_000)                    # $1.00 on Claude
    await r.hset(f"ask:usage:{day}:openai", "spent_micro", 850_000)                      # $0.85 on ChatGPT: $1.85 of the $2 total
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
    usage = {"input": 10_000, "output": 2_000, "cache_read": 0, "cache_write": 0, "web_searches": 0}

    async def empty(*a, **k):
        return {"text": "", "stop": "end_turn", "usage": usage}
    monkeypatch.setattr(engines, "_run_one", empty)
    st = _settings()

    async def emit(*a):
        return None
    out = await engines.answer("claude", st, {"mode": "claude", "budgets": {"claude": 2.0}, "fallback": False}, None, [], emit, [], "low",
                               None, allow_fallback=True, redis=r)
    assert not out["text"]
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

    async def unreadable(redis):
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
