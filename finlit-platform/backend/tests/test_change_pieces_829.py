"""FinLit AI plan A7 part 2 (task #829): the "What changed" lines (pack, filing-day, world) in FinLit AI's search, one piece per line."""
from datetime import date, datetime, timezone

import pytest

from finlit.learn import change_pieces as CP, loader, search
from test_integration import store  # noqa: F401  (fixture)
from test_learn_640 import _seed

pg = pytest.mark.integration
AS_OF = datetime(2026, 12, 18, tzinfo=timezone.utc)


def test_one_piece_per_line_with_its_date_company_and_the_chunks_access():
    lines = [{"change_id": 7, "happened_on": date(2026, 12, 17), "source": '{"symbol": "TCS"}',
              "text_html": '<a href="/stocks/TCS">TCS</a>: Q3 FY27 results filed; revenue ₹67,000 crore.'},
             {"change_id": 8, "happened_on": date(2026, 12, 16), "source": {}, "text_html": "<p></p>"}]
    rows = CP.piece_rows("A-I-x", "IT - Software", "What changed", "free", 3, lines, AS_OF)
    assert len(rows) == 1                                     # an empty line makes no piece
    r = rows[0]
    assert r[0] == "A-I-x#changed~c7" and r[1] == "A-I-x#changed" and r[4] == "changed" and r[5] == CP.PIECE_BASE
    assert r[6] == "What changed, 17 Dec 2026" and r[7] == "free" and r[8] == AS_OF and r[11] == ["TCS"] and r[13] == 3
    assert r[9] == "TCS : Q3 FY27 results filed; revenue ₹67,000 crore." or r[9].startswith("TCS")


@pg
async def test_the_lines_reach_the_search_and_leave_it_when_held(store):  # noqa: F811
    await _seed(store)
    async with store.pool.acquire() as conn:
        doc = await conn.fetchval("SELECT c.doc_id FROM ai_chunk c JOIN doc d USING (doc_id) WHERE c.view = 'quick' AND c.section_key = 'changed' "
                                  "AND c.access = 'free' AND d.status = 'live' AND d.level = 'industry' LIMIT 1")
        if not doc:
            pytest.skip("no live industry document with a What changed section")
        cid = await conn.fetchval(
            "INSERT INTO doc_change (doc_id, happened_on, text_html, kind, importance, source, held, line_key, published_at) VALUES "
            "($1, current_date, 'World: Zanzibar clove exports halted by a port strike (Reuters).', 'world', 2, '{}'::jsonb, false, 'world:t829', now()) "
            "RETURNING change_id", doc)
    try:
        async with store.pool.acquire() as conn:
            got = await CP.sync(conn, [doc])
            assert got["docs"] == 1 and got["pieces"] >= 1
            hits = await search.search(conn, "Zanzibar clove port strike", "free", limit=6)
            assert any(h["doc_id"] == doc and "#changed~c" in h["piece"] and "Zanzibar" in h["text"] for h in hits)
            # the nightly rewrite of the documents keeps them, and counts them
            pieces = await conn.fetchval("SELECT count(*) FROM ai_piece")
        again = await loader.sync(store.pool, force=True)
        async with store.pool.acquire() as conn:
            assert await conn.fetchval("SELECT count(*) FROM ai_piece") == again["pieces"] == pieces
            assert await conn.fetchval("SELECT count(*) FROM ai_piece WHERE piece_id = $1", f"{doc}#changed~c{cid}") == 1
            await conn.execute("UPDATE doc_change SET held = true WHERE change_id = $1", cid)
            await CP.sync(conn, [doc])
            assert await conn.fetchval("SELECT count(*) FROM ai_piece WHERE piece_id = $1", f"{doc}#changed~c{cid}") == 0
    finally:
        async with store.pool.acquire() as conn:      # the test database only
            await conn.execute("DELETE FROM doc_change WHERE change_id = $1", cid)
            await conn.execute("DELETE FROM ai_piece WHERE piece_id = $1", f"{doc}#changed~c{cid}")
