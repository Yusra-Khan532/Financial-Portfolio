"""A14 (21 Dec 2026, launch on 25 Dec): the deep reports' key highlights, quarter lines and charts read doc_facts, which learn-docs works out in a
240-second share of its 10 minutes; 3 of 89 reports had highlights, and about 227 are due by launch. learn-facts, right after learn-docs, works out
every report whose facts are older than the docs' last write, the oldest first, and runs again while any is left, so one night covers them all."""
from datetime import datetime, timedelta, timezone

from finlit.jobs import registry as R
from finlit.jobs.registry import Sla, build_jobs
from finlit.learn import nightfacts

from test_ask import pg
from test_integration import store  # noqa: F401


def test_learn_facts_follows_learn_docs_resumable_with_its_probe_and_leaves_learn_docs_as_it_was():
    jobs = {j.name: j for j in build_jobs()}
    j = jobs["learn-facts"]
    assert j.prerequisites == ("learn-docs",) and j.probe == "learn-facts" and j.resumable and j.sla == Sla("none") and j.cls == "light"
    minutes = float(j.args[j.args.index("--max-minutes") + 1])
    assert minutes == 20 and j.max_runtime_min - minutes >= 3
    assert R.limit_policy(j) == "resume"
    ld = jobs["learn-docs"]
    assert ld.max_runtime_min == 10 and ld.args == ("refresh-learn-docs",) and nightfacts.BUDGET_S == 240     # learn-docs keeps its limit and step
    assert len(nightfacts.full_report_docs()) >= 89


@pg
async def test_the_probe_wants_work_until_every_report_is_newer_than_the_docs_last_write(store):  # noqa: F811
    ids = [d["doc_id"] for d in nightfacts.full_report_docs()]
    now = datetime.now(timezone.utc)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM doc_facts")
        await conn.execute("INSERT INTO job_state (job, first_seen_at, last_success_at) VALUES ('learn-docs', $1, $2) "
                           "ON CONFLICT (job) DO UPDATE SET last_success_at = EXCLUDED.last_success_at", now - timedelta(days=5), now - timedelta(hours=1))
    try:
        assert await nightfacts.has_work(store) is True                                       # nothing worked out yet
        async with store.pool.acquire() as conn:
            await conn.executemany("INSERT INTO doc_facts (doc_id, level, grp, facts, fingerprint, digest, made_at) "
                                   "VALUES ($1, 'industry', 'x', '{}'::jsonb, '{}'::jsonb, 'd', $2)", [(i, now) for i in ids])
        assert await nightfacts.has_work(store) is False                                      # every report newer than the docs' write
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE doc_facts SET made_at = $1 WHERE doc_id = $2", now - timedelta(hours=2), ids[0])
        assert await nightfacts.has_work(store) is True                                       # one worked out before the docs' last write
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE doc_facts SET made_at = $1 WHERE doc_id = $2", now, ids[0])
            await conn.execute("DELETE FROM doc_facts WHERE doc_id = $1", ids[-1])
        assert await nightfacts.has_work(store) is True                                       # a report merged today, never worked out
        left = await nightfacts.run(store.pool, budget_s=-1)                                  # no time at all: nothing done, all left for the next run
        assert left["docs"] == 0 and left["left"] == len(ids)
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM doc_facts")
            await conn.execute("DELETE FROM job_state WHERE job = 'learn-docs'")
