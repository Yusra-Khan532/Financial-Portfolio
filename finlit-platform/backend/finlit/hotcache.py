"""A short-lived in-memory cache for the busiest public answers (9 Dec 2026).

Every visit to the Markets page or the dashboard asked the database again for the same public lists (the news feed, the IPO calendar), and while the
background jobs kept the database busy each of those small reads waited its turn: 1 to 6 seconds for the five newest news items. Answers that are the
same for every visitor are now kept in the website process for a few seconds:

- one database read per answer per `ttl`, however many visitors ask (and the first visitors after it ends share ONE read: the others wait for it
  instead of each asking the database);
- held in memory, not Redis: the website runs one process (deploy/start.sh, --workers 1), and a busy Redis would only move the wait;
- never a wait at the edge of `ttl`: for `stale` seconds more the old answer is served at once while ONE fresh read runs in the background (the
  same idea as the browser's stale-while-revalidate), so no visitor waits for the database once a list has been read;
- small: at most MAX_ITEMS answers, the oldest dropped first;
- an administrator's change to the list empties that list's entries at once (`drop`), so an added IPO or news item shows on the next visit.

A failed build is never cached: the error goes to the caller as before and the next visit tries again.

Data versions (14 Dec 2026, task #728, "keep the slow data answers ready"): the jobs run in their own container, so a job cannot empty this process's
memory. A job that rewrites a dataset bumps a small counter in Redis instead (`bump_version`); the website reads it (a few bytes) with every request
for that dataset and puts it in the cache key (`version`), so the first visit after a job's run builds the new answer and the old one is dropped.
When Redis cannot be read the key says so ("?") and the answer still ends after its ttl.

A kept answer is bytes, or an object nobody changes after it is built (a caller that adds to it copies it first).
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections import OrderedDict
from typing import Awaitable, Callable, Dict, Optional, Tuple

MAX_ITEMS = 512
VERSION_PREFIX = "hot:ver:"   # + a dataset name: the counter a job bumps when it has rewritten that dataset
log = logging.getLogger("finlit.hotcache")


class HotCache:
    def __init__(self, max_items: int = MAX_ITEMS, clock: Callable[[], float] = time.monotonic) -> None:
        self._items: "OrderedDict[str, Tuple[float, float, bytes]]" = OrderedDict()   # key -> (fresh until, usable until, body)
        self._locks: Dict[str, asyncio.Lock] = {}
        self._refreshing: Dict[str, "asyncio.Task[None]"] = {}
        self._max, self._clock = max_items, clock
        self.hits = self.misses = self.stale_hits = 0
        self._gen = 0   # bumped by drop() and clear(): a read that began before an administrator's change is not kept after it
        self._seen: Dict[str, str] = {}   # dataset -> the data version this process last read for it

    def _lookup(self, key: str) -> Tuple[Optional[bytes], bool]:
        """(body, fresh): the body while it is usable, and whether it is still inside its ttl."""
        hit = self._items.get(key)
        if hit is None:
            return None, False
        now = self._clock()
        if hit[1] <= now:
            self._items.pop(key, None)
            return None, False
        self._items.move_to_end(key)
        return hit[2], hit[0] > now

    def peek(self, key: str, stale: bool = False) -> Optional[bytes]:
        """The kept answer while it is fresh (`stale`: while it is usable at all), or None. Never builds."""
        body, fresh = self._lookup(key)
        return body if fresh or stale else None

    def _store(self, key: str, ttl: float, stale: float, body: bytes, gen: int) -> None:
        if gen != self._gen:
            return
        now = self._clock()
        self._items[key] = (now + ttl, now + ttl + max(0.0, stale), body)
        self._items.move_to_end(key)
        while len(self._items) > self._max:
            self._items.popitem(last=False)

    def _refresh(self, key: str, ttl: float, stale: float, build: Callable[[], Awaitable[bytes]]) -> None:
        if key in self._refreshing:
            return

        gen = self._gen

        async def run() -> None:
            try:
                self._store(key, ttl, stale, await build(), gen)
            except Exception:   # nosec B110 - the old answer stays until it is no longer usable; the next visit after that reads again and sees the error
                pass
            finally:
                self._refreshing.pop(key, None)
        self._refreshing[key] = asyncio.get_running_loop().create_task(run())

    async def get(self, key: str, ttl: float, build: Callable[[], Awaitable[bytes]], stale: float = 0.0) -> bytes:
        """The cached answer for `key`, or `build()`'s, kept for `ttl` seconds (then served `stale` seconds more while one background read refreshes it).
        Concurrent callers of one key share one build."""
        body, fresh = self._lookup(key)
        if body is not None:
            if fresh:
                self.hits += 1
            else:
                self.stale_hits += 1
                self._refresh(key, ttl, stale, build)
            return body
        lock = self._locks.setdefault(key, asyncio.Lock())
        try:
            async with lock:
                body = self.peek(key)          # another caller built it while this one waited
                if body is not None:
                    self.hits += 1
                    return body
                self.misses += 1
                gen = self._gen
                body = await build()
                self._store(key, ttl, stale, body, gen)
                return body
        finally:
            if not lock.locked() and self._locks.get(key) is lock:
                self._locks.pop(key, None)

    def clear(self) -> None:
        """Forgets everything (a new app start: its database may not be the one the answers came from)."""
        self._items.clear()
        self._seen.clear()
        self._gen += 1

    async def version(self, redis, name: str) -> str:
        """The data version of dataset `name` (bumped by the job that writes it), for the cache key. When it changed since this process last read it,
        every answer kept under `name + ":"` goes at once (they were built from the data before the job's run). "?" when Redis cannot be read."""
        try:
            raw = await redis.get(VERSION_PREFIX + name)
        except Exception:   # Redis unreachable: the answer is still kept only for its ttl
            return "?"
        v = raw.decode() if isinstance(raw, bytes) else str(raw or "0")
        seen = self._seen.get(name)
        if seen is not None and seen != v:
            self.drop(name + ":")
        self._seen[name] = v
        return v

    def drop(self, prefix: str) -> int:
        """Forgets every answer whose key starts with `prefix` (an administrator changed that list). Returns how many went."""
        self._gen += 1
        gone = [k for k in self._items if k.startswith(prefix)]
        for k in gone:
            self._items.pop(k, None)
        return len(gone)


CACHE = HotCache()

FEED_TTL = 20.0    # seconds: news and filings arrive every few minutes; the page already lets the browser keep an answer 60 s
IPOS_TTL = 60.0    # the IPO calendar changes a few times a day (the browser keeps it 120 s)
FEED_STALE = 120.0  # an answer older than its ttl is still served at once for this long while a fresh read runs (the page itself allows 300 s)
IPOS_STALE = 300.0


async def bump_version(store, name: str) -> None:
    """A job rewrote dataset `name`: the website's kept answers built from it are not served again (their key held the old version)."""
    try:
        await store.redis.incr(VERSION_PREFIX + name)
    except Exception:
        log.warning("data version of %s not bumped: the website's copy ends after its ttl", name)


def query_key(prefix: str, items) -> str:
    """A cache key from a path prefix and the request's query parameters, in a fixed order (?a=1&b=2 and ?b=2&a=1 are one answer)."""
    return prefix + "?" + "&".join(f"{k}={v}" for k, v in sorted(items))
