"""Task #660 S3 (1 Jan 2027): a job failure has its own uptime check, apart from stale data, and each record says how long it is."""
import re
from pathlib import Path

from finlit.monitoring import _span_min, summarize

ROOT = Path(__file__).resolve().parents[2]


def test_gatus_asks_for_the_jobs_and_for_the_data_in_two_checks():
    conf = (ROOT / "deploy/aws/gatus/config.yaml").read_text()
    blocks = {m.group(1): m.group(0) for m in re.finditer(r"  - name: (.+?)\n(?:(?!  - name: ).*\n?)+", conf)}
    jobs, data = blocks["Background jobs"], blocks["Data freshness"]
    assert "[BODY].jobsHealthy == true" in jobs and "dataFresh" not in jobs.split("conditions:")[1]
    assert "[BODY].dataFresh == true" in data
    for b in (jobs, data):   # both stay with the administrators, and both mail
        assert "group: jobs" in b and "<<: *defaults" in b and "/api/jobs/status" in b


def test_the_status_answer_has_both_and_healthy_still_needs_both():
    src = (ROOT / "backend/finlit/jobs/status.py").read_text()
    jobs = re.search(r'out\["jobsHealthy"\] = (.+)', src).group(1)
    for part in ("alive", "db_ok", "not overdue", "not cred", "canary", "covered"):
        assert part in jobs
    assert "dataFresh" not in jobs
    assert 'out["healthy"] = out["jobsHealthy"] and out["dataFresh"]' in src


def test_a_record_says_how_long_it_is():
    def rows(step):
        return [{"success": True, "timestamp": f"2027-01-01T{i * step // 60:02d}:{i * step % 60:02d}:00.123456789Z"} for i in range(100)]
    assert _span_min(rows(1)) == 99 and _span_min(rows(5)) == 495
    assert _span_min([]) is None and _span_min(rows(1)[:1]) is None and _span_min([{}, {}]) is None
    assert summarize([{"name": "Home page", "group": "site", "results": rows(1)}])[0]["spanMin"] == 99
