"""11 Dec 2026: the "Background jobs" uptime check was red for 100 checks in a row. The system-level causes and their fixes:
  * every failed or killed run now says WHY (cause + scrubbed reason) on GET /api/jobs/status, with a 24-hour count by cause;
  * a SIGKILL is called out of memory only when the container's OOM counter moved; a move to new code is told apart from a restart;
  * the stop signal reaches the supervisor, which stops its jobs politely and records it;
  * the memory gate keeps free what the running jobs have not reached yet, so two heavy jobs never collide;
  * one disk ladder: alert before any job stops for the disk.
The gate's batched moves are in test_deploy_gate.py, the sector job's same-day make-up in test_jobs_registry.py."""
import json
from datetime import timedelta
from pathlib import Path

import pytest

from finlit.jobs import causes, resources
from finlit.jobs.state import MemoryState
from finlit.jobs.supervisor import MOVED_TEXT, RESTART_TEXT, STOP_TEXT, Supervisor
from jobs_fakes import FakeClock, FakePause, FakeResources, FakeRunner, FakeSignals, config
from test_jobs_supervisor import NOON, bulk, light, make

ROOT = Path(__file__).resolve().parents[2]


# ------------------------------------------------------------------------------------------------ the public reason
@pytest.mark.parametrize("raw, gone", [
    ("exit code 1: GET https://data.finedgeapi.com/api/v1/x?token=abc123secretvalue&s=1 -> 500", ["abc123secretvalue", "token="]),
    ("httpx.ConnectError: http://app:8001/api/prism failed", ["app:8001", "http://"]),
    ("Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig", ["eyJhbGciOiJIUzI1NiJ9"]),
    ("could not connect to 10.0.3.17:5432 (postgres)", ["10.0.3.17"]),
    ("api_key=sk-live-0123456789abcdef in header", ["sk-live-0123456789abcdef"]),
    ("OFFLOAD_GH_TOKEN is not set", ["OFFLOAD_GH_TOKEN"]),
    ("mail to someone@example.com refused", ["someone@example.com"]),
    ("redis://:hunter2@redis:6379/0 timed out", ["hunter2", "redis:6379"]),
])
def test_a_reason_shown_publicly_carries_no_secret_key_token_or_internal_address(raw, gone):
    out = causes.public_reason(raw)
    assert out and "\n" not in out
    for g in gone:
        assert g not in out, (g, out)


def test_a_public_web_address_keeps_only_its_host_and_a_long_reason_is_cut():
    assert causes.public_reason("GET https://www.nseindia.com/api/x?a=1 answered 403") == "GET www.nseindia.com answered 403"
    assert len(causes.public_reason("x" * 10 + " word" * 200)) <= 201
    assert causes.public_reason(None) is None and causes.public_reason("  ") is None


def test_the_known_keys_of_the_process_are_removed_first(monkeypatch):
    monkeypatch.setenv("FINEDGE_API_KEY", "plainkeyvalue42")
    assert "plainkeyvalue42" not in causes.public_reason("refused: plainkeyvalue42 is not valid")


@pytest.mark.parametrize("status, reason, counts, want", [
    ("killed", "killed by SIGKILL (most likely out of memory)", {}, "oom"),
    ("killed", "killed by SIGKILL (not by the memory limit: ...)", {"cause": "sigkill"}, "sigkill"),
    ("killed", RESTART_TEXT, {}, "supervisor-restart"),
    ("killed", STOP_TEXT, {}, "supervisor-stop"),
    ("killed", MOVED_TEXT.format(old="a", new="b"), {}, "deploy-move"),
    ("timeout", "ran longer than its 90-minute limit", {}, "timeout"),
    ("timeout", "no output or heartbeat for 25 minutes (hung)", {}, "hung"),
    ("failed", "exit code 1: boom", {}, "failed"),
    ("killed", "paused for the sectors job (owner, 21 Nov 2026)", {}, "paused"),
    ("ok", None, {}, None), ("partial", "x", {}, None),
])
def test_every_stop_has_a_cause_also_for_rows_written_before_causes_were_recorded(status, reason, counts, want):
    assert causes.cause_of(status, reason, counts) == want


