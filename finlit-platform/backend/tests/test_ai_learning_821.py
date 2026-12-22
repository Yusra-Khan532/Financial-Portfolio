"""Task #821 (FinLit AI plan D9): the learning loop. "Every thumbs-down and every unanswered question goes into the test sets and decides the next
documents." These tests prove: each down vote is labelled by the team's question bank and counted once under its bank id, never with the member's
words; a vote with the reason "no answer" counts as unanswered; the Answer check gets the set "members" (the nearest bank questions in the bank's
own words, the most missed first); the summary gives the next documents and the questions no document answers.
"""
from __future__ import annotations

import json

import pytest

from finlit.ask import check, learning, qbank
from test_integration import store  # noqa: F401

pg = pytest.mark.integration


def test_a_question_gets_the_bank_label_never_its_words():
    lab = learning.label_of("why did my sbi card stock fall so much today")
    assert set(lab) == {"bank_id", "bucket", "intent"}
    assert lab["bank_id"] in {q["id"] for q in qbank.bank()["questions"]}
    assert learning.label_of("  ") is None and learning.label_of("ok") is None


def test_the_members_set_is_the_bank_questions_in_the_bank_s_own_words():
    ids = ["COM-42", "NEW-03", "NOT-A-BANK-ID"]
    got = learning.rows(ids)
    assert [r["id"] for r in got] == ["COM-42-v01", "NEW-03-v01"]
    assert got[0]["question"].strip() and got[0]["bucket"] == "COM" and got[1]["bucket"] == "NEW"
    assert learning.rows(ids, 1) == got[:1]
    assert check.StartIn(style="v2", qset="members").qset == "members"


@pg
async def test_each_down_vote_is_counted_once_by_bank_id_and_the_test_set_follows(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("TRUNCATE ai_learning_gap, ai_learning_mark")
        await conn.execute("DELETE FROM ai_feedback")
        votes = [("ask", -1, "What is the GDP growth outlook for India next year?", None),
                 ("ask", -1, "Why did the Nifty fall today?", "no_answer"),
                 ("ask", -1, "Why did the Nifty fall so much today?", "no_answer"),
                 ("ask", 1, "What is ROE?", None),                                       # an up vote: not a gap
                 ("prism_summary", -1, None, "wrong_data"),                               # not a FinLit AI answer
                 ("ask", -1, "", None)]                                                    # no question: skipped
        for i, (surface, rating, q, reason) in enumerate(votes):
            await conn.execute("INSERT INTO ai_feedback (surface, ref, rating, question, reason) VALUES ($1, $2, $3, $4, $5)",
                               surface, f"ref-{i}", rating, q, reason)
    out = await learning.run(store.pool)
    assert out == {"status": "ok", "read": 4, "counted": 3, "skipped": 1, "more": False}
    again = await learning.run(store.pool)
    assert again["read"] == 0 and again["counted"] == 0                                    # counted once
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM ai_learning_gap")
        summary = await learning.summary(conn)
    assert sum(r["count"] for r in rows) == 3
    assert {r["source"] for r in rows} == {"thumbs_down", "no_answer"}
    flat = json.dumps([dict(r) for r in rows], default=str) + json.dumps(summary, default=str)
    for q in ("GDP growth outlook for India", "Why did the Nifty fall"):
        assert q not in flat                                                             # never the member's words
    assert summary["total"] == 3 and summary["questions"][0]["missed"] >= 1 and summary["questions"][0]["bankQuestion"]
    nifty = learning.label_of("Why did the Nifty fall today?")["bank_id"]
    q = next(x for x in summary["questions"] if x["bankId"] == nifty)
    assert q["unanswered"] == 2 and q["reasons"] == ["no_answer"]
    # the Answer check's set "members": the most missed first
    ids = await learning.member_ids(store.pool)
    assert ids[0] == nifty
    rows_m = await check.member_rows(store.pool)
    assert rows_m[0]["id"] == f"{nifty}-v01" and len(rows_m) == len(set(ids))
    assert await check.member_rows(store.pool, only=[f"{nifty}-v01"]) == rows_m[:1]
    # B7's unanswered questions come in through the same door
    assert await learning.note_unanswered(store.pool, "Why did the Nifty fall today?") is True
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT sum(count) FROM ai_learning_gap WHERE source = 'unanswered'") == 1
