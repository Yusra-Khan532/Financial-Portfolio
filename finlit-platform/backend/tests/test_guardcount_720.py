"""Task #720: administrators read how often the model guard turned a reader away, and turn on the switch that gives shared addresses more room."""
import pytest

from finlit import guardcount, modelguard
from test_auth import app, new_client  # noqa: F401  (fixtures + helpers)
from test_crawlers_678 import admin_with_mfa
from test_integration import ingested, make_settings, store  # noqa: F401

pytestmark = pytest.mark.integration


async def test_administrators_read_the_refusals_and_the_switch(app):  # noqa: F811
    redis = app.state.store.redis
    day = guardcount.day_of()
    for k in [f"mg:day:{day}"] + [f"mg:seen:{day}:{r}" for r in guardcount.READERS]:
        await redis.delete(k)
    async with new_client(app) as anon:
        assert (await anon.get("/api/admin/model-guard")).status_code in (401, 403)
    for who in ("a", "a", "a", "b"):
        await guardcount.count(redis, "visitor4", "day", who)
    await guardcount.count(redis, "bot", "minute", "c")
    assert 0 < await redis.ttl(f"mg:day:{day}") <= guardcount.DAYS_KEPT * 86400 and await redis.ttl(f"mg:seen:{day}:bot") > 0
    admin = await admin_with_mfa(app, "guard@example.com")
    r = await admin.get("/api/admin/model-guard?days=2")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    b = r.json()
    assert b["room"] is False and len(b["days"]) == 2 and b["days"][0]["date"] == day          # off as it ships
    assert b["days"][0]["refused"] == {"visitor4": {"day": 4, "minute": 0, "addresses": 2}, "bot": {"day": 0, "minute": 1, "addresses": 1}}
    try:
        assert (await admin.put("/api/admin/features/guard_visitor_room", json={"enabled": True})).status_code == 200
        assert (await admin.get("/api/admin/model-guard")).json()["room"] is True and modelguard.room_on(None) is True
    finally:
        await admin.put("/api/admin/features/guard_visitor_room", json={"enabled": False})
        await modelguard.read_room(app.state.store)
    assert modelguard.room_on(None) is False
    await admin.aclose()
