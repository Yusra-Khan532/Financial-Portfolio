"""23 Dec 2026 (for #899, the coordinator): every jobs move drained the FinEdge capture. At the drain point a capture run was stopped (move-yield:
no time promise), and the drain then held it with every other long job until the move. On the night of 22 to 23 Dec its 01:32 UTC run was stopped
at the 02:03 drain point and it was held from then until the move, while FinEdge access ends 26 Dec 23:59 IST and every capture hour counts.

Inside its capture-first hours (15:45 to 09:00 IST, until FinEdge ends: Supervisor._off_market_first, #2160) a running capture is no longer
stopped for a move. It finishes its run (its own 55-minute limit), the move waits for it as for any running long job (within the move's hard
bound), and the drain still keeps it from starting again, so the move goes in the gap after that run. By day (09:00-15:45 IST) and after FinEdge
ends nothing changes: it pauses at the drain point as before. Other jobs with no promise pause as before. No job is stopped or weakened."""
import json
from datetime import timedelta

import pytest

from finlit import finedge_end
from finlit.jobs import deploy_gate as dg
from finlit.jobs.registry import FINEDGE_ENDS
from test_deploy_gate import FakeRedis, FakeStore, beat
from test_deploy_gate_no_promise_yield import capture_job, flag, last_run, work_waiting
from test_jobs_finedge_due_by import NIGHT
from test_jobs_supervisor import NOON, audit, make
from jobs_fakes import ist


async def _drain_with_the_capture_running(now):
    sup, clock = make([capture_job()], now=now, probes={"finedge-capture": work_waiting})
    await sup.step()
    assert sup.runner.started == ["finedge-capture"]
    clock.advance(minutes=20)
    sup.signals.redis = FakeRedis({dg.HOLD_KEY: flag(clock.now(), "draining", pending_min=125)})
    await sup.step()
    clock.advance(seconds=5)
    await sup.step()
    return sup, clock


@pytest.mark.asyncio
async def test_inside_its_capture_first_hours_a_running_capture_finishes_its_run_and_the_move_goes_in_the_gap_after_it():
    """Fails without the change: the capture was stopped at the drain point (move-yield) at 01:00 IST as by day."""
    sup, clock = await _drain_with_the_capture_running(NIGHT + timedelta(hours=1))      # 01:00 IST
    assert "finedge-capture" in sup.running and sup.running["finedge-capture"].kill_cause is None   # not stopped for the move
    r = FakeRedis(beat(["finedge-capture"], at=clock.now().timestamp(), started=clock.now().timestamp() - 5 * 3600))
    d = await dg.check(FakeStore(r), "jobs-a794f20d5d3e5ca4", env={}, now=clock.now().timestamp(), pending_since=clock.now().timestamp() - 140 * 60)
    assert not d.go and d.hold["waitingFor"] == ["finedge-capture"]                    # the move waits for its run, within the hard bound
    clock.advance(minutes=30)
    sup.runner.of("finedge-capture").finish(0)                                          # its run ends by itself
    await sup.step()
    assert (await last_run(sup, "finedge-capture"))["status"] == "ok"                  # a whole run, not a pause
    for _ in range(3):                                                                   # work waiting and its gap over: the drain still holds it
        clock.advance(minutes=3)
        sup.signals.redis = FakeRedis({dg.HOLD_KEY: flag(clock.now(), "draining", pending_min=170)})
        await sup.step()
    assert sup.runner.started == ["finedge-capture"]
    st = (await sup.state.load_all())["finedge-capture"]
    assert st.state == "waiting" and st.state_reason.startswith("waiting for a deploy")
    r = FakeRedis(beat(sup.signals.beats[-1]["running"], at=clock.now().timestamp(), started=clock.now().timestamp() - 5 * 3600))
    assert (await dg.check(FakeStore(r), "jobs-a794f20d5d3e5ca4", env={}, now=clock.now().timestamp(),
                           pending_since=clock.now().timestamp() - 175 * 60)).go          # the gap after its run: the move goes


@pytest.mark.asyncio
async def test_by_day_it_pauses_at_the_drain_point_as_before():
    sup, _ = await _drain_with_the_capture_running(NOON)                                # 12:00 IST: the usual rules
    assert "finedge-capture" not in sup.running
    assert (await last_run(sup, "finedge-capture"))["counts"]["cause"] == "move-yield"


@pytest.mark.asyncio
async def test_after_finedge_ends_it_pauses_at_the_drain_point_as_before():
    from datetime import datetime
    last = finedge_end.LAST_DAY + timedelta(days=1)                                     # 01:00 IST the night after FinEdge's access ends (#2384)
    after = ist(last.year, last.month, last.day, 1, 0)
    assert after > datetime.fromisoformat(FINEDGE_ENDS)
    sup, _ = await _drain_with_the_capture_running(after)
    assert "finedge-capture" not in sup.running
    assert (await last_run(sup, "finedge-capture"))["counts"]["cause"] == "move-yield"


@pytest.mark.asyncio
async def test_another_job_with_no_promise_still_pauses_at_night():
    sup, clock = make([audit("shadow", 89, max_runtime_min=55, sla=__import__("finlit.jobs.registry", fromlist=["Sla"]).Sla("none"), resumable=True)],
                      now=ist(2026, 12, 24, 1, 0))
    await sup.step()
    assert sup.runner.started == ["shadow"]
    clock.advance(minutes=20)
    sup.signals.redis = FakeRedis({dg.HOLD_KEY: flag(clock.now(), "draining", waiting=("shadow",), pending_min=125)})
    await sup.step()
    clock.advance(seconds=5)
    await sup.step()
    assert "shadow" not in sup.running and (await last_run(sup, "shadow"))["counts"]["cause"] == "move-yield"


def test_the_capture_first_hours_match_the_rule_that_puts_it_first():
    from finlit.jobs.supervisor import Supervisor
    j = capture_job()
    assert Supervisor._off_market_first(j, ist(2026, 12, 24, 1, 0)) and not Supervisor._off_market_first(j, ist(2026, 12, 24, 12, 0))
    assert json.loads(flag(NIGHT, "draining"))["mode"] == "draining"
