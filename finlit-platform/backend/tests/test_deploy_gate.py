"""Deploys wait for long jobs (deploy_gate.py): the pure decision, the Redis flag, and the supervisor holding new long jobs while a deploy waits."""
import json

import pytest

from finlit.jobs import deploy_gate as dg
from finlit.jobs.signals import BEAT_KEY
from test_jobs_supervisor import NOON, audit, bulk, light, make

T0 = 1_800_000_000.0


class FakeRedis:
    def __init__(self, data=None, broken=False):
        self.data, self.broken, self.ttl = dict(data or {}), broken, {}

    async def get(self, key):
        if self.broken:
            raise ConnectionError("redis down")
        return self.data.get(key)

    async def set(self, key, value, ex=None):
        if self.broken:
            raise ConnectionError("redis down")
        self.data[key], self.ttl[key] = value, ex
        return True

    async def delete(self, key):
        if self.broken:
            raise ConnectionError("redis down")
        self.data.pop(key, None)


class FakeStore:
    def __init__(self, redis):
        self.redis = redis


# ---- the pure decision -------------------------------------------------------------------------------------------------------------

P = dg.Policy(batch_min=120, spacing_min=60, drain_max_min=175)
UP_LONG = T0 - 5 * 3600            # the supervisor has run for five hours (no recent move)


def test_no_long_job_and_no_recent_move_means_go_and_the_flag_stays_while_the_new_version_builds():
    d = dg.decide([], None, "abc", T0, P, supervisor_started=UP_LONG)
    assert d.go and "no long job" in d.reason
    assert d.hold["deploying"] is True and d.hold["sha"] == "abc"          # no long job may start in the build gap (13 Nov: prism started there and was killed)
    assert dg.hold_reason(d.hold, T0).startswith("waiting for a deploy: a new version is going out now")


def test_batching_a_running_long_job_holds_nothing_and_later_merges_join_the_same_move():
    """11 Dec 2026: about 33 merges a day changed the job code and each held the long-job lane for up to 150 minutes, then moved the container under
    a running job. In the first JOBS_MOVE_BATCH_MIN a pending move holds nothing; every merge meanwhile joins it."""
    d = dg.decide(["ingest"], None, "abc", T0, P, supervisor_started=UP_LONG)
    assert not d.go and d.hold["mode"] == "batching" and d.hold["since"] == T0 and d.hold["waitingFor"] == ["ingest"]
    assert dg.hold_reason(d.hold, T0) is None                              # the supervisor starts long jobs as usual
    later = dg.decide(["score"], d.hold, "def", T0 + 40 * 60, P, supervisor_started=UP_LONG)
    assert not later.go and later.hold["since"] == T0 and later.hold["sha"] == "def" and later.hold["mode"] == "batching"


def test_after_the_batch_the_move_drains_never_stopping_a_running_job():
    d = dg.decide(["ingest"], None, "abc", T0 + 121 * 60, P, pending_since=T0, supervisor_started=UP_LONG)
    assert not d.go and d.hold["mode"] == "draining" and "no new long job starts" in d.reason
    assert dg.hold_reason(d.hold, T0 + 121 * 60).startswith("waiting for a deploy")
    assert dg.decide(["ingest"], d.hold, "abc", T0 + 290 * 60, P, pending_since=T0, supervisor_started=UP_LONG).go is False   # still inside the bound
    done = dg.decide([], d.hold, "abc", T0 + 150 * 60, P, pending_since=T0, supervisor_started=UP_LONG)
    assert done.go                                                         # the gap: it moves at once


def test_the_hard_bound_on_how_stale_the_job_code_gets():
    d = dg.decide(["ingest"], None, "abc", T0 + P.bound_min * 60, P, pending_since=T0, supervisor_started=UP_LONG)
    assert d.go and d.hold["deploying"] and "resumes after the restart" in d.reason
    assert P.bound_min == 295


