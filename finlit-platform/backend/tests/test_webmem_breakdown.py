"""Where the website process's memory lives (21 Dec 2026, memory headroom): /proc/self/smaps by kind, Python's small-object pools, the on-demand
tracemalloc window and its admin-only routes (finlit/webmem.py, finlit/webmem_api.py)."""
import asyncio
import sys
import time
import tracemalloc

import pytest

from finlit import webmem

SMAPS = """\
55d0c0000000-55d0c0100000 r-xp 00000000 08:01 1234                       /usr/local/bin/python3.13
Size:               1024 kB
Rss:                 800 kB
Swap:                  0 kB
55d0c2000000-55d0c6000000 rw-p 00000000 00:00 0                          [heap]
Size:              65536 kB
Rss:               40960 kB
Swap:              20480 kB
7f0000000000-7f0010000000 rw-p 00000000 00:00 0
Size:             262144 kB
Rss:              102400 kB
Swap:             153600 kB
7f0010000000-7f0010100000 rw-p 00000000 00:00 0
Size:               1024 kB
Rss:                 512 kB
Swap:                  0 kB
7f0020000000-7f0022000000 r--p 00000000 08:01 999                        /app/models/embed/model.onnx
Size:              32768 kB
Rss:               30720 kB
Swap:                  0 kB
7f0030000000-7f0031000000 r-xp 00000000 08:01 998                        /usr/local/lib/python3.13/site-packages/onnxruntime/capi/libonnxruntime.so (deleted)
Size:              16384 kB
Rss:               12288 kB
Swap:                  0 kB
7ffd00000000-7ffd00021000 rw-p 00000000 00:00 0                          [stack]
Size:                132 kB
Rss:                  64 kB
Swap:                  0 kB
7ffd00100000-7ffd00102000 r-xp 00000000 00:00 0                          [vdso]
Size:                  8 kB
Rss:                   8 kB
Swap:                  0 kB
"""


def test_breakdown_adds_up_smaps_by_kind(tmp_path):
    (tmp_path / "smaps").write_text(SMAPS)
    b = webmem.breakdown(str(tmp_path))
    assert b["mappings"] == 8
    assert b["heapMb"] == 60.0                       # 40 MB in RAM + 20 MB swapped
    assert b["anonMb"] == round((102400 + 153600 + 512 + 8) / 1024, 1)
    assert b["fileMb"] == round((800 + 30720 + 12288) / 1024, 1)
    assert b["stackMb"] == 0.1
    assert b["swapMb"] == 170.0
    assert b["bigAnonMb"] == [250.0]                 # the 1 MiB-or-less mapping is left out of the list (still counted in anonMb)
    assert b["files"][0] == {"name": "model.onnx", "mb": 30.0}
    assert {"name": "libonnxruntime.so", "mb": 12.0} in b["files"]   # base names only, "(deleted)" dropped
    assert all("/" not in f["name"] for f in b["files"])


def test_breakdown_is_none_without_smaps(tmp_path):
    assert webmem.breakdown(str(tmp_path)) is None


MALLOCSTATS = """\
Small block threshold = 512, in 32 size classes.
# arenas allocated total           =                   65
# arenas reclaimed                 =                    0
# arenas highwater mark            =                   65
# arenas allocated current         =                   65
65 arenas * 1048576 bytes/arena    =           68,157,440
# bytes in allocated blocks        =           66,666,464
# bytes in available blocks        =              348,608
Total                              =           68,157,440
"""


def test_parse_mallocstats():
    assert webmem.parse_mallocstats(MALLOCSTATS) == {"arenas": 65, "arenasMb": 65.0, "usedMb": 63.6}
    assert webmem.parse_mallocstats("nothing here") is None


@pytest.mark.skipif(not hasattr(sys, "_debugmallocstats") or not sys.platform.startswith("linux"), reason="CPython on Linux")
def test_pymalloc_reads_the_live_pools_and_restores_stderr(capfd):
    p = webmem.pymalloc()
    assert p and p["arenas"] > 0 and 0 < p["usedMb"] <= p["arenasMb"]
    print("still here", file=sys.stderr)              # fd 2 points at the terminal again
    assert "still here" in capfd.readouterr().err


