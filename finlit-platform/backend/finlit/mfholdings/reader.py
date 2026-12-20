"""Task #892: the Mutual Funds line of a company's quarterly shareholding pattern (SEBI LODR Regulation 31), read by rules.

The pattern's Table III ("Statement showing shareholding pattern of the Public shareholder") lists, under (B)(1) Institutions (Domestic), the
category (a) Mutual Funds (before SEBI's 2022 format: "(a) Mutual Funds/ UTI" under (B)(1) Institutions). Each category row carries, in the
prescribed column order: (III) number of shareholders, (IV) fully paid-up shares, (V) partly paid-up shares, (VI) shares underlying depository
receipts, (VII) = IV + V + VI total shares held, (VIII) shareholding % calculated as per SCRR, 1957, as a % of (A+B+C2); then voting rights,
locked-in and pledged columns. A filing that leaves a nil cell blank drops it from the text, so the reader takes the row's first decimal as (VIII),
the integers before it as III..VII, and checks:

  * IV + V + VI = VII when all five integers are there (the row's own sum);
  * the Mutual Funds % is not above the filing's own Sub-Total (B)(1) (mutual funds are part of domestic institutions, as FinLit's DII keeps them);
  * when the filing's grand Total row is found, VII / total shares x 100 agrees with (VIII) within 0.02 points.

A row that fails a check is not kept (the reason is returned). A pattern with no Mutual Funds row is "not shown", never 0: only a row that is
there and nil (every cell 0 or "-") is 0%. Pure: no network, no database. Input is text: the PDF's pages (job.py) or the exchanges' HTML view
(html_lines)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from html.parser import HTMLParser
from typing import List, Optional, Sequence, Tuple

QUARTER_DAY = {3: 31, 6: 30, 9: 30, 12: 31}
MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
NUM = re.compile(r"(?<![\w.])(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d+)?(?![\w])|(?<![\w])-(?![\w\d])")
MF_ROW = re.compile(r"^\s*(?:\(?\s*[a-z]\s*\)|[a-z]\s*[.)])?\s*mutual\s+funds?\s*(?:/\s*uti\b|\(\s*mf\s*\))?\s*(?P<rest>.*)$", re.I)
SUB_B1 = re.compile(r"sub[\s\-]*total\s*\(?\s*b\s*\)?\s*\(?\s*1\s*\)?(?!\d)\s*(?P<rest>.*)$", re.I)
TOTAL_ROW = re.compile(r"^\s*total\s*(?:\(\s*a\s*\+\s*b\s*\+\s*c\s*2?\s*\))?\s*(?P<rest>[\d,\s.\-]*)$", re.I)
DOMESTIC = re.compile(r"institutions?\s*\(\s*domestic\s*\)", re.I)
TABLE3 = re.compile(r"table\s*[-\u2013]?\s*iii\b|public\s+shareholder", re.I)
NEXT_LABEL = re.compile(r"^\s*(?:\(?\s*[b-z]\s*\)|[b-z]\s*[.)])\s*[A-Za-z]|^\s*sub[\s\-]*total", re.I)
ENDED = re.compile(r"(?:quarter|period|half[\s-]*year)\s+(?:end(?:ing|ed)|as\s+on)\s*(?:on)?\s*[:\-]?\s*(?P<d>[^\n]{6,30})", re.I)


@dataclass
class Reading:
    pct: Optional[float] = None            # (VIII): % of (A+B+C2); None when not kept
    shares: Optional[int] = None           # (VII)
    holders: Optional[int] = None          # (III)
    period: Optional[date] = None          # the quarter end the filing is for
    dii_subtotal: Optional[float] = None   # the filing's Sub-Total (B)(1) %
    total_shares: Optional[int] = None     # the filing's grand Total row, when found
    form: str = ""                         # "2022 format" (Institutions (Domestic)) or "pre-2022 format" (Institutions, FPIs included)
    checks: List[str] = field(default_factory=list)
    refused: Optional[str] = None          # why nothing is kept

    def checked(self) -> str:
        return "; ".join(self.checks)


def _int(tok: str) -> Optional[int]:
    if tok == "-":
        return 0
    if "." in tok:
        return None
    return int(tok.replace(",", ""))


def _float(tok: str) -> float:
    return 0.0 if tok == "-" else float(tok.replace(",", ""))


def numbers(text: str) -> List[str]:
    """The numeric cells of a row's text, in order: Indian groupings (1,23,45,678), decimals (8.30) and nil dashes ("-")."""
    return NUM.findall(text or "")


def split_row(tokens: Sequence[str]) -> Tuple[List[int], Optional[float], bool]:
    """(the integers before the first decimal, that decimal, nil row). A row whose every cell is 0 or "-" is nil."""
    ints: List[int] = []
    for t in tokens:
        if t != "-" and "." in t:
            return ints, float(t.replace(",", "")), False
        v = _int(t)
        if v is not None:
            ints.append(v)
    nil = bool(tokens) and all(t == "-" or _float(t) == 0 for t in tokens)
    return ints, None, nil