def test_moves_are_spaced_a_gap_right_after_a_move_waits_and_the_spacing_holds_past_the_batch():
    """21 Dec 2026 (for #881): the spacing used to end with the batch ("any gap" after 120 minutes), so the jobs container moved four times in
    4.5 hours that night. It now holds until the hard bound."""
    just_moved = T0 - 20 * 60
    d = dg.decide([], None, "abc", T0, P, pending_since=T0, supervisor_started=just_moved)
    assert not d.go and d.hold["mode"] == "batching" and "moves at most once every 1 h" in d.reason and d.hold["waitingFor"] == []
    assert dg.decide([], None, "abc", T0 + 41 * 60, P, pending_since=T0, supervisor_started=just_moved).go          # an hour after the last move
    late = dg.decide([], None, "abc", T0 + 121 * 60, P, pending_since=T0, supervisor_started=T0 + 100 * 60)          # the batch is over, 21 min up
    assert not late.go and late.hold["mode"] == "batching"
    assert dg.decide([], None, "abc", T0 + 161 * 60, P, pending_since=T0, supervisor_started=T0 + 100 * 60).go      # an hour after that move


def test_by_default_the_jobs_container_moves_at_most_once_every_four_hours_until_the_hard_bound():
    """Measured 20 to 21 Dec 2026: 99 merges changed the job code on 20 Dec, and with a 60-minute spacing the jobs container moved at 23:00, 00:54,
    02:20 and 03:25 UTC, each move stopping what ran (ai-h2h-check at 03:25). Four hours allows at most six moves a day."""
    pol = dg.Policy.from_env({})
    assert pol.spacing_min == 240 and pol.bound_min > pol.spacing_min
    moved = T0 - 65 * 60                                           # 65 minutes ago, as tonight between 02:20 and 03:25
    d = dg.decide([], None, "abc", T0, pol, pending_since=T0 - 130 * 60, supervisor_started=moved)
    assert not d.go and "moves at most once every 4 h" in d.reason and d.hold["mode"] == "batching"     # nothing held: long jobs start as usual
    assert not dg.draining(d.hold)
    assert dg.decide([], None, "abc", T0 + 176 * 60, pol, pending_since=T0 - 130 * 60, supervisor_started=moved).go   # four hours after the move
    # the hard bound still caps how stale the job code gets: past it the move goes even inside the spacing
    assert dg.decide([], None, "abc", T0, pol, pending_since=T0 - (pol.bound_min + 1) * 60, supervisor_started=moved).go


def test_an_urgent_move_skips_the_spacing_but_still_waits_for_the_running_long_jobs():
    pol = dg.Policy.from_env({})
    moved = T0 - 30 * 60
    assert dg.decide([], None, "abc", T0, pol, pending_since=T0, supervisor_started=moved, urgent=True).go
    d = dg.decide(["ingest"], None, "abc", T0, pol, pending_since=T0, supervisor_started=moved, urgent=True)
    assert not d.go and d.hold["waitingFor"] == ["ingest"]


def test_the_pending_since_from_deploy_sh_wins_over_an_expired_flag():
    """A website deploy took longer than the flag's 15 minutes, the flag expired and the clock started again: the move waited for ever."""
    d = dg.decide(["ingest"], None, "abc", T0 + 130 * 60, P, pending_since=T0, supervisor_started=UP_LONG)
    assert d.hold["mode"] == "draining" and d.hold["since"] == T0


def test_a_dead_supervisor_never_holds_a_deploy():
    d = dg.decide(["ingest"], None, "abc", T0, P, supervisor_alive=False)
    assert d.go and d.hold is None


def test_the_drain_limit_covers_every_long_job_limit_so_the_bound_never_stops_a_job_inside_its_own_limit():
    from finlit.jobs.registry import build_jobs
    jobs = build_jobs({})
    longest = max(j.max_runtime_min for j in jobs if j.cls in dg.LONG_CLASSES)
    assert dg.drain_max_min({}, jobs) >= longest + 15
    assert dg.Policy.from_env({}, jobs).bound_min <= 6 * 60                  # the jobs' code is never more than 6 hours behind main


def test_the_knobs_have_floors_and_survive_bad_values():
    assert dg.hold_max_min({}) == 150
    assert dg.hold_max_min({"DEPLOY_HOLD_MAX_MIN": "5"}) == 30
    assert dg.hold_max_min({"DEPLOY_HOLD_MAX_MIN": "200"}) == 200
    assert dg.hold_max_min({"DEPLOY_HOLD_MAX_MIN": "soon"}) == 150
    assert dg.batch_min({}) == 120 and dg.spacing_min({}) == 240 and dg.batch_min({"JOBS_MOVE_BATCH_MIN": "x"}) == 120


