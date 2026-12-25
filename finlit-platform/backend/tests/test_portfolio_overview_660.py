"""Task #660 A1a, POST /api/portfolio/overview: answered from its copy at once (up to 5 minutes old) and, once the copy is over a minute old, refreshed
behind the answer (01_WHY_STILL_OPEN A1a: "answer from the cache within 1 s and refresh in the background"). The copy holds share names and plan only."""
import asyncio

import pytest

from finlit import portfolio_overview as pov
from finlit.portfolio_page import member_cache
from test_auth import new_client, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)
from test_portfolio_overview import app, ask  # noqa: F401  (the overview's own app: RELIANCE ingested)

pytestmark = pytest.mark.integration


async def test_overview_answers_from_its_copy_and_refreshes_it_after_a_minute(app, monkeypatch):  # noqa: F811
    calls = {"n": 0}
    real = pov.livequote.read
    refresh_may_end = asyncio.Event()
    refresh_may_end.set()                 # open, except while the test holds the refresh

    async def counted(*a, **k):
        calls["n"] += 1
        await refresh_may_end.wait()
        return await real(*a, **k)
    monkeypatch.setattr(pov.livequote, "read", counted)
    silver = await signed_in(app, "a1a-ov@example.com", plan="silver")
    first = await ask(silver, ["RELIANCE"])
    assert first.status_code == 200 and first.json()["holdings"][0]["status"] == "ready" and calls["n"] == 1
    # from the copy, with no work at all (before: also a wall-clock check of under 1 s next to the same count)
    again = await ask(silver, ["RELIANCE"])
    assert again.json() == first.json() and calls["n"] == 1
    keys = [k async for k in app.state.store.redis.scan_iter(match="pfo:*")]
    assert len(keys) == 1 and pov.CACHE_SECONDS - 10 < await app.state.store.redis.ttl(keys[0]) <= pov.CACHE_SECONDS
    await app.state.store.redis.expire(keys[0], pov.CACHE_SECONDS - pov.FRESH_SECONDS - 5)        # the copy is now over a minute old
    refresh_may_end.clear()
    old = await asyncio.wait_for(ask(silver, ["RELIANCE"]), 120)
    assert old.json() == first.json()                                                           # still sent at once: while the refresh is held open ...
    refresh_may_end.set()
    await asyncio.gather(*list(member_cache._running))
    assert calls["n"] == 2 and await app.state.store.redis.ttl(keys[0]) > pov.CACHE_SECONDS - 10   # ... and refreshed behind it
    gold = await signed_in(app, "a1a-ov-g@example.com", plan="gold")
    assert (await ask(gold, ["RELIANCE"])).json()["plan"] == "gold" and calls["n"] == 3          # never the Silver copy for Gold


async def test_a_list_still_being_prepared_is_not_kept(app):  # noqa: F811
    silver = await signed_in(app, "a1a-ov2@example.com", plan="silver")
    r = (await ask(silver, ["TCS"])).json()
    assert r["holdings"][0]["status"] == "preparing"
    assert [k async for k in app.state.store.redis.scan_iter(match="pfo:*")] == []
