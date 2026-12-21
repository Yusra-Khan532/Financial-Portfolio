"""The pre-merge freshness rule (.github/scripts/pr_freshness.py): a PR whose checks ran on an older main is re-tested when main has since moved
by more than a few commits that touched backend, deploy or workflow files."""
import importlib.util
from pathlib import Path

_path = Path(__file__).resolve().parents[3] / ".github" / "scripts" / "pr_freshness.py"
_spec = importlib.util.spec_from_file_location("pr_freshness", _path)
F = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(F)


def test_a_pr_tested_on_the_current_main_or_a_few_commits_back_is_fresh():
    assert F.verdict(0, [], 3)[0] is True
    assert F.verdict(3, ["finlit-platform/backend/finlit/api.py"], 3)[0] is True


def test_many_new_commits_that_touched_only_docs_or_the_frontend_leave_it_fresh():
    fresh, why = F.verdict(9, ["finlit-platform/docs/MAINTAINER-MAP.md", "finlit-platform/frontend/src/App.tsx"], 3)
    assert fresh and "none touching" in why


def test_many_new_commits_touching_backend_deploy_or_workflows_make_it_stale_and_say_what_to_do():
    for p in ("finlit-platform/backend/tests/test_x.py", ".github/workflows/platform-ci.yml", "finlit-platform/deploy/aws/deploy.sh"):
        fresh, why = F.verdict(4, ["finlit-platform/docs/a.md", p], 3)
        assert not fresh and p in why and "update the branch" in why
    fresh, why = F.verdict(8, [f"finlit-platform/backend/f{i}.py" for i in range(9)], 3)
    assert not fresh and "and 4 more" in why