def test_hold_reason_wording():
    assert dg.hold_reason(None, T0) is None
    assert dg.hold_reason({"since": T0, "mode": "batching", "waitingFor": ["ingest"]}, T0) is None
    r = dg.hold_reason({"since": T0, "mode": "draining", "waitingFor": ["ingest"], "maxMinutes": 150}, T0 + 12 * 60)
    assert r.startswith("waiting for a deploy") and "ingest" in r and "held 12 min, at most 150" in r


# ---- check(): the heartbeat in, the flag out ---------------------------------------------------------------------------------------

def beat(running, at=T0, started=T0 - 5 * 3600, alone=None):
    return {BEAT_KEY: json.dumps({"at": at, "running": running, "startedAt": started, **({"alone": alone} if alone is not None else {})})}


@pytest.mark.asyncio
async def test_check_writes_a_flag_that_expires_by_itself_while_a_bulk_job_runs():
    r = FakeRedis(beat(["ingest"]))
    d = await dg.check(FakeStore(r), "abc", env={}, now=T0 + 5)
    assert not d.go and json.loads(r.data[dg.HOLD_KEY])["waitingFor"] == ["ingest"] and json.loads(r.data[dg.HOLD_KEY])["mode"] == "batching"
    assert r.ttl[dg.HOLD_KEY] == dg.HOLD_TTL_S


@pytest.mark.asyncio
async def test_check_ignores_light_jobs_and_keeps_a_deploying_flag_until_release():
    r = FakeRedis({**beat(["results_light"]), dg.HOLD_KEY: json.dumps({"since": T0})})
    d = await dg.check(FakeStore(r), "abc", env={}, now=T0 + 5)
    assert d.go and json.loads(r.data[dg.HOLD_KEY])["deploying"] is True and r.ttl[dg.HOLD_KEY] == dg.DEPLOYING_TTL_S
    await dg.release(FakeStore(r))
    assert dg.HOLD_KEY not in r.data


@pytest.mark.asyncio
async def test_check_goes_when_the_heartbeat_is_stale():
    r = FakeRedis(beat(["ingest"], at=T0 - 3600))
    d = await dg.check(FakeStore(r), "abc", env={}, now=T0)
    assert d.go and dg.HOLD_KEY not in r.data                              # a dead supervisor: nothing to hold, the deploy restarts it


@pytest.mark.asyncio
async def test_check_and_release_never_fail_without_redis():
    r = FakeRedis(broken=True)
    d = await dg.check(FakeStore(r), "abc", env={}, now=T0)
    assert d.go                                                          # no heartbeat to read: nothing is held
    await dg.release(FakeStore(r))
    assert await dg.read_hold(r) is None


@pytest.mark.asyncio
async def test_release_removes_the_flag():
    r = FakeRedis({dg.HOLD_KEY: json.dumps({"since": T0})})
    await dg.release(FakeStore(r))
    assert dg.HOLD_KEY not in r.data


# ---- the supervisor while a deploy waits -------------------------------------------------------------------------------------------

def held_at(now, mode="draining"):
    return FakeRedis({dg.HOLD_KEY: json.dumps({"since": now.timestamp() - 600, "mode": mode, "waitingFor": ["ingest"], "maxMinutes": 150})})


@pytest.mark.asyncio
async def test_no_new_long_job_starts_while_a_deploy_waits_but_light_jobs_run():
    sup, _ = make([bulk("score", 10), audit("check", 60), light("quotes", 5)])
    sup.signals.redis = held_at(NOON)
    await sup.step()
    assert sup.runner.started == ["quotes"]
    st = await sup.state.load_all()
    for name in ("score", "check"):
        assert st[name].state == "waiting" and st[name].state_reason.startswith("waiting for a deploy")
        assert "ingest" in st[name].state_reason


@pytest.mark.asyncio
async def test_a_short_job_marked_exempt_runs_while_a_deploy_waits():
    """27 Nov 2026: deploy after deploy on the night of 26 Nov kept every bulk job waiting, so the ready-made lists (about 80 s, database only) did not run
    all night and still said 23 Nov on the 27th. A job marked deploy_hold_exempt goes on; the long ones still wait."""
    sup, _ = make([bulk("presets", 10, deploy_hold_exempt=True), bulk("score", 20)])
    sup.signals.redis = held_at(NOON)
    await sup.step()
    assert sup.runner.started == ["presets"]
    st = await sup.state.load_all()
    assert st["score"].state == "waiting" and st["score"].state_reason.startswith("waiting for a deploy")


