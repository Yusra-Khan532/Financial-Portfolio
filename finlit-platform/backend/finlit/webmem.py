"""The website process's own memory, and what in it holds the most (18 Dec 2026, the server's RAM).

On 18 Dec 2026 the website container had grown to about 870 MB (its whole 500 MB ceiling plus 500 MB of swap, of which about 434 MB was the
process's own memory) after about 12 hours up, while a fresh start needs 134 MB (#1730, #1733). The whole server swapped all day and every page waited
for the disk. The growth is the website's own in-memory data, and nothing showed which: this module makes it visible, reading only.

- process(): the figures added to every hostwatch sample (one a minute): the process's resident and swapped memory (/proc/self/status), its
  container's memory and swap (cgroup v2 files, read inside the container), the anonymous part (data, not files), Python's allocated blocks
  (thousands; Python objects alone, so a rise there and not in Python blocks means native memory such as arrays or the allocator) and minutes
  since the process started.
- holders(): once an hour, every module-level container and plain object in FinLit's own modules (dicts, lists, sets, deques, lru caches and
  objects of FinLit classes), each sized by sampling a few entries to three levels and scaling by its length: an estimate to RANK them, not an
  exact figure. The biggest HOLDERS_TOP are kept with their code names (module.name), the last HOLDERS_KEEP snapshots in Redis, so two
  snapshots hours apart show which one grows. Code names only: never a key, a value, a member or an address.
- census() (since the first live readings of 18 Dec 2026): the module holders added up to about 70 MB while the process held 300 to 580 MB
  ten minutes after a start, so each hourly snapshot also counts every object the garbage collector tracks by type (module.class), and the
  holders scan also looks into the website's app.state (watch_root). Type names and counts only.
"""
from __future__ import annotations

import itertools
import json
import logging
import sys
import time
from collections import deque
from types import ModuleType
from typing import Any, Dict, List, Optional

log = logging.getLogger("finlit.webmem")

STARTED = time.time()        # this module is imported when the website starts (hostwatch), so this is the process's start to within seconds
CGROUP = "/sys/fs/cgroup"
PROC_SELF = "/proc/self"
HOLDERS_KEY = "hostwatch:holders"
HOLDERS_KEEP = 48            # two days of hourly snapshots
HOLDERS_TOP = 12
SAMPLE_N = 8                 # entries looked at per container and level (8 x 3 levels: about 30 ms for the whole website, measured)
DEPTH = 3
CENSUS_TOP = 15
CENSUS_SAMPLE = 200
MB = 1048576.0


def _read(path: str) -> Optional[str]:
    try:
        with open(path, "r", encoding="ascii", errors="replace") as fh:
            return fh.read()
    except OSError:
        return None


def _int(text: Optional[str]) -> Optional[int]:
    try:
        return int((text or "").split()[0])
    except (ValueError, IndexError):
        return None


def process(proc_self: str = PROC_SELF, cgroup: str = CGROUP, now: Optional[float] = None) -> Dict[str, Any]:
    """webRssMb, webSwapMb (the website process), webCgMb, webCgSwapMb, webAnonMb, webCgMaxMb, webCgSwapMaxMb, webCgLowMb, webLowEvents (its container), pyBlocksK,
    webUpMin. A figure that cannot be read is left out."""
    out: Dict[str, Any] = {}
    for line in (_read(f"{proc_self}/status") or "").splitlines():
        for key, name in (("VmRSS:", "webRssMb"), ("VmSwap:", "webSwapMb")):
            if line.startswith(key):
                v = _int(line[len(key):])
                if v is not None:
                    out[name] = round(v / 1024)
    cur = _int(_read(f"{cgroup}/memory.current"))
    if cur is not None:
        out["webCgMb"] = round(cur / MB)
    swp = _int(_read(f"{cgroup}/memory.swap.current"))
    if swp is not None:
        out["webCgSwapMb"] = round(swp / MB)
    for name, key in (("memory.max", "webCgMaxMb"), ("memory.swap.max", "webCgSwapMaxMb")):   # the container's real ceilings ("max" = none: left out)
        lim = _int(_read(f"{cgroup}/{name}"))
        if lim is not None:
            out[key] = round(lim / MB)
    low = _int(_read(f"{cgroup}/memory.low"))       # the protection deploy/aws/web-protect.sh sets (24 Dec 2026); 0 when none
    if low is not None:
        out["webCgLowMb"] = round(low / MB)
    for line in (_read(f"{cgroup}/memory.events") or "").splitlines():
        if line.startswith("low "):                   # how often the kernel had to reclaim below that protection
            v = _int(line[4:])
            if v is not None:
                out["webLowEvents"] = v
            break
    for line in (_read(f"{cgroup}/memory.stat") or "").splitlines():
        if line.startswith("anon "):
            v = _int(line[5:])
            if v is not None:
                out["webAnonMb"] = round(v / MB)
            break
    out["pyBlocksK"] = round(sys.getallocatedblocks() / 1000)
    out["webUpMin"] = round(((time.time() if now is None else now) - STARTED) / 60)
    return out


