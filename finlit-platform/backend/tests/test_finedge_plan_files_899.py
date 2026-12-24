"""#899 (23 Dec 2026): FinEdge's renewed end. The capture's own stop, the plan files, the interim and the final export, the requests asked again."""
import asyncio
import gzip
import hashlib
import json
from datetime import date, datetime, timedelta

import httpx
import pytest

from finlit import finedge_ask_again as aa
from finlit import finedge_capture as fc
from finlit import finedge_end
from finlit.flows import get_meta, set_meta
from test_finedge_capture import KEY, TODAY, _client, _reset, _stats, _symbols_and_fixtures
from test_integration import store  # noqa: F401

pytestmark = pytest.mark.integration
ROOMY = lambda: {"total": 10**12, "used": 10**11, "free": 9 * 10**11}   # noqa: E731


def _year(ep, sym, a, b, basis=None, **meta):
    path = f"/{ep}/{sym}"
    return fc._row(5, 1, ep, path, {"from": str(a), "to": str(b), **({"statement_type": basis} if basis else {})}, sym, basis, volatile=True,
                   meta={"split": True, "fmt": "year", "from_key": "from", "to_key": "to", **meta})


async def _set(conn, row, state, status=None, reason=None, **cols):
    await conn.execute("UPDATE finedge_plan SET state = $2, last_status = $3, reason = $4, recheck = $5, done_at = now() WHERE req_key = $1",
                       row["req_key"], state, status, reason, cols.get("recheck", False))


async def _six_tiers(conn):
    """Every state in the plan: tier 0 to 5 with an answer each; tier 2 with a refresh waiting; tier 3 with a request never asked."""
    rows = [fc._row(t, 1, f"ep{t}", f"/ep{t}", {"b": "2", "a": str(t)}, "A", "c" if t == 2 else None) for t in range(6)]
    extra = [fc._row(1, 2, "ep1", "/ep1", {"x": "empty"}, "A"), fc._row(1, 2, "ep1", "/ep1", {"x": "failed"}, "A"), fc._row(1, 2, "ep1", "/ep1", {"x": "split"}, "A"),
             fc._row(2, 2, "ep2", "/ep2", {"x": "refresh"}, "A", "s"), fc._row(3, 2, "ep3", "/ep3", {"x": "first"}, "A")]
    await fc.insert_rows(conn, rows + extra)
    for r in rows:
        await fc.store_answer(conn, r, 200, json.dumps({"rows": [r["req_key"]]}).encode(), "capture")
        await _set(conn, r, "ok", 200)
    await fc.store_answer(conn, extra[3], 200, b'{"rows": [1]}', "capture")
    await _set(conn, extra[0], "empty", 404, "404 not found")
    await _set(conn, extra[1], "failed", 400, "HTTP 400: réfusé")
    await _set(conn, extra[2], "split", 400, "asked again")
    await _set(conn, extra[3], "pending", 200, None, recheck=True)
    return rows + extra


def _manifest(out, tier):
    return json.loads(max(out.glob(f"manifest_tier{tier}_*.json"), key=lambda p: p.name).read_text())


