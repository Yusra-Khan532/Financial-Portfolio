"""OWN-AI (the coordinator, 24 Dec 2026, after WRITER's #2628): a question about the member's own past FinLit AI questions ("what did I ask
about Dixon last week?") is answered with no model from their Chat History (tools.get_my_past_chats, GET /api/ask/history, read as the
member), each with the day it was asked; an honest line when nothing matches, when memory is off, or when the member is not signed in.
Never another member's: the route is scoped to the signed-in member (its own test, test_ask_memory_781), and the ladder reads it as the
member. Made-up questions."""
import datetime as dt
import json

import pytest

from finlit.ask import ladder

TODAY = dt.date(2026, 12, 24)
CHATS = [{"askedAt": "2026-12-22T10:15:00+05:30", "question": "Why has Dixon's margin fallen?", "subject": "DIXON",
          "keyLine": "Operating margin 3.8% in Jul-Sep 2026"},
         {"askedAt": "2026-12-23T18:00:00+05:30", "question": "Tell me about Dixon Technologies.", "subject": "DIXON"},
         {"askedAt": "2026-11-02T09:00:00+05:30", "question": "Dixon's order book?", "subject": "DIXON"}]


@pytest.mark.parametrize("q, query, days", [
    ("What did I ask about Dixon last week?", "Dixon", 7), ("What did I ask yesterday?", "", 1), ("Show my past questions", "", None),
    ("Have I asked about the repo rate before?", "repo rate", None), ("Which questions have I asked about HDFC Bank this month?", "HDFC Bank", 31)])
def test_a_past_chats_question_is_read_with_its_words_and_window(q, query, days):
    got = ladder.chats_ask(q)
    assert got is not None and got["query"] == query and got["days"] == days


@pytest.mark.parametrize("q", ["What did Dixon report last week?", "Ask me about Dixon", "What is my portfolio worth?", "What should I ask about Dixon?"])
def test_other_questions_are_not_past_chats(q):
    assert ladder.chats_ask(q) is None


def test_the_matches_come_newest_first_inside_the_window_with_their_days():
    ask = ladder.chats_ask("What did I ask about Dixon last week?")
    data = {"chats": sorted(CHATS, key=lambda r: r["askedAt"], reverse=True), "kept": 3}
    got = ladder.chat_lines(ask, data, today=TODAY)
    assert got[0] == "- Your past FinLit AI questions about Dixon in the last week, newest first, from your own Chat History (only yours):"
    assert got[1] == '- 23 Dec 2026: "Tell me about Dixon Technologies."'
    assert got[2] == '- 22 Dec 2026: "Why has Dixon\'s margin fallen?" (the answer said: Operating margin 3.8% in Jul-Sep 2026)'
    assert len(got) == 3                                                  # 2 Nov is outside the week


def test_nothing_matching_memory_off_and_not_signed_in_are_each_said():
    ask = ladder.chats_ask("Have I asked about the repo rate before?")
    assert ladder.chat_lines(ask, {"chats": [], "kept": 12}, today=TODAY) == [
        "- None of your kept FinLit AI questions about repo rate was found in your Chat History; nothing is guessed."]
    off = ladder.chat_lines(ask, {"chats": [], "kept": 0, "remember": False}, today=TODAY)
    assert "FinLit AI memory is off for your account" in off[0] and "finlitventures.com/account/ai" in off[0]
    assert ladder.chat_lines(ladder.chats_ask("Show my past questions"), {"chats": [], "kept": 0}, today=TODAY) == [
        "- You have no FinLit AI questions kept in your Chat History; nothing is guessed."]
    assert "only when you are signed in" in ladder.chat_lines(ask, None, "401 Sign in to use this", today=TODAY)[0]
    assert "could not read your Chat History" in ladder.chat_lines(ask, None, "timeout", today=TODAY)[0]


class GW:
    """The member's own gateway: /api/ask/history answers with this member's kept questions only (the route's own scoping)."""
    def __init__(self, items, remember=True):
        self.items, self.remember, self.calls = items, remember, []

    async def json(self, path, params=None, **k):
        self.calls.append((path, dict(params or {})))
        if path == "/api/ask/history":
            q = str((params or {}).get("q") or "").lower()
            items = [{"id": i, "askedAt": x["askedAt"], "question": x["question"], "subjectId": x["subject"], **({"match": x["keyLine"]} if x.get("keyLine") else {})}
                     for i, x in enumerate(self.items) if not q or q in x["question"].lower()]
            return {"items": items, "count": len(self.items), "remember": self.remember, "retentionDays": 180}
        if path == "/api/learn/pieces":
            raise AssertionError("the open search is not read for a question about the member's own chats")
        return {}


async def test_no_model_answers_from_the_member_s_own_history_with_dates():
    gw = GW(CHATS)
    got = await ladder.no_model(gw, "What did I ask about Dixon?", intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data", got["text"][:400]
    assert "Your past FinLit AI questions about Dixon" in got["text"] and "23 Dec 2026" in got["text"] and "2 Nov 2026" in got["text"]
    assert ("/api/ask/history", {"q": "Dixon", "limit": 20}) in gw.calls


async def test_no_model_with_nothing_kept_gives_the_honest_line_not_a_guess():
    got = await ladder.no_model(GW([], remember=False), "What did I ask about Dixon?", intro=ladder.DATA_INTRO_NO_MODEL)
    assert "None of your kept FinLit AI questions about Dixon was found" in got["text"] and "memory is off" in got["text"]
