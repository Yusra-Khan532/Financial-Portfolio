"""11 Dec 2026, website-wide stalls: at 17:47 and 17:48 UTC every URL (/api/ping too, which touches nothing) took 10 to 18 s at once. The website runs
ONE event loop; Python work on it holds every request. Measured locally with live-sized data (5,745 companies, 13,000 funds), the builders that
held it longest were: the screens' cold check (/api/screener/selfcheck, 14 s: one full frame per screen), each screen worked out on demand (0.35 s),
the screener list (0.5 s), the search list, the sector history pages, the screener table's rows, and then Python's full garbage collections
(0.2 to 0.25 s each). These tests keep them off the loop:

- the guard: every known heavy builder calls looplag.off_loop first, which fails a test that reaches it on the loop (LOOP_GUARD=strict, conftest);
- each endpoint answers while its (slowed) builder runs, with the loop free, and the answer is the same bytes;
- one build at a time (single flight) where visitors could otherwise start several;
- the loop watch keeps each hold with its route template (never values) for /api/admin/monitoring, and the collector's full runs are timed."""
import asyncio
import calendar
import gc
import os
import threading
import time

import httpx
import pytest
from fastapi import FastAPI

from finlit import api as api_mod
from finlit import looplag
from finlit import store as store_mod
from finlit.looplag import LoopWatch, OnLoopError, RequestTag, off_loop, route_of


def busy(seconds: float) -> None:
    """Pure Python CPU, as on the small server: holds the GIL in slices, never yields to the loop by itself."""
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        sum(range(200))


class Ticker:
    """How long the event loop goes without running anything else."""

    def __init__(self) -> None:
        self.gaps: list = []
        self._stop = asyncio.Event()

    async def _run(self) -> None:
        last = time.perf_counter()
        while not self._stop.is_set():
            await asyncio.sleep(0.01)
            now = time.perf_counter()
            self.gaps.append(now - last)
            last = now

    async def __aenter__(self) -> "Ticker":
        # the test process holds far more objects than the website after its start-up freeze: a full garbage collection during the measurement would
        # be counted against the builder under test (the collector is measured on its own below)
        self._gc = gc.isenabled()
        gc.disable()
        self._task = asyncio.create_task(self._run())
        return self

    async def __aexit__(self, *exc) -> None:
        self._stop.set()
        await self._task
        if self._gc:
            gc.enable()

    @property
    def worst(self) -> float:
        return max(self.gaps, default=0.0)


# ------------------------------------------------------------------------------------------------ the guard
async def test_the_guard_fails_on_the_loop_and_is_silent_in_a_worker_thread():
    assert os.environ.get("LOOP_GUARD") == "strict"
    with pytest.raises(OnLoopError):
        off_loop("a builder")
    await asyncio.to_thread(off_loop, "a builder")      # a worker thread: fine


def test_the_guard_is_silent_without_a_loop():
    off_loop("a job's own code outside any loop")


async def test_every_known_heavy_builder_carries_the_guard():
    """A builder called straight from a coroutine (on the loop) fails at once: the regression guard for each one fixed on 11 Dec 2026."""
    from finlit import sector_api
    from finlit.presets import service
    builders = [
        lambda: api_mod._universe_head([], []),
        lambda: api_mod._universe_prism([], [], 0, "basic"),
        lambda: api_mod._universe_body([], {}, {}, {}, {}, True, {}, set(), "basic", set(), None, None, 0),
        lambda: store_mod._search_body([]),
        lambda: service._assemble(None, {}, None, {}, {}, [], None, 0, None, {}),
        lambda: service.run_off_loop(None, None, []),
        lambda: sector_api._pages_value(None, {}, None),
    ]
    for b in builders:
        with pytest.raises(OnLoopError):
            b()


