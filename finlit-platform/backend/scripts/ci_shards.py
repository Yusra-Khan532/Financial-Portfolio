"""Which backend test files each CI shard runs (Platform CI, .github/workflows/platform-ci.yml).

The shards are balanced by measured duration, not by file name: tests/ci_timings.json holds the seconds each test file took on a CI runner, and the
files are packed greedily (longest first, each into the shard with the least work so far). A file with no measured time yet (a new file) counts as
the median file, so it still lands in exactly one shard. The result depends only on the committed timings file and the list of test files, so the
same commit always gives the same shards, on CI and on any computer.

Rerun one shard's files locally (from finlit-platform/backend):

    python -m pytest -q $(python scripts/ci_shards.py list --shard 2)

Other commands:

    python scripts/ci_shards.py plan                     # every shard's planned seconds and file count
    python scripts/ci_shards.py merge timings-*.json     # fold one CI run's per-shard files into tests/ci_timings.json (an average with the kept times)

Each CI shard writes its per-file seconds (PYTEST_FILE_TIMINGS, see tests/conftest.py) and uploads them as the artifact "backend-timings-<shard>";
download the four from a green run on main, run `merge`, and commit the timings file when the shards drift apart.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from functools import lru_cache
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
TESTS = BACKEND / "tests"
TIMINGS = TESTS / "ci_timings.json"
SHARDS = 4
# Shard 0 runs in verify mode (LEARN_CLEAN_VERIFY=all and LEARN_MEMO_VERIFY=all, .github/workflows/platform-ci.yml): it works out afresh every
# Learn answer the other shards take from memory and, since #2536, gives every test that uses `ingested` a fresh ingest instead of the ingested
# template's copy (tests/test_integration.py). The same file therefore runs slower there, and by how much depends on the file: measured on
# 24 Dec 2026 in the runs with the template, a file that uses `ingested` took SHARD0_SLOWER_INGESTED times as long on shard 0 and any other file
# SHARD0_SLOWER times. The plan counts each file that much on shard 0, and tests/ci_timings.json holds the seconds of the other shards (a time
# measured on shard 0 is divided by the file's factor before it is kept: merge).
SHARD0_SLOWER = 1.12
SHARD0_SLOWER_INGESTED = 1.45


def test_files(tests_dir: Path = TESTS) -> list[str]:
    """Every test file the backend suite runs, as the path pytest is given (tests/test_x.py), sorted."""
    return sorted(f"tests/{p.name}" for p in tests_dir.glob("test_*.py"))


def load_timings(path: Path = TIMINGS) -> dict[str, float]:
    if not path.exists():
        return {}
    return {name: float(sec) for name, sec in json.loads(path.read_text()).items()}


_INGESTED = re.compile(r"^from test_integration import [^\n]*\bingested\b", re.M)


@lru_cache(maxsize=None)
def uses_ingested(f: str) -> bool:
    """Whether the test file takes the `ingested` fixture from test_integration (read from its text: the same answer for the same commit)."""
    path = BACKEND / f
    return f == "tests/test_integration.py" or (path.is_file() and bool(_INGESTED.search(path.read_text(encoding="utf-8", errors="replace"))))


def shard0_factor(f: str, slow0: float | None = None) -> float:
    """How many times as long the file takes on shard 0 (verify mode); `slow0` overrides it for every file."""
    if slow0 is not None:
        return slow0
    return SHARD0_SLOWER_INGESTED if uses_ingested(f) else SHARD0_SLOWER


def plan(files: list[str], timings: dict[str, float], shards: int = SHARDS, slow0: float | None = None) -> list[list[str]]:
    """Greedy bin packing (longest first), each file into the shard that would then have the least work, a file counting its shard0_factor
    times on shard 0 (verify mode). Ties are broken by file name and by shard number, so the plan is the same on every run."""
    known = [timings[f] for f in files if f in timings]
    fallback = statistics.median(known) if known else 1.0
    cost = {f: timings.get(f, fallback) for f in files}
    bins: list[list[str]] = [[] for _ in range(shards)]
    load = [0.0] * shards
    for f in sorted(files, key=lambda f: (-cost[f], f)):
        w = [shard0_factor(f, slow0) if i == 0 else 1.0 for i in range(shards)]
        i = min(range(shards), key=lambda i: (load[i] + cost[f] * w[i], i))
        bins[i].append(f)
        load[i] += cost[f] * w[i]
    return [sorted(b) for b in bins]


def shard_seconds(shards: list[list[str]], timings: dict[str, float], slow0: float | None = None) -> list[float]:
    """Each shard's planned seconds, shard 0's files counted at their verify-mode speed."""
    known = [t for t in timings.values()]
    fallback = statistics.median(known) if known else 1.0
    return [sum(timings.get(f, fallback) * (shard0_factor(f, slow0) if i == 0 else 1.0) for f in s) for i, s in enumerate(shards)]


def planned_seconds(files: list[str], timings: dict[str, float]) -> float:
    known = [t for t in timings.values()]
    fallback = statistics.median(known) if known else 1.0
    return sum(timings.get(f, fallback) for f in files)


def merge(paths: list[str], files: list[str], old: dict[str, float], weight: float = 0.5) -> dict[str, float]:
    """A file's new time is the average of its kept time and this run's (`weight` is this run's share), because one CI run is noisy: the same heavy
    file took up to 140 s more or less from one run to the next on 21 Dec 2026, by the runner and by which files shared its process. A file measured
    for the first time takes this run's time; a file not measured this time keeps its old time; a file that no longer exists is dropped."""
    fresh: dict[str, float] = {}
    for p in paths:
        on0 = Path(p).stem.endswith("-0")              # timings-0.json: measured on shard 0, at its verify-mode speed
        fresh.update({f: sec / shard0_factor(f) if on0 else sec for f, sec in json.loads(Path(p).read_text()).items()})
    merged = dict(old)
    for f, sec in fresh.items():
        merged[f] = (1 - weight) * old[f] + weight * sec if f in old else sec
    return {f: round(merged[f], 1) for f in files if f in merged}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_list = sub.add_parser("list", help="print one shard's test files, one per line")
    p_list.add_argument("--shard", type=int, required=True)
    p_list.add_argument("--shards", type=int, default=SHARDS)
    p_plan = sub.add_parser("plan", help="print every shard's planned seconds")
    p_plan.add_argument("--shards", type=int, default=SHARDS)
    p_merge = sub.add_parser("merge", help="refresh tests/ci_timings.json from per-shard timing files")
    p_merge.add_argument("paths", nargs="+")
    args = ap.parse_args(argv)

    files = test_files()
    timings = load_timings()
    if args.cmd == "list":
        if not 0 <= args.shard < args.shards:
            ap.error(f"--shard must be 0 to {args.shards - 1}")
        print("\n".join(plan(files, timings, args.shards)[args.shard]))
    elif args.cmd == "plan":
        unmeasured = [f for f in files if f not in timings]
        shards = plan(files, timings, args.shards)
        for i, (b, sec) in enumerate(zip(shards, shard_seconds(shards, timings))):
            print(f"shard {i}: {len(b):3d} files, {sec / 60:5.1f} min planned" + (" (verify mode)" if i == 0 else ""))
        print(f"{len(files)} test files, {len(unmeasured)} without a measured time (counted as the median file)")
    else:
        merged = merge(args.paths, files, timings)
        TIMINGS.write_text(json.dumps(merged, indent=0, sort_keys=True) + "\n")
        print(f"wrote {TIMINGS.relative_to(BACKEND)}: {len(merged)} files, {sum(merged.values()) / 60:.1f} min in all")
    return 0


if __name__ == "__main__":
    sys.exit(main())
