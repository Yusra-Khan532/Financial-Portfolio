"""Website request paths that must not load numpy, pandas, scipy or sklearn (21 Dec 2026, memory headroom).

The website started at about 134 MB with those libraries left out (test_web_start_memory.py), yet held about 800 MB an hour later: features loaded
them on first use and never released them. Two of those loads did no maths at all:
  * diversification/api.unfinished_week, which builds the cache key of the diversification card, the equity portfolio page and My Investments
    BEFORE Redis is asked, imported diversification/calc.py (all four libraries at its top) for iso_week_key, a two-line date helper;
  * portfolio_page/meta.build_meta imported calc for size_band, which only calls finlit.sizes.size_of.
Both now use pandas-free code (diversification/weeks.py, finlit.sizes). The check runs in a fresh interpreter, so modules other tests imported cannot
hide or fake the result. The answers are unchanged: the same week keys and the same size codes as calc gives."""
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
HEAVY = ("numpy", "pandas", "scipy", "sklearn")

PROBE = """
import sys
from datetime import datetime
from finlit.api import create_app
create_app()
from finlit.diversification import api as div
week = div.unfinished_week(div.now_ist())
from finlit.portfolio_page.meta import build_meta
meta = build_meta(["AAA", "BBB", "CCC"], {"AAA": {"name": "A", "sector": "IT", "mcap": 250000}, "BBB": {"name": "B", "sector": "Banks", "mcap": 900},
                                          "CCC": {"name": "C", "sector": ""}}, {})
from finlit.sizes import size_of
from finlit.portfolio_page.meta import size_code
y, w, _ = div.now_ist().date().isocalendar()
assert week == f"{y}-W{w:02d}", week
assert [m["size"] for m in meta.values()] == [size_code(size_of(250000)), size_code(size_of(900)), "U"], meta
print(",".join(sorted(m for m in MODS if m in sys.modules and type(sys.modules[m]).__name__ != "_LazyModule")))
"""


def test_the_cache_key_and_the_portfolio_meta_load_no_heavy_library():
    env = dict(os.environ, PYTHONPATH=str(BACKEND),
               DATABASE_URL=os.environ.get("DATABASE_URL") or "postgresql://u:p@127.0.0.1:1/none",
               REDIS_URL=os.environ.get("REDIS_URL") or "redis://127.0.0.1:1/0")
    env.pop("ENVIRONMENT", None)
    out = subprocess.run([sys.executable, "-c", PROBE.replace("MODS", repr(HEAVY))], cwd=BACKEND, env=env, capture_output=True, text=True, timeout=180)
    assert out.returncode == 0, out.stderr[-2000:]
    loaded = out.stdout.strip().splitlines()[-1] if out.stdout.strip() else ""
    assert loaded == "", f"a cheap website path loads {loaded}: keep it out of diversification/calc.py"


def test_calc_reexports_the_very_same_week_helpers():
    from finlit.diversification import calc, weeks
    assert calc.iso_week_key is weeks.iso_week_key and calc.iso_week is weeks.iso_week


@pytest.mark.parametrize("d", [date(2026, 12, 21), date(2027, 1, 1), date(2026, 12, 31), date(2021, 1, 3), date(2020, 12, 31)])
def test_week_keys_are_the_iso_weeks(d):
    from finlit.diversification import weeks
    y, w, _ = d.isocalendar()
    assert weeks.iso_week_key(d) == f"{y}-W{w:02d}"
    assert weeks.iso_week([d.isoformat() + "T10:00:00"]) == [f"{y}-W{w:02d}"]


@pytest.mark.parametrize("mcap", [None, "", 0, -5, float("nan"), 1, 499.9, 500, 5000, 19999, 20000, 100000, 250000])
def test_build_meta_sizes_match_calc(mcap):
    from finlit.diversification import calc
    from finlit.portfolio_page.meta import build_meta, size_code
    meta = build_meta(["AAA"], {"AAA": {"name": "A", "sector": "IT", "mcap": mcap}}, {})
    assert meta["AAA"]["size"] == size_code(calc.size_band(mcap))
