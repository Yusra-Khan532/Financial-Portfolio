"""Task #887 (the coordinator, 23 Dec 2026; the run 6 gap S3): a life insurer's new business figures, read by rules (no model) from its
investor presentation.

IRDAI's results format (insurance_results.py) gives the solvency ratio, persistency and the expense ratio. A life insurer prints its new
business in the presentation instead: the annualised premium equivalent (APE: regular premium plus a tenth of single premium), the value of
new business (VNB: the present value of the profit expected on the quarter's new policies, on the insurer's own embedded-value assumptions)
and the VNB margin (VNB as a % of APE). This module gives A14's presentation reader (deck_results.read_deck, unchanged) the labels; a growth,
share, guidance or sensitivity line is another number, skipped. Pure functions: no database, no network.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .bank_deck import _AHEAD
from .deck_results import Spec, _p, labels, read_deck

READER = "life-deck-1"
_OTHER = r"grow|grew|\by-?o-?y\b|increase|\bshare\b|sensitiv|" + _AHEAD
SPECS: Tuple[Spec, ...] = (
    Spec("vnb_margin", _p(r"vnb\s+margins?|new\s+business\s+margins?|\bnbm\b|margin\s+on\s+new\s+business"), "%", 5.0, 50.0, skip=_p(_OTHER)),
    Spec("vnb", _p(r"value\s+of\s+new\s+business(?:\s*\(vnb\))?|\bvnb\b(?!\s+margin)"), "cr", 10.0, 50000.0, skip=_p(r"margin|" + _OTHER)),
    Spec("ape", _p(r"annuali[sz]ed\s+premium\s+equivalent(?:\s*\(ape\))?|\bape\b"), "cr", 50.0, 100000.0, skip=_p(r"margin|" + _OTHER)),
)
LABELS = labels(SPECS)


def read(pages: Sequence[Any], filed: Optional[date] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """A life insurer's presentation: (values, checks), in deck_results.read_deck's shape. Pure: tested."""
    return read_deck(pages, filed, SPECS)
