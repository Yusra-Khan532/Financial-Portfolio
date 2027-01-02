"""Advisories pip-audit may ignore, each for one requirements file and only until a date (the owner's decision, 22 Dec 2026).

Prints the pip-audit flags for a requirements file today (stdout) and, for each advisory it ignores, one line saying which, until when and why
(stderr, so the job log shows it). After its date an advisory is no longer ignored and the audit fails again, so an ignore cannot be forgotten.
Every advisory not listed here, and every other requirements file, stays strict.

    flags=$(python3 .github/scripts/audit_ignores.py finlit-platform/backend/requirements.txt)
    pip-audit --strict -r finlit-platform/backend/requirements.txt $flags

Tests: finlit-platform/backend/tests/test_audit_ignores.py (the date logic, and that FinLit never uses what an ignored advisory is about).
"""
from __future__ import annotations

import sys
from datetime import date, datetime, timezone
from typing import Dict, List, Optional

IGNORES: List[Dict[str, str]] = [
    # Empty. The Pillow advisory GHSA-rr9w-vmjp-9cg9 (CVE-2026-137940), ignored for the backend and site-api from 22 Dec 2026, ended on
    # 2 Jan 2027 with its fix: both requirements files pin pillow==13.1.0, the first fixed release. An entry added here needs its file, its
    # date and why, and the owner's decision.
]


def active(file: str, today: date, ignores: Optional[List[Dict[str, str]]] = None) -> List[Dict[str, str]]:
    """The entries that apply to this requirements file today: on or before their date."""
    return [i for i in (IGNORES if ignores is None else ignores) if i["file"] == file and today <= date.fromisoformat(i["until"])]


def flags(file: str, today: date, ignores: Optional[List[Dict[str, str]]] = None) -> List[str]:
    out: List[str] = []
    for i in active(file, today, ignores):
        out += ["--ignore-vuln", i["id"]]
    return out


def main(argv: List[str]) -> int:
    if len(argv) != 1:
        print("usage: audit_ignores.py <requirements file>", file=sys.stderr)
        return 2
    today = datetime.now(timezone.utc).date()
    for i in active(argv[0], today):
        print(f"pip-audit: ignoring {i['id']} ({i['alias']}) in {i['file']} until {i['until']} (owner's decision, 22 Dec 2026): {i['why']}",
              file=sys.stderr)
    expired = [i for i in IGNORES if i["file"] == argv[0] and today > date.fromisoformat(i["until"])]
    for i in expired:
        print(f"pip-audit: {i['id']} is no longer ignored (its date {i['until']} has passed); upgrade the package or decide again", file=sys.stderr)
    print(" ".join(flags(argv[0], today)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
