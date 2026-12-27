"""The Regulation 52(4) ratios of the ten largest lenders not read yet, and Bajaj Finance beside them as the known answer, read from FinLit's
stored filings: a dry run (task #923). Read-only on the database: SELECT only on document_pages, in a read-only session with a 60 s
statement timeout. It reads one filing's pages at a time (memory stays under 100 MB; peak printed) and stops by itself after 5 minutes.
While a long job runs it waits, checking once a minute for up to 30 minutes, and then says plainly that nothing was read.

The reader is carried inline below (the four reader files exactly as they are on the branch claude/923-lender-ratios; a test there keeps
them equal), so this needs nothing new on the server.

On the screen: at most 120 lines of at most 160 characters. For each company, one line per filing (each 52(4) table page with its rows,
its column dates and the basis it prints, or "none"), then one line per ratio with its five quarters side by side and their basis; a blank
quarter shows why: ? not found, - not printed, H held back by a rule, E could not be read; * marks a quarter two filings print differently
(the newest shown). Then the counts and a last line "END, n filings". Every value, with its quote, page and link, also goes to
/tmp/lender524.jsonl in the jobs container (the one file this writes), and "--show SYMBOL" prints one company from it, with quotes.

Run (one line, on the server):
cd /opt/finlit/src && git fetch -q origin claude/923-lender-ratios && git show COMMIT:finlit-platform/backend/scripts/lender_52_4_dryrun.py | bash finlit-platform/deploy/aws/deploy.sh compose exec -T jobs python -
(COMMIT: the commit the coordinator checked), and for one company's quotes, the same line ending "python - --show TATACAP"."""
import asyncio
import datetime
import json
import os
import resource
import sys
import time
import types

TEN = ['SHRIRAMFIN', 'CHOLAFIN', 'TATACAP', 'IRFC', 'MUTHOOTFIN', 'RECLTD', 'LTF', 'BAJAJHFL', 'SBICARD', 'POONAWALLA']   # by market value
LENDERS = ['BAJFINANCE'] + TEN                                                       # Bajaj Finance first: its answer is known
NO_NAMED = ['PFC', 'PEL', '512065', 'SVATANTRA', 'AAVAS', 'PAISALO']                 # no results filing named in the registry: counts only
SINCE = datetime.date(2025, 10, 1)                                                   # five quarters: Q2 FY26 (from year-ago columns) to Q2 FY27
QS = [("Q2 FY26", datetime.date(2025, 9, 30)), ("Q3 FY26", datetime.date(2025, 12, 31)), ("Q4 FY26", datetime.date(2026, 3, 31)),
      ("Q1 FY27", datetime.date(2026, 6, 30)), ("Q2 FY27", datetime.date(2026, 9, 30))]
KPIS = [("gnpa", "gross S3"), ("nnpa", "net S3"), ("car", "CRAR"), ("pcr", "PCR"), ("debt_equity", "debt/eq"), ("lcr", "LCR")]
JSONL = "/tmp/lender524.jsonl"
LIMIT_S, LIMIT_MB, WAIT_MIN, MAX_LINES, WIDTH = 300, 100, 30, 120, 160

