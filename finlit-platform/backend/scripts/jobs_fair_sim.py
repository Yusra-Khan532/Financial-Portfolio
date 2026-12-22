"""Simulate a day of the job queue on the live job table, with and without the fair turn (20 Dec 2026), on the real supervisor.

    python scripts/jobs_fair_sim.py STATUS.json [--hours 24]

STATUS.json is a saved GET /api/jobs/status (read-only). Unlike jobs_between_sim.py, the jobs are the real registry's (build_jobs: their real
rhythms, hours, windows, promises and priorities); each job's weight is the gate's own from the live table (weightMb), its run time its last run
(lastAttemptAt to lastSuccessAt, at least 60 s, 180 s when unknown), and its starting state its live one (last attempt, last success). The
container has the measured idle free memory (memoryGate.idleFreeMb) less what the running jobs take. Jobs that need a probe, a key or a visitor
answer as the simulation's empty environment makes them (no probe: not due), the same in both runs. The real Supervisor decides every minute,
once with the fair turn and once with the order before it. Printed: per job, the runs started and the hours it waited while due, before and
after; the jobs due at some point that never started. Nothing here touches a database or a server.
"""
from __future__ import annotations

import argparse
import logging
import asyncio
import json
import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tests"))
from finlit.jobs import supervisor as S  # noqa: E402
from finlit.jobs.due import JobState  # noqa: E402
from finlit.jobs.registry import build_jobs  # noqa: E402
from finlit.jobs.state import MemoryState  # noqa: E402
from jobs_fakes import FakeClock, FakePause, FakeResources, FakeRunner, FakeSignals, config  # noqa: E402


def _t(v):
    return datetime.fromisoformat(v) if v else None


async def run(status: dict, hours: float, fair: bool) -> dict:
    live = {j["name"]: j for j in status["jobs"]}
    jobs = [j for j in build_jobs({}) if j.name in live and live[j.name]["class"] in ("light", "bulk", "audit")]
    runtime = {}
    for j in jobs:
        a, b = _t(live[j.name].get("lastAttemptAt")), _t(live[j.name].get("lastSuccessAt"))
        t = (b - a).total_seconds() if a and b and b >= a else 0
        runtime[j.name] = max(60.0, t) if 0 < t < 7200 else 180.0
    idle = float((status.get("memoryGate") or {}).get("idleFreeMb") or 150)
    clock = FakeClock(datetime.fromisoformat(status["asOf"]))
    res = FakeResources(idle)
    state = MemoryState()
    sup = S.Supervisor(jobs=jobs, state=state, runner=FakeRunner(clock), resources=res, signals=FakeSignals(), pause=FakePause(), clock=clock,
                       config=config(), env={})
    weights = {n: int(live[n].get("weightMb") or 100) for n in sup.jobs}
    sup.weight_mb = lambda job: weights.get(job.name, job.weight_mb)          # the gate's live weights, never re-weighted here
    sup.refresh_weights = lambda now: asyncio.sleep(0)
    sup.runtimes, sup._weights_mono = {}, 1e18
    if not fair:
        sup.starved_h = lambda job, st, now: None                                # the order before the fair turn
    now = clock.now()
    await state.ensure(sup.jobs, now)
    for n in sup.jobs:
        lj = live[n]
        await state.save(JobState(job=n, first_seen_at=_t(lj.get("lastAttemptAt")) or now - timedelta(days=2),
                                  last_attempt_at=_t(lj.get("lastAttemptAt")), last_success_at=_t(lj.get("lastSuccessAt")),
                                  last_status="ok" if lj.get("lastSuccessAt") else None))
    waited = {n: 0 for n in sup.jobs}
    due_ever = set()
    started_at = {}
    for _ in range(int(hours * 60)):
        for name, t0 in list(started_at.items()):
            if (clock.now() - t0).total_seconds() >= runtime[name]:
                sup.runner.of(name).finish(0)
                del started_at[name]
        for name in started_at:
            sup.runner.of(name).touch()                                           # a running job shows it is alive (never "hung" here)
        res.free_mb = idle - sum(weights[n] for n in started_at)
        await sup.step()
        for n in sup.running:
            started_at.setdefault(n, clock.now())
        for n, s in (await state.load_all()).items():
            if s.state == "waiting":
                waited[n] += 1
                due_ever.add(n)
        clock.advance(seconds=60)
    starts = {n: sup.runner.started.count(n) for n in sup.jobs}
    return {"starts": starts, "waited": waited, "never": sorted(n for n in due_ever if not starts[n])}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("status")
    ap.add_argument("--hours", type=float, default=24)
    a = ap.parse_args()
    logging.disable(logging.WARNING)
    status = json.load(open(a.status))
    before, after = asyncio.run(run(status, a.hours, False)), asyncio.run(run(status, a.hours, True))
    print(f"live table {status.get('asOfIST')}, idle free {status['memoryGate'].get('idleFreeMb')} MB, {a.hours:g} h on the real supervisor")
    print(f"runs started: before {sum(before['starts'].values())}, after {sum(after['starts'].values())}")
    print(f"due but never started: before {len(before['never'])} {before['never']}")
    print(f"                       after  {len(after['never'])} {after['never']}")
    names = sorted(set(before["starts"]) | set(after["starts"]), key=lambda n: (-(before["waited"][n] - after["waited"][n]), n))
    print("| job | runs before | runs after | hours waiting before | after |\n| --- | ---: | ---: | ---: | ---: |")
    for n in names:
        if before["starts"][n] or after["starts"][n] or before["waited"][n] or after["waited"][n]:
            print(f"| {n} | {before['starts'][n]} | {after['starts'][n]} | {before['waited'][n] / 60:.1f} | {after['waited'][n] / 60:.1f} |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