# ------------------------------------------------------------------------------------------------ plan files
async def test_every_manifest_names_a_plan_file_with_one_line_for_every_request(store, tmp_path):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        await _six_tiers(conn)
    res = await fc.export(store, str(tmp_path), disk_bytes=ROOMY)
    assert [w["tier"] for w in res["written"]] == [0, 1, 2, 4, 5]                    # the job's own export: tier 3 still has a request to capture
    m = _manifest(tmp_path, 1)
    assert {"tier", "created_at", "files", "lines", "expected", "finished", "countsMatch", "sourceHosts", "finedge_mode_left_at", "finedge_served_until"} <= set(m)
    assert m["finished"] is True and m["countsMatch"] is True and not {"final", "partial", "byEndpoint"} & set(m)
    (pf,) = m["planFiles"]
    assert set(pf) == {"file", "lines", "sha256", "bytes"} and pf["file"] == f"finedge_plan_tier1_{m['stamp']}.ndjson.gz"
    raw = (tmp_path / pf["file"]).read_bytes()
    assert pf["sha256"] == hashlib.sha256(raw).hexdigest() and pf["bytes"] == len(raw)
    lines = [json.loads(x) for x in gzip.decompress(raw).decode("utf-8").splitlines()]
    assert len(lines) == pf["lines"] == 4 and len({x["req_key"] for x in lines}) == 4
    assert all(set(x) == {"req_key", "endpoint", "basis", "state", "reason"} for x in lines)
    by = {x["state"]: x for x in lines}
    assert set(by) == {"ok", "empty", "failed", "split"}
    assert by["ok"]["reason"] == "" and by["empty"]["reason"] == "404 not found" and by["failed"]["reason"] == "HTTP 400: réfusé" and by["ok"]["basis"] is None
    answer = json.loads(gzip.decompress((tmp_path / m["files"][0]["file"]).read_bytes()).decode().splitlines()[0])
    assert by["ok"]["req_key"] == answer["req_key"] == "/ep1?a=1&b=2"                # byte for byte the answers' own key, params sorted
    two = _manifest(tmp_path, 2)                                                    # a refresh waiting does not unfinish a tier (as before), and the plan says so
    lines = [json.loads(x) for x in gzip.decompress((tmp_path / two["planFiles"][0]["file"]).read_bytes()).decode().splitlines()]
    assert two["finished"] is True and sorted((x["state"], x["basis"]) for x in lines) == [("ok", "c"), ("pending", "s")]
    mtime = (tmp_path / two["planFiles"][0]["file"]).stat().st_mtime
    assert mtime <= (tmp_path / f"manifest_tier2_{two['stamp']}.json").stat().st_mtime   # the uploader refuses a file newer than its manifest


async def test_the_plan_is_of_the_same_moment_as_the_answers_and_a_run_without_one_starts_again(store, tmp_path):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        rows = [fc._row(1, i, "e", f"/e/{i}", {}, "A") for i in range(3)]
        await fc.insert_rows(conn, rows)
        for r in rows[:2]:
            await fc.store_answer(conn, r, 200, json.dumps([r["req_key"]]).encode(), "capture")
            await _set(conn, r, "ok", 200)
        await _set(conn, rows[2], "empty", 404, "404 not found")
    disk = iter([ROOMY(), {"total": 100, "used": 90, "free": 10}])                   # the snapshot is taken, then there is no room for the answers
    res = await fc.export(store, str(tmp_path), disk_bytes=lambda: next(disk))
    assert res["status"] == "disk" and list(tmp_path.glob("finedge_plan_tier1_*")) and not list(tmp_path.glob("manifest_*"))
    async with store.pool.acquire() as conn:                                        # a new answer after the snapshot: neither in the parts nor in the plan
        await fc.store_answer(conn, rows[2], 200, b"[1]", "capture")
        await _set(conn, rows[2], "ok", 200)
    await fc.export(store, str(tmp_path), disk_bytes=ROOMY)
    m = _manifest(tmp_path, 1)
    states = [json.loads(x)["state"] for x in gzip.decompress((tmp_path / m["planFiles"][0]["file"]).read_bytes()).decode().splitlines()]
    assert m["lines"] == m["expected"] == 2 and sorted(states) == ["empty", "ok", "ok"] and m["plan"] == {"ok": 2, "empty": 1}
    # half-way from before the deploy (no plan recorded): started again from a new snapshot, its own unnamed part removed
    (tmp_path / "finedge_tier1_p001_OLD.ndjson.gz").write_bytes(b"x")
    async with store.pool.acquire() as conn:
        await set_meta(conn, fc.META_EXPORT_RUN, {"1": {"stamp": "OLD", "max_id": 1, "expected": 9, "last_id": 1, "lines": 1, "finished": False,
                                                       "parts": [{"file": "finedge_tier1_p001_OLD.ndjson.gz", "lines": 1, "sha256": "", "bytes": 1}]}})
    await fc.export(store, str(tmp_path), disk_bytes=ROOMY)
    m = _manifest(tmp_path, 1)
    assert m["stamp"] == "OLD" and m["lines"] == m["expected"] == 3 and m["planFiles"][0]["lines"] == 3


