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
POINT_IN_TIME = {"order_book", "gnpa", "nnpa", "car", "cet1", "pcr", "casa", "capacity", "fleet", "rooms", "stores", "screens", "towers",
                 "vessels", "headcount", "debt_equity", "solvency", "stage1_pct", "stage2_pct", "ecl_pct", "subscribers", "anda_pending"}
_N = r"(?:twelve|12|four|4)[\s-]*(?:months?|quarters?|m|q)\b"
PERIOD = re.compile(r"\bLTM\b|\bTTM\b|\blast\s+(?:twelve|12)[\s-]*months?\b|\btrailing\s+" + _N + r"|\brolling\s+" + _N +
                    r"|\bYTD(?:\s?['’\-]?\s?FY\s?'?\d{2,4})?\b|\byear[\s-]+to[\s-]+date\b|\b9M(?:\s?['’\-]?\s?FY\s?'?\d{2,4})?\b|"
                    r"\b(?:6|12)M\s?['’\-]?\s?FY\s?'?\d{2,4}\b|\bnine[\s-]+months?\b|\bH[12](?:\s?FY\s?\d{2,4})?\b|\b[12]H(?:\s?FY\s?\d{2,4})?\b|\bhalf[\s-]+year(?:ly)?\b|"
                    r"\b(?:six|6)[\s-]*months?\b", re.I)
TWELVE = re.compile(r"\bLTM\b|\bTTM\b|\blast\s+(?:twelve|12)[\s-]*months?\b|\btrailing\s+" + _N + r"|\brolling\s+" + _N, re.I)
# a full year named in a quarter's cell ("Revenue for the full year FY26", "FY26 order inflow"): another period too, except a figure held at a
# date (an order book "as on 30 Sep 2026", a ratio at the end of a period); "Q2 FY27" names a quarter, not a year
FULL_YEAR = re.compile(r"\bfull[\s-]+year\b|\bfor\s+the\s+year\b|\bannual\b|(?<!Q[1-4] )(?<!Q[1-4])(?<!H[12] )(?<!H[12])\bFY\s?'?\d{2}(?:\d{2})?\b", re.I)
# a running total ("Cumulative order inflow"): another period for a flow measure; a figure held at a date, or a KPI the registry defines as
# cumulative or in the period (ANDAs filed), is exempt
CUMULATIVE = re.compile(r"\bcumulative(?:ly)?\b", re.I)
CUMULATIVE_OK = {"anda_filed"}
# a span of months ("April-September", "Apr-Sep 2026", "April to December"): longer than three months is not a quarter
_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
# whole month words only, never a word that begins with a month's letters ("Margin", "Market", "Decline", "Separate", "Maybe")
_MONTH = (r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|"
          r"dec(?:ember)?)\b\.?")
SPAN = re.compile(r"\b" + _MONTH + r"(?:\s*'?\d{2,4})?\s*(?:-|–|—|\bto\b|\btill\b|\buntil\b)\s*" + _MONTH, re.I)
# a quarter's name is one token ("Q2 FY27", "2Q FY27", "Q2'FY27", "Q2-FY27", "Q2/FY27", "2QFY27", "Q2'27"): masked before a bare FY is looked for
QUARTER_NAME = re.compile(r"\b(?:Q[1-4]|[1-4]Q)\s?['’\-/]?\s?(?:FY\s?'?\d{2,4}|'\d{2})\b|\b3M\s?['’\-]?\s?FY\s?'?\d{2,4}\b|"
                          r"\b(?:first|second|third|fourth|1st|2nd|3rd|4th)\s+quarter\s+(?:of\s+)?(?:the\s+)?FY\s?'?\d{2,4}\b|"
                          r"\bquarter\s+(?:ended|of)\s+(?:the\s+)?FY\s?'?\d{2,4}\b", re.I)
# a span of quarters ("Q1 to Q3 FY27", "Q1-Q3FY27", "1Q-3Q"): more than one quarter is another period
QSPAN = re.compile(r"\b(?:Q([1-4])|([1-4])Q)\s*(?:-|–|—|\bto\b|\btill\b|\buntil\b)\s*(?:Q([1-4])|([1-4])Q)", re.I)
# a year named only to compare with ("vs FY26 average", "over FY26", "against FY26", "compared with FY26"): not the figure's own period
COMPARED = re.compile(r"\b(?:vs\.?|versus|over|against|compared\s+(?:with|to))\s+(?:the\s+)?(?:FY\s?'?\d{2,4}|full[\s-]+year|previous\s+year|"
                      r"last\s+year)\b", re.I)
