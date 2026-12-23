"""The main-red alarm (.github/scripts/main_red_alarm.py, the owner's "permanent solution" of 21 Dec 2026): one issue while Platform CI fails on main,
updated rather than repeated, closed when main passes again; out-of-order runs never reopen or close it wrongly."""
import importlib.util
import json
import subprocess
from pathlib import Path

_path = Path(__file__).resolve().parents[3] / ".github" / "scripts" / "main_red_alarm.py"
_spec = importlib.util.spec_from_file_location("main_red_alarm", _path)
alarm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(alarm)

LOG = """2026-12-21T13:31:20.1Z ============ short test summary info ============
2026-12-21T13:31:20.2Z FAILED tests/test_a3auto_862_kpis.py::test_a_kpi_source_that_would_mislead_leaves_the_figure_unmarked - assert ('fsrc' ...
2026-12-21T13:31:20.3Z ERROR tests/test_report_kpi_chart_890.py::test_the_bank_report - RuntimeError: coroutine raised StopIteration
2026-12-21T13:31:20.4Z FAILED tests/test_a3auto_862_kpis.py::test_a_kpi_source_that_would_mislead_leaves_the_figure_unmarked - again
2026-12-21T13:31:20.5Z 2 failed, 2279 passed in 1344.58s"""


def run(conclusion="failure", created="2026-12-21T12:00:00Z", rid=1, branch="main", event="push"):
    return {"id": rid, "workflow_id": 7, "head_branch": branch, "event": event, "conclusion": conclusion, "created_at": created,
            "head_sha": "abcdef1234567890", "html_url": f"https://github.com/o/r/actions/runs/{rid}"}


def test_the_failing_tests_are_read_from_pytests_summary_lines_once_each():
    assert alarm.failing_tests([LOG]) == ["tests/test_a3auto_862_kpis.py::test_a_kpi_source_that_would_mislead_leaves_the_figure_unmarked",
                                          "tests/test_report_kpi_chart_890.py::test_the_bank_report"]
    assert alarm.title_for(alarm.failing_tests([LOG]), ["backend shard 1"]).startswith("main is red: tests/test_a3auto_862_kpis.py::") \
        and alarm.title_for(alarm.failing_tests([LOG]), []).endswith("(+1 more)")
    assert alarm.title_for([], ["deploy (zero downtime, real Docker)"]) == "main is red: deploy (zero downtime, real Docker)"


def test_out_of_order_runs_never_report_a_fixed_main_or_close_a_broken_one():
    newer_green, newer_red = run("success", "2026-12-21T13:00:00Z", 2), run("failure", "2026-12-21T13:00:00Z", 3)
    assert alarm.decide(run("failure"), []) == "report"
    assert alarm.decide(run("timed_out"), [run("cancelled", "2026-12-21T13:00:00Z", 4)]) == "report"    # a replaced run says nothing
    assert alarm.decide(run("failure"), [newer_green]) == "nothing"                                    # main is already green again
    assert alarm.decide(run("success"), []) == "close"
    assert alarm.decide(run("success"), [newer_red]) == "nothing"                                      # a newer run already failed
    assert alarm.decide(run("cancelled"), []) == "nothing"                                             # replaced by a newer push, by design
    assert alarm.decide(run("failure", branch="claude/x"), []) == "nothing" and alarm.decide(run("failure", event="pull_request"), []) == "nothing"


class FakeGitHub:
    def __init__(self, runs=(), issues=(), label_exists=False):
        self.runs, self.issues, self.label_exists, self.calls = list(runs), list(issues), label_exists, []

    def __call__(self, args, data=None):
        path = args[0]
        method = args[args.index("-X") + 1] if "-X" in args else "GET"
        self.calls.append((method, path, data))
        if "/actions/workflows/" in path:
            return {"workflow_runs": self.runs}
        if path.endswith("/jobs?per_page=100"):
            return {"jobs": [{"id": 11, "name": "backend shard 1", "conclusion": "failure"}, {"id": 12, "name": "site-api", "conclusion": "success"}]}
        if path.endswith("/logs"):
            return LOG
        if "/issues?labels=" in path:
            return self.issues
        if path.endswith("/labels") and self.label_exists:
            raise subprocess.CalledProcessError(1, "gh")
        return {}


