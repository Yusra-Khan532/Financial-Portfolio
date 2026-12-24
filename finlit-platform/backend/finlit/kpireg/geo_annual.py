"""Task #889 (UPGRADE-PLAN.md section 3 point 5; the 20 Dec run's gap M6 Q11): a company's revenue by geography from its annual report, read by
rules (no model), for the companies whose quarterly results print their segments by business (kpireg/segments.py reads those).

Ind AS 108 (paragraph 33) makes every company give, once a year in its financial statements, its revenue from external customers by geography
(India and outside, or by region) whatever it manages its business by: the entity-wide disclosure, headed "Information about geographical areas"
or "Geographic information". So one annual report gives two full years of the company's geography mix.

How a region is kept (each step tested, tests/test_company_mix_889_annual.py):
- the note is found by its heading; its two year columns are read from the lines just under it (two dates, "March 31, 2026" and "March 31,
  2025", "31.03.2026" ...), else the note is not read (counted, never guessed);
- only the revenue block is read: the rows under the heading or under a "Revenue" line, until the block's "Total" line; a block of non-current
  assets (the same note prints them by geography too) is never read as revenue;
- each row is a place (India, North America, Europe, Rest of the world, Outside India ...) with exactly two figures; a block whose names are
  mostly not places is not a geography;
- the regions must add up to the printed total, each year (the rounding of the printed figures); at least two regions; no negative revenue;
- the unit is read from the page ("Rs crore", "Rs lakh", "Rs million"); the share of each region never needs it;
- consolidated is kept over standalone for the same year (the annual report prints both notes).
Pure functions: no database, no network.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .bank_results import header_dates
from .segments import PLACE, _basis, _close, _joined, _split, unit_of

READER = "geography-annual-2"     # 2 (24 Dec 2026): year dates split over two lines ("March 31, March 31," above "2026 2025")
KIND_DOC = "Annual report"
# the pages the job takes out of the database for this reader (the rest of a 300-page annual report never leaves it)
PAGES = r"geograph|secondary\s+segment|entity[- ]wide"
HEADING = re.compile(r"information\s+(?:about|on|regarding|in\s+respect\s+of)\s+(?:the\s+)?(?:major\s+)?geograph|"
                     r"geographic(?:al)?\s+(?:information|areas?|segments?|break-?up|breakdown|disclosures?|revenue)|"
                     r"entity[-\s]wide\s+disclosures?|revenues?\s+(?:from\s+external\s+customers\s+)?by\s+geograph|secondary\s+segment", re.I)
_REVENUE = re.compile(r"\b(?:revenues?|income\s+from\s+operations|sales|turnover)\b", re.I)
_TOTAL = re.compile(r"^\s*(?:\(?[a-z0-9ivx]{1,3}[.)]\s*)?(?:total|grand\s+total|total\s+revenues?)\b", re.I)
_STOP = re.compile(r"non[-\s]?current\s+assets|\bassets\b|capital\s+expenditure|segment\s+assets|property,\s+plant", re.I)
_WINDOW = 14          # the lines under the heading the year columns are read from


_MONTHS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
                                        "november", "december"), 1)}
_DAY_MONTH = re.compile(r"\b(?:(january|february|march|april|may|june|july|august|september|october|november|december)\s+(\d{1,2})(?:st|nd|rd|th)?"
                        r"|(\d{1,2})(?:st|nd|rd|th)?\s+(january|february|march|april|may|june|july|august|september|october|november|december))\b",
                        re.I)


def _split_years(text: str) -> List[date]:
    """Dates split over two lines: a line of day-months ("March 31, March 31,") and, on the next line, as many years ("2026 2025"). Pure."""
    lines = [ln for ln in (text or "").splitlines() if ln.strip()]
    for a, b in zip(lines, lines[1:]):
        dms = _DAY_MONTH.findall(a)
        years = re.findall(r"\b(20\d{2})\b", b)
        if len(dms) >= 2 and len(years) == len(dms) and not re.search(r"\b20\d{2}\b", a):
            out = []
            for (m1, d1, d2, m2), y in zip(dms, years):
                try:
                    out.append(date(int(y), _MONTHS[(m1 or m2).lower()], int(d1 or d2)))
                except ValueError:
                    return []
            return out
    return []


def _years(text: str) -> Optional[List[date]]:
    """The note's two year columns, newest first as printed: two distinct year-end dates, also when split over two lines. Pure."""
    seen: List[date] = []
    for d in _split_years(text) or [d for _, d in header_dates(text)]:   # split first: the date reader takes "31, March" for a year
        if d not in seen:
            seen.append(d)
    if len(seen) < 2 or seen[0] == seen[1]:
        return None
    return seen[:2]


