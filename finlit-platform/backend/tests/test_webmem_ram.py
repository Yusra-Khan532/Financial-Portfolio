"""The website's own memory and what in it holds the most (finlit/webmem.py, 18 Dec 2026: the website grew to about 870 MB in 12 hours)."""
import asyncio
import json
import os
import subprocess
import sys
import types
from collections import OrderedDict
from pathlib import Path

from finlit import hostwatch as H
from finlit import webmem as W

BACKEND = Path(__file__).resolve().parents[1]


def test_process_reads_the_process_and_its_container_and_leaves_out_what_is_missing(tmp_path):
    proc, cg = tmp_path / "self", tmp_path / "cg"
    proc.mkdir()
    cg.mkdir()
    (proc / "status").write_text("Name:\tpython\nVmRSS:\t  307200 kB\nVmSwap:\t  102400 kB\nThreads:\t9\n")
    (cg / "memory.current").write_text(str(450 * 1048576) + "\n")
    (cg / "memory.swap.current").write_text(str(500 * 1048576) + "\n")
    (cg / "memory.stat").write_text("anon 454557696\nfile 5914624\n")
    out = W.process(str(proc), str(cg), now=W.STARTED + 600)
    assert (out["webRssMb"], out["webSwapMb"], out["webCgMb"], out["webCgSwapMb"], out["webAnonMb"], out["webUpMin"]) == (300, 100, 450, 500, 434, 10)
    assert out["pyBlocksK"] > 0
    bare = W.process(str(tmp_path / "none"), str(tmp_path / "none"))
    assert set(bare) == {"pyBlocksK", "webUpMin"}


def test_holders_rank_the_biggest_containers_and_objects_by_code_name_only():
    class Holder:
        pass

    Holder.__module__ = "finlit.fake"
    h = Holder()
    h.rows = {i: "x" * 1000 for i in range(3000)}                 # about 3 MB inside an object of a FinLit class
    mod = types.ModuleType("finlit.fake")
    mod.BIG = {f"k{i}": list(range(50)) for i in range(20000)}   # the biggest
    mod.SMALL = [1, 2, 3]                                       # under 0.05 MB: left out
    mod.OBJ = h
    mod.cache = OrderedDict((i, b"y" * 500) for i in range(2000))
    other = types.ModuleType("pandas_like")
    other.HUGE = {i: "z" * 1000 for i in range(50000)}           # not a FinLit module: never read
    top = W.holders({"finlit.fake": mod, "pandas_like": other})
    names = [t["name"] for t in top]
    assert names[0] == "finlit.fake.BIG" and "finlit.fake.OBJ" in names and "finlit.fake.cache" in names
    assert "finlit.fake.SMALL" not in names and not any(n.startswith("pandas_like") for n in names)
    big = top[0]
    assert big["n"] == 20000 and 5 < big["mb"] < 40
    assert set(big) == {"name", "mb", "n"}                        # code names and sizes: never a key or a value


def test_the_scan_never_loads_a_lazily_named_module():
    """finlit/lazymod.py names anthropic, openai and numpy lazily; one attribute read would load them (about 100 MB): the scan reads none."""
    probe = ("import sys\nfrom finlit.lazymod import lazy\nimport types\nm = types.ModuleType('finlit.probe')\nm.np = lazy('colorsys')\n"
             "m.box = {'mod': m.np}\nsys.modules['finlit.probe'] = m\nfrom finlit import webmem\nwebmem.watch_root('r', m)\nwebmem.holders()\n"
             "webmem.census()\n"
             "print(type(sys.modules['colorsys']).__name__)")
    out = subprocess.run([sys.executable, "-c", probe], cwd=BACKEND, env=dict(os.environ, PYTHONPATH=str(BACKEND)), capture_output=True, text=True,
                         timeout=60)
    assert out.returncode == 0, out.stderr[-2000:]
    assert out.stdout.split()[-1] == "_LazyModule"


