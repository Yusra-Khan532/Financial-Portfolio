"""The FinEdge capture (finlit/finedge_capture.py). No test calls the network: answers come from the recorded fixtures (fixture_transport) or from a
small mock that adds throttles, refusals and an echoed key on purpose. Every test checks the key never reaches a stored row, a summary or a log."""
import asyncio
import inspect
import gzip
import json
import logging
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import httpx
import pytest

from finlit import finedge_capture as fc
from finlit.finedge import FinEdgeClient, fixture_transport
from finlit.flows import get_meta
from finlit.jobs import probes
from finlit.jobs.registry import by_name, limit_policy
from test_integration import make_settings, store  # noqa: F401

KEY = "SECRETKEY-test-123456"
TODAY = date(2026, 11, 29)


def test_plan_covers_both_bases_every_endpoint_and_never_the_key():
    rows = fc.company_rows("M&M", 1, TODAY)
    keys = [r["req_key"] for r in rows]
    assert len(keys) == len(set(keys))                                         # one row per request
    assert all("token" not in json.dumps(r["params"]).lower() and "token" not in r["req_key"].lower() for r in rows)
    eps = {(r["endpoint"], r["basis"]) for r in rows}
    for ep in ("financials:pl:annual", "financials:bs:quarterly", "financials:cf:quarterly", "segment-revenue", "notes:annual", "ratios:pr",
               "financial-metrics:cu", "financial-metrics:av", "basic-financials", "annual-price-ratios", "daily-price-ratios"):
        assert (ep, "c") in eps and (ep, "s") in eps, ep
    for ep in ("shareholdings:pattern", "shareholdings:summary", "shareholdings:distribution", "shareholdings:declaration", "shareholdings:ownership-current",
               "dividend", "corporate-actions", "company-profile", "peers:sector", "peers:industry", "quote", "daily-quotes"):
        assert (ep, None) in eps, ep
    assert rows[0]["path"].endswith("/M%26M")                                  # the symbol is encoded in the path as the client does
    tiers = {r["endpoint"]: r["tier"] for r in rows}
    assert tiers["shareholdings:pattern"] == 1 and tiers["financials:pl:annual"] == 2 and tiers["ratios:pr"] == 3
    assert "corp-announcements" not in tiers                                  # copied market-wide week by week (FinEdge's window rules)
    assert tiers["company-profile"] == 4 and tiers["daily-quotes"] == 5 and tiers["daily-price-ratios"] == 5
    dq = next(r for r in rows if r["endpoint"] == "daily-quotes")
    assert dq["params"] == {"from": "1990", "to": "2026"}                      # refused by FinEdge ("invalid from year"): asked again from 2018
    ca = next(r for r in rows if r["endpoint"] == "corporate-actions")
    assert ca["params"]["from_date"] == "1990-01-01" and ca["params"]["to_date"] == "2027-12-31"
    assert fc.req_key("/x", {"b": 2, "a": 1, "token": "zzz"}) == "/x?a=1&b=2"


def test_market_rows_and_derived_requests():
    eps = {r["endpoint"] for r in fc.market_rows(TODAY)}
    assert {"stock-symbols", "index:daily-feed", "results-calendar", "ipo-calendar", "investor-call-transcripts", "commodity-list:monthly_index",
            "commodity-list:core_infra"} <= eps
    feed = fc._row(0, 0, "index:daily-feed", "/index/market-price/daily-feed")
    out = fc.derived_rows(feed, [{"index_symbol": "NIF50"}, {"index_symbol": "nifbank"}], TODAY)
    assert {(r["endpoint"], r["params"]["index_symbol"]) for r in out} == {(e, c) for e in ("index:valuation-historical", "index:price-historical") for c in ("NIF50", "NIFBANK")}
    com = fc._row(0, 0, "commodity-list:core_infra", "/commodity-list", {"category": "core_infra"})
    out = fc.derived_rows(com, [{"code": "123", "name": "Coal"}, {"code": "x;drop", "name": "bad"}], TODAY)
    assert sorted(r["path"] for r in out) == ["/commodity-pct-change/123", "/commodity-price/123"]


def _yearly(symbol="TCS"):
    params, meta = fc._year_chain("date", "from_date", "to_date", 1, TODAY.year)
    return fc._row(4, 1, "yearly-test", "/yearly-test", {"symbol": symbol, **params}, symbol, volatile=True, meta=meta)


def test_windows_walk_back_split_and_fall_back():
    ann = _yearly()
    assert (ann["params"]["from_date"], ann["params"]["to_date"]) == ("2026-01-01", "2026-12-31")
    nxt = fc.next_window(ann)
    assert (nxt["params"]["from_date"], nxt["params"]["to_date"]) == ("2025-01-01", "2025-12-31") and nxt["meta"]["chain"]
    old = fc.next_window({**ann, "params": {**ann["params"], "from_date": "1990-01-01", "to_date": "1990-12-31"}})
    assert old is None                                                         # never before 1990
    halves = fc.split_window(nxt)
    assert [(h["params"]["from_date"], h["params"]["to_date"]) for h in halves] == [("2025-01-01", "2025-07-02"), ("2025-07-03", "2025-12-31")]
    assert all(h["parent"] == nxt["req_key"] and not h["meta"].get("chain") for h in halves)
    dq = next(r for r in fc.company_rows("TCS", 1, TODAY) if r["endpoint"] == "daily-quotes")
    chain = fc.fallback_chain(dq)
    assert chain["params"]["from"] == "2022" and chain["params"]["to"] == "2026" and chain["meta"]["chain"] and chain["meta"]["step"] == 5
    assert fc.next_window(chain)["params"] == {"from": "2017", "to": "2021"}   # daily-quotes is served from 2013 (13 Dec 2026)
    assert fc.next_window({**chain, "params": {"from": "2017", "to": "2021"}})["params"] == {"from": "2013", "to": "2016"}   # never before it
    ratios = {**chain, "endpoint": "daily-price-ratios"}
    assert fc.next_window(ratios)["params"] == {"from": "2018", "to": "2021"}  # daily-price-ratios from 2018
    assert fc.split_window({**dq, "params": {"from": "2026", "to": "2026"}}) is None   # one year cannot be split further


def test_summarise_reads_every_shape_in_the_fixtures():
    from finlit.finedge import _load_fixture
    rows, first, last = fc.summarise(_load_fixture("financials_reliance_period_annual_statement_code_pl.json"))
    assert rows and first and last and first <= last
    rows, first, last = fc.summarise(_load_fixture("shareholdings_pattern_reliance_period_quarterly.json"))
    assert rows and first and last
    rows, first, last = fc.summarise(_load_fixture("daily_quotes_reliance.json"))
    assert rows > 100 and first < last
    assert fc.summarise([]) == (0, None, None)
    assert fc._period(20250331) == "2025-03-31" and fc._period("Mar 2026") == "2026-03" and fc._period("05-Jun-2026") == "2026-06-05" and fc._period("TTM") is None
    assert fc.error_in({"status": "Failed", "message": "Invalid date range"}).startswith("status Failed")
    assert fc.error_in({"message": "Too many records"}) == "Too many records" and fc.error_in({"status": "Success", "financials": []}) is None


def test_a_url_encoded_key_is_hidden_too():
    assert fc.redact("echo: k%2Fy%2Bz and k/y+z", key="k/y+z") == "echo: *** and ***"
    fc._KEY["value"] = "SECRETKEY123"
    try:                                                  # hidden before the text is cut, so a cut inside the key leaves none of it
        assert "SECRET" not in fc._said(None, b"x" * 150 + b"SECRETKEY123", 155)
    finally:
        fc._KEY["value"] = ""


def test_redaction_of_text_logs_and_bodies(caplog):
    fc.install_redaction(KEY)
    assert fc.redact(f"GET /x?a=1&token={KEY}") == "GET /x?a=1&token=***"
    assert KEY not in fc.clean_body(f'{{"url": "https://api/x?token={KEY}"}}'.encode()).decode()
    with caplog.at_level(logging.WARNING):
        logging.getLogger("finlit.test").warning("echoed %s", f"https://api?token={KEY}")
    assert KEY not in caplog.text


def test_the_job_is_registered_in_the_audit_lane_resumable_with_a_probe():
    x = by_name({})["finedge-export"]
    assert x.priority < by_name({})["finedge-capture"].priority             # a finished tier is exported before the always-busy capture takes the lane
    assert x.cls == "audit" and x.resumable and x.probe == "finedge-export" and "--if-due" in x.args and "finedge-export" in probes.build(SimpleNamespace())
    j = by_name({})["finedge-capture"]
    assert j.cls == "audit" and j.resumable and limit_policy(j) == "resume" and j.probe == "finedge-capture" and j.priority > 63
    assert j.args == ("capture-finedge", "--max-minutes", "25", "--night-max-minutes", "50") and j.max_runtime_min == 55 and j.stall_min == 25
    assert "finedge-capture" in probes.build(SimpleNamespace())
    from pathlib import Path
    doc = (Path(__file__).parents[2] / "docs" / "JOBS.md").read_text(encoding="utf-8")
    assert "**finedge-capture** (`capture-finedge --max-minutes 25 --night-max-minutes 50`" in doc
    backup = (Path(__file__).parents[2] / "deploy" / "aws" / "backup.sh").read_text(encoding="utf-8")
    assert "--exclude-table-data=finedge_raw" in backup


def _client(handler, **kw):
    st = make_settings(finedge_api_key=KEY, finedge_mode="live")
    return FinEdgeClient(st, transport=httpx.MockTransport(handler), **kw)


def _symbols_and_fixtures(extra=None):
    """Two companies; everything else from the recorded fixtures, with optional overrides by path."""
    fixtures = fixture_transport()
    seen_tokens = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_tokens.append(request.url.params.get("token"))
        path = request.url.path.replace("/api/v1", "")
        if extra:
            r = extra(request, path)
            if r is not None:
                return r
        if path == "/stock-symbols":
            return httpx.Response(200, json=[{"symbol": "RELIANCE", "consolidated_ind": True}, {"symbol": "TCS", "consolidated_ind": False}])
        return fixtures.handle_request(request)
    return handler, seen_tokens


async def _run(store, handler, minutes=0.25, **kw):  # noqa: F811
    async with _client(handler) as client:
        return await fc.run(store, client, max_minutes=minutes, today=TODAY, interval=0, disk=lambda: 40.0, **kw)


async def _until_empty(store, handler, runs=6):  # noqa: F811
    for _ in range(runs):                                                      # fixtures answer instantly
        res = await _run(store, handler, minutes=2.0)
        if res["stop"] == "queue empty":
            return res
    raise AssertionError(res["stop"])


