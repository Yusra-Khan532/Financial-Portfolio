"""Task #887 (UPGRADE-PLAN.md L1a, Banks pilot): the analytical ratios of a bank's quarterly results filing, read by rules (no model).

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
