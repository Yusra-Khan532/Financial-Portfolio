"""Ownership insights without numpy and pandas in the website (23 Dec 2026, memory headroom, workspace task #912).

The website's hourly snapshot (webmem heavyBy, #2295) named GET /api/stocks/{symbol}/ownership-insights (via finlit.ownership_insights) as what
loaded numpy and pandas into the website at 03:22 UTC, 70 min after a start; they then stayed for the life of the process. The engine,
finlit_technicals/ownership.py, is plain Python, but `from finlit_technicals import ownership` ran the package's __init__, which imports the
technicals engine (numpy, pandas, openpyxl). It is now loaded by path, as sector_api.py and stress/__init__.py already load public.py and stress.py."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
FX = json.loads((BACKEND / "finlit_technicals" / "tests" / "fixtures" / "ownership.json").read_text(encoding="utf-8"))
SYMBOLS = [k for k in FX if not k.startswith("_")]


def run(code: str) -> dict:
    env = {**os.environ, "PYTHONPATH": str(BACKEND)}
    env.pop("ENVIRONMENT", None)
    out = subprocess.run([sys.executable, "-c", textwrap.dedent(code)], capture_output=True, text=True, env=env, cwd=str(BACKEND), timeout=180)
    assert out.returncode == 0, out.stderr[-3000:]
    return json.loads(out.stdout.strip().splitlines()[-1])


COMPUTE = """
import json, sys
from pathlib import Path
FX = json.loads(Path("finlit_technicals/tests/fixtures/ownership.json").read_text(encoding="utf-8"))
from finlit import ownership_insights as oi
def premium_of(sym):
    st, p = FX[sym].get("structure") or {"periods": []}, FX[sym]
    structure = [{"category": k, "history": [{"period": per, "value": v} for per, v in zip(st["periods"], vals)]} for k, vals in st.items() if k != "periods"]
    group = {"dii": "Institutions Domestic", "fii": "Institutions Foreign", "public": "Non-Institutions", "government": "Government"}
    details = {}
    for name, g, now, ago in p.get("holders") or []:
        details.setdefault(group[g], []).append({"label": name, "history": [{"value": now}, {}, {}, {}, {"value": ago}]})
    return {"ownershipStructure": structure, "shareholdingDetails": [{"label": k, "children": v} for k, v in details.items()]}
views = {}
for sym in [k for k in FX if not k.startswith("_")]:
    body = {"periods": FX[sym]["periods"], "series": FX[sym]["series"]}
    extra = oi.extra_from_premium(sym, body, premium_of(sym))
    views[sym] = {"bare": oi.build_view(sym, body, None), "full": oi.build_view(sym, body, extra), "extra": extra,
                  "text": oi._ownership().as_text(oi.build_view(sym, body, extra))}
"""


def test_the_route_builds_the_view_without_numpy_pandas_or_the_technicals_package():
    got = run(COMPUTE + """
heavy = sorted(m for m in ("numpy", "pandas", "scipy", "openpyxl", "finlit_technicals") if m in sys.modules)
print(json.dumps({"heavy": heavy, "n": len(views), "same": oi._ownership() is oi._ownership()}))
""")
    assert got["heavy"] == []
    assert got["n"] == len(SYMBOLS) >= 5
    assert got["same"] is True


def test_every_answer_is_the_same_as_through_the_package():
    """Same file, same code: the by-path engine and the package's module give identical views, extras and texts for every fixture company,
    with and without the premium part."""
    light = run(COMPUTE + "print(json.dumps(views, sort_keys=True, default=str))")
    package = run(COMPUTE.replace("from finlit import ownership_insights as oi", """from finlit import ownership_insights as oi
from finlit_technicals import ownership as _pkg
oi._ownership = lambda: _pkg""") + "print(json.dumps(views, sort_keys=True, default=str))")
    assert light == package
    assert set(light) == set(SYMBOLS)
    assert any(v["full"]["facts"]["top_holders"] for v in light.values())      # the premium part reached the analysis somewhere


def test_the_engine_is_the_vendored_file_and_no_package_import_is_left():
    src = (BACKEND / "finlit" / "ownership_insights.py").read_text()
    assert "from finlit_technicals import" not in src and "import finlit_technicals" not in src
    got = run("""
import json
from finlit import ownership_insights as oi
print(json.dumps({"file": oi._ownership().__file__.replace("\\\\", "/")}))
""")
    assert got["file"].endswith("finlit_technicals/ownership.py")
