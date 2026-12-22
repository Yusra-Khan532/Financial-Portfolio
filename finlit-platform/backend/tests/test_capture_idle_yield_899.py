"""22 Dec 2026 (for #899, the coordinator, from data-even's read at 01:28 UTC): price-sections was 64.7 hours late, holding the run-alone turn
("finedge-capture first finish"), while finedge-capture held the memory and sent no request. Until FinEdge's access ends the capture counts as
overdue whenever due (Job.due_by), so at night it is not stopped for a run-alone job (test_jobs_finedge_due_by). That standing now holds only while
it works: a pass that has run IDLE_YIELD_S and sent no request for IDLE_YIELD_S steps aside for a run-alone job or a late job waiting for memory,
and continues once that job has started. A working capture, a capture with nobody waiting, and a mark that cannot be read change nothing."""
from datetime import timedelta

import pytest

from finlit import finedge_capture as fc
from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla, build_jobs
from finlit.jobs.supervisor import ALONE_YIELD_TEXT, IDLE_YIELD_S

from test_jobs_fair_turn import world
from test_jobs_finedge_due_by import IDLE, NIGHT, capture as _capture
from test_jobs_supervisor import make, settle

KEY = "finedge:capture:last_request"


class KV:
    def __init__(self, broken=False):
        self.d, self.broken = {}, broken

    async def get(self, k):
        if self.broken:
            raise ConnectionError("redis is down")
        return self.d.get(k)

    async def set(self, k, v, ex=None):
        self.d[k] = v


def capture():
    return _capture(progress_key=KEY)


async def _night(kv):
    """A late world job that runs alone waits for memory at night while the capture runs (as on 22 Dec at 01:38 UTC)."""
    sup, clock = make([world("world-cluster", 21), capture()], free=IDLE, now=NIGHT)
    sup.signals.redis = kv
    at = NIGHT - timedelta(hours=2)
    await sup.state.save(JobState(job="world-cluster", first_seen_at=NIGHT - timedelta(days=5), last_attempt_at=at, last_success_at=at))
    await sup.state.save(JobState(job="finedge-capture", first_seen_at=NIGHT - timedelta(days=10), last_attempt_at=NIGHT - timedelta(minutes=30),
                                  last_success_at=NIGHT - timedelta(minutes=30)))
    sup.resources.free_mb = IDLE
    for _ in range(3):
        await settle(sup, clock, 60)
        if "finedge-capture" in sup.running:
            break
    assert "finedge-capture" in sup.running
    return sup, clock


async def _run(sup, clock, kv, minutes, sending):
    """`minutes` of one-minute ticks; the capture sends a request each minute when `sending`. Returns the minute it was stopped, or None."""
    for m in range(1, minutes + 1):
        h = sup.runner.of("finedge-capture")
        h.touch()
        if sending:
            kv.d[KEY] = str(clock.now().timestamp())
        sup.resources.free_mb = IDLE - 130
        await settle(sup, clock, 60)
        if h.terminated:
            return m
    return None


async def test_a_capture_sending_nothing_for_ten_minutes_steps_aside_for_the_job_that_runs_alone():
    """Fails on the old rules: the capture held the memory for its whole pass while sending nothing."""
    kv = KV()
    sup, clock = await _night(kv)
    stopped = await _run(sup, clock, kv, 20, sending=False)
    assert stopped is not None and stopped * 60 >= IDLE_YIELD_S - 120                # not before it had ten minutes to send something
    for _ in range(3):
        await settle(sup, clock, 60)
    paused = [r for r in sup.state.runs if r["job"] == "finedge-capture" and r["status"] == "killed"]
    assert paused and ALONE_YIELD_TEXT.format(job="world-cluster")[:40] in str(paused[-1])
    assert "world-cluster" in sup.running                                           # the job that runs alone has its turn


async def test_a_capture_that_works_keeps_its_standing():
    kv = KV()
    sup, clock = await _night(kv)
    assert await _run(sup, clock, kv, 25, sending=True) is None


async def test_a_capture_that_stopped_sending_steps_aside_ten_minutes_after_its_last_request():
    kv = KV()
    sup, clock = await _night(kv)
    assert await _run(sup, clock, kv, 12, sending=True) is None
    stopped = await _run(sup, clock, kv, 15, sending=False)
    assert stopped is not None and 9 <= stopped <= 12


