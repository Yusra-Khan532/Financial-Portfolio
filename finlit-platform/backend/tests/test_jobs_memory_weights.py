"""11 Dec 2026: four out-of-memory kills in a day on the 2 GB server. The memory gate trusted the weights written in registry.py and some were far
below what the jobs take (lab-rsi peaked at about 287 MB against 90, world-cluster about 308 MB against 250), so two heavy jobs started together and
the 800 MB jobs container ran out. Now:
  * each job's weight in the gate is max(declared, p95 of its recent good and out-of-memory runs' peaks + 10%), capped at the container's size;
  * the calibration is read every 30 minutes (and at once after an out-of-memory kill), not at every check;
  * a job bigger than the container has free with no job running runs ALONE: never skipped, never waiting for ever;
  * GET /api/jobs/status shows each job's weight and where it comes from."""
import json
from datetime import timedelta

import pytest

from finlit.jobs import resources
from finlit.jobs.registry import build_jobs, disabled_reason
from finlit.jobs.resources import WEIGHTS_KEY, WEIGHTS_REFRESH_S, Weight, calibrate, effective_weight, percentile
from finlit.jobs.state import MemoryState
from finlit.jobs.supervisor import ALONE_NEAR_MB, ALONE_SETTLE_S
from test_jobs_supervisor import NOON, bulk, light, make


# ------------------------------------------------------------------------------------------------ the calibration itself
def test_p95_is_nearest_rank_and_one_unusual_run_of_twenty_does_not_set_the_weight():
    assert percentile([], 0.95) is None and percentile([None, 0], 0.95) is None
    assert percentile([100], 0.95) == 100
    runs = [200] * 19 + [900]                                                 # one odd reading
    assert percentile(runs, 0.95) == 200
    assert percentile([200] * 18 + [300, 900], 0.95) == 300                   # two heavy runs of twenty do count


def test_effective_weight_is_the_larger_of_declared_and_measured_with_headroom_floor_and_cap():
    assert effective_weight(90, []) == Weight(90, "declared", 90)                                       # no history: the declared weight
    w = effective_weight(90, [287, 281, 279])                                                           # lab-rsi, measured 11 Dec 2026
    assert (w.mb, w.source, w.declared_mb, w.measured_mb, w.runs) == (320, "measured", 90, 287, 3)    # 287 x 1.10 = 315.7, rounded up to 320
    low = effective_weight(450, [300, 310])                                                             # measured below the declared weight
    assert (low.mb, low.source, low.measured_mb) == (450, "declared", 310)                              # the declared weight is the floor
    big = effective_weight(250, [1200, 1100], cap_mb=800)
    assert (big.mb, big.source, big.capped) == (800, "measured", True)                                  # never above what the container has
    assert effective_weight(250, [99999]).mb == resources.WEIGHT_CAP_MB                                 # no container limit: the sane cap
    assert effective_weight(250, [300] * 30).runs == resources.WEIGHT_RUNS                              # the newest 20 runs only
    assert big.public() == {"weightMb": 800, "weightSource": "measured", "declaredWeightMb": 250, "measuredPeakMb": 1200, "measuredRuns": 2,
                            "weightCapped": True}


def test_calibrate_covers_every_job_and_leaves_jobs_without_history_on_their_declared_weight():
    out = calibrate({"lab-rsi": 90, "world-cluster": 250, "quiet": 80}, {"lab-rsi": [287], "world-cluster": [438, 420]}, 800)
    assert out["lab-rsi"].mb == 320 and out["world-cluster"].mb == 490 and out["quiet"] == Weight(80, "declared", 80)


@pytest.mark.asyncio
async def test_only_good_and_out_of_memory_runs_count_newest_first():
    st = MemoryState()
    t = NOON - timedelta(hours=10)
    rows = [("ok", None, {}, 200), ("partial", None, {}, 210), ("killed", "killed by SIGKILL (out of memory: ...)", {"cause": "oom"}, 280),
            ("killed", "killed by SIGKILL (most likely out of memory)", {}, 290),                     # before 11 Dec: no cause recorded
            ("killed", "killed by SIGKILL (not by the memory limit ...)", {"cause": "sigkill"}, 999), ("failed", "exit code 1", {"cause": "failed"}, 999),
            ("timeout", "ran longer than its 9-minute limit", {"cause": "timeout"}, 999), ("ok", None, {}, None)]
    for i, (status, reason, counts, peak) in enumerate(rows):
        rid = await st.start_run("j", t + timedelta(minutes=i), 1, 1)
        await st.finish_run(rid, t + timedelta(minutes=i, seconds=30), status, reason, 0, 30, peak, counts)
    assert await st.recent_peaks() == {"j": [290, 280, 210, 200]}
    assert await st.recent_peaks(runs=2) == {"j": [290, 280]}


