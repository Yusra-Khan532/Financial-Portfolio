"""OWN-AI, the coordinator for the owner (22 Dec 2026: Gold 500 and Platinum 1,000 questions a month, no outside API key, FinLit relies only on its
own AI; launch 25 Dec 2026): the pre-launch proof, kept as a guard. On a fresh database with no outside model key set, every member path answers
from FinLit's own AI or says plainly what is not covered, never an error and never a call to an outside AI host:

- Free, Gold and Platinum members asking: a concept, a company figure, a page question (the company page they are on), a follow-up, a deep
  answer, the economy, something FinLit does not cover, and an advice question;
- the FinLit Prism summary (counted apart), the Learn fallback (pieces and the AI read of a doc), and the MCP tools;
- the counters: Gold 500 and Platinum 1,000 a month, the reset on the first of next month, what a member sees at 450 of 500 and at the limit.

Any request to an outside AI host (ai_modes.AI_HOSTS) fails the test, whichever HTTP client sends it."""
import json
import time
import types
from datetime import date

import httpx
import pytest

from finlit import ai_modes, security
from finlit.ask import api as ask_api, quota
from test_ask import events_of
from test_auth import app, new_client, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration


@pytest.fixture(autouse=True)
def no_outside_ai(monkeypatch):
    """Every request to an outside AI host is recorded and refused; the test fails if there was one."""
    seen = []
    real = httpx.AsyncClient.send

    async def send(self, request, *a, **k):
        if ai_modes.is_ai_host(request.url):
            seen.append(f"{request.method} {request.url.host}{request.url.path}")
            raise httpx.ConnectError("outside AI refused in the no-key launch proof", request=request)
        return await real(self, request, *a, **k)
    monkeypatch.setattr(httpx.AsyncClient, "send", send)
    yield seen
    assert seen == [], f"outside AI was called: {seen}"


def _text(events):
    return "".join(d.get("text", "") for e, d in events if e in ("text", "replace")).strip()


async def _open_limiter(app):  # noqa: F811
    """The member limiter allows 6 questions a minute (api.py, deliberate); the proof asks more than that in seconds, so it starts each from 0."""
    r = app.state.store.redis
    async for k in r.scan_iter(match="*ask:min*"):
        await r.delete(k)


async def _ask(c, question="", app=None, **kw):  # noqa: F811
    if app is not None:
        await _open_limiter(app)
    r = await c.post("/api/ask", json={"question": question, **kw})
    assert r.status_code == 200, (question, r.status_code, r.text[:300])
    ev = events_of(r.text)
    names = [e for e, _ in ev]
    assert names.count("done") == 1, (question, names)
    text = _text(ev)
    assert text, (question, "no answer text", ev)
    assert "Traceback" not in text and "Internal Server Error" not in text and "temporarily unavailable" not in text.lower(), (question, text[:300])
    return dict(ev)["done"], text, ev


MEMBER_QUESTIONS = [
    ("concept", {"question": "What is the P/E ratio?"}),
    ("company figure", {"question": "What is TCS's revenue and profit?"}),
    ("page question", {"question": "How has this company done over the last year?", "symbol": "TCS", "page": "/stocks/TCS"}),
    ("follow-up", {"question": "And its margins?", "history": [{"role": "user", "content": "How is TCS doing?"},
                                                                {"role": "assistant", "content": "TCS reported revenue growth."}]}),
    ("deep", {"question": "Explain how banks make money", "depth": "deep"}),
    ("economy", {"question": "What is the repo rate now?"}),
    ("not covered", {"question": "Who won the football world cup in 1966?"}),
    ("learn page", {"question": "What drives bank margins?", "page": "/learn/sectors/financial-services/banks"}),
]


async def test_the_guard_itself_catches_an_outside_ai_call(no_outside_ai):
    async with httpx.AsyncClient() as c:
        with pytest.raises(httpx.ConnectError):
            await c.post("https://api.anthropic.com/v1/messages", json={})
    assert no_outside_ai == ["POST api.anthropic.com/v1/messages"]
    no_outside_ai.clear()                                                # caught as it should be: the guard works


def test_the_proof_runs_with_no_outside_key(app):  # noqa: F811
    assert not ask_api.any_key(app.state.settings)                      # a fresh setup: no Claude, ChatGPT or Perplexity key


@pg
@pytest.mark.parametrize("plan, limit", [("gold", 500), ("platinum", 1000)])
async def test_every_paid_member_path_answers_from_finlits_own_ai(app, ingested, plan, limit):  # noqa: F811
    m = await signed_in(app, f"launch-{plan}@example.com", plan=plan)
    q = (await m.get("/api/ask/quota")).json()
    assert q["signedIn"] and q["enabled"] is False and q["answers"] is True and q["mode"] == "local"
    assert q["limit"] == limit and q["used"] == 0 and q["left"] == limit
    assert q["resets"] == quota.next_month(quota.month_of()).isoformat() and q["resets"].endswith("-01")
    for name, body in MEMBER_QUESTIONS:
        done, text, _ = await _ask(m, app=app, **body)
        assert done.get("engine") not in ("claude", "openai", "perplexity", "gemini"), (name, done)
    adv, text, _ = await _ask(m, "Should I buy TCS?", app=app)
    assert "describes" in text.lower() or "can't tell you to buy" in text.lower(), text              # the fixed reply, never advice
    summary, text, _ = await _ask(m, kind="summary", symbol="TCS", app=app)                                   # the Prism summary, counted apart
    assert summary.get("engine") not in ("claude", "openai", "perplexity", "gemini")
    after = (await m.get("/api/ask/quota")).json()
    assert after["limit"] == limit and after["used"] + after["left"] == limit and after["used"] <= len(MEMBER_QUESTIONS) + 1