def test_a_snapshot_is_quick_and_carries_the_process_figures():
    snap = W.snapshot()
    assert {"t", "upMin", "rssMb", "pyBlocksK", "scanMs", "top", "objects", "censusMs"} <= set(snap)
    assert isinstance(snap["top"], list)
    json.dumps(snap)
    # The speed is measured in a fresh process that has loaded the website (finlit.api), as the live web process has, with a large holder added
    # (a 1,000,000-entry module dict, about 450 MB), not in this test process: a CI shard's process carries threads the earlier test files left
    # running, and scanMs is wall-clock time (21 Dec 2026: 6.3 s after the shards were regrouped). Measured: the scan samples sizes and takes about
    # 10 ms with that holder; a scan that walked it in full would take about 4.3 s and fail the same 2 s limit.
    code = ("import json, finlit.api, finlit.webmem as W\n"
            "finlit.api._ci_load = {f'k{i}': [i, str(i), {'v': i}] for i in range(1_000_000)}\n"
            "s = W.snapshot()\n"
            "assert any(t['name'] == 'finlit.api._ci_load' for t in s['top']), s['top']\n"
            "print(json.dumps({'scanMs': s['scanMs'], 'censusMs': s['censusMs'], 'top': len(s['top'])}))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120, cwd=str(Path(__file__).resolve().parents[1]),
                         env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])})
    fresh = json.loads(out.stdout.strip().splitlines()[-1])
    assert fresh["scanMs"] < 2000, fresh


class KeyedRedis:
    def __init__(self):
        self.lists = {}

    async def lpush(self, k, v):
        self.lists.setdefault(k, []).insert(0, v)

    async def ltrim(self, k, a, b):
        self.lists[k] = self.lists.get(k, [])[a:b + 1]

    async def lrange(self, k, a, b):
        return self.lists.get(k, [])[a:b + 1]


def test_the_watch_keeps_a_holders_snapshot_beside_the_samples(tmp_path, monkeypatch):
    monkeypatch.setattr(H, "HOLDERS_EVERY", 3)
    monkeypatch.setattr(H, "HOLDERS_FIRST", 1)
    # the census walks every object of the process: in a test process holding thousands of tests it takes longer than the watch's interval,
    # so this test (about the keeping, not the census) counts nothing and waits for the first snapshot instead of a fixed time
    monkeypatch.setattr(W, "census", lambda top=W.CENSUS_TOP: {"tracked": 0, "types": [], "uncollected": 0, "gcCounts": [0, 0, 0]})
    r = KeyedRedis()

    async def go():
        t = asyncio.create_task(H.run(r, H.HostSampler(str(tmp_path)), interval=0.01))
        for _ in range(500):
            await asyncio.sleep(0.02)
            if r.lists.get(W.HOLDERS_KEY):
                break
        t.cancel()

    asyncio.run(go())
    snaps = asyncio.run(W.recent(r))
    assert snaps and "top" in snaps[0] and len(snaps) <= W.HOLDERS_KEEP
    assert asyncio.run(H.recent(r))                               # the minute samples are kept as before, under their own key


def test_live_samples_carry_the_website_figures():
    s = H.HostSampler().sample()
    assert "pyBlocksK" in s and "webUpMin" in s


def test_the_census_counts_tracked_objects_by_type_with_names_only():
    class Row:
        pass

    Row.__module__ = "finlit.fake"
    keep = [Row() for _ in range(60000)]                          # the most numerous FinLit type in the process
    out = W.census(top=40)
    rows = {r["type"]: r for r in out["types"]}
    assert rows["finlit.fake.test_the_census_counts_tracked_objects_by_type_with_names_only.<locals>.Row"]["n"] >= 60000
    assert out["tracked"] >= 60000 and set(out["types"][0]) == {"type", "n", "mb"}
    assert isinstance(out["uncollected"], int) and len(out["gcCounts"]) == 3
    del keep


def test_a_watched_root_is_looked_into_and_a_finlit_object_in_it_attribute_by_attribute():
    class Store:
        pass

    class State:
        pass

    Store.__module__ = "finlit.fake"
    st = Store()
    st._rows = {i: "r" * 500 for i in range(4000)}
    state = State()
    state._state = {"store": st, "cache": {i: b"c" * 800 for i in range(3000)}, "small": 1}
    names = [h["name"] for h in W.holders(modules={}, roots={"app.state": state})]
    assert set(names[:2]) == {"app.state.cache", "app.state.store._rows"}
    assert "app.state.small" not in names
