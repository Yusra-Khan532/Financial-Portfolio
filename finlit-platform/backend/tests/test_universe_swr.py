"""Task #542 (item 1, the status page): the "Stock screener data" check was good only 68% of the time. The screener list expired from Redis after
3 minutes and the check asks every 5, so it (and many visitors) found no copy and waited 6 to 9 seconds for a full build, over the check's 8 s.
A stored copy is now served at once and, when older than UNIVERSE_FRESH_S, rebuilt after the answer; only a missing copy is built while waiting."""
import asyncio
import time

import pytest

from finlit import api as api_mod
from finlit.api import create_app
from test_auth import new_client
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

pytestmark = pytest.mark.integration


@pytest.fixture
async def app(ingested):  # noqa: F811
    from finlit.screener import data as screener_data
    app = create_app(make_settings(), store=ingested)
    async with app.router.lifespan_context(app):
        yield app
    screener_data.reset()


async def _settle(app):
    for _ in range(100):
        if not app.state.universe_builds:
            return
        await asyncio.gather(*list(app.state.universe_builds), return_exceptions=True)


async def test_a_stale_copy_is_served_at_once_and_rebuilt_after_the_answer(app):
    redis = app.state.store.redis
    old = time.time() - api_mod.UNIVERSE_FRESH_S - 60
    await redis.hset("universe:basic", mapping={"body": b'{"rows": [], "as_of": "stale"}', "etag": '"stale"', "built": f"{old:.0f}"})
    async with new_client(app) as c:
        r = await c.get("/api/screener/universe")
        assert r.status_code == 200 and r.json()["as_of"] == "stale"          # never waits for a build when a copy is stored
        await _settle(app)
        body, etag, built = await redis.hmget("universe:basic", ["body", "etag", "built"])
        assert etag.decode() != '"stale"' and b'"stale"' not in body and float(built) > old   # rebuilt after the answer
        assert await redis.ttl("universe:basic") > api_mod.UNIVERSE_FRESH_S        # kept well past "fresh", so the next ask is served at once
        assert not await redis.exists("universe:basic:building")                   # the lock is let go
        fresh = (await c.get("/api/screener/universe")).json()
        assert fresh["as_of"] != "stale" and fresh["rows"]


async def test_a_fresh_copy_is_not_rebuilt_and_a_running_rebuild_is_not_doubled(app):
    redis = app.state.store.redis
    await redis.hset("universe:basic", mapping={"body": b'{"rows": [], "as_of": "fresh"}', "etag": '"fresh"', "built": f"{time.time():.0f}"})
    async with new_client(app) as c:
        assert (await c.get("/api/screener/universe")).json()["as_of"] == "fresh"
        assert not app.state.universe_builds and not await redis.exists("universe:basic:building")
        await redis.hset("universe:basic", "built", "0")                       # stale, but another request is already rebuilding it
        await redis.set("universe:basic:building", "1", ex=60)
        assert (await c.get("/api/screener/universe")).json()["as_of"] == "fresh"
        assert not app.state.universe_builds


async def test_a_copy_without_a_build_time_is_rebuilt_once_and_a_missing_one_is_built_while_waiting(app):
    redis = app.state.store.redis
    await redis.hset("universe:basic", mapping={"body": b'{"rows": [], "as_of": "old-format"}', "etag": '"old"'})   # written before this change
    async with new_client(app) as c:
        assert (await c.get("/api/screener/universe")).json()["as_of"] == "old-format"
        await _settle(app)
        assert await redis.hget("universe:basic", "built")
        await redis.delete("universe:basic")
        r = await c.get("/api/screener/universe")
        assert r.status_code == 200 and r.json()["rows"]                         # nothing stored: built for this answer
