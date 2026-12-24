"""Memory and CPU the supervisor looks at before it starts a job. A job that does not fit WAITS (with a reason); it is never silently skipped."""
from __future__ import annotations

import math
import os
from dataclasses import dataclass
from typing import Any, Dict, Iterable, Mapping, Optional, Sequence


# THE DISK LADDER (11 Dec 2026): one ordered set of lines for the server's 40 GB disk, so no job stops before the founder is told. Before, the FinEdge
# capture stopped at 80% while the alert rang only at 85% (the capture sat "stopped: disk 85% full" for hours with no alert), the filing history
# stopped at 83% and the clean-up began at 78%. Now, from the bottom:
DISK_DEPLOY_CLEAN_PCT = 75.0    # every deploy cleans build cache and unused images first (deploy/aws/deploy.sh disk_guard)
DISK_CLEAN_PCT = 78.0           # the server cleans by itself, at most every 30 minutes (deploy/aws/auto-deploy.sh DISK_CLEAN_PCT)
DISK_ALERT_PCT = 82.0           # the founder is alerted (bell, Data health), BEFORE any job stops for the disk
DISK_STOP_WRITES_PCT = 85.0     # the jobs that fill the disk (finedge-capture, finedge-export, doc-history) start no new download or file
DISK_DEPLOY_REFUSE_PCT = 97.0   # deploys are refused (a full disk stops the database)
DISK_LADDER = (DISK_DEPLOY_CLEAN_PCT, DISK_CLEAN_PCT, DISK_ALERT_PCT, DISK_STOP_WRITES_PCT, DISK_DEPLOY_REFUSE_PCT)


@dataclass
class Snapshot:
    free_mb: int
    load_per_cpu: float
    source: str = "cgroup"


def _read(path: str) -> Optional[str]:
    try:
        with open(path) as fh:
            return fh.read().strip()
    except OSError:
        return None


# THE SERVER'S MEMORY, NOT ONLY THE CONTAINER'S (18 Dec 2026). The gate read only the jobs container's own room (its 800 MB limit minus what it used).
# The containers' limits add up to about 3.4 GB on a server with 1.9 GB of memory, so the jobs container could show 500 MB free while the server had
# 159 MB: at 06:50 IST the prism job (2 workers, about 250 MB each) started into that, the load rose to 21 on 2 CPUs, swap reached 1.6 GB, the
# website's database and Redis checks timed out and a member's sign-in answered "The member database is temporarily unavailable". Now the gate takes
# the smaller of the container's room and the server's MemAvailable less HOST_RESERVE_MB, kept for the website, the database and Redis. /proc/meminfo
# inside a container shows the server's own figures. A job that waits says so ("waiting for memory: N MB free"); a job bigger than the server ever has
# free still starts alone (supervisor._blocker), so nothing is ever skipped.
HOST_RESERVE_MB = int(os.getenv("JOBS_HOST_RESERVE_MB", "250"))


def host_available_mb(meminfo: str = "/proc/meminfo") -> Optional[int]:
    """The server's MemAvailable in MB, or None when it cannot be read."""
    for line in (_read(meminfo) or "").splitlines():
        if line.startswith("MemAvailable:"):
            try:
                return int(line.split()[1]) // 1024
            except (IndexError, ValueError):
                return None
    return None


def free_memory_mb(root: str = "/sys/fs/cgroup", meminfo: str = "/proc/meminfo", reserve_mb: Optional[int] = None) -> tuple:
    """(free MB, source). The container's memory limit minus what it uses, not counting page cache the kernel can drop (cgroup v2, then v1), and never
    more than the server's MemAvailable less `reserve_mb` (HOST_RESERVE_MB); without a limit, the server's MemAvailable less the reserve. The source
    says which one set the figure ("cgroup2", "cgroup1", "host", "meminfo")."""
    reserve = HOST_RESERVE_MB if reserve_mb is None else reserve_mb
    host = host_available_mb(meminfo)
    room, src = _container_room_mb(root)
    if room is None:
        return (max(host - reserve, 0), "meminfo") if host is not None else (99999, "unknown")
    if host is not None and host - reserve < room:
        return max(host - reserve, 0), "host"
    return room, src


