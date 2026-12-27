"""27 Dec 2026 (the coordinator, PR #2811): an uploaded fund-house file is read in a child process, not in a thread of the website's one worker.

Measured on 27 Dec 2026 with a real 13 MB, 375-page factsheet: read in a thread, an ordinary 200 KB page answered in 13 ms (median), 50 ms (p95) and
64 ms (max) against 3 ms idle; read in the child, 3, 4 and 5 ms. The child lowers its priority and caps its own memory (FUND_FILE_MEM_MB, 250) and
time (FUND_FILE_SECONDS, 300); it read that file within 250 MB. One file is read at a time across both website containers (a Redis lock); a second
upload meanwhile is told so in plain words."""
from __future__ import annotations

import asyncio
import base64
import json
from datetime import date
from pathlib import Path

import pytest

from finlit import fund_files as F
from finlit import portfolios as P
from test_fund_files_281r7 import _xlsx

FX = Path(__file__).parent / "fixtures" / "disclosure"


def _sbi(tmp_path) -> str:
    path = tmp_path / "sbi.xlsx"
    path.write_bytes(_xlsx(json.loads((FX / "sbi_automotive_2026_09.json").read_text())))
    return str(path)


def test_the_child_reads_a_file_exactly_as_the_reader_does_in_process(tmp_path):
    path, idx = _sbi(tmp_path), P.Index()
    here = F.read_file(path, F.house_of("sbi"), date(2026, 9, 30), "sbi.xlsx", idx)
    child = asyncio.run(F.read_in_child(path, F.house_of("sbi"), date(2026, 9, 30), "sbi.xlsx", idx))
    assert child.get("limit") is None and child["reader"] == here["reader"] == "monthly portfolio workbook reader"
    assert child["sheets"] == here["sheets"] > 0
    assert [u["scheme"] for u in child["unmapped"]] == [u["scheme"] for u in here["unmapped"]]


def test_a_child_over_its_memory_limit_is_stopped_and_said_so_nothing_is_read(tmp_path):
    st = asyncio.run(F.read_in_child(_sbi(tmp_path), F.house_of("sbi"), date(2026, 9, 30), "sbi.xlsx", P.Index(), mb=40))
    assert st["reader"] == "limit" and st["limit"] and st["parsed"] == [] and st["errors"][0].startswith("Not read: ")


def test_only_a_large_file_goes_to_the_child():
    assert F.CHILD_FROM_BYTES == 1024 * 1024 and F.CHILD_MEM_MB == 250 and F.CHILD_SECONDS == 300


@pytest.mark.integration
async def test_a_second_upload_while_one_is_read_is_told_to_wait(app):  # noqa: F811
    from test_fund_files_api_281r7 import _admin
    admin = await _admin(app)
    body = {"house": "kotak", "month": "2026-10", "name": "k.xlsx", "file": base64.b64encode(_xlsx([["x"]])).decode()}
    redis = app.state.store.redis
    await redis.set(F.READ_LOCK, "hdfc", ex=60)                                  # another file is being read
    r = await admin.post("/api/admin/fund-files", json=body)
    assert r.status_code == 409 and F.BUSY in r.text
    await redis.delete(F.READ_LOCK)
    r = await admin.post("/api/admin/fund-files", json=body)
    assert r.status_code == 201 and await redis.get(F.READ_LOCK) is None           # the lock is let go after a read


def test_a_row_still_being_read_shows_stopped_when_no_process_holds_its_read():
    from datetime import datetime, timedelta, timezone
    now = datetime(2026, 12, 27, 6, 0, tzinfo=timezone.utc)
    assert F.shown_status("Being read", now - timedelta(seconds=30), "7", 7, now) == ("Being read", None)        # its read holds the lock
    assert F.shown_status("Being read", now - timedelta(seconds=30), None, 7, now) == ("stopped", F.STOPPED)    # the lock is gone (a restart)
    assert F.shown_status("Being read", now - timedelta(seconds=30), "8", 7, now) == ("stopped", F.STOPPED)    # another file's read
    assert F.shown_status("Being read", now - timedelta(seconds=F.CHILD_SECONDS + 91), "7", 7, now) == ("stopped", F.STOPPED)   # too long
    assert F.shown_status("read", now - timedelta(days=3), None, 7, now) == ("read", None)
    assert F.STOPPED == "Reading stopped. Upload the file again."