_AS_ON = re.compile(r"\bas\s+(?:on|at|of)\b", re.I)
# a basis note that names the half year only to say how the columns are written ("not annualised for quarters/half year"): not a period word
_BASIS_NOTE = re.compile(r"\(?\s*(?:not\s+)?annuali[sz]ed\s+(?:for\s+)?(?:the\s+)?quarters?\s*(?:/|,|and|or)\s*half[\s-]+years?\s*\)?", re.I)
# names with a digit in them that are not the figure: periods, dates, "2W", "CET 1", "Stage 3", "Tier 1", "Basel III", "12-month"
_NAMES = re.compile(r"\b(?:Q[1-4]|H[12])\s?(?:FY\s?'?\d{2,4}(?:\s?[-–]\s?\d{2,4})?|'\d{2})\b|\b[1-4]Q\s?'?\d{2}\b|\b[1-4]Q\s?FY\s?\d{2,4}\b|\bFY\s?'?\d{2,4}(?:\s?[-–]\s?\d{2,4})?\b|\b9M\b|\b(?:3|6|9|12)M\s?['’\-]?\s?FY\s?'?\d{2,4}\b|\bYTD\s?['’\-]?\s?FY\s?'?\d{2,4}\b|\bH[12]\b|\bQ[1-4]\b|"
                    r"\b\d{1,2}[\s-]*(?:months?|quarters?|years?|yrs?)\b|\b[234]W\b|(?-i:\b[1-9](?!(?:M|B|K|L|T|MN|BN|CR|MT|KL|GW|MW)\b)[A-Z]{1,3}\b)|\b[12]H\b|\bCET\s?-?\s?1\b|\bTier\s?-?\s?(?:1|2|I{1,2})\b|"
                    r"\bStage\s?-?\s?(?:1|2|3|I{1,3})\b|\b\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?,?\s+\d{2,4}\b|"
                    r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[\s'-]+\d{2,4}\b|\b\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\b|\b20\d{2}\b", re.I)


def label_of(line: str) -> str:
    """The figure's own label: its line up to the first FIGURE, reading past names with a digit in them ("Last 12 months", "9M FY27",
    "H1 FY27", "2W", "CET 1", "Stage 3", a date). Pure: tested."""
    text = line or ""
    masked = _NAMES.sub(lambda m: "x" * len(m.group(0)), text)
    m = re.search(r"\(?-?\d", masked)
    return text[:m.start()] if m else text


def other_period(text: str, kpi: str) -> Optional[str]:
    """The period word that makes `text` (a label, or a table's head or title) another period than one quarter, for this KPI; None when it is
    a quarter's (or the KPI is defined over that period). Pure: tested."""
    plain = _BASIS_NOTE.sub(" ", text or "")
    m = PERIOD.search(plain)
    if not m:
        for qs in QSPAN.finditer(plain):
            a, b = int(qs.group(1) or qs.group(2)), int(qs.group(3) or qs.group(4))
            if a != b:
                return qs.group(0)
        for sp in SPAN.finditer(plain):
            a, b = _MONTHS.index(sp.group(1).lower()[:3]), _MONTHS.index(sp.group(2).lower()[:3])
            if (b - a) % 12 + 1 > 3:
                return sp.group(0)
        c = CUMULATIVE.search(plain)
        if c and kpi not in POINT_IN_TIME and kpi not in CUMULATIVE_OK:
            return c.group(0)
        y = FULL_YEAR.search(COMPARED.sub(" ", QUARTER_NAME.sub(" ", plain)))
        if y and kpi not in POINT_IN_TIME and not _AS_ON.search(plain):
            return y.group(0)
        return None
    if kpi in TWELVE_MONTHS and TWELVE.fullmatch(m.group(0)) and not re.search(r"\b(?:YTD|9M|H[12]|half|nine|six)\b", plain, re.I):
        return None
    return m.group(0)