SOURCES = {}
SOURCES['periods'] = r'''"""Task #887 (the coordinator, 27 Dec 2026): a figure of another period is never kept or shown in a quarter's cell. A withdrawal uncovered it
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
'''
SOURCES['bank_results'] = r'''"""Task #887 (UPGRADE-PLAN.md L1a, Banks pilot): the analytical ratios of a bank's quarterly results filing, read by rules (no model).

SEBI's format for a bank's quarterly results makes every listed bank print, under "Analytical Ratios", for each column of its results table:
the capital adequacy ratio (Basel III), the CET1 ratio, the % of gross NPAs to gross advances, the % of net NPAs to net advances and the return
on assets. The table's columns follow one shape: the quarter, the previous quarter and the same quarter a year ago, then (from the second quarter)
the half year or nine months of this year and last year, then the last full year. So one filing gives three quarters of each ratio.

How a value is kept (each step tested, tests/test_kpi_registry_887.py):
- the column dates are read from the table's head (on the page, or on the page before when the table runs over) and must make that shape, else
  the page is not read (counted, never guessed);
- a ratio line is found by its label; its figures are counted, and the line is used only when it holds exactly one figure per column ("-",
  "NIL" and "N.A." count as a column with no figure); the first three columns are the three quarters;
- the figure must fall in the ratio's plausible range (a capital adequacy of 1,250 is an amount, not a ratio) and the pairs must agree (net NPA
  not above gross NPA, CET1 not above total capital adequacy), else the value is dropped and counted;
- each value keeps the line it was copied from (its quote), its page, its column's date and its basis (standalone or consolidated; for the return
  on assets, annualised or not when the line says so). A standalone value is preferred to a consolidated one.
Pure functions: no database, no network.
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

READER = "bank-results-4"   # 4 (27 Dec): columns of one date must agree; a garbled figure, a sentence or a date never read (the audits)
#        bank-results-3: 3 (22 Dec, from the live samples): dates split over two lines, "Common Equity Tier (CET) 1", a scanned "GET 1"
                            # 2 (21 Dec): heads on earlier pages, month and quarter heads, wrapped rows, side-by-side blocks, footnote numbers

_MON = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
_NUM_DATE = re.compile(r"\b(\d{1,2})\s*[./-]\s*(\d{1,2})\s*[./-]\s*(20\d{2}|\d{2})\b")
_NAME_DATE = re.compile(r"\b(?:(\d{1,2})(?:st|nd|rd|th)?\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?,?\s+(20\d{2})|"
                        r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(20\d{2}))\b", re.I)

# (kpi, label pattern, low, high): the label as banks print it in the analytical ratios, and the range a ratio in % can take
LABELS: Tuple[Tuple[str, "re.Pattern[str]", float, float], ...] = (
    ("cet1", re.compile(r"(?:\bcet\s*-?\s*[1i]\b|\bget\s*-?\s*1\b|common\s+equity\s+tier\s*(?:\(\s*cet\s*\)\s*)?-?\s*(?:1|i)\b)[^0-9%]{0,40}?(?:ratio)?(?:\s*\(%\))?", re.I), 3.0, 60.0),   # "GET 1": a scanned CET1
    ("car", re.compile(r"capital\s+adequacy\s+ratio(?:\s*\(?\s*crar\s*\)?)?(?:\s*[-–(]*\s*basel\s*-?\s*iii\s*\)?)?(?:\s*\(%\))?", re.I), 5.0, 150.0),   # a payments bank's is near 80-100%
    ("gnpa", re.compile(r"(?:%|percentage)\s*of\s*gross\s*non[-\s]?performing\s*(?:customer\s*)?(?:assets|advances)\s*(?:to\s*gross\s*(?:customer\s*)?(?:assets|advances))?|"
                        r"(?:%|percentage)\s*of\s*gross\s*n\.?p\.?a\.?s?\.?\s*(?:to\s*gross\s*advances)?|gross\s*n\.?p\.?a\.?s?\s*\(\s*%\s*\)|"
                        r"gross\s*npa\s*ratio", re.I), 0.0, 40.0),
    ("nnpa", re.compile(r"(?:%|percentage)\s*of\s*net\s*non[-\s]?performing\s*(?:customer\s*)?(?:assets|advances)\s*(?:to\s*net\s*(?:customer\s*)?(?:assets|advances))?|"
                        r"(?:%|percentage)\s*of\s*net\s*n\.?p\.?a\.?s?\.?\s*(?:to\s*net\s*advances)?|net\s*n\.?p\.?a\.?s?\s*\(\s*%\s*\)|"
                        r"net\s*npa\s*ratio", re.I), 0.0, 25.0),
    ("roa", re.compile(r"return\s+on\s+(?:average\s+)?assets?(?:\s*\(\s*(?:%|annuali[sz]ed|not\s+annuali[sz]ed|non[-\s]annuali[sz]ed)[^)]*\))*"
                       r"(?:\s*%)?", re.I), -10.0, 10.0),
)
_TIER = re.compile(r"additional\s+tier|tier\s*(?:-?\s*)?(?:ii|2)\b", re.I)     # AT1 and tier 2 lines are not CET1
_TOKEN = re.compile(r"\(\s*-?\d[\d,]*(?:\.\d+)?\s*(?:%\s*)?\)\s*%?|-?\d[\d,]*(?:\.\d+)?\s*%?|\bN\.?\s?A\.?(?=\s|$)|\bNIL\b|\bNil\b|(?<![\w.])[-–—](?![\w.])",
                    re.I)
_ROMAN = re.compile(r"^\s*(?:\(?[ivxlc]+\)|\(?[a-h]\)|\d{1,2}[.)])\s*", re.I)


def _year(y: str) -> int:
    n = int(y)
    return n + 2000 if n < 100 else n


def _valid(d: int, m: int, y: int) -> Optional[date]:
    try:
        return date(y, m, d)
    except ValueError:
        return None


def dates_in(text: str) -> List[Tuple[int, date]]:
    """Every date written in the text, with its position: 30.09.2026, 30/09/26, 30-09-2026, 30 September 2026, September 30, 2026. Pure."""
    out: List[Tuple[int, date]] = []
    for m in _NUM_DATE.finditer(text or ""):
        d = _valid(int(m.group(1)), int(m.group(2)), _year(m.group(3)))
        if d:
            out.append((m.start(), d))
    for m in _NAME_DATE.finditer(text or ""):
        if m.group(1):
            d = _valid(int(m.group(1)), _MON[m.group(2)[:3].lower()], int(m.group(3)))
        else:
            d = _valid(int(m.group(5)), _MON[m.group(4)[:3].lower()], int(m.group(6)))
        if d:
            out.append((m.start(), d))
    return sorted(out)


_MONTH_YEAR = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*(?:['’`-]\s*)?(20\d{2}|\d{2})\b", re.I)
_QLABEL = re.compile(r"\b(?:q([1-4])|([1-4])q|(h[12])|(9m))\s*(?:-\s*)?fy\s*'?(\d{2,4})\b|\bfy\s*'?(\d{2,4})(?:\s*[-/–]\s*(\d{2,4}))?\b", re.I)


def header_dates(text: str) -> List[Tuple[int, date]]:
    """The column dates of a table head, in order: full dates (dates_in), and the shorter heads banks print: a month and year ("Sep'26",
    "Sep-26", "September 2026": that month's last day), and quarter labels ("Q2FY27", "2QFY27", "H1FY27", "9MFY27", "FY26": the period's last
    day). A month-year that is part of a full date is not counted twice. Pure: tested."""
    found = dates_in(text)
    taken = [(i, i + 12) for i, _ in found]
    for m in _MONTH_YEAR.finditer(text or ""):
        if any(a <= m.start() < b for a, b in taken):
            continue
        y = _year(m.group(2))
        if 2000 <= y <= 2100:
            found.append((m.start(), _end_of(_MON[m.group(1)[:3].lower()], y)))
    for m in _QLABEL.finditer(text or ""):
        if m.group(6):
            last = m.group(7) or m.group(6)                     # "FY 2026-27" ends in 2027
            fy = _year(last[-2:]) if len(last) in (2, 4) else None
            if fy:
                found.append((m.start(), date(fy, 3, 31)))
            continue
        fy = _year(m.group(5)[-2:])
        q = m.group(1) or m.group(2)
        if q:
            qe = {1: (6, fy - 1), 2: (9, fy - 1), 3: (12, fy - 1), 4: (3, fy)}[int(q)]
            found.append((m.start(), _end_of(qe[0], qe[1])))
        elif m.group(3):
            found.append((m.start(), _end_of(9, fy - 1) if m.group(3).lower() == "h1" else _end_of(3, fy)))
        elif m.group(4):
            found.append((m.start(), _end_of(12, fy - 1)))
    return sorted(found)


_DAY_MONTH = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?(?:,?\s+(20\d{2}))?\b|"
                        r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(20\d{2}))?\b", re.I)
_LONE_YEAR = re.compile(r"(?<![\d./-])(20\d{2})(?![\d./-])")


def split_dates(text: str) -> List[date]:
    """A head whose PDF split each date in two: the day and month of every column on one line ("30 September 30 June 2026 30 September ..."),
    and the years of those printed without one on the lines after ("2026 2025 2026 2025"). The date line is the head's line with the most
    day-month dates (at least three; a title's single date is not it). The years fill the dates without a year, in order, only when the lines
    after hold exactly as many lone years as there are dates without one. [] otherwise. Pure: tested."""
    text = text or ""
    best: List["re.Match[str]"] = []
    best_end = 0
    pos = 0
    for line in text.splitlines(keepends=True):             # the date line: the line holding the most day-month dates (at least three)
        ms = list(_DAY_MONTH.finditer(line))
        if len(ms) >= 3 and len(ms) > len(best):
            best, best_end, base = ms, pos + len(line), pos
        pos += len(line)
    if not best:
        return []
    found: List[Tuple[int, int, int, Optional[int]]] = []
    for m in best:
        if m.group(1):
            d, mon, y = int(m.group(1)), _MON[m.group(2)[:3].lower()], m.group(3)
        else:
            d, mon, y = int(m.group(5)), _MON[m.group(4)[:3].lower()], m.group(6)
        found.append((m.end(), d, mon, int(y) if y else None))
    missing = [i for i, (_, _, _, y) in enumerate(found) if y is None]
    if not found or not missing:
        return []
    years = [int(m.group(1)) for m in _LONE_YEAR.finditer(text[best_end:best_end + 400])]   # the next lines of the head
    if len(years) != len(missing):
        return []
    out: List[date] = []
    it = iter(years)
    for _, d, mon, y in found:
        dd = _valid(d, mon, y if y is not None else next(it))
        if dd is None:
            return []
        out.append(dd)
    return out


_WORD_BRACKET = re.compile(r"\([^()]{0,80}?[A-Za-z][^()]{0,80}?\)")
_WORD_DASH = re.compile(r"(?<!\S)[-–—](?=\s+[A-Za-z])")
_LEAD_DASH = re.compile(r"^\s*[-–—]\s+(?=\(?-?\d)")


def _wordless(text: str) -> str:
    """A row's text after its label with what is not a figure taken out: words in brackets with any number in them ("(Refer Note 7)",
    "(Basel III)") and a dash that joins words ("Ratio - Basel II"), so neither is counted as a column. A bracketed figure ("(0.24)") and a
    dash on its own between figures (a column with no figure) stay. Pure: tested."""
    return _WORD_DASH.sub(" ", _WORD_BRACKET.sub(" ", text or ""))


def head_columns(head: str) -> Optional[List[date]]:
    """The table's columns from its head: its dates as header_dates reads them, else from a head whose dates are split over two lines. Pure."""
    return columns([d for _, d in header_dates(head)]) or columns(split_dates(head))


def _quarter_end(d: date) -> bool:
    return (d.month, d.day) in ((3, 31), (6, 30), (9, 30), (12, 31))


def _end_of(month: int, year: int) -> date:
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    return nxt - timedelta(days=1)


def prev_quarter_end(d: date) -> date:
    """The quarter end three months before a quarter end (30.09.2026 -> 30.06.2026; 31.03.2026 -> 31.12.2025). Pure."""
    month = d.month - 3
    year = d.year
    if month <= 0:
        month += 12
        year -= 1
    return _end_of(month, year)


def columns(found: Sequence[date]) -> Optional[List[date]]:
    """The results table's columns from the dates of its head, in order, when they make SEBI's shape: the quarter, the previous quarter, the same
    quarter a year ago; then, when present, this and last year's half year or nine months (the same two dates) and the last full year's 31 March.
    None when the first dates do not make that shape. Pure."""
    for i in range(len(found) - 2):
        d0, d1, d2 = found[i], found[i + 1], found[i + 2]
        if not (_quarter_end(d0) and d1 == prev_quarter_end(d0) and d2 == date(d0.year - 1, d0.month, d0.day)):
            continue
        cols = [d0, d1, d2]
        rest = list(found[i + 3:])
        if len(rest) >= 2 and rest[0] == d0 and rest[1] == d2:
            cols += rest[:2]
            rest = rest[2:]
        if d0.month != 3 and rest:
            fy = date(d0.year if d0.month > 3 else d0.year - 1, 3, 31)
            if rest[0] == fy:
                cols.append(fy)
        return cols
    return None


def tokens_pct(text: str) -> List[Tuple[Optional[float], bool]]:
    """The figures of a line after its label, one per column, each with whether it was printed with "%": a number (bracketed means negative), or
    (None, False) for "-", "NIL", "N.A.". Pure."""
    out: List[Tuple[Optional[float], bool]] = []
    for m in _TOKEN.finditer(text or ""):
        raw = m.group(0).strip()
        pct = "%" in raw                                     # "1.24%", "(0.24%)" and "(0.24)%" alike
        t = raw.replace("%", "").strip()
        if re.fullmatch(r"[-–—]|n\.?\s?a\.?|nil", t, re.I):
            out.append((None, False))
            continue
        neg = t.startswith("(")                             # brackets mean negative, for every figure, ratios included
        t = t.strip("() ").replace(",", "").strip()
        try:
            v = float(t)
        except ValueError:
            continue
        out.append((-abs(v) if neg else v, pct))
    return out


def tokens(text: str) -> List[Optional[float]]:
    """The figures of a ratio line after its label, one per column: a number (bracketed means negative), or None for "-", "NIL", "N.A.". Pure."""
    return [v for v, _ in tokens_pct(text)]


_FIGURE_TOKEN = re.compile(r"\(?-?\d[\d,]*(?:\.\d+)?%?\)?%?|%|N\.?A\.?|NIL|Nil|[-–—]")


def figures_only(line: str) -> bool:
    """Whether a line holds figures only ("19.20%", "(0.12)", "1,234.5", "-", "NIL", "N.A.", a lone "%"): split on whitespace first, then each
    piece is matched whole, so the check is linear in the line's length (no pattern can backtrack over the spaces between pieces). Pure: tested."""
    parts = (line or "").split()
    return bool(parts) and all(_FIGURE_TOKEN.fullmatch(p) for p in parts)


def _lines(page: str, labels: Sequence[Tuple[str, "re.Pattern[str]", float, float]] = LABELS) -> List[str]:
    """The page's lines. A label line with no figure is joined to the next line (a label wrapped by the PDF), and then to the lines after it
    that hold figures only (a row whose cells the PDF put on lines of their own), at most four; the caller still requires exactly one figure
    per column, so nothing is guessed."""
    raw = [re.sub(r"[ \t]+", " ", ln).strip() for ln in (page or "").splitlines()]
    raw = [ln for ln in raw if ln]
    out: List[str] = []
    i = 0
    while i < len(raw):
        ln = raw[i]
        if any(p.search(ln) for _, p, _, _ in labels) and not re.search(r"\d[\d,]*\.\d", ln):
            if i + 1 < len(raw) and not figures_only(raw[i + 1]) and not any(p.search(raw[i + 1]) for _, p, _, _ in labels):
                ln = f"{ln} {raw[i + 1]}"
                i += 1
            k = 0
            while k < 4 and i + 1 < len(raw) and figures_only(raw[i + 1]):
                ln = f"{ln} {raw[i + 1]}"
                i += 1
                k += 1
        out.append(ln)
        i += 1
    return out


# a date in a line ("30th September 2026", "September 30, 2026", "30.09.2026"): its day and year are never a column's figure (the results-filing
# audit of 27 Dec 2026: "as of 30th September 2026, was at 20.62%" was read as 30 and 20.62 for two quarters)
_DATE_IN_LINE = re.compile(r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?,?\s+\d{4}\b|"
                           r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4}\b|"
                           r"\b\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\b", re.I)
# words a ratio row may carry after its label besides figures: units, a basis, a note reference, a regulator's name for the ratio
_ROW_WORDS = re.compile(r"\b(?:times|crores?|cr|lakhs?|rs|inr|basel|iii?|ii|annuali[sz]ed|not|non|na|n\.a|nil|refer|note|notes|bps|per|cent|"
                        r"percent|average|avg|standalone|consolidated|ratio|times|x)\b", re.I)


_ORDINAL = re.compile(r"\b\d{1,3}(?:st|nd|rd|th)\b", re.I)     # "13th month", "61st month": a count in words, never a column's figure


_SAID = re.compile(r"\b(?:was|were|is|are|stood|stands)(?:\s+at)?\s*[:,]?\s*$", re.I)


def _sentence(rest: str, ncols: Optional[int] = None) -> bool:
    """Whether the text after a label (its dates and ordinals already taken out) is a sentence, not a row of figures (the coordinator's rule,
    27 Dec 2026): a word of three letters or more, other than the words a row may carry, BETWEEN two figures ("month and month were 67.58% and
    48.33%"); or "was", "were", "is", "stood at" right before the first figure ("Ratio was 303.84%"); or words after the last figure when the
    figures are not exactly one per column. Words after the last figure of a full row ("65.1 66.2 excluding technical write-offs", "12.1%
    12.4% as per RBI norms") and words before the first figure (the label running on) leave it a row. Pure: tested."""
    text = rest or ""
    nums = list(re.finditer(r"\(?-?\d[\d,]*(?:\.\d+)?\)?%?", text))
    if not nums:
        return False
    if ncols and len(nums) > ncols:
        nums = nums[-ncols:]                 # a figure in the label ("Stage 3", "CET 1") before the row's own
    if _SAID.search(text[:nums[0].start()]):
        return True
    for a, b in zip(nums, nums[1:]):
        if re.search(r"[A-Za-z]{3,}", _ROW_WORDS.sub(" ", text[a.end():b.start()])):
            return True
    after = _ROW_WORDS.sub(" ", text[nums[-1].end():])
    return bool(re.search(r"[A-Za-z]{3,}", after)) and (ncols is None or len(nums) != ncols)


def fit(vals: List[Tuple[Optional[float], bool]], ncols: int, head: str) -> Tuple[Optional[List[Tuple[Optional[float], bool]]], str]:
    """A ratio line's figures fitted to the table's columns, or (None, why): exactly one per column; or the standalone half of a line holding
    standalone and consolidated side by side (twice the columns, and the head names both: the half the head names first); or the figures after
    a footnote number (one more than the columns, the first a whole number and every other figure with decimals). Nothing else. Pure: tested."""
    if len(vals) == ncols:
        return vals, ""
    low = (head or "").lower()
    if len(vals) == 2 * ncols and "standalone" in low and "consolidated" in low:
        return (vals[:ncols], "standalone") if low.find("standalone") < low.find("consolidated") else (vals[ncols:], "standalone")
    if len(vals) == ncols + 1 and vals[0][0] is not None and float(vals[0][0]).is_integer() and not vals[0][1] and 0 < vals[0][0] < 100:
        if all(v is None or not float(v).is_integer() for v, _ in vals[1:]):
            return vals[1:], ""
    return None, f"{len(vals)} figures for {ncols} columns"


def _basis(page: str) -> str:
    head = (page or "")[:600].lower()
    return "consolidated" if "consolidated" in head and "standalone" not in head else "standalone"


def _roa_basis(line: str) -> Optional[str]:
    low = line.lower()
    if re.search(r"not\s+annuali[sz]ed|non[-\s]annuali[sz]ed", low):
        return "not annualised"
    if re.search(r"annuali[sz]ed", low):
        return "annualised"
    return None


def _label_of(end: date) -> str:
    q = {6: 1, 9: 2, 12: 3, 3: 4}[end.month]
    fy = end.year + 1 if end.month >= 4 else end.year
    return f"Q{q} FY{fy % 100:02d}"


Label = Tuple[str, "re.Pattern[str]", float, float]


# a ratio at the end of a period (NPA, capital, coverage, solvency): two columns of one date must give one figure ("H1 FY27" is "Q2 FY27"'s
# quarter end); when they disagree the columns are not the head's, and nothing is read (the table-row audit, 27 Dec 2026: "3.1% 5.0% NA 3.1%
# 5.0% NA", whose second column was the year-earlier quarter's)
POINT_IN_TIME = {"gnpa", "nnpa", "car", "cet1", "pcr", "debt_equity", "solvency", "stage1_pct", "stage2_pct", "ecl_pct"}   # not LCR: an average
_HALF = re.compile(r"half[-\s]*year|six\s+months|\bh1\b|nine\s+months|\b9m\b", re.I)   # the head names a half-year (or nine-month) column
# a figure the scan glued to letters ("17.0SU/u", "17.4411/"): not a figure the filing printed
_GARBLED = re.compile(r"\d[A-Z]|\d\.\d{4,}|\d/(?!\d)(?!o)(?!a)")


def _columns_proven(cols: Sequence[Optional[date]], vals: Sequence[Tuple[Optional[float], bool]]) -> Optional[List[bool]]:
    """None when no two columns of one date disagree; else, per column, whether a column of the same date gives the same figure (only those
    are kept: "3.1% 5.0% NA 3.1% 5.0% NA" keeps 3.1 for the quarter its half-year column repeats). Pure: tested."""
    by: Dict[date, List[Optional[float]]] = {}
    for end, (v, _) in zip(cols, vals):
        if end is not None:
            by.setdefault(end, []).append(v)

    def agree(xs: List[Optional[float]]) -> bool:
        return all((x is None) == (xs[0] is None) and (x is None or abs(x - xs[0]) <= 1e-9) for x in xs)
    if all(agree(xs) for xs in by.values()):
        return None
    return [end is not None and len(by[end]) > 1 and agree(by[end]) and v is not None for end, (v, _) in zip(cols, vals)]


def _columns_disagree(cols: Sequence[Optional[date]], vals: Sequence[Tuple[Optional[float], bool]]) -> bool:
    """Whether two columns of the same date give different figures (a blank against a figure counts). Pure: tested."""
    return _columns_proven(cols, vals) is not None


def read_table(pages: Sequence[Any], filed: Optional[date], labels: Sequence[Label], pairs: Sequence[Tuple[str, str]] = (),
               skip: Optional[Callable[[str, str, Any], bool]] = None, convert: Optional[Callable[[str, float, bool], Optional[float]]] = None,
               mode_of: Optional[Callable[[str, Optional[str]], Optional[str]]] = None,
               basis_of: Optional[Callable[[str, str, Optional[str]], str]] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """The ratio lines of one results filing whose table has SEBI's column shape: (values, checks). Shared by every rule reader (banks, insurers,
    ...). `labels`: (kpi, label pattern, low, high). `pairs`: (smaller, larger) that must agree. `skip(kpi, line, match)`: a line the label
    matches but that is another figure. `convert(kpi, value, printed_with_percent)`: the value in the KPI's unit, or None to drop it. `mode_of`:
    the block a line opens ("premium basis"), carried to the next lines. `basis_of(kpi, line, mode)`: the basis words added to the value. Each
    step as in `read` below. Pure: tested."""
    checks: Dict[str, int] = {}

    def drop(why: str) -> None:
        checks[why] = checks.get(why, 0) + 1

    texts = [str(p or "") for p in pages]
    got: Dict[Tuple[str, date], Dict[str, Any]] = {}
    for n, page in enumerate(texts, 1):
        lines = _lines(page, labels)
        if not any(p.search(ln) for ln in lines for _, p, _, _ in labels):
            continue
        first = min((page.find(m.group(0)) for _, p, _, _ in labels for m in [p.search(page)] if m), default=len(page))
        head = page[:first]
        cols = head_columns(head)
        back = n - 2
        while cols is None and back >= 0:          # a table running over pages: the nearest earlier page whose head makes the shape
            head = texts[back]
            cols = head_columns(head)
            back -= 1
        if cols is None:
            drop("no column dates")
            continue
        basis = _basis(page if n == 1 or "standalone" in page[:600].lower() or "consolidated" in page[:600].lower() else texts[n - 2])
        mode: Optional[str] = None
        for ln in lines:
            if mode_of:
                mode = mode_of(ln, mode)
            for kpi, pat, lo, hi in labels:
                m = pat.search(ln)
                if not m or (skip and skip(kpi, ln, (m, mode))):
                    continue
                from .periods import label_of, other_period
                if (why := other_period(label_of(ln), kpi)):
                    drop(f"{kpi}: another period ({why})")
                    break
                rest = _ORDINAL.sub(" ", _DATE_IN_LINE.sub(" ", _wordless(ln[m.end():])))
                if _sentence(rest, len(cols)):
                    drop(f"{kpi}: a sentence, not a row")
                    break
                if _GARBLED.search(rest):
                    drop(f"{kpi}: a garbled figure")
                    break
                figs = tokens_pct(rest)
                if len(figs) == len(cols) + 1 and figs[0] == (None, False) and _LEAD_DASH.match(rest):
                    figs = figs[1:]                     # "Return on Assets (average) - 0.85% ...": the dash after the label is no column
                vals, why = fit(figs, len(cols), head[:1500] + " " + page[:600])
                if vals is None:
                    drop(f"{kpi}: {why}")
                    break
                proven = _columns_proven(cols, vals) if kpi in POINT_IN_TIME and _HALF.search(head[:1500]) else None
                if proven is not None:
                    drop(f"{kpi}: columns of one date disagree")
                    vals = [(v, pct) if ok else (None, pct) for (v, pct), ok in zip(vals, proven)]
                for end, (v, pct) in zip(cols[:3], vals[:3]):
                    if v is None:
                        continue
                    if filed and end > filed:
                        drop(f"{kpi}: a period after the filing")
                        continue
                    if convert:
                        v = convert(kpi, v, pct)
                        if v is None:
                            drop(f"{kpi}: unit not clear")
                            continue
                    if not (lo <= v <= hi):
                        drop(f"{kpi}: outside the plausible range")
                        continue
                    extra = basis_of(kpi, ln, mode) if basis_of else ""
                    row = {"kpi": kpi, "period": _label_of(end), "period_end": end, "value": v, "unit": "%", "page": n,
                           "quote": _ROMAN.sub("", ln)[:300], "basis": f"{basis}; {extra}" if extra else basis}
                    cur = got.get((kpi, end))
                    if cur is None or (cur["basis"].startswith("consolidated") and basis == "standalone"):
                        got[(kpi, end)] = row
                break
    for small, big in pairs:
        for (k, end) in list(got):
            if k != small or (big, end) not in got:
                continue
            if got[(small, end)]["value"] > got[(big, end)]["value"] + 1e-9:
                del got[(small, end)]
                del got[(big, end)]
                drop(f"{small} above {big}")
    return sorted(got.values(), key=lambda r: (r["kpi"], r["period_end"])), checks


def _bank_skip(kpi: str, line: str, hit: Any) -> bool:
    m = hit[0]
    return (kpi == "cet1" and bool(_TIER.search(line[:m.end() + 5]))) or (kpi == "car" and bool(_TIER.search(line)))


def read(pages: Sequence[Any], filed: Optional[date] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """The analytical ratios of one bank results filing: (values, checks). Each value: kpi, period, period_end, value, unit "%", basis, page,
    quote. `checks` counts what was dropped and why. The pairs must agree: net NPA not above gross NPA, CET1 not above total capital adequacy.
    Pure: tested."""
    return read_table(pages, filed, LABELS, pairs=(("nnpa", "gnpa"), ("cet1", "car")), skip=_bank_skip,
                      basis_of=lambda kpi, ln, mode: (_roa_basis(ln) or "") if kpi == "roa" else "")
'''
SOURCES['lender_ratios'] = r'''"""Task #923 (the coordinator, 27 Dec 2026): the SEBI Regulation 52(4) disclosure read by its own shape, by rules (no model).

Every company with listed debt prints with its results a table of ratios "in compliance with Regulation 52(4)" (debt-equity, interest
cover, net worth ...), and a lender adds its sector's own (gross and net Stage 3, the capital ratio). Bajaj Finance's filing of 19 Oct 2026
prints it on its own page per basis ("... for Standalone financial results"): a head that repeats each date (the quarter and the half year
both end 30 September), and a ratio at a date printed ONCE per distinct date ("Gross NPA ... ratio 1.33% 1.59%"). The shared reader
(bank_results.read_table) borrowed the results statement's six-column head and refused every line; the registry then said "not printed".

The rules (the coordinator's rulings of 27 Dec):
- a page is this table's only when its first lines name the disclosure, its head repeats a date, and a ratio line prints one figure per
  distinct date; any other page is left to the shared reader;
- the basis is the table's own title ("for Standalone" / "for Consolidated"), never borrowed; both bases are kept, each named;
- the page's head names the filer or no company (a subsidiary's table inside the parent's filing is never the parent's);
- a ratio at a date: one figure per distinct date of an evenly repeating head, or one per column when the columns of one date agree;
  a flow ratio (an average, a margin) only when it fills every column;
- a figure a scan damaged ("214.0B%") is never repaired: the line is dropped;
- sanity, after the read: standalone and consolidated more than SPREAD points apart, net Stage 3 above gross, a capital ratio under
  CAR_FLOOR: held (left out, listed in the checks for the eye).
Pure functions: no database, no network. Built for any reader's labels, so the same table of a non-lender can be read later.
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import date
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

from . import bank_results as BR
from .bank_results import Label


def _spaced(word: str) -> str:
    """A word's pattern that a scan's spaces inside it do not break ("Regul ati on", "Standa lone"). Pure."""
    return r"\s?".join(re.escape(c) for c in word)


REG52 = re.compile(_spaced("regulation") + r"\s*52\s*\(\s*4\s*\)", re.I)
_STAND = re.compile(r"\bfor\s+(?:the\s+)?" + _spaced("standalone") + r"\b", re.I)
_CONS = re.compile(r"\bfor\s+(?:the\s+)?" + _spaced("consolidated") + r"\b", re.I)
_MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
_MONTH_SPACED = re.compile(r"\b(" + "|".join(_spaced(mo) for mo in _MONTHS) + r")\b", re.I)
_YEAR_SPACED = re.compile(r"\b2\s?0\s?(\d)\s?(\d)\b")


def unspace_dates(line: str) -> str:
    """A head line's dates with a scan's spaces taken out of the month and the year ("31 Ma rch 20 2 5" -> "31 March 2025") and its comma
    for a date's first dot ("31,03.2025"); no digit changed, nothing else touched. Pure."""
    line = re.sub(r"\b([0-3]\d),([01]\d)\.(20\d\d)\b", r"\1.\2.\3", line)          # a scan's comma for a date's first dot ("31,03.2025")
    line = _MONTH_SPACED.sub(lambda mo: re.sub(r"\s", "", mo.group(0)), line)
    return _YEAR_SPACED.sub(lambda mo: f"20{mo.group(1)}{mo.group(2)}", line)
_VERB = re.compile(r"\b(?:was|were|is|are|stood\s+at|at)\s*$", re.I)
_WORD = re.compile(r"[A-Za-z]{3,}")
_DECIMAL = re.compile(r"(?<![\w.,])\d{1,3}\.\d{1,2}%?(?![\w.,%])")
_COMPANY = re.compile(r"\b([A-Z][A-Za-z&.'-]*(?:\s+[A-Z&][A-Za-z&.'-]*){0,6})\s+(?:Limited|Ltd\.?)(?![A-Za-z])")
_NOT_FILER = re.compile(r"stock\s+exchange|\bBSE\b|\bNSE\b|depository|registrar|trustee|exchange\s+of\s+india", re.I)
SPREAD = 3.0        # points between standalone and consolidated gross Stage 3
CAR_FLOOR = 10.0    # % : a capital ratio below it is held for the eye
Skip = Callable[[str, str, Any], bool]


def companies(text: str) -> List[str]:
    """The company names ("... Limited", "... Ltd") written in a text, the exchanges and agents left out. Pure."""
    return [re.sub(r"\s+", " ", m.group(1)).strip().lower() for m in _COMPANY.finditer(text or "") if not _NOT_FILER.search(m.group(0))]


def filer(pages: Sequence[str]) -> Optional[str]:
    """The company the filing is of: the name most pages open with (their first 200 characters). None when no name leads alone. Pure."""
    c = Counter(n for p in pages for n in dict.fromkeys(companies(p[:200])))
    if not c:
        return None
    (top, k), *rest = c.most_common(2) + [("", 0)]
    return top if k > rest[0][1] else None


def _head_dates(head: str) -> List[date]:
    """The columns' dates: the head's line with the most dates (two at least; a title's own date is on another line). Pure."""
    best: List[date] = []
    for ln in head.splitlines():
        ds = [d for _, d in BR.dates_in(unspace_dates(ln))]
        if len(ds) >= 2 and len(ds) > len(best):
            best = ds
    return best


def _hit(line: str, labels: Sequence[Label], at_date: Iterable[str], skip: Optional[Skip]) -> Optional[Tuple[str, Any, float, float]]:
    for kpi, pat, lo, hi in labels:
        m = pat.search(line)
        if m and not (skip and skip(kpi, line, (m, None))):
            return kpi, m, lo, hi
    return None


def _figures(line: str, m: Any) -> Tuple[str, List[Tuple[Optional[float], bool]]]:
    """The text after the label and its figures. The PDF can set a row's figures inside its printed formula ("Debt-Equity ratio {Debt
    securities+Borrowings (other than debt 3.34 3.18 securities)+ ...}/ Total Equity"): taken then only when the line holds no other digit
    than those plain decimals. Pure."""
    rest = BR._wordless(line[m.end():])
    figs = BR.tokens_pct(rest)
    if not figs:
        raw = line[m.end():]
        dec = _DECIMAL.findall(raw)
        if dec and not re.search(r"\d", _DECIMAL.sub(" ", raw)):
            rest = " ".join(dec)
            figs = BR.tokens_pct(rest)
    return rest, figs


# a bracket holding both words and a figure with decimals: the PDF put some of the row's figures inside its label
_IN_LABEL = re.compile(r"\([^()]*(?:[A-Za-z]{2,}[^()]*\d\.\d|\d\.\d[^()]*[A-Za-z]{2,})[^()]*\)")
_PROOF = re.compile(r"(?:net\s*)?profit\s*after\s*tax|net\s*worth|total\s*income", re.I)
_NUM = re.compile(r"\d[\d,.]*\d|\d")


def _key(token: str) -> str:
    """A figure's digits alone, so that a scan's "12.447.17" and the statement's "12,447.17" are one figure. Pure."""
    return re.sub(r"\D", "", token)


def _fig(token: str) -> str:
    """A figure to compare by: its digits alone (as _key) and the count of digits after its last mark, so that "12.447.17" and "12,447.17"
    are one figure while "1,244.717", the same digits ten times smaller, is another (the coordinator, 27 Dec 2026). Pure."""
    tail = re.search(r"[.,](\d+)\D*$", token)
    return f"{_key(token)}/{len(tail.group(1)) if tail else 0}"


def head_holds(head: str, cols: Sequence[date]) -> bool:
    """Proof (i) for a jumbled head: every day, month and year of the borrowed columns is in it exactly as many times as the columns hold it
    ("ended30 ended ended30 30 September September 2026 30 September 2025 September 2025 2026" holds 30 Sep 2026 twice and 30 Sep 2025
    twice). Pure."""
    text = unspace_dates(head)
    want_day, want_mon, want_year = Counter(d.day for d in cols), Counter(d.month for d in cols), Counter(d.year for d in cols)
    if any(len(re.findall(rf"(?<!\d){y}(?!\d)", text)) != c for y, c in want_year.items()):
        return False
    if any(len(re.findall(rf"(?<![\d.]){dd}(?![\d.])", re.sub(r"(?<!\d)20\d\d(?!\d)", " ", text))) != c for dd, c in want_day.items()):
        return False
    return all(len(re.findall(_MONTHS[mo - 1][:3] + r"[a-z]*", text, re.I)) == c for mo, c in want_mon.items())


def proven_order(lines: Sequence[str], cols: Sequence[date], texts: Sequence[str], n: int) -> Optional[str]:
    """Proof (ii): a line of the jumbled table (net profit after tax, net worth or total income) with one figure per column gives, column by
    column, the figures of the filing's own consolidated statement on a page whose head was read, at the same dates as the borrowed
    columns, each figure found once, compared digit for digit with its decimals in the same place (_fig), and at least three of the line's
    figures different from each other (a line of one repeated figure proves no order). The proving line, else None. Pure."""
    for ln in lines:
        pm = _PROOF.search(ln)
        if not pm:
            continue
        figs = [t for t in _NUM.findall(re.sub(r"\([^)]*\)", " ", ln[pm.end():])) if len(_key(t)) >= 4]
        if len(figs) != len(cols):
            continue
        keys = [_fig(t) for t in figs]
        if len(set(keys)) < 3:
            continue
        for k, page in enumerate(texts, 1):
            if k == n or REG52.search(page[:700]) or not _CONS.search(page[:700]) and "consolidated" not in page[:400].lower():
                continue
            head = "\n".join(page.splitlines()[:15])
            sdates = _head_dates(head)
            if len(sdates) < len(cols):
                continue
            for sl in page.splitlines():
                toks = [_fig(t) for t in _NUM.findall(sl)][-len(sdates):]
                if len(toks) == len(sdates) and all(toks.count(x) == 1 for x in keys):
                    return ln if [sdates[toks.index(x)] for x in keys] == list(cols) else None
    return None


def read(pages: Sequence[Any], filed: Optional[date], labels: Sequence[Label], at_date: Sequence[str], unit: Dict[str, str],
         skip: Optional[Skip] = None, loose: Optional[Dict[str, "re.Pattern[str]"]] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """The 52(4) table's values: (values, checks). `labels` as the shared reader's; `at_date`: the kpis that are ratios at a date (the rest
    of the labels are flow ratios, read only when they fill every column); `unit`: a kpi's unit when not "%"; `loose`: a kpi's words in any
    spelling a scan leaves ("Capital to risk-we ighted asset s ratio"): a table whose line has them but not the label says the line was
    not read, never that the ratio is not in it. Pure: tested."""
    checks: Dict[str, int] = {}

    def drop(why: str) -> None:
        checks[why] = checks.get(why, 0) + 1

    texts = [str(p or "") for p in pages]
    who = filer(texts)
    got: Dict[Tuple[str, date, str], Dict[str, Any]] = {}
    seen: set = set()
    clash: set = set()
    tables = 0
    mentioned: set = set()
    std_cols: List[date] = []                 # the standalone table's columns, which a consolidated table with a jumbled head may borrow
    for page in texts:
        if REG52.search(page[:700]) and _STAND.search(page[:960]):
            lines = BR._lines(page, labels)
            first = next((i for i, ln in enumerate(lines) if _hit(ln, labels, at_date, skip)), None)
            std_cols = _head_dates("\n".join(lines[:first])) if first is not None else []
            if std_cols:
                break
    for n, page in enumerate(texts, 1):
        top = page[:700]
        m = REG52.search(top)
        if not m:
            continue
        lines = BR._lines(page, labels)
        first = next((i for i, ln in enumerate(lines) if _hit(ln, labels, at_date, skip)), None)
        if first is None:
            continue
        cols = _head_dates("\n".join(lines[:first]))
        dates = list(dict.fromkeys(cols))
        head = "\n".join(lines[:first])
        if not cols and std_cols and _CONS.search(top[m.start():m.start() + 260]) and not column_blocks(page):
            # the coordinator, 27 Dec 2026: a consolidated table whose head a scan jumbled takes the standalone table's columns only when
            # (i) its head holds the same dates as often and (ii) a line of it matches the filing's own consolidated statement column by column
            if not head_holds(head, std_cols):
                drop("52(4) table: a jumbled head that does not hold the standalone table's dates")
                continue
            proof = proven_order(lines, std_cols, texts, n)
            if not proof:
                drop("52(4) table: a jumbled head whose column order no line proves")
                continue
            cols = list(std_cols)
            dates = list(dict.fromkeys(cols))
            drop("52(4) table: head taken from the standalone table, its order proven by its own statement")
        if not cols:
            blocks = column_blocks(page)
            took = (_read_blocks(n, page, top, m, who, blocks, filed, labels, at_date, unit, skip, got, seen, drop) if blocks else
                    _read_grid(n, page, top, m, who, filed, labels, at_date, unit, skip, got, seen, drop))
            tables += took
            if took:
                mentioned |= {k for k, pat in (loose or {}).items() if pat.search(page)}
            continue

        def short(ln: str) -> bool:
            h = _hit(ln, labels, at_date, skip)
            return bool(h and h[0] in at_date and len(_figures(ln, h[1])[1]) == len(dates))
        if len(dates) == len(cols) or not any(short(ln) for ln in lines[first:]):
            continue          # no date repeats, or every ratio line has a figure per column: the shared reader's shape (read_table)
        title = top[m.start():m.start() + 260]
        st, co = bool(_STAND.search(title)), bool(_CONS.search(title))
        if st == co:
            drop("52(4) table: basis not printed")
            continue
        named = set(companies(top[:m.start() + 260]))
        if named and (who is None or named != {who}):
            drop("52(4) table: another company's")
            continue
        if any(not BR._quarter_end(d) for d in cols):
            drop("52(4) table: a column not at a quarter's end")
            continue
        if filed and any(d > filed for d in cols):
            drop("52(4) table: a date after the filing")
            continue
        basis = "standalone" if st else "consolidated"
        tables += 1
        mentioned |= {k for k, pat in (loose or {}).items() if pat.search(page)}
        even = len({cols.count(d) for d in dates}) == 1
        for ln in lines[first:]:
            h = _hit(ln, labels, at_date, skip)
            if not h:
                continue
            kpi, hit, lo, hi = h
            seen.add(kpi)
            raw_rest = ln[hit.end():]
            if _IN_LABEL.search(raw_rest) and re.search(r"\d\.\d", _IN_LABEL.sub(" ", raw_rest)):
                # figures both inside a bracket of words and after it ("(as per RBI 19.21% 19.16% guidelines) 19.75% ..."): which figure is
                # which column is a guess. A row whose figures are all inside a wrapped formula (Bajaj's debt-equity) is read as before.
                drop(f"{kpi}: figures inside its label")
                continue
            if BR._GARBLED.search(BR._wordless(raw_rest)):
                drop(f"{kpi}: a garbled figure")
                continue
            rest, figs = _figures(ln, hit)
            spans = [t.span() for t in BR._TOKEN.finditer(rest)]
            if spans and (_VERB.search(rest[:spans[0][0]]) or any(_WORD.search(rest[a[1]:b[0]]) for a, b in zip(spans, spans[1:]))):
                drop(f"{kpi}: a sentence, not a row")
                continue
            if kpi not in at_date:
                drop(f"{kpi}: a flow ratio, not read from this table yet")      # an average or a margin: by column kind, a later step
                continue
            if len(figs) == len(cols):
                by: Dict[date, set] = {}
                for d, (v, _pct) in zip(cols, figs):
                    by.setdefault(d, set()).add(v)
                if any(len(vs) > 1 for vs in by.values()):
                    drop(f"{kpi}: columns of one date disagree")
                    continue
                pairs = [(d, next(iter(by[d]))) for d in dates]
            elif len(figs) == len(dates) and even:
                pairs = [(d, v) for d, (v, _pct) in zip(dates, figs)]
            else:
                drop(f"{kpi}: {len(figs)} figures for {len(cols)} columns of {len(dates)} dates")
                continue
            for end, v in pairs:
                if v is None:
                    continue
                if not (lo <= v <= hi):
                    drop(f"{kpi}: outside the plausible range")
                    continue
                key = (kpi, end, basis)
                if key in clash:
                    continue
                if key in got and got[key]["value"] != v:
                    del got[key]
                    clash.add(key)
                    drop(f"{kpi}: two lines of one table disagree")      # which line is the ratio is not clear: neither is read
                    continue
                got.setdefault(key, {"kpi": kpi, "period": BR._label_of(end), "period_end": end, "value": v, "unit": unit.get(kpi, "%"),
                                     "page": n, "quote": BR._ROMAN.sub("", ln)[:300], "basis": basis})
    for k in at_date:
        if tables and k not in seen:
            drop(f"52(4) table: {k} line not read" if k in mentioned else f"52(4) table: {k} not in it")
    return _sane(got, drop), checks


_SECTOR = re.compile(_spaced("sector") + r"\s*" + _spaced("specific"), re.I)
_BLOCK_HEAD = re.compile(r"^for\s+the\s+(quarter|half[\s-]*year|year|nine\s+months)(?:\s+ended)?\s*$", re.I)
# one cell of a column block, one line each: a figure, also one a scan damaged ("4.580.52", "21 .57%": counted as a cell, never read as a
# figure, since a value must give exactly one figure), or a cell of words ("Nil", "Not Applicable", a scan's "Not Aooticabte")
_VALUE = re.compile(r"^\(?-?\d[\d.,\s]*%?\s*\)?$|^(?:nil|n\.?a\.?|-|not\s+[a-z]{6,14})$", re.I)


def block_date(line: str) -> Optional[date]:
    """A column block's date line ("30 :June 2026", "30 June2026", "30June2025": a scan's colon and missing spaces mended, no digit changed),
    or None when the line is not one date alone. Pure."""
    t = re.sub(r"(\d)\s*:\s*(?=[A-Za-z])", r"\1 ", line.strip())
    t = re.sub(r"(?<=\d)(?=[A-Za-z])|(?<=[A-Za-z])(?=\d)", " ", t)
    ds = BR.dates_in(t)
    alone = re.fullmatch(r"\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]{3,9}\.?,?\s+\d{4}|\d{1,2}[./-]\d{1,2}[./-]\d{2,4}", t.strip())
    return ds[0][1] if len(ds) == 1 and alone else None


def column_blocks(page: str) -> List[Tuple[str, date, List[str]]]:
    """A table whose PDF text gives every label first and then each column on its own ("For the quarter ended / 30 June 2026 / 3.20 / Nil /
    ..."): [(kind, date, values)], each value one line, in the labels' order. Empty when the page is not of that shape. Pure."""
    raw = [re.sub(r"\s+", " ", ln).strip() for ln in (page or "").splitlines()]
    raw = [ln for ln in raw if ln]
    out: List[Tuple[str, date, List[str]]] = []
    i = 0
    while i < len(raw):
        head = raw[i]
        j = i + 1
        if j < len(raw) and re.fullmatch(r"ended", raw[j], re.I):            # "For the quarter" / "ended" on two lines
            head, j = f"{head} ended", j + 1
        km = _BLOCK_HEAD.match(head)
        d = block_date(raw[j]) if km and j < len(raw) else None
        if not km or d is None:
            i += 1
            continue
        vals: List[str] = []
        k = j + 1
        while k < len(raw) and _VALUE.match(raw[k]):
            vals.append(raw[k])
            k += 1
        if vals:
            out.append((re.sub(r"[\s-]+", " ", km.group(1).lower()), d, vals))
        i = k
    return out


def _read_blocks(n: int, page: str, top: str, m: Any, who: Optional[str], blocks: List[Tuple[str, date, List[str]]], filed: Optional[date],
                 labels: Sequence[Label], at_date: Sequence[str], unit: Dict[str, str], skip: Optional[Skip],
                 got: Dict[Tuple[str, date, str], Dict[str, Any]], seen: set, drop: Callable[[str], None]) -> int:
    """The 52(4) table in column blocks (Bajaj Finance's filing of 30 Jul 2026, p.7). The labels come first and lose lines in the PDF (an EPS
    "Basic" line is gone while its figure is not), so a value is never paired by counting from the top. Two anchors only:
    - the table's last labels, when they are this reader's ratios printed with "%" ("(A) Gross NPA ... ratio" to "(D) Liquidity Coverage
      Ratio"), pair with the same number of last values of each block, every one of them printed with "%";
    - the table's first label, when it is this reader's and not a "%" ratio ("1. Debt-Equity ratio"), pairs with each block's first value,
      a plain number.
    Every block must hold the same number of values; blocks of one date must agree. Returns 1 when the table was read, else 0."""
    title = top[m.start():m.start() + 260]
    st, co = bool(_STAND.search(title)), bool(_CONS.search(title))
    if st == co:
        drop("52(4) table: basis not printed")
        return 0
    named = set(companies(top[:m.start() + 260]))
    if named and (who is None or named != {who}):
        drop("52(4) table: another company's")
        return 0
    basis = "standalone" if st else "consolidated"
    full = max(len(v) for _, _, v in blocks)
    if len({len(v) for _, _, v in blocks}) != 1:
        # Bajaj Finance's filing of 3 Feb 2026: each quarter's block prints only the period's flows (5 values), the nine months' block every
        # line (14). Only the full blocks are read, and only when at least two hold every line; a short block is never paired by position.
        short = [(k, d, v) for k, d, v in blocks if len(v) < full]
        blocks = [(k, d, v) for k, d, v in blocks if len(v) == full]
        if len(blocks) < 2 or any(k == "quarter" for k, _, _ in blocks) or not all(k == "quarter" for k, _, _ in short):
            drop("52(4) table: column blocks of unequal length")
            return 0
    if any(not BR._quarter_end(d) for _, d, _ in blocks) or (filed and any(d > filed for _, d, _ in blocks)):
        drop("52(4) table: a column block's date not a quarter's end before the filing")
        return 0
    body = page[:page.find(blocks[0][2][0])] if blocks[0][2] else page
    # each label line as printed (never joined: a label without figures is the rule here), a scan's space inside a word read through
    # ("Capita l to risk"), and a Stage 3 label taken as the ratio only when its line says "ratio" (its figures must still carry "%")
    lines = [re.sub(r"(?<=[a-z]) (?=[a-z]\b)", "", re.sub(r"\s+", " ", ln).strip()) for ln in body.splitlines()]
    lines = [ln for ln in lines if ln and not re.match(r"^note\s*[:.·]?\s*$", ln, re.I)]
    cut = next((i for i, ln in enumerate(lines) if re.match(r"^for\s+the\s+(?:quarter|half|year|nine)", ln, re.I)), len(lines))
    lines = lines[:cut]                       # the labels end where the first column block begins

    def block_skip(kpi: str, line: str, hit: Any) -> bool:
        return "ratio" not in line.lower() if kpi in ("gnpa", "nnpa") else bool(skip and skip(kpi, line, hit))
    if len(blocks) < 2:
        drop("52(4) table: fewer than two column blocks")
        return 0
    # the tail: EVERY line after the table's "Sector specific equivalent ratio" line must be one of this reader's labels (an OCR'd "(BJ" or
    # "Capita l" read through), or nothing is paired from the end: a label the reader cannot see would shift every value (3 Feb 2026, p.7)
    sec = next((i for i, ln in enumerate(lines) if _SECTOR.search(ln)), None)
    tail: List[Tuple[str, str]] = []
    if sec is not None:
        hits = [(_hit(ln, labels, at_date, block_skip), ln) for ln in lines[sec + 1:]]
        if hits and all(h for h, _ in hits):
            tail = [(h[0], ln) for h, ln in hits]
        elif hits:
            drop("52(4) table: a line under the sector ratios not read")
    pairs: List[Tuple[str, str, int]] = []                   # (kpi, label line, index in a block)
    size = len(blocks[0][2])
    if tail and all(all(x.endswith("%") for x in v[size - len(tail):]) for _, _, v in blocks):
        pairs += [(k, ln, size - len(tail) + i) for i, (k, ln) in enumerate(tail)]
    elif tail:
        drop("52(4) table: the last values of a column block are not the ratios' (%)")
    # the head: the first numbered line after "Particulars", when it is this reader's and each block's first value is a plain number
    part = next((i for i, ln in enumerate(lines) if re.match(r"^particu\s?lars\b", ln, re.I)), None)
    first = next((ln for ln in lines[part + 1:] if re.match(r"^\d{1,2}[.)]\s", ln)), None) if part is not None else None
    h0 = _hit(first, labels, at_date, block_skip) if first else None
    if h0 and h0[0] not in {k for k, _ in tail} and all(not v[0].endswith("%") for _, _, v in blocks):
        pairs.append((h0[0], first, 0))
    for k, ln, idx in pairs:
        seen.add(k)
        if k not in at_date:
            continue
        lo, hi = next((lo, hi) for kk, _, lo, hi in labels if kk == k)
        by: Dict[date, set] = {}
        for _, d, v in blocks:
            f = BR.tokens_pct(v[idx])
            by.setdefault(d, set()).add(f[0][0] if len(f) == 1 else "?")
        for end, vs in by.items():
            if len(vs) > 1 or "?" in vs:
                drop(f"{k}: column blocks of one date disagree" if len(vs) > 1 else f"{k}: not one figure")
                continue
            v = next(iter(vs))
            if v is None:
                continue
            if not (lo <= v <= hi):
                drop(f"{k}: outside the plausible range")
                continue
            quote = f"{BR._ROMAN.sub('', ln)[:200]} | {end:%d %b %Y}: {blocks[[d for _, d, _ in blocks].index(end)][2][idx]}"
            got.setdefault((k, end, basis), {"kpi": k, "period": BR._label_of(end), "period_end": end, "value": v, "unit": unit.get(k, "%"),
                                             "page": n, "quote": quote, "basis": basis})
    return 1


# the basis printed on the table's head: "Particulars Standalone", also as a scan leaves the first word ("Pa hien la rs Consolidated")
_HEAD_BASIS = re.compile(r"^(?:particu\s?lars|[A-Za-z][A-Za-z ]{2,20})\s+(standalone|consolidated)\s*$", re.I)


_TABLE_ROW = re.compile(r"(?im)^[^\n]*\bratio\b[^\n]*?\d[\d,]*\.\d+\s*%?[^\n]*?\d[\d,]*\.\d+")


_WORTH = re.compile(r"net\s*wor\w{1,3}", re.I)                                       # "Networth", a scan's "NetworU"
_PROFIT_OR_DEBT = re.compile(r"(?:net\s*)?profit\s*after\s*tax|outstanding\s+debt", re.I)


def _page_basis(page: str) -> Optional[str]:
    head = page[:500]
    st = bool(re.search(r"\b" + _spaced("standalone") + r"\b", head, re.I))
    co = bool(re.search(r"\b" + _spaced("consolidated") + r"\b", head, re.I))
    return None if st == co else ("standalone" if st else "consolidated")


def _columns_matched(cells: Sequence[Tuple[date, str]], page: str) -> set:
    """The table's columns (by index) that one line of a statement page gives: every column that page prints is a column of the table at
    the same date with the same figure (_fig), in the same order, and at least three of those figures differ. Empty when no line does."""
    sdates = _head_dates("\n".join(page.splitlines()[:15]))
    if len(sdates) < 2:
        return set()
    best: set = set()
    for sl in page.splitlines():
        # only to compare (never to read a figure), a scan's space before a decimal point is closed: "25,894 .64" is 25,894.64
        toks = [_fig(t) for t in _NUM.findall(re.sub(r"(?<=\d) +(?=\.\d)", "", sl))][-len(sdates):]
        if len(toks) != len(sdates):
            continue
        got, i = [], 0
        for d, k in zip(sdates, toks):
            while i < len(cells) and cells[i] != (d, k):
                i += 1
            if i == len(cells):
                break
            got.append(i)
            i += 1
        if len(got) == len(sdates) and len({cells[j][1] for j in got}) >= 3 and len(got) > len(best):
            best = set(got)
    return best


def proven_basis(text: str, texts: Sequence[str], n: int) -> Optional[str]:
    """The basis of a 52(4) table that prints none, proven by its own figures (the coordinator, 27 Dec 2026): its net worth line and its
    net profit after tax or outstanding debt line each match the filing's statements on ONE basis (pages whose heading names that basis
    alone): every column a statement page prints is the table's at the same date with the same figure, in order (_columns_matched), and
    between them the two lines cover every column of the table. Neither line may match a page of the other basis; where both bases print
    the same figures, nothing is proven. The basis, else None. Pure: tested."""
    cols = _head_dates("\n".join(text.splitlines()[:15]))
    if len(cols) < 2:
        return None
    lines = {"worth": [], "other": []}
    for ln in text.splitlines():
        for kind, pat in (("worth", _WORTH), ("other", _PROFIT_OR_DEBT)):
            pm = pat.search(ln)
            if pm:
                figs = [t for t in _NUM.findall(re.sub(r"\([^)]*\)", " ", ln[pm.end():])) if len(_key(t)) >= 4]
                if len(figs) == len(cols):
                    lines[kind].append(list(zip(cols, [_fig(t) for t in figs])))
    pages = [(b, t) for k, t in enumerate(texts, 1) if k != n and not REG52.search(t[:700]) for b in [_page_basis(t)] if b]
    for basis in ("standalone", "consolidated"):
        other = "consolidated" if basis == "standalone" else "standalone"
        found = {}
        for kind in ("worth", "other"):
            for cells in lines[kind]:
                if any(_columns_matched(cells, t) for b, t in pages if b == other):
                    return None                                   # the other basis prints it too: nothing is proven
                cover = set().union(*[_columns_matched(cells, t) for b, t in pages if b == basis] or [set()])
                if cover:
                    found[kind] = found.get(kind, set()) | cover
        if "worth" in found and "other" in found and found["worth"] | found["other"] == set(range(len(cols))):
            return basis
    return None


def page_columns(text: str) -> List[date]:
    """A 52(4) table page's column dates: its head line with the most dates, or, where the head prints each date on a line of its own (the
    grid, Shriram Finance's filing of 23 Oct 2026), those lines between "Particulars" and the first numbered row. Pure."""
    cols = _head_dates("\n".join(text.splitlines()[:15]))
    if len(cols) >= 2:
        return cols
    raw = [ln for ln in (re.sub(r"\s+", " ", x).strip() for x in text.splitlines()) if ln]
    part = next((i for i, ln in enumerate(raw) if re.match(r"^particu\s?lars\b", ln, re.I)), None)
    if part is None:
        return []
    first = next((i for i in range(part + 1, len(raw)) if re.match(r"^[0-9Il]{1,2}\s+[A-Za-z]", raw[i])), len(raw))
    return [d for d in (block_date(ln) for ln in raw[part:first]) if d]


def net_worth(text: str) -> List[Tuple[date, float, str]]:
    """The net worth line of a 52(4) table page, one figure per column: (date, crore, the line) for each date, its columns of one date
    agreeing; empty when the line, its figures or its columns are not all there. For the capital ratio's release rule only (the
    coordinator, 27 Dec 2026): never shown. Pure: tested."""
    cols = page_columns(text)
    if len(cols) < 2:
        return []
    for ln in text.splitlines():
        pm = _WORTH.search(ln)
        if not pm or re.search(r"=", ln):                     # a formula's note ("Net worth = Total equity - ...") is no row
            continue
        figs = [t for t in _NUM.findall(re.sub(r"\([^)]*\)", " ", ln[pm.end():])) if len(_key(t)) >= 4]
        if len(figs) != len(cols):
            continue
        by: Dict[date, float] = {}
        for d, t in zip(cols, figs):
            if t.count(".") > 1:                                  # a scan's "32.078.39": not read as a figure here
                return []
            v = float(t.replace(",", ""))
            if d in by and by[d] != v:
                return []
            by[d] = v
        return [(d, v, ln.strip()) for d, v in by.items()]
    return []


def table_pages(pages: Sequence[Any]) -> List[Dict[str, Any]]:
    """Each 52(4) table page of a filing (a page naming the regulation near its top, with a ratio row of figures: a letter or an auditor's
    report naming the regulation is no table): its page (from 1), its rows with figures, its head's column dates and the basis printed in
    its page's heading or title or on its head ("Particulars Standalone", also as a scan leaves it); where it prints none or both, the
    basis its own figures prove (proven_basis; "proven" true), else "none". Pure."""
    out = []
    for n, page in enumerate(pages, 1):
        text = str(page or "")
        m = REG52.search(text[:700])
        if not m or not _TABLE_ROW.search(text):
            continue
        title = text[:m.start() + 260]                        # the page's own heading counts too ("STATEMENT OF STANDALONE ... RESULTS")
        st = bool(re.search(r"\b" + _spaced("standalone") + r"\b", title, re.I))
        co = bool(re.search(r"\b" + _spaced("consolidated") + r"\b", title, re.I))
        if st == co:
            hb = {mo.group(1).lower() for mo in (_HEAD_BASIS.match(re.sub(r"\s+", " ", ln).strip()) for ln in text.splitlines()[:60]) if mo}
            st, co = "standalone" in hb, "consolidated" in hb
        rows = sum(1 for ln in text.splitlines() if len(re.findall(r"\d[\d,]*\.\d+", ln)) >= 2)
        basis, proven = ("standalone" if st else "consolidated"), False
        if st == co:
            basis = proven_basis(text, [str(p or "") for p in pages], n) or "none"
            proven = basis != "none"
        out.append({"page": n, "rows": rows, "dates": _head_dates("\n".join(text.splitlines()[:15])), "basis": basis, "proven": proven})
    return out


def unnamed_52_4(pages: Sequence[Any]) -> List[int]:
    """The pages (from 1) of a 52(4) table whose basis is printed neither in its page's heading or title nor on its head ("Particulars
    Standalone") and not proven by its own figures: no figure of theirs is read, by this reader or the shared one, since its basis would be
    a guess (Cholamandalam's filing of 30 Apr 2026, p.15). Pure."""
    return [t["page"] for t in table_pages(pages) if t["basis"] == "none"]


def proven_52_4(pages: Sequence[Any]) -> Dict[int, str]:
    """The pages (from 1) of a 52(4) table that prints no basis and whose own figures prove one, with that basis. Pure."""
    return {t["page"]: t["basis"] for t in table_pages(pages) if t["proven"]}


_PCT_CELL = re.compile(r"^-?\d[\d,]*\.\d+\s*%$")


def _read_grid(n: int, page: str, top: str, m: Any, who: Optional[str], filed: Optional[date], labels: Sequence[Label],
               at_date: Sequence[str], unit: Dict[str, str], skip: Optional[Skip], got: Dict[Tuple[str, date, str], Dict[str, Any]],
               seen: set, drop: Callable[[str], None]) -> int:
    """The sector ratios as a grid (Shriram Finance's filing of 23 Oct 2026, p.15): each head date on a line of its own, then under "Sector
    specific equivalent ratios" one "%" value a line, column by column, and only then the ratios' labels. Read only when every value is a
    "%" cell, their number is the columns times the labels exactly, every label after them is this reader's, and the order is proven: the
    head repeats a date (a half year's end is its second quarter's) and, read column by column, every label's values agree at each
    repeated date. Returns 1 when read, else 0. Pure."""
    raw = [re.sub(r"\s+", " ", ln).strip() for ln in page.splitlines()]
    raw = [ln for ln in raw if ln]
    sec = next((i for i, ln in enumerate(raw) if _SECTOR.search(ln)), None)
    if sec is None:
        return 0
    part = next((i for i, ln in enumerate(raw[:sec]) if re.match(r"^particu\s?lars\b", ln, re.I)), None)
    first_row = next((i for i, ln in enumerate(raw[:sec]) if part is not None and i > part and re.match(r"^[0-9Il]{1,2}\s+[A-Za-z]", ln)), None)
    if part is None or first_row is None:
        return 0
    cols = [d for d in (block_date(ln) for ln in raw[part:first_row]) if d]
    vals: List[str] = []
    i = sec + 1
    while i < len(raw) and _PCT_CELL.match(raw[i]):
        vals.append(raw[i].replace(" ", ""))
        i += 1

    def grid_skip(kpi: str, line: str, hit: Any) -> bool:
        return "ratio" not in line.lower() if kpi in ("gnpa", "nnpa") else bool(skip and skip(kpi, line, hit))
    names: List[Tuple[str, str]] = []
    while i < len(raw) and not re.match(r"^notes?\b", raw[i], re.I):
        h = _hit(re.sub(r"(?:\s*[`'’]+)?\s*\d{0,2}\s*$", "", raw[i]), labels, at_date, grid_skip)
        if not h:
            break
        names.append((h[0], raw[i]))
        i += 1
    if len(cols) < 2 or not vals or not names:
        return 0
    title = top[m.start():m.start() + 260]
    st, co = bool(_STAND.search(title)), bool(_CONS.search(title))
    hb = next((mo.group(1).lower() for mo in (_HEAD_BASIS.match(ln) for ln in raw[part:first_row]) if mo), None)
    if st == co and hb:
        st, co = hb == "standalone", hb == "consolidated"
    if st == co:
        drop("52(4) table: basis not printed")
        return 0
    named = set(companies(top[:m.start() + 260]))
    if named and (who is None or named != {who}):
        drop("52(4) table: another company's")
        return 0
    if len(vals) != len(cols) * len(names) or i < len(raw) and not re.match(r"^notes?\b", raw[i], re.I):
        drop("52(4) table: the sector ratios' grid does not fit its labels")
        return 0
    if any(not BR._quarter_end(d) for d in cols) or (filed and any(d > filed for d in cols)):
        drop("52(4) table: a column not a quarter's end before the filing")
        return 0
    k = len(names)
    grid = [[vals[c * k + r] for c in range(len(cols))] for r in range(k)]          # column by column: row r, column c
    repeated = [d for d in dict.fromkeys(cols) if cols.count(d) > 1]
    agree = all(len({row[c] for c, d in enumerate(cols) if d == rd}) == 1 for row in grid for rd in repeated)
    if not repeated or not agree:
        drop("52(4) table: the sector ratios' grid order not proven")
        return 0
    basis = "standalone" if st else "consolidated"
    for (kpi, ln), row in zip(names, grid):
        seen.add(kpi)
        if kpi not in at_date:
            continue
        lo, hi = next((lo, hi) for kk, _, lo, hi in labels if kk == kpi)
        for c, end in enumerate(cols):
            f = BR.tokens_pct(row[c])
            if len(f) != 1 or f[0][0] is None:
                drop(f"{kpi}: not one figure")
                continue
            v = f[0][0]
            if not (lo <= v <= hi):
                drop(f"{kpi}: outside the plausible range")
                continue
            quote = f"{BR._ROMAN.sub('', ln)[:200]} | {end:%d %b %Y}: {row[c]}"
            got.setdefault((kpi, end, basis), {"kpi": kpi, "period": BR._label_of(end), "period_end": end, "value": v,
                                               "unit": unit.get(kpi, "%"), "page": n, "quote": quote, "basis": basis})
    return 1


def _sane(got: Dict[Tuple[str, date, str], Dict[str, Any]], drop: Callable[[str], None]) -> List[Dict[str, Any]]:
    """The sanity checks (the coordinator, 27 Dec): a value that fails one is held, left out and named in the checks for the eye."""
    held: set = set()
    for (k, end, b), r in got.items():
        g = got.get(("gnpa", end, b))
        if k == "nnpa" and g and r["value"] > g["value"] + 1e-9:
            held |= {(k, end, b), ("gnpa", end, b)}
            drop(f"held: nnpa above gnpa, {r['period']} {b}")
        if k == "car" and r["value"] < CAR_FLOOR:
            held.add((k, end, b))
            drop(f"held: car under {CAR_FLOOR:g}%, {r['period']} {b}")
        if k == "gnpa" and b == "standalone":
            c = got.get(("gnpa", end, "consolidated"))
            if c and abs(c["value"] - r["value"]) > SPREAD:
                held |= {(k, end, b), ("gnpa", end, "consolidated")}
                drop(f"held: gnpa standalone and consolidated more than {SPREAD:g} points apart, {r['period']}")
    return sorted((r for key, r in got.items() if key not in held), key=lambda r: (r["kpi"], r["period_end"], r["basis"]))
'''
SOURCES['nbfc_results'] = r'''"""Task #887 (UPGRADE-PLAN.md L1a, NBFC and housing finance): the ratios a listed NBFC or housing finance company prints with its quarterly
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


RBI_GNPA = "gnpa_rbi_norms"                                           # kept for the gnpa cell's note only (service.basis_note)
NET_WORTH = "net_worth"                                               # kept for the capital ratio's release rule only (service.move_holds)
_RBI_NORMS = re.compile(r"r\s?b\s?i\s+asset\s+class", re.I)        # "As per RBI asset classification norms", also as a scan leaves it
_GROSS_NPA = re.compile(r"^\s*gross\s+npa\b", re.I)


def rbi_norms(page: Any) -> Tuple[str, Dict[date, str]]:
    """A 52(4) table page with its lines on RBI's asset classification norms taken out, and that block's gross NPA figure at each column's
    date (the first column of a date). gnpa is Gross Stage 3 for a finance company; the RBI-norms figures are never read under that name,
    only told in a sentence beside it (the coordinator, 27 Dec 2026). The block runs from its heading to "Note". Pure: tested."""
    text = str(page or "")
    if not LR.REG52.search(text[:700]):
        return text, {}
    lines = text.splitlines()
    # the heading, or as a scan garbles it ("As-r!.f!T RBI a.s.set classifjcarfr:m"): after a Stage 3 line, a line with no figure naming
    # RBI and its classification or norms, never a label's "(Calculated as per RBI guidelines)"
    stage = next((i for i, ln in enumerate(lines) if re.search(r"stage\s*3", ln, re.I)), None)
    start = next((i for i, ln in enumerate(lines) if _RBI_NORMS.search(ln)
                  or (stage is not None and i > stage and re.search(r"\br\s?b\s?i\b", ln, re.I) and not re.search(r"\d", ln)
                      and re.search(r"class|norm", ln, re.I) and not re.search(r"guid", ln, re.I))), None)
    if start is None:
        return text, {}
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"^\s*notes?\b", lines[i], re.I)), len(lines))
    cols = LR._head_dates("\n".join(lines[:15]))
    at: Dict[date, str] = {}
    for ln in lines[start + 1:end]:
        if _GROSS_NPA.search(ln):
            figs = re.findall(r"\d+\.\d+(?=\s*%)", ln)
            if len(figs) == len(cols):
                for d, f in zip(cols, figs):
                    at.setdefault(d, f)
    return "\n".join(lines[:start] + lines[end:]), at


def read(pages: Sequence[Any], filed: Optional[date] = None,
         table_checks: Optional[Dict[str, int]] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """The ratios of one NBFC or HFC results filing: (values, checks). The debt-equity ratio in times, the rest in %. The Regulation 52(4)
    table's own reading first (read_52_4); the shared reader only for a measure and date it leaves. `table_checks`, when given, receives
    the 52(4) table's own checks apart from the shared reader's. Pure: tested."""
    cut = [rbi_norms(p) for p in pages]
    pages = [c[0] for c in cut]
    rbi = {n: c[1] for n, c in enumerate(cut, 1) if c[1]}
    first, checks52 = read_52_4(pages, filed)
    # a 52(4) table whose basis is not printed is read by neither reader (the shared one would give it a neighbouring page's basis), unless
    # its own figures prove its basis (lender_ratios.proven_basis)
    unnamed = set(LR.unnamed_52_4(pages))
    proven = LR.proven_52_4(pages)
    if unnamed:
        checks52["52(4) table: basis not printed, its page not read"] = len(unnamed)
    if proven:
        checks52["52(4) table: basis not printed, proven by its own figures"] = len(proven)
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
        if v.get("page") in proven:          # a table whose basis its own figures proved carries that basis, never a neighbouring page's
            v["basis"] = proven[v["page"]]
    have = {(v["kpi"], v["period_end"]) for v in first}     # the shared reader's value for a date the table gave in either basis: left out
    out = first + [v for v in vals if (v["kpi"], v["period_end"]) not in have]
    if table_checks is not None:
        table_checks.update(checks52)
    for k, c in checks52.items():
        checks[k] = checks.get(k, 0) + c
    # the net worth the same table prints at each column's date, beside its capital ratio: kept for the capital ratio's release rule (a
    # move of more than 2 points passes when the same filing's net worth moves the same way by 15%), never shown (not a registry KPI)
    for pg in sorted({v["page"] for v in out if v["kpi"] == "car" and v.get("page")}):
        basis = next(v["basis"] for v in out if v["kpi"] == "car" and v.get("page") == pg)
        for d, crore, line in LR.net_worth(str(pages[pg - 1] or "")):
            if filed is None or d <= filed:
                out.append({"kpi": NET_WORTH, "period": LR.BR._label_of(d), "period_end": d,
                            "value": crore, "unit": "crore", "page": pg, "quote": line, "basis": basis})
    # the gross NPA the same table prints on RBI's norms beside Gross Stage 3: kept under its own name for the gnpa cell's note ("The company
    # also prints 4.44% on RBI's norms."), never read as gnpa and never shown as a figure of its own (not a registry KPI)
    bases = {t["page"]: t["basis"] for t in LR.table_pages(pages)}
    for pg, at in rbi.items():
        if bases.get(pg) in ("standalone", "consolidated"):
            for d, fig in at.items():
                if filed is None or d <= filed:
                    out.append({"kpi": RBI_GNPA, "period": LR.BR._label_of(d), "period_end": d, "value": float(fig), "unit": "%", "page": pg,
                                "quote": f"Gross NPA on RBI's asset classification norms | {d:%d %b %Y}: {fig}%", "basis": bases[pg]})
    return sorted(out, key=lambda r: (r["kpi"], r["period_end"])), checks
'''


