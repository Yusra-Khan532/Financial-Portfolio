"""Task #958, step 1: the switch of the new Alerts feature. Off means off for everybody, administrators included; a tester is let in by name."""
import pytest

from finlit.alerts2 import flag
from test_auth import anon, app, signed_in  # noqa: F401  (fixtures and helpers)
from test_crawlers_678 import admin_with_mfa
from test_integration import ingested, store  # noqa: F401  (fixtures)

pytestmark = pytest.mark.integration


async def features(c):
    return (await c.get("/api/auth/me")).json()["features"]


async def test_off_by_default_for_everybody_and_on_for_everybody(app, anon):  # noqa: F811
    c = await signed_in(app)
    boss = await admin_with_mfa(app)
    assert flag.FLAG not in await features(c) and flag.FLAG not in await features(boss) and flag.FLAG not in await features(anon)
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = 'alerts_v2'") is False and not await flag.anyone(conn)
    assert (await c.put("/api/admin/features/alerts_v2", json={"enabled": True})).status_code == 403
    assert (await boss.put("/api/admin/features/alerts_v2", json={"enabled": True})).status_code == 200
    assert flag.FLAG in await features(c) and flag.FLAG in await features(boss) and flag.FLAG not in await features(anon)
    await boss.put("/api/admin/features/alerts_v2", json={"enabled": False})
    assert flag.FLAG not in await features(c)


async def test_a_tester_sees_it_while_it_is_off(app):  # noqa: F811
    a, b = await signed_in(app), await signed_in(app, "ravi@example.com")
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO alert_testers (user_id) SELECT id FROM users WHERE lower(email) = 'asha@example.com'")
        assert await flag.anyone(conn)
    assert flag.FLAG in await features(a) and flag.FLAG not in await features(b)
