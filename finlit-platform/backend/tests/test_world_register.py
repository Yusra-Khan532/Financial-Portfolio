"""Global Desk Part 0 (docs/WORLD.md): the source register (world/register.py, the seed world/register_data.py, table world_sources of migration 173),
the public routes /api/world/sources and /api/world/status, and the world_desk switch."""
from datetime import datetime, timedelta, timezone

import pytest

from finlit.world import api as wapi
from finlit.world import register
from test_auth import anon, app, make_admin  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)


def _one(**o):
    s = dict(id="test-src", name="Test source", kind="official", uses=("wire",), region="US", homepage="https://example.com/",
             endpoint="https://example.com/feed.xml", method="rss", relay=False, key_env=None, refresh_s=300, delay="release",
             limits="A few items a week.", group="wire-test", priority=1, max_age_h=168, attribution="Source: Example.",
             evidence="https://example.com/about", part=3, status="planned", note="Test entry.")
    s.update(o)
    return s


# ------------------------------------------------------------------------------------------------ the seed
def test_the_seed_is_sound():
    bad = register.validate(register.seed())
    assert bad == [], bad


def test_the_seed_covers_the_plan():
    s = register.seed()
    assert len(s) >= 40                                      # Part 0: "register seeded with at least 40 sources"
    uses = {u for x in s for u in x["uses"]}
    for need in ("wire", "news", "coverage", "markets", "macro", "calendar", "freight", "rates", "ai"):
        assert need in uses, need
    kinds = {x["kind"] for x in s}
    assert {"official", "market", "ai"} <= kinds
    assert all(x["evidence"].startswith("https://") and x["attribution"].strip() for x in s)
    groups = {}
    for x in s:
        groups.setdefault(x["group"], []).append(x["priority"])
    assert all(1 in p for p in groups.values()), {g: p for g, p in groups.items() if 1 not in p}   # every group has a primary


def test_the_seed_says_nothing_about_permission():
    # the owner, 6 Dec 2026: the plan describes what each source gives and how it is read, not whether it is allowed
    text = " ".join(x["limits"] + " " + x["note"] for x in register.seed()).lower()
    for w in ("licen", "permission", "lawful", "legal", "terms of use", "terms of service"):
        assert w not in text, w


@pytest.mark.parametrize("change,problem", [
    ({"kind": "blog"}, "kind"), ({"uses": ()}, "uses"), ({"uses": ("gossip",)}, "uses"), ({"method": "fax"}, "method"),
    ({"delay": "soon"}, "delay"), ({"status": "maybe"}, "status"), ({"homepage": "http://example.com/"}, "homepage"),
    ({"evidence": ""}, "evidence"), ({"endpoint": "ftp://x"}, "endpoint"), ({"key_env": "lower"}, "key_env"), ({"relay": "no"}, "relay"),
    ({"refresh_s": -1}, "refresh_s"), ({"priority": 0}, "priority"), ({"max_age_h": 0}, "max_age_h"), ({"part": 27}, "part"),
    ({"attribution": " "}, "attribution"), ({"id": "Bad Id"}, "slug"),
])
def test_validate_names_each_bad_field(change, problem):
    out = register.validate([_one(**change)])
    assert out and problem in " ".join(out), out


def test_validate_duplicates_missing_and_unknown_fields():
    assert "used twice" in " ".join(register.validate([_one(), _one(group="other")]))
    assert "also test-src's" in " ".join(register.validate([_one(), _one(id="test-two")]))
    s = _one()
    del s["limits"]
    assert "missing limits" in register.validate([s])[0]
    assert "unknown field colour" in " ".join(register.validate([_one(colour="red")]))
    assert register.validate([_one(), _one(id="test-two", priority=2)]) == []


# ------------------------------------------------------------------------------------------------ health
def test_health_in_plain_states():
    base = {"enabled": True, "max_age_h": 24, "last_success_at": None, "last_error_at": None, "newest_item_at": None}
    assert register.health(base, NOW) == "waiting"
    assert register.health({**base, "enabled": False}, NOW) == "off"
    ok = {**base, "last_success_at": NOW - timedelta(minutes=5), "newest_item_at": NOW - timedelta(hours=2)}
    assert register.health(ok, NOW) == "ok"
    assert register.health({**ok, "newest_item_at": NOW - timedelta(hours=30)}, NOW) == "stale"
    assert register.health({**ok, "last_error_at": NOW - timedelta(minutes=1)}, NOW) == "failing"
    assert register.health({**ok, "last_error_at": NOW - timedelta(hours=1)}, NOW) == "ok"     # failed, then recovered


