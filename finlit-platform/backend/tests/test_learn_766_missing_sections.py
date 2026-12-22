"""Task #766, point 7 (the team's comparison of 18 Dec 2026): the Banks Full report sent 15 of its 17 sections live while the same file and code
send 17 locally. A section whose current row was taken away (two docs writers at once) could never come back: its next version was "1" again,
that row already existed, and the insert did nothing. These tests fail if either returns."""
import asyncio

import pytest

from finlit.learn import api as learn_api
from finlit.learn import loader, pack
from test_auth import app  # noqa: F401  (fixture)
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration
BANKS = "A-I-financial-services--banks"


async def _current(conn, doc_id, view="full"):
    rows = await conn.fetch("SELECT section_key, count(*) AS n FROM doc_section WHERE doc_id = $1 AND view = $2 AND is_current "
                            "GROUP BY section_key", doc_id, view)
    return {r["section_key"]: r["n"] for r in rows}


@pg
async def test_a_section_without_a_current_row_comes_back_on_the_next_load(app):  # noqa: F811
    pool = app.state.store.pool
    await loader.sync(pool, force=True)
    want = [s["key"] for s in pack.doc(BANKS, "full")["sections"]]
    async with pool.acquire() as conn:
        # the state seen live: the section's rows are all there, none of them current
        await conn.execute("UPDATE doc_section SET is_current = false WHERE doc_id = $1 AND view = 'full' AND section_key IN ('drivers', 'faq')",
                           BANKS)
        assert set(await _current(conn, BANKS)) == set(want) - {"drivers", "faq"}
    await loader.sync(pool, force=True)
    async with pool.acquire() as conn:
        cur = await _current(conn, BANKS)
        assert set(cur) == set(want) and set(cur.values()) == {1}
        out = await learn_api.held_sections(conn)
    banks = next(d for d in out["deep"] if d["docId"] == BANKS)
    assert banks["sent"] == banks["fileSections"] == len(want) and not banks["missing"] and not banks["held"]


@pg
async def test_two_writers_at_once_leave_every_section_exactly_one_current_row(app):  # noqa: F811
    pool = app.state.store.pool
    await loader.sync(pool, force=True)
    async with pool.acquire() as conn:          # every section of the doc changes, so both writers write a new version of each
        await conn.execute("UPDATE doc_section SET body_html = body_html || ' ' WHERE doc_id = $1 AND view = 'full' AND is_current", BANKS)
    await asyncio.gather(loader.sync(pool, force=True), loader.sync(pool, force=True))
    async with pool.acquire() as conn:
        cur = await _current(conn, BANKS)
        dup = await conn.fetchval("SELECT count(*) FROM (SELECT doc_id, view, section_key FROM doc_section WHERE is_current "
                                  "GROUP BY 1, 2, 3 HAVING count(*) > 1) x")
    assert set(cur) == {s["key"] for s in pack.doc(BANKS, "full")["sections"]} and set(cur.values()) == {1}
    assert dup == 0


def test_the_next_version_is_past_every_version_the_section_has_had():
    src = open(loader.__file__, encoding="utf-8").read()
    assert "pg_advisory_xact_lock" in src and "max(version)" in src
    assert 'version = (row["version"] + 1) if row else 1' not in src
