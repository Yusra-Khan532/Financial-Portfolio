"""Does this pull request need the backend shards? (.github/workflows/platform-ci.yml, CI speed of 22 Dec 2026)

The backend test shards (about 139 runner-minutes a run) read the backend code, its data and a known set of files outside it (workflows, deploy
scripts, the plan prices and logo files of the website, a few documents). That set is MEASURED, not guessed: every shard records what its tests open,
list and start (finlit-platform/backend/tests/read_trace.py), and the result is the committed, reviewable list
finlit-platform/backend/tests/ci_backend_inputs.json.

    backend_scope.py decide [FILE ...]   FILEs given: decide for them; else ask GitHub for the PR's files. Prints backend=true|false (and to $GITHUB_OUTPUT)
    backend_scope.py check READS.json    the drift guard: fails (exit 1) when a shard's tests read a file, listed a directory or ran a program on a path that
                                         the list does not declare; every full run (each push to main, every PR that runs the shards) checks it

A pull request skips the shards only when EVERY changed file is outside the declared inputs. Anything unclear means "run": GitHub not answering, more than
3,000 changed files, an empty list, the list itself or this script or the workflow changed. Pushes to main, the weekly run and manual runs never ask.
Tests: finlit-platform/backend/tests/test_backend_scope.py.
"""
from __future__ import annotations

import fnmatch
import json
import os
import sys
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[2]
INPUTS = ROOT / "finlit-platform" / "backend" / "tests" / "ci_backend_inputs.json"
SELF = {".github/scripts/backend_scope.py", ".github/workflows/platform-ci.yml", "finlit-platform/backend/tests/ci_backend_inputs.json",
        "finlit-platform/backend/tests/read_trace.py"}


def load(path: Path = INPUTS) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def declared(path: str, inputs: dict) -> bool:
    """Is this repository path an input of the backend tests? `globs`: whole trees and patterns; `files`: single files outside them; `dirs`: directories
    the tests list (a new file in one is an input too)."""
    if any(fnmatch.fnmatchcase(path, g) for g in inputs.get("globs", [])):
        return True
    if path in set(inputs.get("files", [])):
        return True
    parent = path.rsplit("/", 1)[0] if "/" in path else "."
    return parent in set(inputs.get("dirs", []))


def decide(files: Optional[List[str]], inputs: dict) -> Tuple[bool, str]:
    if files is None:
        return True, "the pull request's files could not be listed"
    if not files:
        return True, "no changed files listed"
    for f in files:
        if f in SELF:
            return True, f"{f} changed"
    hit = next((f for f in files if declared(f, inputs)), None)
    if hit:
        return True, f"{hit} is an input of the backend tests"
    return False, f"none of the {len(files)} changed files is an input of the backend tests"


def _program_paths(program: str) -> Iterable[str]:
    """Repository paths named on a started program's command line (a script a test runs reads files the audit hook cannot see)."""
    for word in program.split():
        p = Path(word)
        try:
            r = (p if p.is_absolute() else ROOT / p).resolve().relative_to(ROOT)
        except (ValueError, OSError):
            continue
        if r.parts and (ROOT / r).exists():
            yield r.as_posix()


def undeclared(reads: dict, inputs: dict) -> List[str]:
    out = [f for f in reads.get("files", []) if not declared(f, inputs)]
    out += [f"(listed) {d}" for d in reads.get("dirs", []) if d not in set(inputs.get("dirs", [])) and not declared(d + "/x", inputs)]
    for prog in reads.get("programs", []):
        out += [f"(program) {p}" for p in _program_paths(prog) if not declared(p, inputs) and not declared(p + "/x", inputs)]
    return sorted(set(out))


def main(argv: List[str]) -> int:
    if argv and argv[0] == "check":
        missing = undeclared(json.loads(Path(argv[1]).read_text()), load())
        if missing:
            print("The backend tests read files that finlit-platform/backend/tests/ci_backend_inputs.json does not declare, so a pull request changing")
            print("only those files could skip the tests that read them. Add them to the list (in the same pull request):")
            print("\n".join(f"  {m}" for m in missing))
            return 1
        print(f"every file the tests read is declared ({len(json.loads(Path(argv[1]).read_text()).get('files', []))} files)")
        return 0
    given = argv[1:] if argv and argv[0] == "decide" else argv
    if given:
        files: Optional[List[str]] = given
    else:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from codeql_scope import pr_files                   # the same file listing the CodeQL and Security scopes use (renames count under both names)
        files = pr_files(os.environ["GITHUB_REPOSITORY"], os.environ["PR_NUMBER"]) if os.environ.get("PR_NUMBER") else None
    try:
        run, why = decide(files, load())
    except Exception as exc:                                 # noqa: BLE001 - a list that cannot be read means: run
        run, why = True, f"the input list could not be read ({type(exc).__name__})"
    print(f"backend={'true' if run else 'false'}: {why}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as fh:
            fh.write(f"backend={'true' if run else 'false'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
