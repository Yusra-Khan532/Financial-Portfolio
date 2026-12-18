"""Task #766 (the team's comparison of 18 Dec 2026, point 7): does the live site send every section of every deep report?

    python scripts/deep_report_live_check.py [--base https://finlitventures.com]       exit 0 = every report whole, 1 = a section missing

The Banks Full report sent 15 of its 17 sections live ("Growth drivers" and "Questions people ask" were held in the live database) while its
file and the same code send 17 locally, and nothing said so. This reads each deep report's Full view as a visitor (signed out: every section
is listed, the paid ones locked) and compares its section keys with the report's file (finlit/learn/data/deep/<doc_id>.json). It prints each
page's date beside it (point 2: the date of the figures shown). Read-only, one request a second.

Where it runs: CI cannot reach the live site, so it runs after each deploy from any machine with Python (the coordinating session runs it), and
an administrator sees the same in GET /api/admin/learn/held, with the check results that hold a section.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from finlit.learn import pack, tree   # noqa: E402

UA = "FinLit-deep-report-live-check/1.0"


def get(base: str, path: str) -> Any:
    req = urllib.request.Request(base + path, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:   # nosec B310 - the site's own https address
        return json.loads(r.read().decode("utf-8"))


def compare(doc_id: str, live: Dict[str, Any]) -> List[str]:
    """The problems of one deep report as served, against its file."""
    want = [s["key"] for s in (pack.doc(doc_id, "full") or {}).get("sections") or []]
    have = [s["key"] for s in live.get("sections") or []]
    out = [f"{doc_id}: section {k!r} of the file is not sent (held or missing in the live database)" for k in want if k not in have]
    out += [f"{doc_id}: section {k!r} is sent but is not in the file" for k in have if k not in want]
    if live.get("eb") and live["eb"] != "Industry · Deep report":
        out.append(f"{doc_id}: the live Full view is not the deep report ({live['eb']!r})")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://finlitventures.com")
    a = ap.parse_args()
    base, problems = a.base.rstrip("/"), []
    for doc_id in pack.deep_ids():
        d = tree.by_id()[doc_id]
        live = get(base, "/api/learn/doc?" + urllib.parse.urlencode({"path": d["slug"], "view": "full"}))
        p = compare(doc_id, live)
        problems += p
        print(f"{'OK  ' if not p else 'FAIL'} {doc_id}: {len(live.get('sections') or [])} sections sent, page date {live.get('as_of')}")
        time.sleep(1.0)
    for p in problems:
        print("  ", p)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
