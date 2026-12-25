"""23 Dec 2026 (for #899): deploy/aws/auto-deploy.sh waits for a calm host before a website deploy, including no long job running, read from job_runs
by name (it runs on the host: no Python, no registry). HANDOVER_LONG_JOBS must be the registry's long jobs (bulk and audit, deploy_gate.LONG_CLASSES)
less finedge-capture, which is left out on purpose: under #2160 it runs most of the night, its memory is small, and the swap and pressure readings
catch what it adds (counted, the gate would open in about 3% of night minutes)."""
import re
from pathlib import Path

from finlit.jobs.deploy_gate import LONG_CLASSES
from finlit.jobs.registry import build_jobs

SCRIPT = Path(__file__).resolve().parents[2] / "deploy" / "aws" / "auto-deploy.sh"


def test_the_handover_gates_long_jobs_are_the_registrys_less_the_capture():
    m = re.search(r'^HANDOVER_LONG_JOBS="([^"]*)"$', SCRIPT.read_text(), re.M)
    assert m, "HANDOVER_LONG_JOBS not found in auto-deploy.sh"
    listed = m.group(1).split()
    assert listed == sorted(listed) and len(listed) == len(set(listed))
    long_jobs = {j.name for j in build_jobs({}) if j.cls in LONG_CLASSES}
    assert "finedge-capture" in long_jobs and "finedge-capture" not in listed
    assert set(listed) == long_jobs - {"finedge-capture"}


def test_the_gate_comes_before_the_backup_and_the_deploy_and_takes_no_slot_when_deferred():
    text = SCRIPT.read_text()
    gate = text.index("until host_calm; do")
    assert gate < text.index('date +%s > "$STATE/last_deploy_at"') < text.index('bash "$DEPLOY_SH" deploy >> "$LOG"')
    assert gate < text.index('bash "$DEPLOY_SH" backup >> "$LOG"')
