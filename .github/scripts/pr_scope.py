"""Which Security checks does this pull request need? (.github/workflows/platform-security.yml, CI speed of 22 Dec 2026)

On a pull request, the dependency audits and the static analysis read only some files: pip-audit reads the two requirements files, npm audit
reads the website's package files, bandit reads Python. When none of a check's inputs changed, its result on the pull request is the result main
already has, so the check is skipped there (without taking a runner). Every check still runs whenever any of its inputs changes, on every push to
main and on the weekly run; the secret scan (gitleaks) is never filtered. Anything unclear means "run": GitHub not answering, more than 3,000
changed files, the workflow or this script changed.

    python3 .github/scripts/pr_scope.py [FILE ...]      # FILEs given: decide for them (a local check); else ask GitHub for the PR's files

Prints deps_python=, deps_website=, bandit= (true|false) and the reasons, also to $GITHUB_OUTPUT when set.
Tests: finlit-platform/backend/tests/test_ci_scope.py.
"""
from __future__ import annotations

import fnmatch
import os
import sys
from typing import Dict, List, Optional, Tuple

ALWAYS = {".github/workflows/platform-security.yml", ".github/scripts/pr_scope.py"}

# Each check's inputs, as path patterns (fnmatch, lower case). Generous on purpose: a file that might feed a check makes it run.
INPUTS: Dict[str, List[str]] = {
    # pip-audit: the requirements it audits, anything that installs Python packages, and its allowed-advisory list
    "deps_python": ["*requirements*.txt", "*constraints*.txt", "*pyproject.toml", "*setup.cfg", "*setup.py", "*pipfile", "*pipfile.lock",
                    "*poetry.lock", "*dockerfile*", ".github/scripts/audit_ignores.py"],
    # npm audit (finlit-platform/frontend/scripts/audit-check.mjs): the website's package files, its allowed-advisory list and the check itself
    "deps_website": ["*package.json", "*package-lock.json", "*npm-shrinkwrap.json", "*yarn.lock", "*pnpm-lock.yaml", "*.npmrc",
                     "*dockerfile*", "finlit-platform/frontend/audit-allow.json", "finlit-platform/frontend/scripts/audit-check.mjs"],
    # bandit: Python sources and any file that can hold its settings
    "bandit": ["*.py", "*.pyi", "*.pyw", "*pyproject.toml", "*setup.cfg", "*tox.ini", "*.bandit", "*bandit.yaml", "*bandit.yml"],
}


def decide(files: Optional[List[str]]) -> Dict[str, Tuple[bool, str]]:
    if files is None:
        return {k: (True, "the pull request's files could not be listed") for k in INPUTS}
    if not files:
        return {k: (True, "no changed files listed") for k in INPUTS}
    for f in files:
        if f in ALWAYS:
            return {k: (True, f"{f} changed") for k in INPUTS}
    out: Dict[str, Tuple[bool, str]] = {}
    for check, patterns in INPUTS.items():
        hit = next((f for f in files if any(fnmatch.fnmatchcase(f.lower(), p) for p in patterns)), None)
        out[check] = (True, f"{hit} changed") if hit else (False, f"none of the {len(files)} changed files is an input of {check}")
    return out


def main(argv: List[str]) -> int:
    if argv:
        files: Optional[List[str]] = argv
    else:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from codeql_scope import pr_files                   # the same file listing the CodeQL scope uses (renames count under both names)
        files = pr_files(os.environ["GITHUB_REPOSITORY"], os.environ["PR_NUMBER"]) if os.environ.get("PR_NUMBER") else None
    result = decide(files)
    lines = [f"{k}={'true' if v else 'false'}" for k, (v, _) in result.items()]
    for k, (v, why) in result.items():
        print(f"{k}={'true' if v else 'false'}: {why}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