def test_where_strips_the_machines_folders():
    assert webmem.where("/app/finlit/results.py") == "finlit/results.py"
    assert webmem.where("/usr/local/lib/python3.13/site-packages/asyncpg/pool.py") == "asyncpg/pool.py"
    assert webmem.where("/usr/local/lib/python3.13/json/decoder.py") == "lib/python3.13/json/decoder.py"
    assert webmem.where("<frozen importlib._bootstrap>") == "<frozen importlib._bootstrap>"


@pytest.fixture(autouse=True)
def _idle_trace():
    webmem.TRACE.clear()
    webmem.TRACE.update({"state": "idle"})
    yield
    if tracemalloc.is_tracing():
        tracemalloc.stop()
    webmem.TRACE.clear()
    webmem.TRACE.update({"state": "idle"})


KEEP: list = []


async def _allocating_sleep(_secs):
    KEEP.append([bytearray(64_000) for _ in range(200)])      # about 12 MB allocated in the window and still alive at its end


def test_trace_reports_where_the_window_allocated_and_switches_off():
    res = asyncio.run(webmem.trace(60, sleep=_allocating_sleep))
    KEEP.clear()
    assert res["state"] == "done" and res["seconds"] == 60 and not tracemalloc.is_tracing()
    assert res["tracedMb"] >= 10 and res["peakMb"] >= res["tracedMb"]
    top = res["top"][0]
    assert top["where"].endswith(".py:" + top["where"].rsplit(":", 1)[1]) and "test_webmem_breakdown.py" in top["where"]
    assert top["mb"] >= 10 and top["n"] >= 200
    assert len(res["top"]) <= webmem.TRACE_TOP and webmem.TRACE["state"] == "done"


def test_trace_window_is_clamped():
    async def no_wait(_s):
        return None
    assert asyncio.run(webmem.trace(1, sleep=no_wait))["seconds"] == webmem.TRACE_MIN_S
    assert asyncio.run(webmem.trace(10_000, sleep=no_wait))["seconds"] == webmem.TRACE_MAX_S


def test_only_one_trace_at_a_time_and_a_cancelled_one_is_cleaned_up():
    async def scenario():
        started = asyncio.Event()

        async def long_sleep(_s):
            started.set()
            await asyncio.sleep(60)

        task = asyncio.create_task(webmem.trace(60, sleep=long_sleep))
        await started.wait()
        assert webmem.TRACE["state"] == "running" and tracemalloc.is_tracing()
        with pytest.raises(RuntimeError):
            await webmem.trace(60, sleep=long_sleep)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert webmem.TRACE["state"] == "stopped" and webmem.TRACE["error"] == "CancelledError"
        assert not tracemalloc.is_tracing()

        async def no_wait(_s):
            return None
        assert (await webmem.trace(10, sleep=no_wait))["state"] == "done"       # the next one can start
    asyncio.run(scenario())


def test_the_hourly_snapshot_carries_the_split():
    snap = webmem.snapshot(with_census=False)
    assert "smaps" in snap and "pymalloc" in snap
    if sys.platform.startswith("linux"):
        assert snap["smaps"]["anonMb"] > 0 and snap["smaps"]["mappings"] > 0
        assert "files" not in snap["smaps"]          # the snapshots are public (/api/jobs/status): numbers only, no file names


def test_memory_body_shape():
    m = webmem.memory()
    assert set(m) == {"process", "smaps", "pymalloc"}


# ------------------------------------------------------------------ the admin routes
from test_auth import make_admin, new_client, signed_in  # noqa: E402
from test_auth import app  # noqa: E402,F401
from test_integration import ingested, make_settings, store  # noqa: E402,F401


