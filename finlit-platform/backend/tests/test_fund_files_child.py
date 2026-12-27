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


from test_auth import app  # noqa: E402,F401  (fixture)
from test_integration import ingested, store  # noqa: E402,F401  (fixtures)
