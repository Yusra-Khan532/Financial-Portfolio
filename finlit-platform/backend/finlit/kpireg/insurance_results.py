"""Task #887 (UPGRADE-PLAN.md L1a, Insurance): the analytical ratios of an insurer's quarterly results filing, read by rules (no model).

IRDAI's format for a listed insurer's results makes it print "Analytical Ratios" for each column of its results table (the quarter, the previous
quarter, the same quarter a year ago, then the half year or nine months, then the last year: the same shape as a bank's, so the shared reader of
bank_results.py reads it, with every check it makes):
- a life insurer: the solvency ratio, the expense of management ratio, the persistency ratios (13th to 61st month, on the premium basis and on
  the number of policies) and the conservation ratio;
- a general insurer: the solvency ratio, the combined ratio, the net retention ratio, the net commission ratio and the return on net worth.
What this reader adds:
- the solvency ratio is kept in times (IRDAI's minimum is 1.5): a figure printed with "%" (195%) is divided by 100, one printed without it is
  taken as times only between 0.5 and 6, else dropped (never guessed);
- the persistency ratios are kept on the premium basis only: a 13th or 61st month line counts after a "premium basis" heading, never after a
  "number of policies" heading; with neither heading on the page the value says its basis is not stated.
Pure functions: no database, no network.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .bank_results import Label, read_table

READER = "insurance-results-4"   # 4 (27 Dec): a sentence ("13th month and 61st month were ...") is never a row
#        insurance-results-3: 3 (22 Dec): dates split over two lines (bank_results.head_columns)
#                                 2 (21 Dec): the shared reader's new layouts (bank_results.read_table)

LABELS: Tuple[Label, ...] = (
    ("solvency", re.compile(r"solvency\s+(?:margin\s+)?ratio(?:\s*\((?:times|x|%)\))?|available\s+solvency\s+margin\s+to\s+required[^0-9]{0,40}?",
                            re.I), 0.5, 6.0),
    ("expense_ratio", re.compile(r"expenses?\s+of\s+management\s+(?:ratio|to\s+gross\s+(?:direct\s+)?premium[^0-9%]{0,20}?)(?:\s*\(%\))?", re.I),
     1.0, 80.0),
    ("persistency_13m", re.compile(r"\b13(?:th)?\s*months?(?:\s*\(%\))?", re.I), 20.0, 100.0),
    ("persistency_61m", re.compile(r"\b61(?:st)?\s*months?(?:\s*\(%\))?", re.I), 5.0, 100.0),
    ("conservation", re.compile(r"conservation\s+ratio(?:\s*\(%\))?", re.I), 20.0, 120.0),
    ("combined_ratio", re.compile(r"combined\s+ratio(?:\s*\(%\))?", re.I), 50.0, 250.0),
    ("net_retention", re.compile(r"net\s+retention\s+ratio(?:\s*\(%\))?", re.I), 5.0, 100.0),
    ("net_commission", re.compile(r"net\s+commission\s+ratio(?:\s*\(%\))?", re.I), -30.0, 60.0),
    ("ronw", re.compile(r"return\s+on\s+(?:average\s+)?net\s*worth(?:\s*\((?:%|annuali[sz]ed|not\s+annuali[sz]ed)[^)]*\))*(?:\s*%)?", re.I),
     -100.0, 100.0),
)
UNIT = {"solvency": "x"}           # every other ratio is in %


def _mode(line: str, mode: Optional[str]) -> Optional[str]:
    low = line.lower()
    if re.search(r"number\s+of\s+polic", low):
        return "number"
    if re.search(r"premium\s+basis|basis\s*:\s*premium|on\s+premium", low):
        return "premium"
    return mode


# a conservation or persistency line of one line of business ("Conservation Ratio Participating Life- Individual & group"): IRDAI's table
# gives these per segment, and a segment's ratio is never the insurer's (the table-row audit, 27 Dec 2026: HDFC Life)
_SEGMENT = re.compile(r"\b(?:participating|non[-\s]?par(?:ticipating)?|linked|unit[-\s]linked|pension|annuity|group|individual|health|"
                      r"variable|savings|protection)\b", re.I)


def _skip(kpi: str, line: str, hit: Any) -> bool:
    m, mode = hit
    if kpi in ("conservation", "persistency_13m", "persistency_61m"):
        first = re.search(r"\d", line[m.end():])
        if _SEGMENT.search(line[m.end():m.end() + (first.start() if first else 80)]) or _SEGMENT.search(line[:m.start()]):
            return True
    return kpi.startswith("persistency") and mode == "number"


def _convert(kpi: str, v: float, pct: bool) -> Optional[float]:
    if kpi == "solvency":
        if pct:
            return round(v / 100.0, 4)
        return v if 0.5 <= v <= 6.0 else None
    return v


def _basis(kpi: str, line: str, mode: Optional[str]) -> str:
    if kpi.startswith("persistency"):
        return "premium basis" if mode == "premium" else "basis not stated on the page"
    if kpi == "ronw":
        low = line.lower()
        if re.search(r"not\s+annuali[sz]ed|non[-\s]annuali[sz]ed", low):
            return "not annualised"
        if "annuali" in low:
            return "annualised"
    return ""


def read(pages: Sequence[Any], filed: Optional[date] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """The analytical ratios of one insurer's results filing: (values, checks). The solvency ratio in times, the rest in %. Pure: tested."""
    vals, checks = read_table(pages, filed, LABELS, skip=_skip, convert=_convert, mode_of=_mode, basis_of=_basis)
    for v in vals:
        v["unit"] = UNIT.get(v["kpi"], "%")
    return vals, checks
