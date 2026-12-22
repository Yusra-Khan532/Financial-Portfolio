"""The screener universe's single flight lets go of a finished build (22 Dec 2026, memory headroom).

build_universe shares ONE build per access level among concurrent first visitors (single flight). The finished future used to stay in the
flights dict for the life of the website process, and with it its result: the whole list's JSON (about 5 MB per level, 2-3 levels), which is
already kept in Redis. finlit.api.single_flight now drops the entry the moment the build ends, success or failure; callers already waiting keep
their own reference to it."""
import asyncio

import pytest

from finlit.api import single_flight


def test_concurrent_callers_share_one_build_and_nothing_is_kept():
    async def scenario():
        flights: dict = {}
        calls = []

        async def build():
            calls.append(1)
            await asyncio.sleep(0.01)
            return b"x" * 1000, "etag-1"

        got = await asyncio.gather(*(single_flight(flights, "gold", build) for _ in range(5)))
        assert len(calls) == 1 and all(g == (b"x" * 1000, "etag-1") for g in got)
        await asyncio.sleep(0)                       # done callbacks run on the next loop turn
        assert flights == {}                         # the 5 MB result is not kept by the process
        await single_flight(flights, "gold", build)
        assert len(calls) == 2                       # a later caller builds again (the copy in Redis is what serves in between)
    asyncio.run(scenario())


def test_a_failed_build_is_dropped_too_and_the_error_reaches_every_waiter():
    async def scenario():
        flights: dict = {}

        async def broken():
            await asyncio.sleep(0.01)
            raise RuntimeError("database away")

        res = await asyncio.gather(*(single_flight(flights, "basic", broken) for _ in range(3)), return_exceptions=True)
        assert all(isinstance(r, RuntimeError) for r in res)
        await asyncio.sleep(0)
        assert flights == {}
    asyncio.run(scenario())


def test_levels_do_not_share_a_build():
    async def scenario():
        flights: dict = {}
        seen = []

        async def build_for(level):
            seen.append(level)
            await asyncio.sleep(0.01)
            return level

        a, b = await asyncio.gather(single_flight(flights, "gold", lambda: build_for("gold")), single_flight(flights, "basic", lambda: build_for("basic")))
        assert (a, b) == ("gold", "basic") and sorted(seen) == ["basic", "gold"]
    asyncio.run(scenario())


def test_a_cancelled_caller_does_not_cancel_the_shared_build():
    async def scenario():
        flights: dict = {}
        done = []

        async def build():
            await asyncio.sleep(0.05)
            done.append(1)
            return "ok"

        first = asyncio.create_task(single_flight(flights, "gold", build))
        second = asyncio.create_task(single_flight(flights, "gold", build))
        await asyncio.sleep(0.01)
        first.cancel()
        assert await second == "ok" and done == [1]
        await asyncio.sleep(0)
        assert flights == {}
    asyncio.run(scenario())
