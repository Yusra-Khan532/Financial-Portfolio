"""Task #887 (the coordinator, 27 Dec 2026): a figure of another period is never kept or shown in a quarter's cell. A withdrawal uncovered it
(Tech Mahindra's "LTM DEAL WINS, $ MILLION … 4,270" shown as Q2 FY27's deal wins), so the rule sits both where a reader keeps a value and at
the one door every shown value goes through (service._figure_withdrawn).

The period words: LTM, TTM, last twelve (12) months, trailing or rolling twelve months / four quarters, YTD / year to date, 9M / nine months,
H1 / H2 / half year / six months. They count in the figure's own label (its line up to the first figure) or in its table's head or title above.
Exceptions, by the registry's own definitions: attrition and book_to_bill are defined over the last twelve months (their basis says so to the
member). "Annualised" and "not annualised" only say how a quarter's figure is written (nim, credit_cost, roa, roe, ronw) and are not period
words; a half-year, nine-month, YTD or trailing figure of those five is still another period. Pure functions; linear patterns."""
from __future__ import annotations

import re
from typing import Optional

TWELVE_MONTHS = {"attrition", "book_to_bill"}            # defined over the last twelve months (registry definitions)
_N = r"(?:twelve|12|four|4)[\s-]*(?:months?|quarters?|m|q)\b"
PERIOD = re.compile(r"\bLTM\b|\bTTM\b|\blast\s+(?:twelve|12)[\s-]*months?\b|\btrailing\s+" + _N + r"|\brolling\s+" + _N +
                    r"|\bYTD\b|\byear[\s-]+to[\s-]+date\b|\b9M\b|\bnine[\s-]+months?\b|\bH[12](?:\s?FY\s?\d{2,4})?\b|\bhalf[\s-]+year(?:ly)?\b|"
                    r"\bsix[\s-]+months?\b", re.I)
TWELVE = re.compile(r"\bLTM\b|\bTTM\b|\blast\s+(?:twelve|12)[\s-]*months?\b|\btrailing\s+" + _N + r"|\brolling\s+" + _N, re.I)
# a basis note that names the half year only to say how the columns are written ("not annualised for quarters/half year"): not a period word
_BASIS_NOTE = re.compile(r"\(?\s*(?:not\s+)?annuali[sz]ed\s+(?:for\s+)?(?:the\s+)?quarters?\s*(?:/|,|and|or)\s*half[\s-]+years?\s*\)?", re.I)


def label_of(line: str) -> str:
    """The figure's own label: its line up to the first figure. Pure."""
    m = re.search(r"\(?-?\d", line or "")
    return (line or "")[:m.start()] if m else (line or "")


def other_period(text: str, kpi: str) -> Optional[str]:
    """The period word that makes `text` (a label, or a table's head or title) another period than one quarter, for this KPI; None when it is
    a quarter's (or the KPI is defined over that period). Pure: tested."""
    plain = _BASIS_NOTE.sub(" ", text or "")
    m = PERIOD.search(plain)
    if not m:
        return None
    if kpi in TWELVE_MONTHS and TWELVE.fullmatch(m.group(0)) and not re.search(r"\b(?:YTD|9M|H[12]|half|nine|six)\b", plain, re.I):
        return None
    return m.group(0)