def _main(monkeypatch, tmp_path, gh, the_run):
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"workflow_run": the_run}))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    assert alarm.main(gh) == 0
    return [(m, p.split("o/r/", 1)[-1], d) for m, p, d in gh.calls if m != "GET"]


def test_a_red_main_opens_one_issue_with_the_failing_tests(monkeypatch, tmp_path):
    writes = _main(monkeypatch, tmp_path, FakeGitHub(label_exists=True), run("failure"))
    created = [d for m, p, d in writes if m == "POST" and p == "issues"]
    assert len(created) == 1 and created[0]["labels"] == ["main-red"] and created[0]["title"].startswith("main is red: tests/test_a3auto_862_kpis.py")
    assert "`tests/test_report_kpi_chart_890.py::test_the_bank_report`" in created[0]["body"] and "backend shard 1" in created[0]["body"]


def test_a_second_red_run_updates_the_open_issue_and_comments_only_when_the_tests_changed(monkeypatch, tmp_path):
    title = alarm.title_for(alarm.failing_tests([LOG]), [])
    same = _main(monkeypatch, tmp_path, FakeGitHub(issues=[{"number": 5, "title": title}]), run("failure"))
    assert [(m, p) for m, p, _ in same] == [("PATCH", "issues/5")]                                    # updated, no new issue, no comment
    changed = _main(monkeypatch, tmp_path, FakeGitHub(issues=[{"number": 5, "title": "main is red: tests/test_old.py::x"}]), run("failure"))
    assert [(m, p) for m, p, _ in changed] == [("PATCH", "issues/5"), ("POST", "issues/5/comments")]


def test_a_green_main_closes_the_open_issue_and_a_replaced_run_does_nothing(monkeypatch, tmp_path):
    writes = _main(monkeypatch, tmp_path, FakeGitHub(issues=[{"number": 5, "title": "main is red: x"}]), run("success"))
    assert [(m, p) for m, p, _ in writes] == [("POST", "issues/5/comments"), ("PATCH", "issues/5")] and writes[1][2]["state"] == "closed"
    assert _main(monkeypatch, tmp_path, FakeGitHub(issues=[{"number": 5}]), run("cancelled")) == []


# ------------------------------------------------------------------------------------------------ early report from a failing shard (22 Dec 2026)

class EarlyGitHub:
    """GitHub for the early report: this run, the newer main runs, the open main-red issues; records every write."""

    def __init__(self, newer=(), issues=(), run_event="push", run_branch="main"):
        self.newer, self.issues, self.calls = list(newer), [dict(i) for i in issues], []
        self.run = {"id": 5, "workflow_id": 7, "head_branch": run_branch, "event": run_event, "created_at": "2026-12-22T09:00:00Z",
                    "head_sha": "abcdef1234567890", "html_url": "https://github.com/o/r/actions/runs/5"}

    def __call__(self, args, data=None):
        path = args[0]
        method = args[args.index("-X") + 1] if "-X" in args else "GET"
        self.calls.append((method, path, data))
        if path.endswith("/actions/runs/5"):
            return self.run
        if "/actions/workflows/" in path:
            return {"workflow_runs": self.newer}
        if "/issues?labels=" in path:
            return [i for i in self.issues if i.get("state", "open") == "open"]
        if path.endswith("/issues") and method == "POST":
            self.issues.append({"number": 100 + len(self.issues), "title": data["title"], "body": data["body"]})
            return self.issues[-1]
        return {}

    def writes(self):
        return [(m, p) for m, p, _ in self.calls if m != "GET"]


