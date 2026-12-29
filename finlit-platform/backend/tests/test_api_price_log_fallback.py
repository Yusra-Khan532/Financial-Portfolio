"""The price route's two candle paths fall back when the candles cannot be read, never a 500 (found 23 Dec 2026 while merging #884).

finlit/api.py's /api/stocks/{symbol}/price logged both failures with `log.exception(...)`, but `log` was only defined inside install_error_handlers
(since #1711), so the except-path itself raised NameError and the visitor got a 500 instead of the fallback each comment promises:
  * 3Y on daily candles (grain=daily): the stored weekly 3Y is served;
  * a company with no stored chart yet: the usual path (its report is queued) answers.
"""
from __future__ import annotations

import httpx
import pytest

from finlit import price_sections
from test_integration import store  # noqa: F401  (fixtures)
from test_price_sections_394 import _api, _clean, _seed

pg = pytest.mark.integration


async def _boom(*args, **kwargs):
    raise RuntimeError("the candles could not be read")


@pg
async def test_3y_daily_falls_back_to_the_weekly_3y_when_the_candles_cannot_be_read(store, monkeypatch):  # noqa: F811
    monkeypatch.setattr(price_sections, "STEP_ASIDE_S", 0)
    await _seed(store, "ZZLOGA")
    async for k in store.redis.scan_iter(match="p3yd:ZZLOGA:*"):
        await store.redis.delete(k)
    monkeypatch.setattr(price_sections, "daily_3y", _boom)
    app, transport = await _api(store)
    async with app.router.lifespan_context(app), httpx.AsyncClient(transport=transport, base_url="http://test") as api:
        r = await api.get("/api/stocks/ZZLOGA/price", params={"range": "3Y", "grain": "daily"})
    assert r.status_code == 200, r.text
    assert r.json()["grain"] == "weekly"            # the stored weekly 3Y, as the comment says
    await _clean(store, "ZZLOGA")


@pg
async def test_a_chart_not_stored_yet_takes_the_usual_path_when_the_candles_cannot_be_read(store, monkeypatch):  # noqa: F811
    monkeypatch.setattr(price_sections, "STEP_ASIDE_S", 0)
    await _clean(store, "ZZLOGB")
    # no stored report: the route tries the candles first (from_candles), which fail here
    monkeypatch.setattr(price_sections, "from_candles", _boom)
    app, transport = await _api(store)
    async with app.router.lifespan_context(app), httpx.AsyncClient(transport=transport, base_url="http://test") as api:
        r = await api.get("/api/stocks/ZZLOGB/price", params={"range": "1Y"})
    assert r.status_code != 500, r.text            # the usual path answers (the report is queued), never a server error
    await _clean(store, "ZZLOGB")
