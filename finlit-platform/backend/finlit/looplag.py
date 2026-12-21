"""Task #631 PF1: say in the log when the web process's event loop is blocked, and by what.

The site is served by ONE uvicorn worker (deploy/start.sh). Anything that holds its event loop (CPU work or a blocking call inside a request
or a background task) stalls every page at once: the audit saw 5-11 s first-byte stalls on about 1 load in 8, and on 10 Dec an hour of samples
showed 5-29 s stalls hitting every URL at the same moments, every few minutes. Which code holds the loop can only be seen on the server, so this
watch makes it visible: a coroutine notes the time every 0.25 s, and a small thread checks that note. When the loop has not run for 2 s, the
thread logs one warning with the stack the loop's thread is running at that moment, and one line when the loop is free again with how long it
was held. It reads only the time and the stack; it changes nothing the site does. Off with LOOP_WATCH=0.

11 Dec 2026 (website-wide stalls, the uptime checks): every hold of RECORD seconds or more is also kept, so the team can see stalls without the
server's logs (/api/admin/monitoring, "eventLoop"): when, how long, which route was being answered (its template, e.g. /api/mf/{code}: never the
query string or a member's own values) and the FinLit functions on the loop's stack (file, function and line only: no source text, no values).
The last RECENT_MAX holds are kept in memory and copied to Redis (REDIS_KEY, 7 days), so a restart does not lose them.

`off_loop(name)` is the guard for the known heavy builders (see tests/test_loop_guard_stalls.py): each calls it first, and it refuses (in the tests)
or logs once (on the server) when the builder runs on the event loop's thread instead of a worker thread.
"""
from __future__ import annotations

import asyncio
import contextvars
import json
import logging
import os
import re
import sys
import threading
import time
import traceback
from collections import deque
from typing import Any, Deque, Dict, List, Optional, Tuple

log = logging.getLogger("finlit.looplag")

BEAT = 0.25      # seconds between the loop's notes
WARN = 2.0       # a loop that has not run for this long is reported in the log
RECORD = 0.5     # a hold this long or longer is kept for the admin console
RECENT_MAX = 20
REDIS_KEY = "looplag:recent"
REDIS_KEEP_S = 7 * 86400

# The ASGI scope of the request a task is answering (set by RequestTag). A background task started by a request copies it, so a rebuild names the
# request that started it.
current_scope: contextvars.ContextVar[Optional[dict]] = contextvars.ContextVar("finlit_request_scope", default=None)


