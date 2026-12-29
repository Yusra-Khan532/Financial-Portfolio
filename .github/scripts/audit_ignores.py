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
    {
        # Published 22 Dec 2026 00:26 UTC. Every Pillow release (1.0 to 13.0.0) is affected and no fixed release exists yet: the fix is merged
        # upstream (python-pillow/Pillow PR #10641, commit f1d7ae17) but not released. REPLACE THIS ENTRY WITH THE PILLOW UPGRADE THE DAY 13.0.1
        # (or any fixed release) SHIPS: pin it in backend/requirements.txt and delete this entry.
        "id": "GHSA-rr9w-vmjp-9cg9",
        "alias": "CVE-2026-137940",
        "file": "finlit-platform/backend/requirements.txt",
        "until": "2027-01-04",
        "why": ("Pillow ImageMath integer divide/modulo (INT32_MIN by -1) can crash the process. Not reachable from FinLit: no FinLit code imports PIL "
                "(guarded by tests/test_audit_ignores.py), Pillow comes only through reportlab and pdfplumber, and neither they nor any other "
                "installed package outside PIL's own ImageMath.py uses ImageMath. No fixed Pillow release exists yet; checked again on 28 Dec 2026 "
                "at 16:18 UTC: PyPI's newest is still 13.0.0 and the advisory lists no fixed release, so the date moved to 4 Jan 2027 (one week); "
                "13.0.1 or any fixed release replaces this entry."),
    },
    {
        # The same advisory reaches site-api through reportlab 4.5.1 (pillow>=9.0.0). Added the same day, with the same date and the same rule:
        # replace it with the Pillow upgrade the day a fixed release ships.
        "id": "GHSA-rr9w-vmjp-9cg9",
        "alias": "CVE-2026-137940",
        "file": "finlit-platform/site-api/backend/requirements.txt",
        "until": "2027-01-04",
        "why": ("Pillow ImageMath integer divide/modulo (INT32_MIN by -1) can crash the process. Not reachable from site-api: no site-api code "
                "imports PIL (guarded by tests/test_audit_ignores.py), Pillow comes only through reportlab, and no installed package outside "
                "PIL's own ImageMath.py uses ImageMath. No fixed Pillow release exists yet; checked again on 28 Dec 2026 at 16:18 UTC: PyPI's "
                "newest is still 13.0.0 and the advisory lists no fixed release, so the date moved to 4 Jan 2027 (one week); 13.0.1 or any fixed "
                "release replaces this entry."),
    },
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