_SKIP_TYPES = (str, bytes, bytearray, int, float, bool, type(None))


def approx_size(obj: Any, depth: int = DEPTH) -> int:
    """Bytes of obj and what it holds, estimated: SAMPLE_N entries per level, scaled by the length. Arrays count their buffer (nbytes)."""
    if isinstance(obj, ModuleType):     # never read (a lazily named module would load)
        return 0
    try:
        size = sys.getsizeof(obj)
    except TypeError:
        size = 64
    nbytes = getattr(obj, "nbytes", None)
    if isinstance(nbytes, int) and type(obj).__name__ in ("ndarray", "Series", "DataFrame", "Index"):
        return size + nbytes
    if depth <= 0 or isinstance(obj, _SKIP_TYPES):
        return size
    try:
        if isinstance(obj, dict):
            n = len(obj)
            items = list(itertools.islice(obj.items(), SAMPLE_N))
            sub = sum(approx_size(k, depth - 1) + approx_size(v, depth - 1) for k, v in items)
        elif isinstance(obj, (list, tuple, set, frozenset, deque)):
            n = len(obj)
            items = list(itertools.islice(iter(obj), SAMPLE_N))
            sub = sum(approx_size(v, depth - 1) for v in items)
        elif hasattr(obj, "__dict__") and type(obj).__module__.startswith("finlit"):
            return size + approx_size(vars(obj), depth)
        else:
            return size
    except RuntimeError:            # changed while read (another thread): counted as its own size only
        return size
    if not items:
        return size
    return size + int(sub * n / len(items))


def _length(v: Any) -> Optional[int]:
    try:
        return len(v)
    except TypeError:
        return None


ROOTS: Dict[str, Any] = {}    # objects outside the modules to look into too, by name (api.py: "app.state"); see watch_root


def watch_root(name: str, obj: Any) -> None:
    """Look into obj's attributes as holders too (the website's app.state is not a module global, so the scan of modules misses it)."""
    ROOTS[name] = obj


def _attrs(obj: Any) -> List[Any]:
    state = getattr(obj, "_state", None)          # starlette's State keeps its attributes in _state
    if isinstance(state, dict):
        return list(state.items())
    try:
        return list(vars(obj).items())
    except TypeError:
        return []


