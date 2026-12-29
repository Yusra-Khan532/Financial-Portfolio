"""Platform CI's job "backend": it needs a runner only when the backend shards did not all pass, and then it turns the run red (22 Dec 2026)."""
from pathlib import Path

import pytest
import yaml

JOBS = yaml.safe_load((Path(__file__).resolve().parents[3] / ".github" / "workflows" / "platform-ci.yml").read_text(encoding="utf-8"))["jobs"]


def test_the_job_waits_for_the_shards_and_is_skipped_only_when_they_all_passed():
    job = JOBS["backend"]
    assert job["needs"] == "backend-shard"
    conditions = [c.strip() for c in job["if"].removeprefix("${{").removesuffix("}}").split("&&")]
    assert "needs.backend-shard.result != 'success'" in conditions
    # !cancelled() makes it run after a failed or skipped shard: without a status function GitHub adds success() and it would never run then
    assert "!cancelled()" in conditions
    # any other condition could skip it on main after skipped shards; the draft gate's (#2165) is always true on a push
    assert set(conditions) <= {"!cancelled()", "needs.backend-shard.result != 'success'", "!github.event.pull_request.draft"}
    assert "||" not in job["if"] and "continue-on-error" not in job


@pytest.mark.parametrize("result", ["failure", "cancelled", "skipped"])
def test_the_job_fails_for_every_result_but_success(result):
    import subprocess
    script = JOBS["backend"]["steps"][0]["run"].replace("${{ needs.backend-shard.result }}", result)
    assert subprocess.run(["bash", "-e", "-c", script], capture_output=True).returncode != 0