def _container_room_mb(root: str) -> tuple:
    cands = ((f"{root}/memory.max", f"{root}/memory.current", f"{root}/memory.stat", "inactive_file", "cgroup2"),
             (f"{root}/memory/memory.limit_in_bytes", f"{root}/memory/memory.usage_in_bytes", f"{root}/memory/memory.stat", "total_inactive_file", "cgroup1"))
    for max_p, cur_p, stat_p, key, src in cands:
        mx, cur = _read(max_p), _read(cur_p)
        if mx and cur and mx.isdigit() and len(mx) < 16 and cur.isdigit():
            inactive = 0
            for line in (_read(stat_p) or "").splitlines():
                k, _, v = line.partition(" ")
                if k == key and v.isdigit():
                    inactive = int(v)
            return max(int(mx) - int(cur) + inactive, 0) // 1048576, src
    return None, "unknown"


def oom_kills(root: str = "/sys/fs/cgroup") -> Optional[int]:
    """How many processes the kernel's memory limit has killed in this container so far (cgroup v2 memory.events `oom_kill`, v1 memory.oom_control),
    or None when it cannot be read. The supervisor reads it when a job starts and when it ends killed by SIGKILL: a count that moved means the memory
    limit killed it (cause `oom`), an unchanged count means something else did (cause `sigkill`). 11 Dec 2026: every SIGKILL was written as "most
    likely out of memory", a guess nobody could check."""
    for p, key in ((f"{root}/memory.events", "oom_kill"), (f"{root}/memory/memory.oom_control", "oom_kill")):
        for line in (_read(p) or "").splitlines():
            k, _, v = line.partition(" ")
            if k == key and v.strip().isdigit():
                return int(v.strip())
    return None


# A CALM HOST BEFORE A SECOND LONG JOB (24 Dec 2026, for #899; the coordinator, from MEM's readings). On the 2 GB server the website's pages were
# pushed into swap while long jobs ran together (23 Dec 21:52 UTC: finedge-capture, data-shadow and world-gdelt; MemAvailable 456 MB, swap-out
# 1,699 pages a second, memory pressure "full" avg10 6.8%; /api/filings/desk answered 503 on 4 of 9 calls), although the memory gate said they
# fitted. So a SECOND long job (bulk or audit) starts beside a running one only when the host is calm: over the last minute (at least
# HOST_CALM_WINDOW_S between two readings of /proc/vmstat) fewer than HOST_CALM_SWAPIN_MAX pages a second read back from swap and fewer than
# HOST_CALM_SWAPOUT_MAX pushed out, memory pressure "full" (/proc/pressure/memory) under HOST_CALM_PSI_FULL_MAX on both avg10 and avg60, and
# MemAvailable at least HOST_CALM_AVAIL_MIN_MB plus the job's weight (#2338's handover figures, with MEM's swap-out and avg10 added: the 21:52
# minute passed #2338's three). The first long job, light jobs, a run-alone turn and the sector build in its own hours are unchanged; a job that
# waits says why and starts at the first calm minute. Docker does not namespace these three files, so they are the server's own figures.
HOST_CALM_WINDOW_S = 60.0
HOST_CALM_SWAPIN_MAX = float(os.getenv("JOBS_CALM_SWAPIN_MAX", "500"))
HOST_CALM_SWAPOUT_MAX = float(os.getenv("JOBS_CALM_SWAPOUT_MAX", "1000"))
HOST_CALM_PSI_FULL_MAX = float(os.getenv("JOBS_CALM_PSI_FULL_MAX", "3"))
HOST_CALM_AVAIL_MIN_MB = int(os.getenv("JOBS_CALM_AVAIL_MIN_MB", "250"))
HOST_KEEP_S = 600.0


@dataclass
class HostReading:
    t: float                                  # monotonic seconds
    swap_in: Optional[int] = None             # /proc/vmstat pswpin (pages, since boot)
    swap_out: Optional[int] = None            # /proc/vmstat pswpout
    full10: Optional[float] = None            # /proc/pressure/memory "full" avg10 (%)
    full60: Optional[float] = None            # ... avg60
    avail_mb: Optional[int] = None            # /proc/meminfo MemAvailable


