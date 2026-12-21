"""Task #862 (A3-auto, step c): the whole deep report audit on a report the pipeline wrote, on the server, before anything is kept.

The checks are scripts/deep_report_audit.py's own (the site's pre-publish checks, depth, every figure traced to the fact file, the live marks, the
bases and sums, the overlap, the frozen dates, the aspect map), run on the report and its fact file as dicts, with the doc's level and industry
from the fact file (a pipeline report is written before the Learn tree knows it as deep). One audit for the sessions' reports and the pipeline's.
"""
from __future__ import annotations

import importlib.util
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .. import aspects

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "deep_report_audit.py"


@lru_cache(maxsize=1)
def script() -> Any:
    spec = importlib.util.spec_from_file_location("deep_report_audit", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)          # type: ignore[union-attr]
    return mod


def run_doc(doc: Dict[str, Any], facts: Dict[str, Any]) -> Tuple[List[str], List[str], Dict[str, Any]]:
    """(errors, warnings, stats) exactly as deep_report_audit.run gives them for a report file."""
    au = script()
    errors: List[str] = []
    warns: List[str] = []
    for line in au.site_checks(doc):
        (errors if line.startswith("error") else warns).append(line)
    errors += au.depth(doc)
    errors += au.circular(doc, facts)
    errors += au.audit_numbers(doc, facts)
    live_errors, marks = au.live_marks(doc, facts)
    errors += live_errors
    errors += au.bases(doc, facts) + au.bases_rest(doc, facts) + au.nested(doc) + au.frozen_dates(doc)
    warns += au.depth_warnings(doc, facts)
    g = facts.get("group") or {}
    level = g.get("level") if g.get("level") in ("macro", "sector", "industry", "sub") else "industry"
    a_errors, cov = aspects.check(doc, level, g.get("industry") or facts.get("industry"))
    errors += a_errors
    stats = {"sections": len(doc["sections"]), "live_marks": marks,
             "prose_words": sum(au.prose_words(s.get("body_html") or "") for s in doc["sections"]),
             "tables": sum((s.get("body_html") or "").count("<table") for s in doc["sections"]),
             "aspects_covered": cov["covered"], "aspects_applicable": cov["applicable"], "coverage_pct": cov["coverage_pct"],
             "untraced": sum(1 for e in errors if "not in the fact file" in e)}
    return errors, warns, stats