# ------------------------------------------------------------------------------------------------ interim, forced, final, prune
async def test_all_six_tiers_can_be_forced_out_now_and_an_unfinished_one_says_so(store, tmp_path):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        await _six_tiers(conn)
    await fc.export(store, str(tmp_path), disk_bytes=ROOMY)
    full0 = _manifest(tmp_path, 0)["stamp"]
    assert await fc.export_due(store) is False                                      # nothing new: --if-due would write nothing
    async with store.pool.acquire() as conn:
        before = await conn.fetch("SELECT req_key, state, recheck FROM finedge_plan ORDER BY req_key")
    preview = await fc.export_preview(store, range(6))
    assert "tier 3" in preview[3] and "interim" in preview[3] and "complete" in preview[0] and preview[-1].startswith("dry run")
    await asyncio.sleep(1.1)                                                        # a stamp is to the second
    res = await fc.export(store, str(tmp_path), disk_bytes=ROOMY, force=range(6))
    assert [w["tier"] for w in res["written"]] == [0, 1, 2, 3, 4, 5] and [w["tier"] for w in res["written"] if w.get("interim")] == [3]
    m = _manifest(tmp_path, 3)
    # what upload.py@9 and the platform's loader take: partial true, finished false, expected set, lines = expected, countsMatch true
    assert m["partial"] is True and m["finished"] is False and m["countsMatch"] is True and m["lines"] == m["expected"] == 1
    assert m["pendingAtExport"] == 1 and m["leftToCapture"] == 1 and "final" not in m and m["planFiles"][0]["lines"] == 2
    assert _manifest(tmp_path, 2)["finished"] is True and "partial" not in _manifest(tmp_path, 2)
    assert _manifest(tmp_path, 0)["stamp"] > full0 and len(list(tmp_path.glob("*_tier0_*"))) == 3   # the superseded export went, its plan file too
    async with store.pool.acquire() as conn:
        assert before == await conn.fetch("SELECT req_key, state, recheck FROM finedge_plan ORDER BY req_key")   # no row was touched
        ex = await get_meta(conn, fc.META_EXPORT)
        assert "3" in ex["interim"] and "3" not in ex["tiers"]
        r = await conn.fetchrow("SELECT req_key FROM finedge_plan WHERE tier = 3 AND state = 'pending'")
        await conn.execute("UPDATE finedge_plan SET state = 'empty' WHERE req_key = $1", r["req_key"])
        assert await fc._due_tiers(conn, ex) == [3]                                 # the complete export is still due after the interim one


async def test_a_final_export_is_explicit_and_refuses_a_tier_with_anything_pending(store, tmp_path):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        await _six_tiers(conn)
    res = await fc.export(store, str(tmp_path), disk_bytes=ROOMY, force=range(6), final=True)
    assert res["status"] == "refused" and [x["tier"] for x in res["refused"]] == [2, 3]          # a waiting refresh counts too
    assert [w["tier"] for w in res["written"]] == [0, 1, 4, 5] and all(w["final"] for w in res["written"])
    assert _manifest(tmp_path, 0)["final"] is True and not list(tmp_path.glob("*tier2_*")) and not list(tmp_path.glob("*tier3_*"))
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE finedge_plan SET state = 'empty', recheck = false WHERE state = 'pending'")
    res = await fc.export(store, str(tmp_path), disk_bytes=ROOMY, force=[2, 3], final=True)
    assert res["status"] == "done" and _manifest(tmp_path, 3)["final"] is True and _manifest(tmp_path, 3)["finished"] is True


