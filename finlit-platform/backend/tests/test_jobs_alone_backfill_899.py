"""22 Dec 2026 (for #899, the coordinator from the live table at 07:30 UTC): market-mood (520 MB, more than the jobs container has free with nothing
running) held the run-alone turn while technicals ran, and kpi-registry (due by 08:45 UTC) waited behind it with "its wait has not begun".

(a1) While the run-alone job waits for the running jobs to finish, a light job that fits now and is done before they are expected to end (each
     one's start plus its measured run time) goes in that gap: it never delays the run-alone job. Unknown run times: no gap, as before.
(a2) The turn's numbers are published (heartbeat aloneTurn) and shown on /api/jobs/status with the jobs queued behind it.
(b)  A job the running supervisor does not have (company-mix, merged a minute after the jobs container's code) says why it has not started.
The run-alone job itself keeps its turn: a job heavier than the free memory runs alone, never skipped (market-mood last succeeded at 05:15 UTC)."""
from datetime import timedelta

from finlit.jobs.due import JobState
from finlit.jobs.registry import Job
from finlit.jobs.status import alone_turn, not_running_code

from test_jobs_supervisor import bulk, light, make, settle


async def _setup(small_rt=60.0, long_rt=3600.0, small_mb=60):
    sup, clock = make([bulk("long", 20, weight_mb=50, stall_min=120), light("heavy", 5, weight_mb=300, interval_min=20),
                       light("small", 10, weight_mb=small_mb, interval_min=20)], free=200)
    now = clock.now()
    for n in ("heavy", "small"):                                                     # both done just now: due again in 20 minutes
        s = JobState(job=n, first_seen_at=now - timedelta(days=3))
        s.last_success_at = s.last_attempt_at = now
        s.last_status = "ok"
        await sup.state.save(s)
    sup.runtimes = {"small": small_rt, **({"long": long_rt} if long_rt else {})}
    sup._weights_mono = now.timestamp()                                              # as if read from job_runs just now
    await sup.step()
    assert sup.runner.started == ["long"]
    await settle(sup, clock, 21 * 60)                                                # heavy and small due; long runs 39 more minutes
    return sup, clock


async def test_a_light_job_done_before_the_running_jobs_end_goes_in_while_the_run_alone_job_waits_for_them():
    sup, clock = await _setup()
    assert sup.runner.started == ["long", "small"]
    st = await sup.state.load_all()
    assert st["heavy"].state == "waiting" and "runs alone; long first finish" in st["heavy"].state_reason   # heavy keeps its turn
    await settle(sup, clock, 61)                                                     # the heartbeat carries the last decision's turn
    turn = sup.signals.beats[-1]["aloneTurn"]
    assert turn["job"] == "heavy" and turn["needMb"] == 300 and turn["bestFreeMb"] == 200 and turn["waitsFor"] == ["long"]
    assert turn["runningEndAt"] and turn["since"]
    since = turn["since"]
    await settle(sup, clock, 61)                                                     # small, let in, is named apart from what heavy waits for
    turn = sup.signals.beats[-1]["aloneTurn"]
    assert turn["letIn"] == ["small"] and turn["waitsFor"] == ["long"] and turn["since"] == since   # the turn's start, not this tick's


async def test_no_gap_when_the_light_job_would_outlast_the_running_jobs_or_their_time_is_unknown():
    sup, _ = await _setup(small_rt=3000.0)                                           # 50 minutes, long ends in 39
    assert sup.runner.started == ["long"]
    reason = (await sup.state.load_all())["small"].state_reason
    assert "needs the memory to itself" in reason and "the running jobs are expected to end in" in reason
    sup, _ = await _setup(long_rt=None)                                              # long's run time never measured
    assert sup.runner.started == ["long"]
    assert "(its wait has not begun)" in (await sup.state.load_all())["small"].state_reason


async def test_no_gap_for_a_light_job_that_does_not_fit_now():
    sup, _ = await _setup(small_mb=210)                                              # more than the 200 MB free
    assert sup.runner.started == ["long"]
    assert "MB free" in (await sup.state.load_all())["small"].state_reason


def test_the_status_page_lists_the_turn_and_the_jobs_queued_behind_it():
    rows = [{"name": "market-mood", "reason": "waiting for memory: 14 MB free, needs about 520 MB ..."},
            {"name": "kpi-registry", "reason": "waiting: market-mood needs the memory to itself (about 520 MB) and runs alone first (its wait has not begun)"},
            {"name": "ath", "reason": "waiting: market-mood needs the memory to itself (about 520 MB) and runs alone first"},
            {"name": "quotes", "reason": "up to date"}]
    turn = {"job": "market-mood", "needMb": 520, "bestFreeMb": 234, "freeMb": 14, "waitsFor": ["technicals"], "letIn": []}
    got = alone_turn(turn, rows)
    assert got["queued"] == ["ath", "kpi-registry"] and got["needMb"] == 520 and got["bestFreeMb"] == 234 and "never skipped" in got["note"]
    assert alone_turn(None, rows) is None and alone_turn({}, rows) is None


def test_a_job_the_running_supervisor_does_not_have_says_why():
    jobs = [Job("company-mix", ("company-mix",), cls="light", priority=65, weight_mb=180), Job("quotes", ("quotes",), cls="light", priority=10),
            Job("sched", ("x",), cls="light", priority=1, external=True)]
    rows = [{"name": "company-mix", "state": "idle", "reason": None}, {"name": "quotes", "state": "idle", "reason": None},
            {"name": "sched", "state": "idle", "reason": None}, {"name": "world-betas", "state": "idle", "reason": None}]
    gate = {"by": "supervisor", "jobs": {"quotes": {"weightMb": 190}}}
    assert not_running_code(rows, jobs, gate, "04d6cb3") == ["company-mix"]
    assert "jobs container's code yet (it runs 04d6cb3)" in rows[0]["reason"] and rows[0]["notInRunningCode"]
    assert rows[1]["reason"] is None and rows[2]["reason"] is None and rows[3]["reason"] is None   # known, external, offloaded: untouched
    rows2 = [{"name": "company-mix", "state": "idle", "reason": None}]
    assert not_running_code(rows2, jobs, {"by": "status", "jobs": {}}, "x") == [] and rows2[0]["reason"] is None   # weights not the supervisor's
    rows3 = [{"name": "company-mix", "state": "waiting", "reason": "waiting for memory"}]
    assert not_running_code(rows3, jobs, gate, "x") == [] and rows3[0]["reason"] == "waiting for memory"       # its own reason stays
