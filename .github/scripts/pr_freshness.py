"""Is a pull request's green CI still fresh against main? (the coordinator's pre-merge rule; the owner's "permanent solution", 21 Dec 2026)

A pull request's checks ran on the merge of its branch into the main of that moment. When main has moved since, the merge would go in untested
against the new main, which is how a pair of changes that only fail together reaches main. GitHub's merge queue is not offered for a repository
owned by a user account, so before each merge the coordinator runs this:

    python3 .github/scripts/pr_freshness.py 2016                 # from a clone with origin/main fetched
    python3 .github/scripts/pr_freshness.py 2016 --max-commits 3

It reads the PR's newest Platform CI run, takes the main commit of the moment that run started as the base it was tested on, and compares it with
origin/main now:

    fresh  -> main moved by at most --max-commits commits, or none of the new commits touched a RISKY path: merge.
    stale  -> re-test first: "Update branch" on the PR (PUT /repos/{owner}/{repo}/pulls/{n}/update-branch merges main into it, which starts a
              full run against current main); merge when that run is green.

Exit code 0 when fresh, 1 when stale, 2 when it cannot tell (no finished run, GitHub not answering): treat 2 as stale.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from typing import List, Optional, Tuple

REPO = "Yusra-Khan532/Financial-Portfolio"
RISKY = ("finlit-platform/backend/", ".github/", "finlit-platform/deploy/")
WORKFLOW = "platform-ci.yml"


def verdict(moved: int, paths: List[str], max_commits: int) -> Tuple[bool, str]:
    """(fresh?, why) for `moved` new main commits that touched `paths`."""
    risky = sorted({p for p in paths if p.startswith(RISKY)})
    if moved == 0:
        return True, "main has not moved since the PR's checks ran"
    n = f"{moved} commit{'' if moved == 1 else 's'}"
    if moved <= max_commits:
        return True, f"main moved {n}, within --max-commits {max_commits}"
    if not risky:
        return True, f"main moved {n}, none touching {', '.join(RISKY)}"
    shown = ", ".join(risky[:5]) + (f" and {len(risky) - 5} more" if len(risky) > 5 else "")
    return False, f"main moved {n} since the PR's checks ran, touching {shown}: update the branch and wait for green"


def _gh(path: str):
    return json.loads(subprocess.run(["gh", "api", path], capture_output=True, text=True, timeout=60, check=True).stdout)


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, timeout=60, check=True).stdout.strip()


def tested_base(pr: int) -> Optional[Tuple[str, str]]:
    """(main commit the PR's newest finished Platform CI run was tested on, the run's URL), or None."""
    head = _gh(f"repos/{REPO}/pulls/{pr}")["head"]["sha"]
    runs = _gh(f"repos/{REPO}/actions/workflows/{WORKFLOW}/runs?event=pull_request&head_sha={head}&per_page=20")["workflow_runs"]
    done = [r for r in runs if r["status"] == "completed"]
    if not done:
        return None
    run = max(done, key=lambda r: r["run_started_at"] or r["created_at"])
    base = _git("rev-list", "-1", "--first-parent", f"--before={run['run_started_at'] or run['created_at']}", "origin/main")
    return (base, run["html_url"]) if base else None


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pr", type=int)
    ap.add_argument("--max-commits", type=int, default=3)
    a = ap.parse_args(argv)
    try:
        found = tested_base(a.pr)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, KeyError) as exc:
        print(f"unknown: {exc}")
        return 2
    if not found:
        print(f"unknown: PR #{a.pr} has no finished Platform CI run on its newest commit")
        return 2
    base, url = found
    moved = int(_git("rev-list", "--count", "--first-parent", f"{base}..origin/main"))
    paths = _git("diff", "--name-only", base, "origin/main").splitlines() if moved else []
    fresh, why = verdict(moved, paths, a.max_commits)
    print(f"{'fresh' if fresh else 'stale'}: PR #{a.pr}, tested on {base[:12]} ({url}); {why}")
    return 0 if fresh else 1


if __name__ == "__main__":
    sys.exit(main())
