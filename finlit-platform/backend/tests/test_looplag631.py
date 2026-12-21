"""Task #631 PF1: the web process logs when its event loop is held for 2 s or more, with the stack that held it, and when it is free again."""
import asyncio
import logging
import time

from finlit.looplag import LoopWatch


def hold_the_loop_for(seconds: float) -> None:
    time.sleep(seconds)   # a blocking call inside the loop, as a request or background task might make


async def test_a_held_loop_is_reported_with_its_stack(caplog):
    caplog.set_level(logging.WARNING, logger="finlit.looplag")
    w = LoopWatch(beat=0.05, warn=0.3).start()
    try:
        await asyncio.sleep(0.2)
        hold_the_loop_for(0.8)
        await asyncio.sleep(0.3)
    finally:
        w.stop()
    msgs = [r.getMessage() for r in caplog.records if r.name == "finlit.looplag"]
    blocked = [m for m in msgs if m.startswith("event loop blocked")]
    assert len(blocked) == 1                                   # one warning per stall, not one per check
    assert "hold_the_loop_for" in blocked[0]                   # names the code that held it
    free = [m for m in msgs if m.startswith("event loop free again after")]
    assert len(free) == 1 and float(free[0].split("after ")[1].split(" s")[0]) >= 0.5


async def test_a_watch_whose_loop_has_ended_reports_nothing_later(caplog):
    """21 Dec 2026 (#2042): an app watch left by an earlier test (its loop gone, stop() never called) reported its own missing beat as "event loop
    blocked for 2.9 s" with whatever stack the thread ran next, a second warning in the test above. A watch whose beat task has ended stops."""
    caplog.set_level(logging.WARNING, logger="finlit.looplag")
    w = LoopWatch(beat=0.05, warn=0.3).start()
    w._task.cancel()                        # the beat ends as when its loop goes away, without stop()
    await asyncio.sleep(0.8)                # well past warn: before, the watch reported a 0.3 s+ "stall" here
    assert not w._thread.is_alive()
    assert not [r for r in caplog.records if r.name == "finlit.looplag"]
    w.stop()


async def test_a_free_loop_says_nothing(caplog):
    caplog.set_level(logging.WARNING, logger="finlit.looplag")
    w = LoopWatch(beat=0.05, warn=0.3).start()
    try:
        for _ in range(10):
            await asyncio.sleep(0.05)
    finally:
        w.stop()
    assert not [r for r in caplog.records if r.name == "finlit.looplag"]
