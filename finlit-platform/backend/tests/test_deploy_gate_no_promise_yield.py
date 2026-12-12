"""12 Dec 2026: a job with no time promise never makes a move of the jobs container wait (deploy_gate.yields_to_move, Supervisor._move_yields).

Live on 12 Dec: a move was pending from 01:44 UTC and drained from 03:44. finedge-capture (audit lane, sla none, resumable, work always waiting,
min_gap 5 min) finished at 03:31 and started again at 03:31:39, the move still batching, so at the drain point it was running and the drain waited for
its whole run (up to its 55-minute limit) while sectors, rotation-sets and doc-history were held "waiting for a deploy".
"""
import json
from datetime import timedelta

import pytest

from finlit.jobs import deploy_gate as dg
from finlit.jobs.causes import CAUSES, SYSTEM_CAUSES, cause_of
from finlit.jobs.registry import Sla, by_name
from finlit.jobs.supervisor import MOVE_YIELD_TEXT
from test_deploy_gate import FakeRedis, FakeStore, beat
from test_jobs_supervisor import NOON, audit, bulk, make

def flag(now, mode, waiting=("finedge-capture",), pending_min=107.0):
    since = now.timestamp() - pending_min * 60
    return json.dumps({"sha": "jobs-a794f20d5d3e5ca4", "since": since, "mode": mode, "waitingFor": list(waiting), "maxMinutes": 295.0,
                       "drainAt": since + 120 * 60})


def capture_job():
    return by_name()["finedge-capture"]


async def work_waiting():
    return True


async def last_run(sup, name):
    return [r for r in sup.state.runs if r["job"] == name and r["status"] != "skipped"][-1]


@pytest.mark.asyncio
async def test_finedge_capture_restarted_while_batching_pauses_at_the_drain_point_and_the_move_goes():
    """The live sequence: a run ends 13 minutes before the drain point, the next starts at once (batching holds nothing), then the drain begins.
    Before the fix the drain waited for that whole run; now the capture pauses, does not start again while the move drains, and the gate says go."""
    job = capture_job()
    assert job.cls == "audit" and job.resumable and job.sla.kind == "none" and job.probe == "finedge-capture" and not job.deploy_hold_exempt
    sup, clock = make([job], probes={"finedge-capture": work_waiting})
    sup.signals.redis = FakeRedis({dg.HOLD_KEY: flag(clock.now(), "batching", pending_min=50)})
    await sup.step()
    assert sup.runner.started == ["finedge-capture"]
    clock.advance(minutes=57)
    sup.runner.of("finedge-capture").finish(0)                          # 03:31: the run ends ok
    await sup.step()
    clock.advance(minutes=6)                                             # min_gap_min 5: work waiting, so it is due again
    sup.signals.redis = FakeRedis({dg.HOLD_KEY: flag(clock.now(), "batching", pending_min=107)})
    await sup.step()
    assert sup.runner.started == ["finedge-capture", "finedge-capture"]  # batching: nothing is held, it starts again (13 min before the drain point)

    clock.advance(minutes=13)                                            # 03:44: the drain point
    sup.signals.redis = FakeRedis({dg.HOLD_KEY: flag(clock.now(), "draining", pending_min=120)})
    await sup.step()
    assert sup.running["finedge-capture"].kill_cause == "move-yield"     # asked to stop (SIGTERM); the next round of the loop records the end
    clock.advance(seconds=5)
    await sup.step()
    assert "finedge-capture" not in sup.running                          # paused: the move no longer waits for a job with no time promise
    run = await last_run(sup, "finedge-capture")
    assert run["status"] == "killed" and run["reason"] == MOVE_YIELD_TEXT and run["counts"]["cause"] == "move-yield"
    st = (await sup.state.load_all())["finedge-capture"]
    assert st.consecutive_failures == 0 and st.held_until is None and st.state == "waiting"

    for _ in range(4):                                                   # work still waiting, its retry due: it still does not start while the move drains
        clock.advance(minutes=3)
        sup.signals.redis = FakeRedis({dg.HOLD_KEY: flag(clock.now(), "draining", pending_min=125)})
        await sup.step()
    assert sup.runner.started.count("finedge-capture") == 2
    st = (await sup.state.load_all())["finedge-capture"]
    assert st.state == "waiting" and st.state_reason.startswith("waiting for a deploy")

    running = sup.signals.beats[-1]["running"]
    assert running == []
    r = FakeRedis(beat(running, at=clock.now().timestamp(), started=clock.now().timestamp() - 5 * 3600))
    d = await dg.check(FakeStore(r), "jobs-a794f20d5d3e5ca4", env={}, now=clock.now().timestamp(), pending_since=clock.now().timestamp() - 140 * 60)
    assert d.go                                                          # nothing long runs: the move goes now, not at the 295-minute bound

    sup.signals.redis = FakeRedis({dg.HOLD_KEY: json.dumps({"sha": "x", "since": clock.now().timestamp(), "deploying": True, "mode": "deploying"})})
    clock.advance(minutes=1)
    await sup.step()
    assert sup.runner.started.count("finedge-capture") == 2              # nor while the new version goes out
    sup.signals.redis = FakeRedis()                                      # released after the move
    clock.advance(minutes=1)
    await sup.step()
    assert sup.runner.started.count("finedge-capture") == 3              # it continues where it stopped


