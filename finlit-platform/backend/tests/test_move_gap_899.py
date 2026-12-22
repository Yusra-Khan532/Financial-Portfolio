"""22 Dec 2026 (for #899, the coordinator from the public /api/jobs/status at 16:33Z): the jobs move had been draining since 14:44Z "waiting for
market-mood", a light job of about 16 seconds that was idle. The heartbeat's `alone` (which the deploy gate counts as a long job, #881) named the
job QUEUED to run alone as well as the ones running alone, and on this host a job is nearly always queued to run alone, so the drain found no gap
until its hard bound (about 295 minutes): every fix waited hours to reach the jobs container.

Now `alone` names only the jobs RUNNING alone (a move would stop them). A job queued to run alone loses nothing to a move. And while a move drains,
a job that would run alone does not start (as no new long job starts), so once the running ones finish the move goes at the next check. Long
jobs and the drain's own rules are unchanged; nothing is stopped or skipped (the queued job starts on the new version right after the move)."""
import json

import pytest

from finlit.jobs import deploy_gate as dg

from test_deploy_gate import FakeRedis, held_at
from test_jobs_supervisor import NOON, bulk, light, make


def _seen_idle(sup, mb=246):
    sup._idle_free = [(NOON.timestamp() - 600 + 60 * i, mb) for i in range(5)]


@pytest.mark.asyncio
async def test_a_job_queued_to_run_alone_does_not_hold_a_move_one_running_alone_does():
    sup, clock = make([light("market-mood", 30, weight_mb=520)], free=0)
    _seen_idle(sup)
    await sup.step()
    assert sup.runner.started == [] and sup._alone_claim == "market-mood"        # queued to run alone (its wait has begun)
    assert sup.alone_names() == []                                               # not running: a move loses nothing
    sup.resources.free_mb = 230                                                  # back near the most seen free: it starts, alone
    clock.advance(seconds=61)
    await sup.step()
    assert "market-mood" in sup.running and sup.alone_names() == ["market-mood"]    # running alone: the move waits for it, as before


@pytest.mark.asyncio
async def test_while_a_move_drains_a_job_that_would_run_alone_waits_and_a_job_that_fits_runs():
    sup, _ = make([light("market-mood", 30, weight_mb=520), light("quotes", 5, weight_mb=60)], free=200)
    _seen_idle(sup)
    sup.signals.redis = held_at(NOON)                                            # draining
    await sup.step()
    assert sup.runner.started == ["quotes"]                                      # shares the container: runs as before
    st = await sup.state.load_all()
    assert st["market-mood"].state == "waiting" and st["market-mood"].state_reason.startswith("waiting for a deploy")
    assert sup._alone_claim is None and sup.alone_names() == []                  # it holds no turn the gate would wait for


@pytest.mark.asyncio
async def test_after_the_move_the_queued_job_starts():
    sup, clock = make([light("market-mood", 30, weight_mb=520)], free=230)
    _seen_idle(sup)
    sup.signals.redis = held_at(NOON)
    await sup.step()
    assert sup.runner.started == []
    sup.signals.redis.data.clear()                                               # the move went; the flag is released
    clock.advance(seconds=61)
    await sup.step()
    assert sup.runner.started == ["market-mood"]


@pytest.mark.asyncio
async def test_batching_holds_nothing_and_long_jobs_keep_their_drain():
    sup, _ = make([light("market-mood", 30, weight_mb=520)], free=230)
    _seen_idle(sup)
    sup.signals.redis = held_at(NOON, mode="batching")                           # batching: nothing is held
    await sup.step()
    assert sup.runner.started == ["market-mood"]
    sup2, _ = make([bulk("score", 10)])
    sup2.signals.redis = held_at(NOON)
    await sup2.step()
    assert sup2.runner.started == []                                             # a long job still waits for the drain, unchanged


@pytest.mark.asyncio
async def test_the_gate_goes_when_only_a_queued_job_was_named_before():
    beat = {"at": NOON.timestamp(), "running": [], "startedAt": NOON.timestamp() - 5 * 3600, "alone": []}
    r = FakeRedis({"jobs:supervisor": json.dumps(beat), dg.HOLD_KEY: json.dumps({"sha": "abc", "since": NOON.timestamp() - 9000, "mode": "draining",
                                                                                  "waitingFor": ["market-mood"], "maxMinutes": 295})})
    d = await dg.check(_Store(r), "abc", env={}, now=NOON.timestamp())
    assert d.go                                                                  # nothing running alone: the move goes


class _Store:
    def __init__(self, redis):
        self.redis = redis
