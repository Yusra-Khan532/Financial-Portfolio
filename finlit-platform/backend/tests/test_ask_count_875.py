"""Task #875 (22 Dec 2026, the owner through the coordinator): with Gold 500 and Platinum 1000 written answers a month, "check that the counter can't
double-count a retried or streamed answer and that a facts-only answer is counted the way the page says".

- An answer whose stream was cut before its end (Stop, a closed panel, a dropped connection, a deploy) stays counted once; asking it again ("Ask
  again") is not counted a second time (ask/repeat.py). It used to be counted twice.
- The same question sent twice at once (a double press, a resent request) is counted once.
- An answer that calls the model several times (tools, then the writing) is one question.
- A facts-only answer, where time ran out before any written word and the member has only what FinLit read, is not counted, as docs/ASK-AI.md
  says of a too-slow answer and as the panel says of every answer without a written one (it was counted). A stand-in engine's written answer
  stays counted once: test_ask_771.
"""
from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace as NS

from test_ask import FakeClient, FakeStream, ask, enable, pg
from test_auth import app, signed_in  # noqa: F401  (fixtures and the sign-in helper)
from test_integration import ingested, store  # noqa: F401  (fixtures)

from finlit.ask import repeat, service
from waits import settled, until


def test_the_repeat_key_ignores_case_and_spacing_and_keeps_the_page_and_the_chat():
    k = repeat.key("u1", "Why did  TCS fall?", "tcs")
    assert k == repeat.key("u1", "why did tcs fall?", "TCS")
    member, digest = k.split(":")
    assert member == "u1" and len(digest) == 32 and all(c in "0123456789abcdef" for c in digest)   # the words are never stored, only a hash
    assert k != repeat.key("u2", "Why did TCS fall?", "TCS")                          # another member
    assert k != repeat.key("u1", "Why did TCS fall?", "INFY")                         # another page
    assert k != repeat.key("u1", "Why did TCS fall?", "TCS", [NS(role="user", content="Hi"), NS(role="assistant", content="Hello")])   # another chat
    assert repeat.key("u1", "x?", None, [{"role": "user", "content": "a"}]) == repeat.key("u1", "x?", None, [NS(role="user", content="a")])


class _Redis:
    def __init__(self):
        self.d = {}

    async def delete(self, k):
        return 1 if self.d.pop(k, None) is not None else 0

    async def exists(self, k):
        return 1 if k in self.d else 0

    async def set(self, k, v, nx=False, ex=None):
        if nx and k in self.d:
            return None
        self.d[k] = v
        return True


class _Down:
    async def delete(self, k):
        raise ConnectionError("down")

    set = delete


async def test_the_marks_a_cut_answer_is_free_once_and_a_question_still_running_is_free():
    r = _Redis()
    assert await repeat.claim(r, "k") == (False, True)                 # the first asking: counted, and it holds the "being answered" mark
    assert await repeat.claim(r, "k") == (True, False)                 # the same question while the first runs: not counted again
    await repeat.finished(r, "k", received=False, owner=True)          # the first was cut before its end
    assert r.d == {"ask:retry:k": "1"}
    assert await repeat.claim(r, "k") == (True, True)                  # "Ask again": not counted
    await repeat.finished(r, "k", received=True, owner=True)           # received in full: only the one-minute mark of a client's retry
    assert r.d == {"ask:done:k": "1"} and await repeat.claim(r, "k") == (True, True)     # the same request within the minute: not counted
    await repeat.finished(r, "k", received=True, owner=True)
    del r.d["ask:done:k"]                                              # the minute has passed (the mark expires after DONE_SECONDS)
    assert repeat.DONE_SECONDS == 60 and repeat.RETRY_SECONDS == 600
    assert await repeat.claim(r, "k") == (False, True)                 # asked again later: counted, as a new question
    await repeat.finished(r, "k", received=True, owner=False)          # a request that did not set the mark never clears it
    assert r.d == {"ask:inflight:k": "1", "ask:done:k": "1"}
    assert await repeat.claim(_Down(), "k") == (False, False)          # Redis down: counted as before, never an error
    await repeat.finished(_Down(), "k", received=False, owner=True)


class _Drag(FakeStream):
    """Writes the first words, then stalls: the member leaves while it is being written."""

    def __aiter__(self):
        async def gen():
            # WRITER PR 2 (the coordinator, 27 Dec 2026): a line this answer's reads hold (FinLit's own note), ended, so it is shown once checked;
            # the old line ("TCS's revenue grew 6% in FY2026") is in no read and is cut (test_ask_figcheck_762 and the writer tests pin that)
            yield NS(type="text", text="FinLit holds no investor presentation for TCS filed in the last 400 days.\n")
            await asyncio.sleep(30)
        return gen()