def test_the_lists_and_the_charts_are_exempt_and_the_long_jobs_are_not():
    from finlit.jobs.registry import by_name
    jobs = by_name()
    assert jobs["presets"].deploy_hold_exempt and jobs["price-sections"].deploy_hold_exempt
    assert not any(jobs[n].deploy_hold_exempt for n in ("ingest", "prism", "score", "candles", "technicals", "sectors"))


@pytest.mark.asyncio
async def test_long_jobs_start_as_soon_as_the_flag_is_gone():
    sup, clock = make([bulk("score", 10)])
    sup.signals.redis = held_at(NOON)
    await sup.step()
    assert sup.runner.started == []
    sup.signals.redis.data.clear()                                       # released after the deploy (or expired)
    clock.advance(seconds=61)
    await sup.step()
    assert sup.runner.started == ["score"]


@pytest.mark.asyncio
@pytest.mark.parametrize("redis", [None, FakeRedis(broken=True), FakeRedis({dg.HOLD_KEY: "not json"})])
async def test_a_missing_or_broken_flag_never_holds_a_job(redis):
    sup, _ = make([bulk("score", 10)])
    if redis is not None:
        sup.signals.redis = redis
    await sup.step()
    assert sup.runner.started == ["score"]


@pytest.mark.asyncio
async def test_a_running_long_job_is_never_touched_by_the_hold():
    sup, clock = make([bulk("ingest", 10, max_runtime_min=90)])
    await sup.step()
    assert sup.runner.started == ["ingest"]
    sup.signals.redis = held_at(clock.now())
    clock.advance(minutes=30)
    await sup.step()
    assert "ingest" in sup.running                                       # still running: the hold only stops new starts


@pytest.mark.asyncio
async def test_check_takes_the_pending_since_and_drains_after_the_batch():
    r = FakeRedis(beat(["ingest"], at=T0 + 125 * 60))
    d = await dg.check(FakeStore(r), "abc", env={}, now=T0 + 125 * 60, pending_since=T0)
    assert not d.go and json.loads(r.data[dg.HOLD_KEY])["mode"] == "draining"


@pytest.mark.asyncio
async def test_a_batching_flag_holds_no_long_job():
    sup, _ = make([bulk("score", 10), audit("check", 60)])
    sup.signals.redis = held_at(NOON, mode="batching")
    await sup.step()
    assert set(sup.runner.started) == {"score", "check"}


@pytest.mark.asyncio
async def test_the_sector_job_in_its_morning_hours_is_never_held_by_a_draining_move():
    """A draining move holds new long jobs; the sector job may start a new build only 03:30 to 07:30 IST, so a hold there would cost the day."""
    from finlit.jobs.registry import SECTOR_HOURS
    from jobs_fakes import ist
    t = ist(2026, 12, 10, 4, 0)
    sup, _ = make([bulk("sectors", 13, time_rule=SECTOR_HOURS, resumable=True), bulk("score", 20)], now=t)
    sup.signals.redis = held_at(t)
    await sup.step()
    assert sup.runner.started == ["sectors"]
    st = await sup.state.load_all()
    assert st["score"].state_reason.startswith("waiting for")


@pytest.mark.asyncio
async def test_a_job_that_runs_alone_counts_as_long_for_the_gate_whatever_its_class():
    """21 Dec 2026 (for #881): ai-h2h-check (light, 650 MB, running alone) was stopped by the move at 03:25: light jobs never held a move."""
    r = FakeRedis(beat(["ai-h2h-check"], alone=["ai-h2h-check"]))
    d = await dg.check(FakeStore(r), "abc", env={}, now=T0 + 5)
    assert not d.go and json.loads(r.data[dg.HOLD_KEY])["waitingFor"] == ["ai-h2h-check"]
    r = FakeRedis(beat(["results_light"], alone=[]))                         # a light job that shares the container: never holds a move
    assert (await dg.check(FakeStore(r), "abc", env={}, now=T0 + 5)).go


