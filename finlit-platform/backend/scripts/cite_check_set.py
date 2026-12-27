"""Runs a set of written lines through the check by id (finlit/ask/citecheck.py) and prints the two counts and the lines it got wrong.

    python scripts/cite_check_set.py /path/to/set.py [--all]

The set is a Python file; its format is in docs/finlit-ai/CITE-CHECK-SET.md. Nothing is changed and nothing outside this process is read."""
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from finlit.ask import citecheck as C  # noqa: E402


def load(path: str):
    spec = importlib.util.spec_from_file_location("cite_set", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot read {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("set", help="the set's .py file")
    ap.add_argument("--all", action="store_true", help="print every line, not only those the check got wrong")
    a = ap.parse_args()
    s = load(a.set)
    names = getattr(s, "NAMES", {}) or {}
    wrong = right = wrong_passed = right_cut = 0
    for ln in s.LINES:
        got = C.check_lines(s.DOCS[ln["company"]], [ln["text"]], names)[0]
        cut = bool(got.faults)
        if ln["right"]:
            right += 1
            right_cut += cut
        else:
            wrong += 1
            wrong_passed += not cut
        missed = cut == bool(ln["right"])
        if missed or a.all:
            tag = ("RIGHT CUT" if ln["right"] else "WRONG PASSED") if missed else ("right passed" if ln["right"] else "wrong cut")
            print(f"{tag:12s} [{ln['company']}] {ln['text']}")
            if got.faults:
                print(f"{'':12s} why: {'; '.join(got.faults)}")
    print(f"wrong passed {wrong_passed} of {wrong} ({wrong_passed / max(wrong, 1):.0%}); right cut {right_cut} of {right} ({right_cut / max(right, 1):.0%})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