class _DragClient(FakeClient):
    def stream(self, **params):
        self.calls.append(params)
        return _Drag({})


async def _ask_and_leave(app, m, question):  # noqa: F811
    """POST /api/ask as the signed-in client `m`, and leave (the connection closes) once the first words of the answer have arrived."""
    body = json.dumps({"question": question}).encode()
    headers = [(k.lower().encode(), v.encode()) for k, v in m.headers.items() if k.lower() not in ("content-length", "content-type", "host")]
    headers += [(b"host", b"test"), (b"content-type", b"application/json"), (b"content-length", str(len(body)).encode()),
                (b"cookie", "; ".join(f"{c.name}={c.value}" for c in m.cookies.jar).encode())]
    words, sent, inbox = asyncio.Event(), [], [{"type": "http.request", "body": body, "more_body": False}]

    async def receive():
        if inbox:
            return inbox.pop(0)
        await words.wait()
        return {"type": "http.disconnect"}

    async def send(msg):
        sent.append(msg)
        if msg["type"] == "http.response.body" and b"event: text" in msg.get("body", b""):
            words.set()

    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST", "scheme": "http", "path": "/api/ask",
             "raw_path": b"/api/ask", "query_string": b"", "root_path": "", "headers": headers, "client": ("127.0.0.1", 50000), "server": ("test", 80)}
    await settled(app(scope, receive, send))
    return b"".join(s.get("body", b"") for s in sent if s["type"] == "http.response.body")


async def _mark(app, kind, member, question, symbol=None):  # noqa: F811
    # the mark is written by a background task once the stream has closed (before: 2 s of polling, then False)
    return bool(await until(lambda: app.state.store.redis.exists(f"ask:{kind}:" + repeat.key(member, question, symbol)), what=f"the {kind} mark"))


@pg
async def test_a_cut_answer_stays_counted_once_and_asking_it_again_is_not_counted_twice(app):  # noqa: F811
    q = "How did TCS's revenue grow in FY2026?"
    enable(app, _DragClient([]))
    m = await signed_in(app, "cut875@example.com", plan="combined")
    uid = (await m.get("/api/auth/me")).json()["user"]["id"]
    got = await _ask_and_leave(app, m, q)
    assert b"event: text" in got and b"event: done" not in got                 # the member left before the end
    assert await _mark(app, "retry", uid, q)                                   # asking again is free for ten minutes
    assert not await app.state.store.redis.exists("ask:inflight:" + repeat.key(uid, q, None))
    assert (await m.get("/api/ask/quota")).json()["used"] == 1                # the cut answer: one question, as before
    enable(app, FakeClient([{"text": ["TCS's revenue grew 6% in FY2026 [results filing]."]}]))
    r, ev = await ask(m, q)                                                    # the panel's "Ask again": the same question, the same chat
    assert r.status_code == 200 and ev[0][0] == "meta" and ev[0][1]["used"] == 1 and ev[0][1]["left"] == 59 and ev[-1][0] == "done"
    assert (await m.get("/api/ask/quota")).json()["used"] == 1                # not counted a second time (it was 2)
    assert not await app.state.store.redis.exists("ask:retry:" + repeat.key(uid, q, None))   # the mark is used up
    async def answered_mark_gone():          # cleared by a background task as the stream closes (before: checked at once, which a slow runner could beat)
        return not await app.state.store.redis.exists("ask:inflight:" + repeat.key(uid, q, None))
    await until(answered_mark_gone, what="the being-answered mark cleared")
    enable(app, FakeClient([{"text": ["Infosys's revenue grew 4%."]}]))
    r, ev = await ask(m, "How did Infosys's revenue grow in FY2026?")          # another question: counted as usual
    assert ev[0][1]["used"] == 2 and (await m.get("/api/ask/quota")).json()["used"] == 2
    await m.aclose()


class _SlowStream(FakeStream):
    release = None                             # the model writes only once the test lets it (before: after a fixed 1.5 s)

    def __aiter__(self):
        inner = super().__aiter__()

        async def gen():
            await self.release.wait()
            async for ev in inner:
                yield ev
        return gen()


class _SlowClient(FakeClient):
    def stream(self, **params):
        self.calls.append(params)
        s = _SlowStream(self.turns.pop(0))
        s.release = self.release
        return s


