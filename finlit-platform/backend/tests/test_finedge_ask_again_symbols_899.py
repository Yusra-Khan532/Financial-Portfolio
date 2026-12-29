"""24 Dec 2026 (for #899; the coordinator, after A12b's #2498 live check): JWL and TITAGARH still read "no shareholding filing" after the capture
fallback went live, so the capture holds no answered shareholding pattern for them, while the capture's shareholding tier says nothing is pending.
The operator's ask-again (finedge_ask_again.py) only knew four fixed sets, so a named company could not be asked again through the capture's normal
path. The `symbols` set does that: the chosen companies' requests whose endpoint matches a pattern (`shareholdings:%`) are put back to pending once,
first in the queue (REASK_LANE), asked at the capture's normal pace; a request the plan never held is added. Like every set: a dry run by default,
no FinEdge call, nothing in finedge_raw written, asked once unless --again. And an answer the shareholding read cannot use is no longer dropped
in silence: it is logged with the company and the error."""
import gzip
import hashlib
import json
import logging
from datetime import datetime

import pytest

from finlit import finedge_ask_again as aa
from finlit import finedge_capture as fc
from finlit import holdings_screen as H
from test_finedge_capture import _reset
from test_finedge_plan_files_899 import _set
from test_integration import store  # noqa: F401



def test_the_named_rows_are_exactly_the_plans_own_requests_for_the_pattern():
    from datetime import date
    rows = aa.named_rows(["jwl", " TITAGARH "], "shareholdings:%", date(2026, 12, 24))
    plan = {r["req_key"] for s in ("JWL", "TITAGARH") for r in fc.company_rows(s, 0, date(2026, 12, 24)) if r["endpoint"].startswith("shareholdings:")}
    assert {r["req_key"] for r in rows} == plan and len(rows) == 10                  # pattern, summary, distribution, declaration, ownership-current
    assert {r["symbol"] for r in rows} == {"JWL", "TITAGARH"} and all(r["tier"] == 1 for r in rows)
    assert {r["endpoint"] for r in aa.named_rows(["JWL"], "shareholdings:pattern", date(2026, 12, 24))} == {"shareholdings:pattern"}


@pytest.mark.parametrize("symbols, pattern", [([], "shareholdings:%"), (["JWL"], ""), (["JWL"], "nothing:%"), (["JW L"], "shareholdings:%"),
                                              (["JWL;DROP"], "shareholdings:%"), ([f"S{i}" for i in range(51)], "shareholdings:%")])
def test_an_unclear_choice_is_refused(symbols, pattern):
    from datetime import date
    with pytest.raises(ValueError):
        aa.named_rows(symbols, pattern, date(2026, 12, 24))


def test_all_never_includes_the_named_set():
    assert aa.NAMED not in aa.SETS


@pytest.mark.integration
async def test_the_named_companies_are_asked_again_once_first_and_a_dry_run_changes_nothing(store):  # noqa: F811
    from datetime import date
    await _reset(store)
    today = date(2026, 12, 24)
    jwl = {r["endpoint"]: r for r in fc.company_rows("JWL", 7, today)}
    other = {r["endpoint"]: r for r in fc.company_rows("ORIRAIL", 8, today)}
    snap = "SELECT req_key, state, recheck, lane, meta FROM finedge_plan ORDER BY req_key"
    async with store.pool.acquire() as conn:
        await fc.insert_rows(conn, [jwl["shareholdings:pattern"], jwl["shareholdings:summary"], jwl["financials:pl:annual"] if "financials:pl:annual" in jwl
                                    else next(r for r in jwl.values() if r["tier"] == 2), other["shareholdings:pattern"]])
        await _set(conn, jwl["shareholdings:pattern"], "empty", 404, "404 not found")
        await _set(conn, jwl["shareholdings:summary"], "ok", 200)
        await _set(conn, other["shareholdings:pattern"], "empty", 404, "404 not found")
        before, raw = await conn.fetch(snap), await conn.fetchval("SELECT count(*) FROM finedge_raw")
    dry = await aa.ask_again(store, [aa.NAMED], symbols=["JWL"], endpoint="shareholdings:%")
    async with store.pool.acquire() as conn:
        assert await conn.fetch(snap) == before
    # 5 shareholding requests for JWL: 2 held (one empty, one answered), 3 the plan never had
    assert dry[aa.NAMED] == {"requests": 5, "newToPlan": 3, "backToPending": 2, "fromState": {"empty": 1, "ok": 1}, "alreadyWaiting": 0,
                             "askedAgainBefore": 0, "platformMode": 0}
    assert "JWL" not in "\n".join(aa.lines(dry, False))                               # counts only, as every set
    done = await aa.ask_again(store, [aa.NAMED], apply=True, symbols=["JWL"], endpoint="shareholdings:%")
    assert done == dry
    async with store.pool.acquire() as conn:
        front = {r["req_key"]: r["recheck"] for r in await conn.fetch("SELECT req_key, recheck FROM finedge_plan WHERE state = 'pending' AND lane = $1", fc.REASK_LANE)}
        assert set(front) == {r["req_key"] for e, r in jwl.items() if e.startswith("shareholdings:")}
        assert front[jwl["shareholdings:summary"]["req_key"]] is True and front[jwl["shareholdings:pattern"]["req_key"]] is False   # held: a refresh
        assert await conn.fetchval("SELECT state FROM finedge_plan WHERE req_key = $1", other["shareholdings:pattern"]["req_key"]) == "empty"     # not chosen
        assert await conn.fetchval("SELECT count(*) FROM finedge_raw") == raw      # nothing written there
        await fc.mark_verification(conn, fc.FINAL_PRICES_FROM)                   # every run sets the lanes again: these stay first
        claimed = {(await fc._claim(conn))["req_key"] for _ in range(5)}
        assert claimed == set(front)
    again = await aa.ask_again(store, [aa.NAMED], apply=True, symbols=["JWL"], endpoint="shareholdings:%")
    assert again[aa.NAMED]["askedAgainBefore"] == 0 and again[aa.NAMED]["alreadyWaiting"] == 5     # still waiting: only left at the front