@pytest.mark.asyncio
async def test_it_keeps_working_while_the_move_waits_for_a_job_with_a_promise_then_pauses():
    """The drain lasts as long as the jobs with a promise need: while ingest runs, the capture goes on; once ingest is done it pauses."""
    sup, clock = make([bulk("ingest", 10, max_runtime_min=90, resumable=True, sla=Sla("hours", 30)), capture_job()],
                      probes={"finedge-capture": work_waiting})
    await sup.step()
    assert set(sup.runner.started) == {"ingest", "finedge-capture"}
    clock.advance(minutes=10)
    sup.signals.redis = FakeRedis({dg.HOLD_KEY: flag(clock.now(), "draining", waiting=("ingest", "finedge-capture"), pending_min=125)})
    await sup.step()
    assert set(sup.running) == {"ingest", "finedge-capture"}             # ingest has a promise and finishes by itself; the capture keeps working meanwhile
    sup.runner.of("ingest").finish(0)
    clock.advance(minutes=5)
    await sup.step()
    clock.advance(seconds=5)
    await sup.step()
    assert set(sup.running) == set()                                     # ingest done: the capture pauses, nothing new starts
    assert (await last_run(sup, "finedge-capture"))["counts"]["cause"] == "move-yield"


@pytest.mark.asyncio
async def test_jobs_with_a_promise_are_never_stopped_for_a_move():
    """Only resumable long jobs with sla none pause; a job with a promise (sectors' session promise, coverage's 30 hours) finishes by itself."""
    sup, clock = make([bulk("sectors", 13, max_runtime_min=90, resumable=True, sla=Sla("session", 16)),
                       audit("coverage", 62, max_runtime_min=22, sla=Sla("hours", 30))])
    await sup.step()
    assert set(sup.runner.started) == {"sectors", "coverage"}
    clock.advance(minutes=10)
    sup.signals.redis = FakeRedis({dg.HOLD_KEY: flag(clock.now(), "draining", waiting=("sectors", "coverage"), pending_min=125)})
    await sup.step()
    assert set(sup.running) == {"sectors", "coverage"}


@pytest.mark.asyncio
async def test_a_no_promise_job_that_is_not_resumable_or_is_exempt_is_not_stopped():
    sup, clock = make([audit("oneshot", 90, sla=Sla("none")), audit("quick", 91, sla=Sla("none"), resumable=True, deploy_hold_exempt=True)],
                      cfg=__import__("jobs_fakes").config(audit_cap=2))
    await sup.step()
    assert set(sup.runner.started) == {"oneshot", "quick"}
    sup.signals.redis = FakeRedis({dg.HOLD_KEY: flag(clock.now(), "draining", waiting=("oneshot", "quick"), pending_min=125)})
    clock.advance(minutes=2)
    await sup.step()
    assert set(sup.running) == {"oneshot", "quick"}


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["batching", None])
async def test_batching_or_no_flag_never_stops_the_capture(mode):
    sup, clock = make([capture_job()], probes={"finedge-capture": work_waiting})
    await sup.step()
    if mode:
        sup.signals.redis = FakeRedis({dg.HOLD_KEY: flag(clock.now(), mode, pending_min=60)})
    clock.advance(minutes=5)
    await sup.step()
    assert "finedge-capture" in sup.running


@pytest.mark.asyncio
async def test_no_long_job_starts_while_draining_on_any_path():
    """Work waiting (the probe), a retry that is due and a forced run (stale data) all go through the same blocker: none starts a long job while a
    move drains, unless the job is deploy_hold_exempt."""
    sup, clock = make([capture_job(), bulk("score", 20), bulk("presets", 21, deploy_hold_exempt=True)], probes={"finedge-capture": work_waiting})
    sup.signals.redis = FakeRedis({dg.HOLD_KEY: flag(clock.now(), "draining", pending_min=125)})
    await sup.state.ensure(sup.jobs, clock.now())
    states = await sup.state.load_all()
    states["score"].retry_at = clock.now() - timedelta(minutes=1)
    states["score"].last_status = "timeout"
    states["finedge-capture"].forced_at = clock.now()
    for s in states.values():
        await sup.state.save(s)
    await sup.step()
    assert sup.runner.started == ["presets"]


