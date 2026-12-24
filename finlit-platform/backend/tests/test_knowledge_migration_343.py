"""Migration 343 (docs/finlit-ai/KNOWLEDGE-CENTRE.md): the Knowledge Centre's family K and level 'knowledge' pass the doc table's two CHECKs, every earlier
family and level still does, a value outside the lists is still refused, rows already stored are untouched, and the file runs again cleanly."""
from pathlib import Path

import asyncpg
import pytest

from test_integration import store  # noqa: F401

pg = pytest.mark.integration
SQL = Path(__file__).resolve().parents[1] / "finlit" / "migrations" / "343_learn_knowledge_family.sql"


def test_the_migration_is_rerunnable_and_widens_only_the_two_lists():
    t = SQL.read_text(encoding="utf-8")
    assert t.count("DROP CONSTRAINT IF EXISTS") == 2 and "'K'" in t and "'knowledge'" in t
    for old in ("'A'", "'B'", "'C'", "'D'", "'E'", "'macro'", "'sector'", "'industry'", "'sub'", "'economy'", "'index'", "'tool'", "'event'"):
        assert old in t, old


async def _insert(conn, doc_id, family, level, slug):
    await conn.execute("INSERT INTO doc (doc_id, family, template, level, code, name, slug) VALUES ($1, $2, 'T', $3, $1, $1, $4)",
                       doc_id, family, level, slug)


@pg
async def test_family_k_and_level_knowledge_pass_and_existing_rows_stay(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM doc WHERE doc_id LIKE 'T343-%'")
        await _insert(conn, "T343-B", "B", "economy", "/learn/economy/t343-b")
        before = await conn.fetch("SELECT doc_id, family, level, slug, status FROM doc ORDER BY doc_id")
        await conn.execute(SQL.read_text(encoding="utf-8"))          # runs again on a database where it already ran
        after = await conn.fetch("SELECT doc_id, family, level, slug, status FROM doc ORDER BY doc_id")
        assert [tuple(r) for r in before] == [tuple(r) for r in after]
        await _insert(conn, "T343-K", "K", "knowledge", "/learn/knowledge/test/t343-k")
        for fam, lvl in (("A", "macro"), ("B", "economy"), ("C", "index"), ("D", "tool"), ("E", "event")):
            await _insert(conn, f"T343-{fam}2", fam, lvl, f"/learn/t343/{fam.lower()}2")
        with pytest.raises(asyncpg.exceptions.CheckViolationError):
            await _insert(conn, "T343-Z", "Z", "knowledge", "/learn/t343/z")
        with pytest.raises(asyncpg.exceptions.CheckViolationError):
            await _insert(conn, "T343-Y", "K", "nonsense", "/learn/t343/y")
        await conn.execute("DELETE FROM doc WHERE doc_id LIKE 'T343-%'")