async def test_one_export_at_a_time(store, tmp_path):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        await conn.execute("SELECT pg_advisory_lock(hashtext($1))", fc.EXPORT_LOCK)
        try:
            assert (await fc.export(store, str(tmp_path), force=[0]))["status"] == "busy"
        finally:
            await conn.execute("SELECT pg_advisory_unlock(hashtext($1))", fc.EXPORT_LOCK)


async def test_an_interim_export_never_removes_a_complete_one(tmp_path):
    def put(stamp, partial):
        (tmp_path / f"manifest_tier1_{stamp}.json").write_text(json.dumps({"partial": True, "finished": False} if partial else {"finished": True}))
        for n in (f"finedge_tier1_p001_{stamp}.ndjson.gz", f"finedge_plan_tier1_{stamp}.ndjson.gz"):
            (tmp_path / n).write_bytes(b"x")
    stamps = lambda: sorted(p.name.split("_")[-1][:-5] for p in tmp_path.glob("manifest_tier1_*"))   # noqa: E731
    put("20261217T000000Z", False), put("20261223T000000Z", True), put("20261224T000000Z", True)
    fc._prune_exports(tmp_path)
    assert stamps() == ["20261217T000000Z", "20261224T000000Z"] and len(list(tmp_path.glob("finedge_plan_*"))) == 2
    put("20261230T000000Z", False)
    fc._prune_exports(tmp_path)
    assert stamps() == ["20261230T000000Z"] and len(list(tmp_path.iterdir())) == 3


# ------------------------------------------------------------------------------------------------ the capture's own end
async def test_no_request_goes_out_from_2330_ist_on_the_last_day(store, monkeypatch):  # noqa: F811
    await _reset(store)
    monkeypatch.setattr(fc, "CAPTURE_STOPS_AT", finedge_end.CAPTURE_STOPS_AT)
    assert finedge_end.CAPTURE_STOPS_AT == datetime(2027, 1, 22, 23, 30, tzinfo=fc.IST) < finedge_end.ENDS_AT
    handler, tokens = _symbols_and_fixtures()
    async with store.pool.acquire() as conn:
        await set_meta(conn, fc.META_KEY, {"at": "2026-12-01T00:00:00+00:00", "status": 401})    # not even the check of a refused key
    async with _client(handler) as client:
        for at in (datetime(2027, 1, 22, 23, 29, tzinfo=fc.IST), datetime(2027, 1, 23, 9, 0, tzinfo=fc.IST)):
            res = await fc.run(store, client, max_minutes=5, today=TODAY, interval=0, disk=lambda: 40.0, now_ist=lambda a=at: a)
            assert res["status"] == "capture-over" and "22 Jan 2027" in res["stop"] and tokens == [] and fc.plan_ended(res) is None
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM flows_meta WHERE key = $1", fc.META_KEY)
        # a run begun 23:20 with a 50-minute box: the clock moves a minute a request, and the last one starts before 23:28:30
        t0, clock = datetime(2027, 1, 22, 23, 20, tzinfo=fc.IST), {"s": 0.0}

        async def sleep(s):
            clock["s"] += s
        fetch = fc._fetch

        async def slow(client, row):
            clock["s"] += 60
            return await fetch(client, row)
        monkeypatch.setattr(fc, "_fetch", slow)
        res = await fc.run(store, client, max_minutes=50, today=TODAY, interval=0, disk=lambda: 40.0, inflight=1, clock=lambda: clock["s"], sleep=sleep,
                           now_ist=lambda: t0 + timedelta(seconds=clock["s"]))
    assert res["stop"].startswith("time is up") and 2 <= len(tokens) <= 11 and clock["s"] <= 600
    monkeypatch.setattr(fc, "CAPTURE_STOPS_AT", datetime.now(fc.IST))
    assert await fc.has_work(store) is False                                        # requests are waiting, and the job stays quiet