def load_reader():
    """The four reader files as one package of their own ("lender52"), so nothing of the server's code is replaced."""
    pkg = types.ModuleType("lender52")
    pkg.__path__ = []
    sys.modules["lender52"] = pkg
    for name in ("periods", "bank_results", "lender_ratios", "nbfc_results"):
        mod = types.ModuleType(f"lender52.{name}")
        mod.__package__ = "lender52"
        sys.modules[mod.__name__] = mod
        exec(compile(SOURCES[name], f"lender52/{name}.py", "exec"), mod.__dict__)
        setattr(pkg, name, mod)
    return sys.modules["lender52.nbfc_results"]


def peak_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


class Screen:
    """At most MAX_LINES lines of at most WIDTH characters; past that, one line says the rest is in the file."""
    def __init__(self):
        self.n, self.full = 0, False

    def say(self, text="", last=False):
        if self.n >= MAX_LINES - 2 and not last:
            if not self.full:
                print(f"... more than {MAX_LINES} lines: the rest is in {JSONL} (--show SYMBOL)", flush=True)
                self.full = True
            return
        print(str(text)[:WIDTH], flush=True)
        self.n += 1


def short(d):
    return d.strftime("%b%y") if isinstance(d, datetime.date) else str(d)


def mark(kpi, checks):
    """Why a quarter of `kpi` is blank, from the 52(4) table's checks of the filings that cover it: H held back by a rule, E could not be
    read, - not printed; None when they say nothing of it."""
    got = set()
    for k in checks:
        if k.startswith("held:"):
            if kpi in k.split(",")[0]:
                got.add("H")
        elif k.startswith(f"{kpi}:"):
            got.add("H" if any(w in k for w in ("disagree", "plausible", "inside its label", "flow ratio")) else "E")
        elif k == f"52(4) table: {kpi} not in it":
            got.add("-")
        elif k.startswith(f"52(4) table: {kpi} "):
            got.add("E")
        elif k.startswith("52(4) table:") and not any(k.startswith(f"52(4) table: {x} ") for x, _ in KPIS) and "head taken" not in k:
            got.add("E")                                         # the table as a whole (its basis not printed, its columns not proven)
    for m in ("H", "E", "-"):
        if m in got:
            return m
    return None


