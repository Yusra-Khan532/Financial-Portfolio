"""Simulate a day of the job queue, before and after "light jobs in the gap" (18 Dec 2026), on the real supervisor.

    python scripts/jobs_between_sim.py STATUS.json [--hours 24]

STATUS.json is a saved GET /api/jobs/status. Each light or bulk job with a measured weight runs as a job due every hour (its real schedule is not
replayed: the simulation compares the queue, not the calendar), with its weight the gate's own (weightMb) and its run time its last run (from
lastAttemptAt to lastSuccessAt; 120 s when unknown, never shorter). The container has the measured idle free memory (memoryGate.idleFreeMb)
less what the running jobs take. The real Supervisor decides every minute, once with the gap rule and once without it. Printed: the minutes
each job waited while due, per job, before and after. Nothing here touches a database or a server.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tests"))
from finlit.jobs.registry import Job, Sla  # noqa: E402
from finlit.jobs import supervisor as S  # noqa: E402
from jobs_fakes import FakeClock, FakePause, FakeResources, FakeRunner, FakeSignals, config  # noqa: E402
from finlit.jobs.state import MemoryState  # noqa: E402


def jobs_of(status: dict):
    out, runtime = [], {}
    for j in status["jobs"]:
        if j["class"] not in ("light", "bulk") or not j.get("weightMb"):
            continue
        a, b = j.get("lastAttemptAt"), j.get("lastSuccessAt")
        rt = 120.0
        if a and b:
            t = (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds()
            if 0 < t < 7200:
                rt = max(t, 30.0)
        runtime[j["name"]] = rt
        out.append(Job(j["name"], (j["name"],), cls=j["class"], priority=int(j.get("priority") or 50), weight_mb=int(j["weightMb"]),
                       interval_min=60, sla=Sla("none"), max_runtime_min=max(5, rt / 60 * 3)))
    return out, runtime


async def run(status: dict, hours: float, gap: bool) -> dict:
    jobs, runtime = jobs_of(status)
    idle = float((status.get("memoryGate") or {}).get("idleFreeMb") or 153)
    clock = FakeClock(datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc))
    res = FakeResources(idle)
    sup = S.Supervisor(jobs=jobs, state=MemoryState(), runner=FakeRunner(clock), resources=res, signals=FakeSignals(), pause=FakePause(), clock=clock,
                       config=config(), env={})
    sup.runtimes = {n: (rt * 1.1 if gap else None) for n, rt in runtime.items()}
    sup._weights_mono = 1e18                                       # keep the runtimes set here (no reread from the empty state)
    waited = {j.name: 0.0 for j in jobs}
    started_at = {}
    for _ in range(int(hours * 60)):
        for name, t0 in list(started_at.items()):
            if (clock.now() - t0).total_seconds() >= runtime[name]:
                sup.runner.of(name).finish(0)
                del started_at[name]
        res.free_mb = idle - sum(sup.weight_mb(sup.jobs[n]) for n in started_at)
        before = set(sup.runner.started)
        await sup.step()
        for n in sup.runner.started[len(before):] if False else [n for n in sup.runner.started if n not in started_at and n in sup.running]:
            started_at.setdefault(n, clock.now())
        st = await sup.state.load_all()
        for n, s in st.items():
            if s.state == "waiting":
                waited[n] += 1
        clock.advance(seconds=60)
    waited["__starts__"] = float(len(sup.runner.started))
    return waited


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("status")
    ap.add_argument("--hours", type=float, default=24)
    a = ap.parse_args()
    status = json.load(open(a.status))
    before = asyncio.run(run(status, a.hours, False))
    after = asyncio.run(run(status, a.hours, True))
    sb, sa = before.pop("__starts__"), after.pop("__starts__")
    print(f"runs started in {a.hours:g} h: before {sb:.0f}, after {sa:.0f}")
    rows = sorted(before, key=lambda n: -(before[n] - after[n]))
    print(f"| job | minutes waiting before | after | change |\n| --- | ---: | ---: | ---: |")
    for n in rows:
        if before[n] or after[n]:
            print(f"| {n} | {before[n]:.0f} | {after[n]:.0f} | {after[n] - before[n]:+.0f} |")
    print(f"| **all jobs** | {sum(before.values()):.0f} | {sum(after.values()):.0f} | {sum(after.values()) - sum(before.values()):+.0f} |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
