"""Task #889 (UPGRADE-PLAN.md section 3 point 5): a company's revenue mix by segment and by geography, read by rules (no model) from its own
quarterly results filing.

SEBI's listing rules (Reg 33) make every listed company with more than one reportable segment (Ind AS 108) print its segment revenue each quarter,
in the same column shape as its results table: the quarter, the previous quarter, the same quarter a year ago; then the half year or nine months
of this year and last year; then the last full year. A segment is what the company's management reviews it by: a business vertical (TCS:
banking and financial services, consumer business, ...), a business (HCLTech: IT and business services, engineering, software) or a geography
(Wipro: Americas 1, Americas 2, Europe, APMEA). So one filing gives three quarters of a company's mix, and the full year when printed.

How a segment row is kept (each step tested, tests/test_company_mix_889.py):
- the table is found by its "Segment revenue" heading; its column dates are read from the head above it (on the page, or on an earlier page when
  the table runs over) and must make the results table's shape, else the table is not read (counted, never guessed);
- every row after the heading is one segment: a label and exactly one figure per column ("-" and "NIL" count as a column with no figure), until
  the first line that closes the block (the total, inter-segment revenue, revenue from operations, segment results);
- the segments must add up: to the block's total, or to revenue from operations once inter-segment revenue is taken off; a block without either
  line is kept only when it has a line closing it, and its shares are then shares of the sum of the segments (said in the basis);
- at least two segments (one segment is not a mix); no negative revenue;
- the block is a geography when most of its segment names are places (Americas, Europe, India, Rest of the world ...), else a business mix;
- the unit is read from the page ("Rs in crore", "Rs lakh", "Rs million", "Rs thousand"); a value in crore is kept only when the unit is clear,
  and the share of each segment (its revenue / the sum of the segments) never needs the unit;
- each row keeps its page, the line it was copied from, its column's date and its basis (consolidated preferred to standalone: segments are
  managed for the group).
Pure functions: no database, no network.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .bank_results import _FIGURE_TOKEN, _label_of, columns, header_dates, tokens

READER = "segments-results-1"

_PREFIX = re.compile(r"^\s*(?:\(?(?:[a-z]|[ivx]{1,4}|\d{1,2})[.)]\s*|[•\-–—*]\s+)", re.I)
HEADING = re.compile(r"^\s*(?:\(?(?:[a-z]|[ivx]{1,4}|\d{1,2})[.)]\s*)?(?:segment(?:al)?\s+revenues?|revenue\s+by\s+(?:business\s+|operating\s+)?segments?|"
                     r"segment\s*[-–]?\s*wise\s+revenue|gross\s+segment\s+revenue)\b", re.I)
_TOTAL = re.compile(r"^\s*(?:total|gross\s+total|total\s+segment\s+revenues?|segment\s+total)\b", re.I)
_INTER = re.compile(r"^\s*(?:less\s*:?\s*)?inter[-\s]?segment(?:al)?\b", re.I)
_REVENUE = re.compile(r"^\s*(?:net\s+)?(?:revenue|income|sales)\s+from\s+operations\b|^\s*(?:net\s+)?(?:sales|revenue)\b(?!\s*by)", re.I)
_CLOSE = re.compile(r"^\s*(?:less\b|segment(?:al)?\s+(?:results?|profit|assets|liabilities|ebit)|profit\b|un-?allocabl|unallocated|"
                    r"finance\s+costs?|capital\s+employed|other\s+income|notes?\b)", re.I)
PLACE = re.compile(r"\b(?:america[s]?|north\s+america|latin\s+america|usa?|united\s+states|u\.s\.a?\.?|canada|europe(?:an)?|uk|united\s+kingdom|"
                   r"continental|india|domestic|overseas|export|international|rest\s+of\s+(?:the\s+)?world|row|asia|apac|apmea|apj|emea|mea|"
                   r"middle\s+east|africa|australia|japan|china|growth\s+markets|outside\s+india|within\s+india|gcc|saarc|anz|latam|"
                   r"south\s+east\s+asia|sea)\b", re.I)
_UNIT = (("crore", re.compile(r"\b(?:cr(?:ore)?s?)\b\.?", re.I), 1.0), ("lakh", re.compile(r"\blakhs?|lacs?\b", re.I), 0.01),
         ("million", re.compile(r"\bmn\b|\bmillions?\b", re.I), 0.1), ("thousand", re.compile(r"\bthousands?\b|'000|’000", re.I), 0.0001),
         ("billion", re.compile(r"\bbn\b|\bbillions?\b", re.I), 100.0))


def unit_of(text: str) -> Tuple[Optional[str], Optional[float]]:
    """The unit the page's amounts are printed in, and its factor to Rs crore, from the page's words ("Rs in crore", "(Rs lakh)", "Rs million");
    (None, None) when no unit or more than one is named. Pure."""
    found = {(name, f) for name, pat, f in _UNIT if pat.search(text or "")}
    return next(iter(found)) if len(found) == 1 else (None, None)


def _split(line: str, ncols: int) -> Tuple[Optional[str], Optional[List[Optional[float]]]]:
    """A segment row's label and its figures, one per column: the line's trailing figure pieces, the last `ncols` of them; a number left over at
    the label's end belongs to the label ("Americas 1"). (None, None) when there are fewer figures than columns. Pure."""
    parts = (line or "").split()
    k = len(parts)
    while k > 0 and _FIGURE_TOKEN.fullmatch(parts[k - 1]):
        k -= 1
    figs = parts[k:]
    if len(figs) < ncols:
        return None, None
    label_parts = parts[:k] + figs[:len(figs) - ncols]
    vals = tokens(" ".join(figs[len(figs) - ncols:]))
    if len(vals) != ncols:
        return None, None
    label = _PREFIX.sub("", " ".join(label_parts)).strip(" :.-–—")
    return (label or None), vals


