"""Task #914 (the owner, 22 Dec 2026, the testing period): an administrator stays signed in until they sign out. No idle limit and no 12-hour limit,
so the authenticator is asked only at sign-in; members keep their limits; signing out still ends the session at once; ADMIN_STAY_SIGNED_IN=0
brings back the 12-hour and 1-hour limits."""

import time
from datetime import timedelta

import pytest

from finlit.auth import crypto
from finlit.auth.service import ADMIN_STAY_DAYS, session_limits
from finlit.config import Settings


def test_an_admin_has_no_idle_or_twelve_hour_limit_while_the_switch_is_on(monkeypatch):
    monkeypatch.delenv("ADMIN_STAY_SIGNED_IN", raising=False)
    st = Settings()
    assert st.admin_stay_signed_in is True                                    # on by default: the owner's choice for the testing period
    assert session_limits(st, "admin") == (timedelta(days=ADMIN_STAY_DAYS), timedelta(days=ADMIN_STAY_DAYS))
    assert ADMIN_STAY_DAYS == 400                                             # the longest cookie lifetime browsers keep


def test_members_keep_their_limits(monkeypatch):
    monkeypatch.delenv("ADMIN_STAY_SIGNED_IN", raising=False)
    st = Settings()
    for role in ("investor", "visitor", "member"):
        assert session_limits(st, role) == (timedelta(days=st.session_days), timedelta(days=st.session_idle_days)), role
    assert (st.session_days, st.session_idle_days) == (30, 7)


@pytest.mark.parametrize("value", ["0", "false", "off", "no"])
def test_the_switch_off_brings_back_the_old_admin_limits(monkeypatch, value):
    monkeypatch.setenv("ADMIN_STAY_SIGNED_IN", value)
    st = Settings()
    assert st.admin_stay_signed_in is False
    assert session_limits(st, "admin") == (timedelta(hours=st.admin_session_hours), timedelta(hours=1))


# ---- end to end, against real Postgres and Redis (CI) -------------------------------------------------------------------------------------------

from test_auth import ORIGIN, login, new_client, signup  # noqa: E402
from test_integration import ingested, make_settings, store  # noqa: E402,F401  (fixtures)


@pytest.fixture
async def app(ingested):  # noqa: F811
    from finlit.api import create_app
    from finlit.screener import data as screener_data
    app = create_app(make_settings(), store=ingested)
    async with app.router.lifespan_context(app):
        yield app
    screener_data.reset()


def _max_age(r) -> int:
    cookie = r.headers.get("set-cookie", "")
    part = next(p for p in cookie.split(";") if p.strip().lower().startswith("max-age="))
    return int(part.split("=")[1])


async def _admin_with_authenticator(app, email="boss@example.com"):
    """An administrator who set up the authenticator, signed in with a code (as on the live site). Returns (client, sign-in response)."""
    c = new_client(app)
    await signup(app, c, email)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE users SET role = 'admin' WHERE lower(email) = $1", email)
    r = await login(c, email)
    c.headers.update({**ORIGIN, "X-CSRF-Token": r.json()["csrf"]})
    secret = (await c.post("/api/me/mfa/setup")).json()["secret"]
    assert (await c.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    assert (await c.post("/api/auth/logout")).status_code == 200           # the set-up device signs out: one session is left, the one under test
    await c.aclose()
    c = new_client(app)
    r = await login(c, email, code=crypto.totp_code(secret, int(time.time()) // 30 + 1))
    assert r.status_code == 200 and r.json()["user"]["mfaOk"] is True, r.text
    c.headers.update({**ORIGIN, "X-CSRF-Token": r.json()["csrf"]})
    return c, r


@pytest.mark.integration
async def test_an_admin_stays_signed_in_until_signing_out(app):
    admin, r = await _admin_with_authenticator(app)
    assert _max_age(r) == ADMIN_STAY_DAYS * 86400                             # the cookie is kept for 400 days, not 12 hours
    async with app.state.store.pool.acquire() as conn:
        left = await conn.fetchval("SELECT expires_at - now() FROM sessions")
    assert left > timedelta(days=ADMIN_STAY_DAYS - 1)
    # two days without opening the site (past the old 1-hour idle limit), and the cache emptied: still signed in, admin tools still open
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE sessions SET last_seen_at = now() - interval '2 days'")
    await app.state.store.redis.flushdb()
    me = await admin.get("/api/auth/me")
    assert me.json()["user"]["role"] == "admin" and me.json()["user"]["mfaOk"] is True
    assert me.json()["user"]["staySignedIn"] is True                          # the account page tells the admin
    assert (await admin.get("/api/admin/users")).status_code == 200            # no second authenticator code asked
    # signing out ends it at once
    assert (await admin.post("/api/auth/logout")).status_code == 200
    assert (await admin.get("/api/auth/me")).json()["user"] is None
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM sessions") == 0
    await admin.aclose()


@pytest.mark.integration
async def test_an_admin_session_is_renewed_when_the_site_is_opened(app):
    admin, _ = await _admin_with_authenticator(app)
    # a session made before the change (12 hours), or near its end: the next page load moves the end and sets the cookie again
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE sessions SET expires_at = now() + interval '1 hour'")
    await app.state.store.redis.flushdb()
    me = await admin.get("/api/auth/me")
    assert me.json()["user"]["role"] == "admin"
    assert _max_age(me) == ADMIN_STAY_DAYS * 86400
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT expires_at - now() FROM sessions") > timedelta(days=ADMIN_STAY_DAYS - 1)
    # renewed at most once a day: the next page load writes nothing and sets no cookie
    again = await admin.get("/api/auth/me")
    assert again.json()["user"]["role"] == "admin" and "set-cookie" not in again.headers
    await admin.aclose()


@pytest.mark.integration
async def test_members_are_unchanged(app):
    c = new_client(app)
    await signup(app, c, "asha@example.com")
    r = await login(c, "asha@example.com")
    assert _max_age(r) == 30 * 86400
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE sessions SET expires_at = now() + interval '1 hour'")
    await app.state.store.redis.flushdb()
    me = await c.get("/api/auth/me")
    assert me.json()["user"] is not None and "set-cookie" not in me.headers   # a member's session is never renewed this way
    assert "staySignedIn" not in me.json()["user"]
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT expires_at - now() FROM sessions") < timedelta(hours=2)
        await conn.execute("UPDATE sessions SET last_seen_at = now() - interval '8 days'")
    await app.state.store.redis.flushdb()
    assert (await c.get("/api/auth/me")).json()["user"] is None              # past the 7-day idle limit: signed out as before
    await c.aclose()


@pytest.mark.integration
async def test_with_the_switch_off_an_idle_admin_is_signed_out_as_before(ingested):  # noqa: F811
    from finlit.api import create_app
    from finlit.screener import data as screener_data
    app = create_app(make_settings(admin_stay_signed_in=False), store=ingested)
    async with app.router.lifespan_context(app):
        admin, r = await _admin_with_authenticator(app)
        assert _max_age(r) == app.state.settings.admin_session_hours * 3600
        async with app.state.store.pool.acquire() as conn:
            await conn.execute("UPDATE sessions SET last_seen_at = now() - interval '2 hours'")
        await app.state.store.redis.flushdb()
        assert (await admin.get("/api/auth/me")).json()["user"] is None
        await admin.aclose()
        again, _ = await _admin_with_authenticator(app, "boss2@example.com")
        assert (await again.get("/api/auth/me")).json()["user"]["staySignedIn"] is False   # the account page says nothing then
        await again.aclose()
    screener_data.reset()

