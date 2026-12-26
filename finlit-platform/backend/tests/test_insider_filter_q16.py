"""GET /api/insider's filter (B3, 26 Dec 2026, for the pledge card, M9 Q16): promoter, how and not_mode applied in SQL before the limit, so the
latest six promoter pledges are the latest six there are even when hundreds of newer trades of other kinds were filed; an unknown value is
refused, never ignored; the answer without a filter is as before. With 20,000 trades held, the filtered query is timed."""
from __future__ import annotations

import time
from datetime import date, timedelta

import httpx
import pytest

from finlit.api import create_app
from test_integration import make_settings, store  # noqa: F401

pg = pytest.mark.integration


@pytest.fixture
async def app(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("TRUNCATE insider_trade, insider_read")
        rows = []
        d0 = date(2026, 12, 24)
        for i in range(20000):                 # newer trades of every other kind first: employees' ESOPs, promoters' purchases
            promoter = i % 3 == 0
            rows.append(("X%d" % (i % 400), "pit_form_c", "employee" if not promoter else "promoter", promoter, "acquired",
                         "esop" if not promoter else "purchase", "ESOP" if not promoter else "on market", 100 + i, d0 - timedelta(days=i // 200),
                         "shares", f"k{i}", 0))
        olds = [("PLG1", "pledge", None, date(2026, 6, 1)), ("PLG2", "invocation", None, date(2026, 5, 1)),
                ("SAL1", "sale", "on market", date(2026, 4, 1)), ("SAL2", "sale", "inter-se transfer", date(2026, 3, 1)),
                ("SAL3", "sale", "off market", date(2026, 2, 1)), ("EMP1", "pledge", None, date(2026, 7, 1))]
        for n, (sym, how, mode, filed) in enumerate(olds):
            rows.append((sym, "pit_form_c", "promoter_group" if sym != "EMP1" else "director", sym != "EMP1", "disposed", how, mode, 5000,
                         filed, "shares", f"o{n}", 0))
        await conn.executemany("INSERT INTO insider_trade (symbol, form, category, promoter, direction, how, mode, shares, filed, checked, doc_key, "
                               "row_no) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)", rows)
        await conn.execute("ANALYZE insider_trade")
    a = create_app(make_settings(), store=store)
    async with a.router.lifespan_context(a):
        yield a
    async with store.pool.acquire() as conn:
        await conn.execute("TRUNCATE insider_trade, insider_read")


@pg
async def test_the_filter_is_applied_before_the_limit_and_timed(app, store):  # noqa: F811
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        t = time.perf_counter()
        r = await c.get("/api/insider", params={"promoter": "true", "how": "pledge,pledge_release,invocation", "limit": "6"})
        took = time.perf_counter() - t
        assert r.status_code == 200
        body = r.json()
        assert [x["symbol"] for x in body["rows"]] == ["PLG1", "PLG2"]          # not EMP1 (not a promoter), nothing of the 20,000 newer trades
        assert body["filter"] == {"promoter": True, "how": ["pledge", "pledge_release", "invocation"], "notMode": None}
        s = (await c.get("/api/insider", params={"promoter": "true", "how": "sale", "not_mode": "off market,inter-se transfer,gift",
                                                 "limit": "6"})).json()
        assert [x["symbol"] for x in s["rows"]] == ["SAL1"]
        bad = await c.get("/api/insider", params={"how": "pledge,nonsense", "not_mode": "gift,teleport"})
        assert bad.status_code == 400 and bad.json() == {"error": "unknown value: nonsense, teleport"}
        plain = (await c.get("/api/insider", params={"limit": "5"})).json()
        assert len(plain["rows"]) == 5 and "filter" not in plain
    async with store.pool.acquire() as conn:
        from finlit.insider.api import LATEST_SQL
        t = time.perf_counter()
        for _ in range(5):
            await conn.fetch(LATEST_SQL, True, ["pledge", "pledge_release", "invocation"], None, 6)
        per = (time.perf_counter() - t) / 5
    print(f"\n/api/insider filtered, 20,006 trades held: route {took * 1000:.0f} ms (first call), query {per * 1000:.1f} ms")
    assert per < 0.5
