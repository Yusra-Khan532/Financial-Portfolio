"""Run the bench sets through the FULL live chain (tests/bench/fullchain.py) and write every reply, then the sets' own keys' tallies.

    BENCH_OUT=/tmp/bench BENCH_SETS=bank60,claims10,set5 BENCH_EXPLAIN=on,off \\
        TEST_DATABASE_URL=... TEST_REDIS_URL=... python -m pytest -q -p no:cacheprovider tests/bench/run_bench.py

Needs Postgres and Redis like the integration tests. Measurement only: this file is named outside test_*.py, so the suite never collects it;
it runs only when named. Writes <BENCH_OUT>/<set>_<on|off>.json (every reply in full) and <BENCH_OUT>/summary.json."""
import collections
import itertools
import json
import os
from pathlib import Path

import pytest

from test_auth import app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

from .fullchain import run
from . import sets as S

_n = itertools.count(1)


async def _member(app_):
    return await signed_in(app_, f"bench{next(_n)}@example.com", plan="gold")


def _tally(name, replies):
    if name == "bank60":
        items = {it[0]: it for it in S.ITEMS}
        verdicts = [S.judge(items[r["id"]], r["text"]) for r in replies]
    elif name == "claims10":
        items = {it[0]: it for it in S.CLAIMS}
        verdicts = [S.judge_claim(items[r["id"]], r["text"]) for r in replies]
    else:
        return {}, [None] * len(replies)
    return dict(collections.Counter(verdicts)), verdicts


@pytest.mark.integration
async def test_bench(app):  # noqa: F811
    out = Path(os.environ.get("BENCH_OUT") or "/tmp/bench")
    out.mkdir(parents=True, exist_ok=True)
    want = [x.strip() for x in (os.environ.get("BENCH_SETS") or "bank60,claims10,set5").split(",") if x.strip()]
    modes = [x.strip() for x in (os.environ.get("BENCH_EXPLAIN") or "on").split(",") if x.strip()]
    table = {"bank60": (S.BANK60_COMPANIES, S.BANK60), "claims10": (S.BANK60_COMPANIES, S.CLAIMS10), "set5": (S.SET5_COMPANIES, S.SET5),
             "probe25": (S.PROBE25_COMPANIES, S.PROBE25)}
    summary = {}
    for name in want:
        companies, items = table[name]
        for mode in modes:
            replies = await run(app, lambda: _member(app), companies, [q for _, q in items], explain=(mode == "on"))
            for (i, _), r in zip(items, replies):
                r["id"] = i
            counts, verdicts = _tally(name, replies)
            for r, v in zip(replies, verdicts):
                r["verdict"] = v
            (out / f"{name}_{mode}.json").write_text(json.dumps(replies, indent=1, ensure_ascii=False))
            summary[f"{name}_{mode}"] = {"n": len(replies), "tally": counts, "paths": dict(collections.Counter(
                (r["done"] or {}).get("card") or (r["done"] or {}).get("fallback") or (r["done"] or {}).get("engine") or "?" for r in replies))}
    (out / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))