def read_host(t: float, proc: str = "/proc") -> HostReading:
    """One reading of the server's swap counters, memory pressure and MemAvailable. A figure the kernel does not give stays None."""
    r = HostReading(t=t, avail_mb=host_available_mb(f"{proc}/meminfo"))
    for line in (_read(f"{proc}/vmstat") or "").splitlines():
        k, _, v = line.partition(" ")
        if k in ("pswpin", "pswpout") and v.strip().isdigit():
            setattr(r, "swap_in" if k == "pswpin" else "swap_out", int(v.strip()))
    for line in (_read(f"{proc}/pressure/memory") or "").splitlines():
        if line.startswith("full "):
            for part in line.split()[1:]:
                key, _, val = part.partition("=")
                try:
                    if key == "avg10":
                        r.full10 = float(val)
                    elif key == "avg60":
                        r.full60 = float(val)
                except ValueError:
                    pass
    return r


def calm_verdict(then: Optional[HostReading], now: HostReading, need_mb: float) -> "tuple[bool, str]":
    """(calm, what was read) for starting a second long job of `need_mb`. Pure: tested with MEM's readings of 23 Dec. Without a reading at least
    HOST_CALM_WINDOW_S old there is no minute to judge: not calm yet. A figure the server does not give is left out of the judgement; with none
    at all (no /proc), calm, as before this rule."""
    busy, seen = [], []
    if then is not None and now.t - then.t >= HOST_CALM_WINDOW_S:
        dt = now.t - then.t
        for name, a, b, cap in (("swap-in", then.swap_in, now.swap_in, HOST_CALM_SWAPIN_MAX), ("swap-out", then.swap_out, now.swap_out, HOST_CALM_SWAPOUT_MAX)):
            if a is not None and b is not None and b >= a:
                rate = (b - a) / dt
                seen.append(f"{name} {rate:.0f}/s")
                if rate >= cap:
                    busy.append(f"{name} {rate:.0f}/s (under {cap:.0f} wanted)")
    elif any(v is not None for v in (now.swap_in, now.swap_out)):
        return False, f"reading the host for a minute first (swap needs {HOST_CALM_WINDOW_S:.0f} s between two readings)"
    for name, v in (("memory pressure full avg10", now.full10), ("memory pressure full avg60", now.full60)):
        if v is not None:
            seen.append(f"{name} {v:.2f}%")
            if v >= HOST_CALM_PSI_FULL_MAX:
                busy.append(f"{name} {v:.2f}% (under {HOST_CALM_PSI_FULL_MAX:g} wanted)")
    if now.avail_mb is not None:
        want = HOST_CALM_AVAIL_MIN_MB + need_mb
        seen.append(f"MemAvailable {now.avail_mb} MB")
        if now.avail_mb < want:
            busy.append(f"MemAvailable {now.avail_mb} MB (at least {want:.0f} wanted)")
    if busy:
        return False, "the host is busy: " + ", ".join(busy)
    return True, ("the host is calm: " + ", ".join(seen)) if seen else "no host figures to read"


class HostCalm:
    """The readings of the last HOST_KEEP_S (sample() once a supervisor tick) and the verdict for a second long job."""

    def __init__(self, proc: str = "/proc", clock: Any = None) -> None:
        import time
        self.proc, self.clock = proc, clock or time.monotonic
        self.readings: list = []

    def sample(self) -> HostReading:
        now = self.clock()
        r = read_host(now, self.proc)
        self.readings = [x for x in self.readings if now - x.t <= HOST_KEEP_S] + [r]
        return r

    def verdict(self, need_mb: float) -> "tuple[bool, str]":
        now = self.sample()
        old = [x for x in self.readings if now.t - x.t >= HOST_CALM_WINDOW_S]
        return calm_verdict(old[-1] if old else None, now, need_mb)


class SystemResources:
    def __init__(self) -> None:
        self.calm = HostCalm()

    def host_sample(self) -> None:
        """One reading of the host a supervisor tick, so a minute of readings is there when a second long job asks (host_calm)."""
        self.calm.sample()

    def host_calm(self, need_mb: float) -> "tuple[bool, str]":
        return self.calm.verdict(need_mb)

    def oom_kills(self) -> Optional[int]:
        return oom_kills()

    def capacity_mb(self) -> Optional[int]:
        """This container's memory limit (the jobs container: 800 MB), or None without one. The gate's cap on a measured weight."""
        return container_limit_mb()

    def snapshot(self) -> Snapshot:
        free, src = free_memory_mb()
        try:
            load = os.getloadavg()[0] / max(os.cpu_count() or 1, 1)
        except OSError:
            load = 0.0
        return Snapshot(free, load, src)


