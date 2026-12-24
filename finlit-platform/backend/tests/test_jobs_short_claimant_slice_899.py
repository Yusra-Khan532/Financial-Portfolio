"""24 Dec 2026 (for #899, the coordinator after the evening's pauses): a resumable no-promise job was stopped about a minute into each start
for any run-alone claimant, however short: ingest-day at 19:11:43 UTC for market-mood (a 20-second run), own-embed at 18:17:31 for world-cluster,
finedge-export twelve times in the morning. Now the running job keeps its slice when the claimant's measured run time is at most
SHORT_CLAIMANT_S and the claimant still meets its promise if it runs right after; the claimant's status says so. Members' live work, an
unmeasured or longer claimant, or one that would miss its promise by waiting takes the slice as before."""
from datetime import timedelta

import pytest

from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla
from finlit.jobs.supervisor import SHORT_CLAIMANT_S
from test_export_market_yield_899 import export_job
from test_deploy_gate_no_promise_yield import work_waiting
from test_jobs_supervisor import NOON, light, make

pytestmark = pytest.mark.asyncio


async def _running_export_then(claimant, runtime=None, claimant_ok_h=0.0):
    """claimant_ok_h: hours since the claimant's last success, set once the export runs (so the export starts first)."""
    """The export (no promise, inside its 48 hours, so before this change it stepped aside for any run-alone claimant) is running; the
    claimant's next pass comes due and needs the memory to itself."""
    sup, clock = make([claimant, export_job()], now=NOON, free=281, probes={"finedge-export": work_waiting})
    sup._idle_free.append((clock.now().timestamp() - 60, 281))
    await sup.state.save(JobState(job="finedge-export", first_seen_at=clock.now() - timedelta(days=10),
                                  last_attempt_at=clock.now() - timedelta(minutes=40), last_success_at=clock.now() - timedelta(hours=5)))
    await sup.state.save(JobState(job=claimant.name, first_seen_at=clock.now() - timedelta(days=10), last_attempt_at=clock.now(),
                                  last_success_at=clock.now()))
    sup.refresh_weights = _no_refresh                                       # keep the run times set here
    if runtime is not None:
        sup.runtimes[claimant.name] = runtime
    await sup.step()
    assert sup.runner.started == ["finedge-export"]
    sup.resources.free_mb = 120
    if claimant_ok_h:
        st = (await sup.state.load_all())[claimant.name]
        st.last_success_at = st.last_attempt_at = clock.now() - timedelta(hours=claimant_ok_h)
        await sup.state.save(st)
    clock.advance(minutes=16)
    await sup.step()
    return sup


async def _no_refresh(now, force=False):
    return None


async def test_a_short_measured_claimant_waits_and_the_export_keeps_its_slice():
    """Today's case: market-mood runs about 20 s; the running no-promise job is not stopped for it."""
    mood = light("lab-rsi", 6, weight_mb=320, interval_min=15)
    sup = await _running_export_then(mood, runtime=20.0)
    assert sup.running["finedge-export"].kill_cause is None
    assert "lab-rsi" not in sup.runner.started
    reason = (await sup.state.load_all())["lab-rsi"].state_reason
    assert "finedge-export keeps its slice" in reason and "about 20 s" in reason


async def test_an_unmeasured_claimant_takes_the_slice_as_before():
    sup = await _running_export_then(light("lab-rsi", 6, weight_mb=320, interval_min=15), runtime=None)
    assert sup.running["finedge-export"].kill_cause == "paused"


async def test_a_longer_claimant_takes_the_slice_as_before():
    sup = await _running_export_then(light("lab-rsi", 6, weight_mb=320, interval_min=15), runtime=SHORT_CLAIMANT_S + 1)
    assert sup.running["finedge-export"].kill_cause == "paused"


async def test_a_short_claimant_that_would_miss_its_promise_by_waiting_takes_the_slice():
    """A 1-hour promise whose deadline falls before the export's expected end: waiting would miss it, so it takes the slice."""
    j = light("lab-rsi", 6, weight_mb=320, interval_min=15, sla=Sla("hours", 1))
    sup = await _running_export_then(j, runtime=20.0, claimant_ok_h=0.7)
    assert sup.running["finedge-export"].kill_cause == "paused"


async def test_members_live_work_still_gets_the_memory_at_once():
    sup = await _running_export_then(light("scores-live", 7, weight_mb=420, interval_min=5), runtime=20.0)
    assert sup.running["finedge-export"].kill_cause == "paused"
