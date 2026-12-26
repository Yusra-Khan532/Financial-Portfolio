"""Task #923 (the coordinator, 26 Dec 2026): the results reader's progress in the public job status, numbers only, and a larger --limit per run.

- A run records how far the current reader versions have got through the kept results filings (filings, readOnVersion, toRead), how many of its
  filings had no profit and loss table (noTable) or gave nothing (none), and the most frequent reasons figures were dropped (fixed wording, counts).
- /api/jobs/status shows that record without the companies a run touched.
- --limit 600: one filing's pages are in memory at a time, so a run's peak does not grow with the number of filings it reads (measured below)."""
import json
import tracemalloc
from datetime import date
from pathlib import Path

import pytest

from finlit.jobs import status as jobs_status
from finlit.jobs.registry import build_jobs
from finlit.resultsread import store as RS
from test_integration import store  # noqa: F401

TEXT = (Path(__file__).parent / "fixtures" / "results_reader_923" / "xyz_q2fy27_standalone_SYNTHETIC.txt").read_text(encoding="utf-8")
FILED = date(2099, 1, 1)        # newer than any other kept filing in the test database, so a run takes these first (newest first)


def test_the_public_progress_keeps_the_numbers_and_never_the_companies():
    last = {"at": "2026-12-26T12:34:36+00:00", "status": "ok", "read": 120, "withRows": 18, "kept": 1317, "dropped": 1060, "rows": 70, "added": 62,
            "changes": 2, "failed": 0, "seconds": 9.7, "peakMb": 85.0, "touched": ["ARABIAN", "BTML"], "filings": 1838, "readOnVersion": 960,
            "toRead": 878, "noTable": 90, "none": 102, "droppedWhy": [{"reason": "does not tie (income)", "n": 7}]}
    out = RS.public_progress(last)
    assert "touched" not in out and "ARABIAN" not in json.dumps(out)
    assert {k: out[k] for k in ("read", "withRows", "noTable", "filings", "readOnVersion", "toRead")} == {
        "read": 120, "withRows": 18, "noTable": 90, "filings": 1838, "readOnVersion": 960, "toRead": 878}
    assert out["droppedWhy"] == [{"reason": "does not tie (income)", "n": 7}] and out["note"]
    assert RS.public_progress(None)["at"] is None


def test_the_job_reads_600_filings_a_run_with_its_time_budget_memory_class_and_gap_unchanged():
    (job,) = [j for j in build_jobs({}) if j.name == "results-reader"]
    args = list(job.args)
    assert args[args.index("--limit") + 1] == "600" and args[args.index("--max-minutes") + 1] == "8" and args[args.index("--batch") + 1] == "10"
    assert job.weight_mb == 170 and job.cls == "light" and job.min_gap_min == 30 and job.max_runtime_min == 12


async def _put(store, docs):  # noqa: F811
    async with store.pool.acquire() as c:
        await c.executemany("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, '', $2, 'r', $3, $4::jsonb) "
                            "ON CONFLICT (link) DO NOTHING", [(link, RS.KIND, FILED, json.dumps(pages)) for link, pages in docs])


async def _drop(store, links):  # noqa: F811
    async with store.pool.acquire() as c:
        await c.execute("DELETE FROM filing_statement_reads WHERE link = ANY($1::text[])", links)
        await c.execute("DELETE FROM document_pages WHERE link = ANY($1::text[])", links)


@pytest.mark.integration
async def test_a_run_records_its_progress_and_why_its_filings_gave_nothing(store):  # noqa: F811
    links = ["https://x/zz923p-table.pdf", "https://x/zz923p-empty1.pdf", "https://x/zz923p-empty2.pdf"]
    try:
        before = await RS.progress(store)
        await _put(store, [(links[0], [TEXT]), (links[1], []), (links[2], [])])
        mid = await RS.progress(store)
        assert mid["filings"] == before["filings"] + 3 and mid["toRead"] == before["toRead"] + 3
        res = await RS.run(store, max_minutes=2, limit=3, batch=10)
        assert res["read"] == 3 and res["noTable"] == 2 and res["failed"] == 0
        assert res["none"] == 3 and res["withRows"] == 0          # no symbol, so nothing is kept; the table is still read (its figures counted)
        assert res["kept"] > 0 and isinstance(res["droppedWhy"], list)
        assert res["filings"] == mid["filings"] and res["toRead"] == mid["toRead"] - 3 and res["readOnVersion"] == res["filings"] - res["toRead"]
    finally:
        await _drop(store, links)


@pytest.mark.integration
async def test_the_peak_does_not_grow_with_the_number_of_filings_a_run_reads(store):  # noqa: F811
    big = [TEXT] * 40                          # about 40 pages of text a filing, more than the average results filing (19 pages)
    size = len(json.dumps(big))
    links = [f"https://x/zz923p-mem-{i:02d}.pdf" for i in range(12)]

    async def peak(n):
        await _put(store, [(link, big) for link in links[:n]])
        tracemalloc.start()
        try:
            res = await RS.run(store, max_minutes=5, limit=n, batch=10)
            return tracemalloc.get_traced_memory()[1], res
        finally:
            tracemalloc.stop()
            await _drop(store, links[:n])

    try:
        p2, r2 = await peak(2)
        p12, r12 = await peak(12)
        assert r2["read"] == 2 and r12["read"] == 12 and r12["failed"] == 0
        # ten more filings of `size` characters each: held together they would add at least 10 x size; read one at a time they add far less
        assert p12 - p2 < 3 * size, (p2, p12, size)
    finally:
        await _drop(store, links)


@pytest.mark.integration
async def test_the_job_status_shows_the_readers_progress_without_the_companies(store):  # noqa: F811
    from datetime import datetime, timezone
    rec = {"at": "2026-12-26T12:34:36+00:00", "status": "ok", "read": 120, "withRows": 18, "noTable": 90, "touched": ["ZZ923SECRETCO"],
           "filings": 1838, "readOnVersion": 960, "toRead": 878}
    async with store.pool.acquire() as c:
        old = await c.fetchval("SELECT value FROM mf_meta WHERE key = 'run:results-reader'")
        await c.execute("INSERT INTO mf_meta (key, value) VALUES ('run:results-reader', $1::jsonb) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
                        json.dumps(rec))
    try:
        body = await jobs_status.build(store, store.redis, datetime(2026, 12, 26, 13, 0, tzinfo=timezone.utc), {"FUND_LOADS_ENABLED": "0"})
        rr = body["resultsReader"]
        assert (rr["read"], rr["withRows"], rr["noTable"], rr["toRead"], rr["readOnVersion"]) == (120, 18, 90, 878, 960)
        assert "ZZ923SECRETCO" not in json.dumps(body)
    finally:
        async with store.pool.acquire() as c:
            if old is None:
                await c.execute("DELETE FROM mf_meta WHERE key = 'run:results-reader'")
            else:
                await c.execute("UPDATE mf_meta SET value = $1::jsonb WHERE key = 'run:results-reader'", old if isinstance(old, str) else json.dumps(old))