def holders(modules: Optional[Dict[str, Any]] = None, top: int = HOLDERS_TOP, prefix: str = "finlit",
            roots: Optional[Dict[str, Any]] = None, keep: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """The biggest holders of FinLit's modules and of the watched roots: [{"name": "module.attr", "mb": estimate, "n": entries}], biggest
    first; an object of a FinLit class found in a root (the Store, say) is looked into one level more, attribute by attribute."""
    found: List[Dict[str, Any]] = []
    seen: set = set()

    def consider(name: str, attr: str, v: Any, expand: bool = False) -> None:
        if id(v) in seen or attr.startswith("__") or isinstance(v, (ModuleType, type)):
            return                  # a module is never read: one named lazily (finlit/lazymod.py) would load on the first attribute read
        info = getattr(v, "cache_info", None)
        if callable(info) and hasattr(v, "cache_clear"):       # an lru_cache: its entries are not reachable, only their count
            try:
                found.append({"name": name, "mb": None, "n": info().currsize})
            except Exception:   # noqa: BLE001
                pass
            seen.add(id(v))
            return
        plain = type(v).__module__.startswith(prefix) and hasattr(v, "__dict__")
        if expand and plain:
            seen.add(id(v))
            for a, sub in _attrs(v):
                consider(f"{name}.{a}", a, sub)
            return
        if not (isinstance(v, (dict, list, set, frozenset, deque)) or plain):
            return
        seen.add(id(v))
        mb = approx_size(v) / MB
        if mb >= 0.05:
            found.append({"name": name, "mb": round(mb, 1), "n": _length(v)})
            if keep is not None:            # deep_holders(): the objects themselves, to be measured exactly
                keep[name] = v

    mods = sys.modules if modules is None else modules
    for mname, mod in list(mods.items()):
        if not (mname == prefix or mname.startswith(prefix + ".")) or mod is None or mname == __name__:
            continue
        try:
            attrs = list(vars(mod).items())
        except TypeError:
            continue
        for attr, v in attrs:
            consider(f"{mname}.{attr}", attr, v)
    for rname, root in list((ROOTS if roots is None else roots).items()):
        for attr, v in _attrs(root):
            consider(f"{rname}.{attr}", attr, v, expand=True)
    sized = sorted((f for f in found if f["mb"] is not None), key=lambda f: -f["mb"])[:top]
    caches = sorted((f for f in found if f["mb"] is None), key=lambda f: -(f["n"] or 0))[:top]
    return sized + [c for c in caches if (c["n"] or 0) >= 100]


def census(top: int = CENSUS_TOP) -> Dict[str, Any]:
    """Every object the garbage collector tracks (containers and class instances: dicts, lists, records, models), counted by type, with an
    estimated MB from the shallow size of up to CENSUS_SAMPLE of each type (what a type holds is counted under its own types). About 150 ms
    for 3.5 million live blocks, measured; once an hour. Strings, bytes and numbers are not tracked by the collector and are not counted."""
    import gc
    from collections import Counter
    frozen = gc.get_freeze_count()
    if frozen:
        # The website freezes what is alive after its start and every 10 minutes (looplag.py), and gc.get_objects() does not list frozen objects:
        # what was made since is collected first (short: frozen objects are not walked), then, with the collector off, everything is listed and
        # frozen again, so the freeze is as it was and no collection walks the whole heap.
        gc.collect()
        enabled = gc.isenabled()
        gc.disable()
        try:
            gc.unfreeze()
            objs = gc.get_objects()
        finally:
            gc.freeze()
            if enabled:
                gc.enable()
    else:
        objs = gc.get_objects()
    try:
        counts: Counter = Counter(type(o) for o in objs)
        size: Dict[type, List[int]] = {}
        for o in objs:
            t = type(o)
            got = size.setdefault(t, [])
            if len(got) < CENSUS_SAMPLE:
                try:
                    got.append(sys.getsizeof(o))
                except TypeError:
                    pass
        tracked = len(objs)
    finally:
        del objs
    rows = []
    for t, n in counts.most_common(top):
        got = size.get(t) or [0]
        rows.append({"type": f"{t.__module__}.{t.__qualname__}", "n": n, "mb": round(n * (sum(got) / len(got)) / MB, 1)})
    return {"tracked": tracked, "frozen": frozen, "types": rows, "uncollected": len(gc.garbage), "gcCounts": list(gc.get_count())}


def snapshot(now: Optional[float] = None, with_census: bool = True) -> Dict[str, Any]:
    t0 = time.perf_counter()
    top = holders()
    t1 = time.perf_counter()
    objects = census() if with_census else None
    p = process(now=now)
    out = {"t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)), "upMin": p.get("webUpMin"), "rssMb": p.get("webRssMb"),
           "swapMb": p.get("webSwapMb"), "pyBlocksK": p.get("pyBlocksK"), "scanMs": round((t1 - t0) * 1000), "top": top}
    if objects is not None:
        out["objects"] = objects
        out["censusMs"] = round((time.perf_counter() - t1) * 1000)
    out["heavy"] = heavy_loaded()          # 21 Dec 2026: which heavy libraries a feature has loaded since the start (names only)
    out["modules"] = len(sys.modules)
    out["heavyBy"] = heavy_by()            # 22 Dec 2026: the route (template only) and FinLit module that first loaded each one
    out["jumps"] = jumps()                 # 27 Dec 2026: requests that raised the resident memory by JUMP_MB or more (MemJump below)
    try:                                   # where the memory lives (21 Dec 2026): smaps by kind and Python's pools, a few ms
        sm = breakdown()
        if sm is not None:                 # numbers only: /api/jobs/status shows these snapshots publicly, so the mapped files' names stay
            sm.pop("files", None)          # on the admin page (GET /api/admin/memory)
        out["smaps"] = sm
        out["pymalloc"] = pymalloc()
    except Exception:   # noqa: BLE001     # a figure that cannot be read never stops the snapshot
        log.debug("webmem: breakdown failed", exc_info=True)
    return out


async def keep(redis: Any, snap: Dict[str, Any]) -> None:
    await redis.lpush(HOLDERS_KEY, json.dumps(snap, separators=(",", ":")))
    await redis.ltrim(HOLDERS_KEY, 0, HOLDERS_KEEP - 1)


async def recent(redis: Any, n: int = HOLDERS_KEEP) -> List[Dict[str, Any]]:
    try:
        raw = await redis.lrange(HOLDERS_KEY, 0, n - 1) or []
    except Exception:   # noqa: BLE001
        return []
    out = []
    for r in raw:
        try:
            out.append(json.loads(r))
        except (TypeError, ValueError):
            continue
    return out


# ------------------------------------------------------------------ where the process's memory lives (21 Dec 2026, memory headroom)
# On 21 Dec 2026 the website held about 800 MB (434 MiB in RAM against its 500 MiB limit plus about 400 MB in swap) within about 40 minutes of each
# start, while the holders and the census above name well under 100 MB. Nobody knew whether the rest was Python's own small objects, larger Python
# allocations (strings, query results, numpy arrays), native libraries (the ONNX models and their arenas, the tokenizers) or memory the allocator
# keeps after a free. These read-only figures split it, cheaply enough to sit in the hourly snapshot:
#   breakdown(): /proc/self/smaps added up by kind (the heap, anonymous mappings, files mapped in; each RSS plus swap), the 8 biggest anonymous
#     mappings by size and the 8 biggest mapped files by base name (a library or a model file; never a path inside a member's data), plus
#   pymalloc(): Python's small-object pools from sys._debugmallocstats (arenas of 1 MiB each, and the bytes really in use inside them).
# Python's small objects are what pymalloc reports; everything else anonymous is larger Python blocks, numpy, native libraries and the allocator.
# trace() (admin only, on demand, time-limited: finlit/webmem_api.py) adds where NEW Python memory is allocated during a window.
SMAPS_TOP = 8
TRACE_MIN_S = 10
TRACE_MAX_S = 300
TRACE_TOP = 25


def breakdown(proc_self: str = PROC_SELF, top: int = SMAPS_TOP) -> Optional[Dict[str, Any]]:
    """{"heapMb", "anonMb", "fileMb", "stackMb", "swapMb", "mappings", "bigAnonMb": [...], "files": [{"name", "mb"}]} from /proc/self/smaps,
    each mapping counted as its RSS plus its swap; None when smaps cannot be read (not Linux)."""
    text = _read(f"{proc_self}/smaps")
    if not text:
        return None
    kinds = {"heap": 0, "anon": 0, "file": 0, "stack": 0}
    swap_total = 0
    anon_sizes: List[int] = []
    files: Dict[str, int] = {}
    count = 0
    current: Optional[str] = None
    rss = swp = 0

    def close() -> None:
        nonlocal swap_total
        if current is None:
            return
        kb = rss + swp
        swap_total += swp
        if current == "[heap]":
            kinds["heap"] += kb
        elif current.startswith("[stack"):
            kinds["stack"] += kb
        elif current == "" or current.startswith("["):     # anonymous, or the kernel's own small areas ([vdso], [vvar], [anon:...])
            kinds["anon"] += kb
            if current == "":
                anon_sizes.append(kb)
        else:
            kinds["file"] += kb
            name = current.rsplit("/", 1)[-1].replace(" (deleted)", "")
            files[name] = files.get(name, 0) + kb

    for line in text.splitlines():
        head = line.split(None, 5)
        if head and "-" in head[0] and len(head) >= 5 and ":" in head[3]:   # "start-end perms offset dev inode [path]" starts a mapping
            close()
            current = head[5].strip() if len(head) > 5 else ""
            rss = swp = 0
            count += 1
        elif line.startswith("Rss:"):
            rss = _int(line[4:]) or 0
        elif line.startswith("Swap:"):
            swp = _int(line[5:]) or 0
    close()
    mb = lambda kb: round(kb / 1024, 1)   # noqa: E731
    return {"heapMb": mb(kinds["heap"]), "anonMb": mb(kinds["anon"]), "fileMb": mb(kinds["file"]), "stackMb": mb(kinds["stack"]),
            "swapMb": mb(swap_total), "mappings": count,
            "bigAnonMb": [mb(k) for k in sorted(anon_sizes, reverse=True)[:top] if k >= 1024],
            "files": [{"name": n, "mb": mb(k)} for n, k in sorted(files.items(), key=lambda x: -x[1])[:top] if k >= 1024]}


def parse_mallocstats(text: str) -> Optional[Dict[str, float]]:
    """{"arenas", "arenasMb", "usedMb"} from the text sys._debugmallocstats writes; None when the lines are not there."""
    arenas = used = total = None
    for line in text.splitlines():
        if line.startswith("# arenas allocated current"):
            arenas = _int(line.split("=", 1)[1].replace(",", ""))
        elif line.startswith("# bytes in allocated blocks"):
            used = _int(line.split("=", 1)[1].replace(",", ""))
        elif "bytes/arena" in line and "=" in line:
            total = _int(line.split("=", 1)[1].replace(",", ""))
    if arenas is None or used is None:
        return None
    return {"arenas": arenas, "arenasMb": round((total if total is not None else arenas * MB) / MB, 1), "usedMb": round(used / MB, 1)}


def pymalloc() -> Optional[Dict[str, float]]:
    """Python's small-object pools. sys._debugmallocstats writes to the C stderr, so file descriptor 2 is pointed at a temporary file for the
    call (about 2 ms, measured; a line another thread logs in those milliseconds lands in the file and is dropped). None if unavailable."""
    import os
    import tempfile
    fn = getattr(sys, "_debugmallocstats", None)
    if fn is None:
        return None
    try:
        with tempfile.TemporaryFile() as tmp:
            sys.stderr.flush()
            saved = os.dup(2)
            try:
                os.dup2(tmp.fileno(), 2)
                fn()
            finally:
                os.dup2(saved, 2)
                os.close(saved)
            tmp.seek(0)
            return parse_mallocstats(tmp.read().decode("utf-8", "replace"))
    except OSError:
        return None


def memory(proc_self: str = PROC_SELF) -> Dict[str, Any]:
    """The split for the hourly snapshot and the admin page: the process figures, the smaps breakdown and Python's pools."""
    return {"process": process(proc_self=proc_self), "smaps": breakdown(proc_self), "pymalloc": pymalloc()}


def where(filename: str) -> str:
    """A code location without the machine's folders: from finlit/ or site-packages/ on, else the file's base name."""
    f = filename.replace("\\", "/")
    for mark in ("/site-packages/", "/finlit/", "/finlit_technicals/", "/lib/python"):
        i = f.rfind(mark)
        if i >= 0:
            return f[i + 1:] if mark != "/site-packages/" else f[i + len(mark):]
    return f.rsplit("/", 1)[-1]


TRACE: Dict[str, Any] = {"state": "idle"}     # the last window's result, or the running one (finlit/webmem_api.py shows it)


async def trace(seconds: float, top: int = TRACE_TOP, sleep: Any = None, now: Any = time.time) -> Dict[str, Any]:
    """Watch where Python allocates for `seconds` (TRACE_MIN_S to TRACE_MAX_S): tracemalloc on, wait, snapshot, off. The result is what was
    allocated in the window and is still alive at its end, by code line (the top `top`), with tracemalloc's own total and peak. Never two at once;
    tracemalloc is always switched off again, also when the wait is cancelled (the process stopping). While it runs every Python allocation costs
    a little more (tracemalloc keeps one frame per block): that is why it is on demand and time-limited."""
    import asyncio
    import tracemalloc
    if TRACE.get("state") == "running" or tracemalloc.is_tracing():
        raise RuntimeError("a trace is already running")
    secs = max(TRACE_MIN_S, min(TRACE_MAX_S, float(seconds)))
    started = now()
    TRACE.clear()
    TRACE.update({"state": "running", "seconds": secs, "startedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started))})
    before = process()
    tracemalloc.start(1)
    try:
        await (sleep or asyncio.sleep)(secs)
        snap = tracemalloc.take_snapshot()
        traced, peak = tracemalloc.get_traced_memory()
    except BaseException as e:            # cancelled (the process stopping) or failed: never left "running", so the next one can start
        TRACE.update({"state": "stopped", "error": type(e).__name__})
        raise
    finally:
        tracemalloc.stop()
    stats = snap.statistics("lineno")
    lines = [{"where": f"{where(s.traceback[0].filename)}:{s.traceback[0].lineno}", "mb": round(s.size / MB, 2), "n": s.count}
             for s in stats[:top]]
    after = process()
    TRACE.clear()
    TRACE.update({"state": "done", "seconds": secs, "startedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)),
                  "tracedMb": round(traced / MB, 1), "peakMb": round(peak / MB, 1), "top": lines,
                  "rssMbBefore": before.get("webRssMb"), "rssMbAfter": after.get("webRssMb"),
                  "swapMbBefore": before.get("webSwapMb"), "swapMbAfter": after.get("webSwapMb")})
    return dict(TRACE)


# ------------------------------------------------------------------ exact sizes of the biggest holders (21 Dec 2026, memory headroom)
# approx_size() samples SAMPLE_N entries per level and stops DEPTH levels down, counting anything deeper as its shallow size: a cache of parsed JSON
# files or of row dicts is undercounted many times over (the hourly holders named under 100 MB while the website held about 800 MB). And a tracemalloc
# window (trace) sees only what is allocated inside it, while these caches fill at the start, before any window can open. deep_holders() measures the
# biggest holders EXACTLY: every object each one reaches (gc.get_referents), each counted once across all of them (one shared "seen" set, the
# biggest estimate first), never into modules, classes, functions, code or frames (shared program objects, not data). Capped at DEEP_LIMIT objects
# in all; admin only and on demand (GET /api/admin/memory?deep=1), in a thread.
DEEP_LIMIT = 3_000_000
DEEP_TOP = 12


def _skip_types() -> tuple:
    import types
    return (ModuleType, type, types.FunctionType, types.BuiltinFunctionType, types.MethodType, types.CodeType, types.FrameType,
            types.CoroutineType, types.GeneratorType, types.AsyncGeneratorType)


def deep_size(obj: Any, seen: set, budget: List[int]) -> Dict[str, Any]:
    """{"bytes", "objects", "capped"}: every object reachable from obj not in `seen` (added to it), getsizeof each; budget[0] is how many objects
    may still be visited (shared across calls; at 0 the walk stops and says capped)."""
    import gc
    skip = _skip_types()
    total = count = 0
    stack = [obj]
    while stack:
        o = stack.pop()
        i = id(o)
        if i in seen:
            continue
        seen.add(i)
        if isinstance(o, skip):
            continue
        if budget[0] <= 0:
            return {"bytes": total, "objects": count, "capped": True}
        budget[0] -= 1
        try:
            total += sys.getsizeof(o)
        except TypeError:
            total += 64
        count += 1
        stack.extend(gc.get_referents(o))
    return {"bytes": total, "objects": count, "capped": False}


def deep_holders(top: int = DEEP_TOP, limit: int = DEEP_LIMIT, modules: Optional[Dict[str, Any]] = None,
                 roots: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """{"holders": [{"name", "estMb", "mb", "objects", "capped"}], "objects", "ms"}: the `top` biggest holders by estimate, each measured exactly,
    biggest exact size first. Code names and sizes only."""
    t0 = time.perf_counter()
    keep: Dict[str, Any] = {}
    est = holders(modules=modules, top=top, roots=roots, keep=keep)
    seen: set = {id(keep), id(est)}
    budget = [limit]
    out = []
    for h in est:
        obj = keep.get(h["name"])
        if obj is None:
            continue
        d = deep_size(obj, seen, budget)
        out.append({"name": h["name"], "estMb": h["mb"], "mb": round(d["bytes"] / MB, 1), "objects": d["objects"], "capped": d["capped"]})
    out.sort(key=lambda r: -r["mb"])
    return {"holders": out, "objects": limit - budget[0], "ms": round((time.perf_counter() - t0) * 1000)}


# ------------------------------------------------------------------ heavy libraries loaded since the start (21 Dec 2026, memory headroom)
# The website starts at about 134 MB with the heavy libraries left out (#1730, #1733: loaded on first use, finlit/lazymod.py), yet it held about
# 800 MB an hour later. Its hourly snapshots 10 and 70 minutes after a start showed functions 32k -> 69k and class descriptors 3.8k -> 9k while
# every data cache stayed flat: modules imported after the start, by the first member who touches a feature, and never released. The snapshot now
# names which of these are loaded (module names only; a placeholder from lazymod that was never used does not count) and how many modules there are.
HEAVY = ("numpy", "pandas", "scipy", "sklearn", "onnxruntime", "tokenizers", "anthropic", "openai", "google.genai", "google.generativeai",
         "reportlab", "pdfplumber", "matplotlib", "PIL", "lxml")


def heavy_loaded(modules: Optional[Dict[str, Any]] = None) -> List[str]:
    mods = sys.modules if modules is None else modules
    return sorted(n for n in HEAVY if n in mods and mods[n] is not None and type(mods[n]).__name__ != "_LazyModule")


# ------------------------------------------------------------------ which route loaded each heavy library (22 Dec 2026, memory headroom)
# The 22 Dec snapshots showed numpy and pandas loaded between two hourly readings (modules 1,442 -> 1,874), at night, with no way to tell which
# request did it: several member and public paths reach pandas. watch_heavy() adds a finder to sys.meta_path that only looks: on the first import
# of a heavy library's own submodule (numpy._core, pandas.core: the moment the library really loads; lazymod's placeholder at the start only asks
# for the top-level name, so it is not counted) it keeps the route being answered (looplag.route_of: the route template, never a symbol, a query or
# who asked), the first FinLit module on the stack (a module name, never a file) and the time. It always returns None, so no import changes.
HEAVY_BY: Dict[str, Dict[str, Any]] = {}
_SKIP_VIA = ("finlit.webmem", "finlit.lazymod")


def _heavy_of(fullname: str) -> Optional[str]:
    for n in HEAVY:
        if fullname.startswith(n + "."):
            return n
    return None


def _loading(name: str) -> bool:
    """True while `name` is not yet loaded in full: absent, lazymod's placeholder, or in the middle of its own first import (a later submodule of a
    library that was already loaded must not be credited to the request that happens to ask for it)."""
    mod = sys.modules.get(name)
    if mod is None or type(mod).__name__ == "_LazyModule":
        return True
    return bool(getattr(getattr(mod, "__spec__", None), "_initializing", False))


def _via(frame: Any) -> Optional[str]:
    while frame is not None:
        name = frame.f_globals.get("__name__") or ""
        if name.startswith("finlit.") and not name.startswith(_SKIP_VIA):
            return name
        frame = frame.f_back
    return None


def _route() -> Optional[str]:
    try:
        from .looplag import current_scope, route_of
        return route_of(current_scope.get())
    except Exception:   # noqa: BLE001     # a route that cannot be read is left blank
        return None


class _HeavyWatch:
    """A meta-path finder that never finds anything: it notes which route first loaded each heavy library (see HEAVY_BY above)."""

    busy = False

    def find_spec(self, fullname: str, path: Any = None, target: Any = None) -> None:
        if _HeavyWatch.busy:
            return None
        name = _heavy_of(fullname)
        if name is None or name in HEAVY_BY or not _loading(name):
            return None
        _HeavyWatch.busy = True
        try:
            HEAVY_BY[name] = {"route": _route(), "via": _via(sys._getframe(1)), "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                              "upMin": round((time.time() - STARTED) / 60)}
        except Exception:   # noqa: BLE001  # nosec B110 - never stand in the way of an import
            pass
        finally:
            _HeavyWatch.busy = False
        return None


def watch_heavy() -> None:
    """Start noting which route loads each heavy library (once; the website's start calls it next to watch_root)."""
    if not any(isinstance(f, _HeavyWatch) for f in sys.meta_path):
        sys.meta_path.insert(0, _HeavyWatch())


def heavy_by() -> Dict[str, Dict[str, Any]]:
    return {n: dict(v) for n, v in sorted(HEAVY_BY.items())}


# ------------------------------------------------------------------------------------------------- requests that raise the website's memory
# 27 Dec 2026 (task #912, MEM with the coordinator): Python's small-object pools keep their peak. In the website's first hour they grew by 148 MB
# while the objects alive in them grew by 17 MB (hourly snapshots, `pymalloc`), so some request builds a burst of small objects that are freed but
# leave their arenas behind. Nothing named it. MemJump reads the process's resident pages (/proc/self/statm, one short read) before and after each
# request and keeps the routes whose request raised them by JUMP_MB or more: the route template (never the query, the member or the answer), how
# much, when, the uptime, how many other requests were running at that moment (a jump during two requests names neither for sure), and Python's
# pools right after it (sys._debugmallocstats, a few ms, read only after a jump). The last JUMPS_KEEP go into the hourly snapshot (snapshot()["jumps"]).
JUMP_MB = 20.0
JUMPS_KEEP = 20
JUMPS: deque = deque(maxlen=JUMPS_KEEP)
_INFLIGHT = [0]          # requests being answered now
_STARTS = [0]            # requests started since the process began (others overlapping one request: running at its start + started during it)
try:
    import os as _os
    _PAGE_MB = _os.sysconf("SC_PAGE_SIZE") / MB
except (ValueError, OSError, AttributeError):   # pragma: no cover - not Linux
    _PAGE_MB = 4096 / MB


def resident_mb(path: str = PROC_SELF + "/statm") -> Optional[float]:
    """The process's resident memory in MB from /proc/self/statm (its second field, in pages); None where the file is missing."""
    try:
        with open(path, "rb") as f:
            return int(f.read().split()[1]) * _PAGE_MB
    except (OSError, IndexError, ValueError):
        return None


def note_jump(route: Optional[str], before: Optional[float], after: Optional[float], others: int, now: Optional[float] = None,
              pools: Any = None) -> Optional[Dict[str, Any]]:
    """Keep one request's rise when it reaches JUMP_MB; returns the entry kept, else None. Pure apart from JUMPS: tested."""
    if before is None or after is None or after - before < JUMP_MB:
        return None
    now = time.time() if now is None else now
    entry: Dict[str, Any] = {"route": route or "?", "mb": round(after - before, 1), "rssMb": round(after), "others": others,
                             "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)), "upMin": round((now - STARTED) / 60)}
    try:
        p = pools() if pools is not None else pymalloc()
        if p:
            entry["arenasMb"], entry["usedMb"] = p.get("arenasMb"), p.get("usedMb")
    except Exception:   # noqa: BLE001  # nosec B110 - the pools are a detail; the jump is kept without them
        pass
    JUMPS.append(entry)
    return entry


def jumps() -> List[Dict[str, Any]]:
    """The kept rises, newest first."""
    return [dict(j) for j in reversed(JUMPS)]


class MemJump:
    """Pure ASGI middleware: notes a request that raised the website's resident memory by JUMP_MB or more (nothing read from the request or the
    answer but the route template). Two short file reads per request."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            return await self.app(scope, receive, send)
        before = resident_mb()
        running, started = _INFLIGHT[0], _STARTS[0]
        _INFLIGHT[0] += 1
        _STARTS[0] += 1
        try:
            await self.app(scope, receive, send)
        finally:
            _INFLIGHT[0] -= 1
            after = resident_mb()
            if before is not None and after is not None and after - before >= JUMP_MB:
                try:
                    from .looplag import route_of
                    note_jump(route_of(scope), before, after, running + (_STARTS[0] - started - 1))   # every other request it overlapped
                except Exception:   # noqa: BLE001  # nosec B110 - never stand in the way of an answer
                    pass


class measure:
    """The same note for the website's own work outside a request (27 Dec 2026): `async with webmem.measure("task:sector-pages"):` around a
    warm-up step or a keeper's build. The name is a fixed label in the code; others counts the requests that overlapped it."""

    def __init__(self, name: str) -> None:
        self.name = name

    async def __aenter__(self) -> "measure":
        self.before, self.running, self.started = resident_mb(), _INFLIGHT[0], _STARTS[0]
        return self

    async def __aexit__(self, *exc: Any) -> None:
        after = resident_mb()
        if self.before is not None and after is not None and after - self.before >= JUMP_MB:
            try:
                note_jump(self.name, self.before, after, self.running + (_STARTS[0] - self.started))
            except Exception:   # noqa: BLE001  # nosec B110 - a note never stands in the way of the work
                pass
