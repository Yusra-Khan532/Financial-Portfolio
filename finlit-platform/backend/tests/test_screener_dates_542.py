"""Task #542, item 18 (M18): the Stock screener, the Advanced stock screener and the Query builder show the same date line, read from the data
("Prism scores 5 Dec 2026 · prices of the 4 Dec close"). GET /api/screener/dates gives the two dates every plan may see (no score, no figure)."""
from datetime import date, datetime, timezone

import httpx
from fastapi import FastAPI

from finlit.screener import api as S


def _app(row):
    seen = []

    class Conn:
        async def fetchrow(self, q):
            seen.append(q)
            return row

    class Acq:
        async def __aenter__(self):
            return Conn()

        async def __aexit__(self, *a):
            return False

    app = FastAPI()
    app.include_router(S.router)
    app.state.store = type("St", (), {"pool": type("P", (), {"acquire": lambda self: Acq()})()})()
    return app, seen


async def test_the_two_dates_come_from_prism_and_the_listing_quotes_and_are_kept_five_minutes():
    S._dates.update(at=0.0, body=None)
    app, seen = _app({"prism": date(2026, 12, 5), "traded": datetime(2026, 12, 4, 10, 0, tzinfo=timezone.utc)})
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        r = await c.get("/api/screener/dates")
        assert r.status_code == 200 and r.json() == {"prismAsOf": "2026-12-05", "pricesAt": "2026-12-04T10:00:00+00:00"}
        assert "max-age=300" in r.headers["cache-control"]
        await c.get("/api/screener/dates")
    assert len(seen) == 1                                            # the second call is served from memory
    assert "prism_reports" in seen[0] and "Asia/Kolkata" in seen[0] and "listing_quotes" in seen[0] and "traded_at <= now()" in seen[0]


async def test_nothing_stored_yet_gives_nulls_not_a_made_up_date():
    S._dates.update(at=0.0, body=None)
    app, _ = _app({"prism": None, "traded": None})
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        assert (await c.get("/api/screener/dates")).json() == {"prismAsOf": None, "pricesAt": None}
    S._dates.update(at=0.0, body=None)
