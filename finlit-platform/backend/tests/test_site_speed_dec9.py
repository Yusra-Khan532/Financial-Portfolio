"""9 Dec 2026, "website too slow, lagging, not loading": the website is served before the background jobs, and the busiest public lists are kept for
a few seconds instead of being read from the database on every visit.

1. jobs below the website: CPU priority (job_nice), a small database pool per job process (job_env -> Store's pool_size), a lower CPU weight for the
   jobs container (docker-compose.aws.yml cpu_shares), and each connection named after its job (application_name).
2. the short-lived cache (finlit/hotcache.py): one build per key per ttl, concurrent visitors share one build, a failure is not kept, an administrator's
   change empties the list's answers, the oldest go first when full; /api/feed and /api/ipos read through it.
"""
import asyncio
import os
from pathlib import Path

import pytest

from finlit import hotcache
from finlit.hotcache import HotCache, query_key
from finlit.jobs.runner import JOB_DB_POOL_MAX, LIGHT_NICE, job_env, job_nice
from finlit.store import POOL_MAX, connection_label, pool_size

ROOT = Path(__file__).resolve().parents[2]


# ------------------------------------------------------------------ 1. jobs below the website

def test_every_job_but_an_on_demand_build_runs_below_the_website():
    assert job_nice("bulk", 15) == 15 and job_nice("audit", 15) == 15
    assert job_nice("light", 15) == LIGHT_NICE == 10              # doc-index, doc-articles ... were at the website's priority before
    assert job_nice("ondemand", 15) == 0                          # a member is waiting for that report on the page


def test_job_processes_get_a_small_database_pool_and_their_name():
    env = job_env("doc-index", "light")
    assert env["FINLIT_JOB_NAME"] == "doc-index" and env["FINLIT_DB_POOL_MAX"] == str(JOB_DB_POOL_MAX) == "4"
    assert "FINLIT_DB_POOL_MAX" not in job_env("report", "ondemand")


def test_the_pool_size_follows_the_job_setting_within_bounds(monkeypatch):
    monkeypatch.delenv("FINLIT_DB_POOL_MAX", raising=False)
    assert pool_size() == POOL_MAX == 10                          # the website keeps its 10
    for raw, want in (("4", 4), ("1", 2), ("50", 10), ("x", 10), ("", 10)):
        monkeypatch.setenv("FINLIT_DB_POOL_MAX", raw)
        assert pool_size() == want


def test_each_connection_says_which_job_runs_it(monkeypatch):
    monkeypatch.delenv("FINLIT_JOB_NAME", raising=False)
    assert connection_label() == "finlit"
    monkeypatch.setenv("FINLIT_JOB_NAME", "doc-articles")
    assert connection_label() == "finlit-job:doc-articles"


def test_a_real_job_process_starts_with_the_lower_priority_and_the_pool_setting(tmp_path):
    import sys
    import time
    from finlit.jobs.registry import Job
    from finlit.jobs.runner import ProcessRunner
    r = ProcessRunner(python=sys.executable, log_dir=str(tmp_path), nice=15, oom_adj=0)
    h = r.start(Job("doc-index-test", ("-n", "1", "-s", "import time", "time.sleep(3)"), module="timeit", cls="light"))
    try:
        time.sleep(0.4)
        env = dict(kv.split("=", 1) for kv in Path(f"/proc/{h.pid}/environ").read_text().split("\0") if "=" in kv)
        assert env["FINLIT_DB_POOL_MAX"] == "4" and env["FINLIT_JOB_NAME"] == "doc-index-test"
        assert os.getpriority(os.PRIO_PROCESS, h.pid) == LIGHT_NICE
    finally:
        h.kill()
        t = time.time()
        while h.poll() is None and time.time() - t < 10:
            time.sleep(0.05)


def test_the_jobs_container_has_a_lower_cpu_weight_than_the_website():
    compose = (ROOT / "deploy/aws/docker-compose.aws.yml").read_text()
    jobs = compose.split("\n  jobs:\n", 1)[1].split("\n  db:\n", 1)[0]
    app = compose.split("\n  app:\n", 1)[1].split("\n  jobs:\n", 1)[0]
    assert "cpu_shares: ${JOBS_CPU_SHARES:-256}" in jobs           # a weight, not a cap: an idle server still gives the jobs every CPU
    assert "cpu_shares" not in app and "cpus:" not in jobs


# ------------------------------------------------------------------ 2. the short-lived cache

class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