def company_lines(sym, filings, vals):
    """The ratio lines of one company: per ratio its basis with the most quarters (standalone on a tie), the quarters side by side; with
    the number of quarters shown and blank."""
    out, shown, blanks = [], 0, 0
    for kpi, name in KPIS:
        mine = [v for v in vals if v["kpi"] == kpi]
        by_basis = {}
        for v in sorted(mine, key=lambda v: v["filed"], reverse=True):              # the newest filing first
            by_basis.setdefault(v["basis"], {}).setdefault(v["period_end"], []).append(v["value"])
        if by_basis:
            basis = max(by_basis, key=lambda b: (len(by_basis[b]), b == "standalone"))
        else:
            basis = "standalone"
        cells, quiet = [], True
        for _, end in QS:
            got = by_basis.get(basis, {}).get(end)
            if got:
                cells.append(f"{got[0]:.2f}" + ("*" if len(set(got)) > 1 else ""))
                quiet = False
                continue
            cover = [f for f in filings if end in f["ends"]]
            m = None
            for f in cover:
                m2 = mark(kpi, f["table_checks"])
                if m2 and (m is None or "HE-".index(m2) < "HE-".index(m)):
                    m = m2
            cells.append(m or "?")
            quiet = quiet and m is None
        if quiet and not mine:
            continue                                                               # a ratio this company's tables never show: no line
        shown += sum(1 for c in cells if c[0].isdigit())
        blanks += sum(1 for c in cells if not c[0].isdigit())
        other = [f"{b[:4]} {len(q)}q" for b, q in sorted(by_basis.items()) if b != basis]
        out.append(f"  {name:9} {basis[:5]:6}" + "".join(f"{c:>9}" for c in cells) + (f"   (also {', '.join(other)})" if other else ""))
    return out, shown, blanks


