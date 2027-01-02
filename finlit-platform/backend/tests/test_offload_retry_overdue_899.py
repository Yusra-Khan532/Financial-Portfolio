"""Offload, for #899 (26 Dec 2026): analog-stats' Actions run 51842284023 ended 14 s in on one HTTP 503 from the export (3 runs in 6 the same way),
and its run then read "running ... results due by" all weekend, since only impact-stats (weekday nights) expired it. Now (a) the runner's export
fetch is tried again on a 5xx or a dropped connection like its post (a 4xx is final), and a failed export is reported to the server at once;
(b) every dispatch pass expires every task's overdue run, and the jobs page reads an open run past its deadline as failed; (c) the export took
14.6 s in the web route, against the website's 10 s statement limit (the 503): a `precompute` task's export is now built by the job that dispatches
the run and the route serves that file; no limit is raised."""
import gzip
import io
import json
import logging
import urllib.error
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone

import pytest

from finlit.world.offload import api as oapi
from finlit.world.offload import client, dispatch, ledger, tasks
from test_integration import store  # noqa: F401  (fixture)
from test_world_offload import KEY, export_url, http, ledger_row, oapp  # noqa: F401  (fixture)

# Saturday 26 Dec 2026, 15:30 IST: outside the NIGHT window and not a weekday night (impact-stats does not run)
SAT = datetime(2026, 12, 26, 10, 0, tzinfo=timezone.utc)


class _Answer(io.BytesIO):
    def __init__(self, body: bytes, headers=None):
        super().__init__(body)
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _http(code: int):
    return urllib.error.HTTPError("https://x", code, "x", {}, io.BytesIO(b"{}"))


def _opener(answers, seen):
    def _open(req, timeout):
        seen.append(req.get_method())
        a = answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a
    return _open


# ------------------------------------------------------------------------------------------------ (a) the runner
def test_the_export_fetch_tries_again_on_a_5xx_or_a_dropped_connection_and_a_4xx_is_final(monkeypatch, capsys):
    body = gzip.compress(json.dumps({"task": "analog-stats", "days": []}).encode())
    seen, waits = [], []
    monkeypatch.setattr(client, "_open", _opener([_http(503), urllib.error.URLError("reset"), _Answer(body, {"X-Export-Seconds": "12.50"})], seen))
    got = client.fetch_export("https://finlitventures.com", KEY.encode(), "analog-stats", "github-1-1", sleep=waits.append)
    assert got["task"] == "analog-stats" and seen == ["GET"] * 3 and waits == [5.0, 10.0]
    out = capsys.readouterr().out.splitlines()
    assert out == ["retry attempt=1 http=503", "retry attempt=2 network=1", f"export bytes={len(body)} attempts=3 server_seconds=12.50"]
    # a 4xx: final at once, never asked again
    seen.clear()
    monkeypatch.setattr(client, "_open", _opener([_http(403), _Answer(body)], seen))
    with pytest.raises(urllib.error.HTTPError) as e:
        client.fetch_export("https://finlitventures.com", KEY.encode(), "analog-stats", "github-1-1", sleep=waits.append)
    assert e.value.code == 403 and seen == ["GET"]
    # every try a 5xx: the last one is raised after POST_TRIES tries
    seen.clear()
    monkeypatch.setattr(client, "_open", _opener([_http(503)] * client.POST_TRIES, seen))
    with pytest.raises(urllib.error.HTTPError):
        client.fetch_export("https://finlitventures.com", KEY.encode(), "analog-stats", "github-1-1", sleep=lambda s: None)
    assert len(seen) == client.POST_TRIES