@pytest.mark.parametrize("argv", [["finedge-ask-again", "symbols", "--dry-run"], ["finedge-ask-again", "symbols", "--dry-run", "--symbols", "JWL"],
                                  ["finedge-ask-again", "symbols", "--dry-run", "--endpoint", "shareholdings:%"],
                                  ["finedge-ask-again", "all", "--dry-run", "--symbols", "JWL", "--endpoint", "shareholdings:%"]])
async def test_the_command_refuses_a_named_set_without_its_choice(argv, capsys):
    from finlit import worker
    with pytest.raises(SystemExit) as e:
        await worker.main(argv)
    assert e.value.code == 2 and "usage" in capsys.readouterr().err


# ------------------------------------------------------------------------------------------------ an unreadable capture is never silent
@pytest.mark.integration
async def test_an_answer_the_shareholding_read_cannot_use_is_logged_with_the_company(store, caplog):  # noqa: F811
    async def put(conn, sym, raw):
        await conn.execute("INSERT INTO finedge_raw (req_key, endpoint, path, params, symbol, http_status, bytes, sha256, body_gz, rows) "
                           "VALUES ($1, 'shareholdings:pattern', $2, '{}'::jsonb, $3, 200, $4, $5, $6, 3)",
                           f"zz|{sym}|pattern", f"/shareholdings/pattern/{sym}", sym, len(raw), hashlib.sha256(raw).hexdigest(), gzip.compress(raw))
    syms = ["ZZBAD", "ZZNOPER"]
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM finedge_raw WHERE symbol = ANY($1::text[])", syms)
        await put(conn, "ZZBAD", b"{not json")
        await put(conn, "ZZNOPER", json.dumps({"status": "Success", "weird": [1, 2, 3]}).encode())
        try:
            with caplog.at_level(logging.WARNING, logger="finlit.holdings_screen"):
                out = await H.captured_shareholding(conn, syms)
        finally:
            await conn.execute("DELETE FROM finedge_raw WHERE symbol = ANY($1::text[])", syms)
    assert out == {}                                                                  # still never used
    text = caplog.text
    assert "ZZBAD" in text and "ZZNOPER" in text and "unreadable" in text


# ------------------------------------------------------------------------------------------------ an answer with NaN is read
# 24 Dec 2026 (for #899, hardening): the capture stores and summarises an answer with Python's json, which reads NaN; the batch read used
# jsonx.loads, which refuses NaN and Infinity (as the earlier JSON library did), and the parser's float() kept a NaN as NaN and raised on "-". (JWL and TITAGARH,
# which first raised this, read correctly once #2498 went live: their answers carry no NaN.) Now the read parses as every other reader of
# finedge_raw does, and a NaN, an infinity or a value that is not a number is a missing figure, never a number and never a reason to drop a company.
NAN_PATTERN = ('{"stock_symbol": "ZZNAN", "status": "Success", "columns": ["Sep 2025", "Jun 2026", "Sep 2026"], "rows": ['
               '{"catagory": "Indian", "name": "Indian", "data": {"Sep 2025": 70.0, "Jun 2026": 70.0, "Sep 2026": 69.5}},'
               '{"catagory": "Foreign", "name": "Foreign", "data": {"Sep 2025": NaN, "Jun 2026": NaN, "Sep 2026": NaN}},'
               '{"catagory": "InstitutionsForeign", "name": "FII", "data": {"Sep 2025": 5.0, "Jun 2026": "-", "Sep 2026": 6.0}},'
               '{"catagory": "InstitutionsDomestic", "name": "DII", "data": {"Sep 2025": 4.0, "Jun 2026": 4.5, "Sep 2026": Infinity}},'
               '{"catagory": "NonInstitutions", "name": "Public", "data": {"Sep 2025": 21.0, "Jun 2026": 21.5, "Sep 2026": 20.0}}]}')


