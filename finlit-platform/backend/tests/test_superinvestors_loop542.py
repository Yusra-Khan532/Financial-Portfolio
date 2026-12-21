"""Workspace #542 (reopened 11 Dec 2026): /api/superinvestors/tracked took 9 s at 08:30 UTC and gave up with a 503 after 35 s at 14:45 UTC. The
Superinvestors answer (every named holder of every company, grouped by investor, plus the tracked investors) is rebuilt in the website process every
hour and after each restart, and its pure-Python steps (reading 5,000+ holder lists, grouping, the tracked builds, tens of MB of JSON) ran on the
website's one event loop: while they ran, every request on the site waited. They now run in a worker thread, and the list and the tracked tab are
rendered once per build instead of for every request."""
import asyncio
import json
import threading
import time

import pytest

from finlit import superinvestors as si
from test_auth import anon, app, signed_in  # noqa: F401  (fixtures)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)
from test_superinvestors import NAMES, QUOTES, ROWS

pytestmark = pytest.mark.integration


async def _seed(st):
    async with st.pool.acquire() as conn:
        await conn.execute("TRUNCATE ownership_insights")
        for r in ROWS:
            await conn.execute("INSERT INTO companies (symbol, name) VALUES ($1, $2) ON CONFLICT (symbol) DO NOTHING", r["symbol"], NAMES[r["symbol"]])
            await conn.execute("INSERT INTO ownership_insights (symbol, statement, as_of, rules_version, body, extra, premium_state, premium_at) "
                               "VALUES ($1, 'consolidated', $2, 't', '{}'::jsonb, $3::jsonb, 'ok', now())", r["symbol"], r["as_of"], json.dumps({"holders": r["holders"]}))
        for s, q in QUOTES.items():
            await conn.execute("INSERT INTO listing_quotes (symbol, market_cap) VALUES ($1, $2) ON CONFLICT (symbol) DO UPDATE SET market_cap = $2", s, q["market_cap"])
    await st.redis.delete(si.CACHE_KEY)
    si._mem = (0.0, None)


async def test_the_rebuilds_python_work_runs_off_the_event_loop_and_the_site_keeps_answering(app, anon, monkeypatch):  # noqa: F811
    await _seed(app.state.store)
    real_build, real_tracked = si.build, si.tracked.build
    threads, ticks, during = [], [0], []

    def busy(seconds):   # pure Python CPU, as on the small server: holds the GIL in slices, never yields to the loop by itself
        end = time.perf_counter() + seconds
        while time.perf_counter() < end:
            sum(range(200))

    def slow_build(*a, **k):
        threads.append(threading.current_thread() is threading.main_thread())
        before = ticks[0]
        busy(0.6)
        out = real_build(*a, **k)
        during.append(ticks[0] - before)
        return out

    def slow_tracked(*a, **k):
        threads.append(threading.current_thread() is threading.main_thread())
        before = ticks[0]
        busy(0.3)
        out = real_tracked(*a, **k)
        during.append(ticks[0] - before)
        return out

    monkeypatch.setattr(si, "build", slow_build)
    monkeypatch.setattr(si.tracked, "build", slow_tracked)
    stop = asyncio.Event()

    async def ticker():   # counts the event loop's turns; a heavy step that ran on the loop would see none happen while it ran
        while not stop.is_set():
            await asyncio.sleep(0.01)
            ticks[0] += 1

    tick = asyncio.create_task(ticker())
    r = await anon.get("/api/superinvestors")
    stop.set()
    await tick
    assert r.status_code == 200 and r.json()["count"] == 2
    assert threads and not any(threads)                     # every heavy step ran in a worker thread
    # The loop kept turning DURING every heavy step (before: it stood still for the whole build, 0.6 s + 0.3 s per tracked build here, so no turn
    # could happen inside a step). Counted on the test's own work, not a wall-clock gap, so a loaded CI runner cannot fail it (it failed on PR #1979
    # with a 7.2 s gap against 0.25 s); a step run on the loop still gives exactly 0 turns, whatever the runner's speed.
    assert len(during) == len(threads) and all(n > 0 for n in during), during