# ------------------------------------------------------------------------------------------------ the gate with real numbers
async def _history(sup, job, peaks, status="ok", counts=None):
    for i, p in enumerate(peaks):
        rid = await sup.state.start_run(job, NOON - timedelta(hours=2, minutes=i * 15), 1, 1)
        await sup.state.finish_run(rid, NOON - timedelta(hours=2, minutes=i * 15 - 5), status, None, 0, 300, p, counts or {})


@pytest.mark.asyncio
async def test_two_jobs_declared_small_but_measured_big_no_longer_start_together():
    """The collision of 11 Dec: lab-rsi (90 declared) and world-cluster (250) fit 700 MB on paper; measured, they take about 320 and 490."""
    jobs = [light("lab-rsi", 6, weight_mb=90), light("world-cluster", 26, weight_mb=250)]
    before, _ = make(jobs, free=700)
    await before.step()
    assert sorted(before.runner.started) == ["lab-rsi", "world-cluster"]      # the old gate: 90 + 250 <= 700, both start, the container OOMs
    sup, clock = make(jobs, free=700)
    await _history(sup, "lab-rsi", [287, 280, 275])
    await _history(sup, "world-cluster", [438, 430], status="killed", counts={"cause": "oom"})
    await sup.step()
    assert sup.runner.started == ["lab-rsi"]                                  # 320 MB taken: 380 left, world-cluster needs 490
    why = (await sup.state.load_all())["world-cluster"].state_reason
    assert "waiting for memory: 380 MB free, needs about 490 MB" in why
    assert sup.weight_mb(sup.jobs["lab-rsi"]) == 320 and sup.weight_of(sup.jobs["world-cluster"]).source == "measured"
    assert sup.outstanding_mb() == 320                                        # its calibrated weight, none of it reached yet, is kept free
    await sup.poll()
    assert sup.outstanding_mb() == 320 - 120                                  # 120 MB reached: 200 still to come
    sup.runner.of("lab-rsi").finish(0)
    clock.advance(seconds=61)
    await sup.step()
    assert sup.runner.started == ["lab-rsi", "world-cluster"]                 # waited, then ran: never skipped


@pytest.mark.asyncio
async def test_the_calibration_is_cached_and_read_again_every_30_minutes_or_at_once_after_an_oom_kill():
    sup, clock = make([light("a", 10, weight_mb=100, interval_min=1, max_runtime_min=600, stall_min=None)], free=5000)
    calls = []
    real = sup.state.recent_peaks

    async def counted(*a, **kw):
        calls.append(clock.now())
        return await real(*a, **kw)
    sup.state.recent_peaks = counted
    for _ in range(5):
        await sup.step()
        clock.advance(seconds=61)
    assert len(calls) == 1                                                    # five decisions, one read
    assert sup.signals.json[WEIGHTS_KEY]["jobs"]["a"]["weightSource"] == "declared"
    clock.advance(seconds=WEIGHTS_REFRESH_S)
    await sup.step()
    assert len(calls) == 2
    r = sup.running["a"]                                                      # still running from the first decision
    sup.resources.oom, r.oom_at_start, r.handle.rss, r.handle.rc = 3, 2, 400, -9  # the memory limit killed it at 400 MB
    clock.advance(seconds=10)
    await sup.step()
    assert len(calls) == 3                                                    # at once, not 30 minutes later
    assert sup.weight_mb(sup.jobs["a"]) == 440 and sup.signals.json[WEIGHTS_KEY]["jobs"]["a"]["measuredPeakMb"] == 400


@pytest.mark.asyncio
async def test_a_failed_calibration_read_keeps_the_gate_working_on_the_last_weights():
    sup, clock = make([light("a", 10, weight_mb=100)], free=900)
    await _history(sup, "a", [300])
    await sup.refresh_weights(NOON)
    assert sup.weight_mb(sup.jobs["a"]) == 330

    async def broken(*a, **kw):
        raise ConnectionError("db down")
    sup.state.recent_peaks = broken
    await sup.refresh_weights(NOON + timedelta(hours=1))
    assert sup.weight_mb(sup.jobs["a"]) == 330
    await sup.step()
    assert sup.runner.started == ["a"]