def disk_percent(path: str = "/") -> Optional[float]:
    try:
        st = os.statvfs(path)
        total, free = st.f_blocks * st.f_frsize, st.f_bavail * st.f_frsize
        return round(100.0 * (total - free) / total, 1) if total else None
    except OSError:
        return None


_LIMIT_CACHE: dict = {}


def container_limit_mb(root: str = "/sys/fs/cgroup") -> Optional[int]:
    """The memory limit of this container in MB (cgroup v2, then v1), or None when there is no limit. Read once per process: it does not change while running."""
    if root in _LIMIT_CACHE:
        return _LIMIT_CACHE[root]
    out: Optional[int] = None
    for p in (f"{root}/memory.max", f"{root}/memory/memory.limit_in_bytes"):
        v = _read(p)
        if v and v.isdigit() and len(v) < 16:   # "max", or a v1 "unlimited" 19-digit number, means no limit
            out = int(v) // 1048576
            break
    _LIMIT_CACHE[root] = out
    return out


# ------------------------------------------------------------------------------------------------ the memory each job really takes (11 Dec 2026)
# Four out-of-memory kills in a day on the 2 GB server: the gate trusted the weights written in registry.py, and some were far below what the jobs
# take (lab-rsi peaked at about 287 MB against 90, world-cluster about 308 MB against 250), so it let two of them start together and the 800 MB jobs
# container ran out. Since #1476 every run records its peak (job_runs.peak_rss_mb). The gate now uses, for each job, the larger of its declared
# weight and a high percentile of the peaks of its recent good and out-of-memory runs (with a little headroom: the peak is sampled every few
# seconds, so the true peak is a little higher), capped at the container's size. Read from the database every WEIGHTS_REFRESH_S, not at every check.
WEIGHTS_KEY = "jobs:weights"          # what the supervisor's gate uses now, for GET /api/jobs/status
WEIGHTS_REFRESH_S = 1800.0            # the calibration is read again every 30 minutes (and at once after an out-of-memory kill)
WEIGHT_PERCENTILE = 0.95              # p95 of the recent peaks: one unusual run does not set the weight, a common heavy run does
WEIGHT_HEADROOM = 1.10                # the supervisor reads a job's peak every few seconds: the real peak is a little above the recorded one
WEIGHT_RUNS = 20                      # the newest runs looked at, per job
WEIGHT_DAYS = 14                      # ... of the last two weeks
WEIGHT_CAP_MB = 4096                  # the cap when the container has no memory limit (a bad reading can never ask for more than this)
WEIGHT_ROUND_MB = 10


@dataclass(frozen=True)
class Weight:
    """The memory the gate counts for a job. source 'declared': registry.py's weight_mb (no measured run, or every measured peak was below it);
    'measured': the recent runs' p95 peak with headroom was higher. capped: the measurement was larger than the container and was cut to its size."""
    mb: int
    source: str
    declared_mb: int
    measured_mb: Optional[int] = None     # the p95 of the recorded peaks (before headroom), None without a measured run
    runs: int = 0
    capped: bool = False

    def public(self) -> Dict[str, Any]:
        return {"weightMb": self.mb, "weightSource": self.source, "declaredWeightMb": self.declared_mb, "measuredPeakMb": self.measured_mb,
                "measuredRuns": self.runs, **({"weightCapped": True} if self.capped else {})}


def percentile(values: Iterable[float], q: float) -> Optional[float]:
    """Nearest-rank percentile (q in 0..1) of the values, None when there are none. p95 of 20 runs is the 19th smallest: the single largest
    reading of 20 is left out, two heavy runs of 20 set the weight."""
    v = sorted(float(x) for x in values if x is not None and x > 0)
    if not v:
        return None
    k = max(1, math.ceil(q * len(v)))
    return v[k - 1]


