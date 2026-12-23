"""Task #923, B5 (22 Dec 2026): the Gold pages' last good answers are also kept in Postgres (migration 336, premium_kept), because Redis keeps
nothing across a restart and after FinEdge ends (26 Dec 2026) a restart would otherwise turn every kept page into an error. Redis stays the fast
layer; the database is read only when Redis has none; it is written only when the answer changed (or a day later), and bounded by rows and
bytes, the oldest pruned first. These run against the real database (tests/test_integration.py's store)."""
import json
import random
import time
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from finlit import premium
from test_integration import store  # noqa: F401  (fixture)

pytestmark = pytest.mark.integration


@pytest.fixture
async def db(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("TRUNCATE premium_kept")
    await store.redis.delete(premium.KEPT_HASH, premium.KEPT_INDEX, premium.KEPT_BYTES)
    yield store
    async with store.pool.acquire() as conn:
        await conn.execute("TRUNCATE premium_kept")


def _app(store, handler):  # noqa: F811
    app = FastAPI()
    app.include_router(premium.router)
    app.state.store = store
    app.state.settings = SimpleNamespace(site_api_url="http://site", cms_jwt_secret="s" * 40)
    app.state.premium_client = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://site")
    app.dependency_overrides[premium.premium_ctx] = lambda: SimpleNamespace(role="investor", plan="gold")
    return app, httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def _rows(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        return await conn.fetch("SELECT view_key, bytes, fetched_at FROM premium_kept ORDER BY fetched_at")


async def test_after_a_redis_restart_the_member_gets_the_database_copy_with_its_date(db):
    state = {"ok": True}

    def up(request):
        if state["ok"]:
            return httpx.Response(200, json={"rows": [1, 2], "fetchedAt": "2026-12-26T10:00:00Z"})
        return httpx.Response(503, json={"detail": "gone"})
    app, c = _app(db, up)
    key = premium._key("/api/stocks/admin/fundamentals", {"query": "TCS", "statement_type": "consolidated", "period": "yearly"})
    await premium._refresh(app, key, "/api/stocks/admin/fundamentals", {"query": "TCS", "statement_type": "consolidated", "period": "yearly"}, 900)
    assert [r["view_key"] for r in await _rows(db)] == [key]
    await db.redis.flushdb()                                                     # the restart: Redis holds nothing
    state["ok"] = False
    r = await c.get("/api/premium/fundamentals?query=TCS")
    assert r.status_code == 200 and r.headers["x-cache"] == "kept-db" and r.headers["x-data-as-of"]
    assert r.json()["rows"] == [1, 2] and r.json()["keptCopy"]["note"].startswith("provider figures as of ")
    assert await db.redis.hexists(premium.KEPT_HASH, key)                       # put back into Redis for the next member
    r = await c.get("/api/premium/fundamentals?query=TCS")
    assert r.headers["x-cache"] == "kept"


async def test_the_database_is_written_only_when_the_answer_changed_or_a_day_later(db):
    body = json.dumps({"a": 1}).encode()
    now = time.time()
    assert await premium.keep_durable(db.pool, "prem:x", "/p", body, at=now)
    assert not await premium.keep_durable(db.pool, "prem:x", "/p", body, at=now + 600)            # same answer, ten minutes on: no write
    assert await premium.keep_durable(db.pool, "prem:x", "/p", json.dumps({"a": 2}).encode(), at=now + 700)   # changed: written
    assert await premium.keep_durable(db.pool, "prem:x", "/p", json.dumps({"a": 2}).encode(), at=now + 700 + premium.DB_REFRESH_S + 1)
    rows = await _rows(db)
    assert len(rows) == 1 and abs(rows[0]["fetched_at"].timestamp() - (now + 700 + premium.DB_REFRESH_S + 1)) < 1


def _blob(n, seed):
    rnd = random.Random(seed)
    return json.dumps({"v": "".join(rnd.choice("0123456789abcdef") for _ in range(n * 2))}).encode()


async def test_the_row_cap_and_the_byte_budget_prune_the_oldest(db, monkeypatch):
    monkeypatch.setattr(premium, "DB_MAX_ROWS", 5)
    for i in range(8):
        await premium.keep_durable(db.pool, f"prem:{i}", "/p", json.dumps({"i": i}).encode(), at=1_000_000 + i)
    assert [r["view_key"] for r in await _rows(db)] == [f"prem:{i}" for i in range(3, 8)]
    monkeypatch.setattr(premium, "DB_MAX_ROWS", 1000)
    monkeypatch.setattr(premium, "DB_BUDGET_BYTES", 40_000)
    for i in range(20):
        await premium.keep_durable(db.pool, f"prem:b{i:02d}", "/p", _blob(5_000, i), at=2_000_000 + i)
    rows = await _rows(db)
    assert sum(r["bytes"] for r in rows) <= 40_000 and rows[-1]["view_key"] == "prem:b19" and "prem:b00" not in {r["view_key"] for r in rows}
    assert not await premium.keep_durable(db.pool, "prem:huge", "/p", _blob(premium.KEPT_MAX_BYTES + 10, 99))   # one row's cap


async def test_the_table_at_its_caps_stays_a_few_mb(db):
    """Fills the table to both caps with answers of the typical compressed size and measures it as Postgres stores it."""
    per = premium.DB_BUDGET_BYTES // premium.DB_MAX_ROWS
    for i in range(premium.DB_MAX_ROWS + 20):
        await premium.keep_durable(db.pool, f"prem:m{i:04d}", "/api/stocks/admin/fundamentals", _blob(per - 200, i), at=3_000_000 + i)
    async with db.pool.acquire() as conn:
        n, total = await conn.fetchrow("SELECT count(*), coalesce(sum(bytes), 0) FROM premium_kept")
        on_disk = await conn.fetchval("SELECT pg_total_relation_size('premium_kept')")
    print(f"premium_kept at its caps: {n} rows, {total} bytes of answers, {on_disk} bytes on disk")
    assert n <= premium.DB_MAX_ROWS and total <= premium.DB_BUDGET_BYTES and on_disk < 8 * 1024 * 1024
