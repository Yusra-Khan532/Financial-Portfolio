"""The draft gate (22 Dec 2026, the coordinator and the owner): with about 30 GitHub runners shared by every workflow and about 160 runner-minutes per
pull request, a draft pull request runs no CI, and marking it ready for review starts the full run on the same head. GitHub refuses to merge a draft,
so a skipped draft run never lets untested code merge; pushes to main and the weekly runs always run everything. Every workflow that runs on pull
requests must carry the gate, so no workflow added later escapes it."""
from pathlib import Path

import yaml

WORKFLOWS = Path(__file__).resolve().parents[3] / ".github" / "workflows"
GUARD = "!github.event.pull_request.draft"


def _on(doc):
    return doc.get("on", doc.get(True)) or {}       # PyYAML reads the bare key `on` as True


def _pr_workflows():
    out = {}
    for p in sorted(WORKFLOWS.glob("*.yml")):
        doc = yaml.safe_load(p.read_text())
        on = _on(doc)
        if isinstance(on, dict) and "pull_request" in on or isinstance(on, list) and "pull_request" in on:
            out[p.name] = doc
    return out


def test_the_four_pull_request_workflows_are_the_ones_checked():
    assert set(_pr_workflows()) == {"platform-ci.yml", "platform-security.yml", "codeql.yml", "platform-frontend.yml"}


def test_every_pull_request_workflow_runs_when_a_draft_is_marked_ready():
    for name, doc in _pr_workflows().items():
        pr = _on(doc)["pull_request"] or {}
        assert set(pr.get("types") or []) == {"opened", "synchronize", "reopened", "ready_for_review"}, name


def test_every_job_of_those_workflows_skips_on_a_draft():
    for name, doc in _pr_workflows().items():
        for job, spec in doc["jobs"].items():
            cond = str(spec.get("if", ""))
            assert GUARD in cond, f"{name}: job {job!r} has no draft guard ({cond!r})"
            assert f"|| {GUARD}" not in cond and f"{GUARD} ||" not in cond, f"{name}: job {job!r} must AND the guard, not OR it"


def test_pushes_to_main_and_the_weekly_runs_are_not_gated_by_any_other_condition():
    # the guard reads the pull request; on a push or a schedule there is none, so `!null.draft` is true and every job runs
    for name, doc in _pr_workflows().items():
        on = _on(doc)
        if "push" in on:
            assert (on["push"] or {}).get("branches") == ["main"], name