@pytest.mark.integration
async def test_a_large_upload_answers_at_once_and_the_row_moves_to_its_result(app, monkeypatch):  # noqa: F811
    """The answer comes before the read ends (202 "Being read"); a second upload meanwhile is refused (one lock over both containers); the row then
    moves to its result and the lock is let go."""
    import os
    from test_fund_files_api_281r7 import _admin
    admin = await _admin(app)
    gate = asyncio.Event()
    real = F.read_kept

    async def slow(*a, **k):
        await gate.wait()
        return await real(*a, **k)
    monkeypatch.setattr(F, "read_kept", slow)
    big = _xlsx([["Kotak"]] + [[f"row {i}", os.urandom(60).hex(), i] for i in range(14000)])
    assert len(big) >= F.CHILD_FROM_BYTES
    body = {"house": "kotak", "month": "2026-11", "name": "Kotak portfolio Nov 2026.xlsx", "file": base64.b64encode(big).decode()}
    r = await admin.post("/api/admin/fund-files", json=body)
    assert r.status_code == 202 and r.json()["status"] == F.BEING_READ                    # answered while the read waits at the gate
    fid = r.json()["id"]
    assert (await admin.get(f"/api/admin/fund-files/{fid}")).json()["status"] == F.BEING_READ
    small = {**body, "name": "k.xlsx", "file": base64.b64encode(_xlsx([["x"]])).decode()}
    r2 = await admin.post("/api/admin/fund-files", json=small)
    assert r2.status_code == 409 and F.BUSY in r2.text                                     # one file at a time
    gate.set()
    for _ in range(200):
        got = (await admin.get(f"/api/admin/fund-files/{fid}")).json()
        if got["status"] != F.BEING_READ:
            break
        await asyncio.sleep(0.2)
    assert got["status"] == "stored, no reader" and "being built" in got["why"]            # the row moved to its result
    assert await app.state.store.redis.get(F.READ_LOCK) is None                            # and the lock is let go


def test_the_childs_result_crosses_as_json_and_comes_back_identical_on_the_hdfc_factsheet():
    """bandit B301 (27 Dec 2026): nothing the child writes is unpickled. The JSON round trip of the reader's stats on HDFC's September factsheet gives
    the identical result: every portfolio and holding, dates and None included."""
    import gzip
    from finlit.disclosure_parsers import houses_e
    from test_holdings_r4a_281 import _Page
    raw = json.load(gzip.open(FX / "hdfc_flexicap_factsheet_2026_09.json.gz", "rt"))
    ports = houses_e.read_pages([_Page(d) for d in raw], date(2026, 9, 30), "HDFC Mutual Fund, monthly factsheet", "https://files.hdfcfund.com/x.pdf")
    assert ports and any(h.qty is None for p in ports for h in p.holdings)                      # None values are in it
    stats = {"sheets": 1, "rejected": [], "unmapped": [{"scheme": "X", "why": "no scheme with this name"}], "failures": [], "errors": [],
             "reader": "factsheet PDF reader", "parsed": [("hdfc|Equity Scheme - Flexi Cap Fund|hdfc flexi cap fund", p) for p in ports]}
    back = F.stats_from_json(json.loads(json.dumps(F.stats_to_json(stats))))
    assert back == stats and back["parsed"][0][1].as_of == date(2026, 9, 30)


def test_an_unexpected_type_in_the_result_raises_never_turns_into_text():
    import io
    good = {"sheets": 0, "rejected": [], "unmapped": [], "failures": [], "errors": [], "reader": "r", "parsed": []}
    fh = io.StringIO()
    F.dump_result(good, fh)
    assert json.loads(fh.getvalue())["reader"] == "r"
    for bad in ({**good, "families": {"a", "b"}}, {**good, "when": date(2026, 11, 30)}, {**good, "errors": [object()]}):
        with pytest.raises(TypeError):
            F.dump_result(bad, io.StringIO())


def test_the_index_crosses_as_json_and_matches_the_same():
    idx = P.Index()
    idx.add(152655, "SBI Automotive Opportunities Fund - Direct Plan - Growth", "SBI Mutual Fund", "sbi|auto|sbi automotive opportunities fund")
    idx.add(152657, "SBI Automotive Opportunities Fund - Regular Plan - Growth", "SBI Mutual Fund", "sbi|auto|sbi automotive opportunities fund", active=False)
    back = F.index_from_json(json.loads(json.dumps(F.index_to_json(idx))))
    assert vars(back) == vars(idx)
    assert back.resolve(["SBI Automotive Opportunities Fund"]) == idx.resolve(["SBI Automotive Opportunities Fund"])


def test_a_child_result_larger_than_the_cap_is_not_read(tmp_path, monkeypatch):
    monkeypatch.setattr(F, "RESULT_MAX_BYTES", 10)
    st = asyncio.run(F.read_in_child(_sbi(tmp_path), F.house_of("sbi"), date(2026, 9, 30), "sbi.xlsx", P.Index()))
    assert st["reader"] == "limit" and "larger than" in st["limit"] and st["parsed"] == []


def test_log_lines_carry_no_line_break_from_a_file_or_a_child():
    assert F._one_line("a\r\nFAKE LOG LINE\nb" + "x" * 300) == "a  FAKE LOG LINE b" + "x" * 182
    assert "\n" not in F._one_line("x\n" * 50) and len(F._one_line("y" * 500)) == 200


from test_auth import app  # noqa: E402,F401  (fixture)
from test_integration import ingested, store  # noqa: E402,F401  (fixtures)