# ------------------------------------------------------------------------------------------------ too big for the container: runs alone, never skipped
@pytest.mark.asyncio
async def test_a_job_bigger_than_the_container_ever_has_free_runs_alone_and_is_never_skipped():
    big = bulk("big", 10, weight_mb=300)
    jobs = [big, light("quick", 5, weight_mb=60, interval_min=1), light("other", 30, weight_mb=60, interval_min=1)]
    sup, clock = make(jobs, free=600)
    sup.resources.capacity_mb = lambda: 800
    await _history(sup, "big", [900, 880, 870], status="killed", counts={"cause": "oom"})    # measured above the 800 MB container
    await sup.step()
    assert sup.weight_of(big).capped and sup.weight_mb(big) == 800            # capped at the container's size
    assert sup.runner.started == ["quick", "other"]                           # (a bulk job inside its promise lets the light ones go first)
    states = await sup.state.load_all()
    assert "runs alone" in states["big"].state_reason and "quick, other first finish" in states["big"].state_reason
    sup.runner.of("other").finish(0)
    clock.advance(seconds=61)
    await sup.step()
    assert sup.runner.started == ["quick", "other"]
    assert "quick first finish" in (await sup.state.load_all())["big"].state_reason
    # quick finishes: nothing runs. 600 MB is still below 900, so big starts anyway once nothing of ours has run for ALONE_IDLE_START_S
    # (22 Dec 2026 (#899, tests/test_jobs_idle_start_899.py): with nothing of ours running for ALONE_IDLE_START_S the run-alone job starts; before, ALONE_SETTLE_S). quick is due again every minute and has the better priority, but the job waiting to run alone
    # is looked at first: it is never starved.
    sup.runner.of("quick").finish(0)
    sup.resources.free_mb = 450                                               # something outside our jobs still holds 150 MB
    clock.advance(seconds=1)
    await sup.step()
    assert sup.runner.started == ["quick", "other"], sup.runner.started      # right after a job of ours: it still waits
    states = await sup.state.load_all()
    assert "starts in" in states["big"].state_reason
    for i in range(3):
        if "big" in sup.runner.started:
            break
        clock.advance(seconds=61)
        sup.resources.free_mb = 450 + (40 if i % 2 else 0)                    # the free memory still moves (the website's): it starts anyway
        await sup.step()
    assert sup.runner.started == ["quick", "other", "big"] and i <= 1        # alone, within two ticks (not ten minutes), though quick and other
    # were due again with better priorities: the job waiting to run alone went first
    clock.advance(seconds=61)
    await sup.step()
    assert sup.runner.started == ["quick", "other", "big"]                    # its weight not reached yet keeps the others out
    assert "waiting for memory" in (await sup.state.load_all())["quick"].state_reason
    sup.runner.of("big").finish(0)
    clock.advance(seconds=61)
    await sup.step()
    assert set(sup.runner.started[3:]) == {"quick", "other"}                  # the others go on
    # it is never reported as "can never start here": its declared weight (300 + 100) fits the 800 MB container
    assert disabled_reason(big, {"JOBS_CAPACITY_MB": "800"}) is None


@pytest.mark.asyncio
async def test_a_job_that_always_runs_alone_starts_at_once_when_the_container_is_back_at_its_idle_free_memory():
    """prism (p95 692 MB, weight 770 + the 100 MB bulk reserve) can never have 870 MB free in the 800 MB container: with nothing running and the
    usual idle memory free, waiting cannot free more, so it starts at once instead of after ten idle minutes."""
    sup, clock = make([bulk("prism", 40, weight_mb=500)], free=640)
    sup.resources.capacity_mb = lambda: 800
    await _history(sup, "prism", [692] * 20)
    sup._idle_free.append((NOON.timestamp() - 600, 650))
    await sup.step()
    assert sup.weight_mb(sup.jobs["prism"]) == 770 and sup.runner.started == ["prism"]      # 640 free, within ALONE_NEAR_MB of 650
    assert 650 - 640 < ALONE_NEAR_MB