def test_a_failed_export_is_reported_to_the_server_as_the_runs_failure(monkeypatch, capsys):
    seen, posted = [], []
    monkeypatch.setattr(client, "_open", _opener([_http(503)] * client.POST_TRIES, seen))
    monkeypatch.setattr(client, "post", lambda base, key, task, rid, payload, sleep=None: posted.append(payload) or {"status": "recorded"})
    assert client.run("analog-stats", "github", run_id="github-51842284023-1", env={"OFFLOAD_SECRET": KEY}, sleep=lambda s: None) == 1
    assert len(seen) == client.POST_TRIES and len(posted) == 1
    p = posted[0]
    assert p["status"] == "failed" and p["runId"] == "github-51842284023-1" and p["runner"] == "github"
    assert p["error"].startswith(f"the export answered HTTP 503 {client.POST_TRIES} times after ") and "nothing was computed" in p["error"]
    assert capsys.readouterr().out.strip().endswith("failed http=503")
    # a dropped connection every time: the same, with its own words
    posted.clear()
    monkeypatch.setattr(client, "_open", _opener([urllib.error.URLError("reset")] * client.POST_TRIES, []))
    assert client.run("analog-stats", "github", run_id="github-51842284023-2", env={"OFFLOAD_SECRET": KEY}, sleep=lambda s: None) == 1
    assert posted[0]["status"] == "failed" and posted[0]["error"].startswith(f"the export could not be reached {client.POST_TRIES} times (URLError)")


# ------------------------------------------------------------------------------------------------ (b) an overdue run reads failed and is expired
async def _open_run(st, run_id, task, status, deadline):
    async with st.pool.acquire() as conn:
        await conn.execute("INSERT INTO offload_runs (run_id, task, runner, status, created_at, dispatched_at, deadline_at) "
                           "VALUES ($1, $2, 'github', $3, $4, $4, $5)", run_id, task, status, deadline - timedelta(minutes=150), deadline)