def _joined(page: str) -> List[str]:
    """The page's lines; a label with no figure joined to the figure-only lines after it (at most four: a row whose cells the PDF put on lines of
    their own), and a label wrapped onto a second line joined to it. Pure."""
    raw = [re.sub(r"[ \t]+", " ", ln).strip() for ln in (page or "").splitlines()]
    raw = [ln for ln in raw if ln]
    out: List[str] = []
    i = 0
    while i < len(raw):
        ln = raw[i]
        has_fig = any(_FIGURE_TOKEN.fullmatch(p) for p in ln.split()[-1:])
        if not has_fig and not HEADING.search(ln):
            nxt = raw[i + 1] if i + 1 < len(raw) else ""
            if nxt and not all(_FIGURE_TOKEN.fullmatch(p) for p in nxt.split()) and re.match(r"^[a-z(&]", nxt) and \
                    any(_FIGURE_TOKEN.fullmatch(p) for p in nxt.split()[-1:]):
                ln = f"{ln} {nxt}"                           # "Banking, Financial Services" / "and Insurance 33,012 ..."
                i += 1
            k = 0
            while k < 4 and i + 1 < len(raw) and raw[i + 1].split() and all(_FIGURE_TOKEN.fullmatch(p) for p in raw[i + 1].split()):
                ln = f"{ln} {raw[i + 1]}"
                i += 1
                k += 1
        out.append(ln)
        i += 1
    return out


def _basis(head: str) -> str:
    low = (head or "").lower()
    if "consolidated" in low and "standalone" not in low:
        return "consolidated"
    if "standalone" in low and "consolidated" not in low:
        return "standalone"
    if "consolidated" in low and "standalone" in low:                # the nearer word to the table wins
        return "consolidated" if low.rfind("consolidated") > low.rfind("standalone") else "standalone"
    return "standalone"


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= max(1.0, 0.005 * max(abs(a), abs(b)))       # rounding of each printed figure


def kind_of(names: Sequence[str]) -> str:
    """'geography' when most segment names are places, else 'business'. Pure."""
    places = sum(1 for n in names if PLACE.search(n))
    return "geography" if names and places * 2 > len(names) else "business"


