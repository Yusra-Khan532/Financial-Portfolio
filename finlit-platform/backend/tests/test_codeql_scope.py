"""CodeQL on pull requests (.github/scripts/codeql_scope.py, CI speed of 21 Dec 2026): a language is skipped only when every changed file has an
extension its extractor never reads; anything else, and every push to main, is analysed."""
import importlib.util
from pathlib import Path

_path = Path(__file__).resolve().parents[3] / ".github" / "scripts" / "codeql_scope.py"
_spec = importlib.util.spec_from_file_location("codeql_scope", _path)
scope = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(scope)

PY, JS = "python", "javascript-typescript"


def test_a_python_only_pull_request_is_analysed_as_python_but_not_as_javascript():
    files = ["finlit-platform/backend/finlit/macro.py", "finlit-platform/docs/MAINTAINER-MAP.md"]
    assert scope.decide(PY, files)[0] is True
    assert scope.decide(JS, files)[0] is False


def test_a_frontend_pull_request_is_analysed_as_javascript_but_not_as_python():
    files = ["finlit-platform/frontend/src/App.tsx", "finlit-platform/frontend/src/app.css"]
    assert scope.decide(JS, files)[0] is True
    assert scope.decide(PY, files)[0] is False


def test_markdown_only_is_analysed_by_neither():
    assert scope.decide(PY, ["finlit-platform/docs/a.md"])[0] is False
    assert scope.decide(JS, ["finlit-platform/docs/a.md", "README.md"])[0] is False


def test_files_the_javascript_extractor_reads_are_never_skipped():
    for f in ["data/report.json", "x/page.html", "deploy/compose.yml", "public/logo.svg", "a/b.mjs", "a/b.xml"]:
        assert scope.decide(JS, ["finlit-platform/backend/x.py", f])[0] is True, f


def test_unknown_or_extensionless_files_and_the_workflow_itself_are_always_analysed():
    for lang in (PY, JS):
        assert scope.decide(lang, ["finlit-platform/deploy/aws/Caddyfile"])[0] is True
        assert scope.decide(lang, ["Dockerfile", "a.md"])[0] is True
        assert scope.decide(lang, [".github/workflows/codeql.yml"])[0] is True
        assert scope.decide(lang, [".github/scripts/codeql_scope.py"])[0] is True
        assert scope.decide(lang, [])[0] is True                         # nothing listed: analyse
    assert scope.decide("go", ["a.md"])[0] is True                        # a language without a rule: analyse


def test_a_push_to_main_is_always_analysed(monkeypatch, capsys, tmp_path):
    out = tmp_path / "out"
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    assert scope.main([JS]) == 0
    assert out.read_text() == "scan=true\n" and "always analysed" in capsys.readouterr().out


def test_a_pull_request_whose_files_cannot_be_listed_is_analysed(monkeypatch, tmp_path):
    out = tmp_path / "out"
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    monkeypatch.setenv("PR_NUMBER", "1")
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    monkeypatch.setattr(scope, "pr_files", lambda repo, n: None)
    scope.main([JS])
    assert out.read_text() == "scan=true\n"