def test_last_failure_is_one_short_public_line_with_its_cause():
    from datetime import datetime, timezone
    lf = causes.last_failure({"status": "killed", "reason": "killed by SIGKILL (most likely out of memory)", "finished_at": datetime(2026, 12, 11, 9, 38, tzinfo=timezone.utc),
                              "counts": json.dumps({"cause": "oom", "peakMb": 512})})
    assert lf == {"at": "2026-12-11T09:38:00+00:00", "status": "killed", "cause": "oom", "causeText": causes.CAUSE_TEXT["oom"], "system": True,
                  "reason": "killed by SIGKILL (most likely out of memory)", "peakMb": 512}
    assert causes.last_failure({"status": "ok"}) is None and causes.last_failure(None) is None


# ------------------------------------------------------------------------------------------------ the supervisor records the cause
pytestmark_async = pytest.mark.asyncio


@pytest.mark.asyncio
async def test_a_sigkill_is_out_of_memory_only_when_the_containers_oom_counter_moved():
    sup, clock = make([bulk("big", 10, weight_mb=300), bulk("other", 20, weight_mb=300)], free=2000)
    sup.resources.oom = 4
    await sup.step()
    assert sup.runner.started == ["big"]
    sup.resources.oom = 5                                                     # the kernel's memory limit killed a process meanwhile
    sup.runner.of("big").finish(-9)
    await sup.poll()
    run = [r for r in sup.state.runs if r["job"] == "big" and r["status"] == "killed"][-1]
    assert run["counts"]["cause"] == "oom" and "out of memory" in run["reason"] and "weight is 300 MB" in run["reason"]
    clock.advance(minutes=5)
    await sup.step()
    sup.runner.of("other").finish(-9)                                         # SIGKILL, counter unchanged: not the memory limit
    await sup.poll()
    run = [r for r in sup.state.runs if r["job"] == "other" and r["status"] == "killed"][-1]
    assert run["counts"]["cause"] == "sigkill" and "not by the memory limit" in run["reason"]


@pytest.mark.asyncio
async def test_timeouts_hangs_and_failures_carry_their_cause_and_peak():
    sup, clock = make([bulk("slow", 10, max_runtime_min=10, stall_min=None), light("quiet", 5, stall_min=5), light("bad", 6)], free=2000)
    await sup.step()
    sup.runner.of("bad").finish(2, "ValueError: x")
    clock.advance(minutes=11)
    await sup.step()                                                          # slow passes its limit, quiet has been silent for 11 minutes
    await sup.step()
    runs = {r["job"]: r for r in sup.state.runs if r["status"] in ("failed", "timeout")}
    assert runs["bad"]["counts"]["cause"] == "failed" and runs["bad"]["counts"]["peakMb"] == 120
    assert runs["slow"]["counts"]["cause"] == "timeout" and runs["quiet"]["counts"]["cause"] == "hung"


@pytest.mark.asyncio
async def test_a_restart_on_the_same_code_and_a_move_to_new_code_are_told_apart(monkeypatch):
    for old, new, cause in (("aaa1111", "aaa1111", "supervisor-restart"), ("aaa1111", "bbb2222", "deploy-move")):
        monkeypatch.setenv("APP_VERSION", new)
        state = MemoryState()
        rid = await state.start_run("ingest", NOON - timedelta(minutes=30), 1, 4242)
        stopped = await state.start_run("score", NOON - timedelta(minutes=40), 1, 4243)
        await state.finish_run(stopped, NOON - timedelta(minutes=1), "killed", STOP_TEXT, None, 2340.0, None, {"cause": "supervisor-stop"})
        clock = FakeClock(NOON)
        sig = FakeSignals()
        sig.prev = {"version": old, "at": NOON.timestamp() - 60}
        sup = Supervisor(jobs=[bulk("ingest", 10), bulk("score", 20)], state=state, runner=FakeRunner(clock), resources=FakeResources(), signals=sig,
                         pause=FakePause(), clock=clock, config=config(), env={})
        assert await sup.reconcile() == 1
        run = state.runs[rid - 1]
        assert run["status"] == "killed" and run["counts"]["cause"] == cause
        st = (await state.load_all())["ingest"]
        assert st.retry_at == NOON + timedelta(minutes=1)                    # no failure counted, it continues in a minute
        assert st.consecutive_failures == 0
        prev_stop = state.runs[stopped - 1]
        assert prev_stop["counts"]["cause"] == ("deploy-move" if cause == "deploy-move" else "supervisor-stop")
        if cause == "deploy-move":
            assert "aaa1111 to bbb2222" in run["reason"] and prev_stop["reason"] == run["reason"]


