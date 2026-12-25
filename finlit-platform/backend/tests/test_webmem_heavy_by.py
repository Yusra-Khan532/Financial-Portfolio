"""webmem.watch_heavy (22 Dec 2026, memory headroom): which route first loaded each heavy library.

The website's hourly snapshot showed numpy and pandas arriving between two readings at night (modules 1,442 -> 1,874) with nothing to say which
request brought them. The watcher notes the route template and the first FinLit module on the stack when a heavy library really loads, and must
never change an import. Each case runs in a fresh interpreter, so a library another test imported cannot hide the first load."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]


def run(code: str) -> dict:
    env = {**os.environ, "PYTHONPATH": str(BACKEND)}
    env.pop("ENVIRONMENT", None)
    out = subprocess.run([sys.executable, "-c", textwrap.dedent(code)], capture_output=True, text=True, env=env, cwd=str(BACKEND), timeout=120)
    assert out.returncode == 0, out.stderr[-3000:]
    return json.loads(out.stdout.strip().splitlines()[-1])


SCOPE = """
import json, sys, types
from finlit import webmem, looplag
class Route:
    path = "/api/portfolio/page"
def in_request(fn, path="/api/portfolio/page", method="POST"):
    Route.path = path
    tok = looplag.current_scope.set({"type": "http", "method": method, "route": Route(), "path": "/api/portfolio/page/RELIANCE",
                                     "query_string": b"user=42&token=SECRETTOKEN", "headers": [(b"cookie", b"finlit_session=SESSIONCOOKIE")]})
    try:
        return fn()
    finally:
        looplag.current_scope.reset(tok)
"""


def test_first_load_names_the_route_and_the_finlit_module():
    got = run(SCOPE + """
assert "pandas" not in sys.modules and "numpy" not in sys.modules
webmem.watch_heavy()
mod = types.ModuleType("finlit.fake_feature")
exec("def compute():\\n    import pandas\\n    return pandas.Series([1.0, 2.0]).sum()", mod.__dict__)
sys.modules["finlit.fake_feature"] = mod
total = in_request(mod.compute)
print(json.dumps({"total": float(total), "by": webmem.heavy_by(), "snap": "heavyBy" in webmem.snapshot(with_census=False)}))
""")
    assert got["total"] == 3.0
    assert got["snap"] is True
    pandas = got["by"]["pandas"]
    assert pandas["route"] == "POST /api/portfolio/page"          # the route template, never the symbol in the path
    assert pandas["via"] == "finlit.fake_feature"
    assert set(pandas) == {"route", "via", "at", "upMin"}
    assert got["by"]["numpy"]["route"] == "POST /api/portfolio/page"   # pandas brought numpy in the same request
    blob = json.dumps(got["by"])
    for leak in ("RELIANCE", "user=42", "SECRETTOKEN", "SESSIONCOOKIE", "42"):   # no symbol, member id, query string or cookie
        assert leak not in blob.replace(got["by"]["pandas"]["at"], "").replace(got["by"]["numpy"]["at"], "")


def test_the_watcher_never_changes_an_import():
    got = run(SCOPE + """
import importlib.util
webmem.watch_heavy()
webmem.watch_heavy()
finders = [f for f in sys.meta_path if isinstance(f, webmem._HeavyWatch)]
none_found = finders[0].find_spec("numpy._core") is None and finders[0].find_spec("json") is None
import numpy
same = numpy is sys.modules["numpy"] and importlib.util.find_spec("numpy").origin.endswith("__init__.py")
print(json.dumps({"finders": len(finders), "none": none_found, "same": same, "arr": float(numpy.arange(4).sum())}))
""")
    assert got == {"finders": 1, "none": True, "same": True, "arr": 6.0}


def test_a_lazy_placeholder_is_credited_to_its_first_use_not_the_start():
    got = run(SCOPE + """
