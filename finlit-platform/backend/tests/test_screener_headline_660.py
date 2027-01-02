"""Task #660 (G4): the counts of the title cards (GET /api/screener/headline). Counts only, over the screener's own table; a board that is not known is null."""
import os
from datetime import date

import httpx
import pytest
from fastapi import FastAPI

from finlit.screener import api as S


def _r(sym, nse=None, bse=None):
    return {"symbol": sym, "nse": nse, "bse": bse}


ROWS = [_r("RELIANCE", ["EQ", "N1"], ["A"]), _r("SMALLNSE", ["SM"]), _r("TRADEFOR", ["ST"], None), _r("500001", None, ["M"]), _r("500002", None, ["X"]), _r("NOWHERE"), _r("BONDONLY", ["N2"])]


def test_the_board_comes_from_the_series_and_an_unknown_one_is_in_no_count():
    assert S.boards(ROWS) == (2, 3)                       # RELIANCE and 500002; SMALLNSE, TRADEFOR and 500001


def test_a_file_without_the_bse_sme_groups_gives_no_board_counts():
    assert S.boards([_r("RELIANCE", ["EQ"], ["A"]), _r("SMALLNSE", ["SM"])]) == (None, None) and S.boards([]) == (None, None)


async def test_the_counts_are_public_over_the_table_and_kept(monkeypatch):
    S._headline.update(at=0.0, body=None)
    reads = []

    class Conn:
        async def fetch(self, q, syms):
            reads.append(q)
            assert syms == ["RELIANCE", "500001", "500002"]
            return [r for r in ROWS if r["symbol"] in syms]

        async def fetchval(self, q):
            return date(2026, 12, 31)

    class Acq:
        async def __aenter__(self):
            return Conn()

        async def __aexit__(self, *a):
            return False

    class Store:
        pool = type("P", (), {"acquire": lambda self: Acq()})()

        async def prism_coverage(self):
            return [{"symbol": "RELIANCE", "status": "RATED"}, {"symbol": "500001", "status": "PROVISIONAL"}, {"symbol": "500002", "status": "NOT RATED"},
                    {"symbol": "OLDNAME", "status": "RATED"}]            # a symbol the lists no longer show is not counted

    async def table(store):
        return type("T", (), {"symbols": ["RELIANCE", "500001", "500002"], "n": 3})()

    monkeypatch.setattr(S, "get_table", table)
    app = FastAPI()
    app.include_router(S.router)
    app.state.store = Store()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        r = await c.get("/api/screener/headline")
        assert r.status_code == 200 and "max-age=300" in r.headers["cache-control"]
        assert r.json() == {"listed": 3, "main": 2, "sme": 1, "prismFull": 1, "prismProvisional": 1, "prismAsOf": "2026-12-31"}
        await c.get("/api/screener/headline")
    assert len(reads) == 1
    S._headline.update(at=0.0, body=None)


async def test_the_board_query_runs_on_the_real_tables():
    from finlit.config import Settings
    from finlit.store import Store
    st = Settings(finedge_api_key="t", finedge_mode="fixtures", database_url=os.getenv("TEST_DATABASE_URL", "postgresql://finlit:finlit@localhost:5432/finlit_test"),
                  redis_url=os.getenv("TEST_REDIS_URL", "redis://localhost:6379/15"))
    try:
        store = await Store.connect(st, migrate=True)
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"postgres/redis not available: {exc}")
    try:
        async with store.pool.acquire() as conn:
            tr = conn.transaction()
            await tr.start()
            await conn.execute("INSERT INTO companies (symbol, name, nse_code, bse_code) VALUES ('HL660A', 'A', 'HL660A', ''), ('HL660B', 'B', '', '990660')")
            await conn.execute("INSERT INTO dhan_instruments (exch, security_id, symbol, series) VALUES ('NSE', '990001', 'HL660A', 'EQ'), ('BSE', '990660', 'HLB', 'MT')")
            assert S.boards(await conn.fetch(S.BOARD_SQL, ["HL660A", "HL660B"])) == (1, 1)
            await tr.rollback()
    finally:
        await store.close()