async def test_the_second_final_pass_takes_only_what_fits_prices_first(store, monkeypatch):  # noqa: F811
    await _reset(store)
    monkeypatch.setattr(fc, "FINAL_EARLIEST", datetime(2027, 1, 17, tzinfo=fc.IST))
    monkeypatch.setattr(fc, "CAPTURE_STOPS_AT", finedge_end.CAPTURE_STOPS_AT)
    now = datetime(2027, 1, 19, 20, 0, tzinfo=fc.IST)                               # 3.15 days left
    rows = [fc._row(1, i, "shareholdings:summary", f"/shareholdings/summary/S{i}", {}, f"S{i}") for i in range(5)] + [_year("daily-quotes", "Z", 2023, 2027)]
    async with store.pool.acquire() as conn:
        await fc.insert_rows(conn, rows)
        for r in rows:
            await _set(conn, r, "ok", 200)
        await set_meta(conn, fc.META_FINAL, {"at": "2026-12-15T06:55:53+05:30", "picked": 237203, "same": 1, "changed": 2, "unanswered": 3})
        await set_meta(conn, fc.META_DAILY, {"2027-01-18": {"calls": 0}})
        assert await fc.start_final_pass(conn, now) is None                          # no room: not recorded, looked at again the next run
        assert (await get_meta(conn, fc.META_FINAL))["picked"] == 237203
        await set_meta(conn, fc.META_DAILY, {"2027-01-18": {"calls": 7}})             # one call a day on average: 3.15 * 0.8 = 2 fit
        assert await fc.start_final_pass(conn, now) == 2
        m = await get_meta(conn, fc.META_FINAL)
        assert m["leftOut"] == 4 and m["previous"]["picked"] == 237203
        assert await conn.fetchval("SELECT recheck FROM finedge_plan WHERE endpoint = 'daily-quotes'") is True
        assert await fc.start_final_pass(conn, now) is None                          # once
        assert await fc.start_recheck(conn, now) is None                             # and no weekly re-check on top


# ------------------------------------------------------------------------------------------------ asked again
def test_the_fixed_requests_are_exactly_the_ones_asked_for():
    w = aa.fixed_rows("transcripts")
    assert len(w) == len({r["req_key"] for r in w}) == 100
    assert w[-1]["req_key"] == "/investor-call-transcripts?from_date=2024-01-01&to_date=2024-01-07"
    assert w[0]["req_key"] == "/investor-call-transcripts?from_date=2025-11-24&to_date=2025-11-30"
    assert all(date.fromisoformat(r["params"]["from_date"]).weekday() == 0 and r["tier"] == 0 for r in w)
    # the same requests the plan itself makes, so none is ever held under a second key
    assert {r["req_key"] for r in fc.market_rows(date(2025, 11, 30)) if r["endpoint"] == "investor-call-transcripts"} <= {r["req_key"] for r in w} | {
        r["req_key"] for r in fc.week_rows(0, 0, "investor-call-transcripts", "/investor-call-transcripts", date(2024, 1, 1), date(2025, 11, 30))}
    (b,) = aa.fixed_rows("corporate-actions")
    assert b["req_key"] == "/corporate-actions/all?from_date=1990-01-01&symbol=530977&to_date=2027-12-31" and b["tier"] == 3
    assert b["req_key"] in {r["req_key"] for r in fc.company_rows("530977", 9, date(2026, 12, 23))}


