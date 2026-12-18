"""18 Dec 2026: a member's two-step sign-in answered "The member database is temporarily unavailable". The website's pool kept no connection while
quiet, so the first request after 30 s had to open one, and on the busy 2 GB server that took longer than the 5 s the website waits; the password
hash also needed 64 MiB per sign-in. These tests pin the fix: warm connections, one longer second try before a 503, OWASP argon2 parameters."""
import asyncio
import logging

import asyncpg
import pytest
from argon2 import PasswordHasher

from finlit import store as store_mod
from finlit.auth import crypto


# ------------------------------------------------------------------ which databases are kept warm

@pytest.mark.parametrize("url,serverless", [
    ("postgresql://finlit:x@db:5432/finlit", False),                                   # our own database container (AWS)
    ("postgresql://u:x@localhost:5432/finlit_test", False),
    ("postgresql://u:x@ep-cool-name-123456.ap-southeast-1.aws.neon.tech/neondb?sslmode=require", True),
    ("postgresql://u:x@ep-cool-name-123456-pooler.ap-southeast-1.aws.neon.tech/neondb", True),
])
def test_only_a_serverless_database_is_left_to_sleep(url, serverless):
    assert store_mod.serverless_host(url) is serverless


# ------------------------------------------------------------------ one longer second try before a 503

class _TestPool(store_mod._Pool):   # the real class's acquire, with room for the test's records (the real one has __slots__)
    pass


class _Conn:
    async def fetchval(self, q):
        return 1


def _fake_pool(patient: bool, first_fails: int, exc=asyncio.TimeoutError):
    """A _Pool object whose real asyncpg acquire is replaced: it fails `first_fails` times, then hands out a connection; every timeout is recorded."""
    pool = object.__new__(_TestPool)
    pool.acquire_timeout = 5
    pool.patient = patient
    pool.calls, pool.released = [], []
    return pool


@pytest.fixture
def fake_acquire(monkeypatch):
    state = {"fail": 0, "exc": asyncio.TimeoutError}

    async def acquire(self, *, timeout=None):
        self.calls.append(timeout)
        if state["fail"] > 0:
            state["fail"] -= 1
            raise state["exc"]()
        return _Conn()

    class _Ctx:   # what asyncpg's acquire returns for the non-patient path: awaitable and an async context manager
        def __init__(self, pool, timeout):
            self.pool, self.timeout = pool, timeout

        def __await__(self):
            return acquire(self.pool, timeout=self.timeout).__await__()

        async def __aenter__(self):
            return await acquire(self.pool, timeout=self.timeout)

        async def __aexit__(self, *a):
            return None

    async def release(self, conn, *, timeout=None):
        self.released.append(conn)

    monkeypatch.setattr(asyncpg.pool.Pool, "acquire", lambda self, *, timeout=None: _Ctx(self, timeout))
    monkeypatch.setattr(asyncpg.pool.Pool, "release", release)
    return state


async def test_a_slow_first_wait_is_tried_once_more_before_a_503(fake_acquire, caplog):
    fake_acquire["fail"] = 1
    pool = _fake_pool(patient=True, first_fails=1)
    with caplog.at_level(logging.WARNING, logger="finlit.store"):
        async with pool.acquire() as conn:
            assert await conn.fetchval("SELECT 1") == 1
    assert pool.calls == [5, store_mod.WEB_ACQUIRE_RETRY_S]
    assert len(pool.released) == 1, "the connection goes back to the pool"
    assert "trying once more" in caplog.text


@pytest.mark.parametrize("exc", [OSError, ConnectionRefusedError, asyncpg.exceptions.CannotConnectNowError, asyncpg.exceptions.TooManyConnectionsError])
async def test_a_failed_connect_is_tried_once_more(fake_acquire, exc):
    fake_acquire.update(fail=1, exc=exc)
    pool = _fake_pool(patient=True, first_fails=1)
    conn = await pool.acquire()
    assert isinstance(conn, _Conn) and pool.calls == [5, store_mod.WEB_ACQUIRE_RETRY_S]


