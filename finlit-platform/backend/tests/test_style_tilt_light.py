"""The style tilt without pandas (diversification/tilt.py, 21 Dec 2026, memory headroom) gives the same numbers as the pandas version it replaced.

pandas_style_tilt below is the version calc.py had until this change, word for word (only renamed), kept here as the reference. The light version
must return an identical dict, float for float, on fixed universes and on randomised ones: ties, missing parts (None, NaN), numeric and non-numeric
strings, a part missing from the whole universe, repeated and unknown symbols, universes of 1 to 2,500 companies. And the portfolio page's style
tilt must no longer load numpy, pandas, scipy or sklearn into the website (a fresh interpreter, failing on the old code)."""
import math
import os
import random
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Sequence

import numpy as np
import pandas as pd
import pytest

from finlit.diversification import calc, tilt
from finlit.diversification.tilt import TILT_HIGH, TILT_LOW, TILT_PARTS

BACKEND = Path(__file__).resolve().parents[1]


def round_half_up(x: float) -> int:
    return int(np.floor(x + 0.5))


def pandas_style_tilt(universe: Sequence[Dict[str, Any]], symbols: Sequence[str]) -> Dict[str, Any]:
    """Average Prism part percentile of the list within the rated (or provisional) universe, equal weights, names only. universe: one dict per
    rated or provisional company with 'symbol' and the prism_* fields of TILT_PARTS (None where a part is missing)."""
    uni = pd.DataFrame(list(universe)).set_index("symbol")
    have = [s for s in symbols if s in uni.index]
    parts = []
    for field, name, high, low in TILT_PARTS:
        if field not in uni.columns:
            parts.append({"part": name, "listAverage": None, "universeMedian": None, "avgPercentile": None, "lean": None, "wording": None, "stocks": 0})
            continue
        col = pd.to_numeric(uni[field], errors="coerce")
        pct = col.rank(pct=True) * 100
        vals = col.loc[have].dropna()
        if vals.empty:
            parts.append({"part": name, "listAverage": None, "universeMedian": round(float(col.median()), 1), "avgPercentile": None, "lean": None, "wording": None, "stocks": 0})
            continue
        avg_pct = float(pct.loc[vals.index].mean())
        lean = "high" if avg_pct >= TILT_HIGH else "low" if avg_pct <= TILT_LOW else "typical"
        parts.append({"part": name, "listAverage": round(float(vals.mean()), 1), "universeMedian": round(float(col.median()), 1), "avgPercentile": round_half_up(avg_pct),
                      "lean": lean, "wording": high if lean == "high" else low if lean == "low" else None, "stocks": int(len(vals))})
    first = TILT_PARTS[0][0]
    return {"universe": int(uni[first].notna().sum()) if first in uni.columns else int(len(uni)), "notRated": [s for s in symbols if s not in have], "parts": parts}


def same(a: Any, b: Any) -> bool:
    """Equal, with NaN equal to NaN and floats compared exactly (bit for bit)."""
    if isinstance(a, float) and isinstance(b, float):
        return (math.isnan(a) and math.isnan(b)) or a == b
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


FIELDS = [f for f, *_ in TILT_PARTS]


def universe(rng: random.Random, n: int, kinds: Sequence[str], drop_field: bool = False) -> list:
    rows = []
    for i in range(n):
        r: Dict[str, Any] = {"symbol": f"S{i:04d}"}
        for f in FIELDS:
            k = rng.choice(kinds)
            r[f] = {"dec1": lambda: round(rng.uniform(0, 100), 1), "dec2": lambda: round(rng.uniform(0, 100), 2), "int": lambda: rng.randint(0, 10),
                    "none": lambda: None, "nan": lambda: float("nan"), "raw": lambda: rng.uniform(-5, 105),
                    "str": lambda: rng.choice(["5", "7.5", "abc", "", "1e2", "-3"])}[k]()
        rows.append(r)
    if drop_field:
        for r in rows:
            r.pop(FIELDS[2], None)
    return rows


def symbols_of(rng: random.Random, uni: list, k: int) -> list:
    names = [r["symbol"] for r in uni]
    pick = [rng.choice(names) for _ in range(k)]                    # repeats allowed, as a request may carry them
    return pick + (["NOTRATED", "XYZ"] if rng.random() < 0.5 else [])


CASES = [(seed, n, kinds) for seed in range(40) for n, kinds in [
    (1, ("dec1",)), (2, ("dec1", "none")), (7, ("int",)), (30, ("dec1", "none", "nan")), (300, ("dec2", "int", "none")),
    (2500, ("dec1", "dec2", "none")), (1200, ("raw", "nan")), (60, ("int", "none"))]]