# ------------------------------------------------------------------------------------------------ the loop watch
def test_a_route_is_named_by_its_template_never_its_values():
    class R:
        path = "/api/mf/{code}"
    assert route_of({"method": "GET", "path": "/api/mf/118955", "route": R()}) == "GET /api/mf/{code}"
    before_routing = route_of({"method": "GET", "path": "/api/stocks/RELIANCE/brief", "query_string": b"token=secret"})
    assert before_routing == "GET /api/stocks/*/brief" and "RELIANCE" not in before_routing and "secret" not in before_routing
    assert route_of({"method": "GET", "path": "/api/u/someone@example.com"}) == "GET /api/u/*"
    assert route_of(None) is None


async def test_a_hold_is_kept_with_the_route_it_was_answering():
    app = FastAPI()

    @app.get("/api/held/{code}")
    async def held(code: str):
        time.sleep(1.0)      # a blocking call inside the loop (1.0 s against the 0.5 s asserted: room for a late watcher thread on a busy CPU)
        return {"ok": True}

    tagged = RequestTag(app)
    w = LoopWatch(beat=0.05, warn=5.0, record=0.3).start()
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=tagged), base_url="http://test") as c:
            await asyncio.sleep(0.1)
            assert (await c.get("/api/held/118955?token=secret-value")).status_code == 200
            await asyncio.sleep(0.3)
    finally:
        w.stop()
    s = w.summary()
    # 24 Dec 2026: the hold is found by its route, not as "worst". On a busy CPU (1 run in 7 under load) another, unrelated hold could be the worst
    # one, or the watcher thread was scheduled late and cut this one short; what this test pins is that the hold is kept with its route.
    held_hold = [h for h in s["recent"] if h.get("route") == "GET /api/held/{code}"]
    assert held_hold and held_hold[0]["seconds"] >= 0.5, s["recent"]
    assert s["worst"] is not None and s["worst"]["seconds"] >= held_hold[0]["seconds"]
    text = str(s)
    assert "118955" not in text and "secret-value" not in text and "/home/" not in text and "/app/" not in text   # no values, no absolute paths


async def test_short_waits_are_not_kept():
    w = LoopWatch(beat=0.05, warn=5.0, record=0.3).start()
    try:
        for _ in range(8):
            await asyncio.sleep(0.05)
        time.sleep(0.1)
        await asyncio.sleep(0.2)
    finally:
        w.stop()
    assert w.summary()["worst"] is None and w.summary()["recent"] == []


# ------------------------------------------------------------------------------------------------ the garbage collector
def test_full_collections_are_timed():
    looplag.gc_watch_install()
    try:
        before = looplag.GC_WATCH.full_runs
        gc.collect()
        assert looplag.GC_WATCH.full_runs == before + 1
        s = looplag.GC_WATCH.summary()
        assert {"fullCollections", "worstFull", "recentFull", "frozen", "thresholds"} <= set(s)
    finally:
        gc.callbacks.remove(looplag.GC_WATCH.callback)


def test_the_freeze_step_freezes_and_unfreezes_once_a_day_in_the_quiet_hours(monkeypatch):
    monkeypatch.setattr(looplag.GC_WATCH, "last_unfreeze", None)
    noon_ist = calendar.timegm((2026, 12, 11, 6, 30, 0))      # 12:00 IST
    three_ist = calendar.timegm((2026, 12, 10, 21, 30, 0))    # 03:00 IST on 11 Dec
    try:
        monkeypatch.setenv("GC_FREEZE", "on")
        assert looplag.freeze_step(noon_ist) == "frozen" and gc.get_freeze_count() > 0
        assert looplag.freeze_step(three_ist) == "unfrozen"
        assert looplag.freeze_step(three_ist + 600) == "frozen"           # once a day only
        monkeypatch.setenv("GC_FREEZE", "start")
        assert looplag.freeze_step(noon_ist) == "off"
        monkeypatch.setenv("GC_FREEZE", "0")
        assert looplag.freeze_after_start() == 0
    finally:
        gc.unfreeze()      # the test process keeps the collector's default behaviour


