"""deploy/aws/web-protect.sh (24 Dec 2026, task #912): the website's memory kept in RAM with memory.low, runtime only, one-step undo; and the two
figures that show it live (webCgLowMb, webLowEvents in finlit/webmem.py). A fake cgroup tree, a fake systemctl and a fake docker; nothing real."""
import os
import subprocess
from pathlib import Path

from finlit import webmem as W

SCRIPT = Path(__file__).resolve().parents[2] / "deploy" / "aws" / "web-protect.sh"
MB = 1048576

FAKE_SYSTEMCTL = r"""#!/usr/bin/env bash
# set-property --runtime UNIT MemoryLow=VALUE: writes VALUE (bytes; empty = 0) where the kernel would show it
echo "$*" >> "$CALLS"
[ "$1" = set-property ] && [ "$2" = --runtime ] || exit 9
unit="$3"; val="${4#MemoryLow=}"
[ -n "${FAIL_UNIT:-}" ] && [ "$unit" = "$FAIL_UNIT" ] && exit 1
case "$unit" in system.slice) d="$CG/system.slice" ;; *) d="$CG/system.slice/$unit" ;; esac
case "$val" in '') b=0 ;; *M) b=$(( ${val%M} * 1048576 )) ;; *) b="$val" ;; esac
[ -n "${SHORT_UNIT:-}" ] && [ "$unit" = "$SHORT_UNIT" ] && [ "$b" -gt 0 ] && b=$(( b - 4096 ))
echo "$b" > "$d/memory.low"
"""

FAKE_DOCKER = r"""#!/usr/bin/env bash
case "$1" in
  info) echo "systemd cgroup v2" ;;
  inspect) n="${@: -1}"; case "$n" in finlit-app-1) echo appid ;; finlit-db-1) echo dbid ;; *) exit 1 ;; esac ;;
esac
"""


def _tree(tmp_path, cgroup2=True):
    cg = tmp_path / "cg"
    sl = cg / "system.slice"
    for name, cur, swp in (("appid", 440, 300), ("dbid", 280, 120)):
        d = sl / f"docker-{name}.scope"
        d.mkdir(parents=True)
        (d / "memory.current").write_text(f"{cur * MB}\n")
        (d / "memory.swap.current").write_text(f"{swp * MB}\n")
        (d / "memory.low").write_text("0\n")
        (d / "memory.events").write_text("low 0\nhigh 0\nmax 0\noom 0\noom_kill 0\n")
    (sl / "memory.low").write_text("0\n")
    if cgroup2:
        (cg / "cgroup.controllers").write_text("cpuset cpu io memory pids\n")
    mi = tmp_path / "mountinfo"
    mi.write_text("35 24 0:30 / /sys/fs/cgroup rw,nosuid shared:9 - cgroup2 cgroup2 rw,nsdelegate,memory_recursiveprot\n")
    bins = tmp_path / "bin"
    bins.mkdir()
    for name, body in (("systemctl", FAKE_SYSTEMCTL), ("docker", FAKE_DOCKER)):
        (bins / name).write_text(body)
        (bins / name).chmod(0o755)
    return cg, mi, bins


def _run(tmp_path, *args, long="", **env):
    cg, mi, bins = tmp_path / "cg", tmp_path / "mountinfo", tmp_path / "bin"
    e = dict(os.environ, CG=str(cg), CGROUP_ROOT=str(cg), MOUNTINFO=str(mi), SYSTEMCTL=str(bins / "systemctl"), DOCKER=str(bins / "docker"),
             CALLS=str(tmp_path / "calls"), FINLIT_HOME=str(tmp_path / "home"), LONG_RUNNING_CMD=f"printf '{long}'")
    e.update(env)
    return subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True, env=e, timeout=30)


def _low(tmp_path, unit=None):
    d = tmp_path / "cg" / "system.slice"
    return int(((d / unit) if unit else d).joinpath("memory.low").read_text())


def _calls(tmp_path):
    p = tmp_path / "calls"
    return p.read_text().splitlines() if p.exists() else []


def test_status_is_read_only_and_names_what_it_reads(tmp_path):
    _tree(tmp_path)
    r = _run(tmp_path)
    assert r.returncode == 0, r.stderr
    assert "cgroup v2: yes" in r.stdout and "systemd cgroup v2" in r.stdout and "memory_recursiveprot: yes" in r.stdout
    assert "finlit-app-1" in r.stdout and " 440 " in r.stdout and " 300 " in r.stdout
    assert "finlit-redis-1     (not found)" in r.stdout
    assert _calls(tmp_path) == [], "status never calls systemctl"


