"""Scoped pull-request checks (CI speed, 22 Dec 2026, approved by the coordinator with these conditions, so nothing that merges is checked less):

- CodeQL: a pull request that changes only files neither extractor reads starts no CodeQL run. Its `paths-ignore` is exactly the extensions in
  BOTH never-read sets of .github/scripts/codeql_scope.py (derived here from that script, not a second hand-kept list); pushes to main and the
  weekly run are never filtered.
- Security: on a pull request pip-audit runs only when a Python dependency input changed, npm audit only when a website dependency input changed,
  bandit only when Python (or its settings) changed. Each still runs when the workflow or .github/scripts/pr_scope.py changes, when the scope
  cannot decide, and on every push to main, the weekly run and any manual run. gitleaks is never filtered.
"""
import importlib.util
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
WORKFLOWS = ROOT / ".github" / "workflows"
SCRIPTS = ROOT / ".github" / "scripts"


def _load(name):
    sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


codeql_scope = _load("codeql_scope")
pr_scope = _load("pr_scope")


def _doc(name):
    return yaml.safe_load((WORKFLOWS / name).read_text())


def _on(doc):
    return doc.get("on", doc.get(True)) or {}


# ---- CodeQL ---------------------------------------------------------------------------------------------------------------------------------

def _never_read_by_both():
    return set.intersection(*(set(v) for v in codeql_scope.NEVER_READ.values()))


def test_codeql_ignores_on_pull_requests_exactly_what_neither_extractor_reads():
    on = _on(_doc("codeql.yml"))
    ignored = on["pull_request"]["paths-ignore"]
    assert all(p.startswith("**/*.") and p.count(".") == 1 for p in ignored), ignored
    exts = {p[len("**/*."):] for p in ignored}
    assert exts == _never_read_by_both()
    # and each is never read by every language the workflow analyses
    for lang, never in codeql_scope.NEVER_READ.items():
        assert exts <= set(never), lang


def test_codeql_never_ignores_what_the_javascript_extractor_reads():
    exts = {p[len("**/*."):] for p in _on(_doc("codeql.yml"))["pull_request"]["paths-ignore"]}
    for read in ("json", "js", "ts", "tsx", "jsx", "mjs", "html", "yml", "yaml", "py"):
        assert read not in exts


def test_codeql_config_and_workflow_changes_are_never_ignored():
    import fnmatch
    ignored = _on(_doc("codeql.yml"))["pull_request"]["paths-ignore"]
    for path in (".github/workflows/codeql.yml", ".github/scripts/codeql_scope.py", ".github/codeql/codeql-config.yml"):
        assert not any(fnmatch.fnmatch(path, p.replace("**/", "*")) for p in ignored), path


def test_codeql_push_and_schedule_are_never_filtered():
    on = _on(_doc("codeql.yml"))
    for event in ("push", "schedule"):
        spec = on.get(event)
        if isinstance(spec, dict):
            assert not {"paths", "paths-ignore"} & set(spec), event


# ---- Security -------------------------------------------------------------------------------------------------------------------------------

FILTERED = {"dependencies": "deps_python", "website-dependencies": "deps_website", "code": "bandit"}


def test_every_commit_on_main_gets_a_server_image():
    """The server deploys the newest green commit, whatever it changed, and builds the image itself on 2 GB when GitHub made none (31 Dec 2026: a
    merge of the root CLAUDE.md alone, and the site hardly answered for about half an hour). So the image build is filtered by nothing."""
    doc = _doc("platform-image.yml")
    assert _on(doc)["push"] == {"branches": ["main"]}
    for job in doc["jobs"].values():
        assert "if" not in job
        assert not any("if" in step for step in job["steps"])


def test_security_has_no_workflow_level_path_filter():
    for event, spec in _on(_doc("platform-security.yml")).items():
        if isinstance(spec, dict):
            assert not {"paths", "paths-ignore"} & set(spec), event


