"""Task #887 (the coordinator, 23 Dec 2026; #873 M6-05): the bank KPIs a bank prints only in its investor presentation, read by rules (no model).

SEBI's analytical ratios in the results filing (bank_results.py) hold capital adequacy, CET1, gross and net NPA and return on assets. The CASA
ratio, the net interest margin, the provision coverage ratio, the credit cost and the return on equity are printed in the quarterly investor
presentation instead, each bank on its own layout. This module gives A14's presentation reader (deck_results.read_deck: a row under a head of
periods, or one figure for the quarter the document reports on; the unit checked, the range checked, two different figures for one quarter
drop both) the bank labels. It changes nothing in that reader.

The labels keep to the registry's definitions: the CASA ratio at the end of the quarter (an average CASA ratio, the CASA deposits in rupees
and a growth figure are other numbers, skipped); the margin, the credit cost and the return on equity as printed (a guidance or target line
is skipped); the provision coverage ratio as the bank labels it, with technical write-offs when it prints both (the line "excluding" them is
skipped, so the two never clash). Pure functions: no database, no network.
"""
from __future__ import annotations

from dataclasses import replace
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .deck_results import Spec, _p, labels, read_deck

READER = "bank-deck-4"   # 4 (26 Dec): also gross and net NPA, CRAR, CET1 and RoA, kept only as a fallback to the results filing (#887)
#        bank-deck-3   # 3 (26 Dec): RoE read from "RoE" / "RoAE" only; "roae?" had matched "ROA" and missed "ROE" (found live)
#        bank-deck-2   # 2 (23 Dec): A14's head reader reads a head that starts with a unit ("(%) Q2FY26 Q1FY27 Q2FY27") and keeps
#                         "(% of total deposits)" with its label, so the decks read by bank-deck-1 are read again
_AHEAD = r"guidance|outlook|target|expect|aspir|going\s+forward"
# a qualifier in brackets right after the label ("(%)", "(annualised, %)", "(% of total deposits)", "(incl. TWO)") is part of the label, so the
# row check sees the figures only (read_deck's period pattern would otherwise take the "(%" and leave the words)
_Q = r"(?:\s*\([^()\d]{0,40}\))?"
# the only words allowed before a bank label (the coordinator, 26 Dec 2026): a bullet or a number, then the whole bank's own words. Any other word
# makes it another measure ("Retail GNPA", "Industry GNPA", "Provision on Gross NPA", "AMC subsidiary RoA", "Yield on car"), and "Domestic" is
# its own measure (SBI prints domestic and whole-bank NIM): never kept as the bank's.
LEAD = _p(r"(?:[-–—•·▪►❖*>]|\(?(?:\d{1,2}|[a-h]|[ivx]{1,4})[.):])?\s*"
          r"(?:(?:the\s+)?(?:our|bank(?:'s|’s)?|overall|total|reported|global|whole[\s-]+bank|consolidated|standalone)\b[\s:,–-]*){0,3}")
SPECS: Tuple[Spec, ...] = (
    Spec("casa", _p(r"\bcasa\s*(?:ratio|share|mix|%)?" + _Q), "%", 5.0, 75.0,
         skip=_p(r"average|\bavg\b|grow|grew|\by-?o-?y\b|increase|addition|\bcasa\s+deposits?\b|\bcasa\s+(?:balance|book)|" + _AHEAD)),
    Spec("nim", _p(r"(?:net\s+interest\s+margins?|\bnims?\b)" + _Q), "%", 0.5, 9.0, skip=_p(_AHEAD)),
    Spec("pcr", _p(r"(?:provision(?:ing)?\s+coverage(?:\s+ratio)?|\bpcr\b)" + _Q), "%", 20.0, 100.0,
         skip=_p(r"\bexcl|excluding|without|w/o|" + _AHEAD)),
    Spec("credit_cost", _p(r"credit\s+costs?(?:\s+ratio)?" + _Q), "%", -2.0, 10.0, skip=_p(_AHEAD)),
    # the ratios SEBI's format puts in the results filing (bank_results.py); read here only as a fallback: service.pick keeps the results
    # filing's figure for a quarter whenever it has one. Each pair kept apart: gross / net NPA, CRAR / CET1 / tier 1, RoA / RoE.
    Spec("gnpa", _p(r"(?:\bg\s*-?\s*npa\b|gross\s+(?:npas?|non[\s-]+performing\s+(?:assets|advances|loans))\b)" + _Q), "%", 0.0, 30.0,
         skip=_p(r"slippage|addition|recover|upgrad|reduction|\bcrore\b|\bamount\b|" + _AHEAD)),
    Spec("nnpa", _p(r"(?:\bn\s*-?\s*npa\b|net\s+(?:npas?|non[\s-]+performing\s+(?:assets|advances|loans))\b)" + _Q), "%", 0.0, 20.0,
         skip=_p(r"\bcrore\b|\bamount\b|" + _AHEAD)),
    Spec("car", _p(r"(?:\bcrar\b|(?-i:\bCAR\b)|capital\s+(?:to\s+risk[\s-]+(?:weighted\s+)?assets\s+ratio|adequacy(?:\s+ratio)?))" + _Q), "%",
         5.0, 40.0, skip=_p(r"\bcet\s*-?\s*1\b|common\s+equity|\btier\b|minimum|requirement|" + _AHEAD)),
    Spec("cet1", _p(r"(?:\bcet\s*-?\s*1\b|common\s+equity\s+tier\s*-?\s*(?:1|i)\b)" + _Q), "%", 4.0, 35.0,
         skip=_p(r"minimum|requirement|" + _AHEAD)),
    Spec("roa", _p(r"(?:return\s+on\s+(?:average\s+)?(?:total\s+)?assets|\broaa?\b)" + _Q), "%", -5.0, 5.0, skip=_p(_AHEAD)),
    Spec("roe", _p(r"(?:return\s+on\s+(?:average\s+)?equity|\bro(?:a)?e\b)" + _Q), "%", -40.0, 45.0, skip=_p(r"tangible|\brotce\b|" + _AHEAD)),
)
# a part of the bank, wherever it is named on the line ("CASA Domestic", "NIM - Overseas"): never the whole bank's figure (the results-filing
# audit, 27 Dec 2026: UCO Bank's "CASA Domestic – 8.9%", a growth rate)
_PART = r"\bdomestic\b|\boverseas\b|\bforeign\s+offices?\b|\binternational\s+(?:operations|business|book)\b"
SPECS = tuple(replace(x, lead=LEAD, skip=_p((x.skip.pattern + "|" if x.skip else "") + _PART)) for x in SPECS)      # every bank label: the whole bank's own line only
LABELS = labels(SPECS)


def read(pages: Sequence[Any], filed: Optional[date] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """A bank's presentation: (values, checks), in deck_results.read_deck's shape. Pure: tested."""
    return read_deck(pages, filed, SPECS)