webmem.watch_heavy()
from finlit.lazymod import lazy
np = lazy("numpy")                       # what ask/ownvec.py does at the website's start: only the top-level name is looked up
at_start = webmem.heavy_by()
total = in_request(lambda: float(np.arange(5).sum()), path="/api/ask")
print(json.dumps({"start": at_start, "total": total, "by": webmem.heavy_by()}))
""")
    assert got["start"] == {}
    assert got["total"] == 10.0
    assert got["by"]["numpy"]["route"] == "POST /api/ask"


def test_a_library_loaded_before_is_not_credited_to_a_later_request():
    got = run(SCOPE + """
import numpy                             # loaded before the watcher (at the start, say)
webmem.watch_heavy()
in_request(lambda: __import__("numpy.polynomial"), path="/api/forecast/{symbol}", method="GET")
print(json.dumps({"by": webmem.heavy_by()}))
""")
    assert got["by"] == {}


def test_a_broken_route_reader_never_stops_the_import():
    got = run(SCOPE + """
webmem.watch_heavy()
looplag.route_of = None                  # calling it raises: the watcher must swallow that and the import must still work
import numpy
print(json.dumps({"ok": float(numpy.ones(3).sum()), "by": webmem.heavy_by()}))
""")
    assert got["ok"] == 3.0
    assert got["by"]["numpy"]["route"] is None


def test_outside_a_request_the_route_is_blank_and_the_module_still_named():
    got = run(SCOPE + """
webmem.watch_heavy()
mod = types.ModuleType("finlit.some_job_part")
exec("def go():\\n    import numpy\\n    return 1", mod.__dict__)
sys.modules["finlit.some_job_part"] = mod
mod.go()
print(json.dumps({"by": webmem.heavy_by()}))
""")
    assert got["by"]["numpy"]["route"] is None
    assert got["by"]["numpy"]["via"] == "finlit.some_job_part"


def test_the_website_start_turns_it_on_next_to_watch_root():
    src = (BACKEND / "finlit" / "api.py").read_text()
    i = src.index('hostwatch.webmem.watch_root("app.state", app.state)')
    j = src.index("hostwatch.webmem.watch_heavy()")
    assert 0 < j - i < 200


def test_the_first_importer_is_kept_and_later_ones_never_overwrite_it():
    got = run(SCOPE + """
webmem.watch_heavy()
in_request(lambda: __import__("numpy"), path="/api/forecast/{symbol}", method="GET")
first = webmem.heavy_by()["numpy"]
in_request(lambda: __import__("numpy.polynomial"), path="/api/portfolio/page")        # a new submodule, another route
in_request(lambda: __import__("numpy.random"), path="/api/lab/backtest")
in_request(lambda: __import__("pandas"), path="/api/portfolio/risk")                 # another library: its own first record
print(json.dumps({"first": first, "by": webmem.heavy_by()}))
""")
    assert got["by"]["numpy"] == got["first"]
    assert got["by"]["numpy"]["route"] == "GET /api/forecast/{symbol}"
    assert got["by"]["pandas"]["route"] == "POST /api/portfolio/risk"


def test_without_the_hook_nothing_is_recorded_and_the_snapshot_still_works():
    got = run(SCOPE + """
import numpy
snap = webmem.snapshot(with_census=False)
print(json.dumps({"by": snap["heavyBy"], "heavy": snap["heavy"], "hooked": any(isinstance(f, webmem._HeavyWatch) for f in sys.meta_path)}))
""")
    assert got == {"by": {}, "heavy": ["numpy"], "hooked": False}


def test_the_cost_per_import_lookup_is_negligible():
    got = run(SCOPE + """
import time
webmem.watch_heavy()
w = next(f for f in sys.meta_path if isinstance(f, webmem._HeavyWatch))
names = ["json.decoder", "finlit.results", "starlette.routing", "pydantic.main", "asyncpg.pool"] * 40000
t0 = time.perf_counter()
for n in names:
    w.find_spec(n)
per = (time.perf_counter() - t0) / len(names)
print(json.dumps({"ns": per * 1e9, "by": webmem.heavy_by()}))
""")
    print(f"find_spec on a non-heavy name: {got['ns']:.0f} ns per lookup")
    assert got["by"] == {}
    assert got["ns"] < 20_000            # measured locally at about 0.6 µs; a module import itself takes about 100 µs to several ms