async def _gap_plan(conn):
    rows = {"held": _year("daily-quotes", "A", 2014, 2016), "gap": _year("daily-quotes", "A", 2017, 2017), "before": _year("daily-quotes", "A", 2013, 2013),
            "never": _year("daily-quotes", "A", 2018, 2018), "wide": _year("daily-quotes", "A", 2019, 2020),
            "other": _year("daily-quotes", "B", 2017, 2017),
            "cheld": _year("daily-price-ratios", "A", 2018, 2018, "c"), "cgap": _year("daily-price-ratios", "A", 2019, 2019, "c"),
            "sgap": _year("daily-price-ratios", "A", 2019, 2019, "s"), "limit": fc._row(4, 1, "quote", "/quote", {"symbol": "A"}, "A"),
            "broken": fc._row(4, 1, "quote", "/quote", {"symbol": "B"}, "B")}
    await fc.insert_rows(conn, rows.values())
    for k, p in (("held", "2015-03-02"), ("cheld", "2018-01-02")):
        await fc.store_answer(conn, rows[k], 200, json.dumps({"price": [{"date": p, "close": 1}]}).encode(), "capture")
        await _set(conn, rows[k], "ok", 200)
    for k in ("gap", "before", "wide", "other", "cgap", "sgap"):
        await _set(conn, rows[k], "empty", 400, fc.BEYOND_HISTORY.format(floor=2013))
    await _set(conn, rows["never"], "empty", None, fc.BEYOND_HISTORY.format(floor=2013))      # closed without asking: not a refusal
    await _set(conn, rows["limit"], "failed", 429, "HTTP 429 (busy) 12 times in a row")
    await _set(conn, rows["broken"], "failed", 400, "HTTP 400: unknown symbol")
    return rows


async def test_asked_again_marks_exactly_the_chosen_requests_once_and_a_dry_run_changes_nothing(store):  # noqa: F811
    await _reset(store)
    snap = "SELECT req_key, state, recheck, lane, meta FROM finedge_plan ORDER BY req_key"
    async with store.pool.acquire() as conn:
        rows = await _gap_plan(conn)
        weeks = aa.fixed_rows("transcripts")
        await fc.insert_rows(conn, weeks[:3])
        await _set(conn, weeks[0], "ok", 200)
        await _set(conn, weeks[1], "empty", 400, "older than FinEdge keeps")
        before, raw = await conn.fetch(snap), await conn.fetchval("SELECT count(*) FROM finedge_raw")
        await conn.execute("DELETE FROM finedge_plan WHERE req_key = $1", aa.fixed_rows("corporate-actions")[0]["req_key"])
    dry = await aa.ask_again(store, aa.SETS)
    async with store.pool.acquire() as conn:
        assert await conn.fetch(snap) == before
    assert dry["transcripts"] == {"requests": 100, "newToPlan": 97, "backToPending": 2, "fromState": {"ok": 1, "empty": 1}, "alreadyWaiting": 1,
                                  "askedAgainBefore": 0, "platformMode": 0}
    assert dry["corporate-actions"]["newToPlan"] == 1 and dry["limits"]["requests"] == 1 and dry["price-gaps"]["backToPending"] == 2
    text = "\n".join(aa.lines(dry, False))
    assert "dry run" in text and "530977" not in text and "/" not in text            # counts only
    done = await aa.ask_again(store, aa.SETS, apply=True)
    assert done == dry
    async with store.pool.acquire() as conn:
        front = {r["req_key"]: r["recheck"] for r in await conn.fetch("SELECT req_key, recheck FROM finedge_plan WHERE state = 'pending' AND lane = $1", fc.REASK_LANE)}
        assert len(front) == 104 and rows["gap"]["req_key"] in front and rows["cgap"]["req_key"] in front and rows["limit"]["req_key"] in front
        assert front[weeks[0]["req_key"]] is True and front[weeks[1]["req_key"]] is False     # a held answer is a refresh, the rest as new
        assert await conn.fetchval("SELECT count(*) FROM finedge_raw") == raw
        await conn.execute("INSERT INTO finedge_plan (req_key, tier, rank, endpoint, path, params, meta, lane) VALUES ('/z?', 0, 0, 'z', '/z', '{}', '{}', 0)")
        await fc.mark_verification(conn, fc.FINAL_PRICES_FROM)                       # every run sets the lanes again: these stay first
        claimed = {(await fc._claim(conn))["req_key"] for _ in range(104)}
        assert claimed == set(front)
        assert (await fc._claim(conn))["req_key"] == "/z?"
        row = {**weeks[1], "attempts": 1, "recheck": False}
        await fc.handle(conn, row, 200, b'[{"date": "2025-01-01"}]', TODAY, _stats())
        r = await conn.fetchrow("SELECT state, meta ? 'reask' AS f, meta ? 'reasked' AS d FROM finedge_plan WHERE req_key = $1", row["req_key"])
        assert (r["state"], r["f"], r["d"]) == ("ok", False, True)
    again = await aa.ask_again(store, ["transcripts"], apply=True)
    assert again["transcripts"]["askedAgainBefore"] == 1 and again["transcripts"]["backToPending"] == 0      # asked once, not twice
    assert (await aa.ask_again(store, ["transcripts"], again=True))["transcripts"]["backToPending"] == 1


