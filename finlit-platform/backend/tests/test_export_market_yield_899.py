"""24 Dec 2026 (for #899, the coordinator at 07:55 UTC): finedge-export had not completed for 71 hours. Live at 07:47:44 and 07:51:14 UTC it
was started as starved and then stopped 17 s later, "paused for lab-rsi, which needs the memory to itself". In market hours the overdue
protection in Supervisor._alone_yields did not hold (it was off-market only), and lab-rsi (weighed above the jobs container's idle free) takes a
run-alone turn every 15 minutes, so the export never finished a slice. Now, inside market hours, an overdue no-promise job (past NO_PROMISE_DUE_H
since its last success) steps aside only for members' live work: quotes, scores-live, a live-price job past its interval, or a late job with a
market-facing promise. Any other run-alone job (lab-rsi) waits for its slice. Nothing is skipped or slowed: the claimant runs right after."""
from datetime import timedelta

import pytest

from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla, by_name
from test_deploy_gate_no_promise_yield import work_waiting
from test_jobs_supervisor import NOON, light, make


def export_job():
    return by_name()["finedge-export"]


async def _running_export_then(claimant, starved_h=71.0, now=NOON):
    sup, clock = make([claimant, export_job()], now=now, free=281, probes={"finedge-export": work_waiting})
    sup._idle_free.append((clock.now().timestamp() - 60, 281))          # as live: 281 MB free with nothing running, so the claimant runs alone
    await sup.state.save(JobState(job="finedge-export", first_seen_at=clock.now() - timedelta(days=10),
                                  last_attempt_at=clock.now() - timedelta(minutes=40), last_success_at=clock.now() - timedelta(hours=starved_h)))
    await sup.state.save(JobState(job=claimant.name, first_seen_at=clock.now() - timedelta(days=10), last_attempt_at=clock.now(),
                                  last_success_at=clock.now()))           # just ran: not due yet, so the export starts
    await sup.step()
    assert sup.runner.started == ["finedge-export"]
    sup.resources.free_mb = 120
    clock.advance(minutes=16)                                             # the claimant's next pass is due; it needs the memory to itself
    await sup.step()
    return sup


@pytest.mark.asyncio
async def test_in_market_hours_a_starved_export_is_not_stopped_for_lab_rsi_which_waits_for_its_slice():
    lab_rsi = light("lab-rsi", 6, weight_mb=320, interval_min=15)
    sup = await _running_export_then(lab_rsi)
    assert sup.running["finedge-export"].kill_cause is None                  # before: killed, "paused for lab-rsi"
    assert "lab-rsi" not in sup.runner.started
    assert (await sup.state.load_all())["lab-rsi"].state_reason.startswith("waiting")    # it waits; nothing is skipped


@pytest.mark.asyncio
async def test_in_market_hours_a_starved_export_still_steps_aside_for_scores_live():
    scores_live = light("scores-live", 7, weight_mb=420, interval_min=5)
    sup = await _running_export_then(scores_live)
    assert sup.running["finedge-export"].kill_cause == "paused"


@pytest.mark.asyncio
async def test_in_market_hours_an_export_inside_its_48_hours_still_steps_aside_as_before():
    lab_rsi = light("lab-rsi", 6, weight_mb=320, interval_min=15)
    sup = await _running_export_then(lab_rsi, starved_h=5.0)
    assert sup.running["finedge-export"].kill_cause == "paused"


@pytest.mark.asyncio
async def test_in_market_hours_a_starved_export_keeps_its_slice_even_against_a_late_job_with_a_market_promise():
    """Changed 24 Dec 2026 (the coordinator, after 09:20:03Z and 09:52:48Z, 12 pauses in 24 hours): past its bound the export gives way only to
    members' live work (quotes, scores-live, listing, live-price jobs, results with a result waiting). A late candles run (a market-facing
    session promise) waits for the export's slice and runs right after it; before this change it stopped the export."""
    candles = light("candles", 9, weight_mb=320, interval_min=60, sla=Sla("session", 12), owns=("daily_candles",))
    sup = await _running_export_then(candles)
    st = (await sup.state.load_all())["candles"]
    st.last_success_at = st.last_success_at - timedelta(days=2)              # past its promise
    await sup.state.save(st)
    sup.clock.advance(seconds=301)
    await sup.step()
    assert sup.running["finedge-export"].kill_cause is None
