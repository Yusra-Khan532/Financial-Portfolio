"""Task #723 follow-up: the docs' CPU work (sanitize and checks of 590 views, about 11 s) runs off the event loop, so the loop keeps answering."""
import asyncio
import inspect
import time

from finlit.learn import loader


def test_the_write_reads_the_views_in_a_worker_thread():
    src = inspect.getsource(loader._write)
    assert "await asyncio.to_thread(views)" in src and "in views():" not in src


async def test_the_event_loop_keeps_running_while_the_views_are_built(monkeypatch):
    def slow_views():
        time.sleep(0.6)              # stands in for the CPU work
        return []
    monkeypatch.setattr(loader, "views", slow_views)
    ticks = 0

    async def ticker():
        nonlocal ticks
        while True:
            await asyncio.sleep(0.05)
            ticks += 1

    t = asyncio.create_task(ticker())
    assert await asyncio.to_thread(loader.views) == []
    t.cancel()
    assert ticks >= 8                # the loop ran about 12 times during the 0.6 s