@pytest.mark.parametrize("kv", [None, KV(broken=True)])
async def test_a_mark_that_cannot_be_read_counts_as_working(kv):
    sup, clock = await _night(kv or KV())
    sup.signals.redis = kv
    assert await _run(sup, clock, KV(), 20, sending=False) is None


async def test_with_nobody_waiting_an_idle_capture_runs_on():
    sup, clock = make([capture()], free=IDLE, now=NIGHT)
    kv = KV()
    sup.signals.redis = kv
    await sup.state.save(JobState(job="finedge-capture", first_seen_at=NIGHT - timedelta(days=10), last_attempt_at=NIGHT - timedelta(minutes=30),
                                  last_success_at=NIGHT - timedelta(minutes=30)))
    await settle(sup, clock, 60)
    assert "finedge-capture" in sup.running
    assert await _run(sup, clock, kv, 25, sending=False) is None


def test_the_live_capture_declares_its_progress_key():
    jobs = {j.name: j for j in build_jobs()}
    assert jobs["finedge-capture"].progress_key == fc.PROGRESS_KEY == KEY
    assert [n for n, j in jobs.items() if j.progress_key] == ["finedge-capture"]


async def test_each_request_marks_the_time_at_most_every_thirty_seconds_and_a_broken_redis_never_stops_it():
    class C:
        pass
    c, kv = C(), KV()
    c.progress_redis = kv
    await fc.note_request(c, now=1000.0)
    await fc.note_request(c, now=1010.0)
    assert kv.d[KEY] == "1000"
    await fc.note_request(c, now=1031.0)
    assert kv.d[KEY] == "1031"
    c2 = C()
    c2.progress_redis = KV(broken=True)
    c2.progress_redis.set = None                                 # calling it raises TypeError: swallowed
    await fc.note_request(c2, now=5.0)
    await fc.note_request(C(), now=5.0)                          # no Redis at all: nothing to do


@pytest.mark.parametrize("sending", [False, True])
async def test_at_night_an_idle_capture_pauses_for_a_late_job_waiting_for_memory_and_a_working_one_does_not(sending):
    """The same for a job past its promise that waits for memory (price-sections' case had both: it ran alone and was 64.7 hours late)."""
    from finlit.jobs.supervisor import LATE_YIELD_TEXT
    from test_jobs_supervisor import bulk
    sectors = bulk("sectors", 13, weight_mb=450, max_runtime_min=90, resumable=True, sla=Sla("hours", 16), probe="sec", catchup=False)
    late_now = {"sec": False}

    async def sec_probe():
        return late_now["sec"]

    async def work():
        return True
    sup, clock = make([sectors, capture()], free=700, now=NIGHT, probes={"finedge-capture": work, "sec": sec_probe})
    kv = KV()
    sup.signals.redis = kv
    await sup.state.save(JobState(job="finedge-capture", first_seen_at=NIGHT - timedelta(days=10), last_attempt_at=NIGHT - timedelta(minutes=30),
                                  last_success_at=NIGHT - timedelta(minutes=30)))
    sup._idle_free.append((clock.now().timestamp() - 60, 689))
    await sup.step()
    assert "finedge-capture" in sup.running
    await sup.state.ensure(sup.jobs, clock.now())
    st = (await sup.state.load_all())["sectors"]
    st.last_success_at = clock.now() - timedelta(hours=44)          # sectors is late while the capture runs
    await sup.state.save(st)
    paused_at = None
    for m in range(1, 16):
        sup.runner.of("finedge-capture").touch()
        if sending:
            kv.d[KEY] = str(clock.now().timestamp())
        sup.resources.free_mb = 520
        clock.advance(seconds=60)
        await sup.step()
        r = sup.running.get("finedge-capture")
        if r is not None and r.kill_cause == "paused":
            paused_at = m
            break
    if sending:
        assert paused_at is None                                      # working: keeps its standing until FinEdge ends (test_jobs_finedge_due_by)
    else:
        assert paused_at is not None and paused_at >= 9
        assert sup.running["finedge-capture"].kill_reason == LATE_YIELD_TEXT.format(job="sectors")
