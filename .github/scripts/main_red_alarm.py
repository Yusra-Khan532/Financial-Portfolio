"""Main-red alarm (.github/workflows/main-red-alarm.yml; the owner, 21 Dec 2026: "work on a permanent solution").

Main was undeployable for hours on 21 Dec because a broken test on main blocked every deploy (deploy/aws/auto-deploy.sh needs a green commit) and
nobody saw it. This runs each time Platform CI finishes on main:

  failure (or timed out) -> one open GitHub issue labelled "main-red", titled "main is red: <first failing test>", listing every failing test, the
                            commit and the run; a later failure updates that issue (a comment only when the failing tests changed), never a second one;
  success                -> the open "main-red" issue is closed with the commit that turned main green;
  cancelled / skipped    -> nothing (a waiting main run replaced by a newer push is cancelled by design: see the workflow's concurrency).

Runs finish out of order, so a failure is not reported when a newer main run has already passed, and a success closes the issue only when no newer
main run has failed. Only the repository's own GITHUB_TOKEN is used (issues: write, actions: read); no other secret.

    python3 .github/scripts/main_red_alarm.py            # in the workflow: reads GITHUB_EVENT_PATH, GITHUB_REPOSITORY, GH_TOKEN
    python3 .github/scripts/main_red_alarm.py --early --shard N --log FILE   # from a failing backend shard on main, at once

Early (22 Dec 2026): the alarm above runs only when the whole Platform CI run has finished and then waits for a runner of its own, up to two hours
when the shared runners are backed up, so main stayed red for hours before anyone knew. A failing backend shard on main now reports its own failing
tests the moment its tests end, from the runner it already holds: it opens the "main-red" issue (or adds its tests to the open one), unless a
newer main run has already passed. The end-of-run alarm still updates the issue with every failing test, and closes it when main is green.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from typing import Any, Callable, Dict, List, Optional

LABEL = "main-red"
FAILED_LINE = re.compile(r"^(?:\S+Z )?(?:FAILED|ERROR) (tests/\S+?\.py::\S+)")
MAX_LISTED = 40


def failing_tests(logs: List[str]) -> List[str]:
    """The test ids pytest named as FAILED or ERROR in the jobs' logs (the short summary lines), in order, without repeats."""
    seen: List[str] = []
    for text in logs:
        for line in text.splitlines():
            m = FAILED_LINE.match(line.strip())
            if m and m.group(1) not in seen:
                seen.append(m.group(1))
    return seen


def title_for(tests: List[str], failed_jobs: List[str]) -> str:
    if tests:
        more = f" (+{len(tests) - 1} more)" if len(tests) > 1 else ""
        return f"main is red: {tests[0]}{more}"[:250]
    return f"main is red: {', '.join(failed_jobs) or 'Platform CI'}"[:250]


def body_for(tests: List[str], failed_jobs: List[str], run: Dict[str, Any]) -> str:
    lines = [f"Platform CI failed on `main` at {run['head_sha'][:12]} ({run['html_url']}).", "",
             "While main is red, `deploy/aws/auto-deploy.sh` deploys nothing newer than the last green commit. Failing jobs: "
             + (", ".join(failed_jobs) or "(none named)") + ".", ""]
    if tests:
        lines += ["Failing tests:", ""] + [f"- `{t}`" for t in tests[:MAX_LISTED]]
        if len(tests) > MAX_LISTED:
            lines.append(f"- ... and {len(tests) - MAX_LISTED} more (see the run)")
    else:
        lines.append("No pytest FAILED line was found in the logs; see the run for the failing step.")
    lines += ["", "This issue is opened and updated by `.github/workflows/main-red-alarm.yml` and closed by it when Platform CI passes on main again."]
    return "\n".join(lines)


def decide(run: Dict[str, Any], newer: List[Dict[str, Any]]) -> str:
    """What to do for this finished run: "report", "close" or "nothing". `newer` holds the main push runs of Platform CI created after this one that
    have finished (any conclusion)."""
    if run.get("head_branch") != "main" or run.get("event") != "push":
        return "nothing"
    conclusion = run.get("conclusion")
    finished = [r for r in newer if r.get("conclusion") in ("success", "failure", "timed_out")]
    if conclusion in ("failure", "timed_out"):
        return "nothing" if any(r["conclusion"] == "success" for r in finished) else "report"
    if conclusion == "success":
        return "nothing" if any(r["conclusion"] in ("failure", "timed_out") for r in finished) else "close"
    return "nothing"


def _gh(args: List[str], data: Optional[Dict[str, Any]] = None) -> Any:
    cmd = ["gh", "api", *args]
    if data is not None:
        cmd += ["--input", "-"]
    out = subprocess.run(cmd, input=json.dumps(data) if data is not None else None, capture_output=True, text=True, timeout=120, check=True).stdout
    return json.loads(out) if out.strip().startswith(("{", "[")) else out