async def test_one_build_per_ttl_then_a_fresh_one():
    clock, calls = Clock(), []
    c = HotCache(clock=clock)

    async def build():
        calls.append(1)
        return b"v%d" % len(calls)
    assert await c.get("k", 20, build) == b"v1"
    clock.t += 19
    assert await c.get("k", 20, build) == b"v1" and len(calls) == 1
    clock.t += 2
    assert await c.get("k", 20, build) == b"v2" and len(calls) == 2
    assert (c.hits, c.misses) == (1, 2)


async def test_many_visitors_at_once_share_one_database_read():
    c, calls = HotCache(), []

    async def build():
        calls.append(1)
        await asyncio.sleep(0.05)
        return b"x"
    got = await asyncio.gather(*[c.get("feed?kind=news", 20, build) for _ in range(50)])
    assert got == [b"x"] * 50 and len(calls) == 1


async def test_a_failed_build_is_not_kept_and_the_next_visit_tries_again():
    c, n = HotCache(), []

    async def bad():
        n.append(1)
        raise RuntimeError("db busy")

    async def good():
        return b"ok"
    with pytest.raises(RuntimeError):
        await c.get("k", 20, bad)
    assert await c.get("k", 20, good) == b"ok" and len(n) == 1


async def test_an_administrators_change_empties_only_that_list():
    c = HotCache()

    async def b():
        return b"1"
    for k in ("feed?kind=news", "feed?kind=result", "ipos"):
        await c.get(k, 60, b)
    assert c.drop("feed") == 2
    assert c.peek("ipos") == b"1" and c.peek("feed?kind=news") is None


async def test_the_cache_stays_small_the_oldest_go_first():
    c = HotCache(max_items=3)

    async def b():
        return b"."
    for k in "abcd":
        await c.get(k, 60, b)
    assert c.peek("a") is None and all(c.peek(k) for k in "bcd")


async def test_past_its_ttl_the_old_answer_comes_at_once_while_one_fresh_read_runs():
    clock, calls = Clock(), []
    c = HotCache(clock=clock)
    gate = asyncio.Event()

    async def build():
        calls.append(1)
        if len(calls) > 1:
            await gate.wait()
        return b"v%d" % len(calls)
    assert await c.get("k", 20, build, stale=120) == b"v1"
    clock.t += 25                                                       # past the ttl, inside the stale window
    got = await asyncio.gather(*[c.get("k", 20, build, stale=120) for _ in range(10)])
    assert got == [b"v1"] * 10 and len(calls) == 2                       # nobody waited; one refresh for all ten
    gate.set()
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    assert await c.get("k", 20, build, stale=120) == b"v2" and c.stale_hits == 10
    clock.t += 20 + 121                                                  # past the stale window too: a normal read again
    gate.clear(); gate.set()
    assert await c.get("k", 20, build, stale=120) == b"v3"


async def test_a_read_begun_before_an_administrators_change_is_not_kept_after_it():
    c = HotCache()
    started, go = asyncio.Event(), asyncio.Event()

    async def slow_old():
        started.set()
        await go.wait()
        return b"old"
    t = asyncio.create_task(c.get("ipos", 60, slow_old))
    await started.wait()
    c.drop("ipos")                                                       # the administrator saved a change meanwhile
    go.set()
    assert await t == b"old" and c.peek("ipos") is None                 # that visitor got its answer, but it is not kept


def test_the_query_order_does_not_matter():
    assert query_key("feed", [("limit", "5"), ("kind", "news")]) == query_key("feed", [("kind", "news"), ("limit", "5")]) == "feed?kind=news&limit=5"


def test_the_feed_and_the_ipo_calendar_read_through_the_cache_and_admin_writes_empty_it():
    src = (ROOT / "backend/finlit/auth/routes.py").read_text()
    feed = src.split('@router.get("/feed")', 1)[1].split("async def _feed_body", 1)[0]
    assert "CACHE.get(query_key(\"feed\"" in feed and "if not manual" in feed      # the console's own list is always fresh
    assert 'CACHE.get("ipos", IPOS_TTL' in src
    assert src.count('_drop_cached("feed")') == 2 and src.count('_drop_cached("ipos")') == 3
    assert hotcache.FEED_TTL <= 30 and hotcache.IPOS_TTL <= 120
    assert "stale=FEED_STALE" in feed and "stale=IPOS_STALE" in src
    assert hotcache.FEED_TTL + hotcache.FEED_STALE <= 300 and hotcache.IPOS_TTL + hotcache.IPOS_STALE <= 600   # never older than the pages already allowed
