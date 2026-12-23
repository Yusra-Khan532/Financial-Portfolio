"""Give the website's freed heap back to the server (23 Dec 2026, memory headroom on the 2 GB server, workspace task #912).

What was seen live: the container's own limit killed the website at 06:35:28 UTC on 23 Dec (dmesg: oom-kill, constraint MEMCG, the website's
python with 468 MB of anonymous memory in RAM and its swap at the cap). The process that followed grew from 419 MB (RSS+swap, 10 min) to 562 MB
(70 min) with no heavy library loaded and 1,451 -> 1,453 modules, then held at 561-562 MB until a member's portfolio visit loaded numpy, pandas,
scipy and the Anthropic SDK at 84 min (657 MB within the minute). Between its 10 and 70 minute snapshots, glibc's heap grew 138 -> 206 MB and
Python's pymalloc arenas 251 -> 333 MB, while the bytes in use grew only 224 -> 248 MB and the tracked objects about 7 MB: memory freed by the
program and held by the allocator, not data kept.

glibc keeps freed chunks in the middle of the heap for reuse; only the very top is ever returned on its own. malloc_trim(0) returns every free
page anywhere in the heap (madvise), and those pages, in RAM or in swap, are given back. Measured locally on a heap of 250 MB with 1 block in 20
kept: RSS 265 -> 68 MB in 17 ms. The website calls it every few minutes from the host watch's minute loop, in a worker thread (ctypes releases
the GIL). It never changes a value the program holds: only pages no object uses are returned. Where the C library has no malloc_trim (musl, macOS),
it does nothing.

MALLOC_TRIM_EVERY_S: seconds between two trims (default 300; 0 turns it off; at least 60). Every host sample carries the last trim's result
(trimFreedMb, trimMs) and the total since the start (trimTotalMb), so the effect is measured live in /api/jobs/status."""
from __future__ import annotations

import ctypes
import logging
import os
import threading
import time
from typing import Any, Callable, Dict, Optional

DEFAULT_EVERY_S = 300
MIN_EVERY_S = 60
_fn: Dict[str, Any] = {}
LAST: Dict[str, Any] = {}
TOTAL = {"mb": 0.0, "n": 0}


def every_s(env: Optional[Dict[str, str]] = None) -> int:
    """Seconds between two trims: MALLOC_TRIM_EVERY_S, 0 for off, otherwise at least a minute; anything unreadable gives the default."""
    raw = (os.environ if env is None else env).get("MALLOC_TRIM_EVERY_S", "")
    try:
        v = int(str(raw).strip()) if str(raw).strip() else DEFAULT_EVERY_S
    except ValueError:
        return DEFAULT_EVERY_S
    if v <= 0:
        return 0
    return max(v, MIN_EVERY_S)


def malloc_trim() -> Optional[Callable[[int], int]]:
    """glibc's malloc_trim, or None where the C library has none (looked up once)."""
    if "f" not in _fn:
        try:
            f = ctypes.CDLL(None).malloc_trim
            f.argtypes, f.restype = [ctypes.c_size_t], ctypes.c_int
            _fn["f"] = f
        except (OSError, AttributeError):
            _fn["f"] = None
    return _fn["f"]


def held_mb(status_path: str = "/proc/self/status") -> Optional[float]:
    """This process's memory in RAM plus swap (VmRSS + VmSwap), MB; None where /proc cannot be read."""
    try:
        with open(status_path, encoding="ascii", errors="replace") as fh:
            kb = {k: int(v.split()[0]) for k, _, v in (line.partition(":") for line in fh) if k in ("VmRSS", "VmSwap") and v.strip()}
    except (OSError, ValueError):
        return None
    if "VmRSS" not in kb:
        return None
    return (kb["VmRSS"] + kb.get("VmSwap", 0)) / 1024.0


def trim() -> Optional[Dict[str, Any]]:
    """Return the heap's free pages to the server. {"freedMb", "ms", "at"}, or None where there is no malloc_trim. Never raises."""
    f = malloc_trim()
    if f is None:
        return None
    try:
        before = held_mb()
        t0 = time.perf_counter()
        f(0)
        ms = (time.perf_counter() - t0) * 1000
        after = held_mb()
    except Exception:   # noqa: BLE001  # nosec B110 - a trim that fails is skipped; the website goes on
        return None
    freed = round(max((before or 0.0) - (after or 0.0), 0.0), 1) if before is not None and after is not None else None
    out = {"freedMb": freed, "ms": round(ms, 1), "at": time.time()}
    LAST.clear()
    LAST.update(out)
    TOTAL["n"] += 1
    TOTAL["mb"] = round(TOTAL["mb"] + (freed or 0.0), 1)
    return out


def fields() -> Dict[str, Any]:
    """For the host sample: the last trim's result and the total since the start (nothing before the first trim)."""
    if not LAST:
        return {}
    return {"trimFreedMb": LAST.get("freedMb"), "trimMs": LAST.get("ms"), "trimTotalMb": TOTAL["mb"], "trims": TOTAL["n"]}


def start_background(label: str, every: Optional[float] = None, log: Optional[logging.Logger] = None,
                     stop: Optional[threading.Event] = None) -> Optional[threading.Thread]:
    """For a long-running process with no host watch: the job supervisor and the jobs container's two never-ending loops (drain-queue,
    refresh-commodities; 23 Dec 2026). A daemon thread trims every MALLOC_TRIM_EVERY_S and logs what came back ("memtrim <label>: ..."), every time
    at least 1 MB did and otherwise once every 12 trims, so `docker compose logs jobs | grep memtrim` shows the effect. Nothing when the setting
    is 0 or the C library has no malloc_trim. A daemon thread never keeps the process alive and never touches a job."""
    every = every_s() if every is None else every
    if not every or malloc_trim() is None:
        return None
    log = log or logging.getLogger("finlit.memtrim")
    stop = stop or threading.Event()   # set() ends the thread at its next wake-up (tests; the processes themselves never stop it)

    def loop() -> None:
        n = 0
        while not stop.wait(every):
            out = trim()
            n += 1
            if out is not None and ((out.get("freedMb") or 0) >= 1 or n % 12 == 0):
                held = held_mb()
                log.info("memtrim %s: freed %s MB in %s ms (total %s MB over %s trims); holds %s MB in RAM+swap", label, out.get("freedMb"), out.get("ms"),
                         TOTAL["mb"], TOTAL["n"], round(held, 1) if held is not None else None)

    t = threading.Thread(target=loop, name=f"memtrim-{label}", daemon=True)
    t.stop = stop   # type: ignore[attr-defined]
    t.start()
    return t