async def long_jobs():
    """Long jobs running now (deploy_gate's classes, or one that runs alone); None when the heartbeat can't be read."""
    import redis.asyncio as aioredis

    from finlit.jobs.deploy_gate import LONG_CLASSES
    from finlit.jobs.registry import build_jobs
    from finlit.jobs.signals import BEAT_KEY
    r = aioredis.from_url(os.environ["REDIS_URL"])
    try:
        raw = await r.get(BEAT_KEY)
    finally:
        await r.aclose()
    if not raw:
        return None
    beat = json.loads(raw)
    cls = {j.name: j.cls for j in build_jobs(os.environ)}
    return [n for n in (beat.get("running") or []) if cls.get(n) in LONG_CLASSES or n in (beat.get("alone") or [])]


async def wait_quiet(probe=long_jobs, pause=60):
    """True once no long job runs; it waits up to WAIT_MIN minutes, checking once a minute, and says so in one plain sentence."""
    busy = []
    for i in range(WAIT_MIN + 1):
        busy = await probe()
        if busy is None:
            print("Nothing was read: the supervisor's heartbeat could not be read, so it is not known whether a long job is running.")
            return False
        if not busy:
            return True
        if i == 0:
            print(f"A long job is running ({', '.join(busy)}): waiting, checking once a minute for up to {WAIT_MIN} minutes.", flush=True)
        elif i % 10 == 0 and i < WAIT_MIN:                        # a line each ten minutes, so the wait never looks like a hang
            print(f"Still waiting: a long job is running ({', '.join(busy)}), {i} of {WAIT_MIN} minutes.", flush=True)
        if i < WAIT_MIN:
            await asyncio.sleep(pause)
    print(f"A long job is running ({', '.join(busy)}): nothing was read; try again after it ends (/api/jobs/status shows when).")
    return False


