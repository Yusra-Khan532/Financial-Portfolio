"""finlit/memtrim.py (23 Dec 2026, memory headroom, workspace task #912): the website gives its heap's free pages back to the server.

Live, the container's own limit killed the website at 06:35 UTC on 23 Dec, and the next process grew 419 -> 562 MB (RSS+swap) in its first 70 minutes
with no new module, while its snapshots showed glibc's heap +67 MB and pymalloc's arenas +82 MB against only +24 MB in use: freed memory the
allocator kept. What must hold: a trim returns such pages (measured here on a heap full of holes); it changes no value the program holds; it
does nothing where the C library has no malloc_trim; the host watch runs it at its cadence in a worker thread and records the result in every
sample; and nothing about it can stop the watch."""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from finlit import hostwatch as H
from finlit import memtrim
from test_hostwatch_542 import FakeRedis, fake_proc
from waits import until

BACKEND = Path(__file__).resolve().parents[1]
GLIBC = memtrim.malloc_trim() is not None


def run(code: str) -> dict:
    env = {**os.environ, "PYTHONPATH": str(BACKEND), "MALLOC_ARENA_MAX": "2", "MALLOC_MMAP_THRESHOLD_": "131072"}   # as deploy/start.sh sets them
    env.pop("ENVIRONMENT", None)
    out = subprocess.run([sys.executable, "-c", textwrap.dedent(code)], capture_output=True, text=True, env=env, cwd=str(BACKEND), timeout=120)
    assert out.returncode == 0, out.stderr[-3000:]
    return json.loads(out.stdout.strip().splitlines()[-1])


@pytest.mark.skipif(not GLIBC, reason="this C library has no malloc_trim (musl or macOS): there memtrim does nothing, tested below")
def test_a_trim_gives_back_the_free_pages_of_a_heap_full_of_holes_and_keeps_every_value():
    got = run("""
import json
from finlit import memtrim
blocks = [bytearray(b"%06d" % i) * 250 for i in range(80_000)]      # 1.5 KB each, about 115 MB, under the mmap threshold: on the heap
kept = blocks[::20]                                                  # one in twenty stays alive: the freed ones leave holes all over the heap
del blocks
before = memtrim.held_mb()
first = [bytes(k[:6]) for k in kept]
out = memtrim.trim()
after = memtrim.held_mb()
same = [bytes(k[:6]) for k in kept] == first and all(len(k) == 1500 for k in kept)
print(json.dumps({"before": before, "after": after, "out": out, "same": same, "fields": memtrim.fields()}))
""")
    assert got["same"] is True                                         # every live value is untouched
    assert got["out"]["freedMb"] >= 50, got                            # most of the about 109 MB of holes comes back (locally: about 100)
    assert got["before"] - got["after"] >= 50
    assert got["out"]["ms"] < 1000
    assert got["fields"]["trims"] == 1 and got["fields"]["trimFreedMb"] == got["out"]["freedMb"] and got["fields"]["trimTotalMb"] == got["out"]["freedMb"]


def test_without_malloc_trim_nothing_happens_and_nothing_raises(monkeypatch):
    monkeypatch.setitem(memtrim._fn, "f", None)
    monkeypatch.setattr(memtrim, "LAST", {})
    assert memtrim.trim() is None
    assert memtrim.fields() == {}


def test_a_failing_trim_is_skipped(monkeypatch):
    def boom(_):
        raise OSError("no")
    monkeypatch.setitem(memtrim._fn, "f", boom)
    monkeypatch.setattr(memtrim, "LAST", {})
    assert memtrim.trim() is None and memtrim.fields() == {}


def test_the_cadence_setting():
    assert memtrim.every_s({}) == 300
    assert memtrim.every_s({"MALLOC_TRIM_EVERY_S": "0"}) == 0
    assert memtrim.every_s({"MALLOC_TRIM_EVERY_S": "-5"}) == 0
    assert memtrim.every_s({"MALLOC_TRIM_EVERY_S": "10"}) == 60            # never more often than once a minute
    assert memtrim.every_s({"MALLOC_TRIM_EVERY_S": "900"}) == 900
    assert memtrim.every_s({"MALLOC_TRIM_EVERY_S": "soon"}) == 300
    assert memtrim.every_s({"MALLOC_TRIM_EVERY_S": " "}) == 300


def test_held_memory_reads_rss_plus_swap(tmp_path):
    p = tmp_path / "status"
    p.write_text("Name:\tpython\nVmRSS:\t  409600 kB\nVmSwap:\t  102400 kB\n")
    assert memtrim.held_mb(str(p)) == 500.0
    p.write_text("Name:\tpython\nVmRSS:\t  1024 kB\n")
    assert memtrim.held_mb(str(p)) == 1.0
    assert memtrim.held_mb(str(tmp_path / "missing")) is None


def test_the_watch_trims_at_its_cadence_in_a_thread_and_a_failure_never_ends_it(tmp_path, monkeypatch):
    fake_proc(tmp_path, pswpin=0, total=100, iowait=0, steal=0)
    calls = []
    main = __import__("threading").get_ident()

    def fake_trim():
        calls.append(__import__("threading").get_ident())
        if len(calls) == 2:
            raise RuntimeError("a bad trim")       # the watch must go on
        return {"freedMb": 1.0, "ms": 0.1, "at": 0}

    monkeypatch.setattr(H.memtrim, "every_s", lambda: 0.02)     # with interval 0.01: every second sample
    monkeypatch.setattr(H.memtrim, "trim", fake_trim)

    async def go(r):
        t = asyncio.create_task(H.run(r, H.HostSampler(str(tmp_path)), interval=0.01))
        await until(lambda: len(calls) >= 3 or t.done(), what="three trims")
        assert len(calls) >= 3 and not t.done()
        assert r.tries >= 2 * len(calls) - 1                     # one trim every second sample, never one per sample
        t.cancel()

    asyncio.run(go(FakeRedis()))
    assert all(c != main for c in calls)                         # always in a worker thread, never on the event loop's thread


def test_with_the_setting_off_the_watch_never_trims(tmp_path, monkeypatch):
    fake_proc(tmp_path, pswpin=0, total=100, iowait=0, steal=0)
    calls = []
    monkeypatch.setattr(H.memtrim, "every_s", lambda: 0)
    monkeypatch.setattr(H.memtrim, "trim", lambda: calls.append(1))

    async def go(r):
        t = asyncio.create_task(H.run(r, H.HostSampler(str(tmp_path)), interval=0.01))
        await until(lambda: r.tries >= 5 or t.done(), what="five samples")
        t.cancel()

    asyncio.run(go(FakeRedis()))
    assert calls == []


def test_the_website_sample_carries_the_last_trim(monkeypatch):
    monkeypatch.setattr(memtrim, "LAST", {"freedMb": 42.5, "ms": 12.0, "at": 0})
    monkeypatch.setattr(memtrim, "TOTAL", {"mb": 120.0, "n": 3})
    s = H.HostSampler()                                          # the real /proc: the website's own sample
    got = s.sample()
    assert got["trimFreedMb"] == 42.5 and got["trimMs"] == 12.0 and got["trimTotalMb"] == 120.0 and got["trims"] == 3