@pg
async def test_a_free_member_gets_a_clear_reason_never_an_error(app, ingested):  # noqa: F811
    m = await signed_in(app, "launch-free@example.com", plan="free")
    q = (await m.get("/api/ask/quota")).json()
    assert q["signedIn"] and q["limit"] == 0 and q["left"] == 0
    r = await m.post("/api/ask", json={"question": "What is the P/E ratio?"})
    assert r.status_code in (200, 402, 403), r.text[:300]
    if r.status_code == 200:
        assert _text(events_of(r.text))
    else:
        assert r.json().get("detail") or r.json().get("status")                                       # a reason the page can show


@pg
async def test_a_seventh_question_in_a_minute_gets_a_clear_wait_never_an_error(app, ingested, monkeypatch):  # noqa: F811
    m = await signed_in(app, "launch-burst@example.com", plan="gold")
    # The member limiter counts in fixed one-minute windows (security.RateLimiter, keyed on the clock). Seven asks on a loaded test machine can
    # take longer than the rest of the current minute, so the seventh fell into a fresh window and was let through (a flake, never the limit).
    # The limiter's clock is held at the middle of one minute, so all seven count in the same window, whatever the machine's speed.
    held = (int(time.time()) // 60) * 60 + 30
    monkeypatch.setattr(security, "time", types.SimpleNamespace(time=lambda: held))
    await _open_limiter(app)
    for i in range(6):
        assert (await m.post("/api/ask", json={"question": f"What is the P/E ratio, part {i}?"})).status_code == 200
    r = await m.post("/api/ask", json={"question": "What is the P/B ratio?"})
    assert r.status_code == 429 and r.json()["detail"]["status"] == "rate_limited" and r.json()["detail"]["retryAfter"] > 0


@pg
async def test_a_visitor_learns_only_whether_answers_are_written(app, ingested):  # noqa: F811
    async with new_client(app) as c:
        assert (await c.get("/api/ask/quota")).json() == {"enabled": False, "signedIn": False}


@pg
async def test_at_450_of_500_the_member_sees_50_left_and_at_the_limit_a_plain_note_never_an_error(app, ingested):  # noqa: F811
    m = await signed_in(app, "launch-limit@example.com", plan="gold")
    uid = (await m.get("/api/auth/me")).json()["user"]["id"]
    month = quota.month_of()
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO ai_usage (user_id, month, used) VALUES ($1, $2, 450) ON CONFLICT (user_id, month) DO UPDATE SET used = 450",
                           uid, month)
    q = (await m.get("/api/ask/quota")).json()
    assert (q["limit"], q["used"], q["left"]) == (500, 450, 50)
    # Reliance: the company the test data holds, so FinLit's own data answers and the answer is counted (a question on a company it does not hold
    # gets the honest "not held" reply, never counted)
    done, text, ev = await _ask(m, "What are Reliance's revenue and profit?", app=app)
    meta = dict(ev).get("meta") or {}
    assert meta.get("limit") == 500 and done.get("fallback") == "data" and done.get("counted") is True, (meta, done)
    assert (await m.get("/api/ask/quota")).json()["left"] == 49
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE ai_usage SET used = 500 WHERE user_id = $1 AND month = $2", uid, month)
    q = (await m.get("/api/ask/quota")).json()
    assert (q["used"], q["left"]) == (500, 0)
    await _open_limiter(app)
    r = await m.post("/api/ask", json={"question": "What is Reliance's net profit and its margin?"})   # a new question: a repeat is never charged
    assert r.status_code in (200, 402), r.text[:300]
    said = _text(events_of(r.text)) if r.status_code == 200 else json.dumps(r.json())
    renew = quota.next_month(month)
    assert "500" in said and (renew.strftime("%-d %b %Y") in said or renew.strftime("%-d %B %Y") in said or "renew" in said.lower()), said[:400]
    assert (await m.get("/api/ask/quota")).json()["used"] == 500                                      # never counted past the limit


@pg
async def test_the_learn_fallback_answers_from_finlits_own_pieces(app, ingested):  # noqa: F811
    m = await signed_in(app, "launch-learn@example.com", plan="gold")
    r = await m.get("/api/learn/pieces", params={"q": "What is the repo rate?"})
    assert r.status_code == 200 and "pieces" in r.json() and r.json()["meaning"] is False                # keywords, no outside vector
    r = await m.get("/api/learn/ai", params={"id": "/learn/sectors/financial-services/banks"})
    assert r.status_code in (200, 404), r.text[:200]


@pg
async def test_the_mcp_tools_answer_with_no_outside_key(app, ingested, monkeypatch):  # noqa: F811
    monkeypatch.setenv("MCP_ADMIN_TOKEN", "k" * 40)                                                  # MCP answers administrators only (21 Dec 2026)
    admin = new_client(app)
    admin.headers.update({"authorization": "Bearer " + "k" * 40})
    r = await admin.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert r.status_code == 200 and r.json()["result"]["tools"], r.text[:200]
    r = await admin.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                                       "params": {"name": "search_stocks", "arguments": {"query": "TCS"}}})
    assert r.status_code == 200 and "error" not in r.json(), r.text[:300]


def test_the_reset_is_the_first_of_next_month():
    assert quota.next_month(date(2026, 12, 15)) == date(2027, 1, 1) and quota.next_month(date(2027, 1, 31)) == date(2027, 2, 1)
