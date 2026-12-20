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
    """webRssMb, webSwapMb (the website process), webCgMb, webCgSwapMb, webAnonMb (its container), pyBlocksK, webUpMin. A figure that
    cannot be read is left out."""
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
            roots: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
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