@pytest.mark.asyncio
async def test_a_light_job_that_runs_alone_starts_at_once_when_the_free_memory_is_back_at_its_idle_most():
    """18 Dec 2026: the gate counts the server's free memory, so the jobs container had about 120 MB free with nothing running and even quotes
    (190 MB) ran alone, each after ten idle minutes, restarted by every move of the jobs container. With nothing running and the free memory already
    near the most it has been, waiting cannot free more: it starts at once."""
    sup, clock = make([light("quotes", 4, weight_mb=190, interval_min=1)], free=115)
    sup.resources.capacity_mb = lambda: 800
    sup._idle_free.append((NOON.timestamp() - 600, 120))
    await sup.step()
    assert sup.runner.started == ["quotes"]                                   # 115 free, within ALONE_NEAR_MB of 120: no ten idle minutes


@pytest.mark.asyncio
async def test_a_job_that_runs_alone_still_waits_while_memory_may_come_back():
    """Far below the most it has had free with nothing running, the job that runs alone still gives the memory ALONE_SETTLE_S to come back."""
    sup, clock = make([light("quotes", 4, weight_mb=190, interval_min=1)], free=40)
    sup.resources.capacity_mb = lambda: 800
    sup._idle_free.append((NOON.timestamp() - 600, 150))
    await sup.step()
    assert sup.runner.started == [] and "starts in" in (await sup.state.load_all())["quotes"].state_reason
    clock.advance(seconds=ALONE_SETTLE_S + 61)
    await sup.step()
    assert sup.runner.started == ["quotes"]                                   # never skipped: it starts after the settle


@pytest.mark.asyncio
async def test_a_job_that_fits_when_the_container_is_idle_waits_for_memory_while_ours_may_still_give_it_back():
    """One that fits once the others finish waits for memory: while a job of ours runs, and right after it ended.
    25 Dec 2026: until then it waited for ever, also with nothing of ours running, for a reading of hours ago that did not come back: 54 jobs, none
    started (tests/test_jobs_idle_stall_dec25.py). With nothing of ours running for ALONE_IDLE_START_S it now takes the run-alone turn."""
    sup, clock = make([light("small", 5, weight_mb=60, interval_min=600), bulk("big", 10, weight_mb=450)], free=300)
    sup._idle_free.append((NOON.timestamp() - 60, 900))
    for _ in range(15):                                                       # small runs for 15 minutes: big waits for its memory all along
        await sup.step()
        clock.advance(seconds=61)
        assert sup.runner.started == ["small"] and "runs alone" not in (await sup.state.load_all())["big"].state_reason
    sup.runner.of("small").finish(0)
    await sup.step()
    assert sup.runner.started == ["small"]                                    # just ended: its memory may still be coming back
    for _ in range(4):
        clock.advance(seconds=61)
        await sup.step()
    assert sup.runner.started == ["small", "big"]                             # nothing of ours is left to give any back: it takes its turn


def test_no_registry_job_is_disabled_by_its_declared_weight_in_the_800_mb_jobs_container():
    for j in build_jobs({}):
        assert disabled_reason(j, {"JOBS_CAPACITY_MB": "800", "FUND_LOADS_ENABLED": "1", "DHAN_CLIENT_ID": "x"}) is None or j.gate is not None, j.name


def test_the_declared_weights_carry_the_measured_peaks():
    jobs = {j.name: j for j in build_jobs({})}
    assert jobs["lab-rsi"].weight_mb >= 287 * 1.1                            # measured 287 MB on 11 Dec 2026 (was 90)
    # was >= 438 (308 MB + the 130 MB headline model, the 11 Dec estimate); for #881 (21 Dec 2026) the gate's own measurement over its last 20 runs
    # is a p95 peak of 297 MB for the whole process, the model included (cluster.run loads it at the start of every run: embed.model())
    assert jobs["world-cluster"].weight_mb >= 297 * 1.1


