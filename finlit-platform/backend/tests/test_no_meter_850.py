"""Task #850 (FinLit AI plan D11, docs/finlit-ai/NO-METER.md): questions without a meter, behind the Console switch ask_no_meter (off by default).

With it on, an answer served without an outside AI model (the own writer's ready answer once its gate has passed, the B3 answer card) uses no
question, on every plan; an answer an outside model writes still does; the free answers keep their own abuse limits; the member is told plainly."""
from datetime import date, datetime, timedelta

import pytest

from finlit.ask import ladder, meter, quota
from finlit.ask.service import IST
from test_ask import FakeClient, ask, enable  # noqa: F401
from test_auth import app, make_admin, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration
READY_Q = "What does FinLit Prism measure?"
READY_TEXT = "FinLit Prism describes a company's financial health from its filings on five measures."


# ---------------------------------------------------------------------------------------------------------------------------- the rule, pure
def test_only_an_answer_an_outside_model_wrote_is_counted():
    assert meter.counts("claude", outside_wrote=True) and meter.counts("openai", outside_wrote=True)
    for free in ("own-writer", "finlit-data", "cards", "guard", "refusal", "cache", "local"):
        assert not meter.counts(free, outside_wrote=True), free
    assert not meter.counts("claude", outside_wrote=False)              # a cached replay of a written answer: no model ran now


def test_a_ready_answer_matches_the_same_question_only_never_a_near_one():
    assert meter.same_question("What is TCS's ROE?", "tcs roe")
    assert meter.same_question("What does FinLit Prism measure?", "FinLit Prism: what does it measure")
    assert not meter.same_question("What is TCS's ROE?", "What is Infosys's ROE?")
    assert not meter.same_question("What is TCS's ROE?", "What is TCS's ROE in 2024?")
    assert not meter.same_question("what is the", "what is it")          # small words only: never a match


async def test_the_switch_is_off_when_it_cannot_be_read():
    class Broken:
        def acquire(self):
            raise RuntimeError("postgres down")
    meter.reset()
    assert await meter.on(Broken()) is False
    meter.reset()


async def test_the_free_limits_fail_closed_without_redis():
    class Down:
        def pipeline(self, transaction=False):
            raise ConnectionError("redis down")
    assert await meter.allow(Down(), "u1", "1.2.3.4") is False


# ---------------------------------------------------------------------------------------------------------------------------- end to end
async def _ready(app, passed_days=14):
    pool = app.state.store.pool
    today = datetime.now(IST).date()
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM own_writer_scores")
        await conn.execute("DELETE FROM own_answers WHERE run_id = 'run-850'")
        for i in range(passed_days):
            await conn.execute("INSERT INTO own_writer_scores (day, answers, overlap, own, outside, gap, kept, dropped) VALUES ($1, 30, 25, 0.9, 0.8, 0.1, 20, 5)",
                               today - timedelta(days=i))
        await conn.execute("INSERT INTO own_answers (key, question, run_id, writer, model, text, status, facts_hash, sources, as_of) "
                           "VALUES ('Q-850', $1, 'run-850', 'model', 'own', $2, 'kept', 'h', '[\"Source: FinLit Prism page\"]', $3)",
                           READY_Q, READY_TEXT, date.today())


async def _switch(app, on: bool):
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ('ask_no_meter', $1) ON CONFLICT (name) DO UPDATE SET enabled = $1", on)
    meter.reset()


async def _used(app, email):
    async with app.state.store.pool.acquire() as conn:
        uid = await conn.fetchval("SELECT id::text FROM users WHERE lower(email) = $1", email)
    return await quota.used(app.state.store.pool, uid, quota.month_of())


def _text(ev):
    return "".join(d["text"] for e, d in ev if e == "text")


@pg
async def test_the_switch_is_off_by_default_and_then_nothing_changes(app):
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = 'ask_no_meter'") is False   # migration 305
    await _ready(app)
    meter.reset()
    enable(app, FakeClient([{"text": ["Prism has five measures."]}]))
    m = await signed_in(app, "off-850@example.com", plan="gold")
    assert (await m.get("/api/ask/quota")).json()["noMeter"] is False
    _, ev = await ask(m, READY_Q)
    assert _text(ev) == "Prism has five measures." and ev[-1][1].get("meter") is None
    assert await _used(app, "off-850@example.com") == 1