def test_which_registry_jobs_yield_to_a_move():
    jobs = by_name()
    ylds = {n for n, j in jobs.items() if dg.yields_to_move(j)}
    assert {"finedge-capture", "finedge-export", "data-shadow"} <= ylds
    for n in ylds:
        j = jobs[n]
        assert j.sla.kind == "none" and j.resumable and j.cls in dg.LONG_CLASSES and not j.deploy_hold_exempt
    assert not ylds & {"sectors", "ingest", "prism", "score", "technicals", "rotation-sets", "doc-history", "coverage", "integrity"}


def test_a_draining_flag_outlives_a_website_deploy_between_two_checks():
    """deploy.sh: a website deploy can take longer than 15 minutes, and the flag used to lapse mid-drain, so new long jobs started in the drain."""
    assert dg.hold_ttl_s({"mode": "draining"}) == dg.DRAINING_TTL_S > dg.HOLD_TTL_S
    assert dg.hold_ttl_s({"mode": "batching"}) == dg.HOLD_TTL_S
    assert dg.hold_ttl_s({"mode": "deploying", "deploying": True}) == dg.DEPLOYING_TTL_S
    assert dg.draining({"mode": "draining"}) and dg.draining({"deploying": True}) and not dg.draining({"mode": "batching"}) and not dg.draining(None)


@pytest.mark.asyncio
async def test_check_writes_the_longer_ttl_while_draining():
    T = 1_800_000_000.0
    r = FakeRedis(beat(["ingest"], at=T + 125 * 60))
    d = await dg.check(FakeStore(r), "abc", env={}, now=T + 125 * 60, pending_since=T)
    assert not d.go and json.loads(r.data[dg.HOLD_KEY])["mode"] == "draining" and r.ttl[dg.HOLD_KEY] == dg.DRAINING_TTL_S


def test_the_pause_for_a_move_is_its_own_cause_and_not_the_jobs_fault():
    assert "move-yield" in CAUSES and "move-yield" in SYSTEM_CAUSES
    assert cause_of("killed", MOVE_YIELD_TEXT) == "move-yield"
    assert cause_of("killed", "paused for the sectors job (owner, 21 Nov 2026); it continues when that has finished") == "paused"