class RequestTag:
    """Pure ASGI middleware: remembers which request each task is answering (nothing is read or changed)."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            return await self.app(scope, receive, send)
        token = current_scope.set(scope)
        try:
            await self.app(scope, receive, send)
        finally:
            current_scope.reset(token)


_SAFE_SEGMENT = re.compile(r"^[a-z][a-z\-_.]{0,40}$")


def route_of(scope: Optional[dict]) -> Optional[str]:
    """The route template a request matched (/api/mf/{code}); before routing, the path with every segment that is not a plain lower-case word
    replaced by '*' (no symbol, code, e-mail or token ever shows). Never the query string."""
    if not scope:
        return None
    route = scope.get("route")
    path = getattr(route, "path", None)
    if isinstance(path, str) and path:
        return f"{scope.get('method', 'GET')} {path}"
    raw = str(scope.get("path") or "")
    parts = [p if not p or _SAFE_SEGMENT.match(p) else "*" for p in raw.split("/")]
    return f"{scope.get('method', 'GET')} {'/'.join(parts)[:120]}"


def _where(frame: Any) -> List[str]:
    """The FinLit frames on a stack, innermost first, as 'finlit/api.py:301 build_universe' (no absolute paths, no source text, no values)."""
    out: List[str] = []
    for fr in reversed(traceback.extract_stack(frame, limit=40)):
        fn = fr.filename.replace("\\", "/")
        i = fn.rfind("/finlit/")
        if i < 0:
            continue
        out.append(f"{fn[i + 1:]}:{fr.lineno} {fr.name}")
        if len(out) >= 4:
            break
    return out


class LoopWatch:
    def __init__(self, beat: float = BEAT, warn: float = WARN, record: float = RECORD, redis: Any = None) -> None:
        self.beat, self.warn, self.record = beat, warn, min(record, warn)
        self.last = time.monotonic()
        self.loop_thread: int | None = None
        self.loop: Optional[asyncio.AbstractEventLoop] = None
        self.redis = redis
        self.started_at = time.time()
        self.recent: Deque[Dict[str, Any]] = deque(maxlen=RECENT_MAX)
        self.worst: Optional[Dict[str, Any]] = None
        self._unsaved: List[Dict[str, Any]] = []
        self._held: Optional[Dict[str, Any]] = None
        self._stop = threading.Event()
        self._task: asyncio.Task | None = None
        self._thread: threading.Thread | None = None

    async def _tick(self) -> None:
        while True:
            self.last = time.monotonic()
            if self._unsaved and self.redis is not None:
                rows, self._unsaved = self._unsaved, []
                try:
                    await self.redis.lpush(REDIS_KEY, *[json.dumps(r) for r in rows])
                    await self.redis.ltrim(REDIS_KEY, 0, RECENT_MAX - 1)
                    await self.redis.expire(REDIS_KEY, REDIS_KEEP_S)
                except Exception:   # nosec B110 - the memory copy is still there
                    pass
            await asyncio.sleep(self.beat)

    def _snapshot(self) -> Dict[str, Any]:
        """Which request and which code the loop's thread is running now (read from this watch thread)."""
        frame = sys._current_frames().get(self.loop_thread) if self.loop_thread is not None else None
        scope = None
        try:
            task = asyncio.current_task(self.loop) if self.loop is not None else None
            scope = task.get_context().get(current_scope) if task is not None else None
        except Exception:   # nosec B110 - only the route name is missing
            scope = None
        return {"route": route_of(scope), "where": _where(frame) if frame is not None else []}

    def _watch(self) -> None:
        while not self._stop.wait(self.beat):
            # A watch whose loop has ended (its beat task finished or the loop closed without stop(): a test's app whose shutdown did not run) stops:
            # with no beat its lag only grows, and it reported that as a stall with whatever stack the thread ran next (21 Dec 2026: a second
            # "event loop blocked for 2.9 s" in test_looplag631 on #2042, from an app of an earlier test). On the server the loop lives until shutdown.
            if (self._task is not None and self._task.done()) or (self.loop is not None and self.loop.is_closed()):
                return
            last = self.last
            lag = time.monotonic() - last
            held = self._held
            if held is None and lag >= self.record:
                snap = self._snapshot()
                self._held = held = {"since": last, "route": snap["route"], "where": snap["where"], "warned": False}
            if held is not None and not held["warned"] and lag >= self.warn and last == held["since"]:
                held["warned"] = True
                frame = sys._current_frames().get(self.loop_thread) if self.loop_thread is not None else None
                stack = "".join(traceback.format_stack(frame, limit=14)) if frame is not None else "(stack not available)\n"
                log.warning("event loop blocked for %.1f s so far; it is running:\n%s", lag, stack.rstrip())
            if held is not None and last > held["since"]:
                seconds = last - held["since"]
                if held["warned"]:
                    log.warning("event loop free again after %.1f s", seconds)
                self._note(seconds, held)
                self._held = None

    def _note(self, seconds: float, held: Dict[str, Any]) -> None:
        at = time.time() - (time.monotonic() - held["since"])
        row = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(at)), "seconds": round(seconds, 2), "route": held["route"], "where": held["where"]}
        end, gc_s = GC_WATCH.last
        if gc_s and held["since"] - 0.05 <= end <= held["since"] + seconds + 0.05:
            row["gcSeconds"] = round(gc_s, 2)      # a full garbage collection ran inside this hold
        self.recent.appendleft(row)
        self._unsaved.append(row)
        if self.worst is None or seconds >= self.worst["seconds"]:
            self.worst = row

    def summary(self) -> Dict[str, Any]:
        """For the admin console: the worst hold since this process started and the most recent ones (newest first)."""
        return {"since": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.started_at)), "recordFromSeconds": self.record,
                "worst": self.worst, "recent": list(self.recent)}

    def start(self) -> LoopWatch:
        self.loop_thread = threading.get_ident()
        self.loop = asyncio.get_running_loop()
        self.last = time.monotonic()
        self._task = self.loop.create_task(self._tick())
        self._thread = threading.Thread(target=self._watch, name="loop-watch", daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        if self._task is not None:
            self._task.cancel()


async def recent_from_redis(redis: Any) -> List[Dict[str, Any]]:
    """The holds kept in Redis (newest first), also those from before the last restart."""
    try:
        return [json.loads(x) for x in (await redis.lrange(REDIS_KEY, 0, RECENT_MAX - 1) or [])]
    except Exception:
        return []


# ------------------------------------------------------------------------------------------------ the guard for heavy builders
_warned: set = set()


class OnLoopError(RuntimeError):
    """A known heavy builder ran on the event loop's thread (raised only where LOOP_GUARD=strict, i.e. in the tests)."""


def off_loop(name: str) -> None:
    """Call first in a CPU-heavy builder that must run in a worker thread (asyncio.to_thread). On the event loop's thread it raises in the tests
    (LOOP_GUARD=strict, set by tests/conftest.py) and logs one warning per builder on the server; it never changes what the builder returns."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return      # a worker thread (or no loop at all: a job or a script): fine
    if os.environ.get("LOOP_GUARD") == "strict":
        raise OnLoopError(f"{name} ran on the event loop; run it with asyncio.to_thread")
    if name not in _warned:
        _warned.add(name)
        log.warning("%s ran on the event loop; it should run in a worker thread", name)


# ------------------------------------------------------------------------------------------------ the garbage collector
# 11 Dec 2026 (website-wide stalls): measured locally with live-sized data, once the builders above ran in worker threads the longest remaining holds of
# the loop were Python's full (generation 2) garbage collections: 0.2 to 0.25 s each on a fast machine, with about 400,000 tracked objects, most of
# them made at start (modules, routes, settings) and never freed. A full collection walks every tracked object and stops every thread while it runs;
# on the small server, and with its pages swapped out while the jobs use the memory, it takes far longer. So:
# - after the start-up warm-up, everything alive is moved out of the collector's sight (gc.freeze): it is never walked again. Objects that are
#   frozen are still freed as soon as nothing refers to them (reference counting); only a reference cycle among them would wait for the next unfreeze;
# - every FREEZE_EVERY_S what was made since the last freeze is collected IN FULL and what survives is frozen too, so a full collection only ever
#   walks what was made since (GC_FREEZE=0 switches this off; GC_FREEZE=start keeps only the start-up freeze). 18 Dec 2026 (the server's RAM): this
#   step collected the young generations only (gc.collect(1)) and then froze everything, so a reference cycle that had already reached the oldest
#   generation and become garbage was frozen with the rest and kept until the next daily unfreeze: the website grew to about 870 MB in a day.
#   Measured locally (six steps, cycles in the oldest generation): 44 MB kept with collect(1), 2 MB with a full collection, which takes about 4 ms
#   because frozen objects are never walked;
# - once a day, in the quiet hours (UNFREEZE_IST), it is unfrozen, collected once in full and frozen again, so a reference cycle among old objects
#   is freed at a time nobody is waiting (one full collection a day instead of one every few minutes);
# - every full collection of 0.1 s or more is timed and kept (gc.callbacks), so the admin console shows whether a stall was the collector.
import gc  # noqa: E402

FREEZE_EVERY_S = 600
UNFREEZE_IST = (2, 30, 4, 0)     # 02:30 to 04:00 IST: no market, the fewest visitors
GC_RECORD_S = 0.1


class GcWatch:
    def __init__(self) -> None:
        self.recent: Deque[Dict[str, Any]] = deque(maxlen=RECENT_MAX)
        self.worst: Optional[Dict[str, Any]] = None
        self.full_runs = 0
        self.frozen_at_start = 0
        self.last_unfreeze: Optional[str] = None
        self.last: Tuple[float, float] = (0.0, 0.0)      # (monotonic end, seconds) of the newest full collection
        self._t0: Optional[float] = None

    def callback(self, phase: str, info: Dict[str, Any]) -> None:
        if info.get("generation") != 2:
            return
        if phase == "start":
            self._t0 = time.perf_counter()
            return
        if self._t0 is None:
            return
        seconds, self._t0 = time.perf_counter() - self._t0, None
        self.full_runs += 1
        self.last = (time.monotonic(), seconds)
        if seconds >= GC_RECORD_S:
            row = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "seconds": round(seconds, 3), "collected": info.get("collected")}
            self.recent.appendleft(row)
            if self.worst is None or seconds >= self.worst["seconds"]:
                self.worst = row

    def summary(self) -> Dict[str, Any]:
        return {"fullCollections": self.full_runs, "worstFull": self.worst, "recentFull": list(self.recent), "frozen": gc.get_freeze_count(),
                "frozenAtStart": self.frozen_at_start, "thresholds": list(gc.get_threshold()), "lastUnfreeze": self.last_unfreeze,
                "mode": os.environ.get("GC_FREEZE", "on")}


GC_WATCH = GcWatch()


def gc_watch_install() -> None:
    if GC_WATCH.callback not in gc.callbacks:
        gc.callbacks.append(GC_WATCH.callback)


def freeze_after_start() -> int:
    """Called once the start-up warm-up is done: what is alive now is moved out of the collector's sight. Returns the frozen count."""
    if os.environ.get("GC_FREEZE", "on") == "0":
        return 0
    gc.collect()      # once, at start, so start-up garbage is freed first instead of being frozen
    gc.freeze()
    GC_WATCH.frozen_at_start = gc.get_freeze_count()
    return GC_WATCH.frozen_at_start


def _ist_minutes(now: Optional[float] = None) -> int:
    t = time.gmtime((now if now is not None else time.time()) + 5.5 * 3600)
    return t.tm_hour * 60 + t.tm_min


def freeze_step(now: Optional[float] = None) -> str:
    """One maintenance step (every FREEZE_EVERY_S): 'unfrozen' once a day in the quiet hours, else 'frozen' (survivors of the collector's own runs
    join the frozen set), or 'off'."""
    mode = os.environ.get("GC_FREEZE", "on")
    if mode in ("0", "start"):
        return "off"
    lo = UNFREEZE_IST[0] * 60 + UNFREEZE_IST[1]
    hi = UNFREEZE_IST[2] * 60 + UNFREEZE_IST[3]
    if lo <= _ist_minutes(now) < hi:
        today = time.strftime("%Y-%m-%d", time.gmtime((now or time.time()) + 5.5 * 3600))
        if GC_WATCH.last_unfreeze != today:
            gc.unfreeze()
            gc.collect()
            gc.freeze()
            GC_WATCH.last_unfreeze = today
            return "unfrozen"
    gc.collect()      # in full, but only over what is not frozen (made in the last FREEZE_EVERY_S): short; garbage cycles are never frozen
    gc.freeze()
    return "frozen"


async def freeze_maintainer() -> None:
    while True:
        await asyncio.sleep(FREEZE_EVERY_S)
        try:
            freeze_step()
        except Exception:   # nosec B110 - the collector keeps its default behaviour
            pass