def test_a_nan_or_non_numeric_figure_is_missing_not_a_number():
    import json as std
    from finlit.normalize import ownership
    body = ownership.shareholding(std.loads(NAN_PATTERN))
    assert body["periods"] == ["Sep 2025", "Jun 2026", "Sep 2026"] and body["asOf"] == "Sep 2026" and body["comparedWith"] == "Sep 2025"
    assert body["series"]["promoters"] == [70.0, 70.0, 69.5]                         # the NaN of "Foreign" adds nothing
    assert body["series"]["fii"] == [5.0, None, 6.0] and body["series"]["dii"] == [4.0, 4.5, None]
    from finlit import jsonx
    jsonx.dumps(body)                                                                 # nothing non-finite left to write


@pytest.mark.integration
async def test_a_capture_and_a_final_answer_with_nan_are_read_and_the_newest_wins(store):  # noqa: F811
    async def put(conn, sym, raw, via, when):
        await conn.execute("INSERT INTO finedge_raw (req_key, endpoint, path, params, symbol, http_status, bytes, sha256, body_gz, rows, via, fetched_at) "
                           "VALUES ($1, 'shareholdings:pattern', $2, '{}'::jsonb, $3, 200, $4, $5, $6, 5, $7, $8)",
                           f"/shareholdings/pattern/{sym}?period=quarterly", f"/shareholdings/pattern/{sym}", sym, len(raw), hashlib.sha256(raw).hexdigest(),
                           gzip.compress(raw), via, datetime.fromisoformat(when))
    capture = NAN_PATTERN.replace('"Sep 2026": 69.5', '"Sep 2026": 68.0').encode()
    final = NAN_PATTERN.encode()
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM finedge_raw WHERE symbol = 'ZZNAN'")
        await put(conn, "ZZNAN", capture, "capture", "2026-11-30T02:13:54Z")
        await put(conn, "ZZNAN", final, "final", "2026-12-16T03:01:07Z")
        try:
            owns, _structs, _newest = await H.load_symbols(conn, ["ZZNAN"])
        finally:
            await conn.execute("DELETE FROM finedge_raw WHERE symbol = 'ZZNAN'")
    assert owns["ZZNAN"]["series"]["promoters"] == [70.0, 70.0, 69.5]                # the final pass's answer, the newest
    assert owns["ZZNAN"]["capturedAt"].startswith("2026-12-16")


@pytest.mark.integration
async def test_the_status_page_counts_the_captures_skipped_as_unreadable(store, monkeypatch):  # noqa: F811
    from datetime import datetime, timezone
    from finlit.jobs import status as jobs_status
    monkeypatch.setattr(H, "_UNREADABLE", {"since": 0.0, "skipped": 0, "symbols": {}})
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM finedge_raw WHERE symbol = 'ZZBAD2'")
        raw = b"{not json"
        await conn.execute("INSERT INTO finedge_raw (req_key, endpoint, path, params, symbol, http_status, bytes, sha256, body_gz, rows) "
                           "VALUES ('zz|ZZBAD2', 'shareholdings:pattern', '/shareholdings/pattern/ZZBAD2', '{}'::jsonb, 'ZZBAD2', 200, $1, $2, $3, 3)",
                           len(raw), hashlib.sha256(raw).hexdigest(), gzip.compress(raw))
        try:
            await H.captured_shareholding(conn, ["ZZBAD2"])
            await H.captured_shareholding(conn, ["ZZBAD2"])
        finally:
            await conn.execute("DELETE FROM finedge_raw WHERE symbol = 'ZZBAD2'")
    got = H.capture_unreadable()
    assert got["skipped"] == 2 and got["companies"] == 1 and got["examples"][0]["symbol"] == "ZZBAD2" and "JSONDecodeError" in got["examples"][0]["why"]
    body = await jobs_status.build(store, store.redis, datetime(2026, 12, 24, 8, 0, tzinfo=timezone.utc), {"FUND_LOADS_ENABLED": "0"})
    assert body["ownershipCapture"]["skipped"] == 2 and body["ownershipCapture"]["companies"] == 1
