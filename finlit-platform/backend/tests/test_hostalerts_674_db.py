"""Task #674 on the real Postgres and Redis: the mail reaches active administrators only, once, and Console > Monitoring's data shows it."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from finlit import hostalerts, hostwatch, monitoring
from test_auth import app, make_admin, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

pytestmark = pytest.mark.integration


async def test_active_administrators_are_mailed_once_and_members_never(app):  # noqa: F811
    st = app.state.store
    await (await make_admin(app, "host-boss@example.com")).aclose()
    await (await make_admin(app, "host-left@example.com")).aclose()
    await (await signed_in(app, "host-member@example.com")).aclose()
    now = datetime.now(timezone.utc)
    async with st.pool.acquire() as conn:
        await conn.execute("UPDATE users SET status = 'disabled' WHERE email = 'host-left@example.com'")
        await conn.execute("DELETE FROM outbox")
    await st.redis.flushdb()
    for i in range(40, -1, -1):
        await st.redis.lpush(hostwatch.REDIS_KEY, json.dumps({"t": (now - timedelta(minutes=i)).isoformat(), "memAvailMb": 60, "memFull": 30.0}))

    async def look():
        return await hostalerts.check(st.redis, st.pool, app.state.mailer, app.state.settings, disk_now=lambda: None)
    assert (await look())["memory"] == "alert"
    assert await look() == {}                                      # the lock: the other website container looked just now
    assert 0 < await st.redis.ttl(hostalerts.LOCK_KEY) <= hostalerts.LOCK_S
    await st.redis.delete(hostalerts.LOCK_KEY)
    assert (await look())["memory"] is None                        # still open, already mailed today
    async with st.pool.acquire() as conn:
        to = [r["to_email"] for r in await conn.fetch("SELECT to_email FROM outbox WHERE subject = 'FinLit server is short of memory'")]
        admins = [r["email"] for r in await conn.fetch("SELECT email FROM users WHERE role = 'admin' AND status = 'active'")]
    assert "host-boss@example.com" in to and sorted(to) == sorted(admins)
    host = await monitoring.host(st)
    assert host["mailAlerts"]["memory"]["open"] and host["mailAlerts"]["memory"]["lastMail"] and host["samples"] == 41
    await st.redis.flushdb()