@pytest.mark.parametrize("seed,n,kinds", CASES)
def test_same_numbers_as_pandas_on_randomised_universes(seed, n, kinds):
    rng = random.Random(seed * 7919 + n)
    uni = universe(rng, n, kinds, drop_field=(seed % 9 == 4))
    for k in (1, 3, 10, 25):
        syms = symbols_of(rng, uni, k)
        assert same(tilt.style_tilt(uni, syms), pandas_style_tilt(uni, syms)), (seed, n, kinds, k)


def test_same_numbers_with_strings_in_the_columns():
    rng = random.Random(11)
    for n in (5, 40, 400):
        uni = universe(rng, n, ("dec1", "str", "none"))
        syms = symbols_of(rng, uni, 12)
        assert same(tilt.style_tilt(uni, syms), pandas_style_tilt(uni, syms))


def test_same_numbers_on_the_fixtures_and_edge_lists():
    uni = [{"symbol": "A", "prism_fundamental": 80.0, "prism_valuation": None, "prism_quality": 50.0, "prism_risk": 10.0, "prism_st_score": 50.0, "prism_lt_score": 50.0},
           {"symbol": "B", "prism_fundamental": 80.0, "prism_valuation": 20.0, "prism_quality": 50.0, "prism_risk": 90.0, "prism_st_score": 50.0, "prism_lt_score": 51.0},
           {"symbol": "C", "prism_fundamental": 10.0, "prism_valuation": 70.0, "prism_quality": None, "prism_risk": 30.0, "prism_st_score": 49.95, "prism_lt_score": 50.05}]
    for syms in (["A"], ["A", "B"], ["A", "A", "C"], ["NOTRATED"], [], ["C", "B", "A", "Z"]):
        assert same(tilt.style_tilt(uni, syms), pandas_style_tilt(uni, syms)), syms
    for bad in ([], [{"prism_fundamental": 1.0}]):
        with pytest.raises(KeyError):
            pandas_style_tilt(bad, ["A"])
        with pytest.raises(KeyError):
            tilt.style_tilt(bad, ["A"])


def test_calc_reexports_the_light_version():
    assert calc.style_tilt is tilt.style_tilt and calc.tilt_sentence is tilt.tilt_sentence and calc.TILT_PARTS is tilt.TILT_PARTS
    assert (calc.TILT_HIGH, calc.TILT_LOW) == (TILT_HIGH, TILT_LOW) == (65, 35)
    for x in (79.5, 79.49, 0.0, 34.5, 64.5, 100.0):
        assert tilt.round_half_up(x) == calc.round_half_up(x) == round_half_up(x)


PROBE = """
import sys
from finlit.api import create_app
create_app()
from finlit.diversification import tilt
uni = [{"symbol": "A", "prism_fundamental": 80.0, "prism_valuation": 20.0, "prism_quality": 50.0, "prism_risk": 10.0, "prism_st_score": 50.0, "prism_lt_score": 50.0},
       {"symbol": "B", "prism_fundamental": 60.0, "prism_valuation": 70.0, "prism_quality": 40.0, "prism_risk": 90.0, "prism_st_score": 52.0, "prism_lt_score": 51.0}]
t = tilt.style_tilt(uni, ["A"])
t["sentence"] = tilt.tilt_sentence(t["parts"])
assert t["universe"] == 2 and len(t["parts"]) == 6
print(",".join(sorted(m for m in MODS if m in sys.modules and type(sys.modules[m]).__name__ != "_LazyModule")))
"""


def test_the_style_tilt_loads_no_heavy_library():
    env = dict(os.environ, PYTHONPATH=str(BACKEND),
               DATABASE_URL=os.environ.get("DATABASE_URL") or "postgresql://u:p@127.0.0.1:1/none",
               REDIS_URL=os.environ.get("REDIS_URL") or "redis://127.0.0.1:1/0")
    env.pop("ENVIRONMENT", None)
    out = subprocess.run([sys.executable, "-c", PROBE.replace("MODS", repr(("numpy", "pandas", "scipy", "sklearn")))], cwd=BACKEND, env=env,
                         capture_output=True, text=True, timeout=180)
    assert out.returncode == 0, out.stderr[-2000:]
    loaded = out.stdout.strip().splitlines()[-1] if out.stdout.strip() else ""
    assert loaded == "", f"the style tilt loads {loaded}: keep it out of numpy and pandas"


def test_both_pages_take_the_tilt_from_the_light_module():
    """The diversification card and the equity portfolio page add the tilt after their cache, on every view: they must use tilt.py, never calc.py."""
    for f in ("finlit/diversification/api.py", "finlit/portfolio_page/api.py"):
        src = (BACKEND / f).read_text()
        assert "tilt_mod.style_tilt(" in src and "tilt_mod.tilt_sentence(" in src, f
        assert "calc.style_tilt(" not in src and "calc.tilt_sentence(" not in src, f
