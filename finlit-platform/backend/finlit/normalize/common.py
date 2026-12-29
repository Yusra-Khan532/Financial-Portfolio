"""Small, dependency-free parsing helpers shared by every normalizer.

FinEdge returns money in rupees, ratios as fractions, and dates in several
formats ("2026-09-28", "2026-09-25 22:49:04", "05-Jun-2026", "Mar 2026").
Everything is normalised here so the rest of the code only sees ISO dates,
crore values and plain floats.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar

import re
from datetime import date, datetime, timezone
from typing import Any, Iterable, List, Optional

RUPEES_PER_CRORE = 10_000_000

_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}


def to_number(value: Any) -> Optional[float]:
    """Parse numbers that may arrive as strings with %, commas or dashes."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value) if value == value else None  # NaN guard
    text = str(value).strip().replace(",", "").replace("%", "").replace("₹", "")
    if text in {"", "-", "—", "NA", "N/A", "null", "None"}:
        return None
    try:
        return float(text)
    except ValueError:
        return None


# 22 Dec 2026 (for #899, the copy rule at full precision): the digits crore() rounds to when its caller gives none. normalize/statements.py
# _copied_rows sets CRORE_DIGITS to 7 (one rupee) while it judges copies, so two periods that differ by a few lakh are never taken as equal.
CRORE_DIGITS: ContextVar[int] = ContextVar("crore_digits", default=2)


def crore(value: Any, digits: Optional[int] = None) -> Optional[float]:
    """Rupees -> ₹ crore (to `digits` decimals; by default CRORE_DIGITS, 2)."""
    number = to_number(value)
    return None if number is None else round(number / RUPEES_PER_CRORE, CRORE_DIGITS.get() if digits is None else digits)


def pct(value: Any, digits: int = 2) -> Optional[float]:
    """Fraction (0.0693) -> percent (6.93)."""
    number = to_number(value)
    return None if number is None else round(number * 100, digits)


def rnd(value: Any, digits: int = 2) -> Optional[float]:
    number = to_number(value)
    return None if number is None else round(number, digits)


# 23 Dec 2026 (for #899; the coordinator: "date value out of range" failed ingest runs on BSE-code companies, 543651, 503671, 532105, 526301,
# 531337): a provider's placeholder for a missing date (0001-01-01T00:00:00, the minimum date of many back ends; 9999-12-31 for "no end") was read
# as a real date, and date arithmetic later raised OverflowError and failed the whole load. A date outside these years, a value that is not a
# calendar date (31/02/2026) and a timestamp that is not one (milliseconds) are read as missing; inside a load (bad_dates) each is named, so the
# run records them (worker: errors.badDates) instead of failing. 1800: the oldest listed companies' dates (founded in the 1800s) stay real; 3000:
# far past any date arithmetic in this code (a few years at most) and below the 9999 placeholders, so nothing else read before is read differently.
DATE_MIN_YEAR, DATE_MAX_YEAR = 1800, 3000
BAD_DATES_KEPT = 50
_BAD_DATES: "ContextVar[Optional[List[str]]]" = ContextVar("finlit_bad_dates", default=None)


@contextmanager
def bad_dates():
    """Collect, for the duration of one load (task-local), each value parse_date read as missing because it was not a usable date."""
    token = _BAD_DATES.set([])
    try:
        yield _BAD_DATES.get()
    finally:
        _BAD_DATES.reset(token)


def _bad(value: Any) -> None:
    seen = _BAD_DATES.get()
    if seen is not None and len(seen) < BAD_DATES_KEPT:
        seen.append(str(value)[:40])
    return None


def _usable(d: Optional[date], value: Any) -> Optional[date]:
    if d is None:
        return _bad(value)
    return d if DATE_MIN_YEAR <= d.year <= DATE_MAX_YEAR else _bad(value)


