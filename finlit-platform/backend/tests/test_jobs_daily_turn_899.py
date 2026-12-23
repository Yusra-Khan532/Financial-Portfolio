"""22 Dec 2026 (for #899, the coordinator from A12b's live read at 06:41 UTC): alt-data had not been attempted for about 30 hours and reported-eps had
never run, both waiting behind whichever job took the run-alone turn; the jobs container read 0 MB free with nothing running. The fair turn (#881,
oldest wait first) skipped a job that had completed and was still inside its promise, so alt-data (a 12-hour rhythm, a 50-hour promise) could wait
up to 50 hours. Now a job inside its promise counts as starved too once DAILY_TURN_H (a day) have passed since it last ran, so every job runs every
day (the owner's rule); the #881 exception still holds for the first day. /api/jobs/status shows the starved count and the longest waits."""
from datetime import timedelta

from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla, build_jobs
from finlit.jobs.status import starved_summary
from finlit.jobs.supervisor import DAILY_TURN_H, Supervisor

from test_jobs_fair_turn import TURN_S, world
from test_jobs_supervisor import NOON, light, make, settle

LIVE = {j.name: j for j in build_jobs({})}


def _ran(name, hours):
    at = NOON - timedelta(hours=hours)
    return JobState(job=name, first_seen_at=NOON - timedelta(days=10), last_attempt_at=at, last_success_at=at)


def test_a_job_inside_its_promise_is_starved_after_a_day_without_a_run():
    alt = LIVE["alt-data"]
    assert alt.interval_min == 720 and alt.sla.hours == 50 and DAILY_TURN_H == 24
    assert Supervisor.starved_h(alt, _ran("alt-data", 29.7), NOON) == 29.7          # was None: inside its 50-hour promise (the live case)
    assert Supervisor.starved_h(alt, _ran("alt-data", 20), NOON) is None              # inside the day: the #881 exception holds
    h2h = light("ai-h2h-check", 72, weight_mb=650, probe="ai-h2h-check", min_gap_min=30, sla=Sla("hours", 192))
    assert Supervisor.starved_h(h2h, _ran("ai-h2h-check", 8), NOON) is None           # #881's case: ran 8 hours ago, not starved
    daily = light("d", 50, sla=Sla("hours", 30))
    assert Supervisor.starved_h(daily, _ran("d", 26), NOON) is None                    # a daily job still needs its rhythm plus the grace (27 h)
    eps = LIVE["reported-eps"]
    assert Supervisor.starved_h(eps, JobState(job="reported-eps", first_seen_at=NOON - timedelta(hours=30)), NOON) == 30.0   # never ran


async def test_under_constant_pressure_alt_data_and_reported_eps_run_within_a_day():
    """Twenty late run-alone jobs and 0 MB free beside them (the live host): every turn is one job alone. Fails without the daily turn: alt-data,
    inside its promise, never counted as starved and the late jobs took every turn for its whole 50 hours."""
    worlds = [world(f"w{i}", 20 + i, weight_mb=300) for i in range(20)]
    alt, eps = LIVE["alt-data"], LIVE["reported-eps"]
    sup, clock = make(worlds + [alt, eps], free=0)
    for w in worlds:
        await sup.state.save(_ran(w.name, 2))                                          # past their 1-hour promise: late, every turn
    await sup.state.save(_ran("alt-data", 23))                                         # a day is about to pass since its last run
    await sup.state.save(JobState(job="reported-eps", first_seen_at=NOON - timedelta(hours=1)))   # just merged, never run
    born = {}
    for _ in range(24 * 60):                                                           # a day of decisions, a minute apart
        await settle(sup, clock, 60)
        for h in sup.runner.handles:
            born.setdefault(id(h), clock.now().timestamp())
            if h.rc is None and clock.now().timestamp() - born[id(h)] >= TURN_S:
                h.finish(0)
        if "alt-data" in sup.runner.started and "reported-eps" in sup.runner.started:
            break
    started = sup.runner.started
    assert "alt-data" in started and "reported-eps" in started, started[-20:]
    assert clock.now() - NOON <= timedelta(hours=24)


def test_the_status_shows_the_starved_count_and_the_longest_waits():
    jobs = [LIVE["alt-data"], LIVE["reported-eps"], light("fresh", 30, sla=Sla("hours", 30))]
    states = {"alt-data": _ran("alt-data", 29.7), "reported-eps": JobState(job="reported-eps", first_seen_at=NOON - timedelta(hours=40)),
              "fresh": _ran("fresh", 1)}
    rows = [{"name": "alt-data", "state": "waiting"}, {"name": "reported-eps", "state": "waiting"}, {"name": "fresh", "state": "waiting"}]
    s = starved_summary(jobs, states, rows, NOON)
    assert s["count"] == 2 and s["oldestWaitH"] == 40.0
    assert s["oldest"] == [{"job": "reported-eps", "waitedH": 40.0}, {"job": "alt-data", "waitedH": 29.7}]
    idle = [{"name": "alt-data", "state": "idle"}, {"name": "reported-eps", "state": "running"}, {"name": "fresh", "state": "idle"}]
    assert starved_summary(jobs, states, idle, NOON)["count"] == 0                     # only waiting jobs count


async def test_at_0_mb_with_nothing_of_ours_running_the_turn_starts_after_one_minute():
    """The coordinator's (b2): the settle lets memory our last job held come back; at 0 MB with nothing of ours running there is none to give back,
    so the turn starts after ALONE_ZERO_STEADY_S (two readings), not ALONE_STEADY_S. Fails without the rule: it waited the 3 minutes."""
    from finlit.jobs.supervisor import ALONE_STEADY_S, ALONE_ZERO_STEADY_S
    assert ALONE_ZERO_STEADY_S == 60 < ALONE_STEADY_S
    big = light("big", 10, weight_mb=300)
    sup, clock = make([big], free=0)
    sup._idle_free = [(clock.now().timestamp() - 3600, 262)]                    # the most seen free with nothing running: 262 MB (live)
    sup._last_busy = clock.now().timestamp()                                    # a job of ours has just finished
    await sup.step()
    assert sup.runner.started == []                                             # right after a job of ours: it still waits
    clock.advance(seconds=61)
    await sup.step()
    assert sup.runner.started == ["big"]                                        # 0 MB twice, a minute with nothing of ours: it starts


async def test_above_0_mb_the_turn_also_starts_after_one_minute():
    big = light("big", 10, weight_mb=300)
    sup, clock = make([big], free=40)
    sup._idle_free = [(clock.now().timestamp() - 3600, 262)]
    sup._last_busy = clock.now().timestamp()
    await sup.step()
    assert sup.runner.started == []
    clock.advance(seconds=61)
    await sup.step()
    assert sup.runner.started == ["big"]                                        # 22 Dec 2026 (#899, tests/test_jobs_idle_start_899.py): with nothing of ours running for ALONE_IDLE_START_S the run-alone job starts (was three minutes above 0 MB)
