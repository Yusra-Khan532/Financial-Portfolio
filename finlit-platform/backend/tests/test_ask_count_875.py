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
    await repeat.finished(r, "k", received=True, owner=True)           # received in full: no mark left
    assert r.d == {} and await repeat.claim(r, "k") == (False, True)   # asked again later: counted, as a new question
    await repeat.finished(r, "k", received=True, owner=False)          # a request that did not set the mark never clears it
    assert r.d == {"ask:inflight:k": "1"}
    assert await repeat.claim(_Down(), "k") == (False, False)          # Redis down: counted as before, never an error
    await repeat.finished(_Down(), "k", received=False, owner=True)


class _Drag(FakeStream):
    """Writes the first words, then stalls: the member leaves while it is being written."""

    def __aiter__(self):
        async def gen():
            yield NS(type="text", text="TCS's revenue grew 6% in FY2026 [results filing].")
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
    await asyncio.wait_for(app(scope, receive, send), 20)
    return b"".join(s.get("body", b"") for s in sent if s["type"] == "http.response.body")


async def _mark(app, kind, member, question, symbol=None):  # noqa: F811
    for _ in range(40):                    # the mark is written by a background task once the stream has closed
        if await app.state.store.redis.exists(f"ask:{kind}:" + repeat.key(member, question, symbol)):
            return True
        await asyncio.sleep(0.05)
    return False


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
    assert not await app.state.store.redis.exists("ask:inflight:" + repeat.key(uid, q, None))
    enable(app, FakeClient([{"text": ["Infosys's revenue grew 4%."]}]))
    r, ev = await ask(m, "How did Infosys's revenue grow in FY2026?")          # another question: counted as usual
    assert ev[0][1]["used"] == 2 and (await m.get("/api/ask/quota")).json()["used"] == 2
    await m.aclose()


class _SlowStream(FakeStream):
    def __aiter__(self):
        inner = super().__aiter__()

        async def gen():
            await asyncio.sleep(0.6)
            async for ev in inner:
                yield ev
        return gen()


class _SlowClient(FakeClient):
    def stream(self, **params):
        self.calls.append(params)
        return _SlowStream(self.turns.pop(0))


@pg
async def test_the_same_question_sent_twice_at_once_is_counted_once(app):  # noqa: F811
    enable(app, _SlowClient([{"text": ["P/E is price over earnings per share."]}, {"text": ["P/E is price over earnings per share."]}]))
    m = await signed_in(app, "twice875@example.com", plan="gold")
    (r1, e1), (r2, e2) = await asyncio.gather(ask(m, "What does a high P/E tell me?"), ask(m, "What does a high P/E tell me?"))
    assert r1.status_code == r2.status_code == 200 and e1[-1][0] == e2[-1][0] == "done"     # both answered
    assert sorted([e1[0][1]["used"], e2[0][1]["used"]]) == [1, 1]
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