async def test_a_price_year_refused_again_keeps_its_true_reason(store):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        rows = await _gap_plan(conn)
    await aa.ask_again(store, ["price-gaps"], apply=True)
    async with store.pool.acquire() as conn:
        await fc.replan_from_year(conn)                                              # never closed unasked by the run's own re-plan
        row = await fc._claim(conn)
        assert row["req_key"] in (rows["gap"]["req_key"], rows["cgap"]["req_key"])
        assert await fc.handle(conn, row, 400, b'{"message": "invalid from year"}', TODAY, _stats()) == "empty"
        reason = await conn.fetchval("SELECT reason FROM finedge_plan WHERE req_key = $1", row["req_key"])
    assert fc.REFUSED_AGAIN in reason and "beyond" not in reason and fc._reason_kind("empty", reason).startswith("refused twice")


async def test_the_key_check_makes_one_call_and_never_shows_the_key():
    seen = []

    def handler(request):
        seen.append(request.url.path)
        return httpx.Response(200, json=[])
    async with _client(handler) as client:
        res = await aa.key_check(client)
    assert res == {"status": 200} and len(seen) == 1 and KEY not in aa.key_line(200)
    assert "works" in aa.key_line(200) and "refuses" in aa.key_line(402) and "no answer" in aa.key_line(None)


@pytest.mark.parametrize("argv", [["finedge-ask-again", "all"], ["finedge-ask-again", "all", "--dry-run", "--apply"], ["finedge-ask-again", "everything", "--apply"],
                                  ["export-finedge-capture", "--tier", "6"]])
async def test_the_commands_refuse_an_unclear_request(argv, capsys):
    from finlit import worker
    with pytest.raises(SystemExit) as e:
        await worker.main(argv)
    assert e.value.code == 2 and "usage" in capsys.readouterr().err


async def test_a_held_price_year_that_waits_for_its_refresh_still_counts_as_held(store):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        rows = await _gap_plan(conn)
        await conn.execute("UPDATE finedge_plan SET state = 'pending', recheck = true WHERE req_key = $1", rows["held"]["req_key"])
        assert await aa._price_gaps(conn) == sorted([rows["gap"]["req_key"], rows["cgap"]["req_key"]])


@pytest.mark.parametrize("argv, limit", [(["finedge-ask-again", "all", "--dry-run"], 300), (["finedge-ask-again", "transcripts", "--apply"], 300),
                                         (["export-finedge-capture", "--all-tiers"], 300), (["export-finedge-capture", "--all-tiers", "--final", "--dry-run"], 300),
                                         (["finedge-key-check"], 10)])
async def test_the_commands_run_by_hand_get_their_own_statement_limit(monkeypatch, argv, limit):
    from finlit import store as S, worker
    from test_integration import make_settings
    monkeypatch.delenv("FINLIT_DB_COMMAND_TIMEOUT", raising=False)
    monkeypatch.delenv("FINLIT_JOB_NAME", raising=False)
    seen = []

    class Stop(Exception):
        pass

    async def connect(cls, settings=None, migrate=False, by_hand_timeout=None, **kw):
        seen.append(S.command_timeout(by_hand_timeout))
        raise Stop
    monkeypatch.setattr(S.Store, "connect", classmethod(connect))
    with pytest.raises(Stop):
        await worker.main(argv, settings=make_settings())
    assert seen == [limit]
