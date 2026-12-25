"""check.held_for (task #868's reading order, ask/owncheck.py) is what the Answer check reads to know what FinLit holds for a question: its
industry report and the company's filed KPI values. It called owncheck.holds with no import of owncheck in its scope (the import lived only
inside own_apply), so every call raised NameError, which its own `except Exception` swallowed as "not read": no graded answer was ever checked
against what FinLit holds (the coordinator, 24 Dec 2026, from B3's finding of 127 such warnings in one job test). Now it reads, and only a
store that cannot be read (a database or pool error) is "not read"; a fault in the code raises."""
from __future__ import annotations

import asyncpg
import pytest

from finlit.ask import check, owncheck
from test_ask import pg
from test_integration import store  # noqa: F401

CEMENT = "How concentrated is India's cement industry? What share of capacity do the top five companies hold?"


@pg
async def test_held_for_reads_what_finlit_holds(store):  # noqa: F811
    got = await check.held_for(store.pool, CEMENT, None)
    assert got == {"report": ("A-I-construction-materials--cement-cement-products", "Cement & Cement Products"), "kpis": []}
    assert await check.held_for(store.pool, "What is a P/E ratio?", None) == {"report": None, "kpis": []}
    assert await check.held_for(store.pool, CEMENT, None, engine="guard") is None          # a fixed reply reads nothing by design


@pg
async def test_a_fault_in_the_code_is_never_swallowed_but_a_store_not_read_is(store, monkeypatch):  # noqa: F811
    async def broken(conn, question, symbol, today=None):
        raise NameError("owncheck")
    monkeypatch.setattr(owncheck, "holds", broken)
    with pytest.raises(NameError):
        await check.held_for(store.pool, CEMENT, None)

    async def missing(conn, question, symbol, today=None):
        raise asyncpg.exceptions.UndefinedTableError("relation \"kpi_rule_values\" does not exist")
    monkeypatch.setattr(owncheck, "holds", missing)
    assert await check.held_for(store.pool, CEMENT, None) is None                         # an older database: not read, never costs points