@pytest.mark.asyncio
async def test_an_open_run_past_its_deadline_reads_failed_before_any_pass_expires_it(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM offload_runs")
    spec = tasks.TASKS["analog-stats"]
    due = SAT - timedelta(hours=40)                                    # dispatched Thursday night, results due Friday 01:30 IST
    await _open_run(store, "github-51842284023-1", "analog-stats", "running", due)
    async with store.pool.acquire() as conn:
        f = await ledger.facts(conn, spec)
    before = ledger.job_row(spec, f, due - timedelta(minutes=1))
    assert before["state"] == "running" and "results due by" in before["reason"] and before["consecutiveFailures"] == 0
    row = ledger.job_row(spec, f, SAT)
    assert row["state"] == "failed" and row["reason"].startswith("no results by the deadline (due by ") and "results due by" not in row["reason"]
    assert row["consecutiveFailures"] == 1 and row["lastStatus"] == "running"     # the ladder counts it; the ledger itself is unchanged


@pytest.mark.asyncio
async def test_every_dispatch_pass_expires_every_tasks_overdue_run_whichever_job_sends_it(store, monkeypatch):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM offload_runs")
    await _open_run(store, "github-51842284023-1", "analog-stats", "running", SAT - timedelta(hours=40))       # impact-stats' task
    await _open_run(store, "github-51842284024-1", "analog-stats", "dispatched", SAT + timedelta(minutes=5))   # not yet due: left alone
    assert tasks.TASKS["analog-stats"].job == "impact-stats"
    res = await dispatch.run(store, now=SAT, env={"OFFLOAD_SECRET": KEY}, job="offload-dispatch")
    assert "analog-stats" not in res["tasks"] and res["expiredOther"] == {"analog-stats": ["github-51842284023-1"]}
    assert all(t["action"] == "wait" for t in res["tasks"].values()) and res["status"] == "ok"        # nothing else is sent or computed
    gone = await ledger_row(store, "github-51842284023-1")
    assert gone["status"] == "expired" and gone["error"] == "no results by the deadline" and gone["finished_at"] == SAT
    assert (await ledger_row(store, "github-51842284024-1"))["status"] == "dispatched"
    # a task the pass does send still reports its own expired run in its own entry, as before
    await _open_run(store, "github-51842284025-1", "world-betas", "running", SAT - timedelta(minutes=1))
    monkeypatch.setattr(dispatch, "fallback", _no_fallback)
    res = await dispatch.run(store, now=SAT, env={"OFFLOAD_SECRET": KEY}, job="offload-dispatch")
    assert res["tasks"]["world-betas"]["expired"] == ["github-51842284025-1"] and "expiredOther" not in res


async def _no_fallback(st, spec, now, why):
    return {"status": "stored", "rows": 0, "detail": why}


# ------------------------------------------------------------------------------------------------ (c) the export built ahead by the job
KEPT = {"task": "world-betas", "days": ["2026-12-24"], "factors": {"brent": {"points": [["2026-12-24", 74.5]]}}, "closes": {"TCS": [3500.0]}}


def _export_counting(calls, payload=json.dumps(KEPT).encode()):
    async def export(conn, meta=None, **k):
        calls.append(dict(meta or {}))
        return gzip.compress(payload), {"symbols": 7}
    return export


@pytest.mark.asyncio
async def test_a_precompute_task_is_built_by_the_dispatching_job_and_the_route_serves_that_file(oapp, monkeypatch):  # noqa: F811
    st = oapp.state.store
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM offload_runs")
    # 2 Jan 2027: every task whose export reads the price history (13 to 67 s in the web route) is built ahead, not analog-stats alone
    assert {n for n, t in tasks.TASKS.items() if t.precompute} >= {"analog-stats", "factor-betas", "world-betas"}
    calls = []
    spec = replace(tasks.TASKS["world-betas"], precompute=True, export=_export_counting(calls))
    monkeypatch.setitem(tasks.TASKS, "world-betas", spec)
    # the dispatching job builds it (in its own process) and keeps it under the run id until the deadline
    got = await ledger.precompute_export(st, spec, "github-1111111-1")
    assert got["stored"] is True and got["bytes"] > 0 and calls == [{"runId": "github-1111111-1", "lastOkAt": None, "lastOkScope": None, "lastOkAgeHours": None}]
    assert 0 < await st.redis.ttl("offload:export:world-betas:github-1111111-1") <= spec.deadline_min * 60
    assert await st.redis.keys("offload:export:world-betas:github-1111111-1:tmp:*") == []          # written under a temporary key, then renamed
    assert got["asOf"] is None                                                                   # this stand-in file names no session
    async with http(oapp) as c:
        r = await c.get(export_url(run="github-1111111-1"))
        assert r.status_code == 200 and r.headers["x-export-built"] == "ahead" and float(r.headers["x-export-seconds"]) >= 0
        assert json.loads(gzip.decompress(r.content)) == KEPT and len(calls) == 1          # served as kept, nothing built again
        row = await ledger_row(st, "github-1111111-1")
        assert row["status"] == "running" and row["inputs_n"] == 7                                            # the run is entered as before
        # another run id (a backup schedule, a hand-started runner): nothing kept, so the route builds it itself, as before
        r = await c.get(export_url(run="github-2222222-1"))
        assert r.status_code == 200 and r.headers["x-export-built"] == "here" and len(calls) == 2 and calls[1]["runId"] == "github-2222222-1"
        # the CSV form of a kept file is the same file, as CSV
        r = await c.get(export_url(run="github-1111111-1", fmt="csv"))
        assert r.status_code == 200 and len(calls) == 2
        assert gzip.decompress(r.content).decode().splitlines() == ["kind,key,day,value", "factor,brent,2026-12-24,74.5", "close,TCS,2026-12-24,3500.0"]


@pytest.mark.asyncio
async def test_an_export_that_cannot_be_built_ahead_leaves_the_route_to_build_it(oapp, monkeypatch, caplog):  # noqa: F811
    st = oapp.state.store
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM offload_runs")

    async def broken(conn, meta=None, **k):
        raise RuntimeError("busy")
    spec = replace(tasks.TASKS["world-betas"], precompute=True, export=broken)
    with caplog.at_level(logging.WARNING, logger="finlit.world.offload"):
        got = await ledger.precompute_export(st, spec, "github-3333333-1")
    assert got["stored"] is False and got["why"] == "RuntimeError" and any("could not be built ahead" in m for m in caplog.messages)
    assert await ledger.stored_export(st.redis, "world-betas", "github-3333333-1") == (None, None)
    calls = []
    monkeypatch.setitem(tasks.TASKS, "world-betas", replace(spec, export=_export_counting(calls)))
    async with http(oapp) as c:
        r = await c.get(export_url(run="github-3333333-1"))
    assert r.status_code == 200 and r.headers["x-export-built"] == "here" and len(calls) == 1


@pytest.mark.asyncio
async def test_dispatch_builds_the_export_before_it_sends_the_run(store, monkeypatch):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM offload_runs")
    order = []

    async def pre(st, spec, rid):
        order.append(("built", spec.name, rid))
        return {"stored": True, "bytes": 1, "seconds": 0.0}

    async def send(spec, rid, env, client):
        order.append(("sent", spec.name, rid))
        return None
    monkeypatch.setattr(ledger, "precompute_export", pre)
    monkeypatch.setattr(dispatch, "send", send)
    res = await dispatch.run(store, now=SAT, env={"OFFLOAD_SECRET": KEY}, only="analog-stats", force="dispatch")
    t = res["tasks"]["analog-stats"]
    assert t["action"] == "dispatch" and t["precomputed"]["stored"] is True
    assert order == [("built", "analog-stats", t["runId"]), ("sent", "analog-stats", t["runId"])]
    # a task without the flag is sent as before, nothing built ahead
    order.clear()
    monkeypatch.setitem(tasks.TASKS, "world-betas", replace(tasks.TASKS["world-betas"], precompute=False))
    res = await dispatch.run(store, now=SAT, env={"OFFLOAD_SECRET": KEY}, only="world-betas", force="dispatch")
    assert "precomputed" not in res["tasks"]["world-betas"] and [o[0] for o in order] == ["sent"]


@pytest.mark.asyncio
async def test_the_sector_returns_are_planned_for_their_own_values_every_run(store):  # noqa: F811
    # from the 6th run of a prepared statement on one connection PostgreSQL may use its generic plan: 40.9 s against 2.4 s on a production-shaped copy
    days = [date(2026, 12, 21) + timedelta(days=i) for i in range(4)]
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO sector_master (sector_code, name) VALUES ('zz_plan_test', 'Plan test') ON CONFLICT DO NOTHING")
        sid = await conn.fetchval("SELECT id FROM sector_master WHERE sector_code = 'zz_plan_test'")
        for k in range(8):
            sym = f"ZZPLAN{k}"
            await conn.execute("INSERT INTO companies (symbol, name) VALUES ($1, $1) ON CONFLICT DO NOTHING", sym)
            await conn.execute("INSERT INTO listing_quotes (symbol, market_cap) VALUES ($1, 9e13) ON CONFLICT (symbol) DO UPDATE SET market_cap = 9e13", sym)
            await conn.execute("INSERT INTO company_sector_mapping (symbol, sector_id, is_primary) VALUES ($1, $2, true)", sym, sid)
            for j, d in enumerate(days):
                await conn.execute("INSERT INTO daily_candles (symbol, day, close, exch) VALUES ($1, $2, $3, 'NSE') ON CONFLICT DO NOTHING", sym, d, 100.0 + j)
        try:
            for _ in range(7):
                got = await tasks.sector_returns(conn, days)
            assert got["zz_plan_test"]["ret"][1] == pytest.approx(101 / 100 - 1)
            plans = await conn.fetch("SELECT generic_plans, custom_plans FROM pg_prepared_statements WHERE statement = $1", tasks.SECTOR_SQL)
            assert plans and plans[0]["generic_plans"] == 0 and plans[0]["custom_plans"] == 7
        finally:
            await conn.execute("DELETE FROM daily_candles WHERE symbol LIKE 'ZZPLAN%'")
            await conn.execute("DELETE FROM company_sector_mapping WHERE symbol LIKE 'ZZPLAN%'")
            await conn.execute("DELETE FROM listing_quotes WHERE symbol LIKE 'ZZPLAN%'")
            await conn.execute("DELETE FROM sector_master WHERE sector_code = 'zz_plan_test'")


@pytest.mark.asyncio
async def test_a_kept_file_from_an_earlier_day_is_never_served_as_todays(oapp, monkeypatch, caplog):  # noqa: F811
    st = oapp.state.store
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM offload_runs")
    calls = []
    payload = json.dumps({**KEPT, "asOf": "2026-12-24"}).encode()
    spec = replace(tasks.TASKS["world-betas"], precompute=True, export=_export_counting(calls, payload))
    monkeypatch.setitem(tasks.TASKS, "world-betas", spec)
    yesterday = datetime.now(timezone.utc) - timedelta(days=1)
    got = await ledger.precompute_export(st, spec, "github-4444444-1", now=yesterday)
    assert got["stored"] is True and got["asOf"] == "2026-12-24"
    kept, why = await ledger.stored_export(st.redis, "world-betas", "github-4444444-1")
    assert kept is None and why.startswith("the kept file was built on ") and "not today" in why
    assert (await ledger.stored_export(st.redis, "world-betas", "github-4444444-1", now=yesterday))[0] is not None   # the same day: used
    with caplog.at_level(logging.WARNING, logger="finlit.world.offload"):
        async with http(oapp) as c:
            r = await c.get(export_url(run="github-4444444-1"))
    assert r.status_code == 200 and r.headers["x-export-built"] == "here" and len(calls) == 2          # built afresh, not the old file
    assert any("not today" in m and "built here" in m for m in caplog.messages)
    # an unreadable kept value: built here too
    await st.redis.set("offload:export:world-betas:github-5555555-1", b"no header line")
    assert (await ledger.stored_export(st.redis, "world-betas", "github-5555555-1")) == (None, "the kept file could not be read")


@pytest.mark.asyncio
async def test_the_export_logs_the_registry_s_task_name_never_the_request_s_text(oapp, monkeypatch, caplog):  # noqa: F811
    # CodeQL "Log Injection" (train 36A, 26 Dec 2026): the task in the address went into the log lines; now the registry's own name does
    st = oapp.state.store
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM offload_runs")
    calls = []
    spec = replace(tasks.TASKS["world-betas"], precompute=True, export=_export_counting(calls))
    monkeypatch.setitem(tasks.TASKS, "wb-alias", spec)                   # the address says "wb-alias"; the registry's task is named world-betas
    monkeypatch.setattr(oapi, "SLOW_EXPORT_S", -1.0)                     # every export is "slow": the line is always written
    await st.redis.set("offload:export:wb-alias:github-6666666-1", b'{"builtOn": "2000-01-01", "inputs": 1}\nold')
    with caplog.at_level(logging.WARNING, logger="finlit.world.offload"):
        async with http(oapp) as c:
            r = await c.get(export_url(task="wb-alias", run="github-6666666-1"))
    assert r.status_code == 200
    lines = [m for m in caplog.messages if m.startswith("offload export ")]
    assert len(lines) == 2 and all(m.split()[2].rstrip(":") == "world-betas" for m in lines)       # the kept-file line and the slow line
    assert not any("wb-alias" in m for m in caplog.messages)                                         # the request's text is never logged
    assert all("\n" not in m and "\r" not in m for m in lines)
    # a name the registry does not hold never reaches a log line: refused before
    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="finlit.world.offload"):
        async with http(oapp) as c:
            r = await c.get("/api/world/offload/export/x%0Aforged%20line?run=github-1-1&exp=1&sig=x")
    assert r.status_code == 404 and not [m for m in caplog.messages if "forged" in m]