def main(gh: Callable[..., Any] = _gh) -> int:
    repo = os.environ["GITHUB_REPOSITORY"]
    run = json.load(open(os.environ["GITHUB_EVENT_PATH"]))["workflow_run"]
    wf = run["workflow_id"]
    later = gh([f"repos/{repo}/actions/workflows/{wf}/runs?branch=main&event=push&status=completed&per_page=30"])["workflow_runs"]
    newer = [r for r in later if r["created_at"] > run["created_at"] and r["id"] != run["id"]]
    action = decide(run, newer)
    print(f"run {run['id']} ({run['head_sha'][:12]}, {run.get('conclusion')}): {action}")
    if action == "nothing":
        return 0
    open_issues = gh([f"repos/{repo}/issues?labels={LABEL}&state=open&per_page=10"])
    if action == "close":
        for issue in open_issues:
            gh([f"repos/{repo}/issues/{issue['number']}/comments", "-X", "POST"],
               {"body": f"Platform CI passed on `main` at {run['head_sha'][:12]} ({run['html_url']}): main is green again. Closed by main-red-alarm."})
            gh([f"repos/{repo}/issues/{issue['number']}", "-X", "PATCH"], {"state": "closed", "state_reason": "completed"})
        return 0
    jobs = gh([f"repos/{repo}/actions/runs/{run['id']}/jobs?per_page=100"])["jobs"]
    failed = [j for j in jobs if j.get("conclusion") in ("failure", "timed_out")]
    logs = []
    for j in failed:
        try:
            logs.append(str(gh([f"repos/{repo}/actions/jobs/{j['id']}/logs"])))
        except subprocess.CalledProcessError:
            pass                                    # a log that cannot be read: the job's name is still listed
    tests = failing_tests(logs)
    names = [j["name"] for j in failed]
    title, body = title_for(tests, names), body_for(tests, names, run)
    if open_issues:
        issue = open_issues[0]
        changed = issue.get("title") != title
        gh([f"repos/{repo}/issues/{issue['number']}", "-X", "PATCH"], {"title": title, "body": body})
        if changed:
            gh([f"repos/{repo}/issues/{issue['number']}/comments", "-X", "POST"],
               {"body": f"Still red at {run['head_sha'][:12]} ({run['html_url']}), now: {title.removeprefix('main is red: ')}."})
        return 0
    try:
        gh([f"repos/{repo}/labels", "-X", "POST"], {"name": LABEL, "color": "b60205", "description": "Platform CI is failing on main"})
    except subprocess.CalledProcessError:
        pass                                        # the label is already there
    gh([f"repos/{repo}/issues", "-X", "POST"], {"title": title, "body": body, "labels": [LABEL]})
    return 0



def early(tests: List[str], shard: str, gh: Callable[..., Any] = _gh, env: Optional[Dict[str, str]] = None) -> str:
    """Report a failing shard's tests at once (see the module notes). Returns what it did: "newer-green", "opened", "added" or "known"."""
    env = dict(os.environ if env is None else env)
    repo, run_id = env["GITHUB_REPOSITORY"], env["GITHUB_RUN_ID"]
    run = gh([f"repos/{repo}/actions/runs/{run_id}"])
    if run.get("head_branch") != "main" or run.get("event") != "push":
        return "not-main"
    later = gh([f"repos/{repo}/actions/workflows/{run['workflow_id']}/runs?branch=main&event=push&status=completed&per_page=30"])["workflow_runs"]
    if any(r["created_at"] > run["created_at"] and r["id"] != run["id"] and r.get("conclusion") == "success" for r in later):
        return "newer-green"                       # main is already green again: nothing to raise
    job = f"backend shard {shard}"
    open_issues = gh([f"repos/{repo}/issues?labels={LABEL}&state=open&per_page=10"])
    if open_issues:
        issue = open_issues[0]
        new = [t for t in tests if t not in (issue.get("body") or "")]
        if not new and tests:
            return "known"
        listed = "\n".join(f"- `{t}`" for t in (new or tests)[:MAX_LISTED]) or f"(no pytest FAILED line; see {job})"
        gh([f"repos/{repo}/issues/{issue['number']}/comments", "-X", "POST"],
           {"body": f"{job} failed on `main` at {run['head_sha'][:12]} ({run['html_url']}), reported as soon as it ended:\n\n{listed}"})
        return "added"
    try:
        gh([f"repos/{repo}/labels", "-X", "POST"], {"name": LABEL, "color": "b60205", "description": "Platform CI is failing on main"})
    except subprocess.CalledProcessError:
        pass                                        # the label is already there
    body = body_for(tests, [job], run) + (f"\n\nReported by {job} as soon as its tests ended; the full list follows when the run finishes.")
    gh([f"repos/{repo}/issues", "-X", "POST"], {"title": title_for(tests, [job]), "body": body, "labels": [LABEL]})
    # two shards failing in the same seconds may each open one: keep the oldest, close the others as its duplicates
    now_open = sorted(gh([f"repos/{repo}/issues?labels={LABEL}&state=open&per_page=10"]), key=lambda i: i["number"])
    for extra in now_open[1:]:
        gh([f"repos/{repo}/issues/{extra['number']}/comments", "-X", "POST"], {"body": f"Same failure as #{now_open[0]['number']}; closed as its duplicate."})
        gh([f"repos/{repo}/issues/{extra['number']}", "-X", "PATCH"], {"state": "closed", "state_reason": "not_planned"})
    return "opened"


def cli(argv: List[str]) -> int:
    if argv[:1] == ["--early"]:
        args = dict(zip(argv[1::2], argv[2::2]))
        try:
            text = open(args["--log"], encoding="utf-8", errors="replace").read()
        except OSError:
            text = ""
        print(f"early report: {early(failing_tests([text]), args.get('--shard', '?'))}")
        return 0
    return main()


if __name__ == "__main__":
    sys.exit(cli(sys.argv[1:]))