# ------------------------------------------------------------------------------------------------ the endpoints, end to end
from test_auth import anon, app, signed_in  # noqa: E402,F401  (fixtures)
from test_integration import ingested, make_settings, store  # noqa: E402,F401  (fixtures)


@pytest.mark.integration
async def test_the_screener_list_is_built_off_the_loop_once_for_concurrent_visitors(app, anon, monkeypatch):  # noqa: F811
    real_body, threads, reads = api_mod._universe_body, [], []

    def slow_body(*a, **k):
        threads.append(threading.current_thread() is threading.main_thread())
        busy(0.6)
        return real_body(*a, **k)

    real_rows = app.state.store.screener_rows

    async def counted_rows(*a, **k):
        reads.append(1)
        return await real_rows(*a, **k)

    monkeypatch.setattr(api_mod, "_universe_body", slow_body)
    monkeypatch.setattr(app.state.store, "screener_rows", counted_rows)
    await app.state.store.redis.delete("universe:basic")
    async with Ticker() as t:
        a, b = await asyncio.gather(anon.get("/api/screener/universe"), anon.get("/api/screener/universe"))
    assert a.status_code == b.status_code == 200 and a.content == b.content and a.json()["rows"]
    assert threads and not any(threads)                    # the 5 MB of JSON and the rows were shaped in a worker thread
    assert len(reads) == 1                                 # two first visitors at once: one build
    assert t.worst < 0.3, t.worst                          # before: the loop stood still for the whole shaping (0.6 s here)
    stored = await app.state.store.redis.hget("universe:basic", "body")
    assert stored == a.content                             # the copy kept in Redis is the answer served


@pytest.mark.integration
async def test_the_search_list_is_built_off_the_loop_once(app, anon, monkeypatch):  # noqa: F811
    real, calls = store_mod._search_body, []

    def slow(rows, was=None):
        calls.append(threading.current_thread() is threading.main_thread())
        busy(0.5)
        return real(rows, was)

    monkeypatch.setattr(store_mod, "_search_body", slow)
    await app.state.store.redis.delete(store_mod.SEARCH_KEY)
    async with Ticker() as t:
        a, b = await asyncio.gather(anon.get("/api/stocks/search-index"), anon.get("/api/stocks/search-index"))
    assert a.status_code == b.status_code == 200 and a.content == b.content and a.json()["rows"]
    assert calls == [False]                                # one build, in a worker thread
    assert t.worst < 0.3, t.worst


@pytest.mark.integration
async def test_a_screen_with_no_saved_list_is_worked_out_off_the_loop_and_shares_one_frame(app, monkeypatch):  # noqa: F811
    from finlit.presets import engine, service
    from finlit.presets.registry import ALL
    gold = await signed_in(app, "loop-gold@example.com", plan="gold")
    live = [p for p in ALL if p.status == "live" and p.kind not in ("gainers", "quickview")][:3]
    real_build, real_run, frames, runs = service.build_frame, engine.run, [], []

    async def counted_build(store, *a, **k):
        frames.append(1)
        return await real_build(store, *a, **k)

    def slow_run(fr, preset, active):
        runs.append(threading.current_thread() is threading.main_thread())
        busy(0.4)
        return real_run(fr, preset, active)

    monkeypatch.setattr(service, "build_frame", counted_build)
    monkeypatch.setattr(engine, "run", slow_run)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM preset_results")
    await app.state.store.redis.flushdb()
    service.reset_frame()
    async with Ticker() as t:
        got = [await gold.get(f"/api/screener/presets/{p.id}") for p in live]
    assert all(r.status_code == 200 for r in got), [r.text[:200] for r in got]
    assert len(frames) == 1                                # one frame for every list worked out meanwhile (before: one per list)
    assert runs and not any(runs)                          # each list worked out in a worker thread
    assert t.worst < 0.3, t.worst
    await gold.aclose()


