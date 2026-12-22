"""Task #845 (FinLit AI plan C4): "Since you last read" on every document, and "tell me when" for a topic, company or document.

These tests prove: a member's second read names exactly the sections rewritten or added since and the What changed lines published since (a live
section's nightly stamp is not a rewrite); the nightly job tells each member once, in one bell item, of new lines in the docs they follow, lines
that name a company or a topic they watch, and sections rewritten in a followed doc; nothing old is told on the first run, and nothing twice."""
from __future__ import annotations

import json

import pytest

from finlit.learn import tellme
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration


def test_names_and_topics_are_matched_as_words():
    assert tellme.short_name("Tata Motors Limited") == "Tata Motors" and tellme.short_name("Kamat Hotels (India) Ltd.") == "Kamat Hotels"
    assert tellme.mentions_company("<p>Tata Motors reported a record quarter</p>", "TATAMOTORS", "Tata Motors Limited")
    assert tellme.mentions_company("TATAMOTORS rose", "TATAMOTORS", "x") and not tellme.mentions_company("Tatas Motorsport", "TATAMOTORS", "Tata Motors Ltd")
    assert tellme.topic_words("  GST collections, India  ") == ["gst", "collections", "india"]
    assert tellme.mentions_topic("gross GST collection rose 27%", ["gst", "collections"])          # a plural or singular both match
    assert not tellme.mentions_topic("GST rates changed", ["gst", "collections"])


async def _users(conn, n):
    ids = []
    for i in range(n):
        await conn.execute("DELETE FROM users WHERE email = $1", f"tell845-{i}@example.com")
        ids.append(await conn.fetchval("INSERT INTO users (email, name, password_hash, plan) VALUES ($1, 'x', 'x', 'free') RETURNING id",
                                       f"tell845-{i}@example.com"))
    return ids


async def _doc(conn):
    """A doc with three current sections, written for this test."""
    did = await conn.fetchval("SELECT doc_id FROM doc WHERE doc_id = 'B11'") or await conn.fetchval("SELECT doc_id FROM doc ORDER BY doc_id LIMIT 1")
    assert did, "the Learn docs are loaded in the test database"
    return did