@pytest.mark.asyncio
async def test_the_heartbeat_names_the_code_and_when_each_job_started(monkeypatch):
    monkeypatch.setenv("APP_VERSION", "abc1234")
    sup, _ = make([bulk("big", 10)])
    await sup.step()
    beat = sup.signals.beats[-1]
    assert beat["version"] == "abc1234" and beat["runningSince"] == {}
    await sup.step()
    assert sup.signals.beats[-1]["runningSince"] == {"big": NOON.timestamp()}


@pytest.mark.asyncio
async def test_on_stop_every_job_gets_the_signal_first_and_the_stop_is_recorded():
    sup, _ = make([bulk("big", 10), light("l", 5)])
    await sup.step()
    handles = [sup.runner.of("big"), sup.runner.of("l")]
    await sup.shutdown()
    assert all(h.terminated for h in handles) and not any(h.killed for h in handles)
    stops = [r for r in sup.state.runs if r["status"] == "killed"]
    assert {r["job"] for r in stops} == {"big", "l"} and all(r["counts"]["cause"] == "supervisor-stop" for r in stops)


def test_the_jobs_container_passes_the_stop_signal_to_the_whole_process_group():
    compose = (ROOT / "deploy/aws/docker-compose.aws.yml").read_text()
    jobs = compose.split("\n  jobs:\n", 1)[1].split("\n  db:\n", 1)[0]
    assert 'TINI_KILL_PROCESS_GROUP: "1"' in jobs and "init: true" in jobs
    grace = int(jobs.split("stop_grace_period:", 1)[1].split("s", 1)[0])
    from finlit.jobs.supervisor import SHUTDOWN_WAIT_S
    assert grace > SHUTDOWN_WAIT_S                                            # the jobs get their polite stop before docker's SIGKILL


# ------------------------------------------------------------------------------------------------ memory: two heavy jobs never collide
@pytest.mark.asyncio
async def test_a_running_jobs_weight_not_reached_yet_is_kept_free_for_it():
    """The free memory read a minute after a heavy job started does not include what it is about to load; a second heavy job started into that gap
    pushed the container over its limit."""
    sup, clock = make([light("big", 10, weight_mb=450), light("heavy-light", 20, weight_mb=300)], free=580)
    await sup.step()
    assert sup.runner.started == ["big"]                                      # 580 free: big (450) fits, the second one not beside it
    sup.runner.of("big").rss = 150                                            # still loading: 300 MB of its weight to come
    clock.advance(seconds=61)
    await sup.step()                                                          # the reading still says 580 free, but 300 of it is big's
    assert sup.runner.started == ["big"]
    assert "waiting for memory" in (await sup.state.load_all())["heavy-light"].state_reason
    assert sup.outstanding_mb() == 300
    sup.runner.of("big").rss = 450                                            # big reached its weight: what is free now really is free
    sup.resources.free_mb = 350
    clock.advance(seconds=61)
    await sup.step()
    assert sup.runner.started == ["big", "heavy-light"]