@pg
async def test_the_same_question_sent_twice_at_once_is_counted_once(app):  # noqa: F811
    client = _SlowClient([{"text": ["P/E is price over earnings per share."]}, {"text": ["P/E is price over earnings per share."]}])
    client.release = asyncio.Event()
    enable(app, client)
    m = await signed_in(app, "twice875@example.com", plan="gold")
    uid = (await m.get("/api/auth/me")).json()["user"]["id"]
    first = asyncio.create_task(ask(m, "What does a high P/E tell me?"))
    async def counted_once():                # the first has taken its question and is still being written (the model waits 1.5 s)
        async with app.state.store.pool.acquire() as conn:
            return await conn.fetchval("SELECT used FROM ai_usage WHERE user_id = $1 AND month = $2", uid, quota.month_of()) == 1
    await until(counted_once, what="the first question counted")
    assert not first.done()                                          # certain now: its model cannot write until released below
    second = asyncio.create_task(ask(m, "What does a high P/E tell me?"))   # the same question again while the first is still being answered
    await until(lambda: len(client.calls) == 2 or second.done(), what="the second question reached the model")
    client.release.set()
    r2, e2 = await second
    r1, e1 = await first
    assert r1.status_code == r2.status_code == 200 and e1[-1][0] == e2[-1][0] == "done"     # both answered
    assert (e1[0][1]["used"], e2[0][1]["used"]) == (1, 1)            # the second used none: the month still shows the first one
    q = (await m.get("/api/ask/quota")).json()
    assert (q["limit"], q["used"], q["left"]) == (500, 1, 499)                 # one question (it was 2); Gold's 500 (the owner, 22 Dec)
    await m.aclose()


@pg
async def test_an_answer_that_calls_the_model_twice_is_one_question(app, ingested):  # noqa: F811
    client = FakeClient([{"tools": [("get_ratios", {"symbol": "TCS"})]}, {"text": ["TCS's ROE was 41.2% in FY2026 [ratios]."]}])
    enable(app, client)
    m = await signed_in(app, "two875@example.com", plan="platinum")
    r, ev = await ask(m, "What was TCS's ROE in FY2026?")
    assert r.status_code == 200 and ev[-1][0] == "done" and len(client.calls) == 2
    q = (await m.get("/api/ask/quota")).json()
    assert (q["limit"], q["used"], q["left"]) == (1000, 1, 999)                # Platinum's 1000 (the owner, 22 Dec)
    await m.aclose()


@pg
async def test_a_facts_only_answer_where_time_ran_out_is_not_counted(app):  # noqa: F811
    said = service.ran_out([("get_company_card", {"symbol": "TCS"})])          # no written word: what FinLit read, nothing more
    enable(app, FakeClient([{"text": [said]}]))
    m = await signed_in(app, "ranout875@example.com", plan="combined")
    r, ev = await ask(m, "Explain TCS's margins over five years in depth?")
    done = ev[-1][1]
    assert r.status_code == 200 and ev[-1][0] == "done" and done["fallback"] in ("data", "have") and done["reason"] == "ran_out"
    assert done["counted"] is False                                           # the panel's "did not use one" (it was counted)
    text = "".join(d["text"] for e, d in ev if e == "text") + "".join(d["text"] for e, d in ev if e == "replace")
    assert text.startswith("FinLit AI ran out of time")
    q = (await m.get("/api/ask/quota")).json()
    assert (q["limit"], q["used"], q["left"]) == (60, 0, 60)
    await m.aclose()


# ---------------------------------------------------------------- what is counted (the coordinator for the owner, 22 Dec 2026): delivered answers
# Card, data, quoted and written answers delivered on a plan with questions are counted; refusals, the no-estimates reply, clarifying questions,
# errors, the links-only fallback, a cut stream's repeat and "ran out of time" are not. Free and the one-area plans keep cards and the data answer
# uncounted (task #621); a used-up month still answers, with the renew note.
from finlit.ask import api as ask_api, quota  # noqa: E402


async def _used(m):
    q = (await m.get("/api/ask/quota")).json()
    return q["used"], q["left"]