async def test_two_failures_still_answer_503_not_hang(fake_acquire):
    fake_acquire["fail"] = 2
    pool = _fake_pool(patient=True, first_fails=2)
    with pytest.raises(asyncio.TimeoutError):
        async with pool.acquire():
            pass
    assert pool.calls == [5, store_mod.WEB_ACQUIRE_RETRY_S] and pool.released == []


async def test_jobs_and_explicit_timeouts_keep_their_one_try(fake_acquire):
    fake_acquire["fail"] = 1
    pool = _fake_pool(patient=False, first_fails=1)   # a job's pool
    with pytest.raises(asyncio.TimeoutError):
        await pool.acquire()
    assert pool.calls == [5]
    fake_acquire["fail"] = 1
    web = _fake_pool(patient=True, first_fails=1)
    with pytest.raises(asyncio.TimeoutError):
        await web.acquire(timeout=2)                    # a caller that chose its own limit keeps it
    assert web.calls == [2]


# ------------------------------------------------------------------ warm connections

class _WarmPool:
    def __init__(self, fail_first: int = 0):
        self.open_at_once, self.max_at_once, self.rounds, self.fail_first = 0, 0, 0, fail_first

    def acquire(self, *, timeout=None):
        pool = self

        class _C:
            async def __aenter__(self):
                if pool.fail_first > 0:
                    pool.fail_first -= 1
                    raise OSError("connection refused")
                pool.open_at_once += 1
                pool.max_at_once = max(pool.max_at_once, pool.open_at_once)
                await asyncio.sleep(0.01)
                return _Conn()

            async def __aexit__(self, *a):
                pool.open_at_once -= 1
                pool.rounds += 1
        return _C()


async def test_the_website_keeps_two_connections_in_use_while_quiet():
    pool = _WarmPool()
    task = asyncio.create_task(store_mod.keep_warm(pool, n=2, every=0.02))
    await asyncio.sleep(0.15)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert pool.max_at_once == 2, "two connections at the same time, so the pool keeps two open"
    assert pool.rounds >= 4


async def test_keeping_warm_never_stops_on_a_database_fault(caplog):
    pool = _WarmPool(fail_first=3)
    with caplog.at_level(logging.WARNING, logger="finlit.store"):
        task = asyncio.create_task(store_mod.keep_warm(pool, n=2, every=0.02))
        await asyncio.sleep(0.2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert pool.rounds >= 2, "it carried on after the faults"
    assert caplog.text.count("could not keep the website's database connections warm") == 1, "said once, not every 20 s"
    assert "are back" in caplog.text


def test_idle_connections_last_longer_than_the_warm_interval():
    assert store_mod.WEB_IDLE_S > 2 * store_mod.WEB_WARM_EVERY_S
    assert store_mod.WEB_ACQUIRE_RETRY_S + 5 <= 25, "a visitor still gets an answer, or a clear error, within 25 s"


# ------------------------------------------------------------------ password hashing

def test_password_hashing_uses_owasp_parameters():
    h = crypto._hasher
    assert (h.memory_cost, h.time_cost, h.parallelism) == (19 * 1024, 2, 1)


async def test_an_old_64_mib_hash_still_signs_in_and_is_remade():
    old = PasswordHasher().hash("correct horse battery staple")   # the library default the site used until 18 Dec 2026
    assert await crypto.verify_password(old, "correct horse battery staple")
    assert not await crypto.verify_password(old, "wrong")
    assert crypto.needs_rehash(old), "remade with the new setting at the next sign-in"
    new = await crypto.hash_password("correct horse battery staple")
    assert "m=19456,t=2,p=1" in new and not crypto.needs_rehash(new)
    assert await crypto.verify_password(new, "correct horse battery staple")
