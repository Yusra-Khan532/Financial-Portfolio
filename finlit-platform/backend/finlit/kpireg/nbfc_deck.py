"""Task #887 (the coordinator, 23 Dec 2026; the run 6 gap S10): a lender's loans by stage and its expected credit loss, read by rules (no
model) from its investor presentation.

Under Ind AS a lender sorts its loans into Stage 1 (performing), Stage 2 (a significant rise in credit risk) and Stage 3 (credit-impaired)
and holds an expected credit loss (ECL) against them. The results filing (nbfc_results.py) gives gross and net Stage 3 and the coverage; the
Stage 1 and Stage 2 shares and the total ECL are printed in the quarterly presentation, each lender on its own layout. This module gives
A14's presentation reader (deck_results.read_deck, unchanged) the labels:

- Stage 1, Stage 2 and gross Stage 3 as a % of gross loans (or of AUM, as the lender prints it), net Stage 3 likewise; a line in rupees
  (the amounts by stage) is another number, skipped, as is a provision or coverage line naming a stage;
- the total ECL as a % of loans or AUM;
- the Stage 3 provision coverage ratio, never the coverage of Stage 1 or Stage 2.
A results filing's Stage 3 figures come before the presentation's (service.pick). Pure functions: no database, no network.
"""
from __future__ import annotations

from dataclasses import replace
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .bank_deck import _AHEAD, _Q, LEAD
from .deck_results import Spec, _p, labels, read_deck

READER = "nbfc-deck-2"   # 2 (26 Dec): the lender's own line only (LEAD), a vague sentence or a bps change never kept; nbfc-deck-1 held a withdrawn figure
_MONEY = r"₹|\brs\.?\b|\binr\b|\bcrores?\b|\bcr\b|\bmn\b|\bmillions?\b|\bbn\b|\blakhs?\b"
_OF = r"(?:\s+as\s+%\s+of\s+(?:gross\s+)?(?:aum|loans?|advances|book|receivables))?"
_ASSETS = r"(?:\s+(?:assets?|loans?|exposures?))?"
_NOT_A_SHARE = _MONEY + r"|\becl\b|provision|coverage|" + _AHEAD
SPECS: Tuple[Spec, ...] = (
    Spec("stage1_pct", _p(r"(?:gross\s+)?stage\s*(?:1|i)\b" + _ASSETS + _OF + _Q), "%", 50.0, 100.0, skip=_p(_NOT_A_SHARE)),
    Spec("stage2_pct", _p(r"(?:gross\s+)?stage\s*(?:2|ii)\b" + _ASSETS + _OF + _Q), "%", 0.0, 30.0, skip=_p(_NOT_A_SHARE)),
    Spec("gnpa", _p(r"(?:(?:gross\s+)?stage\s*(?:3|iii)\b" + _ASSETS + r"|\bgs\s*3\b|gross\s+npas?)" + _OF + _Q), "%", 0.0, 30.0,
         skip=_p(r"\bnet\b|" + _NOT_A_SHARE)),
    Spec("nnpa", _p(r"(?:net\s+stage\s*(?:3|iii)\b" + _ASSETS + r"|\bns\s*3\b|net\s+npas?)" + _OF + _Q), "%", 0.0, 20.0,
         skip=_p(_NOT_A_SHARE)),
    Spec("pcr", _p(r"(?:stage\s*(?:3|iii)\s+)?provision(?:ing)?\s+coverage(?:\s+ratio)?" + _Q + r"|\bpcr\b" + _Q), "%", 10.0, 100.0,
         skip=_p(r"stage\s*(?:1|2|i|ii)\b|\bexcl|excluding|without|w/o|" + _AHEAD)),
    Spec("ecl_pct", _p(r"(?:total\s+)?\becl\b(?:\s+provisions?)?\s*(?:/|as\s+%\s+of|%\s+of|to)\s*(?:gross\s+)?(?:aum|loans?|advances|book|"
                       r"receivables)" + _Q + r"|\becl\s*%" + _Q), "%", 0.0, 15.0, skip=_p(_MONEY + r"|" + _AHEAD)),
)
SPECS = tuple(replace(x, lead=LEAD) for x in SPECS)      # the lender's own line only ("Retail GNPA" is a segment's), as for banks
LABELS = labels(SPECS)


def read(pages: Sequence[Any], filed: Optional[date] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """A lender's presentation: (values, checks), in deck_results.read_deck's shape. Pure: tested."""
    return read_deck(pages, filed, SPECS)
