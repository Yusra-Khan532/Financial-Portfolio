"""S2 settled against the database (the coordinator, 23 Dec 2026, after B7's dry run 2): "Build HDFC Bank's net interest margin bridge ..." asked
through the card ladder with HDFC Bank classified as a bank (as on the live site) never gets the not-ranked card; nor with HDFC Bank unclassified,
nor with a stray listed name matched by a word of the question. A cross-company ask on the same data still does."""
from __future__ import annotations

import pytest

from finlit.ask import cards, companies as C
from test_ask import pg
from test_integration import store  # noqa: F401

S2 = ("Build HDFC Bank's net interest margin bridge from Q2 FY26 to Q2 FY27: show the change in yield on advances and cost of funds in "
      "basis points")
ROWS = [["HDFCBANK", "HDFC Bank Ltd"], ["ICICIBANK", "ICICI Bank Ltd"], ["BASISPTS", "Basis Points Ltd"]]


class _Gw:
    async def json(self, path, params=None, **k):
        assert path == "/api/stocks/search-index"
        return {"rows": ROWS}


async def _seed(store, classified):  # noqa: F811
    async with store.pool.acquire() as c:
        for sym, name in ROWS:
            await c.execute("INSERT INTO companies (symbol, name) VALUES ($1, $2) ON CONFLICT (symbol) DO UPDATE SET name = $2", sym, name)
        await c.execute("DELETE FROM company_classification WHERE symbol = ANY($1::text[])", [r[0] for r in ROWS])
        for sym in classified:
            ind, basic = ("Banks", "Private Sector Bank") if sym.endswith("BANK") else ("Capital Markets", "Stockbroking & Allied")
            await c.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                            "VALUES ($1, 'Financial Services', 'Financial Services', $2, $3, 'test', 1)", sym, ind, basic)


async def _cleanup(store):  # noqa: F811
    async with store.pool.acquire() as c:
        for t in ("company_classification", "companies"):
            await c.execute(f"DELETE FROM {t} WHERE symbol = ANY($1::text[])", [r[0] for r in ROWS])   # nosec B608 - fixed names


@pg
@pytest.mark.parametrize("classified", [("HDFCBANK", "ICICIBANK", "BASISPTS"), ("ICICIBANK",), ()])
async def test_s2_never_gets_the_not_ranked_card_classified_or_not(store, classified):  # noqa: F811
    await _seed(store, classified)
    try:
        C._cache.update(at=float("-inf"), names=[], symbols=set())
        async with store.pool.acquire() as conn:
            c = await cards.kpi_card(_Gw(), conn, S2)
        assert c is None or c["kind"] != "kpi_not_ranked", (classified, c and c["text"][:120])
    finally:
        C._cache.update(at=float("-inf"), names=[], symbols=set())
        await _cleanup(store)


@pg
async def test_a_cross_company_ask_on_the_same_data_still_gets_it(store):  # noqa: F811
    await _seed(store, ("HDFCBANK", "ICICIBANK", "BASISPTS"))
    try:
        C._cache.update(at=float("-inf"), names=[], symbols=set())
        async with store.pool.acquire() as conn:
            c = await cards.kpi_card(_Gw(), conn, "Which bank has the higher NIM, HDFC Bank or ICICI Bank?")
        assert c is not None and c["kind"] == "kpi_not_ranked"
    finally:
        C._cache.update(at=float("-inf"), names=[], symbols=set())
        await _cleanup(store)