# ------------------------------------------------------------------------------------------------ the disk ladder
def test_the_disk_ladder_alerts_before_any_job_stops_and_the_shell_scripts_agree():
    from finlit import dochistory, finedge_capture
    from finlit.jobs import freshness
    assert list(resources.DISK_LADDER) == sorted(resources.DISK_LADDER)
    assert freshness.DISK_ALERT_PCT == resources.DISK_ALERT_PCT < resources.DISK_STOP_WRITES_PCT
    assert finedge_capture.DISK_STOP_PCT == dochistory.DISK_STOP_PERCENT == resources.DISK_STOP_WRITES_PCT
    auto = (ROOT / "deploy/aws/auto-deploy.sh").read_text()
    assert f"conf DISK_CLEAN_PCT {resources.DISK_CLEAN_PCT:.0f}" in auto
    deploy = (ROOT / "deploy/aws/deploy.sh").read_text()
    assert f'[ "$pct" -ge {resources.DISK_DEPLOY_CLEAN_PCT:.0f} ]' in deploy and f'-lt {resources.DISK_DEPLOY_REFUSE_PCT:.0f} ]' in deploy


def test_the_oom_counter_is_read_from_cgroup_v2_and_v1(tmp_path):
    (tmp_path / "memory.events").write_text("low 0\nhigh 0\nmax 12\noom 3\noom_kill 2\n")
    assert resources.oom_kills(str(tmp_path)) == 2
    v1 = tmp_path / "v1"
    (v1 / "memory").mkdir(parents=True)
    (v1 / "memory" / "memory.oom_control").write_text("oom_kill_disable 0\nunder_oom 0\noom_kill 7\n")
    assert resources.oom_kills(str(v1)) == 7
    assert resources.oom_kills(str(tmp_path / "none")) is None


# ------------------------------------------------------------------------------------------------ the status shows why (real Postgres and Redis)
from test_integration import store  # noqa: E402,F401  (fixture)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_status_rows_carry_the_last_failure_and_the_24_hour_causes(store):  # noqa: F811
    from finlit.jobs import status as jobs_status
    from finlit.jobs.registry import build_jobs
    from finlit.jobs.state import PgState
    from test_jobs_integration import NOW, clean
    await clean(store)
    await PgState(store.pool).ensure([j.name for j in build_jobs({})], NOW - timedelta(days=30))
    rows = (("sectors", "killed", RESTART_TEXT, {"cause": "supervisor-restart"}, 3),
            ("sectors", "killed", "killed by SIGKILL (out of memory: ...)", {"cause": "oom", "peakMb": 512}, 1),
            ("world-cluster", "failed", "exit code 1: ConnectError http://app:8001/x?token=zzzsecretzzz", {"cause": "failed"}, 2),
            ("presets", "killed", STOP_TEXT, {}, 30), ("prism", "ok", None, {}, 1))
    async with store.pool.acquire() as conn:
        for job, st, reason, counts, hours in rows:
            await conn.execute("INSERT INTO job_runs (job, status, reason, counts, started_at, finished_at) VALUES ($1, $2, $3, $4::jsonb, "
                               "now() - make_interval(hours => $5) - interval '5 minutes', now() - make_interval(hours => $5))", job, st, reason, json.dumps(counts), hours)
    body = await jobs_status.build(store, store.redis, NOW, {"FUND_LOADS_ENABLED": "0"})
    job = {j["name"]: j for j in body["jobs"]}
    assert job["sectors"]["lastFailure"]["cause"] == "oom" and job["sectors"]["lastFailure"]["peakMb"] == 512 and job["sectors"]["lastFailure"]["system"]
    assert job["sectors"]["stops24h"] == {"supervisor-restart": 1, "oom": 1}
    wc = job["world-cluster"]["lastFailure"]
    assert wc["cause"] == "failed" and "zzzsecretzzz" not in wc["reason"] and "app:8001" not in wc["reason"] and not wc["system"]
    assert job["presets"]["lastFailure"]["cause"] == "supervisor-stop" and "stops24h" not in job["presets"]      # older than 24 h: last failure only
    assert "lastFailure" not in job["prism"]
    assert body["stops24h"]["byCause"] == {"supervisor-restart": 1, "oom": 1, "failed": 1} and body["stops24h"]["system"] == 2
    await clean(store)
