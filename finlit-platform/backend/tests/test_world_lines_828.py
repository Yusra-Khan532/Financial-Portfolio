"""FinLit AI plan A7 part 1 (task #828): the Global Desk's kept stories as What changed lines in the industry documents, only while the desk is open."""
import hashlib
from datetime import datetime, timedelta, timezone

import pytest

from finlit import world_lines as WL
from finlit.filingday import line_issues
from test_integration import store  # noqa: F401  (fixture)

NOW = datetime(2026, 12, 18, 10, tzinfo=timezone.utc)


def cand(doc, story, score=0.8, strength="moderate", when=NOW, title="Brent crude rises after OPEC+ extends output cuts"):
    return {"doc_id": doc, "story": story, "score": score, "strength": strength, "last_seen": when, "title": title, "url": "https://www.reuters.com/x",
            "outlet": "Reuters", "tends": "Tends to raise the cost of crude for refiners", "channel": "Input cost", "driver": "crude"}


def test_one_line_per_document_and_story_and_three_a_day():
    rows = [cand("D1", 1, 0.7, "weak"), cand("D1", 1, 0.9, "strong"), *[cand("D1", n, 0.6 + n / 100) for n in range(2, 7)], cand("D2", 1)]
    keep = WL.pick(rows)
    assert ("D1", 1) in keep and keep[("D1", 1)]["strength"] == "strong"            # the strongest rule of the story
    assert sum(1 for d, _ in keep if d == "D1") == 3 and ("D2", 1) in keep           # at most three a document a day


def test_the_line_is_dated_sourced_escaped_and_passes_the_learn_checks():
    html = WL.line_html(cand("D1", 1, title="Oil <b>jumps</b> 5%"))
    assert html.startswith("World: Oil &lt;b&gt;jumps&lt;/b&gt; 5% (") and "18 Dec 2026" in html and 'href="https://www.reuters.com/x"' in html
    assert "Through Input cost: tends to raise the cost of crude for refiners." in html
    assert not line_issues(WL.line_html(cand("D1", 1)))
    assert WL.calls("Analysts say buy oil marketing stocks now") and WL.calls("Brokerage sets target price for refiners")   # held
    assert not WL.calls("Brent crude rises after OPEC+ extends output cuts") and not WL.calls("Reliance announces share buyback")


async def _story(conn, title, gated=True, top=False, card=None):
    h = hashlib.sha256(title.encode()).hexdigest()
    sid = await conn.fetchval("INSERT INTO news_stories (title, first_seen, last_seen) VALUES ($1, now() - interval '2 hours', now()) RETURNING id", title)
    iid = await conn.fetchval("INSERT INTO news_items (source_id, dedup_hash, dedup_key, url, title, title_simhash, published_at, kind, story_id) "
                              "VALUES ('pib-rss', $1, $1, 'https://pib.gov.in/x', $2, 0, now(), 'official', $3) RETURNING id", h, title, sid)
    await conn.execute("UPDATE news_stories SET lead_item = $2 WHERE id = $1", sid, iid)
    await conn.execute("INSERT INTO story_events (story_id, story_version, engine_version, method, event_type, gated, top_tier) "
                       "VALUES ($1, 1, 't', 'rules', 'supply-shock', $2, $3)", sid, gated, top)
    await conn.execute("INSERT INTO story_drivers (story_id, driver, method, score, rule_version, story_version) VALUES ($1, 't828', 'keyword', 0.9, 't', 1)", sid)
    return sid


@pytest.mark.integration
async def test_lines_are_written_only_while_the_desk_is_open_and_held_after_it_closes(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        if not await conn.fetchval("SELECT EXISTS (SELECT 1 FROM world_sources WHERE id = 'pib-rss')"):
            pytest.skip("the world sources are not registered in this test database")
        doc = await conn.fetchrow("SELECT doc_id, code, level FROM doc WHERE level = 'industry' AND family = 'A' AND status = 'live' LIMIT 1")
        if not doc:
            pytest.skip("no live industry document in this test database")
        flag = await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = 'world_desk'")
        await conn.execute("INSERT INTO world_channels (code, name, mechanism, line) VALUES ('t828', 'Input cost', 'input_cost', 'x') ON CONFLICT DO NOTHING")
        await conn.execute("INSERT INTO driver_sector_rules (driver, channel, level, nse_code, effect, tends, why) VALUES "
                           "('t828', 't828', 'industry', $1, 'headwind', 'Tends to raise input costs', 'test') ON CONFLICT DO NOTHING", doc["code"])
        kept = await _story(conn, "Crude oil rises after supply cut [t828]")
        dropped = await _story(conn, "Crude oil chatter [t828]", gated=False)
        review = await _story(conn, "Crude oil shock [t828]", top=True)
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ('world_desk', false) ON CONFLICT (name) DO UPDATE SET enabled = false")
    try:
        closed = await WL.run(store)
        assert closed["status"] == "desk_closed"
        async with store.pool.acquire() as conn:
            assert await conn.fetchval("SELECT count(*) FROM doc_change WHERE kind = 'world' AND line_key = $1", f"world:{kept}") == 0
            await conn.execute("UPDATE feature_flags SET enabled = true WHERE name = 'world_desk'")
        assert await WL.has_work(store)
        out = await WL.run(store)
        assert out["status"] == "ok"
        async with store.pool.acquire() as conn:
            rows = {r["line_key"]: r for r in await conn.fetch("SELECT * FROM doc_change WHERE kind = 'world' AND doc_id = $1", doc["doc_id"])}
            assert f"world:{kept}" in rows and not rows[f"world:{kept}"]["held"] and "Crude oil rises" in rows[f"world:{kept}"]["text_html"]
            assert f"world:{dropped}" not in rows and f"world:{review}" not in rows      # not kept by the gate; top tier without a published card
            await conn.execute("UPDATE feature_flags SET enabled = false WHERE name = 'world_desk'")
        await WL.run(store)
        async with store.pool.acquire() as conn:
            assert await conn.fetchval("SELECT held FROM doc_change WHERE line_key = $1", f"world:{kept}")     # held once the desk closes
    finally:
        async with store.pool.acquire() as conn:      # the test database only
            await conn.execute("DELETE FROM doc_change WHERE kind = 'world' AND line_key = ANY($1::text[])", [f"world:{s}" for s in (kept, dropped, review)])
            await conn.execute("DELETE FROM news_items WHERE title LIKE '%[t828]%'")
            await conn.execute("DELETE FROM news_stories WHERE title LIKE '%[t828]%'")
            await conn.execute("DELETE FROM driver_sector_rules WHERE driver = 't828'")
            await conn.execute("DELETE FROM world_channels WHERE code = 't828'")
            await conn.execute("UPDATE feature_flags SET enabled = $1 WHERE name = 'world_desk'", bool(flag))
