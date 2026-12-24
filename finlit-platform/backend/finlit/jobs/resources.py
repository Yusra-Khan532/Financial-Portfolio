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


# 24 Dec 2026 (task #16 for #899, C2 from the host samples of 11:19-12:05 UTC): the website was not pushed out by a burst. The steady load (website,
# ingest, the database) sits about 100-150 MB over the server's memory; every 5 to 11 minutes the kernel moves 100-240 MB of the website to swap,
# and MemAvailable then reads 410-630 MB for a minute. The gate counted that as free and started a light job into it within seconds
# (filing-feed-check 11:49:25 after the 11:49:11 swap-out, results-light 11:59:50 after 11:59:40), and the website swapped back in against the new
# process: /api/health missed. These two readings let the supervisor see a swap-out as it happens (supervisor.SWAP_SETTLE_S).
def swap_out_pages(vmstat: str = "/proc/vmstat") -> Optional[int]:
    """The server's pages swapped out since boot (/proc/vmstat pswpout), or None when it cannot be read."""
    for line in (_read(vmstat) or "").splitlines():
        k, _, v = line.partition(" ")
        if k == "pswpout" and v.strip().isdigit():
            return int(v.strip())
    return None


def memory_full_avg10(path: str = "/proc/pressure/memory") -> Optional[float]:
    """The share of the last 10 s in which every task waited for memory (the "full" avg10 of /proc/pressure/memory), or None."""
    for line in (_read(path) or "").splitlines():
        parts = line.split()
        if parts and parts[0] == "full":
            for p in parts[1:]:
                if p.startswith("avg10="):
                    try:
                        return float(p[6:])
                    except ValueError:
                        return None
    return None


class SystemResources:
    def swap_reading(self) -> tuple:
        """(pages swapped out since boot, memory pressure full avg10); either may be None when it cannot be read."""
        return swap_out_pages(), memory_full_avg10()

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
# 23 Dec 2026 (for #899; MEM's numbers, the coordinator's decision at 22:49 UTC): with max(declared, p95 x 1.1) a stale declared floor could never
# come down (sectors 450 against a p95 of 206), and while such a job ran nothing fitted beside it. Once a job has WEIGHT_TRUST_RUNS measured runs
# in WEIGHT_DAYS, its weight is what it measured: the larger of p95 x headroom and its largest recorded peak (out-of-memory runs included, their
# peak a lower bound of what they needed), so it is never below a real peak; the declared weight is the cold-start default only. A job's documented
# real-size peak (Job.peak_floor_mb) stays a floor. Under WEIGHT_TRUST_RUNS, max(declared, p95 x headroom) as before.
WEIGHT_TRUST_RUNS = 20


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


def _up10(x: float) -> int:
    return int(math.ceil(round(x / WEIGHT_ROUND_MB, 6)) * WEIGHT_ROUND_MB)   # round(): 400 x 1.1 is 440, not 450


def effective_weight(declared_mb: int, peaks: Sequence[float], cap_mb: Optional[int] = None, q: float = WEIGHT_PERCENTILE,
                     headroom: float = WEIGHT_HEADROOM, peak_floor_mb: Optional[int] = None) -> Weight:
    """Under WEIGHT_TRUST_RUNS measured runs: max(declared, p95(peaks) x headroom). From WEIGHT_TRUST_RUNS runs: max(p95 x headroom, the largest
    recorded peak, peak_floor_mb), whatever the declared weight. Rounded up to 10 MB and never above the cap (the container's limit)."""
    declared = int(declared_mb)
    cap = int(cap_mb) if cap_mb and cap_mb > 0 else WEIGHT_CAP_MB
    p = percentile(peaks[:WEIGHT_RUNS], q)
    if p is None:
        return Weight(declared, "declared", declared)
    measured = _up10(p * headroom)
    good = [float(x) for x in peaks[:WEIGHT_RUNS] if x is not None and x > 0]
    n = len(good)
    if n >= WEIGHT_TRUST_RUNS:
        # enough runs to trust: what it measured, never below its largest recorded peak or its documented real-size peak
        w = max(measured, _up10(max(good)), _up10(peak_floor_mb) if peak_floor_mb else 0)
        if w > cap:
            return Weight(cap, "measured", declared, int(round(p)), n, capped=True)
        return Weight(w, "measured", declared, int(round(p)), n)
    if measured <= declared:
        return Weight(declared, "declared", declared, int(round(p)), n)
    if measured > cap:
        return Weight(max(cap, declared), "measured", declared, int(round(p)), n, capped=True)
    return Weight(measured, "measured", declared, int(round(p)), n)


def calibrate(declared: Mapping[str, int], peaks: Mapping[str, Sequence[float]], cap_mb: Optional[int] = None,
              floors: Optional[Mapping[str, Optional[int]]] = None) -> Dict[str, Weight]:
    """Every job's effective weight from its declared weight, its recent peaks (newest first) and its documented real-size peak (floors)."""
    return {name: effective_weight(mb, list(peaks.get(name) or ()), cap_mb, peak_floor_mb=(floors or {}).get(name)) for name, mb in declared.items()}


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