def read(pages: Sequence[Any], filed: Optional[date] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """The segment revenue of one results filing: (rows, checks). A row: {kind, segment, period, period_end, revenue, unit, revenue_cr, share,
    basis, page, quote, total_basis}. `checks` counts every block not read and why. Pure: tested."""
    checks: Dict[str, int] = {}

    def drop(why: str) -> None:
        checks[why] = checks.get(why, 0) + 1

    texts = [str(p or "") for p in pages]
    blocks: List[Dict[str, Any]] = []
    for n, page in enumerate(texts, 1):
        lines = _joined(page)
        for h, ln in enumerate(lines):
            if not HEADING.search(ln):
                continue
            first = page.find(ln.split()[0]) if ln.split() else 0
            at = page.find(ln[:40])
            head = page[:at if at >= 0 else first]
            cols = columns([d for _, d in header_dates(head)])
            back = n - 2
            while cols is None and back >= 0:
                head = texts[back] + "\n" + head
                cols = columns([d for _, d in header_dates(texts[back])])
                back -= 1
            if cols is None:
                drop("no column dates")
                continue
            segs: List[Tuple[str, List[Optional[float]], str]] = []
            total: Optional[List[Optional[float]]] = None
            inter: Optional[List[Optional[float]]] = None
            revenue: Optional[List[Optional[float]]] = None
            closed = False
            bad = ""
            superseded = False
            # the heading line itself may carry the first segment ("Segment Revenue a) Banking ... 33,012 ...")
            rest = HEADING.sub("", ln, count=1).strip(" :-–—")
            body = ([rest] if rest and re.search(r"[A-Za-z]", rest) else []) + lines[h + 1:]
            for row in body:
                if HEADING.search(row):
                    superseded = not segs and not closed               # "Segment wise revenue and results" / "Segment revenue": the later opens it
                    break
                low = _PREFIX.sub("", row)
                if _TOTAL.match(low):
                    _, total = _split(row, len(cols))
                    closed = True
                    continue
                if _INTER.match(low):
                    _, inter = _split(row, len(cols))
                    closed = True
                    continue
                if _REVENUE.match(low) and (segs or closed):
                    _, revenue = _split(row, len(cols))
                    closed = True
                    break
                if _CLOSE.match(low):
                    closed = True
                    break
                if closed:
                    break
                label, vals = _split(row, len(cols))
                if vals is None:
                    if any(_FIGURE_TOKEN.fullmatch(p) for p in row.split()[-1:]) and re.search(r"[A-Za-z]{3,}", row):
                        bad = "figures do not match the columns"
                        break
                    continue                                          # a sub-heading or a note line: no figures
                if not label or not re.search(r"[A-Za-z]{2,}", label):
                    continue
                segs.append((label[:80], vals, row))
            if superseded:
                continue
            if bad:
                drop(bad)
                continue
            if not closed:
                drop("block not closed")
                continue
            if len(segs) < 2:
                drop("one segment" if segs else "no segment rows")
                continue
            blocks.append({"page": n, "cols": cols, "segs": segs, "total": total, "inter": inter, "revenue": revenue, "head": head[-1500:] + " " + page[:600],
                           "unit": unit_of(head[-1500:] + " " + page)})
    chosen: Dict[Tuple[str, date, bool], Tuple[str, List[Dict[str, Any]]]] = {}
    for b in blocks:
        cols = b["cols"]
        basis = _basis(b["head"])
        names = [s for s, _, _ in b["segs"]]
        kind = kind_of(names)
        unit, factor = b["unit"]
        for i, end in enumerate(cols):
            annual = _annual(cols, i)
            if i >= 3 and not annual:
                continue                                              # the half year or nine months: not a quarter, not a year
            if filed and end > filed:
                drop("a period after the filing")
                continue
            vals = [v[i] for _, v, _ in b["segs"]]
            if any(v is not None and v < 0 for v in vals):
                drop("negative segment revenue")
                continue
            printed = [v for v in vals if v is not None]
            if len(printed) < 2:
                continue
            ssum = sum(printed)
            tb = "sum of the segments"
            t = b["total"][i] if b["total"] else None
            r = b["revenue"][i] if b["revenue"] else None
            x = b["inter"][i] if b["inter"] else None
            if t is not None:
                if not _close(ssum, t):
                    drop("segments do not add to the total")
                    continue
                tb = "segments add to the printed total"
            elif r is not None:
                if not (_close(ssum, r) or (x is not None and _close(ssum - abs(x), r))):
                    drop("segments do not add to revenue")
                    continue
                tb = "segments add to revenue from operations" + (" after inter-segment revenue" if x else "")
            if ssum <= 0:
                continue
            period = f"FY{end.year % 100:02d}" if annual else _label_of(end)
            rows = [{"kind": kind, "segment": name, "period": period, "period_end": end, "revenue": v[i], "unit": unit,
                     "revenue_cr": round(v[i] * factor, 2) if factor else None, "share": round(100.0 * v[i] / ssum, 2), "basis": basis,
                     "total_basis": tb, "page": b["page"], "quote": line[:300], "annual": annual}
                    for name, v, line in b["segs"] if v[i] is not None]
            key = (kind, end, annual)
            cur = chosen.get(key)
            if cur is None or (cur[0] == "standalone" and basis == "consolidated"):   # one block a period: the group's, else the company's
                chosen[key] = (basis, rows)
    out = [r for _, rows in chosen.values() for r in rows]
    return sorted(out, key=lambda r: (r["kind"], r["annual"], r["period_end"], -r["share"])), checks


def _annual(cols: Sequence[date], i: int) -> bool:
    """Whether column i is a full year: the last full year's column of a quarter's table, or, in a March quarter's table, this year's and last
    year's full-year pair (columns 4 and 5). Pure."""
    if cols[0].month == 3:
        return i in (3, 4) and len(cols) >= 5
    return i >= 3 and i == len(cols) - 1 and cols[i].month == 3 and (len(cols) in (4, 6))


# ---------------------------------------------------------------------------------------------------- the annual report's geography (part 2)
READER_AR = "segments-annual-1"

GEO_HEADING = re.compile(r"(?:geographical|geographic)\s+(?:information|segments?|areas?|revenue|disclosures?)|information\s+(?:about|on)\s+geographical|"
                         r"revenue\s+by\s+geograph|entity[-\s]wide\s+disclosures?|segment\s+revenue\s+by\s+geograph", re.I)
_EXTERNAL = re.compile(r"revenue\s+(?:from|by)\s+(?:external\s+)?customers|revenue\s+from\s+operations|segment\s+revenue|^\s*\(?[a-z]\)\s*revenue\b",
                       re.I)
_AR_STOP = re.compile(r"non[-\s]?current\s+assets|segment\s+assets|capital\s+expenditure|property,?\s+plant|major\s+customers?|"
                      r"information\s+about\s+major|carrying\s+amount|^\s*\(?[b-h]\)\s", re.I)
_FY_RANGE = re.compile(r"\b(20\d{2})\s*[-–/]\s*(\d{2}|20\d{2})\b")


def year_columns(head: str) -> Optional[List[date]]:
    """The two full-year columns of an annual report's note, newest first: two 31 March dates a year apart, from full dates ("March 31, 2025"),
    year ranges ("2024-25") or FY labels ("FY25"). None otherwise. Pure."""
    found = [d for _, d in header_dates(head)]
    for m in _FY_RANGE.finditer(head or ""):
        a, b = int(m.group(1)), m.group(2)
        end = int(b) if len(b) == 4 else (a // 100) * 100 + int(b)
        if end == a + 1:
            found.append(date(end, 3, 31))
    ends = []
    for d in found:
        if (d.month, d.day) == (3, 31) and d not in ends:
            ends.append(d)
    for i in range(len(ends) - 1):
        if ends[i].year - 1 == ends[i + 1].year:
            return [ends[i], ends[i + 1]]
    return None


def read_annual(pages: Sequence[Any], filed: Optional[date] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """Revenue by geography from an annual report's segment note (Ind AS 108's entity-wide disclosure: revenue from external customers by the
    customers' location), the two years it prints: (rows, checks). The block opens at a geography heading, its revenue rows follow (a label and
    exactly two figures), and it closes at its total (a line of two figures, or "Total") or at the next item (non-current assets, major
    customers). Kept only when most names are places, at least two of them, and the rows add up to the total when one is printed. The
    consolidated note is preferred. Rows carry `annual` = True and the period FYxx. Pure: tested."""
    checks: Dict[str, int] = {}

    def drop(why: str) -> None:
        checks[why] = checks.get(why, 0) + 1

    texts = [str(p or "") for p in pages]
    chosen: Dict[date, Tuple[str, List[Dict[str, Any]]]] = {}
    for n, page in enumerate(texts, 1):
        if not GEO_HEADING.search(page):
            continue
        lines = _joined(page)
        starts = [i for i, ln in enumerate(lines) if GEO_HEADING.search(ln)]
        upto = -1
        for s in starts:
            if s <= upto:
                continue                                              # a heading inside the block already read ("the geographic information ...")
            head_text = "\n".join(lines[s:s + 12])
            cols = year_columns(head_text) or year_columns(page[:3000])
            if cols is None:
                drop("no year columns")
                continue
            segs: List[Tuple[str, List[Optional[float]], str]] = []
            total: Optional[List[Optional[float]]] = None
            started = False
            last = s
            for k, ln in enumerate(lines[s + 1:s + 60], s + 1):
                last = k
                low = _PREFIX.sub("", ln)
                parts = ln.split()
                if parts and all(_FIGURE_TOKEN.fullmatch(p) for p in parts):
                    vals = tokens(ln)
                    if segs and len(vals) == 2:
                        total = vals                                   # the unlabelled total under the rows
                        break
                    continue
                if segs and (_AR_STOP.search(ln) or GEO_HEADING.search(ln)):
                    break
                if _TOTAL.match(low):
                    _, total = _split(ln, 2)
                    break
                label, vals = _split(ln, 2)
                if vals is None:
                    if _EXTERNAL.search(ln):
                        started = True
                    continue
                if not label or not re.search(r"[A-Za-z]{2,}", label) or header_dates(ln) or _FY_RANGE.search(ln):
                    continue                                          # the column head ("For the year ended March 31, 2026 ...") is no row
                if not started and not PLACE.search(label):
                    continue
                started = True
                segs.append((label[:80], vals, ln))
            if len(segs) < 2:
                drop("no geography rows" if not segs else "one geography")
                continue
            upto = last
            names = [x for x, _, _ in segs]
            if kind_of(names) != "geography":
                drop("names are not places")
                continue
            unit, factor = unit_of(page)
            basis = _basis(page[:max(1, page.find(lines[s][:30]))] or page[:1500])
            for i, end in enumerate(cols):
                if filed and end > filed:
                    drop("a period after the filing")
                    continue
                vals = [v[i] for _, v, _ in segs]
                if any(v is not None and v < 0 for v in vals):
                    drop("negative revenue")
                    continue
                printed = [v for v in vals if v is not None]
                if len(printed) < 2:
                    continue
                ssum = sum(printed)
                tb = "sum of the geographies"
                if total is not None and total[i] is not None:
                    if not _close(ssum, total[i]):
                        drop("geographies do not add to the total")
                        continue
                    tb = "geographies add to the printed total"
                if ssum <= 0:
                    continue
                rows = [{"kind": "geography", "segment": name, "period": f"FY{end.year % 100:02d}", "period_end": end, "revenue": v[i],
                         "unit": unit, "revenue_cr": round(v[i] * factor, 2) if factor else None, "share": round(100.0 * v[i] / ssum, 2),
                         "basis": basis, "total_basis": tb, "page": n, "quote": line[:300], "annual": True}
                        for name, v, line in segs if v[i] is not None]
                cur = chosen.get(end)
                if cur is None or (cur[0] == "standalone" and basis == "consolidated"):
                    chosen[end] = (basis, rows)
    out = [r for _, rows in chosen.values() for r in rows]
    return sorted(out, key=lambda r: (r["period_end"], -r["share"])), checks
