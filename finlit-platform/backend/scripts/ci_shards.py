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
download them all from a green run on main, run `merge`, and commit the timings file when the shards drift apart.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
TESTS = BACKEND / "tests"
TIMINGS = TESTS / "ci_timings.json"
SHARDS = 8   # must equal the matrix of backend-shard in .github/workflows/platform-ci.yml (tests/test_ci_shards.py checks it)


def test_files(tests_dir: Path = TESTS) -> list[str]:
    """Every test file the backend suite runs, as the path pytest is given (tests/test_x.py), sorted."""
    return sorted(f"tests/{p.name}" for p in tests_dir.glob("test_*.py"))


def load_timings(path: Path = TIMINGS) -> dict[str, float]:
    if not path.exists():
        return {}
    return {name: float(sec) for name, sec in json.loads(path.read_text()).items()}


def plan(files: list[str], timings: dict[str, float], shards: int = SHARDS) -> list[list[str]]:
    """Greedy bin packing (longest first). Ties are broken by file name and by shard number, so the plan is the same on every run."""
    known = [timings[f] for f in files if f in timings]
    fallback = statistics.median(known) if known else 1.0
    cost = {f: timings.get(f, fallback) for f in files}
    bins: list[list[str]] = [[] for _ in range(shards)]
    load = [0.0] * shards
    for f in sorted(files, key=lambda f: (-cost[f], f)):
        i = min(range(shards), key=lambda i: (load[i], i))
        bins[i].append(f)
        load[i] += cost[f]
    return [sorted(b) for b in bins]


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
        fresh.update(json.loads(Path(p).read_text()))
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
        for i, b in enumerate(plan(files, timings, args.shards)):
            print(f"shard {i}: {len(b):3d} files, {planned_seconds(b, timings) / 60:5.1f} min planned")
        print(f"{len(files)} test files, {len(unmeasured)} without a measured time (counted as the median file)")
    else:
        merged = merge(args.paths, files, timings)
        TIMINGS.write_text(json.dumps(merged, indent=0, sort_keys=True) + "\n")
        print(f"wrote {TIMINGS.relative_to(BACKEND)}: {len(merged)} files, {sum(merged.values()) / 60:.1f} min in all")
    return 0


if __name__ == "__main__":
    sys.exit(main())
