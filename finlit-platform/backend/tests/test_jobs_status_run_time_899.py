"""22 Dec 2026 (for #899, the coordinator: rank the waiting jobs by memory x run time for the offload choice; the run times were only in job_runs):
each /api/jobs/status row carries its p95 run time over its recent good runs (the runs the gate reads), in minutes, and how many runs it rests on."""
from datetime import timedelta

import pytest
from test_integration import store  # noqa: F401  (fixture)

from finlit.jobs.registry import build_jobs


@pytest.mark.integration
async def test_each_row_carries_its_p95_run_time_and_the_runs_it_rests_on(store):  # noqa: F811
    from finlit.jobs import status as jobs_status
    from finlit.jobs.state import PgState
    from test_jobs_integration import NOW, clean
    await clean(store)
    await PgState(store.pool).ensure([j.name for j in build_jobs({})], NOW - timedelta(days=30))
    async with store.pool.acquire() as conn:
        for secs, status in ((300, "ok"), (360, "ok"), (420, "partial"), (600, "ok"), (9999, "failed"), (9000, "timeout")):
            await conn.execute("INSERT INTO job_runs (job, status, duration_s, started_at, finished_at) VALUES ('presets', $1, $2, "
                               "now() - interval '2 hours', now() - interval '1 hour')", status, secs)
        for secs in (60, 90):                                                           # two runs only: no figure, never a guess
            await conn.execute("INSERT INTO job_runs (job, status, duration_s, started_at, finished_at) VALUES ('stress', 'ok', $1, "
                               "now() - interval '2 hours', now() - interval '1 hour')", secs)
    try:
        body = await jobs_status.build(store, store.redis, NOW, {"FUND_LOADS_ENABLED": "0"})
        rows = {j["name"]: j for j in body["jobs"]}
        assert rows["presets"]["runsTimed"] == 4 and rows["presets"]["runP95Min"] == 10.0     # good and partial runs only; p95 of 300-600 s
        assert rows["stress"]["runsTimed"] == 2 and rows["stress"]["runP95Min"] is None
        assert rows["results"]["runsTimed"] == 0 and rows["results"]["runP95Min"] is None
    finally:
        await clean(store)