# ------------------------------------------------------------------------------------------------ the status shows the weights (real Postgres and Redis)
from test_integration import store  # noqa: E402,F401  (fixture)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_status_rows_show_the_effective_weight_and_its_source(store):  # noqa: F811
    from finlit.jobs import status as jobs_status
    from finlit.jobs.state import PgState
    from test_jobs_integration import NOW, clean
    await clean(store)
    await store.redis.delete(WEIGHTS_KEY)
    await PgState(store.pool).ensure([j.name for j in build_jobs({})], NOW - timedelta(days=30))
    async with store.pool.acquire() as conn:
        for peak, status, counts in ((500, "ok", {}), (520, "killed", {"cause": "oom"}), (9999, "failed", {"cause": "failed"})):
            await conn.execute("INSERT INTO job_runs (job, status, counts, peak_rss_mb, started_at, finished_at) VALUES ('world-cluster', $1, $2::jsonb, $3, "
                               "now() - interval '2 hours', now() - interval '1 hour')", status, json.dumps(counts), peak)
    # the supervisor has not published yet: the status works it out from job_runs the same way
    body = await jobs_status.build(store, store.redis, NOW, {"FUND_LOADS_ENABLED": "0"})
    job = {j["name"]: j for j in body["jobs"]}
    wc = job["world-cluster"]
    assert (wc["weightSource"], wc["measuredPeakMb"], wc["measuredRuns"], wc["weightMb"]) == ("measured", 520, 2, 580)   # the failed run's 9999 is not counted
    assert wc["declaredWeightMb"] == 330                                          # registry.py (450 until 21 Dec, for #881)
    assert job["results"]["weightSource"] == "declared" and job["results"]["weightMb"] == job["results"]["declaredWeightMb"]
    assert body["memoryGate"]["by"] == "status" and body["memoryGate"]["percentile"] == 0.95
    # once the supervisor publishes, the status shows exactly what its gate uses
    await store.redis.set(WEIGHTS_KEY, json.dumps({"at": "2026-12-11T18:00:00+00:00", "capMb": 800, "idleFreeMb": 610,
                                                  "jobs": {"world-cluster": Weight(800, "measured", 450, 900, 3, True).public()}}))
    jobs_status._cache.update(t=0.0, body=None)
    body = await jobs_status.build(store, store.redis, NOW, {"FUND_LOADS_ENABLED": "0"})
    wc = {j["name"]: j for j in body["jobs"]}["world-cluster"]
    assert wc["weightMb"] == 800 and wc["weightCapped"] is True and body["memoryGate"]["by"] == "supervisor" and body["memoryGate"]["capMb"] == 800
    await store.redis.delete(WEIGHTS_KEY)
    await clean(store)


async def test_a_run_alone_job_starts_once_nothing_runs_and_the_free_memory_is_steady():
    # task #881 (20 Dec 2026): on the 2 GB server the free memory swings with the website's own use, far below the most ever seen free, so every
    # run-alone job waited the whole ten minutes with nothing running: 58 jobs waiting, 19 late, 17 overdue. With nothing of ours running for
    # ALONE_STEADY_S and the readings within ALONE_STEADY_MB, waiting cannot free more: it starts then.
    from finlit.jobs.supervisor import ALONE_STEADY_MB, ALONE_STEADY_S
    big = light("big", 10, weight_mb=300)
    sup, clock = make([big], free=120)
    sup._idle_free = [(clock.now().timestamp() - 3600, 192)]                    # the most seen free in the window: 192 MB
    sup._last_busy = clock.now().timestamp()                                    # a job of ours has just finished
    await sup.step()
    assert sup.runner.started == [] and "starts in" in (await sup.state.load_all())["big"].state_reason
    clock.advance(seconds=61)
    sup.resources.free_mb = 120 + ALONE_STEADY_MB // 2                          # moves, but by less than ALONE_STEADY_MB
    await sup.step()
    assert clock.now().timestamp() - sup._last_busy < ALONE_STEADY_S
    assert sup.runner.started == ["big"]                                        # 22 Dec 2026 (#899, tests/test_jobs_idle_start_899.py): with nothing of ours running for ALONE_IDLE_START_S the run-alone job starts, before ALONE_STEADY_S


async def test_the_run_alone_wait_goes_on_while_the_free_memory_still_moves_or_a_job_of_ours_ran():
    from finlit.jobs.supervisor import ALONE_STEADY_MB, ALONE_STEADY_S
    big = light("big", 10, weight_mb=300)
    sup, clock = make([big], free=100)
    sup._idle_free = [(clock.now().timestamp() - 3600, 192)]
    sup._last_busy = clock.now().timestamp()
    clock.advance(seconds=30)                                                   # half a tick since a job of ours ran, the memory moving
    sup.resources.free_mb = 100 + ALONE_STEADY_MB + 10
    await sup.step()
    assert sup.runner.started == []
    assert not sup._memory_steady(clock.now())
    sup._last_busy = clock.now().timestamp()                                    # a job of ours ran just now: the wait starts again
    from finlit.jobs.supervisor import ALONE_IDLE_START_S
    clock.advance(seconds=int(ALONE_IDLE_START_S) - 1)
    assert not sup._memory_steady(clock.now())                                  # 22 Dec 2026 (#899, tests/test_jobs_idle_start_899.py): with nothing of ours running for ALONE_IDLE_START_S the run-alone job starts, not before
