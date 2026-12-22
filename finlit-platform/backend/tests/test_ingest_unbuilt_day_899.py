"""22 Dec 2026 (for #899, the coordinator): 896 of the top 2,500 had no stored report; 882 of them ranked above the nightly loader's top set
(INGEST_LIMIT, 500 on the server), which nothing scheduled. (1) pending_symbols also takes the companies up to prune's kept rank with no stored
report, after the whole top set, never built first, then by rank. (2) ingest-day runs the same loader by day (09:00-15:00 IST starts, an hour
apart) until FinEdge ends on 26 Dec, low in the order, so they are built from FinEdge's live answers before launch."""
import asyncio
from datetime import date, timedelta

import pytest
from test_integration import make_settings, store  # noqa: F401

from finlit import worker
from finlit.finedge import FinEdgeClient
from finlit.jobs.due import Ctx, JobState, need
from finlit.jobs.registry import FINEDGE_ENDS, INGEST_DAY_UNTIL, build_jobs
from jobs_fakes import ist as at

JOBS = {j.name: j for j in build_jobs({"INGEST_LIMIT": "500"})}
DAY = JOBS["ingest-day"]


def st(now, ok_ago_h):
    s = JobState(job="ingest-day", first_seen_at=now - timedelta(days=30))
    s.last_success_at = s.last_attempt_at = now - timedelta(hours=ok_ago_h)
    return s


def test_ingest_day_is_the_loader_by_day_low_in_the_order_until_finedge_ends():
    assert DAY.args == ("ingest-all", "--hours", "20", "--limit", "500", "--parallel", "2", "--max-minutes", "25") and DAY.module == JOBS["ingest"].module
    assert DAY.cls == JOBS["ingest"].cls == "bulk"                                        # bulk jobs run one at a time: never beside ingest
    assert DAY.priority > max(j.priority for j in JOBS.values() if j.name in ("ingest", "price-sections", "listing", "quotes"))
    assert DAY.weight_mb == JOBS["ingest"].weight_mb and DAY.sla.kind == "none" and not DAY.catchup and not DAY.windows
    assert INGEST_DAY_UNTIL == date(2026, 12, 26) and FINEDGE_ENDS.startswith("2026-12-26")
    assert JOBS["ingest"].args[:2] == ("ingest-all", "--hours")                            # the nightly ingest itself is unchanged


def test_ingest_day_starts_by_day_an_hour_apart_and_never_after_26_dec():
    for day, h, m, ago, want in (((2026, 12, 23), 10, 0, 2.0, True), ((2026, 12, 23), 9, 0, 1.0, True), ((2026, 12, 23), 14, 59, 1.5, True),
                                 ((2026, 12, 23), 10, 0, 0.5, False),                     # under an hour since its last run
                                 ((2026, 12, 23), 15, 0, 2.0, False), ((2026, 12, 23), 8, 59, 2.0, False), ((2026, 12, 23), 22, 0, 9.0, False),
                                 ((2026, 12, 25), 11, 0, 2.0, True), ((2026, 12, 26), 14, 0, 2.0, True),   # the holiday and Saturday: until FinEdge ends
                                 ((2026, 12, 27), 11, 0, 30.0, False), ((2027, 1, 4), 11, 0, 300.0, False)):   # after it: never again
        now = at(*day, h, m)
        needed, why, _ = need(DAY, st(now, ago), Ctx(now=now))
        assert needed is want, (day, h, m, ago, why)


def test_ingest_all_passes_prunes_kept_rank_with_a_top_set(monkeypatch):
    seen = {}

    class S:
        async def pending_symbols(self, statement, hours, limit, keep=None):
            seen["args"] = (limit, keep)
            return []

        async def invalidate_search(self):
            pass

    class C:
        calls = 0

    monkeypatch.delenv("PRUNE_KEEP", raising=False)
    asyncio.run(worker.ingest_all(C(), S(), limit=500, max_minutes=1))
    assert seen["args"] == (500, 2500)                                                   # worker.prune_keep: PRUNE_KEEP_DEFAULT


@pytest.mark.integration
async def test_unbuilt_companies_up_to_the_kept_rank_come_after_the_top_set_by_rank(store):  # noqa: F811
    async with FinEdgeClient(make_settings()) as client:
        await worker.refresh_universe(client, store)
        await worker.ingest_one(client, store, "RELIANCE")
    async with store.pool.acquire() as conn:
        ranked = [r["symbol"] for r in await conn.fetch(f"WITH ranked AS ({store.RANKED}) SELECT symbol FROM ranked ORDER BY rn")]  # nosec B608
    top = ranked[:1]
    unbuilt_beyond = [s for s in ranked[1:] if s != "RELIANCE"]
    assert unbuilt_beyond
    before = await store.pending_symbols(limit=1)
    assert not set(before) & set(unbuilt_beyond[:3])                                    # outside the top set: nothing scheduled them
    after = await store.pending_symbols(limit=1, keep=len(ranked))
    picked = [s for s in after if s in unbuilt_beyond]
    assert picked == unbuilt_beyond                                                      # every unbuilt company up to the kept rank, by rank
    if top[0] in after:
        assert after.index(top[0]) < after.index(picked[0])                              # the top set first
    assert "RELIANCE" not in after                                                       # a built, fresh report is not taken
    kept_short = await store.pending_symbols(limit=1, keep=2)
    assert [s for s in kept_short if s in unbuilt_beyond] == [s for s in ranked[1:2] if s in unbuilt_beyond]   # only up to the kept rank
