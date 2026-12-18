"""The website process starts without pandas and scipy (18 Dec 2026, the server's RAM).

The 2 GB server was swapping all the time (1.5-1.8 GB of swap in use, the disk busy 99%). The website process loaded pandas, numpy and scipy at
start only because portfolio_page/api.py imported inputs.py for build_meta: 278 MB before any request, about 140 MB of it pandas and scipy, inside
its 500 MB limit and twice over while a deploy runs two website containers. build_meta now lives in portfolio_page/meta.py (no pandas) and the
pandas part is imported inside the worker-thread functions that use it. Measured locally: 278 MB -> 196 MB at start.
Part 2: the AI SDKs (anthropic, openai) and numpy load on first use (finlit/lazymod.py; the forecast router imports its numpy modules inside the
handlers): 196 MB -> 134 MB. A lazily named module sits in sys.modules unloaded (its type is importlib's _LazyModule), so only modules that
really ran count.

The check runs in a fresh interpreter, so modules other tests imported cannot hide or fake the result."""
import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
HEAVY_NOT_AT_START = ("pandas", "scipy", "numpy", "anthropic", "openai", "sklearn", "onnxruntime", "reportlab", "pdfplumber")

PROBE = """
import sys
from finlit.api import create_app
create_app()
print(",".join(sorted(m for m in {mods} if m in sys.modules and type(sys.modules[m]).__name__ != "_LazyModule")))
"""


def test_creating_the_website_app_loads_no_pandas_or_scipy():
    env = dict(os.environ, PYTHONPATH=str(BACKEND),
               DATABASE_URL=os.environ.get("DATABASE_URL") or "postgresql://u:p@127.0.0.1:1/none",
               REDIS_URL=os.environ.get("REDIS_URL") or "redis://127.0.0.1:1/0")
    out = subprocess.run([sys.executable, "-c", PROBE.format(mods=repr(HEAVY_NOT_AT_START))], cwd=BACKEND, env=env,
                         capture_output=True, text=True, timeout=180)
    assert out.returncode == 0, out.stderr[-2000:]
    loaded = out.stdout.strip().splitlines()[-1] if out.stdout.strip() else ""
    assert loaded == "", f"the website process imports {loaded} at start: import it inside the function that needs it"


def test_the_portfolio_meta_is_the_same_object_from_both_modules():
    """inputs.py re-exports the pandas-free meta, so every caller that imports build_meta or size_code from inputs gets the very same function."""
    from finlit.portfolio_page import inputs, meta
    assert inputs.build_meta is meta.build_meta and inputs.size_code is meta.size_code and inputs.SIZE_CODE is meta.SIZE_CODE
    assert meta.size_code("Large") == "L" and meta.size_code(None) == "U"


def test_a_lazy_module_loads_on_first_use_and_is_the_real_module():
    """lazymod.lazy gives the module the import would give: the first attribute read loads it, exceptions and classes are the real ones."""
    probe = ("import sys\nfrom finlit.lazymod import lazy\nm = lazy('colorsys')\nprint(type(m).__name__)\nm.rgb_to_hsv(0.1, 0.2, 0.3)\n"
             "import colorsys\nprint(type(m).__name__, m is colorsys, lazy('colorsys') is m)")
    out = subprocess.run([sys.executable, "-c", probe], cwd=BACKEND, env=dict(os.environ, PYTHONPATH=str(BACKEND)), capture_output=True, text=True,
                         timeout=60)
    assert out.returncode == 0, out.stderr[-2000:]
    assert out.stdout.split() == ["_LazyModule", "module", "True", "True"]


def test_the_engine_names_both_providers_errors():
    from finlit.ask import engine
    import anthropic
    import openai
    assert engine.provider_errors() == (anthropic.APIError, openai.APIError)
