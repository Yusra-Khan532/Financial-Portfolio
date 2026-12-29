"""MemJump: which request raised the website's memory (27 Dec 2026, task #912). Route template, size, time, uptime, the other requests running and
Python's pools after it; never the query, the member or the answer. Two short /proc reads per request (about 5 µs each, measured)."""
import asyncio
import json
import timeit

import pytest

from finlit import webmem as W


@pytest.fixture(autouse=True)
def _empty():
    W.JUMPS.clear()
    W._INFLIGHT[0] = 0
    W._STARTS[0] = 0
    yield
    W.JUMPS.clear()
    W._INFLIGHT[0] = 0


def test_a_small_rise_is_not_kept():
    assert W.note_jump("GET /api/x", 300.0, 319.9, 0) is None and not W.jumps()


def test_a_rise_of_the_threshold_is_kept_with_its_route_size_others_and_pools():
    e = W.note_jump("GET /api/forecast/{symbol}", 300.0, 452.4, 1, now=W.STARTED + 720, pools=lambda: {"arenasMb": 410.0, "usedMb": 271.0})
    assert e == {"route": "GET /api/forecast/{symbol}", "mb": 152.4, "rssMb": 452, "others": 1, "at": e["at"], "upMin": 12,
                 "arenasMb": 410.0, "usedMb": 271.0}
    assert W.jumps() == [e]


def test_pools_that_cannot_be_read_still_keep_the_jump():
    def boom():
        raise RuntimeError("no stats")
    e = W.note_jump("GET /a", 0.0, 50.0, 0, pools=boom)
    assert e is not None and "arenasMb" not in e


def test_the_newest_first_and_only_the_last_twenty():
    for n in range(25):
        W.note_jump(f"GET /r{n}", 0.0, 30.0, 0, pools=lambda: None)
    got = W.jumps()
    assert len(got) == W.JUMPS_KEEP and got[0]["route"] == "GET /r24" and got[-1]["route"] == "GET /r5"


def test_resident_mb_reads_statm_and_a_missing_file_gives_none(tmp_path):
    f = tmp_path / "statm"
    f.write_text("100000 25600 300 1 0 2000 0\n")
    assert W.resident_mb(str(f)) == pytest.approx(25600 * W._PAGE_MB)
    assert W.resident_mb(str(tmp_path / "none")) is None
    assert W.resident_mb() is not None                                       # this process, on Linux


def _run(app, scope):
    async def receive():
        return {"type": "http.request", "body": b""}

    async def send(_msg):
        return None
    asyncio.run(W.MemJump(app)(scope, receive, send))


def test_the_middleware_keeps_the_route_template_of_a_request_that_grew_memory_and_nothing_else(monkeypatch):
    seq = iter([300.0, 350.0])
    monkeypatch.setattr(W, "resident_mb", lambda *a: next(seq))
    monkeypatch.setattr(W, "pymalloc", lambda: {"arenasMb": 400.0, "usedMb": 260.0})

    class Route:
        path = "/api/forecast/{symbol}"

    async def app(scope, receive, send):
        scope["route"] = Route()                                             # the router sets this while it answers

    scope = {"type": "http", "method": "GET", "path": "/api/forecast/RELIANCE", "query_string": b"statement=standalone&token=secret",
             "headers": [(b"cookie", b"session=abc")]}
    _run(app, scope)
    [e] = W.jumps()
    assert e["route"] == "GET /api/forecast/{symbol}" and e["mb"] == 50.0 and e["others"] == 0 and e["arenasMb"] == 400.0
    text = json.dumps(e)
    assert "RELIANCE" not in text and "secret" not in text and "session" not in text and "statement" not in text