@pytest.mark.asyncio
async def test_the_capture_steps_aside_for_a_job_that_must_run_alone():
    """12 Dec 2026, right after the move: finedge-capture started first, and rotation-sets (needs about 700 MB, more than the container has free
    with no job running) waited for its whole run, with sectors and doc-history queued behind it. Now the capture pauses for it and continues after."""
    from finlit.jobs.supervisor import ALONE_SETTLE_S, ALONE_YIELD_TEXT
    wanted = {"rot": False}

    async def rot_probe():
        return wanted["rot"]

    rot = bulk("rotation-sets", 17, weight_mb=600, max_runtime_min=45, probe="rot", min_gap_min=30, catchup=False)
    sup, clock = make([rot, capture_job()], free=650, probes={"finedge-capture": work_waiting, "rot": rot_probe})
    sup.resources.capacity_mb = lambda: 800
    sup._idle_free.append((clock.now().timestamp() - 60, 689))
    await sup.step()
    assert sup.runner.started == ["finedge-capture"]
    wanted["rot"] = True
    sup.resources.free_mb = 534
    clock.advance(seconds=301)                                           # the probe is read again: rotation-sets has work, needs 700 MB, runs alone
    await sup.step()
    assert sup.running["finedge-capture"].kill_cause == "paused"
    clock.advance(seconds=5)
    await sup.step()
    run = await last_run(sup, "finedge-capture")
    assert run["status"] == "killed" and run["reason"] == ALONE_YIELD_TEXT.format(job="rotation-sets")
    assert (await sup.state.load_all())["finedge-capture"].consecutive_failures == 0
    for _ in range(int(ALONE_SETTLE_S // 61) + 3):                        # the capture's retry is due, but nothing starts beside the job that runs alone
        clock.advance(seconds=61)
        await sup.step()
        if "rotation-sets" in sup.running:
            break
    assert sup.runner.started == ["finedge-capture", "rotation-sets"]
    sup.runner.of("rotation-sets").finish(0)
    sup.resources.free_mb = 900
    clock.advance(seconds=61)
    await sup.step()
    assert sup.runner.started[-1] == "finedge-capture"                   # it continues afterwards


@pytest.mark.asyncio
async def test_the_capture_keeps_running_while_the_job_that_runs_alone_waits_for_a_job_with_a_promise():
    rot = bulk("rotation-sets", 17, weight_mb=600, max_runtime_min=45, probe="rot", min_gap_min=30, catchup=False)
    wanted = {"rot": False}

    async def rot_probe():
        return wanted["rot"]

    ingest = audit("coverage", 62, weight_mb=100, max_runtime_min=22, sla=Sla("hours", 30))
    sup, clock = make([rot, ingest, capture_job()], free=650, probes={"finedge-capture": work_waiting, "rot": rot_probe},
                      cfg=__import__("jobs_fakes").config(audit_cap=2))
    sup.resources.capacity_mb = lambda: 800
    sup._idle_free.append((clock.now().timestamp() - 60, 689))
    await sup.step()
    assert set(sup.running) == {"coverage", "finedge-capture"}
    wanted["rot"] = True
    sup.resources.free_mb = 434
    clock.advance(seconds=301)
    await sup.step()
    assert set(sup.running) == {"coverage", "finedge-capture"} and all(r.term_at is None for r in sup.running.values())
    assert "runs alone" in (await sup.state.load_all())["rotation-sets"].state_reason


async def _late(sup, name, clock, hours=44):
    await sup.state.ensure(sup.jobs, clock.now())
    st = (await sup.state.load_all())[name]
    st.last_success_at = clock.now() - timedelta(hours=hours)
    await sup.state.save(st)


@pytest.mark.asyncio
async def test_a_late_job_waiting_for_memory_gets_it_before_a_no_promise_job():
    """12 Dec 2026, after the 05:52 UTC move: finedge-capture (about 180 MB) started in the memory sectors (44 hours late, needs about 550 MB) was
    waiting for. Now the capture does not start while a late job with a promise waits for memory, and one already running pauses for it."""
    from finlit.jobs.supervisor import LATE_YIELD_TEXT
    sectors = bulk("sectors", 13, weight_mb=450, max_runtime_min=90, resumable=True, sla=Sla("hours", 16))
    sup, clock = make([sectors, capture_job()], free=520, probes={"finedge-capture": work_waiting})
    sup._idle_free.append((clock.now().timestamp() - 60, 689))          # as live: 689 MB free with no job running, so sectors fits once memory frees
    await _late(sup, "sectors", clock)
    await sup.step()
    assert sup.runner.started == []                                      # 520 free, sectors needs 550: it waits, and the capture does not take the memory
    st = await sup.state.load_all()
    assert st["sectors"].state_reason.startswith("waiting for memory") and "runs alone" not in st["sectors"].state_reason
    assert st["finedge-capture"].state_reason.startswith("waiting: sectors is late and needs the memory first")
    sup.resources.free_mb = 700
    clock.advance(seconds=61)
    await sup.step()
    assert sup.runner.started[0] == "sectors"


@pytest.mark.asyncio
async def test_a_running_capture_pauses_for_a_late_job_waiting_for_memory_and_continues_after():
    from finlit.jobs.supervisor import LATE_YIELD_TEXT
    sectors = bulk("sectors", 13, weight_mb=450, max_runtime_min=90, resumable=True, sla=Sla("hours", 16), probe="sec", catchup=False)
    wanted = {"sec": False}

    async def sec_probe():
        return wanted["sec"]

    sup, clock = make([sectors, capture_job()], free=700, probes={"finedge-capture": work_waiting, "sec": sec_probe})
    await sup.step()
    assert sup.runner.started == ["finedge-capture"]
    await _late(sup, "sectors", clock)                                    # sectors becomes late (its promise is past) while the capture runs
    sup.resources.free_mb = 520
    clock.advance(seconds=301)
    await sup.step()
    assert sup.running["finedge-capture"].kill_cause == "paused"
    clock.advance(seconds=5)
    sup.resources.free_mb = 700                                          # the capture's memory comes back
    await sup.step()
    run = await last_run(sup, "finedge-capture")
    assert run["reason"] == LATE_YIELD_TEXT.format(job="sectors") and (await sup.state.load_all())["finedge-capture"].consecutive_failures == 0
    clock.advance(seconds=61)
    await sup.step()
    assert "sectors" in sup.running


@pytest.mark.asyncio
async def test_a_job_inside_its_promise_waiting_for_memory_does_not_stop_the_capture():
    sectors = bulk("sectors", 13, weight_mb=450, max_runtime_min=90, resumable=True, sla=Sla("hours", 16), probe="sec", catchup=False)
    wanted = {"sec": False}

    async def sec_probe():
        return wanted["sec"]

    sup, clock = make([sectors, capture_job()], free=700, probes={"finedge-capture": work_waiting, "sec": sec_probe})
    await sup.step()
    await _late(sup, "sectors", clock, hours=2)
    wanted["sec"] = True
    sup.resources.free_mb = 520
    clock.advance(seconds=301)
    await sup.step()
    assert "finedge-capture" in sup.running and sup.running["finedge-capture"].term_at is None
    assert (await sup.state.load_all())["sectors"].state_reason.startswith("waiting for memory")