@pytest.mark.integration
async def test_memory_routes_are_admin_only_and_the_trace_runs_in_the_background(app, monkeypatch):  # noqa: F811
    from finlit import webmem_api
    from finlit.auth import crypto
    real = webmem.trace

    async def quick(seconds):
        async def short(_s):
            await asyncio.sleep(0.2)
        return await real(seconds, sleep=short)
    monkeypatch.setattr(webmem_api.webmem, "trace", quick)
    async with new_client(app) as anon:
        assert (await anon.get("/api/admin/memory")).status_code == 401
        assert (await anon.post("/api/admin/memory/trace")).status_code == 401
    user = await signed_in(app, "mem-member@example.com")
    assert (await user.get("/api/admin/memory")).status_code == 403
    assert (await user.post("/api/admin/memory/trace")).status_code == 403
    boss = await make_admin(app, "mem-boss@example.com")
    assert (await boss.get("/api/admin/memory")).json()["detail"]["status"] == "mfa_required"
    secret = (await boss.post("/api/me/mfa/setup")).json()["secret"]
    await boss.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})
    body = (await boss.get("/api/admin/memory")).json()
    assert set(body) == {"process", "smaps", "pymalloc", "trace"} and body["trace"]["state"] == "idle"
    deep = (await boss.get("/api/admin/memory?deep=1")).json()["deep"]
    assert isinstance(deep["holders"], list) and deep["objects"] >= 0
    assert (await boss.post("/api/admin/memory/trace?seconds=5")).status_code == 422          # below the minimum
    assert (await boss.post("/api/admin/memory/trace?seconds=301")).status_code == 422        # above the maximum
    r = await boss.post("/api/admin/memory/trace?seconds=10")
    assert r.status_code == 202 and r.json()["trace"]["state"] == "running"
    assert (await boss.post("/api/admin/memory/trace?seconds=10")).status_code == 409         # one at a time
    for _ in range(50):
        await asyncio.sleep(0.1)
        if webmem.TRACE.get("state") == "done":
            break
    done = (await boss.get("/api/admin/memory")).json()["trace"]
    assert done["state"] == "done" and isinstance(done["top"], list) and not tracemalloc.is_tracing()
    ev = (await boss.get("/api/admin/audit")).json()["events"]
    assert any(e["action"] == "admin_memory_trace" and e["target"] == "seconds:10" for e in ev)


# ------------------------------------------------------------------ exact sizes of the biggest holders
def test_deep_size_counts_what_sampling_misses():
    # a cache like sector_data's: parsed JSON nested 5 levels deep. approx_size stops 3 levels down and counts the rest shallow.
    doc = {"industries": [{"name": f"i{i}", "rows": [{"sym": f"S{i}{j}", "vals": [float(k) for k in range(50)]} for j in range(40)]}
                          for i in range(20)]}
    cache = {("a.json", 1, 1): doc}
    exact = webmem.deep_size(cache, set(), [10_000_000])
    assert not exact["capped"] and exact["objects"] > 20 * 40 * 50
    assert exact["bytes"] > 5 * webmem.approx_size(cache)          # the estimate undercounts this many times over


def test_deep_size_never_walks_into_program_objects_and_respects_the_budget():
    import json as _json
    holder = {"fn": test_deep_size_counts_what_sampling_misses, "mod": _json, "cls": dict, "data": list(range(1000))}
    r = webmem.deep_size(holder, set(), [10_000_000])
    assert r["objects"] < 1100                                       # the dict, the list and its ints; not the module, the function or the class
    capped = webmem.deep_size({"data": [[i] for i in range(1000)]}, set(), [100])
    assert capped["capped"] and capped["objects"] == 100


def test_deep_holders_measures_each_object_once_biggest_first():
    import types
    shared = [str(i) * 20 for i in range(2000)]
    mod = types.ModuleType("finlit._memtest")
    mod.big = {"rows": [list(range(30)) for _ in range(500)], "shared": shared}
    mod.small = {"shared": shared}                                   # the same list: counted under the first holder only
    res = webmem.deep_holders(modules={"finlit._memtest": mod}, roots={})
    by = {h["name"]: h for h in res["holders"]}
    assert set(by) == {"finlit._memtest.big", "finlit._memtest.small"}
    assert by["finlit._memtest.big"]["mb"] > by["finlit._memtest.small"]["mb"]
    assert by["finlit._memtest.small"]["objects"] <= 2                # its dict (and key), the shared list already counted
    assert res["holders"][0]["name"] == "finlit._memtest.big" and res["objects"] > 0 and res["ms"] >= 0
    assert all({"name", "estMb", "mb", "objects", "capped"} == set(h) for h in res["holders"])


def test_heavy_loaded_names_real_modules_only():
    import types
    real = types.ModuleType("numpy")
    lazy = type("_LazyModule", (types.ModuleType,), {})("pandas")       # a lazymod placeholder never used: not loaded
    mods = {"numpy": real, "pandas": lazy, "scipy": None, "json": types.ModuleType("json")}
    assert webmem.heavy_loaded(mods) == ["numpy"]


def test_the_hourly_snapshot_names_the_heavy_modules_and_counts_modules():
    snap = webmem.snapshot(with_census=False)
    assert isinstance(snap["heavy"], list) and all(n in webmem.HEAVY for n in snap["heavy"])
    assert 100 < snap["modules"] <= len(sys.modules)                     # this test process has hundreds of modules