@pg
async def test_since_you_last_read_names_the_rewritten_and_added_sections(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        (m,) = await _users(conn, 1)
        did = await _doc(conn)
        cur = await tellme.versions(conn, did, "quick")
        assert len(cur) >= 3
        keys = list(cur)
        assert await tellme.since(conn, m, did, "quick", {}) is None                                # never read: nothing to say
        old = dict(cur)
        old[keys[0]] = cur[keys[0]] - 1 if cur[keys[0]] > 1 else 0                                  # read before its last rewrite
        old.pop(keys[1])                                                                           # a section added since
        await conn.execute("INSERT INTO doc_read (member_id, doc_id, view, versions, read_at) VALUES ($1, $2, 'quick', $3::jsonb, now() - interval '2 days')",
                           m, did, json.dumps(old))
        await conn.execute("DELETE FROM doc_change WHERE line_key LIKE 'tell845-%'")
        await conn.execute("INSERT INTO doc_change (doc_id, happened_on, text_html, kind, source, line_key, published_at) VALUES "
                           "($1, current_date, '<p>A new line</p>', 'note', '{}'::jsonb, 'tell845-a', now() - interval '1 day')", did)
        got = await tellme.since(conn, m, did, "quick", {k: k.upper() for k in keys})
        assert [x["key"] for x in got["rewritten"]] == [keys[0]] and got["rewritten"][0]["title"] == keys[0].upper()
        assert [x["key"] for x in got["added"]] == [keys[1]] and got["changes"] >= 1
        await tellme.record_read(conn, m, did, "quick")
        again = await tellme.since(conn, m, did, "quick", {})
        assert again["rewritten"] == [] and again["added"] == [] and again["changes"] == 0           # read now: nothing since
        await conn.execute("DELETE FROM doc_change WHERE line_key LIKE 'tell845-%'")
        await conn.execute("DELETE FROM users WHERE email LIKE 'tell845-%'")


@pg
async def test_tell_me_when_tells_each_member_once(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        follower, watcher, nobody = await _users(conn, 3)
        did = await _doc(conn)
        await conn.execute("DELETE FROM doc_change WHERE line_key LIKE 'tell845-%'")
        await conn.execute("DELETE FROM learn_tell_state")
        await conn.execute("INSERT INTO companies (symbol, name) VALUES ('TELLCO', 'Tellco Industries Limited') ON CONFLICT (symbol) DO NOTHING")
        await conn.execute("INSERT INTO doc_follow (member_id, doc_id, source) VALUES ($1, $2, 'manual')", follower, did)
        w, why = await tellme.add_watch(conn, watcher, "company", "tellco")
        assert why is None and w["label"] == "Tellco Industries"
        t, _ = await tellme.add_watch(conn, watcher, "topic", "Monsoon rainfall")
        assert t["value"] == "monsoon rainfall"
        assert (await tellme.add_watch(conn, watcher, "company", "NOSUCH"))[1] == "No listed company with that symbol."
        assert (await tellme.add_watch(conn, watcher, "topic", "!!"))[1].startswith("Type a topic")
    first = await tellme.run(store.pool)
    assert first["first"] is True and first["told"] == 0                                           # takes its bearings: nothing old is told
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM notifications WHERE user_id = ANY($1::uuid[])", [follower, watcher, nobody])
        lines = [("<p>Tellco Industries won an order</p>", "b"), ("<p>The monsoon brought 8% more rainfall than usual</p>", "c"),
                 ("<p>Held line about Tellco Industries</p>", "d")]
        for i, (txt, k) in enumerate(lines):
            await conn.execute("INSERT INTO doc_change (doc_id, happened_on, text_html, kind, source, held, line_key, published_at) "
                               "VALUES ($1, current_date, $2, 'note', '{}'::jsonb, $3, $4, CASE WHEN $3 THEN NULL ELSE now() END)",
                               did, txt, k == "d", f"tell845-{k}")
        # a rewritten section in the followed doc
        sec = await conn.fetchrow("SELECT * FROM doc_section WHERE doc_id = $1 AND is_current ORDER BY section_key LIMIT 1", did)
        await conn.execute("UPDATE doc_section SET is_current = false WHERE doc_id = $1 AND view = $2 AND section_key = $3 AND is_current",
                           did, sec["view"], sec["section_key"])
        await conn.execute("INSERT INTO doc_section (doc_id, view, section_key, version, section_no, title, layer, access, answer_line, body_html, blocks, "
                           "live_block_ids, lenses, as_of, sources, is_current) SELECT doc_id, view, section_key, version + 1, section_no, title, layer, access, "
                           "answer_line, body_html || '<p>Rewritten.</p>', blocks, live_block_ids, lenses, now(), sources, true FROM doc_section "
                           "WHERE doc_id = $1 AND view = $2 AND section_key = $3 AND version = $4", did, sec["view"], sec["section_key"], sec["version"])
    out = await tellme.run(store.pool)
    assert out["lines"] == 2 and out["rewrittenDocs"] >= 1                                          # the held line is never read
    async with store.pool.acquire() as conn:
        bells = {r["user_id"]: r for r in await conn.fetch("SELECT user_id, kind, title, body, link FROM notifications WHERE user_id = ANY($1::uuid[])",
                                                         [follower, watcher, nobody])}
    assert set(bells) == {follower, watcher}
    assert bells[follower]["title"] == "Learn: 3 updates on what you follow" and "(sections rewritten): 1" in bells[follower]["body"]
    assert bells[watcher]["title"] == "Learn: 2 updates on what you follow"
    assert "Tellco Industries: 1" in bells[watcher]["body"] and "Monsoon rainfall (topic): 1" in bells[watcher]["body"]
    assert bells[watcher]["kind"] == "learn" and bells[watcher]["link"].startswith("/learn")
    again = await tellme.run(store.pool)
    assert again["lines"] == 0 and again["told"] == 0                                               # told once
    async with store.pool.acquire() as conn:
        # put the section back as it was
        await conn.execute("DELETE FROM doc_section WHERE doc_id = $1 AND view = $2 AND section_key = $3 AND version = $4",
                           did, sec["view"], sec["section_key"], sec["version"] + 1)
        await conn.execute("UPDATE doc_section SET is_current = true WHERE doc_id = $1 AND view = $2 AND section_key = $3 AND version = $4",
                           did, sec["view"], sec["section_key"], sec["version"])
        await conn.execute("DELETE FROM doc_change WHERE line_key LIKE 'tell845-%'")
        await conn.execute("DELETE FROM learn_tell_state")
        await conn.execute("DELETE FROM users WHERE email LIKE 'tell845-%'")
        await conn.execute("DELETE FROM companies WHERE symbol = 'TELLCO'")


# ------------------------------------------------------------------------------------------------ the routes (the app, as a member)
from test_auth import ORIGIN, app, new_client, signed_in  # noqa: E402,F401
from test_learn_640 import _seed  # noqa: E402


@pg
async def test_the_doc_says_what_changed_since_the_last_read_and_the_watches_route(app):  # noqa: F811
    await _seed(app.state.store)
    c = await signed_in(app, "since845@example.com", plan="gold")
    try:
        path = "/learn/economy/bank-credit-and-deposits"
        first = (await c.get("/api/learn/doc", params={"path": path})).json()
        assert first["since"] is None                                                             # a first read
        async with app.state.store.pool.acquire() as conn:
            uid = await conn.fetchval("SELECT id FROM users WHERE lower(email) = 'since845@example.com'")
            row = await conn.fetchrow("SELECT versions FROM doc_read WHERE member_id = $1 AND doc_id = 'B15' AND view = 'quick'", uid)
            vs = json.loads(row["versions"]) if isinstance(row["versions"], str) else row["versions"]
            key = next(iter(vs))
            vs[key] = 0                                                                            # as if read before that section's text
            await conn.execute("UPDATE doc_read SET versions = $2::jsonb WHERE member_id = $1 AND doc_id = 'B15'", uid, json.dumps(vs))
        again = (await c.get("/api/learn/doc", params={"path": path})).json()
        assert [x["key"] for x in again["since"]["rewritten"]] == [key] and again["since"]["rewritten"][0]["title"]
        third = (await c.get("/api/learn/doc", params={"path": path})).json()
        assert third["since"]["rewritten"] == []                                                 # the read was recorded
        assert (await c.put("/api/learn/watch", json={"kind": "company", "value": "hdfcbank"})).json()["watch"]["label"] == "HDFC Bank"
        assert (await c.put("/api/learn/watch", json={"kind": "topic", "value": "credit growth"})).status_code == 200
        bad = await c.put("/api/learn/watch", json={"kind": "company", "value": "NOSUCH"})
        assert bad.status_code == 400
        mine = (await c.get("/api/learn/watch")).json()
        assert [w["label"] for w in mine["watches"]] == ["HDFC Bank", "credit growth"] and mine["max"] == 30
        assert (await c.delete(f"/api/learn/watch/{mine['watches'][0]['id']}")).json() == {"removed": True}
        assert [w["label"] for w in (await c.get("/api/learn/watch")).json()["watches"]] == ["credit growth"]
    finally:
        await c.aclose()
    async with new_client(app) as anon:
        assert (await anon.get("/api/learn/watch")).status_code == 401
        assert (await anon.put("/api/learn/watch", json={"kind": "topic", "value": "x y"}, headers=ORIGIN)).status_code in (401, 403)