def test_refresh_and_public_row_words():
    assert [wapi.refresh_text(x) for x in (0, 60, 300, 3600, 7200, 86400, 604800, 2592000)] == [
        "When it changes", "Every minute", "Every 5 minutes", "Every hour", "Every 2 hours", "Once a day", "Once a week", "Every 30 days"]
    row = {**_one(), "grp": "wire-test", "enabled": True, "last_success_at": None, "last_error_at": None, "newest_item_at": None}
    p = wapi.public_row(row, NOW)
    assert p["uses"] == ["Official announcements"] and p["method"] == "RSS feed" and p["delay"] == "On release" and p["refresh"] == "Every 5 minutes"
    assert p["health"] == "waiting" and "endpoint" not in p and "key_env" not in p and "evidence" not in p


# ------------------------------------------------------------------------------------------------ the table and the routes
@pytest.mark.asyncio
async def test_sync_writes_the_seed_keeps_health_and_retires_a_dropped_source(app):  # noqa: F811
    pool = app.state.store.pool
    n = await register.sync(pool)
    assert n == len(register.seed())
    async with pool.acquire() as conn:
        first = register.seed()[0]["id"]
        await conn.execute("UPDATE world_sources SET last_success_at = now(), enabled = false WHERE id = $1", first)
        await conn.execute("INSERT INTO world_sources (id, name, kind, region, homepage, method, refresh_s, delay, grp, max_age_h, attribution, evidence, part) "
                           "VALUES ('gone-src', 'Gone', 'media', 'US', 'https://example.com/', 'rss', 60, 'release', 'x', 1, 'Source: X.', 'https://example.com/', 4) "
                           "ON CONFLICT (id) DO NOTHING")
    assert await register.sync(pool) == len(register.seed())
    async with pool.acquire() as conn:
        r = await conn.fetchrow("SELECT last_success_at, enabled FROM world_sources WHERE id = $1", first)
        assert r["last_success_at"] is not None and r["enabled"] is False       # health and the off switch survive the sync
        assert await conn.fetchval("SELECT status FROM world_sources WHERE id = 'gone-src'") == "retired"
        await conn.execute("DELETE FROM world_sources WHERE id = 'gone-src'")
        await conn.execute("UPDATE world_sources SET last_success_at = NULL, enabled = true WHERE id = $1", first)
    assert await register.sync(pool, [_one(kind="blog")]) == 0                   # a bad seed changes nothing


@pytest.mark.asyncio
async def test_sources_route_is_public_and_lists_the_register(app, anon):  # noqa: F811
    await register.sync(app.state.store.pool)
    await app.state.store.redis.delete(wapi.CACHE_KEY)
    r = await anon.get("/api/world/sources")
    assert r.status_code == 200 and "public" in r.headers["cache-control"]
    b = r.json()
    assert b["count"] == len([s for s in register.seed() if s["status"] != "retired"]) and b["count"] >= 40
    assert b["aiNote"].startswith("Rules and FinLit's own data come first") and "not investment advice" in b["disclaimer"]
    assert all("endpoint" not in s and "key_env" not in s for s in b["sources"])
    st = [x["status"] for x in b["sources"]]
    assert st == sorted(st, key=lambda v: v != "active") and st[0] == "active"   # in use today first
    assert {"name", "uses", "region", "method", "refresh", "delay", "limits", "attribution", "health", "status"} <= set(b["sources"][0])


def _st(r):
    """The desk's own two fields of /api/world/status (Part 16 adds the release switches beside them, tests/test_world_release_645.py)."""
    return {k: r.json()[k] for k in ("desk", "adminOnly")}


@pytest.mark.asyncio
async def test_the_desk_switch(app, anon):  # noqa: F811
    admin = await make_admin(app, "world-boss@example.com")
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = 'world_desk'") is False
    wapi._flag["at"] = 0.0
    assert _st(await anon.get("/api/world/status")) == {"desk": False, "adminOnly": False}
    assert _st(await admin.get("/api/world/status")) == {"desk": True, "adminOnly": True}
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE feature_flags SET enabled = true WHERE name = 'world_desk'")
    wapi._flag["at"] = 0.0
    try:
        assert _st(await anon.get("/api/world/status")) == {"desk": True, "adminOnly": False}
    finally:
        async with app.state.store.pool.acquire() as conn:
            await conn.execute("UPDATE feature_flags SET enabled = false WHERE name = 'world_desk'")
        wapi._flag["at"] = 0.0
