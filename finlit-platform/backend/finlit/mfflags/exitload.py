"""Task #655: the exit load the red flag C6 reads. The text goes to the shared reader (mfscore.exitload) after two kinds of wording that are not an exit load
are taken out of it; the Mutual Fund Score's own reading is not changed.

  * a free allowance: "if the withdrawal amount is not more than 12% of the original cost of investment: Nil", "10% (limit)", "10% load free units"
  * an old entry or sales load still in AMFI's text: "2.25% on on-going sales", "Entry load: 2.5% for applications below Rs. 5 crores"
"""

from __future__ import annotations

import re
from typing import Optional, Tuple

from ..mfscore import exitload as shared

_P = r"\d+(?:\.\d+)?\s*%\s*"
_ALLOWANCE = re.compile(_P + r"(?:\(\s*(?:the\s+)?limit\s*\)|load[\s-]*free|of\s+(?:the\s+)?(?:original|initial|units?\b|investment|withdrawal|allotted|purchased?))", re.I)
_CLAUSE = re.compile(r";|\n|(?<!\d)\.|\.(?!\d)")
_BUYING = re.compile(r"entry\s*load|sales?\b|purchase|switch(?:ed|es)?[\s/-]*in\b|applications?\b|investments?\s+of\b|\bSIP\b", re.I)
_LEAVING = re.compile(r"redeem|redemption|switch(?:ed)?[\s/-]*out|exit|withdraw|holding|within|before|after|\d\s*(?:days?|months?|years?)\b", re.I)


def clean(text: str) -> str:
    t = _ALLOWANCE.sub("the allowance of ", text)
    keep = [c for c in _CLAUSE.split(t) if c and not ("%" in c and _BUYING.search(c) and not _LEAVING.search(c))]
    return "; ".join(c.strip() for c in keep if c.strip())


def figures(text: Optional[str]) -> Tuple[Optional[float], Optional[int]]:
    """(highest exit load %, longest holding period in days); (None, None) when the text states none above 0 that can be read."""
    if not text or not text.strip():
        return None, None
    p = shared.parse(clean(text))
    return (p.load, p.days) if p.load else (None, None)