@pg
async def test_with_the_switch_on_a_ready_answer_is_free_on_every_plan_and_a_written_one_still_counts(app):
    await _ready(app)
    await _switch(app, True)
    enable(app, FakeClient([{"text": ["Infosys's ROE is in its report."]}]))
    try:
        m = await signed_in(app, "on-850@example.com", plan="gold")
        assert (await m.get("/api/ask/quota")).json()["noMeter"] is True
        _, ev = await ask(m, "FinLit Prism: what does it measure?")
        done = ev[-1][1]
        assert READY_TEXT in _text(ev) and "Source: FinLit Prism page" in _text(ev)
        assert done["meter"] == "free" and done["counted"] is False and done["engine"] == "own-writer" and done["free"] == "ready"
        assert ev[0][1]["noMeter"] is True and await _used(app, "on-850@example.com") == 0
        _, ev = await ask(m, "What is Infosys's ROE?")                       # needs the outside model: counted as before
        assert _text(ev) == "Infosys's ROE is in its report." and await _used(app, "on-850@example.com") == 1
        f = await signed_in(app, "free-850@example.com")                     # the Free plan gets the ready answer too, never the upgrade note
        _, ev = await ask(f, READY_Q)
        assert READY_TEXT in _text(ev) and ev[-1][1]["meter"] == "free" and not ev[-1][1].get("upgrade")
        served = await app.state.store.redis.hgetall(meter.FREE_SERVED.format(day=datetime.now(IST).date().isoformat()))
        assert {(k.decode() if isinstance(k, bytes) else k): int(v) for k, v in served.items()} == {"ready": 2}
    finally:
        await _switch(app, False)


@pg
async def test_no_ready_answer_before_the_gate_has_passed(app):
    await _ready(app, passed_days=13)
    await _switch(app, True)
    enable(app, FakeClient([{"text": ["Written."]}]))
    try:
        m = await signed_in(app, "gate-850@example.com", plan="gold")
        _, ev = await ask(m, READY_Q)
        assert _text(ev) == "Written." and await _used(app, "gate-850@example.com") == 1
    finally:
        await _switch(app, False)


@pg
async def test_an_answer_card_is_free_and_a_follow_up_goes_to_the_written_answer(app):
    async def card(gw, question, symbol, reads):
        return {"text": "**P/E**: the price over a year's earnings per share. Source: FinLit Glossary.", "pages": [{"to": "/glossary", "label": "Glossary"}]} \
            if "p/e" in question.lower() else None
    await _ready(app, passed_days=0)
    await _switch(app, True)
    enable(app, FakeClient([{"text": ["Written follow-up."]}]))
    ladder.card_hook = card
    try:
        m = await signed_in(app, "card-850@example.com", plan="silver")
        _, ev = await ask(m, "What is P/E?")
        assert _text(ev).startswith("**P/E**") and ev[-1][1]["free"] == "card" and ev[-1][1]["pages"] == [{"to": "/glossary", "label": "Glossary"}]
        _, ev = await ask(m, "And for TCS?", history=[{"role": "user", "content": "What is P/E?"}, {"role": "assistant", "content": "P/E is ..."}])
        assert _text(ev) == "Written follow-up." and await _used(app, "card-850@example.com") == 1
    finally:
        ladder.card_hook = None
        await _switch(app, False)


@pg
async def test_free_answers_keep_their_own_limit_then_answer_as_usual(app, monkeypatch):
    monkeypatch.setattr(meter, "FREE_PER_DAY", 2)
    await _ready(app)
    await _switch(app, True)
    enable(app, FakeClient([{"text": ["Written after the limit."]}]))
    try:
        m = await signed_in(app, "lim-850@example.com", plan="gold")
        for _ in range(2):
            _, ev = await ask(m, READY_Q)
            assert ev[-1][1].get("meter") == "free"
        _, ev = await ask(m, READY_Q)                                         # the third today: the usual path (written, counted)
        assert _text(ev) == "Written after the limit." and await _used(app, "lim-850@example.com") == 1
    finally:
        await _switch(app, False)


@pg
async def test_an_administrator_flips_the_switch_in_console(app):
    import time
    from finlit.auth import crypto
    admin = await make_admin(app, "boss-850@example.com")
    secret = (await admin.post("/api/me/mfa/setup")).json()["secret"]
    assert (await admin.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    r = await admin.put("/api/admin/features/ask_no_meter", json={"enabled": True})
    assert r.status_code == 200, r.text
    assert await meter.on(app.state.store.pool) is True                     # at once on this worker (the cache is reset)
    await admin.put("/api/admin/features/ask_no_meter", json={"enabled": False})
    assert await meter.on(app.state.store.pool) is False
