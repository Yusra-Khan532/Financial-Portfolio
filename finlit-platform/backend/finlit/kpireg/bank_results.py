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

READER = "bank-results-1"

_MON = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
_NUM_DATE = re.compile(r"\b(\d{1,2})\s*[./-]\s*(\d{1,2})\s*[./-]\s*(20\d{2}|\d{2})\b")
_NAME_DATE = re.compile(r"\b(?:(\d{1,2})(?:st|nd|rd|th)?\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?,?\s+(20\d{2})|"
                        r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(20\d{2}))\b", re.I)

# (kpi, label pattern, low, high): the label as banks print it in the analytical ratios, and the range a ratio in % can take
LABELS: Tuple[Tuple[str, "re.Pattern[str]", float, float], ...] = (
    ("cet1", re.compile(r"(?:\bcet\s*-?\s*[1i]\b|common\s+equity\s+tier\s*-?\s*(?:1|i)\b)[^0-9%]{0,40}?(?:ratio)?(?:\s*\(%\))?", re.I), 3.0, 60.0),
    ("car", re.compile(r"capital\s+adequacy\s+ratio(?:\s*\(?\s*crar\s*\)?)?(?:\s*[-–(]*\s*basel\s*-?\s*iii\s*\)?)?(?:\s*\(%\))?", re.I), 5.0, 80.0),
    ("gnpa", re.compile(r"(?:%|percentage)\s*of\s*gross\s*n\.?p\.?a\.?s?\.?\s*(?:to\s*gross\s*advances)?|gross\s*n\.?p\.?a\.?s?\s*\(\s*%\s*\)|"
                        r"gross\s*npa\s*ratio", re.I), 0.0, 40.0),
    ("nnpa", re.compile(r"(?:%|percentage)\s*of\s*net\s*n\.?p\.?a\.?s?\.?\s*(?:to\s*net\s*advances)?|net\s*n\.?p\.?a\.?s?\s*\(\s*%\s*\)|"
                        r"net\s*npa\s*ratio", re.I), 0.0, 25.0),
    ("roa", re.compile(r"return\s+on\s+(?:average\s+)?assets?(?:\s*\(\s*(?:%|annuali[sz]ed|not\s+annuali[sz]ed|non[-\s]annuali[sz]ed)[^)]*\))*"
                       r"(?:\s*%)?", re.I), -10.0, 10.0),
)
_TIER = re.compile(r"additional\s+tier|tier\s*(?:-?\s*)?(?:ii|2)\b", re.I)     # AT1 and tier 2 lines are not CET1
_TOKEN = re.compile(r"\(\s*-?\d[\d,]*(?:\.\d+)?\s*\)\s*%?|-?\d[\d,]*(?:\.\d+)?\s*%?|\bN\.?\s?A\.?(?=\s|$)|\bNIL\b|\bNil\b|(?<![\w.])[-–—](?![\w.])",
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
        pct = raw.endswith("%")
        t = raw.rstrip("%").strip()
        if re.fullmatch(r"[-–—]|n\.?\s?a\.?|nil", t, re.I):
            out.append((None, False))
            continue
        neg = t.startswith("(")
        t = t.strip("() ").replace(",", "")
        try:
            v = float(t)
        except ValueError:
            continue
        out.append((-abs(v) if neg else v, pct))
    return out


def tokens(text: str) -> List[Optional[float]]:
    """The figures of a ratio line after its label, one per column: a number (bracketed means negative), or None for "-", "NIL", "N.A.". Pure."""
    return [v for v, _ in tokens_pct(text)]


def _lines(page: str, labels: Sequence[Tuple[str, "re.Pattern[str]", float, float]] = LABELS) -> List[str]:
    """The page's lines, a label line with no figure joined to the next line (a table cell wrapped by the PDF)."""
    raw = [re.sub(r"[ \t]+", " ", ln).strip() for ln in (page or "").splitlines()]
    raw = [ln for ln in raw if ln]
    out: List[str] = []
    i = 0
    while i < len(raw):
        ln = raw[i]
        if i + 1 < len(raw) and any(p.search(ln) for _, p, _, _ in labels) and not re.search(r"\d[\d,]*\.\d", ln):
            ln = f"{ln} {raw[i + 1]}"
            i += 1
        out.append(ln)
        i += 1
    return out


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
        cols = columns([d for _, d in dates_in(page[:first])])
        if cols is None and n > 1:
            cols = columns([d for _, d in dates_in(texts[n - 2])])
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
                vals = tokens_pct(ln[m.end():])
                if len(vals) != len(cols):
                    drop(f"{kpi}: {len(vals)} figures for {len(cols)} columns")
                    break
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
