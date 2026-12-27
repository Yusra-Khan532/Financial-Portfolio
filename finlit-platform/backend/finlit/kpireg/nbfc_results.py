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

from . import lender_ratios as LR
from .bank_results import Label, read_table

READER = "nbfc-results-4"   # 4 (27 Dec, #923): the Regulation 52(4) table read by its own shape (read_52_4)
#        nbfc-results-3: 3 (27 Dec): a sentence is never a row; a date's day never a figure (the results-filing audit)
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


# a measure's words however a scan spaced them, only to tell "the line is there but not read" from "not in the table" (never to read a figure)
LOOSE = {"gnpa": re.compile(r"g\s?r\s?o\s?s\s?s[^\n]{0,40}(?:n\s?p\s?a|s\s?t\s?a\s?g\s?e)", re.I),
         "nnpa": re.compile(r"\bn\s?e\s?t\s+(?:n\s?p\s?a|s\s?t\s?a\s?g\s?e)", re.I),
         "car": re.compile(r"c\s?a\s?p\s?i\s?t\s?a\s?l[^\n]{0,20}r\s?i\s?s\s?k|\bc\s?r\s?a\s?r\b|capital\s+adequacy", re.I),
         "pcr": re.compile(r"p\s?r\s?o\s?v\s?i\s?s\s?i\s?o\s?n[^\n]{0,10}c\s?o\s?v\s?e\s?r", re.I),
         "debt_equity": re.compile(r"d\s?e\s?b\s?\w\s?-?\s?(?:t\s?o\s+)?e\s?q\s?u\s?i\s?t", re.I)}     # a scan's "Debi-Equity" too
AT_DATE = ("gnpa", "nnpa", "car", "pcr", "debt_equity")   # ratios at the end of a period; the liquidity coverage ratio is an average


def read_52_4(pages: Sequence[Any], filed: Optional[date] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """The Regulation 52(4) table read by its own shape (lender_ratios.read, task #923): both bases, each named. Pure: tested."""
    return LR.read(pages, filed, LABELS, AT_DATE, UNIT, skip=_skip, loose=LOOSE)


def figure_in_label(quote: str) -> bool:
    """Whether a row's figures are both inside a bracket of words and after it ("Capital Adequacy ratio (as per RBI 19.21% 19.16%
    guidelines) 19.75% 19.21% 19.75%", Cholamandalam's filing of 30 Apr 2026): the PDF put some of the row's figures inside its label, so
    which figure is which column is a guess. A row whose figures are all inside a wrapped formula, or an item number or a footnote mark
    ("1 Debt-equity ratio (times) I 2.12 ..."), is no such row. The same test as the 52(4) reader's (lender_ratios._IN_LABEL). Pure: tested."""
    return bool(LR._IN_LABEL.search(quote) and re.search(r"\d\.\d", LR._IN_LABEL.sub(" ", quote)))


def read(pages: Sequence[Any], filed: Optional[date] = None,
         table_checks: Optional[Dict[str, int]] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """The ratios of one NBFC or HFC results filing: (values, checks). The debt-equity ratio in times, the rest in %. The Regulation 52(4)
    table's own reading first (read_52_4); the shared reader only for a measure and date it leaves. `table_checks`, when given, receives
    the 52(4) table's own checks apart from the shared reader's. Pure: tested."""
    first, checks52 = read_52_4(pages, filed)
    # a 52(4) table whose basis is not printed is read by neither reader: the shared one would give it a neighbouring page's basis
    unnamed = set(LR.unnamed_52_4(pages))
    if unnamed:
        checks52["52(4) table: basis not printed, its page not read"] = len(unnamed)
    vals, checks = read_table(["" if n in unnamed else p for n, p in enumerate(pages, 1)], filed, LABELS, pairs=(("nnpa", "gnpa"),), skip=_skip)
    kept = []
    for v in vals:                     # a row with figures inside its label: which figure is which column is a guess, so none is read
        if figure_in_label(v.get("quote") or ""):
            checks[f"{v['kpi']}: figures inside its label"] = checks.get(f"{v['kpi']}: figures inside its label", 0) + 1
        else:
            kept.append(v)
    vals = kept
    for v in vals:
        v["unit"] = UNIT.get(v["kpi"], "%")
    have = {(v["kpi"], v["period_end"]) for v in first}     # the shared reader's value for a date the table gave in either basis: left out
    out = first + [v for v in vals if (v["kpi"], v["period_end"]) not in have]
    if table_checks is not None:
        table_checks.update(checks52)
    for k, c in checks52.items():
        checks[k] = checks.get(k, 0) + c
    return sorted(out, key=lambda r: (r["kpi"], r["period_end"])), checks
