"""Contradictions an answer's own words make with its own figures, caught by code in the answer check (B3, grader owner; the owner's check of
22 Dec 2026). Used by the answer check's fixed checks for every set (ask/bankcheck.py fixed() for the bank, Iris and members' sets; ask/check.py
fixed_score() for the fixed questions), with or without a grader model. Describes what the text says; changes no answer.

  unchanged_mismatch(text)  "unchanged" (flat, the same as, steady, held at ...) said of two different figures of the same kind in the same
                            clause: "The FY27 interim of ₹12 is unchanged from FY26's ₹11". A rounding is not a change (within 1%, or 0.1 points
                            for percentages); a clause break ("while", "but", "whereas", a semicolon, a new sentence) separates two subjects.
Pure: tested in tests/test_consistency_unchanged.py."""
from __future__ import annotations

import re
from typing import List, Tuple

UNCHANGED = re.compile(r"\b(?:unchanged|flat|the same as|same as|steady|held (?:at|steady)|no change|kept at|maintained at|identical to|"
                       r"stayed at|remained at|stable at)\b", re.I)
CLAUSE = re.compile(r";\s+|(?<=[.!?])\s+|\s+(?:while|but|whereas|although|though|versus|vs\.?|compared with|even as)\s+", re.I)
MAX_CLAUSE = 300    # a longer run without a break is a table or a page, not one statement
_RS = re.compile(r"(?:₹|Rs\.?\s?|INR\s?)\s?(\d[\d,]*(?:\.\d+)?)\s*(lakh crore|lakh|crore|cr\b|bn|billion|mn|million)?", re.I)
_PCT = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s?%")
_SCALE = {"lakh crore": 1e5, "lakh": 0.01, "crore": 1.0, "cr": 1.0, "bn": 100.0, "billion": 100.0, "mn": 0.1, "million": 0.1}


def _figures(clause: str) -> List[Tuple[str, float, str]]:
    """(kind, value in a common unit, as written) of the rupee amounts and percentages in a clause."""
    out: List[Tuple[str, float, str]] = []
    for m in _RS.finditer(clause):
        unit = (m.group(2) or "").lower()
        out.append(("rs:" + ("amount" if unit else "plain"), float(m.group(1).replace(",", "")) * _SCALE.get(unit, 1.0), m.group(0).strip()))
    for m in _PCT.finditer(clause):
        out.append(("pct", float(m.group(1).replace(",", "")), m.group(0).strip()))
    return out


def _differ(kind: str, a: float, b: float) -> bool:
    if kind == "pct":
        return abs(a - b) > 0.1 + 1e-9
    return abs(a - b) > 0.01 * max(abs(a), abs(b)) + 1e-9


def unchanged_mismatch(text: str) -> List[str]:
    """Each clause that says "unchanged" of two different figures of the same kind, as "₹12 and ₹11". Pure: tested."""
    found: List[str] = []
    for line in (text or "").splitlines():
        for clause in CLAUSE.split(line):
            if not clause or len(clause) > MAX_CLAUSE or not UNCHANGED.search(clause):
                continue
            figs = _figures(clause)
            for i, (k, v, w) in enumerate(figs):
                pair = next(((w2, v2) for k2, v2, w2 in figs[i + 1:] if k2 == k and _differ(k, v, v2)), None)
                if pair:
                    found.append(f"{w} and {pair[0]}")
                    break
    return found
