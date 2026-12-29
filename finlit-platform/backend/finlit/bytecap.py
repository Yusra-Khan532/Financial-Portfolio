"""A byte budget for the website's in-memory caches (22 Dec 2026, memory headroom; the coordinator's launch rule: no web cache may grow with
distinct requests without both an entry cap and a byte cap).

Three caches grow with the distinct requests visitors send and were capped by count only: the deals pages (dealsapi, 300 bodies), the advanced
charts' tables (advanced/table, 256 results) and the superinvestor traits (p2_traits, 400 bodies). A count cap says nothing about size: 300 large
pages could take far more memory than 300 small ones. Each now also keeps a byte budget: the size of every entry is recorded when it is stored
(exactly for text and bytes, sys.getsizeof; with webmem.approx_size's estimate for nested results), and once the total passes the cap the oldest
entries go first, never the one just stored. The defaults (deals 16 MB, advanced 16 MB, traits 8 MB) are safe without measuring and generous
for today's traffic; CACHE_CAP_<NAME>_MB overrides each, and #2072's exact sizes tune them. Tested: tests/test_cache_byte_caps.py."""
from __future__ import annotations

import os
import sys
from typing import Any, Callable, Dict, Hashable, MutableMapping, Optional

MB = 1024 * 1024


def cap_mb(name: str, default_mb: float) -> float:
    try:
        v = float(os.environ.get(f"CACHE_CAP_{name.upper()}_MB", default_mb))
        return v if v > 0 else default_mb
    except ValueError:
        return default_mb


def exact_size(value: Any) -> int:
    """Text and bytes: their real size in memory."""
    return sys.getsizeof(value)


def estimated_size(value: Any) -> int:
    """Nested results: webmem's sampling estimate (the hourly holders use the same one)."""
    from .webmem import approx_size
    return approx_size(value)


class Budget:
    """The bytes each key of one cache takes, and the eviction oldest-first past the cap. The cache itself stays a plain dict (or OrderedDict)."""

    def __init__(self, name: str, default_mb: float):
        self.name = name
        self.cap = int(cap_mb(name, default_mb) * MB)
        self.sizes: Dict[Hashable, int] = {}
        self.evicted = 0

    def total(self) -> int:
        return sum(self.sizes.values())

    def record(self, cache: MutableMapping, key: Hashable, nbytes: int, order: Optional[Callable[[Hashable], Any]] = None) -> None:
        """`key` (already in `cache`) takes `nbytes`; then trim the oldest entries until the total fits, never `key` itself."""
        self.sizes[key] = int(nbytes)
        self.trim(cache, keep=key, order=order)

    def trim(self, cache: MutableMapping, keep: Optional[Hashable] = None, order: Optional[Callable[[Hashable], Any]] = None) -> None:
        for k in [k for k in self.sizes if k not in cache]:          # entries the cache dropped by itself (count cap, clear, reset)
            del self.sizes[k]
        total = self.total()
        if total <= self.cap:
            return
        keys = sorted(cache, key=order) if order is not None else list(cache)   # oldest first: insertion (or LRU) order, or `order`
        for k in keys:
            if total <= self.cap:
                break
            if k == keep:
                continue
            total -= self.sizes.pop(k, 0)
            cache.pop(k, None)
            self.evicted += 1

    def clear(self) -> None:
        self.sizes.clear()