def quarter_end(text: str) -> Optional[date]:
    """A quarter end written as 30-09-2026, 30/09/2026, 30-Sep-2026, 30 September 2026, September 30, 2026 or 2026-09-30; None otherwise."""
    s = (text or "").strip()
    y = mo = d = None
    m = re.search(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", s)
    if m:
        y, mo, d = int(m[1]), int(m[2]), int(m[3])
    if y is None:
        m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?[\s\-/.]+(\d{1,2}|[A-Za-z]{3,9})\.?,?[\s\-/.]+(\d{4})\b", s)
        if m:
            d, y = int(m[1]), int(m[3])
            mo = int(m[2]) if m[2].isdigit() else MONTHS.get(m[2][:3].lower())
    if y is None:
        m = re.search(r"\b([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", s)
        if m:
            mo, d, y = MONTHS.get(m[1][:3].lower()), int(m[2]), int(m[3])
    if not (y and mo and d) or QUARTER_DAY.get(mo) != d:
        return None
    return date(y, mo, d)


def period_of(text: str) -> Optional[date]:
    """The quarter end the pattern says it is for ("Quarter ending : 30-09-2026", "for the quarter ended September 30, 2026")."""
    for m in ENDED.finditer(text or ""):
        q = quarter_end(m["d"])
        if q:
            return q
    return None


def _row_after(lines: List[str], i: int, rest: str) -> List[str]:
    """The numeric cells of the row whose label is on line i: on the same line, or on the next lines when the PDF put the cells below the
    label (at most three lines, never past the next category's label)."""
    toks = numbers(rest)
    j = i + 1
    while len(toks) < 6 and j < len(lines) and j <= i + 3 and not NEXT_LABEL.match(lines[j]) and not MF_ROW.match(lines[j]):
        toks += numbers(lines[j])
        j += 1
    return toks


def read(text: str) -> Reading:
    """The Mutual Funds line of a shareholding pattern's text, checked (see the module note)."""
    out = Reading()
    lines = [ln for ln in (text or "").replace("\r", "\n").split("\n")]
    if len((text or "").split()) < 20:
        out.refused = "no text (a scanned file)"
        return out
    out.period = period_of(text)
    start = next((i for i, ln in enumerate(lines) if TABLE3.search(ln)), 0)
    out.form = "2022 format" if DOMESTIC.search(text) else "pre-2022 format"
    # the grand total, for the cross-check (Table I's "Total" row: its largest figure is the total shares held)
    for ln in lines:
        m = TOTAL_ROW.match(ln)
        if m:
            toks = numbers(m["rest"])
            ints = [v for v in (_int(t) for t in toks) if v]
            if ints and any(t in ("100", "100.0", "100.00") for t in toks):
                out.total_shares = max(ints)
                break
    for i in range(start, len(lines)):
        m = SUB_B1.search(lines[i])
        if m:
            _, p, nil = split_row(_row_after(lines, i, m["rest"]))
            out.dii_subtotal = 0.0 if nil else p
            break
    hit = None
    for i in range(start, len(lines)):
        m = MF_ROW.match(lines[i])
        if m and (numbers(m["rest"]) or (i + 1 < len(lines) and numbers(lines[i + 1]))):
            hit = (i, m["rest"])
            break
    if hit is None:
        out.refused = "the pattern shows no Mutual Funds line"
        return out
    toks = _row_after(lines, *hit)
    ints, pct, nil = split_row(toks)
    if nil:
        out.pct, out.shares, out.holders = 0.0, 0, 0
        out.checks.append("the Mutual Funds row is nil in the filing (every cell 0 or -)")
    elif pct is None:
        out.refused = "the Mutual Funds row has no shareholding % (the column could not be told apart)"
        return out
    else:
        if len(ints) < 2:
            out.refused = "the Mutual Funds row has too few cells to check"
            return out
        out.pct, out.holders, out.shares = round(pct, 2), ints[0], ints[-1]
        if len(ints) >= 5:
            iv, v, vi, vii = ints[1], ints[2], ints[3], ints[4]
            if iv + v + vi != vii:
                out.refused = f"the row's own sum does not agree: {iv:,} + {v:,} + {vi:,} is not {vii:,}"
                out.pct = None
                return out
            out.shares = vii
            out.checks.append(f"row sum: {iv:,} + {v:,} + {vi:,} = {vii:,} shares")
        else:
            out.checks.append(f"{out.shares:,} shares (nil cells left blank in the filing)")
        if not 0 <= out.pct <= 100:
            out.refused = f"a shareholding of {out.pct}% is not possible"
            out.pct = None
            return out
    if out.dii_subtotal is not None:
        if out.pct is not None and out.pct > out.dii_subtotal + 0.01:
            out.refused = f"Mutual Funds {out.pct}% is above the filing's own Sub-Total (B)(1) {out.dii_subtotal}%"
            out.pct = None
            return out
        within = "Institutions (Domestic)" if out.form == "2022 format" else "Institutions (FPIs included in this older format)"
        out.checks.append(f"within the filing's Sub-Total (B)(1) {within} {out.dii_subtotal}%")
    if out.total_shares and out.shares is not None:
        calc = out.shares / out.total_shares * 100
        if abs(calc - out.pct) > 0.02:
            out.refused = f"{out.shares:,} of {out.total_shares:,} shares is {calc:.2f}%, not the filed {out.pct}%"
            out.pct = None
            return out
        out.checks.append(f"{out.shares:,} of {out.total_shares:,} shares = {calc:.2f}%")
    return out


class _Rows(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows: List[List[str]] = []
        self._row: Optional[List[str]] = None
        self._cell: Optional[List[str]] = None
        self.loose: List[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._row is not None and self._cell is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)
        elif data.strip():
            self.loose.append(" ".join(data.split()))


def html_lines(html: str) -> str:
    """An HTML shareholding-pattern view (a table per statement) as text: one line per table row, cells joined by spaces (an empty cell is
    dropped, as a nil cell is in a PDF's text), plus the text outside tables (the quarter end)."""
    p = _Rows()
    p.feed(html or "")
    p.close()
    rows = [" ".join(c for c in r if c) for r in p.rows]
    return "\n".join([*p.loose, *rows])
