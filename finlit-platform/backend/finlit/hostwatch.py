"""Task #542 rework (18 Dec 2026): what the SERVER around the website was doing, without the server's logs.

On 17 Dec, 22:58 to 00:02 IST, the site was slow for everyone (/api/health 3.8 s, a page's first byte 19.4 s, "FinLit is updating" for over a
minute) while the website's own event-loop watch (looplag.py) is the only record an administrator can read. A stall the website did not cause
(the 2 GB server short of memory and swapping, the disk busy with a database copy, the CPU throttled) left no trace anywhere a browser can reach.

This watch reads the server's own counters once a minute, from inside the website container (Linux shows the whole machine's figures there:
/proc/meminfo, /proc/vmstat, /proc/stat, /proc/loadavg and the pressure files /proc/pressure/{cpu,memory,io}), and keeps the last SAMPLES_MAX
samples (two days) in Redis, for /api/admin/monitoring ("host"). It reads files only; it changes nothing on the server, starts nothing, stops
nothing. Off with HOST_WATCH=0.

Each sample: t (UTC, ISO), memAvailMb, swapUsedMb, swapInPerS and swapOutPerS (pages a second since the last sample: swapping in is what makes
pages wait), cpuStealPct and cpuIoWaitPct (share of the CPU time since the last sample), load1, and the pressure figures (avg10, the share of the
last 10 s some or all tasks waited for that resource): cpuSome, memSome, memFull, ioSome, ioFull. A figure the kernel does not give is left out.
Since 18 Dec 2026 each sample also carries the website's own memory (webRssMb, webSwapMb, webCgMb, webCgSwapMb, webAnonMb, pyBlocksK, webUpMin; since
24 Dec 2026 webCgMaxMb and webCgSwapMaxMb, its ceilings, and webCgLowMb and webLowEvents, its protection from
deploy/aws/web-protect.sh), and
once an hour what in the website holds the most is kept beside them (finlit/webmem.py).
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from . import webmem          # imported with the website's start, so its clock (webUpMin) starts with the process
from . import memtrim         # 23 Dec 2026: the heap's free pages given back every few minutes (finlit/memtrim.py)

log = logging.getLogger("finlit.hostwatch")

INTERVAL_S = 60.0
SAMPLES_MAX = 2880           # two days of one-minute samples (about 0.5 MB in Redis)
REDIS_KEY = "hostwatch:samples"
PROC = "/proc"
# A sample is "under pressure" when one of these is reached; summary() counts such minutes and names the worst one.
HOLDERS_EVERY = 60           # samples between two snapshots of what the website holds (finlit/webmem.py): hourly
HOLDERS_FIRST = 10           # the first one 10 minutes after the start
LIMITS = {"memFull": 5.0, "ioFull": 20.0, "swapInPerS": 200.0, "cpuStealPct": 20.0}


def _read(path: str) -> Optional[str]:
    try:
        with open(path, "r", encoding="ascii", errors="replace") as fh:
            return fh.read()
    except OSError:
        return None


def meminfo(text: Optional[str]) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for line in (text or "").splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0].endswith(":"):
            try:
                out[parts[0][:-1]] = int(parts[1]) / 1024.0      # kB -> MB
            except ValueError:
                continue
    return out


def vmstat(text: Optional[str]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for line in (text or "").splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0] in ("pswpin", "pswpout"):
            try:
                out[parts[0]] = int(parts[1])
            except ValueError:
                continue
    return out


def cpu_times(text: Optional[str]) -> Optional[Tuple[int, int, int]]:
    """(total, iowait, steal) jiffies from the first line of /proc/stat."""
    for line in (text or "").splitlines():
        if line.startswith("cpu "):
            try:
                f = [int(x) for x in line.split()[1:]]
            except ValueError:
                return None
            if len(f) < 8:
                return None
            return sum(f[:8]), f[4], f[7]
    return None


def pressure(text: Optional[str]) -> Dict[str, float]:
    """{'some': avg10, 'full': avg10} from one /proc/pressure file."""
    out: Dict[str, float] = {}
    for line in (text or "").splitlines():
        parts = line.split()
        if not parts or parts[0] not in ("some", "full"):
            continue
        for p in parts[1:]:
            if p.startswith("avg10="):
                try:
                    out[parts[0]] = float(p[6:])
                except ValueError:
                    pass
    return out


class HostSampler:
    """Turns two readings of the counters into one sample (rates need the previous reading)."""

    def __init__(self, proc: str = PROC) -> None:
        self.proc = proc
        self._prev: Optional[Tuple[float, Dict[str, int], Optional[Tuple[int, int, int]]]] = None

    def sample(self, now: Optional[float] = None, wall: Optional[datetime] = None) -> Dict[str, Any]:
        now = time.monotonic() if now is None else now
        wall = wall or datetime.now(timezone.utc)
        p = self.proc
        mem = meminfo(_read(f"{p}/meminfo"))
        vm = vmstat(_read(f"{p}/vmstat"))
        cpu = cpu_times(_read(f"{p}/stat"))
        s: Dict[str, Any] = {"t": wall.isoformat(timespec="seconds")}
        if "MemAvailable" in mem:
            s["memAvailMb"] = round(mem["MemAvailable"])
        if "SwapTotal" in mem and "SwapFree" in mem:
            s["swapUsedMb"] = round(mem["SwapTotal"] - mem["SwapFree"])
        load = (_read(f"{p}/loadavg") or "").split()
        if load:
            try:
                s["load1"] = float(load[0])
            except ValueError:
                pass
        for name, key in (("cpu", "cpu"), ("memory", "mem"), ("io", "io")):
            pr = pressure(_read(f"{p}/pressure/{name}"))
            if "some" in pr:
                s[f"{key}Some"] = pr["some"]
            if "full" in pr and name != "cpu":
                s[f"{key}Full"] = pr["full"]
        if self._prev is not None:
            t0, vm0, cpu0 = self._prev
            dt = now - t0
            if dt > 0:
                for k, out in (("pswpin", "swapInPerS"), ("pswpout", "swapOutPerS")):
                    if k in vm and k in vm0 and vm[k] >= vm0[k]:
                        s[out] = round((vm[k] - vm0[k]) / dt, 1)
            if cpu and cpu0 and cpu[0] > cpu0[0]:
                tot = cpu[0] - cpu0[0]
                s["cpuIoWaitPct"] = round(100.0 * max(cpu[1] - cpu0[1], 0) / tot, 1)
                s["cpuStealPct"] = round(100.0 * max(cpu[2] - cpu0[2], 0) / tot, 1)
        self._prev = (now, vm, cpu)
        if self.proc == PROC:        # the website's own memory (finlit/webmem.py, 18 Dec 2026); not when a test reads a made-up /proc
            try:
                s.update(webmem.process())
            except Exception:   # noqa: BLE001
                pass
            s.update(memtrim.fields())
        return s


# 24 Dec 2026 (memory headroom, task #912): which jobs ran in each minute, so a minute of memory pressure names the job set behind it (the 23 Dec
# readings could only name what the supervisor ran at the moment of each hourly look). Read from the supervisor's own heartbeat in Redis
# (jobs/signals.BEAT_KEY, written every few seconds by the jobs container): job names only, nothing else, and only while that heartbeat is fresh.
JOBS_BEAT_KEY = "jobs:supervisor"
JOBS_BEAT_STALE_S = 300           # as jobs/alerts.HEARTBEAT_STALE_S: an older heartbeat says nothing about this minute
_JOB_NAME = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,59}$")


async def running_jobs(redis: Any, now: Optional[float] = None) -> Optional[List[str]]:
    """The jobs the supervisor reports running now (sorted names), or None when its heartbeat is missing, stale or unreadable."""
    try:
        raw = await redis.get(JOBS_BEAT_KEY)
        beat = json.loads(raw) if raw else None
    except Exception:   # noqa: BLE001
        return None
    if not isinstance(beat, dict):
        return None
    at = beat.get("at")
    t = time.time() if now is None else now
    if not isinstance(at, (int, float)) or t - float(at) > JOBS_BEAT_STALE_S:
        return None
    names = beat.get("running")
    if not isinstance(names, list):
        return None
    return sorted({n for n in names if isinstance(n, str) and _JOB_NAME.match(n)})


def under_pressure(s: Dict[str, Any]) -> List[str]:
    return [k for k, lim in LIMITS.items() if isinstance(s.get(k), (int, float)) and s[k] >= lim]


def summary(samples: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Newest first in, as kept in Redis. The latest sample, how many minutes were under pressure, the worst of each figure with its time."""
    worst: Dict[str, Any] = {}
    for k in ("memFull", "memSome", "ioFull", "ioSome", "cpuSome", "swapInPerS", "cpuStealPct", "cpuIoWaitPct", "load1", "swapUsedMb"):
        best = None
        for s in samples:
            v = s.get(k)
            if isinstance(v, (int, float)) and (best is None or v > best[0]):
                best = (v, s.get("t"))
        if best is not None:
            worst[k] = {"value": best[0], "t": best[1]}
    low = min((s for s in samples if isinstance(s.get("memAvailMb"), (int, float))), key=lambda s: s["memAvailMb"], default=None)
    if low is not None:
        worst["memAvailMbLowest"] = {"value": low["memAvailMb"], "t": low.get("t")}
    flagged = [{"t": s.get("t"), "over": under_pressure(s)} for s in samples if under_pressure(s)]
    return {"latest": samples[0] if samples else None, "samples": len(samples), "minutesUnderPressure": len(flagged),
            "recentPressure": flagged[:30], "worst": worst, "limits": LIMITS,
            "note": "the whole server's memory, swap, CPU and disk waits, one sample a minute for two days (finlit/hostwatch.py); "
                    "pressure figures are the share of the last 10 s that tasks waited for that resource"}


