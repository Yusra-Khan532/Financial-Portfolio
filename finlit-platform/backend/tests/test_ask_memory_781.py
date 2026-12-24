"""Task #781 (FinLit AI plan D18): memory and history.

What must hold (the plan's words, docs/finlit-ai/PLAN.md "Never behind", Chat actions: "memory the member can see and edit; search over past chats"):
  1. The facts FinLit AI keeps about the member: kept only when the member says so ("remember ..."), shown, editable, deletable one by one or all,
     "forget ..." and "what do you remember about me?" in the chat; never a secret; at most 30; the member's own (another member gets 404).
  2. The facts reach the member's own written answers (in the note, after the cached prefix), and such an answer is never cached for anyone.
  3. Remembering switched off: no new fact, none used.
  4. Search over past chats: the question, the subject and the answer's key lines; the member's own rows only; % and _ are plain characters.
"""
import json

import pytest

from finlit.ask import facts


@pytest.mark.parametrize("q,op,fact", [
    ("remember that I invest for 15 years", "remember", "I invest for 15 years"),
    ("Please remember I avoid tobacco companies.", "remember", "I avoid tobacco companies"),
    ("note that my goal is my daughter's education in 2035", "remember", "my goal is my daughter's education in 2035"),
    ("can you keep in mind that I am a conservative investor", "remember", "I am a conservative investor"),
    ("forget that I avoid tobacco", "forget", "I avoid tobacco"),
    ("forget everything you know about me", "forget_all", None),
    ("What do you remember about me?", "list", None),
])
def test_a_memory_ask_is_read_in_the_members_own_words(q, op, fact):
    d = facts.detect(q)
    assert d and d["op"] == op and d.get("fact") == fact, (q, d)


@pytest.mark.parametrize("q", ["Do you remember TCS's Q2 results?", "Remember when Nifty fell 10%?", "What is the P/E of TCS?",
                               "Explain how memory chips affect Micron", "remembering is hard", ""])
def test_a_question_is_not_a_memory_ask(q):
    assert facts.detect(q) is None, q


def test_the_kind_is_read_from_the_words_and_the_note_never_asks_for_advice():
    assert facts.kind_of("I invest for 15 years") == "horizon" and facts.kind_of("I avoid tobacco companies") == "avoid"
    assert facts.kind_of("I am a conservative investor") == "risk" and facts.kind_of("saving for a house") == "goal"
    n = facts.note(["I invest for 15 years"])
    assert "- I invest for 15 years" in n and "never turn it into advice" in n


# ------------------------------------------------------------------------------------------------ the endpoints
from test_ask import FakeClient, ask, enable  # noqa: E402
from test_auth import anon, app, signed_in  # noqa: E402,F401
from test_integration import ingested, store  # noqa: E402,F401


def said(ev):
    return "".join(d.get("text", "") for e, d in ev if e == "text")


@pytest.mark.integration
async def test_facts_are_kept_shown_edited_and_deleted_only_by_their_member(app):  # noqa: F811
    client = FakeClient([])
    enable(app, client)
    m = await signed_in(app, "facts781@example.com", plan="gold")
    r, ev = await ask(m, "remember that I invest for 15 years")
    assert r.status_code == 200 and said(ev).startswith("Kept: \u201cI invest for 15 years\u201d (time horizon).")
    assert dict(ev)["done"]["counted"] is False and dict(ev)["done"]["pages"] == [{"to": "/account/ai", "label": "See and edit what FinLit AI keeps"}]
    assert client.calls == [] and (await m.get("/api/ask/quota")).json().get("used", 0) == 0
    got = (await m.get("/api/ask/facts")).json()
    assert [f["text"] for f in got["facts"]] == ["I invest for 15 years"] and got["facts"][0]["source"] == "chat" and got["max"] == 30
    fid = got["facts"][0]["id"]
    r = await m.post("/api/ask/facts", json={"text": "I avoid tobacco companies"})
    assert r.status_code == 201 and r.json()["kind"] == "avoid"
    assert (await m.patch(f"/api/ask/facts/{fid}", json={"text": "I invest for 20 years"})).json()["text"] == "I invest for 20 years"
    assert (await m.post("/api/ask/facts", json={"text": "my OTP is 482913"})).status_code == 422      # a secret is never kept
    other = await signed_in(app, "facts781b@example.com", plan="gold")
    assert (await other.get("/api/ask/facts")).json()["facts"] == []
    assert (await other.patch(f"/api/ask/facts/{fid}", json={"text": "x y"})).status_code == 404
    assert (await other.delete(f"/api/ask/facts/{fid}")).status_code == 404
    _, ev = await ask(m, "what do you remember about me?")
    assert "- I invest for 20 years (time horizon)" in said(ev) and "- I avoid tobacco companies (avoid)" in said(ev)
    _, ev = await ask(m, "forget that I avoid tobacco")
    assert said(ev) == "Deleted: \u201cI avoid tobacco companies\u201d."
    assert (await m.delete(f"/api/ask/facts/{fid}")).status_code == 200
    assert (await m.get("/api/ask/facts")).json()["facts"] == []
    for c in (m, other):
        await c.aclose()


