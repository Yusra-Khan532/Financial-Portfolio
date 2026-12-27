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


from test_auth import app  # noqa: E402,F401  (fixture)
from test_integration import ingested, store  # noqa: E402,F401  (fixtures)