@pytest.mark.asyncio
async def test_a_job_only_queued_to_run_alone_never_holds_the_move():
    """22 Dec 2026 (for #899): the live move drained from 17:01 to the hard bound at 21:56 UTC "waiting for data-shadow" with nothing running. The jobs
    container (before #2271) named the job queued for the run-alone turn in `alone`; the drain kept it from starting, so the move waited for nothing.
    The gate counts a name in `alone` only while it is running."""
    r = FakeRedis(beat([], alone=["data-shadow"]))                              # queued for the turn, not running: the move goes in the gap
    d = await dg.check(FakeStore(r), "abc", env={}, now=T0 + 5)
    assert d.go and json.loads(r.data[dg.HOLD_KEY])["mode"] == "deploying"
    r = FakeRedis(beat(["results_light"], alone=["ai-h2h-check"]))               # another job runs, the queued one is not counted
    assert (await dg.check(FakeStore(r), "abc", env={}, now=T0 + 5)).go
    r = FakeRedis(beat(["ai-h2h-check", "results_light"], alone=["ai-h2h-check"]))   # running alone: it holds the move, as before
    d = await dg.check(FakeStore(r), "abc", env={}, now=T0 + 5)
    assert not d.go and json.loads(r.data[dg.HOLD_KEY])["waitingFor"] == ["ai-h2h-check"]
    # draining (pending past the batch): the queued name still holds nothing, the running one is waited for
    since = T0 - 130 * 60
    r = FakeRedis(beat([], alone=["data-shadow"]))
    assert (await dg.check(FakeStore(r), "abc", env={}, now=T0, pending_since=since)).go
    r = FakeRedis(beat(["data-shadow"], alone=["data-shadow"]))
    d = await dg.check(FakeStore(r), "abc", env={}, now=T0, pending_since=since)
    assert not d.go and json.loads(r.data[dg.HOLD_KEY])["mode"] == "draining" and json.loads(r.data[dg.HOLD_KEY])["waitingFor"] == ["data-shadow"]


@pytest.mark.asyncio
async def test_the_supervisor_names_the_jobs_that_run_alone_in_its_heartbeat():
    from test_jobs_supervisor import settle
    big = light("ai-h2h-check", 72, weight_mb=650)
    sup, clock = make([big], free=900)
    assert sup.alone_names() == []                                                     # no idle reading yet: nothing named
    await settle(sup, clock, 60)
    assert "ai-h2h-check" in sup.running
    sup._idle_free = [(NOON.timestamp() - 600 + 60 * i, 300) for i in range(5)]       # the most seen free with no job running: 300 MB
    assert sup.alone_names() == ["ai-h2h-check"]                                       # heavier than 300 MB: it runs alone
    sup.runner.of("ai-h2h-check").touch()
    await settle(sup, clock, 60)                                                       # a tick writes the heartbeat (while it still runs)
    assert sup.signals.beats and sup.signals.beats[-1].get("alone") == ["ai-h2h-check"]



@pytest.mark.asyncio
async def test_a_heartbeat_from_the_current_supervisor_holds_the_move_as_before():
    """22 Dec 2026 (for #899): the gate's running-only rule changes nothing for a supervisor with #2271 (it names only the jobs running alone): its
    own heartbeat, read by check(), still holds the move for the job running alone, in batching and in draining, for as long as it runs."""
    from test_jobs_supervisor import settle
    big = light("ai-h2h-check", 72, weight_mb=650)
    sup, clock = make([big], free=900)
    await settle(sup, clock, 60)
    sup._idle_free = [(NOON.timestamp() - 600 + 60 * i, 300) for i in range(5)]
    sup.runner.of("ai-h2h-check").touch()
    await settle(sup, clock, 60)
    hb = dict(sup.signals.beats[-1])
    assert hb.get("alone") == ["ai-h2h-check"] and "ai-h2h-check" in hb.get("running", [])
    now = float(hb["at"]) + 5
    for since in (None, now - 130 * 60, now - 290 * 60):                       # batching, draining, five minutes before the hard bound
        r = FakeRedis({BEAT_KEY: json.dumps(hb)})
        d = await dg.check(FakeStore(r), "abc", env={}, now=now, pending_since=since)
        assert not d.go and json.loads(r.data[dg.HOLD_KEY])["waitingFor"] == ["ai-h2h-check"], since
