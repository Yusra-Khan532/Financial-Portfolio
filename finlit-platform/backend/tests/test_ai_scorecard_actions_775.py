"""Task #775 (plan D16, "Open: a scorecard row for actions and clarifications"): Console > FinLit AI shows what FinLit AI did from the chat in the
last 7 days: requests read as an action and questions asked back (Redis ask:served "action", "clarify"), and each proposal's outcome by kind
(ask_actions). Met when no action a member confirmed failed."""
import uuid

import pytest

from finlit.ask import scorecard as SC
from test_auth import app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401
from test_ask_answer_v2 import admin_with_mfa
from test_ask_memory import uid_of

pg = pytest.mark.integration


def test_no_action_and_no_asking_back_is_not_measured():
    r = SC.actions_row({}, 0, {})
    assert r["key"] == "actions" and r["status"] == "not_measured" and r["target"] == SC.TARGETS["actions"] and r["numbers"]["proposals"] == 0


def test_outcomes_by_kind_and_the_status():
    outcomes = {"watch_add": {"done": 5, "undone": 1, "cancelled": 2}, "alert_set": {"done": 3, "proposed": 1}, "screen_save": {"cancelled": 1}}
    r = SC.actions_row({"action": 14, "clarify": 3}, 7, outcomes)
    assert r["status"] == "met" and r["value"] == "8 of 9 confirmed actions carried out; 3 questions asked back"
    assert r["numbers"] == {"proposals": 13, "confirmed": 9, "done": 8, "failed": 0, "undone": 1, "cancelled": 3, "waiting": 1, "asked": 14, "clarify": 3}
    assert "Add to a watchlist: 5 done, 1 undone, 2 cancelled." in r["lines"] and "Set an alert: 3 done, 1 proposed." in r["lines"]
    assert "Still waiting for the member's press: 1." in r["lines"] and r["lines"][0].startswith("Requests read as an action: 14; questions asked back")
    failed = SC.actions_row({"action": 2}, 1, {"alert_set": {"done": 1, "failed": 1}})
    assert failed["status"] == "short" and failed["numbers"]["failed"] == 1
    waiting = SC.actions_row({"action": 1, "clarify": 1}, 1, {"watch_add": {"proposed": 1}})
    assert waiting["status"] == "partial" and waiting["value"] == "1 proposed, none confirmed yet; 1 question asked back"


@pg
async def test_the_scorecard_reads_the_actions_kept_in_the_window(app):  # noqa: F811
    m = await signed_in(app, "sc775-member@example.com", plan="gold")
    uid = await uid_of(m)
    a = await admin_with_mfa(app, "sc775-admin@example.com")

    async def numbers():
        body = (await a.get("/api/admin/ai-scorecard")).json()
        assert [x["key"] for x in body["rows"]] == list(SC.TARGETS) and "actions" in SC.TARGETS   # task #867 adds "recheck" after it
        return next(x for x in body["rows"] if x["key"] == "actions")["numbers"]
    before = await numbers()                       # the shared test database may hold other tests' rows: the change is what is checked
    rows = [("watch_add", "done", 1), ("watch_add", "failed", 2), ("alert_set", "proposed", 3), ("screen_save", "done", 40)]   # the last is 40 days old
    async with app.state.store.pool.acquire() as conn:
        for kind, status, days in rows:
            await conn.execute("INSERT INTO ask_actions (id, user_id, kind, status, created_at) VALUES ($1, $2, $3, $4, now() - make_interval(days => $5))",
                               uuid.uuid4().hex, uid, kind, status, days)
    try:
        after = await numbers()
        got = {k: after.get(k, 0) - before.get(k, 0) for k in ("proposals", "done", "failed", "waiting")}
        assert got == {"proposals": 3, "done": 1, "failed": 1, "waiting": 1}       # the 40-day-old row is outside the window
    finally:
        async with app.state.store.pool.acquire() as conn:
            await conn.execute("DELETE FROM ask_actions WHERE user_id = $1", uid)
