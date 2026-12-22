"""Task #827 (docs/finlit-ai/PLAN.md E1): answer cards for visitors and the Free plan, POST /api/ask/card (finlit/ask/opencards.py).

  1. Off by default (migration 314): 404 "not_open", nothing counted; the Console switch opens it.
  2. A visitor: 3 cards a day, counted by a daily hash (the address is never kept); a question with no card is never counted and gets links.
  3. A Free member: 30 a month, by account, CSRF checked; a paid member is never limited here; no model is ever called.
  4. Only from FinLit's own pages (Origin), and counted on the scorecard (computed, card, open_card)."""
from __future__ import annotations

import dataclasses
from datetime import date
from types import SimpleNamespace

import pytest

from finlit.ask import opencards as O, quota, service
from test_ask import FakeClient, pg
from test_auth import ORIGIN, anon, app, new_client, signed_in  # noqa: F401,F811
from test_integration import ingested, store  # noqa: F401,F811


async def _switch(app, on: bool):
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ('ai_cards_open', $1) ON CONFLICT (name) DO UPDATE SET enabled = $1", on)
    O.reset()


@pytest.fixture
async def cards_on(app, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ASK_CARDS", "on")
    redis = app.state.store.redis
    for k in await redis.keys("ask:open:*"):
        await redis.delete(k)
    await _switch(app, True)
    client = FakeClient([])
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="sk-open")
    from finlit.ask import api as ask_api
    ask_api._clients["sk-open"] = client
    yield client
    await _switch(app, False)
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="")
    ask_api._clients.pop("sk-open", None)


def test_the_visitor_key_keeps_no_address_and_changes_each_day(monkeypatch):
    req = SimpleNamespace(headers={"user-agent": "UA"}, scope={"state": {"client_ip": "203.0.113.9"}}, client=None,
                          app=SimpleNamespace(state=SimpleNamespace(settings=SimpleNamespace(secret_key="s" * 40, client_ip_header=""))))
    monkeypatch.setattr(O, "ip_of", lambda r: "203.0.113.9")
    a, b = O.visitor_key(req, date(2026, 12, 18)), O.visitor_key(req, date(2026, 12, 19))
    assert a != b and "203" not in a and len(a) == 24


def test_the_limits_are_the_plans_recommended_ones():
    assert (O.VISITOR_PER_DAY, O.FREE_PER_MONTH) == (3, 30)


@pg
async def test_closed_by_default_nothing_counted(app, anon):  # noqa: F811
    await _switch(app, False)
    assert (await anon.get("/api/ask/card/open")).json() == {"open": False}
    r = await anon.post("/api/ask/card", json={"question": "What is ROE?"}, headers=ORIGIN)
    assert r.status_code == 404 and r.json()["detail"]["status"] == "not_open"
    assert await app.state.store.redis.keys("ask:open:*") == []


@pg
async def test_a_visitor_gets_three_cards_a_day_and_no_card_is_never_counted(app, anon, cards_on):  # noqa: F811
    assert (await anon.get("/api/ask/card/open")).json() == {"open": True}
    r = await anon.post("/api/ask/card", json={"question": "What is ROE?"})
    assert r.status_code == 403, "only from FinLit's own pages"
    for i in range(3):
        r = await anon.post("/api/ask/card", json={"question": "What is ROE?"}, headers=ORIGIN)
        b = r.json()
        assert r.status_code == 200 and b["card"]["kind"] == "define" and b["card"]["text"].startswith("Return on equity (ROE): ")
        assert (b["used"], b["limit"], b["left"], b["per"]) == (i + 1, 3, 2 - i, "day") and "not investment advice" in b["card"]["disclaimer"]
    r = await anon.post("/api/ask/card", json={"question": "Why did TCS fall today?"}, headers=ORIGIN)   # no card: not counted, still useful
    b = r.json()
    assert b["card"] is None and b["code"] == "limit_used" and "renew tomorrow" in b["note"]
    keys = await app.state.store.redis.keys("ask:open:v:*")
    assert len(keys) == 1 and b"203" not in keys[0] and b"127.0.0.1" not in keys[0]
    assert cards_on.calls == [], "never a model"


@pg
async def test_a_question_without_a_card_is_not_counted_and_points_somewhere(app, anon, cards_on):  # noqa: F811
    r = await anon.post("/api/ask/card", json={"question": "Why did TCS fall today?"}, headers=ORIGIN)
    b = r.json()
    assert r.status_code == 200 and b["card"] is None and b["code"] == "no_card" and b["used"] == 0
    assert "Written answers to your own questions are part of the combined plan, Gold and Platinum" in b["note"] and isinstance(b["pages"], list)


@pg
async def test_free_counts_by_month_paid_is_never_limited_and_csrf_is_checked(app, cards_on):  # noqa: F811
    f = await signed_in(app, "free827@example.com", plan="free")
    assert quota.allowance(SimpleNamespace(plan="basic", plan_key="free", role="member", extra={}), "question") == 0
    r = await f.post("/api/ask/card", json={"question": "What is ROE?"})
    b = r.json()
    assert r.status_code == 200 and b["card"]["kind"] == "define" and (b["used"], b["limit"], b["per"]) == (1, 30, "month")
    bare = new_client(app)
    bare.cookies.update(f.cookies)
    r = await bare.post("/api/ask/card", json={"question": "What is ROE?"}, headers=ORIGIN)       # signed in, no CSRF token
    assert r.status_code == 403
    g = await signed_in(app, "gold827@example.com", plan="gold")
    r = await g.post("/api/ask/card", json={"question": "What is ROE?"})
    assert r.json()["per"] == "none" and r.json()["left"] is None
    day = service.datetime.now(service.IST).date().isoformat()
    got = {(k.decode() if isinstance(k, bytes) else k): int(v) for k, v in (await app.state.store.redis.hgetall(f"ask:served:{day}")).items()}
    assert got.get("open_card", 0) >= 2 and got.get("card", 0) >= 2
    assert cards_on.calls == []


def test_the_console_switch_accepts_the_name():
    from pathlib import Path
    src = (Path(__file__).parents[1] / "finlit/leadership_api.py").read_text()
    assert '"ai_cards_open"' in src and "opencards.reset()" in src
    mig = (Path(__file__).parents[1] / "finlit/migrations/314_ai_cards_open.sql").read_text()
    assert "('ai_cards_open', false)" in mig and "ON CONFLICT (name) DO NOTHING" in mig


@pg
async def test_a_card_miss_never_tells_a_member_with_written_answers_they_are_a_paid_feature(app, cards_on):  # noqa: F811
    """Task #875 (22 Dec 2026, the coordinator): a Gold, Platinum or Combined member whose question has no card is told their plan includes
    written answers, never that written answers are part of the paid plans; a Free member keeps that note."""
    for plan in ("gold", "platinum", "combined"):
        m = await signed_in(app, f"miss875-{plan}@example.com", plan=plan)
        b = (await m.post("/api/ask/card", json={"question": "Why did TCS fall today?"})).json()
        assert b["card"] is None and b["code"] == "no_card" and b["note"] == O.NO_CARD_WRITTEN, plan
        assert "part of the combined plan" not in b["note"] and "paid" not in b["note"].lower() and isinstance(b["pages"], list), plan
        await m.aclose()
    f = await signed_in(app, "miss875-free@example.com", plan="free")
    b = (await f.post("/api/ask/card", json={"question": "Why did TCS fall today?"})).json()
    assert b["code"] == "no_card" and b["note"] == O.WRITTEN and b["used"] == 0
    await f.aclose()
