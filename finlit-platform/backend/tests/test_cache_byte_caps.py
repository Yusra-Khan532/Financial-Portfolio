"""Byte caps on the website caches that grow with distinct requests (finlit/bytecap.py, 22 Dec 2026, memory headroom; the launch rule: no web cache
may grow with distinct requests without both an entry cap and a byte cap).

  * the shared Budget evicts oldest-first until the total fits, never the entry just stored, forgets entries the cache dropped itself, and reads
    CACHE_CAP_<NAME>_MB with a safe default;
  * dealsapi (16 MB): many distinct pages stay under the cap, the oldest go first, the newest is served, a background rebuild's new size counts;
  * advanced/table (16 MB): many distinct charts stay under the cap, least recently used first, a hit still served from memory;
  * p2_traits (8 MB): the cap is set and every stored body is recorded (the route needs a database: its wiring is checked in the source)."""
import asyncio
import time
from collections import OrderedDict
from pathlib import Path

import pytest

from finlit import bytecap

BACKEND = Path(__file__).resolve().parents[1]


def test_budget_evicts_oldest_first_and_never_the_new_entry():
    b = bytecap.Budget("unit_test", 1)
    b.cap = 100
    cache: dict = {}
    for i in range(5):
        cache[f"k{i}"] = "x"
        b.record(cache, f"k{i}", 30)
    assert list(cache) == ["k2", "k3", "k4"] and b.total() == 90 and b.evicted == 2
    cache["big"] = "y"
    b.record(cache, "big", 500)                         # bigger than the whole cap: everything else goes, the new entry stays
    assert list(cache) == ["big"] and b.total() == 500


def test_budget_forgets_what_the_cache_dropped_itself_and_follows_an_order():
    b = bytecap.Budget("unit_test", 1)
    b.cap = 100
    cache = {"a": 1, "b": 2, "c": 3}
    for k in cache:
        b.sizes[k] = 40
    cache.clear()                                       # the cache's own count cap or reset
    cache["d"] = 4
    b.record(cache, "d", 40)
    assert b.sizes == {"d": 40}
    stamps = {"d": 5.0, "e": 1.0, "f": 3.0}
    for k in ("e", "f"):
        cache[k] = 0
        b.sizes[k] = 40
    b.trim(cache, order=lambda k: stamps[k])            # oldest by time: e (1.0) goes first
    assert "e" not in cache and set(cache) == {"d", "f"}


def test_caps_come_from_the_environment_with_safe_defaults(monkeypatch):
    monkeypatch.delenv("CACHE_CAP_DEALS_MB", raising=False)
    assert bytecap.cap_mb("deals", 16) == 16
    monkeypatch.setenv("CACHE_CAP_DEALS_MB", "4")
    assert bytecap.Budget("deals", 16).cap == 4 * bytecap.MB
    for bad in ("0", "-3", "lots"):
        monkeypatch.setenv("CACHE_CAP_DEALS_MB", bad)
        assert bytecap.cap_mb("deals", 16) == 16


def test_the_three_caches_have_their_caps():
    from finlit import dealsapi, p2_traits
    from finlit.advanced import table
    assert dealsapi._budget.cap == 16 * bytecap.MB and table._budget.cap == 16 * bytecap.MB and p2_traits._budget.cap == 8 * bytecap.MB


def test_deals_many_distinct_pages_stay_under_the_cap(monkeypatch):
    from finlit import dealsapi
    dealsapi.reset()
    monkeypatch.setattr(dealsapi._budget, "cap", 1 * bytecap.MB)

    async def scenario():
        for i in range(40):                             # 40 distinct filters, about 100 KB each: 4 MB unbounded
            body = await dealsapi.cached(("list", i), lambda i=i: _rows(i))
            assert body.startswith('{"rows"')
            await asyncio.sleep(0)
        assert dealsapi._budget.total() <= 1 * bytecap.MB and ("list", 39) in dealsapi._cache and ("list", 0) not in dealsapi._cache
        assert len(dealsapi._cache) < 40
    asyncio.run(scenario())
    dealsapi.reset()


async def _rows(i):
    return {"rows": ["d" * 100] * 1000, "i": i}


def test_deals_a_background_rebuild_counts_its_new_size(monkeypatch):
    from finlit import dealsapi
    dealsapi.reset()
    monkeypatch.setattr(dealsapi, "CACHE_TTL_S", 0)

    async def small():
        return {"rows": []}

    async def big():
        return {"rows": ["d" * 1000] * 50}

    async def scenario():
        await dealsapi.cached(("x",), small)
        before = dealsapi._budget.sizes[("x",)]
        await dealsapi.cached(("x",), big)               # stale: the copy is served and a rebuild starts in the background
        for _ in range(20):
            await asyncio.sleep(0.01)
            if dealsapi._cache[("x",)]["task"] is None and dealsapi._budget.sizes[("x",)] != before:
                break
        assert dealsapi._budget.sizes[("x",)] > before
    asyncio.run(scenario())
    dealsapi.reset()


def test_advanced_tables_many_distinct_charts_stay_under_the_cap(monkeypatch):
    from finlit.advanced import table
    table.reset()
    monkeypatch.setattr(table._budget, "cap", 512 * 1024)
    built = []

    def fake_compute(t, body):
        built.append(body["n"])
        return {"points": [[float(i), float(i)] for i in range(2000)], "n": body["n"]}
    monkeypatch.setattr(table, "_compute", fake_compute)

    class T:
        loaded = time.time()
    for n in range(30):
        table.compute(T, {"n": n, "x": "pe", "y": "roe"})
    assert table._budget.total() <= 512 * 1024 and len(table._cache) < 30
    assert table._norm({"n": 29, "x": "pe", "y": "roe"}) in {k[1] for k in table._cache}       # the newest is kept
    calls = len(built)
    table.compute(T, {"n": 29, "x": "pe", "y": "roe"})                                        # a hit: from memory, not computed again
    assert len(built) == calls
    table.reset()


def test_p2_traits_records_every_stored_body():
    src = (BACKEND / "finlit/p2_traits.py").read_text()
    store = src.index("        _cache[ck] = hit\n")
    assert src.index("_budget.record(_cache, ck, exact_size(hit))", store) - store < 80        # straight after storing it
    assert 'Budget("p2_traits", 8)' in src
