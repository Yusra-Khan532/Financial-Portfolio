"""The backend scope (CI speed, 22 Dec 2026): a pull request skips Platform CI's backend shards only when no changed file is an input of the backend
tests, by the committed, measured list tests/ci_backend_inputs.json (.github/scripts/backend_scope.py). Pinned here: the decision, the drift guard,
the list's own shape, and the workflow wiring (pull requests only, fail-open, the summary job, every push to main unfiltered)."""
import importlib.util
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("backend_scope", ROOT / ".github" / "scripts" / "backend_scope.py")
bs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bs)
WF = yaml.safe_load((ROOT / ".github" / "workflows" / "platform-ci.yml").read_text(encoding="utf-8"))
INPUTS = bs.load()

SAMPLE = {"globs": ["finlit-platform/backend/*", "finlit-platform/deploy/*", ".github/*"],
          "files": ["finlit-platform/frontend/src/landing/goliveData.js"], "dirs": ["finlit-platform/docs/search-growth"]}


# ---- the decision
def test_only_files_outside_every_input_skip_the_shards():
    assert bs.decide(["finlit-platform/docs/finlit-ai/PLAN.md", "finlit-platform/frontend/src/App.tsx"], SAMPLE)[0] is False
    for f in ("finlit-platform/backend/finlit/worker.py", "finlit-platform/backend/data/reports/a.json", "finlit-platform/deploy/aws/deploy.sh",
              ".github/workflows/seo-audit.yml", "finlit-platform/frontend/src/landing/goliveData.js",
              "finlit-platform/docs/search-growth/NEW.md"):                       # a new file in a directory the tests list
        assert bs.decide(["finlit-platform/docs/x.md", f], SAMPLE)[0] is True, f


def test_anything_unclear_runs_the_shards():
    assert bs.decide(None, SAMPLE)[0] is True                                   # the files could not be listed
    assert bs.decide([], SAMPLE)[0] is True
    for f in bs.SELF:                                                           # the scope's own parts
        assert bs.decide([f], {"globs": [], "files": [], "dirs": []})[0] is True, f


# ---- the drift guard
def test_an_undeclared_read_is_named_and_declared_ones_pass():
    reads = {"files": ["finlit-platform/backend/finlit/a.py", "finlit-platform/frontend/src/landing/goliveData.js", "finlit-platform/docs/NEW.md"],
             "dirs": ["finlit-platform/docs/search-growth", "finlit-platform/frontend/public/brand"], "programs": []}
    assert bs.undeclared(reads, SAMPLE) == ["(listed) finlit-platform/frontend/public/brand", "finlit-platform/docs/NEW.md"]
    assert bs.undeclared({"files": SAMPLE["files"], "dirs": SAMPLE["dirs"], "programs": []}, SAMPLE) == []


def test_a_script_a_test_runs_counts_as_read():
    reads = {"files": [], "dirs": [], "programs": ["node finlit-platform/frontend/scripts/check-logo-900.mjs --quiet", "bash -c true"]}
    assert bs.undeclared(reads, SAMPLE) == ["(program) finlit-platform/frontend/scripts/check-logo-900.mjs"]


# ---- the committed list
def test_the_list_covers_the_whole_backend_deploy_and_workflows():
    for must in ("finlit-platform/backend/*", "finlit-platform/deploy/*", ".github/*"):
        assert must in INPUTS["globs"], must
    assert set(INPUTS) >= {"globs", "files", "dirs"}
    assert all(not f.startswith("finlit-platform/backend/") for f in INPUTS["files"])      # inside the backend the glob covers it
    assert INPUTS["files"] == sorted(set(INPUTS["files"])) and INPUTS["dirs"] == sorted(set(INPUTS["dirs"]))


def test_the_listed_files_exist():
    missing = [f for f in INPUTS["files"] if not (ROOT / f).exists()]
    assert not missing, f"listed inputs that no longer exist (remove them, or the file moved): {missing}"


# ---- the workflow
def _cond(job):
    return WF["jobs"][job]["if"]


def test_the_scope_runs_on_pull_requests_only_and_the_shards_fail_open():
    assert "github.event_name == 'pull_request'" in _cond("scope")
    assert WF["jobs"]["scope"]["outputs"]["backend"] == "${{ steps.scope.outputs.backend }}"
    assert "backend_scope.py decide" in WF["jobs"]["scope"]["steps"][-1]["run"]
    shard = WF["jobs"]["backend-shard"]
    assert shard["needs"] == "scope"
    c = _cond("backend-shard")
    assert "!cancelled()" in c                                                 # a skipped scope (every push) does not skip the shards
    assert "github.event_name != 'pull_request' ||" in c and "needs.scope.result != 'success' ||" in c
    assert "needs.scope.outputs.backend == 'true'" in c


def test_every_shard_records_its_reads_and_checks_them():
    steps = WF["jobs"]["backend-shard"]["steps"]
    tests = next(s for s in steps if s.get("name") == "Backend tests (this shard's files)")
    assert tests["env"]["PYTEST_READ_FILES"] == "${{ runner.temp }}/reads-${{ matrix.shard }}.json"
    check = next(s for s in steps if "backend_scope.py check" in (s.get("run") or ""))
    assert check["if"] == "${{ !cancelled() }}" and "reads-${{ matrix.shard }}.json" in check["run"]
    assert steps.index(check) > steps.index(tests)


def test_the_other_jobs_are_not_scoped():
    for job in ("deploy-zero-downtime", "site-api"):
        assert "scope" not in str(WF["jobs"][job].get("needs", "")) and "scope" not in _cond(job)
