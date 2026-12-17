"""task #743 (15 Dec 2026): the CPU each background job really uses. job_runs had duration and peak memory per run but not CPU, so the jobs that
drive the server's CPU could not be told from those that mostly wait (finedge-capture: 5,052 minutes of wall clock in 7 days at under 1% CPU).
  * ProcHandle.cpu_s() reads utime + stime + cutime + cstime from /proc/<pid>/stat (also when the command name holds spaces or ')'), keeps the last
    good value after the process is gone, and takes a last reading at exit before the process is reaped;
  * ShardHandle sums its parts; the supervisor stores `cpuS` in the run's counts (finished, killed, stopped); a handle without cpu_s() still works;
  * GET /api/jobs/status shows cpuMin24h / cpuMin7d per job and cpuTop24h with each job's share."""
import json
import subprocess  # nosec B404 - fixed argument list, no shell
import sys
import time
from datetime import timedelta

import pytest

from finlit.jobs import runner as runner_mod
from finlit.jobs.runner import ProcHandle, ShardHandle, parse_cpu_ticks
from test_jobs_supervisor import bulk, light, make

BURN = "import time\nt = time.process_time()\nwhile time.process_time() - t < 0.5:\n    pass\n"


# ------------------------------------------------------------------------------------------------ reading /proc/<pid>/stat
def test_the_stat_line_is_split_after_the_last_parenthesis_so_a_name_with_spaces_and_brackets_parses():
    # fields: pid (comm) state ppid pgrp session tty tpgid flags minflt cminflt majflt cmajflt utime stime cutime cstime ...
    tail = "S 1 1 1 0 -1 4194560 10 0 0 0 150 50 30 20 20 0 1 0 100 1000 10"
    for comm in ("python", "my job (x) y", "a) b) c", "((", ") S 9 9 9 0 -1 0 0 0 0 0 999 999 999 999"):
        line = f"4242 ({comm}) {tail}\n"
        assert parse_cpu_ticks(line) == 150 + 50 + 30 + 20, comm
    assert parse_cpu_ticks("garbage") is None and parse_cpu_ticks("1 (x) S 1 2") is None and parse_cpu_ticks("") is None


def test_cpu_seconds_divides_the_ticks_by_the_clock_rate(monkeypatch, tmp_path):
    stat = tmp_path / "stat"
    stat.write_text("7 (job name) R 1 1 1 0 -1 0 0 0 0 0 300 100 50 50 20 0 1 0 1 1 1\n")
    monkeypatch.setattr(runner_mod, "_stat_path", lambda pid: str(stat))
    monkeypatch.setattr(runner_mod, "CLK_TCK", 100)
    assert runner_mod._cpu_s(7) == 5.0


def _handle(tmp_path, code=BURN):
    proc = subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,  # nosec B603
                            start_new_session=True)
    return ProcHandle(proc, tmp_path / "job.log", tmp_path / "job.hb")


def test_a_real_child_that_burns_half_a_second_is_measured_and_the_value_is_kept_after_it_exits(tmp_path):
    h = _handle(tmp_path)
    first = h.cpu_s()
    assert first is not None and first < 0.5
    samples, t0 = [], time.time()
    while h.poll() is None and time.time() - t0 < 20:
        v = h.cpu_s()
        if v is not None:
            samples.append(v)
        time.sleep(0.05)
    assert h.poll() == 0
    assert samples == sorted(samples)                                     # it only grows
    final = h.cpu_s()                                                     # the process is reaped: /proc/<pid>/stat is gone, the last value stays
    assert final is not None and final >= 0.3 and final >= samples[-1]
    assert h.cpu_s() == final


def test_the_last_reading_is_taken_at_exit_before_the_process_is_reaped(tmp_path):
    """Sampled only every few seconds, the CPU of a run's last seconds would be lost. poll() reads the exited (not yet reaped) process first."""
    h = _handle(tmp_path)
    assert h.cpu_s() is not None and h.cpu_s() < 0.4                     # one early sample only, then no sampling at all until it has ended
    t0 = time.time()
    while h.poll() is None and time.time() - t0 < 20:
        time.sleep(0.2)
    assert h.cpu_s() >= 0.45


def test_a_process_that_is_gone_before_any_reading_gives_none(tmp_path):
    h = _handle(tmp_path, "pass")
    h.proc.wait()                                                         # reaped behind the handle's back: nothing to read
    assert h.cpu_s() is None


class _Part:
    def __init__(self, cpu):
        self.pid, self.cpu = 1, cpu

    def cpu_s(self):
        return self.cpu


def test_a_sharded_job_sums_its_parts_and_a_part_without_a_reading_counts_nothing():
    assert ShardHandle([_Part(1.5), _Part(2.25)]).cpu_s() == 3.75
    assert ShardHandle([_Part(1.5), _Part(None)]).cpu_s() == 1.5
    assert ShardHandle([_Part(None), _Part(None)]).cpu_s() is None


# ------------------------------------------------------------------------------------------------ the supervisor stores cpuS
@pytest.mark.asyncio
async def test_the_finished_run_records_its_cpu_seconds():
    sup, clock = make([bulk("big", 10)])
    await sup.step()
    h = sup.runner.of("big")
    h.cpu = 12.34
    await sup.poll()
    assert sup.running["big"].cpu_s == 12.34
    h.cpu = 61.06
    h.finish(0)
    clock.advance(seconds=5)
    await sup.step()
    run = [r for r in sup.state.runs if r["job"] == "big"][-1]
    assert run["status"] == "ok" and run["counts"]["cpuS"] == 61.1 and run["counts"]["peakMb"] == 120