def effective_weight(declared_mb: int, peaks: Sequence[float], cap_mb: Optional[int] = None, q: float = WEIGHT_PERCENTILE,
                     headroom: float = WEIGHT_HEADROOM) -> Weight:
    """max(declared, p95(peaks) x headroom), rounded up to 10 MB, never above the cap (the container's limit) and never below the declared weight."""
    declared = int(declared_mb)
    cap = int(cap_mb) if cap_mb and cap_mb > 0 else WEIGHT_CAP_MB
    p = percentile(peaks[:WEIGHT_RUNS], q)
    if p is None:
        return Weight(declared, "declared", declared)
    measured = int(math.ceil(round(p * headroom / WEIGHT_ROUND_MB, 6)) * WEIGHT_ROUND_MB)   # round(): 400 x 1.1 is 440, not 450
    n = len([x for x in peaks[:WEIGHT_RUNS] if x is not None and x > 0])
    if measured <= declared:
        return Weight(declared, "declared", declared, int(round(p)), n)
    if measured > cap:
        return Weight(max(cap, declared), "measured", declared, int(round(p)), n, capped=True)
    return Weight(measured, "measured", declared, int(round(p)), n)


def calibrate(declared: Mapping[str, int], peaks: Mapping[str, Sequence[float]], cap_mb: Optional[int] = None) -> Dict[str, Weight]:
    """Every job's effective weight from its declared weight and its recent peaks (newest first)."""
    return {name: effective_weight(mb, list(peaks.get(name) or ()), cap_mb) for name, mb in declared.items()}


# The runs that say how much memory a job takes: good runs (ok, partial) and runs the memory limit killed (their recorded peak is where they were
# when the kernel stopped them, so a lower bound of what they needed). Runs killed for another reason, timed out or failed early are left out:
# they stopped before doing their whole work. Rows from before 11 Dec 2026 carry no cause; a SIGKILL then was written "most likely out of memory".
PEAKS_SQL = (
    "SELECT job, peak_rss_mb FROM (SELECT job, peak_rss_mb, row_number() OVER (PARTITION BY job ORDER BY id DESC) AS rn FROM job_runs "
    "WHERE peak_rss_mb IS NOT NULL AND peak_rss_mb > 0 AND started_at > now() - make_interval(days => $1) "
    "AND (status IN ('ok', 'partial') OR (status = 'killed' AND (counts->>'cause' = 'oom' "
    "OR (counts->>'cause' IS NULL AND reason LIKE 'killed by SIGKILL%out of memory%'))))) t WHERE rn <= $2 ORDER BY job, rn")


# 18 Dec 2026 (light jobs between run-alone jobs): how long each job's good runs take, so a light job may start while a run-alone job waits
# for memory only when it will have finished before that wait would end (supervisor._between_ok)
DURATIONS_SQL = (
    "SELECT job, duration_s FROM (SELECT job, duration_s, row_number() OVER (PARTITION BY job ORDER BY id DESC) AS rn FROM job_runs "
    "WHERE duration_s IS NOT NULL AND duration_s > 0 AND status IN ('ok', 'partial') AND started_at > now() - make_interval(days => $1)) t "
    "WHERE rn <= $2 ORDER BY job, rn")


def runtime_s(durations: Sequence[float], q: float = WEIGHT_PERCENTILE, headroom: float = WEIGHT_HEADROOM) -> Optional[float]:
    """The 95th percentile of a job's recent good run times, plus 10%; None without at least 3 runs (no guess). Pure: tested."""
    xs = sorted(float(d) for d in durations if d and d > 0)
    if len(xs) < 3:
        return None
    i = min(len(xs) - 1, max(0, int(round(q * (len(xs) - 1)))))
    return xs[i] * headroom


async def recent_durations(pool: Any, days: int = WEIGHT_DAYS, runs: int = WEIGHT_RUNS) -> Dict[str, list]:
    """{job: [seconds, newest first]} of its recent good runs, from job_runs."""
    async with pool.acquire() as conn:
        rows = await conn.fetch(DURATIONS_SQL, days, runs)
    out: Dict[str, list] = {}
    for r in rows:
        out.setdefault(r["job"], []).append(float(r["duration_s"]))
    return out


async def recent_peaks(pool: Any, days: int = WEIGHT_DAYS, runs: int = WEIGHT_RUNS) -> Dict[str, list]:
    """{job: [peak MB, newest first]} from job_runs."""
    async with pool.acquire() as conn:
        rows = await conn.fetch(PEAKS_SQL, days, runs)
    out: Dict[str, list] = {}
    for r in rows:
        out.setdefault(r["job"], []).append(int(r["peak_rss_mb"]))
    return out