async def _reset(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("TRUNCATE finedge_plan, finedge_raw")
        await conn.execute("DELETE FROM flows_meta WHERE key LIKE 'finedge-capture:%'")
        await conn.execute("DELETE FROM job_runs WHERE job = ANY($1::text[])", list(fc.YIELD_TO_JOBS))
        await conn.execute("DELETE FROM data_source_log")          # Part 13 switches left by another test file (one database per CI shard)
        await conn.execute("DELETE FROM data_source_mode")


@pytest.mark.integration
async def test_a_run_stores_answers_splits_refusals_requeues_throttles_and_never_keeps_the_key(store, tmp_path, caplog):  # noqa: F811
    await _reset(store)
    throttled = {"n": 0}

    def extra(request, path):
        p = request.url.params
        if path == "/corporate-actions/all" and p.get("from_date") == "1990-01-01":
            return httpx.Response(400, json={"message": f"range too large for {request.url}"})      # refused (and echoes the key): split
        if path == "/dividend/TCS" and throttled["n"] == 0:
            throttled["n"] += 1
            return httpx.Response(429, json={"message": "slow down"})
        if path == "/company-profile/TCS":
            return httpx.Response(500, text="boom")
        return None
    handler, tokens = _symbols_and_fixtures(extra)
    with caplog.at_level(logging.INFO):
        res = await _run(store, handler, minutes=1.0)
    assert set(tokens) == {KEY}                                                 # the key goes to FinEdge in every request...
    async with store.pool.acquire() as conn:
        dump = json.dumps([dict(r) for r in await conn.fetch("SELECT * FROM finedge_plan")], default=str)
        raws = await conn.fetch("SELECT req_key, http_status, sha256, body_gz, rows, first_period, last_period, params FROM finedge_raw")
        meta = json.dumps([dict(r) for r in await conn.fetch("SELECT body FROM flows_meta WHERE key LIKE 'finedge-capture:%'")], default=str)
        states = dict(await conn.fetch("SELECT state, count(*) FROM finedge_plan GROUP BY 1"))
        split = await conn.fetch("SELECT req_key, state, reason FROM finedge_plan WHERE endpoint = 'corporate-actions' AND symbol = 'RELIANCE' ORDER BY req_key")
        tcs_div = await conn.fetchrow("SELECT state, next_try_at > now() + interval '10 minutes' AS later, attempts FROM finedge_plan WHERE path = '/dividend/TCS'")
        prof = await conn.fetchrow("SELECT state, attempts, reason FROM finedge_plan WHERE path = '/company-profile/TCS'")
    # ...and nowhere else: not in the plan, a stored answer, a summary or a log line
    assert KEY not in dump and KEY not in meta and KEY not in caplog.text
    assert all(KEY.encode() not in gzip.decompress(r["body_gz"]) for r in raws)
    assert states.get("ok", 0) > 20 and states.get("split", 0) >= 1
    assert any(s["state"] == "split" and "narrower windows" in s["reason"] for s in split) and len(split) >= 3
    assert tcs_div["state"] == "pending" and tcs_div["later"] and tcs_div["attempts"] == 0        # throttled: back in 15 minutes, not counted
    assert prof["state"] == "pending" and prof["attempts"] == 1 and "HTTP 500" in prof["reason"]    # a 5xx: asked again later
    ok = [r for r in raws if r["http_status"] == 200 and r["rows"]]
    assert ok and all(len(r["sha256"]) == 64 for r in ok) and any(r["first_period"] for r in ok)
    assert res["run"]["throttled"] == 1 and res["report"]["totals"]["planned"] >= states.get("ok", 0)
    assert "finedge capture:" in fc.one_line(res)


@pytest.mark.integration
async def test_a_refused_key_stops_at_once_and_marks_nothing_failed(store):  # noqa: F811
    await _reset(store)
    calls = {"n": 0}

    def extra(request, path):
        calls["n"] += 1
        return httpx.Response(200, json=[{"symbol": "TCS"}]) if path == "/stock-symbols" else httpx.Response(401, json={"message": "invalid token"})
    handler, _ = _symbols_and_fixtures(extra)
    res = await _run(store, handler)
    async with store.pool.acquire() as conn:
        failed = await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE state = 'failed'")
    # the company list, then at most MAX_INFLIGHT requests already started when the first refusal came back; nothing new after it
    assert res["run"]["key_refused"] == 401 and "refused the key" in res["stop"] and failed == 0 and 2 <= calls["n"] <= 1 + fc.MAX_INFLIGHT
    assert await fc.has_work(store) is False                                  # quiet for 6 hours, then one more try (not one every few minutes)


@pytest.mark.integration
@pytest.mark.parametrize("status", [401, 402, 403, 410])
async def test_after_finedge_s_plan_ended_a_run_ends_in_seconds_as_a_completed_run_and_changes_nothing(store, status):  # noqa: F811
    """Task #899: FinEdge's plan ended on 20 Dec 2026. The market-wide company list answers a plan-ended refusal: the run stops at once, marks
    nothing failed, keeps finedge_raw and the last report as they are, and the job records a completed run that says so. The next run asks
    that one list first and ends there, before any planning or the 1 GB report."""
    await _reset(store)
    handler, _ = _symbols_and_fixtures()
    await _run(store, handler)                                                # a capture held from before the end
    async with store.pool.acquire() as conn:
        raw_before = await conn.fetchval("SELECT count(*) FROM finedge_raw")
        report_before = ((await get_meta(conn, fc.META_LAST)) or {}).get("report")
        await conn.execute("UPDATE flows_meta SET body = jsonb_set(body, '{at}', to_jsonb('2026-01-01T00:00:00+00:00'::text)) "
                           "WHERE key = $1", fc.META_PLAN)                     # the weekly list refresh is due: the run asks it first
    asked = []

    def ended(request, path):
        asked.append(path)
        return httpx.Response(status, json={"message": "subscription ended"})
    res = await _run(store, _symbols_and_fixtures(ended)[0])
    async with store.pool.acquire() as conn:
        failed = await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE state = 'failed'")
        raw_after = await conn.fetchval("SELECT count(*) FROM finedge_raw")
    assert res["run"]["key_refused"] == status and fc.PLAN_ENDED_NOTE in res["stop"] and "refused the key" in res["stop"]
    assert asked == ["/stock-symbols"] and failed == 0 and raw_after == raw_before > 0
    assert res["report"]["notRefreshed"] == fc.PLAN_ENDED_NOTE and {k: v for k, v in res["report"].items() if k != "notRefreshed"} == report_before
    assert fc.plan_ended(res) == f"finedge capture: {res['stop']}"
    assert await fc.has_work(store) is False                                  # quiet for KEY_QUIET, then one more try
    asked.clear()
    again = await _run(store, _symbols_and_fixtures(ended)[0])               # that one try: one request, nothing else
    assert again["status"] == "plan-ended" and asked == ["/stock-symbols"] and again["run"]["calls"] == 1
    assert fc.plan_ended(again) and fc.PLAN_ENDED_NOTE in again["stop"]


def test_only_a_refused_run_counts_as_the_plan_ended():
    assert fc.plan_ended({"status": "ok", "run": {"calls": 3}, "stop": "queue empty"}) is None
    assert fc.plan_ended({"status": "plan-ended", "run": {}, "stop": "x"}) == "finedge capture: x"
    assert fc.PLAN_ENDED_NOTE in fc.plan_ended({"run": {"key_refused": 401}})


@pytest.mark.integration
async def test_disk_full_stops_new_requests(store):  # noqa: F811
    await _reset(store)
    handler, _ = _symbols_and_fixtures()
    async with _client(handler) as client:
        res = await fc.run(store, client, max_minutes=0.2, today=TODAY, interval=0, disk=lambda: 86.0)
    assert res["stop"].startswith("disk 86.0% full") and res["run"]["calls"] == 1   # only the company list for the plan


@pytest.mark.integration
async def test_the_weekly_recheck_matches_and_the_export_resumes_with_matching_counts(store, tmp_path):  # noqa: F811
    await _reset(store)

    def extra(request, path):
        return httpx.Response(200, json=[{"symbol": "RELIANCE"}]) if path == "/stock-symbols" else None
    handler, _ = _symbols_and_fixtures(extra)
    res = await _until_empty(store, handler)
    assert res["report"]["totals"]["pending"] == 0
    # the weekly re-check starts once answers exist: ~1% fetched again and compared; the requests keep their state
    assert await fc.has_work(store) is True
    res = await _run(store, handler, minutes=1.0)
    async with store.pool.acquire() as conn:
        rc = json.loads(await conn.fetchval("SELECT body FROM flows_meta WHERE key = 'finedge-capture:recheck'"))
        still = await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE recheck OR state = 'pending'")
    assert rc["picked"] >= 1 and rc["same"] == rc["picked"] and rc["changed"] == 0 and rc["unanswered"] == 0 and still == 0
    assert await fc.has_work(store) is False                                  # quiet until next week
    # the export: its own job, tier by tier, each with its own manifest; a stop mid-way carries on next run
    assert await fc.export_due(store) is True
    clock = iter([0, 0, 1e9] + [1e9] * 100)
    roomy = lambda: {"total": 10**12, "used": 10**11, "free": 9 * 10**11}   # noqa: E731  (the test machine's own disk may be fuller)
    first = await fc.export(store, str(tmp_path), max_minutes=1, clock=lambda: next(clock), disk_bytes=roomy)
    assert first["status"] == "continues" and list(tmp_path.glob("finedge_tier*_p001_*.ndjson.gz"))   # stopped mid-way, part kept
    (tmp_path / "junk.part").write_text("half")
    done = await fc.export(store, str(tmp_path), max_minutes=40, disk_bytes=roomy)
    assert done["status"] == "done" and all(w["countsMatch"] for w in done["written"]) and not list(tmp_path.glob("*.part"))
    manifests = {json.loads(m.read_text())["tier"]: json.loads(m.read_text()) for m in tmp_path.glob("manifest_tier*_*.json")}
    assert set(manifests) >= {2} and all(m["countsMatch"] and m["finished"] and m["lines"] == m["expected"] > 0 for m in manifests.values())
    two = manifests[2]
    assert two["sourceHosts"] == {"data.finedgeapi.com": two["lines"]} and two["finedge_mode_left_at"] == "" and two["fetchedFrom"] <= two["fetchedTo"]
    from datetime import datetime as _when
    for m in manifests.values():                                              # Part 13: every record says where and when it was fetched
        for f in m["files"]:
            assert f["sha256"] == fc._sha_file(tmp_path / f["file"])
            for line in gzip.open(tmp_path / f["file"], "rt"):
                rec = json.loads(line)
                assert rec["source_host"] == "data.finedgeapi.com" and _when.fromisoformat(rec["fetched_at"]).tzinfo is not None
    first_line = json.loads(gzip.open(tmp_path / two["files"][0]["file"], "rt").readline())
    assert first_line["source"] == "finedge" and "token" not in json.dumps(first_line["params"])
    import hashlib
    assert hashlib.sha256(first_line["body_text"].encode("utf-8")).hexdigest() == first_line["sha256"]   # the export holds the answer exactly
    assert await fc.export_due(store) is False                                # every tier exported: nothing due until newer answers


@pytest.mark.integration
async def test_chains_stop_after_two_empty_years_and_snapshots_refresh_weekly(store):  # noqa: F811
    await _reset(store)
    ann = _yearly()
    stats = {k: 0 for k in ("ok", "empty", "failed", "split", "derived", "recheck_same", "recheck_changed", "recheck_unanswered")}
    async with store.pool.acquire() as conn:
        await fc.insert_rows(conn, [ann])
        row, n = ann, 0
        while row is not None and n < 10:                                     # every year answers with no rows
            claimed = await fc._claim(conn)
            await fc.handle(conn, claimed, 200, b"[]", TODAY, stats)
            row, n = claimed, n + 1
            if not await conn.fetchval("SELECT EXISTS (SELECT 1 FROM finedge_plan WHERE state = 'pending')"):
                break
        years = sorted(r["params"] for r in await conn.fetch("SELECT params->>'from_date' AS params FROM finedge_plan"))
        assert years == ["2025-01-01", "2026-01-01"]                          # two empty years, then the walk back stops
        # a killed run: a request claimed MAX_ATTEMPTS times without an answer is failed with its reason
        await conn.execute("UPDATE finedge_plan SET state = 'pending', attempts = $1, next_try_at = now() - interval '1 minute' WHERE params->>'from_date' = '2026-01-01'",
                           fc.MAX_ATTEMPTS)
        assert await fc.give_up_killed(conn) == 1 and await fc._claim(conn) is None
        assert "stopped during this request" in await conn.fetchval("SELECT reason FROM finedge_plan WHERE params->>'from_date' = '2026-01-01'")
        # a request answered "busy" again and again: back in 15 minutes each time, failed with the reason after MAX_THROTTLES
        busy = fc._row(3, 1, "dividend", "/dividend/X", {}, "X")
        await fc.insert_rows(conn, [busy])
        claimed = {**dict(await conn.fetchrow("SELECT * FROM finedge_plan WHERE req_key = $1", busy["req_key"])), "meta": {}}
        await fc._throttled(conn, claimed, 503, stats)
        r = await conn.fetchrow("SELECT state, (meta->>'throttles')::int AS t, next_try_at > now() + interval '14 minutes' AS later FROM finedge_plan WHERE req_key = $1", busy["req_key"])
        assert (r["state"], r["t"], r["later"]) == ("pending", 1, True)
        await fc._throttled(conn, {**claimed, "meta": {"throttles": fc.MAX_THROTTLES - 1}}, 503, stats)
        assert await conn.fetchval("SELECT reason FROM finedge_plan WHERE req_key = $1", busy["req_key"]) == f"HTTP 503 (busy) {fc.MAX_THROTTLES} times in a row"
        await conn.execute("DELETE FROM finedge_plan WHERE req_key = $1", busy["req_key"])
        # the weekly refresh asks again only what can change: the window reaching its fetch day, not the older year
        await conn.execute("UPDATE finedge_plan SET state = 'empty', done_at = '2026-11-29'")
        assert await fc.refresh_volatile(conn) == 1
        assert await conn.fetchval("SELECT params->>'from_date' FROM finedge_plan WHERE state = 'pending'") == "2026-01-01"


@pytest.mark.integration
async def test_status_endpoints(store):  # noqa: F811
    from finlit import finedge_capture_api
    from fastapi import FastAPI
    app = FastAPI()
    app.state.store, app.state.settings = store, make_settings()
    app.include_router(finedge_capture_api.router)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        pub = (await c.get("/api/jobs/finedge-capture")).json()
        assert "totals" in pub and "storedBytes" in pub and "byEndpoint" not in json.dumps(pub) and "stop" not in pub
        assert set(pub["lastRun"]) == {"seconds", "calls", "throttled", "pauses", "throttledRun", "failed", "split", "yielded", "skipped", "fromYear", "notFinEdgeHost"}   # each run's throttles, public
        assert {"etaHours", "etaPlannedHours", "observedPerHour", "failedReasons", "lastAnswerAt", "progress"} <= set(pub)   # progress: #899
        assert (await c.get("/api/admin/finedge-capture")).status_code in (401, 403)   # administrators only


# ------------------------------------------------------------------------------------------------ pace (owner's decision, 29 Nov 2026)
from datetime import datetime as _dt                                         # noqa: E402
IST_ = fc.IST


def _ist(y, mo, d, h, mi):
    return _dt(y, mo, d, h, mi, tzinfo=IST_)


def test_pace_by_time_of_day():
    mon = (2026, 11, 30)                                                      # a Monday
    assert fc.pace(_ist(*mon, 8, 59)) == 0.5                                  # before the market window: 2 a second
    assert fc.pace(_ist(*mon, 9, 0)) == 2.0                                   # 09:00-16:00 IST: 1 every 2 seconds
    assert fc.pace(_ist(*mon, 15, 59)) == 2.0
    assert fc.pace(_ist(*mon, 16, 0)) == 0.5
    assert fc.pace(_ist(2026, 11, 28, 11, 0)) == 0.5                          # Saturday, market time: still 2 a second
    assert fc.pace(_ist(2026, 11, 29, 11, 0)) == 0.5                          # Sunday
    # a weekday holiday NOT in finedge_capture.exchange_holidays() is paced as a market day: slower, never faster (Fri 29 Oct 2027, Diwali Laxmi
    # Pujan, left a session for its Muhurat trading). 27 Dec 2026 (for #899): the example moved from Tue 26 Jan 2027, now in the list, with the
    # coordinator's written OK; the assertion is the same.
    assert fc.date(2027, 10, 29) not in fc.exchange_holidays() and fc.date(2027, 10, 29).weekday() == 4
    assert fc.pace(_ist(2027, 10, 29, 11, 0)) == 2.0 and fc.pace(_ist(2027, 10, 29, 20, 0)) == 0.5
    # 24 Dec 2026 (#899, the coordinator): a listed holiday runs at the night pace (Christmas, 25 Dec 2026, a Friday: EXCHANGE_HOLIDAYS)
    assert fc.pace(_ist(2026, 12, 25, 11, 0)) == 0.5 and fc.pace(_ist(2026, 12, 25, 20, 0)) == 0.5
    # after a throttle in the run: at most 1 a second; market hours stay at 2 seconds
    assert fc.pace(_ist(*mon, 20, 0), throttled=True) == 1.0 and fc.pace(_ist(*mon, 10, 0), throttled=True) == 2.0


def test_off_market_runs_get_50_minutes_ending_by_9_and_market_runs_25():
    mon = (2026, 11, 30)
    assert fc.run_minutes(_ist(*mon, 0, 0)) == 50 and fc.run_minutes(_ist(*mon, 6, 59)) == 50
    assert fc.run_minutes(_ist(*mon, 7, 0)) == 50 and fc.run_minutes(_ist(*mon, 8, 30)) == 29 and fc.run_minutes(_ist(*mon, 8, 59)) == 1   # ends by 09:00
    assert fc.run_minutes(_ist(*mon, 9, 0)) == 25 and fc.run_minutes(_ist(*mon, 15, 59)) == 25                                         # market hours
    assert fc.run_minutes(_ist(*mon, 16, 0)) == 50 and fc.run_minutes(_ist(2026, 11, 29, 23, 59)) == 50                                # evening, Sunday
    assert fc.run_minutes(_ist(2026, 11, 28, 11, 0)) == 50                                                                              # Saturday, market time
    assert fc.run_minutes(_ist(*mon, 3, 0), day=25, night=40) == 40
    from finlit.worker import build_parser
    a = build_parser().parse_args(["capture-finedge", "--max-minutes", "25", "--night-max-minutes", "50"])
    assert (a.max_minutes, a.night_max_minutes) == (25, 50)


def test_the_time_left_follows_the_new_pace():
    # 35 market hours at 0.5 a second working 25 of 30 minutes; the other 133 hours at 2 a second working 50 of 55 (owner, 1 Dec 2026)
    per_week = 3600 * (35 * (25 / 30) / 2.0 + 133 * (50 / 55) / 0.5)
    assert abs(fc.calls_per_hour() - per_week / 168) < 1e-6 and 5400 < fc.calls_per_hour() < 5600


async def _paced_run(store, first_status, n_first=1, minutes=0.1, vt=None):  # noqa: F811
    """A run off market hours (Sunday 20:00 IST) whose first `n_first` answers are `first_status`; returns the request start times and the summary.
    With `vt` (a VirtualTime the test installed), on simulated time: the same paces and gaps, measured on the run's own clock, not waited out."""
    await _reset(store)
    starts, seen = [], {"n": 0}
    clock = vt.time if vt is not None else __import__("time").monotonic

    def extra(request, path):
        if path == "/stock-symbols":
            return httpx.Response(200, json=[{"symbol": "RELIANCE"}])
        starts.append(clock())
        seen["n"] += 1
        return httpx.Response(first_status, json={"message": "slow down"}) if seen["n"] <= n_first else None
    handler, _ = _symbols_and_fixtures(extra)
    async with _client(handler, clock=clock) as client:
        res = await fc.run(store, client, max_minutes=minutes, today=TODAY, disk=lambda: 40.0, now_ist=lambda: _ist(2026, 11, 29, 20, 0), clock=clock)
    return starts, res


_QUERY = ("fetch", "fetchrow", "fetchval", "execute", "executemany", "copy_records_to_table", "copy_to_table", "copy_from_table", "copy_from_query")


def _counted(vt, call):
    async def counted(*a, **k):
        vt.busy += 1
        try:
            return await call(*a, **k)
        finally:
            vt.busy -= 1
    return counted


class _CountedTransaction:
    def __init__(self, tx, vt):
        self._tx, self._vt = tx, vt

    async def __aenter__(self):
        return await _counted(self._vt, self._tx.__aenter__)()

    async def __aexit__(self, *exc):
        return await _counted(self._vt, self._tx.__aexit__)(*exc)


class _CountedConn:
    """A connection whose queries (and a transaction's BEGIN and COMMIT) count as database work in progress while they are awaited: a connection
    merely held (the run's advisory lock is held for the whole run) is not work."""

    def __init__(self, conn, vt):
        self._conn, self._vt = conn, vt

    def __getattr__(self, name):
        real = getattr(self._conn, name)
        return _counted(self._vt, real) if name in _QUERY else real

    def transaction(self, *a, **k):
        return _CountedTransaction(self._conn.transaction(*a, **k), self._vt)


class _CountedPool:
    """store.pool, counting the database work in progress for VirtualTime: getting and giving back a connection, and each query while awaited."""

    def __init__(self, pool, vt):
        self._pool, self._vt = pool, vt

    def __getattr__(self, name):
        real = getattr(self._pool, name)
        return _counted(self._vt, real) if name in _QUERY else real

    def acquire(self, *a, **k):
        vt, ctx = self._vt, self._pool.acquire(*a, **k)

        class Counted:
            async def __aenter__(self):
                return _CountedConn(await _counted(vt, ctx.__aenter__)(), vt)

            async def __aexit__(self, *exc):
                return await _counted(vt, ctx.__aexit__)(*exc)
        return Counted()


class _CountedRedis:
    """store.redis (the run's progress mark, PROGRESS_KEY), each awaited call counting as work in progress for VirtualTime."""

    def __init__(self, redis, vt):
        self._redis, self._vt = redis, vt

    def __getattr__(self, name):
        real = getattr(self._redis, name)
        if not callable(real):
            return real

        def call(*a, **k):
            got = real(*a, **k)
            if not inspect.isawaitable(got):
                return got

            async def counted():
                self._vt.busy += 1
                try:
                    return await got
                finally:
                    self._vt.busy -= 1
            return counted()
        return call


class VirtualTime:
    """The test's event loop on simulated time (CI speed, 22 Dec 2026): loop.time() is a clock that moves only when nothing is ready to run and no
    database, Redis or thread work is in progress; then the loop jumps straight to its next timer instead of sleeping until it. Every sleep, pace,
    asyncio.wait timeout and run deadline of the capture (given `clock=vt.time`) happens in the same order and at the same simulated times as on
    the server, without the test sitting through them, and a slow or busy runner cannot stretch a measured gap (the work between two timers takes
    no simulated time; while database work is in progress the loop waits for it in real time). The capture's code is unchanged: the tests only
    hand it this clock (fc.run's and FinEdgeClient's `clock`; their sleeps are asyncio.sleep)."""

    def __init__(self):
        self.offset, self.busy = 0.0, 0

    def install(self, store):
        loop = asyncio.get_running_loop()
        real_time, sel, real_executor = loop.time, loop._selector, loop.run_in_executor
        real_select, real_pool, real_redis = sel.select, store.pool, store.redis

        base = real_time()

        def vtime():                                            # simulated time moves only by the jumps below: a busy runner cannot stretch it
            return base + self.offset

        def select(timeout=None):
            if self.busy or timeout is None or timeout <= 0:
                return real_select(timeout)                     # database or thread work in progress, or nothing scheduled: wait in real time
            ready = real_select(0)
            if ready:
                return ready
            self.offset += timeout                              # idle until the next timer: jump to it
            return []

        def run_in_executor(executor, func, *args):             # work in a thread (asyncio.to_thread) counts as work in progress too
            fut = real_executor(executor, func, *args)
            self.busy += 1
            fut.add_done_callback(lambda _f: setattr(self, "busy", self.busy - 1))
            return fut
        loop.time, sel.select, loop.run_in_executor = vtime, select, run_in_executor
        store.pool, store.redis = _CountedPool(real_pool, self), _CountedRedis(real_redis, self)

        def uninstall():                                        # before the store closes: its pool's close timeout runs on real time again
            del loop.time, loop.run_in_executor
            sel.select = real_select
            store.pool, store.redis = real_pool, real_redis
        self.time, self.uninstall = vtime, uninstall
        return self


@pytest.fixture
async def vt(store):  # noqa: F811
    v = VirtualTime().install(store)
    yield v
    v.uninstall()


def _gaps(starts):
    return [b - a for a, b in zip(starts, starts[1:])]


@pytest.mark.integration
@pytest.mark.parametrize("status", [429, 503])
async def test_a_single_throttle_drops_the_run_to_one_call_a_second(store, status, vt):  # noqa: F811
    starts, res = await _paced_run(store, status, vt=vt)
    assert res["run"]["throttled"] == 1 and res["run"]["throttledRun"] is True
    after = _gaps(starts)
    assert after and min(after) >= 0.95                                      # 1 a second from the throttle on, the gap right after it included
    starts, res = await _paced_run(store, 200, n_first=0, vt=vt)             # no throttle: 2 a second
    gaps = _gaps(starts)
    assert res["run"]["throttled"] == 0 and gaps and min(gaps) >= 0.45 and sum(gaps) / len(gaps) < 0.8


def test_throttles_in_a_row_back_off_to_eight_seconds_and_one_at_a_time():
    sun = _ist(2026, 11, 29, 20, 0)
    assert [fc.pace(sun, True, n) for n in range(6)] == [1.0, 1.0, 2.0, 4.0, 8.0, 8.0]      # never past 8 s
    assert fc.pace(_ist(2026, 11, 30, 10, 0), True, 1) == 2.0                                 # market hours: never faster than 1 every 2 s
    assert fc.pace(sun) == 0.5 and fc.pace(sun, True) == 1.0                                  # the owner's pace when nothing is recent
    assert fc.overlap(sun, True, 4, 1) == 2 and fc.overlap(sun, True, 4, 2) == 1


@pytest.mark.integration
async def test_throttles_in_a_row_widen_the_gap_each_time(store, vt):  # noqa: F811
    starts, res = await _paced_run(store, 429, n_first=3, minutes=0.25, vt=vt)
    gaps = _gaps(starts)
    assert res["run"]["throttled"] == 3 and len(gaps) >= 3
    assert gaps[0] >= 0.95 and gaps[1] >= 1.95 and gaps[2] >= 3.9                           # 1, 2, then 4 seconds
    assert all(g >= 3.9 for g in gaps[3:])                                                    # it stays slow while the throttles are recent


@pytest.mark.integration
async def test_five_throttles_in_five_minutes_still_pause_ten_minutes(store):  # noqa: F811
    await _reset(store)
    slept, seen = [], {"n": 0}

    async def fake_sleep(s):
        slept.append(s)
        await asyncio.sleep(0)

    def extra(request, path):
        if path == "/stock-symbols":
            return httpx.Response(200, json=[{"symbol": "RELIANCE"}])
        seen["n"] += 1
        return httpx.Response(429, json={"message": "slow down"}) if seen["n"] <= fc.THROTTLE_BURST else None
    handler, _ = _symbols_and_fixtures(extra)
    # The client's own pacing after the five throttles (up to the 2 s cap the capture sets) is recorded too, on its own clock, instead of waited out
    # in real time: about 116 s of real sleeping before (CI speed, 21 Dec 2026). The capture's pause logic and everything asserted are unchanged.
    client_clock, paced = {"t": 1000.0}, []

    async def client_sleep(s):
        paced.append(s)
        client_clock["t"] += s
        await asyncio.sleep(0)
    async with _client(handler, sleep=client_sleep, clock=lambda: client_clock["t"]) as client:
        res = await fc.run(store, client, max_minutes=20.0, today=TODAY, interval=0, disk=lambda: 40.0, sleep=fake_sleep, inflight=1)   # room for the pause
    assert res["run"]["pauses"] == 1 and fc.THROTTLE_PAUSE_S in slept and res["run"]["throttled"] == fc.THROTTLE_BURST
    assert paced and max(paced) <= 2.0 + 1e-9                                 # the client did slow down, never past the capture's 2 s cap
    async with store.pool.acquire() as conn:                                  # the throttled requests wait 15 minutes, uncounted
        later = await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE state = 'pending' AND attempts = 0 AND next_try_at > now() + interval '10 minutes'")   # 15 minutes from when each was throttled
    assert later == fc.THROTTLE_BURST


@pytest.mark.integration
async def test_visitors_still_go_first(store):  # noqa: F811
    await _reset(store)
    asked = {"n": 0}

    async def visitor_waiting():
        asked["n"] += 1
        return False

    handler, _ = _symbols_and_fixtures()
    async with _client(handler) as client:
        client.yield_to = visitor_waiting
        res = await fc.run(store, client, max_minutes=0.05, today=TODAY, interval=0, disk=lambda: 40.0)
    assert res["run"]["calls"] > 1 and asked["n"] >= res["run"]["calls"]     # every request asks whether a visitor is waiting first


def _slow(extra_status=None, delay=1.0, clock=None):
    """FinEdge answering after `delay` seconds (it takes about 1.8 s live), counting how many requests are in flight at once. `clock`: what the
    request start times are read from (the run's own clock; the wall clock when not given)."""
    clock = clock or __import__("time").monotonic
    fixtures = fixture_transport()
    st = {"inflight": 0, "max": 0, "starts": []}

    async def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path.replace("/api/v1", "")
        if path == "/stock-symbols":
            return httpx.Response(200, json=[{"symbol": "RELIANCE"}])
        st["starts"].append(clock())
        st["inflight"] += 1
        st["max"] = max(st["max"], st["inflight"])
        try:
            await asyncio.sleep(delay)
            return fixtures.handle_request(request)
        finally:
            st["inflight"] -= 1
    return handler, st


@pytest.mark.integration
async def test_slow_answers_overlap_up_to_four_while_starts_stay_paced(store, vt):  # noqa: F811
    await _reset(store)
    handler, st = _slow(delay=1.0, clock=vt.time)
    async with _client(handler, clock=vt.time) as client:
        res = await fc.run(store, client, clock=vt.time, max_minutes=0.1, today=TODAY, disk=lambda: 40.0, now_ist=lambda: _ist(2026, 11, 29, 20, 0))
    gaps = _gaps(st["starts"])
    assert 2 <= st["max"] <= fc.MAX_INFLIGHT                                # requests overlap, never more than 4
    assert min(gaps) >= 0.45 and sum(gaps) / len(gaps) < 0.7                 # 2 starts a second although each answer takes 1 s
    assert res["run"]["calls"] >= 8


def test_one_request_at_a_time_in_market_hours_and_two_once_throttled():
    mon = (2026, 11, 30)
    assert fc.overlap(_ist(*mon, 9, 0)) == 1 and fc.overlap(_ist(*mon, 15, 59), True) == 1       # market hours: one at a time
    assert fc.overlap(_ist(*mon, 16, 0)) == fc.MAX_INFLIGHT == 4 and fc.overlap(_ist(*mon, 16, 0), True) == 2
    assert fc.overlap(_ist(2026, 11, 28, 11, 0)) == 4                                             # Saturday


@pytest.mark.integration
async def test_market_hours_keep_one_request_in_flight(store, vt):  # noqa: F811
    await _reset(store)
    handler, st = _slow(delay=1.0, clock=vt.time)
    async with _client(handler, clock=vt.time) as client:
        await fc.run(store, client, clock=vt.time, max_minutes=0.1, today=TODAY, disk=lambda: 40.0, now_ist=lambda: _ist(2026, 11, 30, 11, 0))
    assert st["max"] == 1 and len(st["starts"]) >= 2 and min(_gaps(st["starts"])) >= 1.95   # one at a time, 1 every 2 s at most


@pytest.mark.integration
async def test_after_a_throttle_at_most_two_requests_are_in_flight(store, vt):  # noqa: F811
    await _reset(store)
    fixtures = fixture_transport()
    st = {"n": 0, "inflight": 0, "after": 0, "throttled": False}

    async def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path.replace("/api/v1", "")
        if path == "/stock-symbols":
            return httpx.Response(200, json=[{"symbol": "RELIANCE"}])
        st["n"] += 1
        if st["n"] == 1:                                    # the first request is throttled at once
            st["throttled"] = True
            return httpx.Response(429, json={"message": "Too many requests"})
        st["inflight"] += 1
        st["after"] = max(st["after"], st["inflight"])
        try:
            await asyncio.sleep(3.0)                        # slow answers: with 4 allowed, 3 would overlap
            return fixtures.handle_request(request)
        finally:
            st["inflight"] -= 1
    async with _client(handler, clock=vt.time) as client:
        res = await fc.run(store, client, clock=vt.time, max_minutes=0.15, today=TODAY, disk=lambda: 40.0, now_ist=lambda: _ist(2026, 11, 29, 20, 0))
    assert st["throttled"] and res["run"]["throttledRun"] and st["after"] == 2   # never more than 2 at once for the rest of the run


@pytest.mark.integration
async def test_a_run_crossing_16_00_switches_pace_mid_run(store, vt):  # noqa: F811
    await _reset(store)
    import time as _t
    t0 = vt.time()
    handler, st = _slow(delay=0.05, clock=vt.time)
    async with _client(handler, clock=vt.time) as client:
        res = await fc.run(store, client, clock=vt.time, max_minutes=0.12, today=TODAY, disk=lambda: 40.0,
                           now_ist=lambda: _ist(2026, 11, 30, 15, 59) + __import__("datetime").timedelta(seconds=57 + (vt.time() - t0)))
    gaps = _gaps(st["starts"])
    assert gaps[0] >= 1.95                                                    # 15:59:57 Monday: 1 every 2 seconds
    assert min(gaps[3:]) >= 0.45 and max(gaps[3:]) < 0.8                     # from 16:00: 2 a second, in the same run
    assert res["run"]["calls"] >= 8



# ------------------------------------------------------------------------------------------------ FinEdge's window rules (seen live, 30 Nov 2026)
def test_market_announcements_and_transcripts_are_planned_week_by_week_for_the_last_year():
    rows = fc.market_rows(TODAY)
    oldest = TODAY - timedelta(days=fc.YEAR_DAYS - 1)
    for ep in ("corp-announcements:market", "investor-call-transcripts"):
        weeks = sorted((date.fromisoformat(r["params"]["from_date"]), date.fromisoformat(r["params"]["to_date"])) for r in rows if r["endpoint"] == ep)
        assert len(weeks) == 52 and all((b - a).days == 6 and a.weekday() == 0 for a, b in weeks)     # calendar weeks, Monday to Sunday
        assert weeks[-1][0] <= TODAY <= weeks[-1][1] and oldest <= weeks[0][0] < oldest + timedelta(days=7)   # this week back to FinEdge's last year
        assert all(weeks[i][1] + timedelta(days=1) == weeks[i + 1][0] for i in range(len(weeks) - 1))     # no gap, no overlap
        assert all("symbol" not in r["params"] for r in rows if r["endpoint"] == ep)
    # the windows stay the same from day to day: a new day adds no request, a new week adds one (the reviewer's point: no daily pile-up)
    keys = lambda d: {r["req_key"] for r in fc.market_rows(d) if r["endpoint"] == "corp-announcements:market"}   # noqa: E731
    monday = date(2026, 11, 23)
    assert all(not keys(monday + timedelta(days=i)) - keys(monday) for i in range(7))   # (the oldest week only drops out once past a year)
    assert len(keys(monday + timedelta(days=7)) - keys(monday)) == 1
    assert fc.limit_kind('HTTP 400: "from_date cannot be more than 7 days before to_date"') == "week"
    assert fc.limit_kind('"from_date must be within 1 year"') == "year" and fc.limit_kind("Too many records") is None


STATS = lambda: {k: 0 for k in ("ok", "empty", "failed", "split", "derived", "recheck_same", "recheck_changed", "recheck_unanswered")}   # noqa: E731


@pytest.mark.integration
async def test_a_window_wider_than_a_week_is_asked_again_in_weeks_and_one_older_than_a_year_ends_the_walk(store):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        # this year's window, refused as wider than 7 days: the part inside the last year again as weeks, never split in halves
        row = _yearly()
        await fc.insert_rows(conn, [row])
        claimed = await fc._claim(conn)
        st = STATS()
        assert await fc.handle(conn, claimed, 400, b'{"message": "from_date cannot be more than 7 days before to_date"}', TODAY, st) == "split"
        kids = await conn.fetch("SELECT params FROM finedge_plan WHERE parent = $1", row["req_key"])
        spans = sorted((date.fromisoformat(json.loads(k["params"])["from_date"]), date.fromisoformat(json.loads(k["params"])["to_date"])) for k in kids)
        assert spans and all((b - a).days <= 6 for a, b in spans) and spans[0][0] == date(2026, 1, 1) and spans[-1][1] == date(2026, 12, 31)
        # a week refused as wider than a week again: failed with the reason, never split again
        wk = await fc._claim(conn)
        assert wk["meta"].get("week") and await fc.handle(conn, wk, 400, b'{"message": "from_date cannot be more than 7 days before to_date"}', TODAY, st) == "failed"
        # a window entirely older than a year: empty with the reason, and the walk back stops (no older window planned)
        old = {**row, "params": {**row["params"], "from_date": "2020-01-01", "to_date": "2020-12-31"}}
        old["req_key"] = fc.req_key(old["path"], old["params"])
        await conn.execute("TRUNCATE finedge_plan")
        await fc.insert_rows(conn, [old])
        c2 = await fc._claim(conn)
        assert await fc.handle(conn, c2, 400, b'{"message": "from_date must be within 1 year"}', TODAY, st) == "empty"
        assert await conn.fetchval("SELECT count(*) FROM finedge_plan") == 1
        assert "serves the last year only" in await conn.fetchval("SELECT reason FROM finedge_plan")
        # an old yearly transcripts window refused as wider than a week: covered by the calendar weeks, so closed, not re-asked in overlapping
        # weeks (second review's point 1)
        await conn.execute("TRUNCATE finedge_plan")
        tr = {**row, "endpoint": "investor-call-transcripts", "path": "/investor-call-transcripts", "params": {"from_date": "2026-01-01", "to_date": "2026-12-31"}}
        tr["req_key"] = fc.req_key(tr["path"], tr["params"])
        await fc.insert_rows(conn, [tr])
        c2 = await fc._claim(conn)
        assert await fc.handle(conn, c2, 400, b'{"message": "from_date cannot be more than 7 days before to_date"}', TODAY, st) == "empty"
        assert await conn.fetchval("SELECT count(*) FROM finedge_plan") == 1
        assert await conn.fetchval("SELECT reason FROM finedge_plan") == fc.WEEKLY_COVERED
        # another endpoint's window older than a year refused only as wider than a week is NOT called too old (second review's point 3)
        await conn.execute("TRUNCATE finedge_plan")
        await fc.insert_rows(conn, [old])
        c5 = await fc._claim(conn)
        assert await fc.handle(conn, c5, 400, b'{"message": "from_date cannot be more than 7 days before to_date"}', TODAY, st) != "empty"
        # a window inside the last year refused as "within 1 year" is never called too old: the usual halves (reviewer's point 3)
        await conn.execute("TRUNCATE finedge_plan")
        inside = {**row, "params": {**row["params"], "from_date": "2026-01-01", "to_date": "2026-06-30"}}
        inside["req_key"] = fc.req_key(inside["path"], inside["params"])
        await fc.insert_rows(conn, [inside])
        c4 = await fc._claim(conn)
        assert await fc.handle(conn, c4, 400, b'{"message": "from_date must be within 1 year"}', TODAY, st) == "split"
        assert await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE parent = $1", inside["req_key"]) >= 2
        # a window partly inside the last year: asked again for that part only
        part = {**row, "params": {**row["params"], "from_date": "2025-01-01", "to_date": "2025-12-31"}}
        part["req_key"] = fc.req_key(part["path"], part["params"])
        await fc.insert_rows(conn, [part])
        c3 = await fc._claim(conn)
        assert await fc.handle(conn, c3, 400, b'{"message": "from_date must be within 1 year"}', TODAY, st) == "split"
        kid = json.loads(await conn.fetchval("SELECT params FROM finedge_plan WHERE parent = $1", part["req_key"]))
        assert kid["from_date"] == (TODAY - timedelta(days=fc.YEAR_DAYS - 1)).isoformat() and kid["to_date"] == "2025-12-31"


@pytest.mark.integration
async def test_company_announcements_waiting_are_closed_with_the_reason_and_the_weekly_rows_added(store):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        params, meta = fc._year_chain("date", "from_date", "to_date", 1, TODAY.year)
        old = fc._row(4, 1, "corp-announcements", "/corp-announcements", {"symbol": "TCS", **params}, "TCS", volatile=True, meta=meta)
        held = fc._row(4, 2, "corp-announcements", "/corp-announcements", {"symbol": "INFY", **params}, "INFY", volatile=True, meta=meta)
        await fc.insert_rows(conn, [old, held])
        hc = await conn.fetchrow("SELECT * FROM finedge_plan WHERE req_key = $1", held["req_key"])
        await fc.store_answer(conn, {**dict(hc), "params": held["params"], "meta": meta}, 200, b'{"data": [{"date": "2026-01-02"}]}', "capture")
        await conn.execute("UPDATE finedge_plan SET state = 'ok', done_at = now() - interval '8 days' WHERE req_key = $1", held["req_key"])
        assert await fc.refresh_volatile(conn) == 0                           # the weekly refresh no longer re-opens them (reviewer's point 4)
        await conn.execute("UPDATE finedge_plan SET state = 'pending' WHERE req_key = $1", held["req_key"])   # as an earlier refresh left it live
        assert await fc.apply_plan_changes(conn, TODAY) == 1                  # only the never-answered one is closed ...
        assert await conn.fetchval("SELECT state || ': ' || reason FROM finedge_plan WHERE req_key = $1", old["req_key"]) == "empty: " + fc.ANNOUNCEMENTS_RETIRED
        assert await conn.fetchval("SELECT state FROM finedge_plan WHERE req_key = $1", held["req_key"]) == "ok"   # ... the held answer stays ok
        assert await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE endpoint = 'corp-announcements:market'") == 52
        assert await fc.apply_plan_changes(conn, TODAY) == 0                  # once only
        # requests that failed on the two rules before they were known are asked again once, so the new rules decide (then never again)
        await conn.execute("UPDATE finedge_plan SET state = 'failed', reason = 'HTTP 400: from_date must be within 1 year; asked again in narrower windows' "
                           "WHERE endpoint = 'corp-announcements:market'")
        await fc.apply_plan_changes(conn, TODAY)
        assert await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE endpoint = 'corp-announcements:market' AND state = 'pending'") == 52
        await conn.execute("UPDATE finedge_plan SET state = 'failed' WHERE endpoint = 'corp-announcements:market'")
        await fc.apply_plan_changes(conn, TODAY)
        assert await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE endpoint = 'corp-announcements:market' AND state = 'pending'") == 0


@pytest.mark.integration
async def test_the_time_left_uses_the_pace_the_runs_really_had(store):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        await fc.insert_rows(conn, fc.company_rows("TCS", 1, TODAY))
        pending = await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE state = 'pending'")
        rep = await fc.report(conn)
        assert rep["observedPerHour"] is None and rep["etaHours"] == rep["etaPlannedHours"]             # no run measured yet: the planned pace
        await fc.record_rate(conn, 600, 1500, _ist(2026, 11, 30, 3, 25), _ist(2026, 11, 30, 3, 0))      # night: 600 of the 3000 the pace allows
        rep = await fc.report(conn)
        assert rep["observedPerHour"] == round(0.2 * fc.calls_per_hour()) and abs(rep["etaHours"] - round(pending / (0.2 * fc.calls_per_hour()), 1)) < 0.2
        # a market-hours run at the same share of its (slower) pace gives the same estimate: the time of day no longer swings it (reviewer's point 6)
        await fc.record_rate(conn, 150, 1500, _ist(2026, 11, 30, 10, 25), _ist(2026, 11, 30, 10, 0))   # 150 of 750
        assert (await fc.report(conn))["observedPerHour"] == rep["observedPerHour"]
        await fc.record_rate(conn, 5, 30, _ist(2026, 11, 30, 3, 0))                                    # too short to count
        assert (await fc.report(conn))["rateRuns"] == 2



# ------------------------------------------------------------------------------------------------ prism first (owner, 30 Nov 2026)
@pytest.mark.integration
async def test_the_capture_is_not_started_while_prism_runs_and_starts_again_after(store):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        await fc.insert_rows(conn, fc.company_rows("TCS", 1, TODAY)[:1])
        await set_meta_plan(conn)
        assert await fc.has_work(store) is True
        rid = await conn.fetchval("INSERT INTO job_runs (job, status) VALUES ('prism', 'running') RETURNING id")
        assert await fc.other_job_running(conn) == "prism" and await fc.has_work(store) is False      # prism running: the capture is quiet
        await conn.execute("UPDATE job_runs SET started_at = now() - interval '91 minutes' WHERE id = $1", rid)
        assert await fc.has_work(store) is True                                # a row left by a crash never holds it for ever
        await conn.execute("UPDATE job_runs SET status = 'ok', started_at = now() WHERE id = $1", rid)
        assert await fc.other_job_running(conn) is None and await fc.has_work(store) is True   # prism done: the capture carries on


async def set_meta_plan(conn):
    from finlit.flows import set_meta
    from datetime import timezone as _tz
    await set_meta(conn, fc.META_PLAN, {"at": __import__("datetime").datetime.now(_tz.utc).isoformat(timespec="seconds")})


@pytest.mark.integration
async def test_a_run_ends_at_once_when_prism_starts_and_the_requests_in_flight_finish(store, vt):  # noqa: F811
    await _reset(store)
    handler, st = _slow(delay=1.0, clock=vt.time)
    state = {"prism": False}

    async def busy():
        return "prism" if state["prism"] else None

    async def flip():
        await asyncio.sleep(2.0)
        state["prism"] = True
    t0 = vt.time()
    async with _client(handler, clock=vt.time) as client:
        flipper = asyncio.ensure_future(flip())
        orig = fc.BUSY_CHECK_S
        fc.BUSY_CHECK_S = 0.2
        try:
            res = await fc.run(store, client, clock=vt.time, max_minutes=1.0, today=TODAY, disk=lambda: 40.0, now_ist=lambda: _ist(2026, 11, 29, 20, 0), busy=busy)
        finally:
            fc.BUSY_CHECK_S = orig
            await flipper
    took = vt.time() - t0
    assert "prism is running" in res["stop"] and res["run"]["yielded"] == "prism"
    assert took < 10 and st["inflight"] == 0                                   # ended within seconds, not the minute it had; nothing left running
    assert all(t - t0 < 2.0 + 0.3 + 0.6 for t in st["starts"])                 # nothing new started after prism did (one check interval of slack)


@pytest.mark.integration
async def test_prism_already_running_means_no_request_at_all(store):  # noqa: F811
    await _reset(store)
    handler, st = _slow(delay=0.05)

    async def busy():
        return "prism"
    symbols = {"n": 0}
    real = handler

    async def counting(request):
        if request.url.path.endswith("/stock-symbols"):
            symbols["n"] += 1
        return await real(request)
    async with _client(counting) as client:                                    # no plan yet: the weekly plan would be due
        res = await fc.run(store, client, max_minutes=0.5, today=TODAY, disk=lambda: 40.0, now_ist=lambda: _ist(2026, 11, 29, 20, 0), busy=busy)
    assert st["starts"] == [] and symbols["n"] == 0 and "prism is running" in res["stop"] and res["run"]["calls"] == 0


@pytest.mark.integration
async def test_a_failing_prism_check_never_fails_the_run(store, vt):  # noqa: F811
    await _reset(store)
    handler, st = _slow(delay=0.05, clock=vt.time)

    async def broken():
        raise RuntimeError("database blinked")
    async with _client(handler, clock=vt.time) as client:
        res = await fc.run(store, client, clock=vt.time, max_minutes=0.05, today=TODAY, disk=lambda: 40.0, now_ist=lambda: _ist(2026, 11, 29, 20, 0), busy=broken)
    assert res["run"]["calls"] > 1 and "yielded" not in res["run"]



@pytest.mark.integration
async def test_a_slow_report_keeps_the_last_one_and_the_run_still_ends_ok(store, monkeypatch):  # noqa: F811
    # 13 Dec 2026: with prism running, each run yielded and then failed on the report's scan of finedge_raw ("TimeoutError", 3 in a row)
    await _reset(store)
    handler, st = _slow(delay=0.05)

    async def busy():
        return "prism"
    async with _client(handler) as client:
        first = await fc.run(store, client, max_minutes=0.5, today=TODAY, disk=lambda: 40.0, now_ist=lambda: _ist(2026, 11, 29, 20, 0), busy=busy)
        assert "notRefreshed" not in first["report"]

        async def slow(conn):
            raise TimeoutError()
        monkeypatch.setattr(fc, "report", slow)
        res = await fc.run(store, client, max_minutes=0.5, today=TODAY, disk=lambda: 40.0, now_ist=lambda: _ist(2026, 11, 29, 20, 0), busy=busy)
    assert "prism is running" in res["stop"] and res["report"]["notRefreshed"] == fc.REPORT_LATE
    assert res["report"]["totals"] == first["report"]["totals"]                 # the last counts are kept, not blanked
    assert "counts from the run before" in fc.one_line(res)
    from finlit.flows import get_meta
    async with store.pool.acquire() as conn:
        assert (await get_meta(conn, fc.META_LAST))["report"]["notRefreshed"]   # the stored summary says so too


def test_one_line_says_when_the_counts_are_from_the_run_before():
    s = {"report": {"totals": {"ok": 1, "planned": 2, "pending": 1}, "storedBytes": 0, "notRefreshed": fc.REPORT_LATE}, "run": {"calls": 0}, "stop": "x"}
    assert fc.one_line(s).endswith("counts from the run before (the database was busy)")
    s["report"].pop("notRefreshed")
    assert "run before" not in fc.one_line(s)

# ------------------------------------------------------------------------------------------------ Part 13 safety rule: FinEdge's own host only
@pytest.mark.integration
async def test_the_capture_takes_nothing_unless_it_asks_finedges_own_host(store):  # noqa: F811
    await _reset(store)
    asked = []
    st = make_settings(finedge_api_key=KEY, finedge_mode="Live", finedge_base_url="https://data.finlitventures.com/compat/finedge/v1")   # any mode but fixtures
    async with FinEdgeClient(st, transport=httpx.MockTransport(lambda r: (asked.append(r), httpx.Response(200, json=[]))[1])) as client:
        res = await fc.run(store, client, max_minutes=0.05, today=TODAY, disk=lambda: 40.0)
    assert res["status"] == "skipped" and asked == []
    assert res["stop"] == "FINEDGE_BASE_URL points to data.finlitventures.com, not FinEdge's own host (data.finedgeapi.com): nothing captured"
    async with store.pool.acquire() as conn:
        last = json.loads(await conn.fetchval("SELECT body FROM flows_meta WHERE key = 'finedge-capture:last'"))
        assert await conn.fetchval("SELECT count(*) FROM finedge_raw") == 0
    assert last["stop"] == res["stop"] and last["run"]["skippedHost"] == "data.finlitventures.com"   # the reason is recorded


@pytest.mark.integration
async def test_a_dataset_on_the_platform_is_not_captured_and_says_why(store):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM data_source_mode")
        await conn.execute("INSERT INTO data_source_mode (dataset, mode) VALUES ('dividends', 'platform')")
        await fc.insert_rows(conn, [r for r in fc.company_rows("TCS", 1, TODAY) if r["endpoint"] in ("dividend", "company-profile")])
        from finlit.flows import set_meta
        now_iso = __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()
        await set_meta(conn, fc.META_PLAN, {"at": now_iso})
        await set_meta(conn, fc.META_RECHECK, {"at": now_iso})                 # the weekly re-check is not due either
    handler, _ = _symbols_and_fixtures()
    seen = []
    async with _client(lambda r: (seen.append(r.url.path), handler(r))[1]) as client:
        # The time box is only a ceiling: the run works through about 1,000 market calls first and ends when its queue is empty
        # (about 2 s here). 0.1 min (6 s) ran out on a slow CI runner before TCS's profile was reached (13 Dec 2026).
        res = await fc.run(store, client, max_minutes=1.0, today=TODAY, disk=lambda: 40.0, interval=0)
    try:
        assert res["stop"] == "queue empty", res["stop"]                       # finished, not cut off by the clock
        assert seen and not any("/dividend/" in p for p in seen) and any("/company-profile/" in p for p in seen)
        assert res["run"]["skipped"]["dividends"]["pending"] >= 1 and "platform mode" in res["run"]["skipped"]["dividends"]["why"]
        async with store.pool.acquire() as conn:
            assert await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE endpoint = 'dividend' AND state = 'pending'") >= 1   # kept for later
            assert await conn.fetchval("SELECT count(*) FROM finedge_raw WHERE path LIKE '/dividend/%'") == 0
        assert await fc.has_work(store) is False                               # only platform datasets left: the job stays quiet
        async with store.pool.acquire() as conn:                               # symbols on the platform: the weekly plan (FinEdge's symbols) is not due
            await conn.execute("INSERT INTO data_source_mode (dataset, mode) VALUES ('symbols', 'platform')")
            await conn.execute("UPDATE flows_meta SET body = jsonb_set(body, '{at}', '\"2020-01-01T00:00:00+00:00\"') WHERE key = $1", fc.META_PLAN)
        assert await fc.has_work(store) is False
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM data_source_mode")



# ------------------------------------------------------------------------------------------------ the export, tier by tier (30 Nov 2026, the platform's loader)
@pytest.mark.integration
async def test_each_tier_is_exported_as_soon_as_it_is_finished_with_its_own_manifest(store, tmp_path):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM data_source_log")
        await conn.execute("DELETE FROM data_source_mode")
        await conn.execute("DELETE FROM flows_meta WHERE key LIKE 'finedge-capture:export%'")
        await fc.insert_rows(conn, fc.market_rows(TODAY)[:3] + fc.company_rows("TCS", 1, TODAY)[:6])
        tiers = sorted({r["tier"] for r in await conn.fetch("SELECT DISTINCT tier FROM finedge_plan")})
        assert 0 in tiers and len(tiers) > 1
        for r in await conn.fetch("SELECT * FROM finedge_plan WHERE tier = 0"):            # tier 0 answered; the others still waiting
            await fc.store_answer(conn, {**dict(r), "params": json.loads(r["params"]) if isinstance(r["params"], str) else r["params"]}, 200,
                                  b'{"data": [{"date": "2026-11-28", "value": 1}]}', "capture")
        await conn.execute("UPDATE finedge_plan SET state = 'ok', done_at = now() WHERE tier = 0")
    roomy = lambda: {"total": 10**12, "used": 10**11, "free": 9 * 10**11}   # noqa: E731
    assert await fc.export_due(store) is True
    res = await fc.export(store, str(tmp_path), disk_bytes=roomy)
    assert [w["tier"] for w in res["written"]] == [0]                         # only tier 0: the others still have requests waiting
    m0 = json.loads(next(tmp_path.glob("manifest_tier0_*.json")).read_text())
    assert (m0["tier"], m0["lines"], m0["expected"], m0["finished"], m0["countsMatch"]) == (0, 3, 3, True, True)
    assert m0["files"][0]["file"].startswith("finedge_tier0_p001_") and m0["files"][0]["sha256"] == fc._sha_file(tmp_path / m0["files"][0]["file"])
    assert m0["sourceHosts"] == {"data.finedgeapi.com": 3} and m0["finedge_mode_left_at"] == "" and m0["finedge_mode_left"] is None
    assert m0["finedge_served_until"] == ""
    assert not list(tmp_path.glob("manifest_tier1_*.json")) and await fc.export_due(store) is False
    # a dataset leaves finedge mode (Part 13): the next manifest says when; the next tier goes out as soon as it is finished
    from finlit import data_source as dsrc
    await dsrc.set_mode(store.pool, store.redis, "owner@example.com", "dividends", "shadow")
    nxt = tiers[1]
    async with store.pool.acquire() as conn:
        for r in await conn.fetch("SELECT * FROM finedge_plan WHERE tier = $1", nxt):
            await fc.store_answer(conn, {**dict(r), "params": json.loads(r["params"]) if isinstance(r["params"], str) else r["params"]}, 200, b'{"data": [1]}', "capture")
        await conn.execute("UPDATE finedge_plan SET state = 'ok', done_at = now() WHERE tier = $1", nxt)
        left = await conn.fetchval("SELECT at FROM data_source_log ORDER BY id LIMIT 1")
    res = await fc.export(store, str(tmp_path), disk_bytes=roomy)
    assert [w["tier"] for w in res["written"]] == [nxt]
    m1 = json.loads(next(tmp_path.glob(f"manifest_tier{nxt}_*.json")).read_text())
    assert m1["finedge_mode_left_at"] == left.astimezone(__import__("datetime").timezone.utc).isoformat(timespec="seconds")
    assert m1["finedge_mode_left"] == {"dataset": "dividends", "to": "shadow", "via": "dataset"} and m1["countsMatch"]
    assert m1["finedge_served_until"] == ""                                   # shadow still serves FinEdge's answers
    async with store.pool.acquire() as conn:
        summary = json.loads(await conn.fetchval("SELECT body FROM flows_meta WHERE key = $1", fc.META_EXPORT))
        await conn.execute("DELETE FROM data_source_log")
        await conn.execute("DELETE FROM data_source_mode")
    assert set(summary["tiers"]) == {"0", str(nxt)} and summary["countsMatch"]
    await store.redis.delete("dataplatform:modes")


@pytest.mark.integration
async def test_a_tier_export_never_fills_the_disk(store, tmp_path):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM flows_meta WHERE key LIKE 'finedge-capture:export%'")
        await fc.insert_rows(conn, fc.market_rows(TODAY)[:2])
        for r in await conn.fetch("SELECT * FROM finedge_plan"):
            await fc.store_answer(conn, {**dict(r), "params": json.loads(r["params"]) if isinstance(r["params"], str) else r["params"]}, 200, b'{"data": [1]}', "capture")
        await conn.execute("UPDATE finedge_plan SET state = 'ok'")
    full = await fc.export(store, str(tmp_path), disk_bytes=lambda: {"total": 10**12, "used": 850 * 10**9, "free": 150 * 10**9})
    assert full["status"] == "disk" and not list(tmp_path.glob("manifest_*"))   # never past 85% of the disk (the disk ladder)
    assert await fc.export_due(store) is True                                # it carries on when there is room



@pytest.mark.integration
async def test_a_tier_whose_requests_all_failed_is_still_exported(store, tmp_path):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM flows_meta WHERE key LIKE 'finedge-capture:export%'")
        await fc.insert_rows(conn, fc.market_rows(TODAY)[:2])
        for r in await conn.fetch("SELECT * FROM finedge_plan"):
            await fc.store_answer(conn, {**dict(r), "params": json.loads(r["params"]) if isinstance(r["params"], str) else r["params"]}, 400,
                                  b'{"message": "not available"}', "capture")
        await conn.execute("UPDATE finedge_plan SET state = 'failed', reason = 'HTTP 400'")
    assert await fc.export_due(store) is True                                # nothing pending, refusals held: the tier is finished
    res = await fc.export(store, str(tmp_path), disk_bytes=lambda: {"total": 10**12, "used": 10**11, "free": 9 * 10**11})
    assert [w["tier"] for w in res["written"]] == [0] and res["written"][0]["lines"] == 2



# ------------------------------------------------------------------------------------------------ owner, 1 Dec 2026: the slow period, the daily limit, the site first
def test_the_slow_period_after_a_throttle_doubles_when_throttles_come_back():
    until, s, st = fc.next_slow(0, float("-inf"), 0)
    assert (until, s, st) == (300, 300, 0)                                     # 5 minutes at 1 a second
    assert fc.next_slow(2, until, s, st) == (until, s, st)                     # the other requests already in flight: the same event
    until, s, st = fc.next_slow(100, until, s, st)
    assert (until, s) == (700, 600)                                            # back inside them: 10 minutes
    until, s, st = fc.next_slow(650, until, s, st)
    assert (until, s) == (1850, 1200)                                          # 20 minutes ...
    until, s, st = fc.next_slow(1800, until, s, st)
    assert s == 1200                                                           # ... never more
    assert fc.next_slow(5000, until, s, st)[:2] == (5300, 300)                 # a throttle after it ended: 5 minutes again
    assert fc.pace(_ist(2026, 11, 29, 20, 0), False, 0) == 0.5                 # once it has passed: the planned pace


def test_a_daily_limit_message_is_recognised_and_alerted():
    assert fc.limit_message(b'{"message": "Daily limit exceeded for your plan"}')
    assert fc.limit_message(b'{"message": "Daily request limit reached"}') and fc.limit_message(b'{"error": "Quota exhausted for today"}', 403)
    for burst in (b'{"message": "Too many requests"}', b'{"message": "API rate limit exceeded"}', b'{"message": "Limit Exceeded"}',
                  b'{"message": "Rate limit reached"}'):
        assert fc.limit_message(burst) is None, burst                          # a throttle, never a whole day's stop
    assert fc.limit_message(b'{"message": "Daily limit exceeded"}', 500) is None   # only on 429, 402 or 403
    from datetime import datetime as _d, timezone as _tz
    at = _d(2026, 12, 1, 10, 0, tzinfo=_tz.utc)
    alert = fc.limit_alert({"at": at.isoformat(), "status": 429, "message": "Daily limit exceeded", "day": "2026-12-01"}, now=at)
    assert alert[0] == "finedge:limit" and "stopped" in alert[1] and fc.limit_alert(None) is None
    assert fc.limit_alert({"at": at.isoformat(), "status": 429, "day": "2026-12-01"}, now=at + __import__("datetime").timedelta(hours=14)) is None   # next IST day


async def test_the_site_always_goes_first_with_no_time_cap():
    t = {"now": 0.0}
    waits = {"n": 0}

    class C:
        async def yield_to(self):
            waits["n"] += 1
            return t["now"] < 60                                                # a visitor waits for a full minute (the shared helper's cap is 12 s)

    async def sleep(x):
        t["now"] += x
    held = await fc.site_first(C(), deadline=1000, clock=lambda: t["now"], sleep=sleep)
    assert held == 60 and waits["n"] > 200
    t["now"] = 0.0
    assert await fc.site_first(C(), deadline=10, clock=lambda: t["now"], sleep=sleep) == 10   # the run's own deadline still ends it


@pytest.mark.integration
async def test_a_daily_limit_stops_the_capture_at_once_and_it_waits_for_the_next_day(store):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM flows_meta WHERE key = $1", fc.META_LIMIT)

    def extra(request, path):
        if path == "/stock-symbols":
            return httpx.Response(200, json=[{"symbol": "RELIANCE"}])
        return httpx.Response(429, json={"message": "Daily limit exceeded for your plan"})
    handler, _ = _symbols_and_fixtures(extra)
    async with _client(handler) as client:
        res = await fc.run(store, client, max_minutes=0.2, today=TODAY, disk=lambda: 40.0, now_ist=lambda: _ist(2026, 11, 29, 20, 0))
    assert "daily limit" in res["stop"] and res["run"]["dailyLimit"] == 429 and res["run"]["calls"] <= 1 + fc.MAX_INFLIGHT
    assert res["run"]["throttled"] == 0                                         # not counted as a throttle: it stopped
    async with store.pool.acquire() as conn:
        lim = json.loads(await conn.fetchval("SELECT body FROM flows_meta WHERE key = $1", fc.META_LIMIT))
        assert await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE state = 'failed'") == 0      # nothing marked failed
    assert lim["status"] == 429 and "Daily limit" in lim["message"] and await fc.has_work(store) is False   # quiet until the next IST day
    lim["day"] = __import__("datetime").datetime.now(fc.IST).date().isoformat()
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE flows_meta SET body = $2::jsonb WHERE key = $1", fc.META_LIMIT, json.dumps(lim))
    asked = []
    async with _client(lambda r: (asked.append(r), handler(r))[1]) as client:          # a retry the same day: no FinEdge call at all
        again = await fc.run(store, client, max_minutes=0.2, today=TODAY, disk=lambda: 40.0)
    assert again["status"] == "limit-wait" and asked == []
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM flows_meta WHERE key = $1", fc.META_LIMIT)


@pytest.mark.integration
async def test_each_day_keeps_real_calls_and_throttles_an_hour(store):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM flows_meta WHERE key = $1", fc.META_DAILY)
        await fc.record_day(conn, {"calls": 1200, "throttled": 3, "pauses": 0}, 1500, _ist(2026, 11, 30, 2, 0))
        await fc.record_day(conn, {"calls": 800, "throttled": 1, "pauses": 1}, 1500, _ist(2026, 11, 30, 3, 0))
        m = json.loads(await conn.fetchval("SELECT body FROM flows_meta WHERE key = $1", fc.META_DAILY))
    day = fc.daily_report(m, now=_ist(2026, 12, 1, 8, 0))[0]
    assert (day["day"], day["calls"], day["throttles"], day["runs"]) == ("2026-11-30", 2000, 4, 2)
    async with store.pool.acquire() as conn:                                    # a run from 23:35 to 00:25 is shared between the two days
        await fc.record_day(conn, {"calls": 1000, "throttled": 0, "pauses": 0}, 3000, _ist(2026, 12, 1, 0, 25))
        m2 = json.loads(await conn.fetchval("SELECT body FROM flows_meta WHERE key = $1", fc.META_DAILY))
    assert m2["2026-11-30"]["calls"] == 2000 + 500 and m2["2026-12-01"]["calls"] == 500 and m2["2026-12-01"]["runs"] == 1
    assert day["callsPerHour"] == round(2000 / 24) and day["throttlesPerHour"] == round(4 / 24, 1) and day["callsPerWorkingHour"] == 2400
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM flows_meta WHERE key = $1", fc.META_DAILY)


async def test_the_nifty_500_verification_set_is_asked_first_and_nothing_is_dropped(store):  # noqa: F811
    """Owner, 3 Dec 2026: ratios, basic financials, metrics (gr), annual price ratios and peers of the NIFTY 500 companies, and the statements of
    their banks, first; then the tiers in their own order. Every planned request stays planned."""
    await _reset(store)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM index_members WHERE index_code IN ('NIFTY500', 'NIFTYBANK')")
        await conn.execute("INSERT INTO index_members (index_code, symbol) VALUES ('NIFTY500', 'BIGCO'), ('NIFTY500', 'HDFCBANK'), ('NIFTYBANK', 'HDFCBANK')")
        rows = fc.company_rows("BIGCO", 1, TODAY) + fc.company_rows("HDFCBANK", 2, TODAY) + fc.company_rows("SMALLCO", 3, TODAY)
        await fc.insert_rows(conn, rows)
        planned = await conn.fetchval("SELECT count(*) FROM finedge_plan")
        v = await fc.mark_verification(conn)
        lane0 = {(r["symbol"], r["endpoint"]) for r in await conn.fetch("SELECT symbol, endpoint FROM finedge_plan WHERE lane = 0")}
        assert ("BIGCO", "ratios:pr") in lane0 and ("BIGCO", "financial-metrics:gr") in lane0 and ("BIGCO", "peers:industry") in lane0
        assert ("BIGCO", "annual-price-ratios") in lane0 and ("BIGCO", "basic-financials") in lane0
        assert ("HDFCBANK", "financials:bs:annual") in lane0 and ("BIGCO", "financials:bs:annual") not in lane0      # a bank's statements only
        assert ("BIGCO", "financial-metrics:cu") not in lane0 and ("BIGCO", "dividend") not in lane0 and not any(s == "SMALLCO" for s, _ in lane0)
        keys0 = {r["req_key"] for r in await conn.fetch("SELECT req_key FROM finedge_plan WHERE lane = 0")}
        assert v["planned"] == len(keys0) == v["pending"] == 2 * len(lane0) - 4 and v["done"] == 0   # both bases (peers have one each)
        order = []
        for _ in range(planned):
            c = await fc._claim(conn)
            order.append((c["req_key"], c["tier"]))
            await conn.execute("UPDATE finedge_plan SET state = 'ok' WHERE req_key = $1", c["req_key"])
        assert {k for k, _t in order[:len(keys0)]} == keys0                                 # the whole set before anything else
        lanes = {r["req_key"]: r["lane"] for r in await conn.fetch("SELECT req_key, lane FROM finedge_plan")}
        rest = [(lanes[k], t) for k, t in order[len(keys0):]]
        assert rest == sorted(rest)                     # then the NIFTY 500 and followed companies (lane 1), then the rest; each in the tiers' order
        assert len(order) == planned and await conn.fetchval("SELECT count(*) FROM finedge_plan") == planned   # nothing dropped
        assert (await fc.report(conn))["verification"]["ok"] == len(keys0)
        await conn.execute("DELETE FROM index_members WHERE index_code IN ('NIFTY500', 'NIFTYBANK')")
        await conn.execute("UPDATE finedge_plan SET lane = 1")
        assert (await fc.mark_verification(conn))["planned"] == 0                          # no index list: the tiers' own order


# ------------------------------------------------------------------------------------------------ disk: one export per tier (11 Dec 2026)
def test_only_the_newest_complete_export_of_each_tier_stays_on_the_disk(tmp_path):
    """The owner (11 Dec 2026): clear what is waste on the server disk. Each tier keeps its newest complete export (manifest + files, checksummed);
    the older one of the same tier and any half-written file are removed; another tier's newest export is never touched."""
    for stamp in ("20261201T0000", "20261208T0000"):
        (tmp_path / f"manifest_tier0_{stamp}.json").write_text("{}")
        (tmp_path / f"finedge_tier0_p1_{stamp}.ndjson.gz").write_bytes(b"x")
    (tmp_path / "manifest_tier1_20261201T0000.json").write_text("{}")
    (tmp_path / "finedge_tier1_p1_20261201T0000.ndjson.gz").write_bytes(b"x")
    (tmp_path / "finedge_tier0_p2_20261209T0000.ndjson.gz.part").write_bytes(b"x")
    fc._prune_exports(tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "finedge_tier0_p1_20261208T0000.ndjson.gz", "finedge_tier1_p1_20261201T0000.ndjson.gz",
        "manifest_tier0_20261208T0000.json", "manifest_tier1_20261201T0000.json"]
    assert fc.EXPORTS_KEPT == 1


# ------------------------------------------------------------------------------------------------ FinEdge's earliest from year (13 Dec 2026)
def _finedge_daily(row):
    """FinEdge as seen live on 13 Dec 2026: a daily series refuses every from year before 2018 with HTTP 400 "invalid from year"; otherwise the
    days of the window (one row a year is enough here)."""
    a, b = int(row["params"]["from"]), int(row["params"]["to"])
    if a < (2013 if row["endpoint"] == "daily-quotes" else 2018):          # as learned live later that day: daily-quotes from 2013
        return 400, json.dumps({"status": "error", "message": "invalid from year"}).encode()
    key = "price" if row["endpoint"] == "daily-quotes" else "price_ratios"
    return 200, json.dumps({"symbol": "TCS", key: [{"date": f"{y}-06-30", "close": 1.0} for y in range(a, b + 1)]}).encode()


def _stats():
    return {k: 0 for k in ("ok", "empty", "failed", "split", "derived", "recheck_same", "recheck_changed", "recheck_unanswered")}


@pytest.mark.integration
async def test_invalid_from_year_is_asked_again_from_finedges_first_year_never_halved_into_failures(store):  # noqa: F811
    """The live fault of 13 Dec 2026: tier 5 halved every window FinEdge refused with "invalid from year" down to single years and failed each
    (108,263 failures, growing). Now a refused window is asked once from FinEdge's earliest year, and a window wholly before it is empty."""
    await _reset(store)
    fc._FROM_FLOOR.clear()
    rows = [r for r in fc.company_rows("TCS", 1, TODAY) if r["tier"] == 5]
    stats, calls = _stats(), []
    async with store.pool.acquire() as conn:
        await fc.insert_rows(conn, rows)
        while (row := await fc._claim(conn)) is not None and len(calls) < 200:
            calls.append((row["endpoint"], row.get("basis"), row["params"]["from"], row["params"]["to"]))
            status, body = _finedge_daily(row)
            await fc.handle(conn, row, status, body, TODAY, stats)
        states = dict(await conn.fetch("SELECT state, count(*) FROM finedge_plan GROUP BY 1"))
        held = await conn.fetch("SELECT endpoint, basis, params->>'from' AS a, params->>'to' AS b FROM finedge_plan WHERE state = 'ok'")
        empties = await conn.fetch("SELECT reason FROM finedge_plan WHERE state = 'empty'")
    assert states.get("failed", 0) == 0 and stats["failed"] == 0                      # the old code failed 33 single years for this company
    assert len(calls) <= 10                                                            # the old code made 79 calls for it
    # every year FinEdge serves is held, for every series and basis
    for ep, basis in (("daily-quotes", None), ("daily-price-ratios", "c"), ("daily-price-ratios", "s")):
        years = {y for r in held if r["endpoint"] == ep and r["basis"] == basis for y in range(int(r["a"]), int(r["b"]) + 1)}
        assert years == set(range(2013 if ep == "daily-quotes" else 2018, TODAY.year + 1)), (ep, basis, sorted(years))
    assert all("beyond FinEdge's history" in r["reason"] for r in empties)
    assert ("daily-quotes", None, "2013", str(TODAY.year)) in calls                    # the root asked again once, from 2013
    assert not [c for c in calls if c[0] == "daily-price-ratios" and int(c[2]) < 2018]   # the ratios never asked before 2018


@pytest.mark.integration
async def test_failures_left_by_the_old_halving_are_planned_again(store):  # noqa: F811
    await _reset(store)
    fc._FROM_FLOOR.clear()
    base = fc._row(5, 1, "daily-price-ratios", "/daily-price-ratios/TCS", {"statement_type": "c", "from": "2022", "to": "2026"}, "TCS", "c", True,
                   {"split": True, "fmt": "year", "from_key": "from", "to_key": "to"})

    def win(a, b, **meta):
        return {**fc._row(5, 1, base["endpoint"], base["path"], {**base["params"], "from": str(a), "to": str(b)}, "TCS", "c", True,
                          {**base["meta"], **meta}), "a": a}
    old_fail = [win(2016, 2016), win(2017, 2017)]                     # single years the old code failed
    reached = win(2015, 2019, chain=True, step=5, floor=1990)         # failed at depth 6 although it reaches into FinEdge's years
    ok = win(2018, 2018)
    waiting_old, waiting_mixed = win(2007, 2011, chain=True, step=5, floor=1990), win(2017, 2021, chain=True, step=5, floor=1990)
    async with store.pool.acquire() as conn:
        await fc.insert_rows(conn, old_fail + [reached, ok, waiting_old, waiting_mixed])
        await conn.execute("UPDATE finedge_plan SET state = 'failed', last_status = 400, reason = 'HTTP 400: invalid from year' WHERE req_key = ANY($1::text[])",
                           [r["req_key"] for r in old_fail + [reached]])
        await conn.execute("UPDATE finedge_plan SET state = 'ok', last_status = 200 WHERE req_key = $1", ok["req_key"])
        assert await fc.learn_from_floors(conn) == {"daily-price-ratios": 2018}
        got = await fc.replan_from_year(conn)
        st = {r["params"]: (r["state"], r["reason"]) for r in await conn.fetch("SELECT params->>'from' || '-' || (params->>'to') AS params, state, reason FROM finedge_plan")}
        assert await fc.replan_from_year(conn) == {"beyond": 0, "reasked": 0}         # once: nothing left to plan again
    assert got == {"beyond": 3, "reasked": 2}
    # many rows: closed in batches, each statement short (the first live run passed the 120 s command timeout in one statement)
    many = [fc._row(5, 9, "daily-price-ratios", f"/daily-price-ratios/S{i}", {"statement_type": "c", "from": "2016", "to": "2016"}, f"S{i}", "c", True,
                    dict(base["meta"])) for i in range(fc.REPLAN_BATCH + 7)]
    async with store.pool.acquire() as conn:
        await fc.insert_rows(conn, many)
        await conn.execute("UPDATE finedge_plan SET state = 'failed', reason = 'HTTP 400: invalid from year' WHERE req_key = ANY($1::text[])", [r["req_key"] for r in many])
        await fc.learn_from_floors(conn)
        assert (await fc.replan_from_year(conn))["beyond"] == fc.REPLAN_BATCH + 7
    assert st["2016-2016"][0] == st["2017-2017"][0] == st["2007-2011"][0] == "empty" and "beyond FinEdge's history" in st["2007-2011"][1]
    assert st["2015-2019"][0] == st["2017-2021"][0] == "split"
    assert st["2018-2019"][0] == st["2018-2021"][0] == "pending" and st["2018-2018"][0] == "ok"
    # the chain walks back no further than FinEdge's first year
    assert fc.next_window({**reached, "params": {**reached["params"], "from": "2022", "to": "2026"}})["params"]["from"] == "2018"
    assert fc.next_window({**reached, "params": {**reached["params"], "from": "2018", "to": "2021"}}) is None


@pytest.mark.integration
async def test_old_failures_are_planned_again_even_when_no_floor_could_be_learned(store):  # noqa: F811
    # 13 Dec 2026, live: an old from year answered once hid the refusals below it, learn_from_floors found no floor, and replan_from_year did
    # nothing, so the 114,348 "invalid from year" failures stayed. The daily series fall back to DAILY_FROM_YEAR, as next_window already does.
    await _reset(store)
    fc._FROM_FLOOR.clear()
    meta = {"split": True, "fmt": "year", "from_key": "from", "to_key": "to"}

    def win(ep, a, b):
        return fc._row(5, 1, ep, f"/{ep}/TCS", {"from": str(a), "to": str(b)}, "TCS", "c", True, dict(meta))
    old_ok, refused = win("daily-quotes", 2005, 2005), [win("daily-quotes", 2011, 2011), win("daily-quotes", 2012, 2012)]
    no_rows, refused_r = win("daily-price-ratios", 1995, 1999), [win("daily-price-ratios", 2017, 2017)]
    ok_r = win("daily-price-ratios", 2018, 2018)
    async with store.pool.acquire() as conn:
        await fc.insert_rows(conn, [old_ok, no_rows, ok_r] + refused + refused_r)
        await conn.execute("UPDATE finedge_plan SET state = 'failed', last_status = 400, reason = 'HTTP 400: invalid from year' WHERE req_key = ANY($1::text[])",
                           [r["req_key"] for r in refused + refused_r])
        await conn.execute("UPDATE finedge_plan SET state = 'ok', last_status = 200 WHERE req_key = ANY($1::text[])", [old_ok["req_key"], ok_r["req_key"]])
        await conn.execute("UPDATE finedge_plan SET state = 'empty', last_status = 200 WHERE req_key = $1", no_rows["req_key"])
        # an answer with no rows for 1995 does not hide the refusal of 2017; an answer with data for 2005 does (no floor learned for daily-quotes)
        assert await fc.learn_from_floors(conn) == {"daily-price-ratios": 2018}
        got = await fc.replan_from_year(conn)
        left = await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE state = 'failed'")
    assert got["beyond"] == 3 and left == 0
    # a time budget: the re-plan stops between batches, says so, and the next run carries on where it stopped
    more = [win("daily-quotes", 2009, 2009)]
    async with store.pool.acquire() as conn:
        await fc.insert_rows(conn, more)
        await conn.execute("UPDATE finedge_plan SET state = 'failed', reason = 'HTTP 400: invalid from year' WHERE req_key = $1", more[0]["req_key"])
        assert await fc.replan_from_year(conn, budget_s=0) == {"beyond": 0, "reasked": 0, "left": 1}
        assert await fc.replan_from_year(conn) == {"beyond": 1, "reasked": 0}


@pytest.mark.integration
async def test_daily_quotes_years_cut_at_2018_before_the_learning_ran_are_asked_again(store):  # noqa: F811
    # 13 Dec 2026, live: until the learning ran, every daily series stopped at 2018; daily-quotes is served from 2013, so 2013-2017 is asked again
    await _reset(store)
    fc._FROM_FLOOR.clear()
    meta = {"fmt": "year", "from_key": "from", "to_key": "to"}

    def win(ep, a, b, state, reason=None, **more):
        return {**fc._row(5, 1, ep, f"/{ep}/TCS", {"from": str(a), "to": str(b)}, "TCS", None, True, {**meta, **more}), "state": state, "reason": reason}
    rows = [win("daily-quotes", 1990, 2026, "split", "HTTP 400: invalid from year; asked again from 2018, FinEdge's earliest year for it", split=True),
            win("daily-quotes", 2012, 2016, "empty", fc.BEYOND_HISTORY.format(floor=2018), chain=True, step=5, floor=1990),
            win("daily-quotes", 2018, 2021, "ok", None, chain=True, step=5, floor=1990),
            win("daily-quotes", 2008, 2012, "empty", fc.BEYOND_HISTORY.format(floor=2013), chain=True, step=5, floor=1990),
            win("daily-price-ratios", 1990, 2026, "split", "HTTP 400: invalid from year; asked again from 2018, FinEdge's earliest year for it", split=True)]
    async with store.pool.acquire() as conn:
        await fc.insert_rows(conn, rows)
        for r in rows:
            await conn.execute("UPDATE finedge_plan SET state = $2, reason = $3, last_status = 200 WHERE req_key = $1", r["req_key"], r["state"], r["reason"])
        got = await fc.refill_from_gap(conn)
        asked = {(r["endpoint"], r["a"], r["b"]) for r in await conn.fetch(
            "SELECT endpoint, params->>'from' AS a, params->>'to' AS b FROM finedge_plan WHERE state = 'pending'")}
        assert await fc.refill_from_gap(conn) == {}                                  # once per learned floor
    assert got == {"daily-quotes": 2}       # the cut root and the closed window give 2013-2017 and 2013-2016; the chain's next window is 2013-2017 too
    assert asked == {("daily-quotes", "2013", "2017"), ("daily-quotes", "2013", "2016")}


@pytest.mark.integration
async def test_the_final_refresh_of_the_prices_goes_first_after_the_last_close(store):  # noqa: F811
    # 17 Dec 2026: the final pass cannot finish by the cut-off at the pace the capture gets; from Friday 18 Dec 20:00 IST its re-checks of the daily
    # prices and quotes go ahead of everything (lane -1), so FinLit's copy ends with the last trading day
    await _reset(store)
    p = fc._row(5, 1, "daily-quotes", "/daily-quotes/A", {"from": "2022", "to": "2026"}, "A", volatile=True, meta={"fmt": "year", "from_key": "from", "to_key": "to"})
    s = fc._row(2, 1, "financials:pl:annual", "/financials/A", {"statement_type": "c"}, "A", "c")
    async with store.pool.acquire() as conn:
        await fc.insert_rows(conn, [p, s])
        await conn.execute("UPDATE finedge_plan SET state = 'pending', recheck = true, meta = meta || '{\"final\": 1}'::jsonb")
        await fc.mark_verification(conn, fc.FINAL_PRICES_FROM - timedelta(minutes=1))
        assert (await fc._claim(conn))["req_key"] == s["req_key"]                     # before: the tiers' own order
        await conn.execute("UPDATE finedge_plan SET next_try_at = now(), attempts = 0")
        await fc.mark_verification(conn, fc.FINAL_PRICES_FROM)
        assert (await fc._claim(conn))["req_key"] == p["req_key"]                     # from then: the prices first
        await conn.execute("UPDATE finedge_plan SET state = 'ok', recheck = false WHERE req_key = $1", p["req_key"])
        await fc.mark_verification(conn, fc.FINAL_PRICES_FROM)
        assert await conn.fetchval("SELECT lane FROM finedge_plan WHERE req_key = $1", p["req_key"]) == 2   # refreshed: back in its lane (2: A is neither in NIFTY 500 nor followed, #899)


@pytest.mark.integration
async def test_a_partial_tier_5_export_then_the_full_one_both_kept_with_matching_counts(store, tmp_path, monkeypatch):  # noqa: F811
    await _reset(store)
    roomy = lambda: {"total": 10**12, "used": 10**11, "free": 9 * 10**11}   # noqa: E731
    rows = [fc._row(5, i, "daily-quotes", f"/daily-quotes/S{i}", {"from": "2018", "to": "2026"}, f"S{i}", volatile=True,
                    meta={"fmt": "year", "from_key": "from", "to_key": "to"}) for i in range(3)]
    async with store.pool.acquire() as conn:
        await fc.insert_rows(conn, rows)
        for r in rows[:2]:                                                     # two answered, one still waiting
            await fc.store_answer(conn, r, 200, json.dumps({"price": [{"date": "2026-01-02", "close": 1}]}).encode(), "capture")
            await conn.execute("UPDATE finedge_plan SET state = 'ok' WHERE req_key = $1", r["req_key"])
    async with store.pool.acquire() as conn:
        assert 5 not in await fc.tiers_ready(conn)                               # one request still waiting: no full export yet
    assert await fc.partial_due(store, now=fc.PARTIAL_FROM - timedelta(minutes=1)) == []
    assert await fc.partial_due(store, now=fc.PARTIAL_FROM) == [5]                # from PARTIAL_FROM, by itself
    res = await fc.export(store, str(tmp_path), max_minutes=40, disk_bytes=roomy, partial=[5])
    assert [w["tier"] for w in res["written"]] == [5] and res["written"][0]["partial"]
    pm = json.loads(next(tmp_path.glob("partial_manifest_tier5_*.json")).read_text())
    assert pm["partial"] is True and pm["complete"] is False and pm["pendingAtExport"] == 1 and "PARTIAL" in pm["note"]
    assert pm["countsMatch"] and pm["lines"] == pm["expected"] == 2 and not list(tmp_path.glob("manifest_tier5_*.json"))
    for f in pm["files"]:
        assert f["file"].startswith("finedge_partial_tier5_") and f["sha256"] == fc._sha_file(tmp_path / f["file"])
    assert await fc.partial_due(store, now=fc.PARTIAL_FROM) == [5]                # written before PARTIAL_FROM: due once more from then on
    monkeypatch.setattr(fc, "PARTIAL_FROM", datetime.now(fc.IST) - timedelta(hours=1))
    assert await fc.partial_due(store) == []                                      # one automatic partial a tier
    # tier 5 finished: the full export with its own manifest; the partial is kept beside it
    async with store.pool.acquire() as conn:
        await fc.store_answer(conn, rows[2], 404, b"", "capture")
        await conn.execute("UPDATE finedge_plan SET state = 'empty' WHERE req_key = $1", rows[2]["req_key"])
    assert await fc.export_due(store) is True
    res = await fc.export(store, str(tmp_path), max_minutes=40, disk_bytes=roomy)
    full = json.loads(next(tmp_path.glob("manifest_tier5_*.json")).read_text())
    assert full["countsMatch"] and full["lines"] == full["expected"] == 3 and full["finished"] and "partial" not in full
    assert list(tmp_path.glob("partial_manifest_tier5_*.json")) and all((tmp_path / f["file"]).is_file() for f in pm["files"])
    from finlit import finedge_capture_api
    from fastapi import FastAPI
    app = FastAPI()
    app.state.store, app.state.settings = store, make_settings()
    app.include_router(finedge_capture_api.router)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        ex = await c.get("/api/jobs/finedge-export")
        assert ex.status_code == 200 and ex.json()["tiers"]["5"]["countsMatch"] and ex.json()["partial"]["5"]["partial"] is True
        cap = (await c.get("/api/jobs/finedge-capture")).json()
        assert cap["export"]["tiers"]["5"]["lines"] == 3 and cap["export"]["partial"]["5"]["lines"] == 2   # the platform sees both
        sh = await c.get("/api/jobs/data-shadow")
        assert sh.status_code == 200 and {"night", "shadow", "datasets"} <= set(sh.json())
        assert all(d["mode"] in ("finedge", "shadow", "platform", "frozen") and "diffs" not in d for d in sh.json()["datasets"])


# ------------------------------------------------------------------------------------------------ nothing missing at the cut-off (13 Dec 2026)
@pytest.mark.integration
async def test_the_final_pass_refreshes_what_can_change_once_and_never_unfinishes_a_tier(store, monkeypatch):  # noqa: F811
    from finlit import finedge_end
    await _reset(store)
    monkeypatch.setattr(fc, "FINAL_EARLIEST", datetime(2027, 1, 17, tzinfo=fc.IST))            # the real dates (conftest puts them far ahead)
    monkeypatch.setattr(fc, "CAPTURE_STOPS_AT", finedge_end.CAPTURE_STOPS_AT)
    old = fc._row(3, 1, "x:old", "/x", {"from_date": "2019-01-01", "to_date": "2019-12-31"}, "A", meta={"fmt": "date", "from_key": "from_date", "to_key": "to_date"})
    cur = fc._row(2, 1, "financials:pl:quarterly", "/financials/A", {"statement_type": "c", "statement_code": "pl", "period": "quarterly"}, "A", "c")
    win = fc._row(5, 1, "daily-quotes", "/daily-quotes/A", {"from": "2018", "to": "2027"}, "A", volatile=True, meta={"fmt": "year", "from_key": "from", "to_key": "to"})
    waiting = fc._row(5, 2, "daily-quotes", "/daily-quotes/B", {"from": "2018", "to": "2027"}, "B", volatile=True, meta={"fmt": "year", "from_key": "from", "to_key": "to"})
    async with store.pool.acquire() as conn:
        await fc.insert_rows(conn, [old, cur, win, waiting])
        for r in (old, cur, win):
            await fc.store_answer(conn, r, 200, b'{"rows": [1]}', "capture")
        await conn.execute("UPDATE finedge_plan SET state = 'ok', done_at = now() - interval '5 days' WHERE req_key <> $1", waiting["req_key"])
        assert await fc.start_final_pass(conn, fc.FINAL_EARLIEST - timedelta(hours=1)) is None        # too early
        assert await fc.start_final_pass(conn, fc.FINAL_EARLIEST) is None                             # tier 5 still has a request to capture
        assert await fc.start_final_pass(conn, fc.FINAL_LATEST) == 2                                  # at the latest date in any case: not the 2019 window
        assert await fc.start_final_pass(conn, fc.FINAL_LATEST) is None                               # once
        assert set(await fc.tiers_ready(conn)) >= {2}                                                # a re-check never unfinishes a tier
        picked = {r["endpoint"] for r in await conn.fetch("SELECT endpoint FROM finedge_plan WHERE recheck AND meta ? 'final'")}
        assert picked == {"financials:pl:quarterly", "daily-quotes"}
        stats = _stats()
        for body in (b'{"rows": [1, 2]}', b'{"rows": [1]}'):                                          # one changed (a new quarter), one the same
            row = await fc._claim(conn)
            await fc.handle(conn, row, 200, body, TODAY, stats)
        fp = json.loads(await conn.fetchval("SELECT body FROM flows_meta WHERE key = $1", fc.META_FINAL))
        assert fp["picked"] == 2 and fp["changed"] + fp["same"] == 2 and fp["changed"] >= 1
        assert await conn.fetchval("SELECT count(*) FROM finedge_raw WHERE via = 'final'") >= 1
        assert await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE state = 'ok' AND NOT recheck") == 3
        comp = await fc.completeness(conn)
    assert comp["finalPass"]["left"] == 0 and comp["finalPass"]["picked"] == 2
    assert comp["complete"] is False and comp["pending"] == 1                                         # B's daily quotes still waiting


@pytest.mark.integration
async def test_completeness_names_every_endpoint_and_why_and_turns_complete_only_when_nothing_is_left(store):  # noqa: F811
    await _reset(store)
    a = fc._row(4, 1, "company-profile", "/company-profile/A", {}, "A")
    b = fc._row(5, 1, "daily-quotes", "/daily-quotes/A", {"from": "2012", "to": "2016"}, "A", volatile=True, meta={"fmt": "year", "from_key": "from", "to_key": "to"})
    c = fc._row(3, 1, "dividend", "/dividend/A", {}, "A")
    async with store.pool.acquire() as conn:
        await fc.insert_rows(conn, [a, b, c])
        await fc.store_answer(conn, a, 200, json.dumps({"symbol": "A", "sector": "Banks", "industry": "Private Banks"}).encode(), "capture")
        await conn.execute("UPDATE finedge_plan SET state = 'ok', done_at = now() WHERE req_key = $1", a["req_key"])
        await conn.execute("UPDATE finedge_plan SET state = 'empty', reason = $2 WHERE req_key = $1", b["req_key"], fc.BEYOND_HISTORY.format(floor=2018))
        await conn.execute("UPDATE finedge_plan SET state = 'failed', reason = 'HTTP 400: bad symbol' WHERE req_key = $1", c["req_key"])
        comp = await fc.completeness(conn)
        assert comp["complete"] is False and comp["failed"] == 1 and comp["emptyOutOfRange"] == 1
        e = comp["endpoints"]
        assert e["dividend"]["why"]["failed"] == {"HTTP 400: bad symbol": 1} and e["company-profile"]["captured"] == 1
        assert e["company-profile"]["newestFetchedAt"] and e["daily-quotes"]["complete"] and not e["dividend"]["complete"]
        assert comp["byTier"]["5"]["empty"] == {"out of range (FinEdge's history does not go back that far)": 1}
        await conn.execute("UPDATE finedge_plan SET state = 'empty', reason = '404 not found' WHERE req_key = $1", c["req_key"])
        assert (await fc.completeness(conn))["complete"] is True
        # a final re-check being refreshed already holds its answer: captured and refreshing, not left (17 Dec 2026: the page showed 0 captured)
        await conn.execute("UPDATE finedge_plan SET state = 'pending', recheck = true, meta = meta || '{\"final\": 1}'::jsonb WHERE req_key = $1", a["req_key"])
        comp = await fc.completeness(conn)
        assert comp["complete"] is True and comp["refreshing"] == 1 and comp["pending"] == 0
        assert comp["endpoints"]["company-profile"]["captured"] == 1 and comp["endpoints"]["company-profile"]["refreshing"] == 1
        await conn.execute("UPDATE finedge_plan SET state = 'ok', recheck = false WHERE req_key = $1", a["req_key"])
        # coverage: the site's classification search, planned from the held profiles
        assert await fc.plan_classifications(conn, TODAY) == 2
        got = {(r["endpoint"], json.loads(r["params"])["value"]) for r in await conn.fetch("SELECT endpoint, params FROM finedge_plan WHERE path = '/stock-search'")}
        assert got == {("stock-search:sector", "Banks"), ("stock-search:industry", "Private Banks")}
        assert await fc.plan_classifications(conn, TODAY) == 0                                         # weekly


async def test_nifty_500_and_followed_companies_go_before_the_rest_statements_first(store):  # noqa: F811
    """22 Dec 2026 (for #899, the coordinator): so whatever is not captured by 26 Dec 23:59 IST is the least valuable, the NIFTY 500 and every
    company a member follows or has opened (user_companies) go before the rest (lane 1, after the verification set), each by tier (statements and
    quarters first), then by size. Nothing is skipped."""
    await _reset(store)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM index_members WHERE index_code = 'NIFTY500'")
        await conn.execute("INSERT INTO index_members (index_code, symbol) VALUES ('NIFTY500', 'BIGCO') ON CONFLICT DO NOTHING")
        uid = await conn.fetchval("SELECT id FROM users WHERE email = 'lane@example.com'") or \
            await conn.fetchval("INSERT INTO users (email, password_hash) VALUES ('lane@example.com', 'x') RETURNING id")
        await conn.execute("INSERT INTO user_companies (user_id, symbol) VALUES ($1, 'FOLLOWED') ON CONFLICT DO NOTHING", uid)
        rows = fc.company_rows("BIGCO", 1, TODAY) + fc.company_rows("SMALLCO", 2, TODAY) + fc.company_rows("FOLLOWED", 3, TODAY)
        await fc.insert_rows(conn, rows)
        await fc.mark_verification(conn)
        lane = {(r["symbol"], r["endpoint"]): r["lane"] for r in await conn.fetch("SELECT symbol, endpoint, lane FROM finedge_plan")}
        assert lane[("BIGCO", "dividend")] == 1 and lane[("FOLLOWED", "financials:pl:quarterly")] == 1 and lane[("SMALLCO", "financials:pl:quarterly")] == 2
        assert lane[("BIGCO", "ratios:pr")] == 0                                             # the verification set keeps lane 0
        seen = []
        while True:
            c = await fc._claim(conn)
            if c is None:
                break
            seen.append((c["symbol"], c["tier"]))
            await conn.execute("UPDATE finedge_plan SET state = 'ok' WHERE req_key = $1", c["req_key"])
        first_small = next(i for i, (s, _) in enumerate(seen) if s == "SMALLCO")
        assert all(s != "SMALLCO" for s, _ in seen[:first_small]) and all(s == "SMALLCO" for s, _ in seen[first_small:])
        top = [t for s, t in seen[:first_small] if s in ("BIGCO", "FOLLOWED")]
        assert top[:5] == sorted(top[:5]) and len(seen) == len({r["req_key"] for r in rows})                                # nothing skipped
        await conn.execute("DELETE FROM user_companies WHERE user_id = $1", uid)


async def test_the_progress_line_projects_the_finish_at_the_last_hours_rate(store):  # noqa: F811
    """22 Dec 2026 (for #899, the coordinator): /api/jobs/finedge-capture shows the pending requests, those finished in the last hour and the
    finish projected at that rate against the end of FinEdge's access (finedge_end.py)."""
    from datetime import datetime as dt, timezone as tz
    await _reset(store)
    async with store.pool.acquire() as conn:
        rows = fc.company_rows("TCS", 1, TODAY)
        await fc.insert_rows(conn, rows)
        keys = [r["req_key"] for r in rows]
        now = dt(2026, 12, 22, 20, 0, tzinfo=tz.utc)
        await conn.execute("UPDATE finedge_plan SET state = 'ok', done_at = $2 WHERE req_key = ANY($1::text[])", keys[:10], now - timedelta(minutes=30))
        await conn.execute("UPDATE finedge_plan SET state = 'ok', done_at = $2 WHERE req_key = ANY($1::text[])", keys[10:15], now - timedelta(hours=3))
        pending = await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE state = 'pending'")
        p = await fc.progress_line(conn, pending, now)
        assert p["doneLastHour"] == 10 and p["pending"] == pending
        assert p["projectedFinish"] == (now + timedelta(hours=pending / 10)).isoformat(timespec="minutes")
        assert p["finedgeEnds"] == "2027-01-22T23:59:00+05:30" and p["onTrack"] == (now + timedelta(hours=pending / 10) <= dt.fromisoformat(p["finedgeEnds"]))
        idle = await fc.progress_line(conn, pending, now + timedelta(hours=5))
        assert idle["doneLastHour"] == 0 and idle["projectedFinish"] is None and idle["onTrack"] is None   # nothing in the last hour: no guess
        assert "progress" in await fc.report(conn)