def parse_date(value: Any) -> Optional[date]:
    """Accepts ISO dates/datetimes, DD-Mon-YYYY, DD-MM-YYYY, DD/MM/YYYY and Unix seconds. A date outside DATE_MIN_YEAR..DATE_MAX_YEAR (a provider's
    placeholder for "no date"), or a value of these shapes that is no calendar date, is None (named inside bad_dates)."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return _usable(value.date(), value)
    if isinstance(value, date):
        return _usable(value, value)
    text = str(value).strip()
    if re.fullmatch(r"(19|20)\d{6}", text):  # FinEdge statement periods: 20260331
        return _usable(_safe_date(int(text[:4]), int(text[4:6]), int(text[6:8])), value)
    if isinstance(value, (int, float)):
        if value <= 100_000_000:
            return None
        try:
            return _usable(datetime.fromtimestamp(value, tz=timezone.utc).date(), value)
        except (OverflowError, ValueError, OSError):   # milliseconds, or a number that is no timestamp
            return _bad(value)
    match = re.match(r"^(\d{4})-(\d{2})-(\d{2})", text)
    if match:
        return _usable(_safe_date(int(match[1]), int(match[2]), int(match[3])), value)
    match = re.match(r"^(\d{1,2})[-/ ]([A-Za-z]{3})[A-Za-z]*[-/ ](\d{4})$", text)
    if match and match[2].lower() in _MONTHS:
        return _usable(_safe_date(int(match[3]), _MONTHS[match[2].lower()], int(match[1])), value)
    match = re.match(r"^(\d{1,2})[-/](\d{1,2})[-/](\d{4})$", text)
    if match:
        return _usable(_safe_date(int(match[3]), int(match[2]), int(match[1])), value)
    return None


def iso(value: Any) -> Optional[str]:
    parsed = parse_date(value)
    return parsed.isoformat() if parsed else None


def _safe_date(year: int, month: int, day: int) -> Optional[date]:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def month_label(value: Any) -> Optional[str]:
    """'2026-03-31' -> 'Mar 2026'."""
    parsed = parse_date(value)
    return parsed.strftime("%b %Y") if parsed else None


def fiscal_year_label(period_end: Any, fallback_year: Any = None) -> Optional[str]:
    """Indian fiscal year label from the period end: FY ending Mar 2026 -> 'FY26'."""
    parsed = parse_date(period_end)
    if parsed:
        year = parsed.year + (1 if parsed.month > 3 else 0)
        return f"FY{year % 100:02d}"
    if fallback_year:
        return f"FY{int(fallback_year) % 100:02d}"
    return None


def year_end_label(period_end: Any, fallback_year: Any = None) -> Optional[str]:
    """#899 (22 Dec 2026, the coordinator's decision): a company's year named by the calendar year it ends in, as the company names it: the year
    to Sep 2026 -> 'FY26', to Jun 2026 -> 'FY26', to Dec 2024 -> 'FY24'; to Mar 2026 -> 'FY26' as before. The statement tables and the ratio
    history use it (statements.year_labels); fiscal_year_label (the April-March year) stays for what is April-March by design, such as the year
    a dividend was paid in."""
    parsed = parse_date(period_end)
    if parsed:
        return f"FY{parsed.year % 100:02d}"
    if fallback_year:
        return f"FY{int(fallback_year) % 100:02d}"
    return None


def quarter_label(period_end: Any) -> Optional[str]:
    """'2026-06-30' -> 'Jun 2026' (quarter-end month), the convention Indian investors read."""
    return month_label(period_end)


def first(row: dict, keys: Iterable[str]) -> Any:
    for key in keys:
        if key in row and row[key] not in (None, ""):
            return row[key]
    return None


def sum_present(*values: Any) -> Optional[float]:
    numbers = [to_number(v) for v in values]
    numbers = [n for n in numbers if n is not None]
    return sum(numbers) if numbers else None


def consecutive_quarters(ends: Any, n: int = 4) -> bool:
    """Task #789 (found by the odd A3 session, 18 Dec 2026: Allcargo's quarters skip Dec 2025, yet its last four were added into a year): do the
    last `n` quarter ends follow one another, about three months apart (80 to 100 days)? Without the ends (older stored tables) the answer is
    True, so nothing changes where FinLit cannot tell."""
    if not isinstance(ends, (list, tuple)) or not ends:
        return True
    last = [parse_date(e) for e in list(ends)[-n:]]
    if len(last) < n or any(d is None for d in last):
        return len(last) >= n and all(d is None for d in last)
    return all(80 <= (b - a).days <= 100 for a, b in zip(last, last[1:]))



def months_apart(a: Any, b: Any, months: int) -> bool:
    """Task #907 (with #810's rule): does period end `b` fall exactly `months` calendar months after period end `a` (a quarter: 3; the same quarter
    a year earlier: 12)? A growth rate is only worked out between periods that far apart: Timken's stored quarters run Mar 2025, Dec 2025, Mar 2026,
    Jun 2026, Sep 2026, so "four quarters back" from Sep 2026 is Mar 2025, not Sep 2025. Without both dates (older stored tables) the answer is
    True, so nothing changes where FinLit cannot tell."""
    da, db = parse_date(a) if a else None, parse_date(b) if b else None
    if da is None or db is None:
        return True
    return (db.year * 12 + db.month) - (da.year * 12 + da.month) == months


_QUARTER_LABEL = re.compile(r"^([A-Z][a-z]{2}) (\d{4})$")
_QUARTER_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _month_of(end: Any, label: Any) -> Optional[int]:
    """The month a quarter ended in, counted from year 0: from its end date, else from its label ("Sep 2026"); None when neither says."""
    d = parse_date(end) if end else None
    if d is not None:
        return d.year * 12 + d.month - 1
    m = _QUARTER_LABEL.match(str(label or ""))
    return int(m[2]) * 12 + _QUARTER_MONTHS.index(m[1]) if m and m[1] in _QUARTER_MONTHS else None


def quarter_back(ends: Any, labels: Any, i: int, months: int = 12) -> Optional[int]:
    """The column of the quarter that ended `months` calendar months before column `i` (12: a year earlier, 3: the quarter before), or None when that
    quarter is not in the table. Never "four columns back": State Trading's quarters skip Sep 2025, so four columns back from Sep 2026 is Jun 2025, and its
    page said "a year earlier" of it (live check of 29 Dec 2026, #940). Oldest or newest first alike. Only where the table does not
    date one of the two columns (older stored ones) is it still counted by columns, oldest first, as months_apart does."""
    ends, labels = list(ends or []), list(labels or [])
    n = max(len(ends), len(labels))
    if not 0 <= i < n:
        return None
    at = [_month_of(ends[k] if k < len(ends) else None, labels[k] if k < len(labels) else None) for k in range(n)]
    now, j = at[i], i - months // 3
    if now is not None and now - months in at:
        return at.index(now - months)
    return j if j >= 0 and (now is None or at[j] is None) else None
