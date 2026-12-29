"""Waiting in tests without a time budget (22 Dec 2026, CI).

A test that polls `for _ in range(40): ...; await asyncio.sleep(0.05)` gives the code 2 s, and on a loaded CI runner a database write behind a
background task can take longer: the loop runs out, the test goes on and fails on an assertion that would have held a moment later. So a test waits
for the thing itself: a task it can await, an event, or, where the code keeps no handle, the condition, polled until it holds. HANG_GUARD only
ends a test that would otherwise hang (the shards have no per-test timeout); it is not a budget any normal run comes near.
"""
import asyncio
import inspect

HANG_GUARD = 120.0


async def until(check, *, step: float = 0.02, what: str = "the condition"):
    """Poll check() (a function, plain or async) until it returns something truthy, and return that. Fails only at HANG_GUARD."""
    loop = asyncio.get_running_loop()
    end = loop.time() + HANG_GUARD
    while True:
        got = check()
        if inspect.isawaitable(got):
            got = await got
        if got:
            return got
        if loop.time() > end:
            raise AssertionError(f"{what} did not hold within {HANG_GUARD:.0f} s")
        await asyncio.sleep(step)


async def settled(awaitable):
    """Await something that must finish (a task, a gather), with only the hang guard as a limit."""
    return await asyncio.wait_for(awaitable, HANG_GUARD)