def test_the_middleware_counts_the_other_requests_running(monkeypatch):
    monkeypatch.setattr(W, "pymalloc", lambda: None)
    reads = iter([100.0, 100.0, 100.0, 180.0])     # a starts, b starts, b ends (no rise), a ends (+80 MB while b was running)

    def rss(*a):
        return next(reads)
    monkeypatch.setattr(W, "resident_mb", rss)
    gate = asyncio.Event()

    async def slow(scope, receive, send):
        await gate.wait()

    async def quick(scope, receive, send):
        gate.set()

    async def both():
        async def receive():
            return {"type": "http.request"}

        async def send(_m):
            return None
        a = asyncio.create_task(W.MemJump(slow)({"type": "http", "method": "GET", "path": "/a"}, receive, send))
        await asyncio.sleep(0)
        await W.MemJump(quick)({"type": "http", "method": "GET", "path": "/b"}, receive, send)
        await a
    asyncio.run(both())
    [e] = W.jumps()
    assert e["route"] == "GET /a" and e["mb"] == 80.0 and e["others"] == 1


def test_an_error_in_the_request_still_passes_through_and_the_count_returns_to_zero(monkeypatch):
    monkeypatch.setattr(W, "resident_mb", lambda *a: 10.0)

    async def broken(scope, receive, send):
        raise ValueError("boom")
    with pytest.raises(ValueError):
        _run(broken, {"type": "http", "method": "GET", "path": "/x"})
    assert W._INFLIGHT[0] == 0 and not W.jumps()


def test_non_http_traffic_is_passed_through_untouched(monkeypatch):
    called = []
    monkeypatch.setattr(W, "resident_mb", lambda *a: called.append(1) or 0.0)

    async def app(scope, receive, send):
        return None
    _run(app, {"type": "lifespan"})
    assert not called


def test_the_hourly_snapshot_carries_the_jumps(monkeypatch):
    W.note_jump("GET /api/x", 0.0, 25.0, 0, pools=lambda: None)
    monkeypatch.setattr(W, "holders", lambda *a, **k: [])
    snap = W.snapshot(with_census=False)
    assert snap["jumps"] and snap["jumps"][0]["route"] == "GET /api/x"


def test_the_two_reads_per_request_cost_microseconds():
    n = 2000
    per = timeit.timeit(W.resident_mb, number=n) / n
    assert per < 0.001       # under 1 ms per read even on a slow test machine (measured about 5 µs); a request already takes milliseconds


def test_the_website_installs_it_inside_the_route_tag():
    from finlit.api import create_app
    from tests.test_integration import make_settings
    app = create_app(make_settings())
    names = [m.cls.__name__ for m in app.user_middleware]
    assert "MemJump" in names and names.index("RequestTag") < names.index("MemJump")   # RequestTag stays outermost


def test_measure_names_the_websites_own_work_and_counts_overlapping_requests(monkeypatch):
    reads = iter([100.0, 190.0])
    monkeypatch.setattr(W, "resident_mb", lambda *a: next(reads))
    monkeypatch.setattr(W, "pymalloc", lambda: None)

    async def work():
        async with W.measure("task:sector-pages"):
            W._STARTS[0] += 2                     # two requests started while it built
    asyncio.run(work())
    [e] = W.jumps()
    assert e["route"] == "task:sector-pages" and e["mb"] == 90.0 and e["others"] == 2


def test_measure_lets_an_error_through_and_keeps_nothing_below_the_threshold(monkeypatch):
    monkeypatch.setattr(W, "resident_mb", lambda *a: 50.0)

    async def work():
        async with W.measure("warm:screener-table"):
            raise KeyError("x")
    with pytest.raises(KeyError):
        asyncio.run(work())
    assert not W.jumps()


def test_the_warm_ups_and_the_sector_keeper_are_measured():
    import inspect
    from finlit import api, sector_api
    src = inspect.getsource(api)
    for name in ("warm:search-index", "warm:universe-", "warm:screener-table", "warm:indices", "warm:results-calendar"):
        assert f'measure("{name}' in src or f'measure(f"{name}' in src, name
    assert 'measure("task:sector-pages")' in inspect.getsource(sector_api.pages_keeper)
