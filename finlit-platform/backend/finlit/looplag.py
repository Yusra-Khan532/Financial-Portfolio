"""Task #631 PF1: say in the log when the web process's event loop is blocked, and by what.

The site is served by ONE uvicorn worker (deploy/start.sh). Anything that holds its event loop (CPU work or a blocking call inside a request
or a background task) stalls every page at once: the audit saw 5-11 s first-byte stalls on about 1 load in 8, and on 10 Dec an hour of samples
showed 5-29 s stalls hitting every URL at the same moments, every few minutes. Which code holds the loop can only be seen on the server, so this
watch makes it visible: a coroutine notes the time every 0.25 s, and a small thread checks that note. When the loop has not run for 2 s, the
thread logs one warning with the stack the loop's thread is running at that moment, and one line when the loop is free again with how long it
was held. It reads only the time and the stack; it changes nothing the site does. Off with LOOP_WATCH=0.
"""
from __future__ import annotations

import asyncio
import logging
import sys
import threading
import time
import traceback

log = logging.getLogger("finlit.looplag")

BEAT = 0.25      # seconds between the loop's notes
WARN = 2.0       # a loop that has not run for this long is reported


class LoopWatch:
    def __init__(self, beat: float = BEAT, warn: float = WARN) -> None:
        self.beat, self.warn = beat, warn
        self.last = time.monotonic()
        self.loop_thread: int | None = None
        self._stop = threading.Event()
        self._task: asyncio.Task | None = None
        self._thread: threading.Thread | None = None

    async def _tick(self) -> None:
        while True:
            self.last = time.monotonic()
            await asyncio.sleep(self.beat)

    def _watch(self) -> None:
        held_since: float | None = None
        while not self._stop.wait(self.beat):
            last = self.last
            lag = time.monotonic() - last
            if held_since is None and lag >= self.warn:
                held_since = last
                frame = sys._current_frames().get(self.loop_thread) if self.loop_thread is not None else None
                stack = "".join(traceback.format_stack(frame, limit=14)) if frame is not None else "(stack not available)\n"
                log.warning("event loop blocked for %.1f s so far; it is running:\n%s", lag, stack.rstrip())
            elif held_since is not None and last > held_since:
                log.warning("event loop free again after %.1f s", last - held_since)
                held_since = None

    def start(self) -> LoopWatch:
        self.loop_thread = threading.get_ident()
        self.last = time.monotonic()
        self._task = asyncio.get_running_loop().create_task(self._tick())
        self._thread = threading.Thread(target=self._watch, name="loop-watch", daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        if self._task is not None:
            self._task.cancel()
