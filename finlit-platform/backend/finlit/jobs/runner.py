"""Starting and watching the job processes. The supervisor talks to the small Handle interface; tests use a fake runner with the same shape."""
from __future__ import annotations

import os
import signal
import subprocess  # nosec B404 - fixed argument lists, no shell
import sys
import time
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Protocol

from .registry import Job


class Handle(Protocol):
    pid: int

    def poll(self) -> Optional[int]: ...
    def terminate(self) -> None: ...
    def kill(self) -> None: ...
    def last_activity(self) -> float: ...
    def rss_mb(self) -> Optional[int]: ...
    def cpu_s(self) -> Optional[float]: ...
    def tail(self) -> str: ...


def _rss_mb(pid: int) -> Optional[int]:
    """Peak resident size of the process (VmHWM), MB."""
    try:
        with open(f"/proc/{pid}/status") as fh:
            for line in fh:
                if line.startswith("VmHWM:"):
                    return int(line.split()[1]) // 1024
    except OSError:
        pass
    return None


try:
    CLK_TCK = int(os.sysconf("SC_CLK_TCK"))
except (AttributeError, ValueError, OSError):   # not Linux: the readings below simply give None
    CLK_TCK = 100


def _stat_path(pid: int) -> str:
    return f"/proc/{pid}/stat"


def parse_cpu_ticks(line: str) -> Optional[int]:
    """task #743 (15 Dec 2026): utime + stime + cutime + cstime (fields 14 to 17 of /proc/<pid>/stat, clock ticks). Field 2 is the command name in
    brackets and may itself hold spaces and ')', so the line is split after the LAST ')': what follows starts at field 3 (state)."""
    end = line.rfind(")")
    if end < 0:
        return None
    rest = line[end + 1:].split()
    try:
        return sum(int(x) for x in rest[11:15]) if len(rest) >= 15 else None
    except ValueError:
        return None


def _cpu_s(pid: int) -> Optional[float]:
    """task #743 (15 Dec 2026): CPU seconds the process has used so far, user + system, its own threads included (they are in utime/stime) and the
    children it has waited for (cutime/cstime). Grandchildren that are still running, or ended but not yet reaped by their parent, are not counted."""
    try:
        with open(_stat_path(pid)) as fh:
            ticks = parse_cpu_ticks(fh.read())
    except OSError:
        return None
    return ticks / CLK_TCK if ticks is not None else None


def pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def kill_group(pid: int, sig: int = signal.SIGKILL) -> bool:
    try:
        os.killpg(os.getpgid(pid), sig)
        return True
    except (OSError, ProcessLookupError):
        return False