ENV = {"GITHUB_REPOSITORY": "o/r", "GITHUB_RUN_ID": "5"}
TESTS = alarm.failing_tests([LOG])


def test_a_failing_shard_on_main_opens_the_issue_at_once_naming_its_tests():
    gh = EarlyGitHub()
    assert alarm.early(TESTS, "1", gh, ENV) == "opened"
    issue = [d for m, p, d in gh.calls if m == "POST" and p.endswith("/issues")][0]
    assert issue["title"] == "main is red: " + TESTS[0] + " (+1 more)" and issue["labels"] == ["main-red"]
    assert all(t in issue["body"] for t in TESTS) and "Reported by backend shard 1 as soon as its tests ended" in issue["body"]


def test_an_open_issue_gets_only_the_tests_it_does_not_name_yet_and_nothing_when_it_names_them_all():
    gh = EarlyGitHub(issues=[{"number": 9, "title": "main is red: x", "body": f"- `{TESTS[0]}`"}])
    assert alarm.early(TESTS, "2", gh, ENV) == "added"
    [(m, p, d)] = [c for c in gh.calls if c[0] == "POST"]
    assert p.endswith("/issues/9/comments") and TESTS[1] in d["body"] and TESTS[0] not in d["body"] and "backend shard 2" in d["body"]
    gh = EarlyGitHub(issues=[{"number": 9, "title": "main is red: x", "body": "\n".join(f"- `{t}`" for t in TESTS)}])
    assert alarm.early(TESTS, "2", gh, ENV) == "known" and gh.writes() == []


def test_nothing_is_raised_when_a_newer_main_run_already_passed_or_the_run_is_not_a_main_push():
    gh = EarlyGitHub(newer=[{"id": 6, "created_at": "2026-12-22T09:30:00Z", "conclusion": "success"}])
    assert alarm.early(TESTS, "0", gh, ENV) == "newer-green" and gh.writes() == []
    gh = EarlyGitHub(newer=[{"id": 4, "created_at": "2026-12-22T08:30:00Z", "conclusion": "success"}])   # an older green run does not count
    assert alarm.early(TESTS, "0", gh, ENV) == "opened"
    for kw in ({"run_event": "pull_request"}, {"run_branch": "claude/x"}):
        gh = EarlyGitHub(**kw)
        assert alarm.early(TESTS, "0", gh, ENV) == "not-main" and gh.writes() == []


def test_two_shards_opening_at_once_leave_one_issue_open():
    gh = EarlyGitHub(issues=[{"number": 50, "title": "main is red: y", "body": "other shard", "state": "hidden"}])
    lists = {"n": 0}

    def call(args, data=None):              # the other shard's issue #50 appears between our first look and our create
        if "/issues?labels=" in args[0]:
            lists["n"] += 1
            if lists["n"] == 2:
                gh.issues[0]["state"] = "open"
        return gh(args, data)
    assert alarm.early(TESTS, "3", call, ENV) == "opened"
    closed = [p for m, p, d in gh.calls if m == "PATCH" and d == {"state": "closed", "state_reason": "not_planned"}]
    assert closed == ["repos/o/r/issues/101"]                         # ours, the newer one, closed as the duplicate of #50


def test_the_workflow_reports_early_only_from_a_failing_shard_on_a_push_to_main():
    import yaml
    wf = yaml.safe_load((_path.parents[1] / "workflows" / "platform-ci.yml").read_text())
    shard = wf["jobs"]["backend-shard"]
    step = next(s for s in shard["steps"] if "--early" in str(s.get("run", "")))
    assert step["if"] == "${{ failure() && github.event_name == 'push' && github.ref == 'refs/heads/main' }}"
    tests = next(s for s in shard["steps"] if s.get("name") == "Backend tests (this shard's files)")
    assert "set -o pipefail" in tests["run"] and "| tee " in tests["run"]          # the shard still fails when a test fails
    assert shard["permissions"] == {"contents": "read", "actions": "read", "issues": "write"}
