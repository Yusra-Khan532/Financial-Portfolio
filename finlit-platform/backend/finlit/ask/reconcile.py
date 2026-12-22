"""Figures an answer adds up that do not match another total it states in the same unit, with no word on why (B3, grader owner; the owner's
check of 22 Dec 2026: an UltraTech answer gave 210.1 + 46.1 mtpa and did not reconcile them with management's 240 mt). Used by the answer
check's fixed checks for every set (ask/bankcheck.py fixed(), ask/check.py fixed_score()), with or without a grader model. Describes what the
text says; changes no answer.

  unreconciled(text)  each explicit sum "A + B" of amounts in one unit (million tonnes, rupees in crore, units) whose total differs by more than 2%
                      from another figure of that unit the answer states, when the answer gives no reason (reconcile, differ, gap, include,
                      exclude, of which, because ...). Percentages are never added. Pure: tested in tests/test_consistency_reconcile.py."""
from __future__ import annotations

import re
from typing import List, Optional, Tuple

_UNIT = (r"(?:mtpa|mt\b|million tonnes|mn tonnes|tonnes|crore|cr\b|lakh crore|units|vehicles|mw|gw)")
_NUM = r"(?:₹\s?|Rs\.?\s?)?(\d[\d,]*(?:\.\d+)?)\s*(" + _UNIT + r")?"
SUM = re.compile(_NUM + r"\s*\+\s*" + _NUM + r"(?:\s*=\s*" + _NUM + r")?", re.I)
FIG = re.compile(r"(?:₹\s?|Rs\.?\s?)?(\d[\d,]*(?:\.\d+)?)\s*(" + _UNIT + r")", re.I)
WHY = re.compile(r"\b(?:reconcil\w*|differ\w*|difference|gap|mismatch|does not add|do not add|doesn't add|don't add|includ\w*|exclud\w*|"
                 r"of which|not counted|left out|because|explain\w*|accounts? for)\b", re.I)
_FAMILY = {"mtpa": "t", "mt": "t", "million tonnes": "t", "mn tonnes": "t", "tonnes": "t", "crore": "cr", "cr": "cr", "lakh crore": "lcr",
           "units": "u", "vehicles": "u", "mw": "mw", "gw": "gw"}


def _family(unit: Optional[str]) -> Optional[str]:
    return _FAMILY.get((unit or "").lower().strip()) if unit else None


def _num(s: str) -> float:
    return float(s.replace(",", ""))


def unreconciled(text: str) -> List[str]:
    """Each sum whose total does not match another stated total of its unit, as "210.1 + 46.1 = 256.2 mtpa do not match 240 mt". Pure: tested."""
    t = text or ""
    if not t.strip() or WHY.search(t):
        return []
    out: List[str] = []
    for m in SUM.finditer(t):
        a, ua, b, ub, c, uc = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5), m.group(6)
        fam = _family(ub) or _family(ua) or _family(uc)
        if fam is None or (ua and _family(ua) != fam) or (ub and _family(ub) != fam):
            continue
        total = _num(a) + _num(b)
        unit = ub or ua or uc
        others: List[Tuple[float, str]] = []
        for f in FIG.finditer(t):
            if m.start() <= f.start() < m.end() or _family(f.group(2)) != fam:
                continue
            others.append((_num(f.group(1)), f.group(0).strip()))
        bad = next((w for v, w in others if abs(v - total) > 0.02 * max(v, total)), None)
        if bad:
            out.append(f"{a} + {b} = {round(total, 2):g} {unit} do not match {bad}")
    return out
