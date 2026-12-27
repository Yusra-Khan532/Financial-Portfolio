"""Task #887 (UPGRADE-PLAN.md L1a, NBFC and housing finance): the ratios a listed NBFC or housing finance company prints with its quarterly
results, read by rules (no model).

SEBI's listing rules (Regulation 52(4)) make a company with listed debt, which is nearly every large NBFC and HFC, print with its results a set
of ratios for each column of its results table, and the sector's own: gross and net Stage 3 (non-performing) assets as a % of loans, the
capital to risk-weighted assets ratio (CRAR), the provision coverage ratio, the liquidity coverage ratio and the debt-equity ratio. The table
has the same column shape as a bank's, so the shared reader of bank_results.py reads it with every check it makes. What this reader adds:
- a Stage 3 line is read only when it is a ratio (its label says "%" or "ratio", or its figures are printed with "%"): the amounts in crore
  printed beside it are never taken;
- the debt-equity ratio is in times; the pairs must agree (net Stage 3 not above gross).
The ids are the measure keys FinLit already uses (gnpa, nnpa, car, pcr), so a bank's and an NBFC's figures read the same way.
Pure functions: no database, no network.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .bank_results import Label, read_table

READER = "nbfc-results-3"   # 3 (27 Dec): a sentence is never a row; a date's day never a figure (the results-filing audit)
#        nbfc-results-2: 2 (22 Dec): dates split over two lines (bank_results.head_columns)

_S3 = r"(?:stage\s*-?\s*(?:3|iii)(?:\s+assets?)?|n\.?p\.?a\.?s?|non[-\s]performing\s+assets?)"
LABELS: Tuple[Label, ...] = (
    ("gnpa", re.compile(r"(?:%\s*of\s*)?gross\s+" + _S3 + r"(?:\s*(?:ratio|to\s+gross\s+(?:loans|advances)))?(?:\s*\(\s*%\s*\))?", re.I), 0.0, 40.0),
    ("nnpa", re.compile(r"(?:%\s*of\s*)?net\s+" + _S3 + r"(?:\s*(?:ratio|to\s+net\s+(?:loans|advances)))?(?:\s*\(\s*%\s*\))?", re.I), 0.0, 25.0),
    ("car", re.compile(r"(?:capital\s+to\s+risk[-\s]*(?:weighted\s+)?assets?\s+ratio|capital\s+adequacy\s+ratio)(?:\s*\(?\s*crar\s*\)?)?(?:\s*\(\s*%\s*\))?|"
                       r"\bcrar\b(?:\s*\(\s*%\s*\))?", re.I), 5.0, 100.0),
    ("pcr", re.compile(r"provision(?:ing)?\s+coverage\s+(?:ratio)?(?:\s*\(\s*%\s*\))?", re.I), 0.0, 150.0),
    ("lcr", re.compile(r"liquidity\s+coverage\s+ratio(?:\s*\(\s*%\s*\))?", re.I), 10.0, 2000.0),
    ("debt_equity", re.compile(r"debt[-\s]*(?:to[-\s]*)?equity\s+ratio(?:\s*\((?:times|x)\))?", re.I), 0.0, 20.0),
)
UNIT = {"debt_equity": "x"}


def _skip(kpi: str, line: str, hit: Any) -> bool:
    if kpi in ("gnpa", "nnpa"):
        m = hit[0]
        label = m.group(0).lower()
        rest = line[m.end():]
        return not ("%" in label or "ratio" in label or "%" in rest)
    return False


def read(pages: Sequence[Any], filed: Optional[date] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """The ratios of one NBFC or HFC results filing: (values, checks). The debt-equity ratio in times, the rest in %. Pure: tested."""
    vals, checks = read_table(pages, filed, LABELS, pairs=(("nnpa", "gnpa"),), skip=_skip)
    for v in vals:
        v["unit"] = UNIT.get(v["kpi"], "%")
    return vals, checks
