"""Task #867 point 7 (the owner's member run of 20 Dec 2026): FinLit AI said it cannot search past chats, though Chat History can (task #781, D18).
FinLit AI now has get_my_past_chats: the same search (GET /api/ask/history?q=), only the member's own kept questions, each with when it was asked;
a phrase that matches nothing is tried word by word; the instructions say to use it and never to say past chats cannot be searched."""
import json

import pytest

from finlit.ask import coverage, service, tools as T
from test_auth import app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401


class ClientGw:
    """The tool's gateway, answered by the member's own signed-in client: the real route, the real search, the member's own rows."""
    def __init__(self, client):
        self.client, self.calls = client, []

    async def json(self, path, params=None, **_k):
        self.calls.append((path, dict(params or {})))
        r = await self.client.get(path, params=params)
        assert r.status_code == 200, r.text
        return r.json()


def test_the_tool_is_listed_with_the_members_own_tools_and_the_instructions_name_it():
    t = T.BY_NAME["get_my_past_chats"]
    names = [x.name for x in T.TOOLS]
    assert names.index("get_my_past_chats") == names.index("get_my_watchlists") + 1 and t.title == "My past chats"
    # WRITER W1b (24 Dec 2026): account data stays home. The outside writer no longer has the member's own tools (tools.definitions(account=False));
    # a past-chats question is answered on FinLit's own server (ask/owndata.py), and the instructions say so: never "cannot search past chats".
    assert "get_my_past_chats" not in service.SYSTEM and "past FinLit AI questions are never read here: FinLit answers questions about them on its own server" in service.SYSTEM
    assert "Chat History" in service.SYSTEM and "never guess them" in service.SYSTEM
    assert T.DOING["get_my_past_chats"] == "Searching your past chats"
    assert "get_my_past_chats" in next(f for f in coverage.FAMILIES if f.key == "member").tools


@pytest.mark.integration
async def test_past_chats_are_found_by_words_and_only_the_members_own(app):  # noqa: F811
    m = await signed_in(app, "past867@example.com", plan="gold")
    o = await signed_in(app, "past867b@example.com", plan="gold")
    uid = (await m.get("/api/auth/me")).json()["user"]["id"]
    oid = (await o.get("/api/auth/me")).json()["user"]["id"]
    async with app.state.store.pool.acquire() as conn:
        for u, q, subj, pts in [(uid, "How did HDFC Bank do in Q2?", "HDFCBANK", ["Net interest income rose 9%", "GNPA was 1.3%"]),
                                (uid, "What is CASA ratio?", "casa", ["CASA is current and savings deposits over all deposits"]),
                                (oid, "HDFC Bank margins", "HDFCBANK", ["NIM was 3.4%"])]:
            await conn.execute("INSERT INTO ai_question_memory (user_id, topic_key, subject_kind, subject_id, intent, question, points, plan) "
                               "VALUES ($1, $2, 'company', $3, 'overview', $4, $5::jsonb, 'gold')", u, f"company:{subj}:overview", subj, q, json.dumps(pts))
    gw = ClientGw(m)
    out = await T.BY_NAME["get_my_past_chats"].handler(gw, {"query": "GNPA"})
    assert [c["question"] for c in out.data["chats"]] == ["How did HDFC Bank do in Q2?"] and out.data["chats"][0]["keyLine"] == "GNPA was 1.3%"
    assert out.data["chats"][0]["askedAt"] and out.routes == ["/api/ask/history"] and "only their own" in out.source
    # a phrase that matches nothing as written is tried word by word (the longest words first); never another member's chat
    out = await T.BY_NAME["get_my_past_chats"].handler(gw, {"query": "HDFC margins"})
    assert [c["question"] for c in out.data["chats"]] == ["How did HDFC Bank do in Q2?"] and out.data["searched"] == ["HDFC margins", "margins", "HDFC"]
    # no words: the latest questions
    out = await T.BY_NAME["get_my_past_chats"].handler(gw, {})
    assert [c["question"] for c in out.data["chats"]] == ["What is CASA ratio?", "How did HDFC Bank do in Q2?"] and out.data["kept"] == 2
    # nothing found is said
    out = await T.BY_NAME["get_my_past_chats"].handler(gw, {"query": "cement"})
    assert out.data["chats"] == [] and any("Nothing in the member's kept questions matches 'cement'" in n for n in out.notes)
    for c in (m, o):
        await c.aclose()
