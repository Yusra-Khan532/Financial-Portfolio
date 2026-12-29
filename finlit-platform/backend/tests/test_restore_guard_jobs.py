"""23 Dec 2026 (for #899): deploy/aws/restore-lost-reports.sh refuses to check or run while a long job is running, read from job_runs by name
(it runs in the database container, which has no Python and no registry). Its LONG_JOBS list must be exactly the registry's long jobs (bulk and
audit classes, deploy_gate.LONG_CLASSES), or a new long job would not stop it."""
import re
from pathlib import Path

from finlit.jobs.deploy_gate import LONG_CLASSES
from finlit.jobs.registry import build_jobs

SCRIPT = Path(__file__).resolve().parents[2] / "deploy" / "aws" / "restore-lost-reports.sh"


def test_the_restore_scripts_long_jobs_are_the_registrys():
    m = re.search(r'^LONG_JOBS="([^"]*)"$', SCRIPT.read_text(), re.M)
    assert m, "LONG_JOBS not found in restore-lost-reports.sh"
    listed = m.group(1).split()
    assert listed == sorted(listed) and len(listed) == len(set(listed))          # sorted, once each: a diff reads clearly
    assert set(listed) == {j.name for j in build_jobs({}) if j.cls in LONG_CLASSES}


def test_the_guard_runs_before_anything_is_read_or_written():
    text = SCRIPT.read_text()
    guard = text.index('long_now="$(psql')
    for step in ("# 1. the dump: by the time in its name", 'pg_restore --list "$dump"', 'data_bytes="$(pg_restore', '-c "CREATE DATABASE $SCRATCH"'):
        assert guard < text.index(step), step