def show(sym, path=JSONL):
    """One company's values from the file of the last run, each with its quote, page and filing link."""
    scr = Screen()
    try:
        fh = open(path)
    except OSError:
        print(f"No file {path}: run the dry run first (it writes it).")
        return 1
    with fh:
        rows = [json.loads(ln) for ln in fh if ln.strip()]
    vals = [r for r in rows if r.get("company") == sym and "kpi" in r]
    if not vals:
        print(f"{sym}: no values in {path}.")
    for r in sorted(vals, key=lambda r: (r["kpi"], r["basis"], r["quarter"], r["filed"])):
        scr.say(f"{r['kpi']} {r['quarter']} {r['basis']}: {r['value']} (page {r['page']}, filed {r['filed']})")
        scr.say(f"   \"{r['quote']}\"")
        scr.say(f"   {r['link']} page {r['page']}")
    for r in rows:
        if r.get("company") == sym and "filing" in r:
            scr.say(f"filing {r['filed']}: {json.dumps(r['tables'])[:120]} checks {json.dumps(r['table_checks'])}")
    scr.say(f"END, {len(vals)} values of {sym}", last=True)
    return 0


async def main(conn=None, gate=True, path=JSONL):
    t0, base = time.monotonic(), peak_mb()                  # memory is counted from what the process held at the start
    if gate and not await wait_quiet():
        return 1
    NR = load_reader()
    LR = sys.modules["lender52.lender_ratios"]
    import asyncpg
    own = conn is None
    if own:
        conn = await asyncpg.connect(os.environ["DATABASE_URL"], server_settings={"default_transaction_read_only": "on", "statement_timeout": "60000"})
    scr, n, stopped = Screen(), 0, ""
    per = {s: {"filings": [], "vals": []} for s in LENDERS}
    with open(path, "w") as fh:
        def keep(**kw):
            fh.write(json.dumps(kw, default=str, ensure_ascii=False) + "\n")
        try:
            kept = {s: 0 for s in NO_NAMED}
            for r in await conn.fetch("SELECT symbol, kind, title, filed, jsonb_array_length(pages) AS pages FROM document_pages "
                                      "WHERE symbol = ANY($1::text[]) AND filed >= $2 ORDER BY symbol, filed", NO_NAMED, SINCE):
                kept[r["symbol"]] += 1
                keep(kept_document=r["symbol"], kind=r["kind"], title=(r["title"] or "")[:120], filed=r["filed"], pages=r["pages"])
            links = await conn.fetch("SELECT symbol, link, filed FROM document_pages WHERE kind = 'Results filing' AND symbol = ANY($1::text[]) "
                                     "AND filed >= $2 ORDER BY array_position($1::text[], symbol), filed DESC", LENDERS, SINCE)
            for f in links:
                if time.monotonic() - t0 > LIMIT_S or peak_mb() - base > LIMIT_MB:
                    stopped = f"stopped after {n} filings ({'5 minutes' if time.monotonic() - t0 > LIMIT_S else 'memory over 100 MB'}), {len(links) - n} left"
                    break
                pages = json.loads(await conn.fetchval("SELECT pages FROM document_pages WHERE link = $1", f["link"]) or "[]")
                tchecks = {}
                vals, checks = NR.read(pages, filed=f["filed"], table_checks=tchecks)
                tables = LR.table_pages(pages)
                del pages
                n += 1
                ends = {d for t in tables for d in t["dates"]} | {v["period_end"] for v in vals}
                for v in vals:
                    v["filed"] = f["filed"]
                    keep(company=f["symbol"], quarter=v["period"], kpi=v["kpi"], basis=v["basis"], page=v["page"], value=v["value"],
                         unit=v["unit"], quote=v["quote"], filed=f["filed"], link=f["link"])
                keep(filing=f["link"], company=f["symbol"], filed=f["filed"], values=len(vals), table_checks=tchecks,
                     tables=[{**t, "dates": [str(d) for d in t["dates"]]} for t in tables], checks=checks)
                per[f["symbol"]]["filings"].append({"filed": f["filed"], "tables": tables, "ends": ends, "table_checks": tchecks})
                per[f["symbol"]]["vals"] += vals
        finally:
            if own:
                await conn.close()
    scr.say(f"Lenders' 52(4) ratios from FinLit's stored filings since {SINCE}, read-only.")
    scr.say("Blank: ? not found, - not printed, H held back by a rule, E could not be read; * two filings print it differently (newest shown).")
    scr.say(f"{'':12}{'':10}{'basis':6}" + "".join(f"{q:>9}" for q, _ in QS))
    shown = blanks = 0
    for sym in LENDERS:
        fs, vals = per[sym]["filings"], per[sym]["vals"]
        if not fs:
            scr.say(f"{sym}: no results filing stored since {SINCE}")
            continue
        scr.say(f"{sym}: {len(fs)} filing{'s' if len(fs) != 1 else ''}, {len(vals)} values")
        for f in fs:
            listed = {t["page"] for t in f["tables"]}
            extra = sorted({v["page"] for v in vals if v["filed"] == f["filed"]} - listed)
            pages = "; ".join(f"p.{p} read by its shape" for p in extra)
            def dates(t):
                if t["dates"]:
                    return " ".join(short(d) for d in t["dates"])
                got = sorted({v["period_end"] for v in vals if v["filed"] == f["filed"] and v["page"] == t["page"]}, reverse=True)
                return ("dates from its values " + " ".join(short(d) for d in got)) if got else "no head dates"
            pages = "; ".join(x for x in ("; ".join(f"p.{t['page']} {t['basis']} {t['rows']} rows {dates(t)}" for t in f["tables"]), pages) if x)
            pages = pages or "no 52(4) table page"
            scr.say(f"  filed {f['filed']}: {pages}")
        lines, s1, b1 = company_lines(sym, fs, vals)
        shown, blanks = shown + s1, blanks + b1
        for ln in lines:
            scr.say(ln)
    scr.say("Kept documents of the companies with no named results filing: " + ", ".join(f"{s} {c}" for s, c in kept.items()))
    if stopped:
        scr.say(stopped)
    scr.say(f"Quarters shown {shown}, blank {blanks}; every value with its quote and link in {JSONL} (--show SYMBOL).")
    scr.say(f"END, {n} filings, {time.monotonic() - t0:.0f} s, peak memory {peak_mb() - base:.0f} MB over the start ({peak_mb():.0f} MB peak)", last=True)
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--show":
        sys.exit(show(sys.argv[2].upper()))
    sys.exit(asyncio.run(main()))