@pytest.mark.integration
async def test_the_facts_never_go_to_the_writer_and_such_an_answer_is_never_cached(app):  # noqa: F811
    client = FakeClient([{"text": ["Over 15 years, TCS's revenue grew 12% a year."]}, {"text": ["Second answer."]}, {"text": ["Other member."]}])
    enable(app, client)
    m = await signed_in(app, "facts781c@example.com", plan="gold")
    assert (await m.post("/api/ask/facts", json={"text": "I invest for 15 years"})).status_code == 201
    await ask(m, "What is a P/E ratio of a bank?")
    # WRITER W1b (24 Dec 2026): account data stays home. The facts went in the note with the question (task #781); they never reach the outside
    # writer now, anywhere in the request. They are still kept, shown and editable (above), and such an answer is still never cached (below).
    assert "15 years" not in json.dumps(client.calls[0], default=str) and "asked FinLit AI to remember" not in json.dumps(client.calls[0], default=str)
    await ask(m, "What is a P/E ratio of a bank?")
    assert len(client.calls) == 2                                                   # not served from the cache
    other = await signed_in(app, "facts781d@example.com", plan="gold")
    _, ev = await ask(other, "What is a P/E ratio of a bank?")
    assert len(client.calls) == 3 and "I invest for 15 years" not in json.dumps(client.calls[2]["messages"])
    # remembering switched off: the fact is not used, and no new one is kept
    async with app.state.store.pool.acquire() as conn:
        uid = (await m.get("/api/auth/me")).json()["user"]["id"]
        await conn.execute("INSERT INTO user_state (user_id, prefs) VALUES ($1, '{\"aiMemory\": false}'::jsonb) ON CONFLICT (user_id) DO UPDATE SET prefs = EXCLUDED.prefs", uid)
    _, ev = await ask(m, "remember that I like dividends")
    assert "switched off" in said(ev) and len((await m.get("/api/ask/facts")).json()["facts"]) == 1
    assert await facts.for_answer(app.state.store.pool, uid) == []
    for c in (m, other):
        await c.aclose()


@pytest.mark.integration
async def test_search_finds_past_chats_by_question_subject_and_key_lines_and_only_the_members_own(app):  # noqa: F811
    m = await signed_in(app, "search781@example.com", plan="gold")
    o = await signed_in(app, "search781b@example.com", plan="gold")
    uid = (await m.get("/api/auth/me")).json()["user"]["id"]
    oid = (await o.get("/api/auth/me")).json()["user"]["id"]
    async with app.state.store.pool.acquire() as conn:
        for u, q, subj, pts in [(uid, "How did TCS do in Q2?", "TCS", ["Revenue rose 3% to ₹65,799 Cr", "Attrition fell to 13.3%"]),
                                (uid, "What is ROCE?", "roce", ["ROCE is profit over capital employed"]),
                                (uid, "Is 100% payout normal?", "payout", ["A 100% payout means all profit is paid out"]),
                                (oid, "TCS attrition trend", "TCS", ["Attrition fell"])]:
            await conn.execute("INSERT INTO ai_question_memory (user_id, topic_key, subject_kind, subject_id, intent, question, points, plan) "
                               "VALUES ($1, $2, 'company', $3, 'overview', $4, $5::jsonb, 'gold')", u, f"company:{subj}:overview", subj, q, json.dumps(pts))
    r = (await m.get("/api/ask/history?q=attrition")).json()
    assert [i["question"] for i in r["items"]] == ["How did TCS do in Q2?"] and r["matched"] == 1 and r["items"][0]["match"] == "Attrition fell to 13.3%"
    assert [i["question"] for i in (await m.get("/api/ask/history?q=tcs")).json()["items"]] == ["How did TCS do in Q2?"]
    assert [i["question"] for i in (await m.get("/api/ask/history?q=100%25")).json()["items"]] == ["Is 100% payout normal?"]
    assert (await m.get("/api/ask/history?q=_")).json()["items"] == []                 # _ is a plain character, not a wildcard
    assert (await m.get("/api/ask/history")).json()["count"] == 3 and "matched" not in (await m.get("/api/ask/history")).json()
    for c in (m, o):
        await c.aclose()