@pg
async def test_an_answer_card_is_counted_on_a_plan_with_questions_and_not_on_free(app, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ASK_CARDS", "on")
    enable(app, FakeClient([]))
    g = await signed_in(app, "card875-gold@example.com", plan="gold")
    r, ev = await ask(g, "What is ROE?")
    done = ev[-1][1]
    assert r.status_code == 200 and done["engine"] == "card" and done["counted"] is True
    assert await _used(g) == (1, 499)
    r, ev = await ask(g, "What is ROE?")                       # the same request within a minute (a client's retry): not counted again
    assert ev[-1][1]["engine"] == "card" and ev[-1][1]["counted"] is False and await _used(g) == (1, 499)
    f = await signed_in(app, "card875-free@example.com", plan=None)
    r, ev = await ask(f, "What is ROE?")
    assert ev[-1][1]["engine"] == "card" and ev[-1][1]["counted"] is False and (await f.get("/api/ask/quota")).json()["used"] == 0
    for m in (g, f):
        await m.aclose()


@pg
async def test_a_used_up_month_still_gets_the_card_with_the_renew_note_uncounted(app, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ASK_CARDS", "on")
    enable(app, FakeClient([]))
    c = await signed_in(app, "card875-full@example.com", plan="combined")
    uid = (await c.get("/api/auth/me")).json()["user"]["id"]
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO ai_usage (user_id, month, used) VALUES ($1, $2, 60)", uid, quota.month_of())
    r, ev = await ask(c, "What is ROE?")
    text = "".join(d["text"] for e, d in ev if e == "text")
    assert r.status_code == 200 and ev[-1][1]["engine"] == "card" and ev[-1][1]["counted"] is False and ev[0][1]["left"] == 0
    assert text.startswith("You have used all 60 FinLit AI questions of your plan this month; they renew on ") and "Gold includes 500 a month." in text
    assert "This answer card did not use one." in text and await _used(c) == (60, 0)
    await c.aclose()


@pg
async def test_without_a_key_the_data_answer_is_counted_on_a_plan_with_questions_and_the_links_only_one_is_not(app, ingested):  # noqa: F811
    g = await signed_in(app, "data875-gold@example.com", plan="gold")
    # no engine key: FinLit's own data answers, with Reliance's figures (the one company the test data holds; OWN-AI's on-topic guard,
    # 22 Dec 2026: asked about TCS, which it does not hold, the reply is the honest "not held" with TCS's page, rightly never counted)
    r, ev = await ask(g, "What are Reliance's revenue and profit?")
    done = ev[-1][1]
    assert r.status_code == 200 and done["engine"] == "finlit-data" and done["fallback"] == "data" and done["reason"] == "no_key"
    assert done["counted"] is True and await _used(g) == (1, 499)
    r, ev = await ask(g, "Qwzx vbnm plok?")                       # nothing FinLit holds: the links-only "what FinLit has", never counted
    done = ev[-1][1]
    assert done["fallback"] == "have" and done["counted"] is False and await _used(g) == (1, 499)
    f = await signed_in(app, "data875-free@example.com", plan=None)
    r, ev = await ask(f, "What are TCS's revenue and profit?")
    assert ev[-1][1]["engine"] == "finlit-data" and ev[-1][1]["counted"] is False and ev[-1][1].get("upgrade") is True
    assert (await f.get("/api/ask/quota")).json()["used"] == 0
    for m in (g, f):
        await m.aclose()


@pg
async def test_a_same_day_replay_is_free_for_the_member_who_paid_and_counted_for_another(app):  # noqa: F811
    enable(app, FakeClient([{"text": ["A P/E of 30 means the price is 30 times a year's earnings per share."]}]))
    a = await signed_in(app, "replay875-a@example.com", plan="gold")
    b = await signed_in(app, "replay875-b@example.com", plan="gold")
    q = "What does a P/E of 30 mean for a company?"
    r, ev = await ask(a, q)
    assert ev[0][1]["cached"] is False and ev[-1][0] == "done" and await _used(a) == (1, 499)
    uid_a = (await a.get("/api/auth/me")).json()["user"]["id"]
    await until(lambda: app.state.store.redis.exists(repeat.paid_key(repeat.key(uid_a, q, None), ask_api.ist_today())), what="the paid mark")   # written as the stream closes
    await app.state.store.redis.delete(f"ask:done:{repeat.key((await a.get('/api/auth/me')).json()['user']['id'], q, None)}")   # past the retry minute
    r, ev = await ask(a, q)                                       # the same member, the same day: the replay, free
    assert ev[0][1]["cached"] is True and ev[-1][1]["counted"] is False and await _used(a) == (1, 499)
    r, ev = await ask(b, q)                                       # another member's question answered from the cache: counted
    assert ev[0][1]["cached"] is True and ev[-1][1]["counted"] is True and await _used(b) == (1, 499)
    for m in (a, b):
        await m.aclose()


@pg
async def test_refusals_the_no_estimates_reply_and_clarifying_questions_are_never_counted(app, ingested):  # noqa: F811
    enable(app, FakeClient([]))
    g = await signed_in(app, "refuse875@example.com", plan="gold")
    r, ev = await ask(g, "Should I buy TCS shares now?")          # advice: the fixed reply
    assert ev[-1][1].get("refusal") is True and ev[-1][1]["counted"] is False
    r, ev = await ask(g, "What is the consensus EPS estimate for TCS next year?")   # FinLit keeps no analysts' estimates: the fixed reply
    assert ev[-1][1]["counted"] is False
    r, ev = await ask(g, "How has TCS done lately?")              # too open: FinLit AI asks back first, before anything is counted
    assert ev[-1][1]["engine"] == "clarify" and await _used(g) == (0, 500)
    await g.aclose()