def public(samples: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The last hour for /api/jobs/status: the figures only (no names, paths or addresses), newest first."""
    return {"samples": samples, "minutesUnderPressure": sum(1 for s in samples if under_pressure(s)), "limits": LIMITS,
            "note": "the whole server's free memory and swap, CPU and disk waits, one sample a minute, newest first (finlit/hostwatch.py); "
                    "web*: the website process and its container (finlit/webmem.py)"}


async def recent(redis: Any, n: int = SAMPLES_MAX) -> List[Dict[str, Any]]:
    try:
        raw = await redis.lrange(REDIS_KEY, 0, n - 1) or []
    except Exception:   # noqa: BLE001
        return []
    out = []
    for r in raw:
        try:
            out.append(json.loads(r))
        except (TypeError, ValueError):
            continue
    return out


async def run(redis: Any, sampler: Optional[HostSampler] = None, interval: float = INTERVAL_S) -> None:
    """The website's background task: one sample a minute into Redis. Reading files is quick (well under a millisecond); a Redis error skips that
    minute and never ends the watch."""
    sampler = sampler or HostSampler()
    sampler.sample()                       # the first reading only sets the base for the rates
    trim_every = memtrim.every_s()
    trim_n = max(1, round(trim_every / interval)) if trim_every and interval > 0 else 0
    n = 0
    while True:
        await asyncio.sleep(interval)
        n += 1
        if trim_n and n % trim_n == 0:     # the heap's free pages back to the server, in a worker thread (finlit/memtrim.py)
            try:
                await asyncio.to_thread(memtrim.trim)
            except asyncio.CancelledError:
                raise
            except Exception as exc:   # noqa: BLE001
                log.warning("host watch: trim skipped: %s", type(exc).__name__)
        try:
            s = sampler.sample()
            jobs = await running_jobs(redis)
            if jobs is not None:
                s["jobs"] = jobs           # 24 Dec 2026: the job set behind this minute (names only)
            await redis.lpush(REDIS_KEY, json.dumps(s, separators=(",", ":")))
            await redis.ltrim(REDIS_KEY, 0, SAMPLES_MAX - 1)
        except asyncio.CancelledError:
            raise
        except Exception as exc:   # noqa: BLE001
            log.warning("host watch: sample not kept: %s", type(exc).__name__)
        if n % HOLDERS_EVERY == HOLDERS_FIRST:   # what in the website holds the most: 10 minutes after the start, then hourly (finlit/webmem.py)
            try:
                await webmem.keep(redis, await asyncio.to_thread(webmem.snapshot))
            except asyncio.CancelledError:
                raise
            except Exception as exc:   # noqa: BLE001
                log.warning("host watch: memory holders not kept: %s", type(exc).__name__)


def enabled() -> bool:
    return os.environ.get("HOST_WATCH", "1") == "1"