def read(pages: Sequence[Any], filed: Optional[date] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """The revenue by geography of one annual report: (rows, checks). A row has the shape of kpireg/segments.py's (kind "geography", annual,
    period "FY26"): {kind, segment, period, period_end, revenue, unit, revenue_cr, share, basis, total_basis, page, quote, annual}. Pure: tested."""
    checks: Dict[str, int] = {}

    def drop(why: str, n: int = 1) -> None:
        checks[why] = checks.get(why, 0) + n

    chosen: Dict[date, Tuple[str, List[Dict[str, Any]]]] = {}
    for n, page in enumerate((str(p or "") for p in pages), 1):
        if not HEADING.search(page):
            continue
        lines = _joined(page)
        for h, ln in enumerate(lines):
            if not HEADING.search(ln):
                continue
            years = _years("\n".join(lines[h:h + _WINDOW]))
            if years is None:
                drop("no year columns")
                continue
            in_rev = bool(_REVENUE.search(ln))
            regions: List[Tuple[str, List[Optional[float]], str]] = []
            total: Optional[List[Optional[float]]] = None
            others = 0
            for row in lines[h + 1:]:
                if HEADING.search(row):
                    break
                if _STOP.search(row) and not _REVENUE.search(row):
                    break
                label, vals = _split(row, 2)
                if vals is None:
                    if _REVENUE.search(row):
                        in_rev = True                        # "Revenue from external customers": the block opens
                    continue
                if _TOTAL.match(row):
                    if regions:
                        total = vals
                        break
                    continue
                if not label or not re.search(r"[A-Za-z]{2,}", label):
                    continue
                if not PLACE.search(label):
                    if _REVENUE.search(label):
                        in_rev = True                        # the block's own total printed first ("Revenue from operations 67,000 62,000")
                        continue
                    if in_rev:
                        others += 1
                    continue
                if in_rev or not regions:
                    in_rev = True
                    regions.append((label[:80], vals, row))
            if not regions and not others:
                continue                                      # a heading with no table under it (a cross-reference)
            if others > len(regions):
                drop("not a geography")
                continue
            if len(regions) < 2:
                drop("one region")
                continue
            if total is None:
                drop("no total line")
                continue
            basis = _basis(page[:max(page.find(ln[:30]), 0) + 200] or page)
            unit, factor = unit_of(page)
            for i, end in enumerate(years):
                if filed and end > filed:
                    drop("a year after the filing")
                    continue
                vals_i = [v[i] for _, v, _ in regions]
                if any(v is not None and v < 0 for v in vals_i):
                    drop("negative revenue")
                    continue
                printed = [v for v in vals_i if v is not None]
                if len(printed) < 2:
                    continue
                ssum = sum(printed)
                if total[i] is None or not _close(ssum, total[i]):
                    drop("regions do not add to the total")
                    continue
                if ssum <= 0:
                    continue
                rows = [{"kind": "geography", "segment": name, "period": f"FY{end.year % 100:02d}", "period_end": end, "revenue": v[i],
                         "unit": unit, "revenue_cr": round(v[i] * factor, 4) if factor else None, "share": round(100.0 * v[i] / ssum, 2),
                         "basis": basis, "total_basis": "regions add to the printed total", "page": n, "quote": line[:300], "annual": True}
                        for name, v, line in regions if v[i] is not None]
                cur = chosen.get(end)
                if cur is None or (cur[0] == "standalone" and basis == "consolidated"):
                    chosen[end] = (basis, rows)
    out = [r for _, rows in chosen.values() for r in rows]
    return sorted(out, key=lambda r: (r["period_end"], -r["share"])), checks