class ProcHandle:
    def __init__(self, proc: subprocess.Popen, log_path: Path, hb_path: Path) -> None:
        self.proc, self.log_path, self.hb_path, self.pid = proc, log_path, hb_path, proc.pid
        self.started = time.time()
        self._peak: Optional[int] = None
        self._cpu: Optional[float] = None

    def poll(self) -> Optional[int]:
        if self.proc.returncode is None:
            # task #743 (15 Dec 2026): when the process has just ended, read its CPU once more BEFORE it is reaped (WNOWAIT leaves it a zombie, whose
            # /proc/<pid>/stat still holds its final times); otherwise the CPU of the seconds since the last sample would be lost with the process.
            try:
                if os.waitid(os.P_PID, self.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None:
                    self.cpu_s()
            except (AttributeError, OSError):   # nosec B110 - no waitid here or already reaped: the last sample stands
                pass
        return self.proc.poll()

    def terminate(self) -> None:
        kill_group(self.pid, signal.SIGTERM)

    def kill(self) -> None:
        kill_group(self.pid, signal.SIGKILL)

    def last_activity(self) -> float:
        t = self.started
        for p in (self.log_path, self.hb_path):
            try:
                t = max(t, p.stat().st_mtime)
            except OSError:
                pass
        return t

    def rss_mb(self) -> Optional[int]:
        v = _rss_mb(self.pid)
        if v is not None:
            self._peak = max(self._peak or 0, v)
        return self._peak

    def cpu_s(self) -> Optional[float]:
        """task #743 (15 Dec 2026): total CPU seconds of the job process so far; the last good value is kept once the process is gone (like _peak)."""
        if self.proc.returncode is not None:     # reaped: the pid may already belong to another process, so it is not read again
            return self._cpu
        v = _cpu_s(self.pid)
        if v is not None:
            self._cpu = max(self._cpu or 0.0, v)
        return self._cpu

    def tail(self) -> str:
        try:
            with open(self.log_path, "rb") as fh:
                fh.seek(0, os.SEEK_END)
                fh.seek(max(0, fh.tell() - 2048))
                lines = [x for x in fh.read().decode("utf-8", "replace").splitlines() if x.strip()]
            return lines[-1][:300] if lines else ""
        except OSError:
            return ""


class ShardHandle:
    """Several processes that together are one job (the Prism pre-compute runs two workers side by side)."""
    def __init__(self, parts: List[Handle]) -> None:
        self.parts, self.pid = parts, parts[0].pid

    def poll(self) -> Optional[int]:
        codes = [p.poll() for p in self.parts]
        if any(c is None for c in codes):
            return None
        bad = [c for c in codes if c not in (0, None)]
        return bad[0] if bad else 0

    def terminate(self) -> None:
        for p in self.parts:
            p.terminate()

    def kill(self) -> None:
        for p in self.parts:
            p.kill()

    def last_activity(self) -> float:
        return max(p.last_activity() for p in self.parts)

    def rss_mb(self) -> Optional[int]:
        v = [p.rss_mb() for p in self.parts]
        return sum(x for x in v if x) or None

    def cpu_s(self) -> Optional[float]:
        """task #743 (15 Dec 2026): the CPU seconds of all the parts together; a part with no reading yet adds nothing."""
        v = [x for x in (p.cpu_s() for p in self.parts) if x is not None]
        return sum(v) if v else None

    def tail(self) -> str:
        return self.parts[0].tail()


LIGHT_NICE = 10   # every other job (light, hourly ones such as doc-index and doc-articles) below the website too, just above the bulk loads (9 Dec 2026)
JOB_DB_POOL_MAX = int(os.environ.get("JOB_DB_POOL_MAX") or 4)   # database connections one job process may hold at once (the website keeps 10)


def job_nice(cls: str, bulk_nice: int) -> int:
    """CPU priority of a job process. When the server's two CPUs are busy the website is served first (9 Dec 2026: pages took 3 to 6 s while the jobs
    ran at the website's own priority): bulk and audit loads at `bulk_nice` (15), every other job at LIGHT_NICE. Only an on-demand build, which a member
    is waiting for on the page, keeps the website's priority. A lower priority never stops or skips a job: it only waits for idle CPU first."""
    if cls == "ondemand":
        return 0
    return bulk_nice if cls in ("bulk", "audit") else LIGHT_NICE


def job_env(job_name: str, cls: str) -> Dict[str, str]:
    """What a job process gets beyond the container's environment. FINLIT_DB_POOL_MAX caps its database pool (Store.connect) so a few job processes
    cannot take the connections and the database's attention the website needs; an on-demand build keeps the full pool."""
    env = {"FINLIT_JOB_NAME": job_name}
    if cls != "ondemand":
        env["FINLIT_DB_POOL_MAX"] = str(max(2, JOB_DB_POOL_MAX))
    return env


class ProcessRunner:
    def __init__(self, python: Optional[str] = None, log_dir: str = "/tmp", nice: int = 15, oom_adj: int = 500, cwd: Optional[str] = None) -> None:  # nosec B108 - the container's own /tmp, where the job logs have always been
        self.python, self.log_dir, self.nice, self.oom_adj, self.cwd = python or os.environ.get("PYTHON") or sys.executable, Path(log_dir), nice, oom_adj, cwd
        self.hb_dir = self.log_dir / "finlit-jobs"

    def _preexec(self, nice: int, oom: int):
        def fn() -> None:    # runs in the child before exec: lower CPU priority, and the first to be killed when memory runs out
            try:
                os.nice(nice)
            except OSError:
                pass
            try:
                with open("/proc/self/oom_score_adj", "w") as fh:
                    fh.write(str(oom))
            except OSError:
                pass
        return fn

    def start(self, job: Job, extra_env: Optional[Mapping[str, str]] = None) -> Handle:
        self.hb_dir.mkdir(parents=True, exist_ok=True)
        parts: List[Handle] = []
        for k in range(job.shards):
            tag = job.name if job.shards == 1 else f"{job.name}-{k}"
            log_path, hb_path = self.log_dir / f"job-{tag}.log", self.hb_dir / f"{tag}.hb"
            try:
                if log_path.stat().st_size > 20 * 1024 * 1024:     # keep the log files from growing for ever
                    log_path.replace(log_path.with_suffix(".log.1"))
            except OSError:
                pass
            hb_path.touch()
            env = {**os.environ, "MALLOC_ARENA_MAX": os.environ.get("MALLOC_ARENA_MAX", "2"), **job_env(job.name, job.cls), "FINLIT_JOB_HEARTBEAT": str(hb_path), **(extra_env or {})}
            args = [self.python, *job.argv]
            if job.shards > 1:
                args += ["--shard", f"{k}/{job.shards}"]
            with open(log_path, "ab") as out:
                out.write(f"\n--- {time.strftime('%F %T')} start {job.name}\n".encode())
                proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, env=env, cwd=self.cwd,  # nosec B603 - fixed list, no shell
                                        start_new_session=True, preexec_fn=self._preexec(job_nice(job.cls, self.nice), self.oom_adj))  # nosec B602
            parts.append(ProcHandle(proc, log_path, hb_path))
        return parts[0] if len(parts) == 1 else ShardHandle(parts)

    def reap_orphan(self, pid: Optional[int]) -> bool:
        """A job process left over from a supervisor that died: stop its whole process group, but only if the pid still looks like one of ours."""
        if not pid or not pid_alive(pid):
            return False
        try:
            cmd = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace")
        except OSError:
            return False
        if " -m finlit." not in cmd:
            return False
        return kill_group(pid, signal.SIGKILL)
