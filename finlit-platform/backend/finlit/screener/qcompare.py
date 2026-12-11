"""Phase 2 pack 04 (switch p2_compare): the Query builder's 11 new fields, their typed names and their kinds.

The new names live in their own table (ALIAS_X, PREFIXES_X): the parser reads it only for a caller the switch is shown to, so with the switch off
every query reads exactly as today. A new name may never take over a name the builder already knows (checked when this module loads).

Kinds: Sales FY... and Net profit FY... are amounts in ₹ crore (the same kind as Market cap), the two averages are prices in ₹ (the same kind as Share
price). Piotroski F, Beneish M and Altman Z are each a kind of their own, so each is compared only with a value or with itself.
"""

from __future__ import annotations

from typing import Dict, List, Set

from .catalog import BY_KEY, P2_CHECK_KEYS, P2_COMPARE_KEYS  # gitleaks:allow
from .qaliases import ALIAS, norm

NEW_KEYS = P2_COMPARE_KEYS + P2_CHECK_KEYS   # the order "Browse all ratios" lists them in  # gitleaks:allow
YEARLY_KEYS = ("sales_fy", "sales_fy1", "sales_fy2", "profit_fy", "profit_fy1", "profit_fy2")  # gitleaks:allow

NAMES: Dict[str, List[str]] = {
    "sales_fy": ["sales fy", "sales_fy", "revenue fy"],
    "sales_fy1": ["sales fy-1", "sales fy1", "sales_fy1", "revenue fy-1"],
    "sales_fy2": ["sales fy-2", "sales fy2", "sales_fy2", "revenue fy-2"],
    "profit_fy": ["net profit fy", "profit fy", "profit_fy"],
    "profit_fy1": ["net profit fy-1", "profit fy-1", "profit fy1", "profit_fy1"],
    "profit_fy2": ["net profit fy-2", "profit fy-2", "profit fy2", "profit_fy2"],
    "avg50": ["50-day average", "50 day average", "ema50", "average 50", "avg50"],
    "avg200": ["200-day average", "200 day average", "ema200", "average 200", "avg200"],
    "piotroski_f": ["piotroski f", "piotroski", "f-score", "f score", "piotroski_f"],
    "beneish_m": ["beneish m", "beneish", "m-score", "m score", "beneish_m"],
    "altman_z": ["altman z", "altman", "z-score", "z score", "altman_z"],
}

# the kind of each score (ql.metric_dim): its own, so no other figure can be compared with it
DIMS: Dict[str, str] = {"piotroski_f": "f9", "beneish_m": "bm", "altman_z": "az"}
DIM_NAMES: Dict[str, str] = {"f9": "a score out of 9", "bm": "the Beneish M index", "az": "the Altman Z index"}


def _build() -> Dict[str, str]:
    extra: Dict[str, str] = {}
    for key in NEW_KEYS:
        for name in [BY_KEY[key].label, key.replace("_", " ")] + NAMES[key]:
            n = norm(name)
            if n in ALIAS:
                raise RuntimeError(f"new name {name!r} -> {key} would take over {ALIAS[n]}")
            if extra.get(n, key) != key:
                raise RuntimeError(f"new name {name!r} -> {key} clashes with {extra[n]}")
            extra[n] = key
    return extra


EXTRA: Dict[str, str] = _build()
ALIAS_X: Dict[str, str] = {**ALIAS, **EXTRA}
PREFIXES_X: Set[str] = {n[:i] for n in ALIAS_X for i in range(1, len(n) + 1)}


def display_names(key: str, limit: int = 8) -> List[str]:
    """The label first, then the typed names from the pack's table (each spelling once, ignoring case)."""
    out, seen = [BY_KEY[key].label], {BY_KEY[key].label.lower()}
    for a in NAMES[key]:
        if a.lower() not in seen:
            seen.add(a.lower())
            out.append(a)
    return out[:limit]