def test_apply_sets_the_website_and_system_slice_and_undo_takes_both_back(tmp_path):
    _tree(tmp_path)
    r = _run(tmp_path, "apply", "350")
    assert r.returncode == 0, r.stdout + r.stderr
    assert _low(tmp_path) == 350 * MB and _low(tmp_path, "docker-appid.scope") == 350 * MB
    assert _low(tmp_path, "docker-dbid.scope") == 0, "only the website is protected"
    assert _calls(tmp_path) == ["set-property --runtime system.slice MemoryLow=350M",
                                "set-property --runtime docker-appid.scope MemoryLow=350M"], "runtime only: nothing that outlives a reboot"
    assert "before:" in r.stdout and "after:" in r.stdout
    assert "web-protect.sh undo" in r.stdout.splitlines()[-1], "apply ends with the one-step undo"
    log = (tmp_path / "home" / "state" / "web-protect.log").read_text()
    assert "applied" in log and "350 MB" in log
    u = _run(tmp_path, "undo")
    assert u.returncode == 0, u.stdout + u.stderr
    assert _low(tmp_path) == 0 and _low(tmp_path, "docker-appid.scope") == 0
    assert _calls(tmp_path)[-2:] == ["set-property --runtime docker-appid.scope MemoryLow=", "set-property --runtime system.slice MemoryLow="]
    assert "undone" in (tmp_path / "home" / "state" / "web-protect.log").read_text()


def test_apply_refuses_while_a_long_job_runs_or_the_jobs_cannot_be_read(tmp_path):
    _tree(tmp_path)
    r = _run(tmp_path, "apply", "350", long="company-brief")
    assert r.returncode == 4 and "company-brief" in r.stdout
    r = _run(tmp_path, "apply", "350", LONG_RUNNING_CMD="exit 1")
    assert r.returncode == 4 and "cannot be read" in r.stdout
    assert _calls(tmp_path) == [] and _low(tmp_path) == 0


def test_apply_refuses_a_size_outside_the_safe_range_and_a_server_without_cgroup_v2(tmp_path):
    _tree(tmp_path, cgroup2=False)
    for bad in ("", "abc", "63", "451", "500"):
        r = _run(tmp_path, "apply", bad)
        assert r.returncode == 2, (bad, r.stdout)
    r = _run(tmp_path, "apply", "350")
    assert r.returncode == 3 and "cgroup v2" in r.stdout
    assert _calls(tmp_path) == []


def test_apply_refuses_when_the_website_has_no_systemd_scope(tmp_path):
    _tree(tmp_path)
    r = _run(tmp_path, "apply", "350", WEB_CONTAINER="finlit-missing-1")
    assert r.returncode == 3 and "systemd cgroup driver" in r.stdout
    assert _calls(tmp_path) == []


def test_a_failed_or_unconfirmed_step_leaves_nothing_behind(tmp_path):
    _tree(tmp_path)
    r = _run(tmp_path, "apply", "350", FAIL_UNIT="docker-appid.scope")
    assert r.returncode == 5 and "put back" in r.stdout
    assert _low(tmp_path) == 0 and _low(tmp_path, "docker-appid.scope") == 0
    r = _run(tmp_path, "apply", "350", SHORT_UNIT="system.slice")       # the kernel shows another value than asked: taken back
    assert r.returncode == 6 and "taking it back" in r.stdout
    assert _low(tmp_path) == 0 and _low(tmp_path, "docker-appid.scope") == 0


def test_the_website_sample_shows_its_protection_and_how_often_it_was_not_enough(tmp_path):
    proc, cg = tmp_path / "self", tmp_path / "cgw"
    proc.mkdir()
    cg.mkdir()
    (proc / "status").write_text("VmRSS:\t  307200 kB\nVmSwap:\t  102400 kB\n")
    (cg / "memory.low").write_text(f"{350 * MB}\n")
    (cg / "memory.max").write_text("629145600\n")                     # 600m: the ceiling the deploy applied
    (cg / "memory.swap.max").write_text("max\n")                      # no swap limit: left out
    (cg / "memory.events").write_text("low 17\nhigh 0\nmax 2\noom 0\noom_kill 0\n")
    out = W.process(str(proc), str(cg), now=W.STARTED + 60)
    assert (out["webCgLowMb"], out["webLowEvents"]) == (350, 17)
    assert out["webCgMaxMb"] == 600 and "webCgSwapMaxMb" not in out
    (cg / "memory.low").write_text("0\n")
    assert W.process(str(proc), str(cg))["webCgLowMb"] == 0
    bare = W.process(str(tmp_path / "none"), str(tmp_path / "none"))
    assert not {"webCgLowMb", "webLowEvents", "webCgMaxMb", "webCgSwapMaxMb"} & set(bare)