async def test_the_list_and_the_tracked_tab_are_rendered_once_per_build(app, anon, monkeypatch):  # noqa: F811
    await _seed(app.state.store)
    calls = {"summary": 0, "tracked": 0}
    real_summary, real_body = si.summary, si._tracked_body

    def counted_summary(d):
        calls["summary"] += 1
        return real_summary(d)

    def counted_body(d, since):
        calls["tracked"] += 1
        return real_body(d, since)

    monkeypatch.setattr(si, "summary", counted_summary)
    monkeypatch.setattr(si, "_tracked_body", counted_body)
    first = await anon.get("/api/superinvestors")
    again = await anon.get("/api/superinvestors")
    assert first.content == again.content and calls["summary"] == 1
    gold = await signed_in(app, "gold542si@example.com", plan="gold")
    t1, t2 = await gold.get("/api/superinvestors/tracked"), await gold.get("/api/superinvestors/tracked")
    y = await gold.get("/api/superinvestors/tracked?since=year")
    assert t1.status_code == 200 and t1.content == t2.content and t1.headers["cache-control"].startswith("private")
    assert y.status_code == 200 and y.json()["since"] == "year"
    assert calls["tracked"] == (1 if t1.json()["since"] == "year" else 2)     # one rendering per view of this build
    assert (await anon.get("/api/superinvestors/tracked")).status_code == 403   # still Gold only: the rendering is shared, the check is per request
    si._mem = (0.0, None)                                                        # a new build: rendered again from it
    await app.state.store.redis.delete(si.CACHE_KEY)
    await anon.get("/api/superinvestors")
    assert calls["summary"] == 2


async def test_the_redis_copy_is_compressed_kept_from_eviction_and_an_old_or_damaged_one_is_handled(app, anon, monkeypatch):  # noqa: F811
    """After the 16:04 UTC restart on 11 Dec the copy was gone and visitors waited 29 to 40 s for a build that then hit the 10 s query limit (503).
    The copy is now gzip-compressed, touched while it is served from memory (Redis drops the least recently used key first), and the build's big
    read has its own limit."""
    import gzip
    import inspect
    redis = app.state.store.redis
    await _seed(app.state.store)
    assert (await anon.get("/api/superinvestors")).status_code == 200
    raw = await redis.get(si.CACHE_KEY)
    assert raw[:2] == b"\x1f\x8b" and len(raw) < len(gzip.decompress(raw)) / 3     # stored compressed
    assert si._decode(raw)["builtAt"] == si._mem[1]["builtAt"]

    touched = []
    real_touch = redis.touch

    async def spy(*keys):
        touched.append(keys)
        return await real_touch(*keys)

    monkeypatch.setattr(redis, "touch", spy)
    si._touched[0] = float("-inf")                                                     # never touched yet (0.0 failed on a machine up < 600 s, #721)
    await anon.get("/api/superinvestors")
    await anon.get("/api/superinvestors")
    assert touched == [(si.CACHE_KEY,)]                                                # once per TOUCH_SECONDS, served from memory

    plain = si._mem[1]                                                                 # a copy written before this change: plain JSON
    await redis.set(si.CACHE_KEY, si.jsonx.dumps(plain), ex=600)
    si._mem = (0.0, None)
    r = await anon.get("/api/superinvestors")
    assert r.status_code == 200 and r.json()["builtAt"] == plain["builtAt"]           # read as it is, no build
    await redis.set(si.CACHE_KEY, b"\x1f\x8bnot gzip at all", ex=600)                   # a damaged copy: built again, never served
    si._mem = (0.0, None)
    r = await anon.get("/api/superinvestors")
    assert r.status_code == 200 and r.json()["count"] == 2
    assert (await redis.get(si.CACHE_KEY))[:2] == b"\x1f\x8b" and si._decode(await redis.get(si.CACHE_KEY))["builtAt"]
    assert "timeout=BUILD_QUERY_TIMEOUT" in inspect.getsource(si._load) and si.BUILD_QUERY_TIMEOUT > 10


async def test_the_first_touch_happens_at_once_even_on_a_machine_booted_a_minute_ago(monkeypatch):
    """Workspace #721: the monotonic clock counts from the machine's boot. Starting from 0 meant a machine up for less than TOUCH_SECONDS (a fresh CI
    runner, or the server just after a reboot) skipped the first touch. A fixed clock here, so the test no longer depends on the machine's uptime."""
    touched, now = [], [60.0]                                                          # booted a minute ago

    class Redis:
        async def touch(self, *keys):
            touched.append(keys)

    app = type("App", (), {"state": type("S", (), {"store": type("St", (), {"redis": Redis()})()})()})()
    monkeypatch.setattr(si, "_clock", lambda: now[0])
    monkeypatch.setattr(si, "_touched", [float("-inf")])
    await si._keep_copy(app)
    assert touched == [(si.CACHE_KEY,)]                                                # at once
    now[0] += si.TOUCH_SECONDS - 1
    await si._keep_copy(app)
    assert len(touched) == 1                                                           # not again inside TOUCH_SECONDS
    now[0] += 1
    await si._keep_copy(app)
    assert len(touched) == 2                                                           # and again after it