@pytest.mark.asyncio
async def test_a_handle_without_cpu_or_without_a_reading_records_no_cpu_and_nothing_else_changes():
    sup, clock = make([bulk("big", 10), light("l", 5)])
    await sup.step()
    sup.runner.of("big").cpu = None                                       # no reading yet
    h = sup.runner.of("l")
    h.cpu_s = None                                                        # an older handle shape: getattr(handle, "cpu_s") is not callable
    sup.runner.of("big").finish(0)
    h.finish(0)
    clock.advance(seconds=5)
    await sup.step()
    runs = {r["job"]: r for r in sup.state.runs}
    assert runs["big"]["status"] == "ok" and runs["l"]["status"] == "ok"
    assert "cpuS" not in runs["big"]["counts"] and "cpuS" not in runs["l"]["counts"]


@pytest.mark.asyncio
async def test_killed_timed_out_and_stopped_runs_record_their_cpu_too():
    sup, clock = make([bulk("big", 10, max_runtime_min=1), light("l", 5)])
    await sup.step()
    sup.runner.of("big").cpu = 40.0
    clock.advance(minutes=2)
    await sup.step()                                                      # over its limit: sent the stop signal
    assert sup.runner.of("big").terminated
    clock.advance(seconds=5)
    await sup.step()                                                      # it ended: recorded as a timeout
    run = [r for r in sup.state.runs if r["job"] == "big"][-1]
    assert run["status"] == "timeout" and run["counts"]["cpuS"] == 40.0 and run["counts"]["cause"] == "timeout"
    sup.runner.of("l").cpu = 3.333
    await sup.shutdown()
    stop = [r for r in sup.state.runs if r["job"] == "l"][-1]
    assert stop["status"] == "killed" and stop["counts"] == {"cause": "supervisor-stop", "cpuS": 3.3}


# ------------------------------------------------------------------------------------------------ the status (real Postgres and Redis)
from test_integration import store  # noqa: E402,F401  (fixture)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_status_shows_cpu_minutes_per_job_and_the_top_jobs_of_24_hours(store):  # noqa: F811
    from finlit.jobs import status as jobs_status
    from finlit.jobs.registry import build_jobs
    from finlit.jobs.state import PgState
    from test_jobs_integration import NOW, clean
    await clean(store)
    await PgState(store.pool).ensure([j.name for j in build_jobs({})], NOW - timedelta(days=30))
    rows = (("technicals", "ok", {"cpuS": 600.0}, 2), ("technicals", "ok", {"cpuS": 300.0}, 5),
            ("technicals", "ok", {"cpuS": 1200.0}, 72),                       # 3 days ago: in 7 days only
            ("finedge-capture", "ok", {"cpuS": 90.0, "peakMb": 80}, 1), ("finedge-capture", "killed", {"cause": "supervisor-stop", "cpuS": 6.0}, 3),
            ("prism", "ok", {"peakMb": 200}, 1),                                       # no cpuS yet (a run before task #743)
            ("presets", "ok", {"cpuS": 999.0}, 24 * 9))                                # older than 7 days: not counted
    async with store.pool.acquire() as conn:
        for job, st, counts, hours in rows:
            await conn.execute("INSERT INTO job_runs (job, status, counts, started_at, finished_at) VALUES ($1, $2, $3::jsonb, "
                               "now() - make_interval(hours => $4) - interval '5 minutes', now() - make_interval(hours => $4))", job, st, json.dumps(counts), hours)
    body = await jobs_status.build(store, store.redis, NOW, {"FUND_LOADS_ENABLED": "0"})
    job = {j["name"]: j for j in body["jobs"]}
    assert job["technicals"]["cpuMin24h"] == 15.0 and job["technicals"]["cpuMin7d"] == 35.0
    assert job["finedge-capture"]["cpuMin24h"] == 1.6 and job["finedge-capture"]["cpuMin7d"] == 1.6
    assert job["prism"]["cpuMin24h"] is None and job["prism"]["cpuMin7d"] is None          # no run with cpuS: null, not 0
    assert job["presets"]["cpuMin24h"] is None and job["presets"]["cpuMin7d"] is None
    top = body["cpuTop24h"]
    assert [t["name"] for t in top] == ["technicals", "finedge-capture"]
    assert top[0] == {"name": "technicals", "cpuMin": 15.0, "runs": 2, "share": round(900 / 996, 3)}
    assert top[1]["runs"] == 2 and top[1]["share"] == round(96 / 996, 3)
    assert "database" in body["cpuNote"] and "peak memory" in body["cpuNote"]
    await clean(store)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_status_without_any_cpu_reading_gives_nulls_and_an_empty_top_list(store):  # noqa: F811
    from finlit.jobs import status as jobs_status
    from test_jobs_integration import NOW, clean
    await clean(store)
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO job_runs (job, status, counts, started_at, finished_at) VALUES ('prism', 'ok', '{\"peakMb\": 10}'::jsonb, "
                           "now() - interval '2 hours', now() - interval '1 hour')")
        await conn.execute("INSERT INTO job_runs (job, status, counts, started_at, finished_at) VALUES ('quotes', 'ok', '{\"cpuS\": \"n/a\"}'::jsonb, "
                           "now() - interval '2 hours', now() - interval '1 hour')")      # a value that is not a number never breaks the status
    body = await jobs_status.build(store, store.redis, NOW, {"FUND_LOADS_ENABLED": "0"})
    assert body["cpuTop24h"] == [] and body["cpuNote"]
    assert all(j.get("cpuMin24h") is None and j.get("cpuMin7d") is None for j in body["jobs"])
    assert body["supervisor"] is not None and "jobs" in body                                  # the rest of the status is built as usual
    await clean(store)