@pytest.mark.integration
async def test_the_sector_history_is_built_off_the_loop_and_rendered_once(app, tmp_path, monkeypatch):  # noqa: F811
    import sector_fakes as fakes
    from finlit import sector_api
    from finlit import sector_data as sd
    monkeypatch.setenv("SECTOR_OUT_DIR", str(tmp_path / "out"))
    monkeypatch.setenv("SECTORS_ENABLED", "1")
    sd.clear_cache()
    sector_api._history_memo.clear()
    b = sd.building_dir(tmp_path / "out", "20261029-1934")
    fakes.make_release(b)
    sd.publish(b, tmp_path / "out", "20261029-1934")
    real, calls = sector_api.sector_history.build, []

    def slow(pages):
        calls.append(threading.current_thread() is threading.main_thread())
        busy(0.5)
        return real(pages)

    monkeypatch.setattr(sector_api.sector_history, "build", slow)
    gold = await signed_in(app, "loop-sector@example.com", plan="gold")
    try:
        async with Ticker() as t:
            a, b2 = await asyncio.gather(gold.get("/api/sector-history"), gold.get("/api/sector-history"))
        c = await gold.get("/api/sector-history")
        assert a.status_code == b2.status_code == c.status_code == 200
        assert a.content == b2.content == c.content and a.headers["etag"] == c.headers["etag"]
        assert calls == [False]                                # built once, in a worker thread; the later answers are the rendered copy
        assert t.worst < 0.3, t.worst
        assert (await gold.get("/api/sector-history", headers={"If-None-Match": a.headers["etag"]})).status_code == 304
        # the same bytes as the answer the route gave before: the payload written out per request
        expected = sector_api._reply(type("R", (), {"headers": {}})(), {**real([sd.read_json(sd.live_release() / "sectors" / f"{r['slug']}.json")
                                     for r in sd.read_json(sd.live_release() / "sectors" / "_board.json")["rows"] if sd.SLUG.match(str(r.get("slug", "")))]),
                                     "date": sd.read_json(sd.live_release() / "sectors" / "_board.json").get("date")}, time.perf_counter())
        assert expected.body == a.content
    finally:
        await gold.aclose()
        sd.clear_cache()
        sector_api._history_memo.clear()


class _Cyc:
    pass


def test_the_freeze_step_never_freezes_a_garbage_cycle_from_the_oldest_generation(monkeypatch):
    """18 Dec 2026 (the server's RAM): the step collected the young generations only and then froze everything, so a reference cycle that had
    reached the oldest generation and become garbage was frozen and kept until the next daily unfreeze (the website grew to about 870 MB a day).
    Now what is not frozen is collected in full first."""
    import weakref
    monkeypatch.setenv("GC_FREEZE", "on")
    noon_ist = calendar.timegm((2026, 12, 11, 6, 30, 0))
    try:
        held = []
        for _ in range(200):
            a, b = _Cyc(), _Cyc()
            a.other, b.other = b, a                       # a reference cycle: only the collector can free it
            held.append(a)
        del a, b
        gc.collect(1)
        gc.collect(1)                                     # the cycles survive two young collections: they are in the oldest generation
        alive = [weakref.ref(a) for a in held]
        held.clear()                                      # garbage now
        assert looplag.freeze_step(noon_ist) == "frozen"
        assert sum(r() is not None for r in alive) == 0   # freed, not frozen
    finally:
        gc.unfreeze()


def test_the_census_counts_frozen_objects_and_leaves_the_freeze_as_it_was():
    from finlit import webmem

    class Frozen:
        pass

    Frozen.__module__ = "finlit.fake"
    keep = [Frozen() for _ in range(30000)]
    try:
        gc.freeze()
        before = gc.get_freeze_count()
        out = webmem.census(top=60)
        names = {r["type"]: r["n"] for r in out["types"]}
        assert any(k.endswith("Frozen") and v >= 30000 for k, v in names.items())   # frozen objects are listed too
        assert out["frozen"] == before and gc.get_freeze_count() >= before and gc.isenabled()
    finally:
        gc.unfreeze()
        del keep