def test_the_scope_job_runs_only_on_pull_requests():
    scope = _doc("platform-security.yml")["jobs"]["scope"]
    assert "github.event_name == 'pull_request'" in scope["if"]
    assert set(scope["outputs"]) == set(FILTERED.values())
    assert "pr_scope.py" in scope["steps"][-1]["run"]


def test_each_filtered_job_runs_on_every_non_pull_request_event_and_when_the_scope_fails():
    jobs = _doc("platform-security.yml")["jobs"]
    for job, output in FILTERED.items():
        spec = jobs[job]
        assert spec["needs"] == "scope", job
        cond = spec["if"]
        assert "!cancelled()" in cond, job                       # a skipped scope (push, schedule, dispatch) does not skip the job
        assert "github.event_name != 'pull_request' ||" in cond, job
        assert "needs.scope.result != 'success' ||" in cond, job
        assert f"needs.scope.outputs.{output} == 'true'" in cond, job


def test_gitleaks_runs_on_every_pull_request():
    secrets = _doc("platform-security.yml")["jobs"]["secrets"]
    assert "needs" not in secrets
    assert secrets["if"].strip() == "${{ !github.event.pull_request.draft }}"
    assert "gitleaks" in yaml.safe_dump(secrets)


def test_the_scope_has_an_input_list_for_each_filtered_job():
    assert set(pr_scope.INPUTS) == set(FILTERED.values())


def _decide(*files):
    return {k: v for k, (v, _) in pr_scope.decide(list(files)).items()}


def test_documents_only_skip_all_three():
    assert _decide("finlit-platform/docs/MAINTAINER-MAP.md", "finlit-platform/backend/data/reports/a.json") == \
        {"deps_python": False, "deps_website": False, "bandit": False}


def test_each_dependency_source_runs_its_audit():
    for f in ("finlit-platform/backend/requirements.txt", "finlit-platform/site-api/backend/requirements.txt", "x/requirements-dev.txt",
              "x/constraints.txt", "x/pyproject.toml", "x/setup.cfg", "x/setup.py", "x/Pipfile", "x/Pipfile.lock", "x/poetry.lock",
              ".github/scripts/audit_ignores.py"):
        assert _decide(f)["deps_python"], f
    for f in ("finlit-platform/frontend/package.json", "finlit-platform/frontend/package-lock.json", "x/npm-shrinkwrap.json", "x/yarn.lock",
              "x/pnpm-lock.yaml", "x/.npmrc", "finlit-platform/frontend/audit-allow.json", "finlit-platform/frontend/scripts/audit-check.mjs"):
        assert _decide(f)["deps_website"], f


def test_a_dockerfile_runs_both_audits():
    for f in ("finlit-platform/Dockerfile", "deploy/aws/Dockerfile.backend", "x/frontend.dockerfile"):
        d = _decide(f)
        assert d["deps_python"] and d["deps_website"], f


def test_python_and_its_settings_run_bandit():
    for f in ("finlit-platform/backend/finlit/worker.py", "x/a.pyi", "x/tox.ini", "x/.bandit", "x/bandit.yaml", "x/pyproject.toml"):
        assert _decide(f)["bandit"], f
    assert not _decide("finlit-platform/frontend/src/App.tsx")["bandit"]


def test_the_workflow_or_the_scope_itself_runs_everything():
    for f in (".github/workflows/platform-security.yml", ".github/scripts/pr_scope.py"):
        assert set(_decide(f).values()) == {True}, f


def test_an_unknown_or_empty_file_list_runs_everything():
    assert set(v for v, _ in pr_scope.decide(None).values()) == {True}
    assert set(v for v, _ in pr_scope.decide([]).values()) == {True}


def test_patterns_ignore_case():
    assert _decide("X/REQUIREMENTS.TXT")["deps_python"]
    assert _decide("x/Package-Lock.json")["deps_website"]
