"""Memory and CPU the supervisor looks at before it starts a job. A job that does not fit WAITS (with a reason); it is never silently skipped."""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional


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


def free_memory_mb(root: str = "/sys/fs/cgroup", meminfo: str = "/proc/meminfo") -> tuple:
    """(free MB, source). The container's memory limit minus what it uses, not counting page cache the kernel can drop (cgroup v2, then v1); without
    a limit, the machine's MemAvailable."""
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
    for line in (_read(meminfo) or "").splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) // 1024, "meminfo"
    return 99999, "unknown"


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


class SystemResources:
    def oom_kills(self) -> Optional[int]:
        return oom_kills()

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
