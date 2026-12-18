"""The General Insurance Council's monthly flash report (family (d) of the plan's A12 list, its second route: IRDAI's own site asks every
automated reader to stay off in its robots.txt, measured 18 Dec 2026, so IRDAI is never read).

GI Council lists the reports on https://www.gicouncil.in/flash-figures/ ("flash-report-november-2026.pdf", one page, about 450 KB). The page holds
one table, "Gross Direct Premium Underwritten For & Upto <Month> <Year> (Provisional figures) (Rs. In Crs.)", one row per non-life insurer:

    <insurer>  month this year | month last year | growth % | April to month this year | last year | growth % | market share % this year | last year

in groups (General or Private Sector Insurers, Stand Alone Health Insurers, Specialised Insurers: the names vary by month), each closed by its
"Sub Total" row, then "Grand Total". The PDF's text is read in pypdf's layout mode and each number placed in its column by where it ends on
the line, the column edges measured from the report's own complete rows, so an empty cell never shifts the others.

Rules: the report's own month and year must be the file name's; a row is read only with its eight columns; each group is read only when its
insurers' month and year-to-date premiums add up to the group's own "Sub Total" (within the two-decimal rounding of its rows), otherwise the whole
group is refused. Read for each unlisted insurer the register holds: the month's gross direct premium, the year-to-date one and the year-to-date
market share, all as GI Council prints them (provisional); listed insurers are left to their own filings; a name the register does not hold is
listed as unmatched. The Grand Total becomes the insurance industry's official total (unlisted_industry_total). Measured on the September, October
and November 2026 reports: the same layout, 29 insurer rows, every group adding up.
"""
from __future__ import annotations

import hashlib
import re
import tempfile
from datetime import date
from decimal import Decimal
from typing import Dict, List, Optional, Tuple
from urllib.parse import urljoin

from ...world.adapters import robots
from ...world.adapters.base import BadAnswer
from ..store import Figure, norm
from . import Reading

LIST = "https://www.gicouncil.in/flash-figures/"
SOURCE = "General Insurance Council, flash report (provisional)"
MAX_BYTES = 5_000_000
DOC = "A-I-financial-services--insurance"
MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
NUM = r"(?:-?[\d,]+(?:\.\d+)?%?|-)"
LINE = re.compile(r"^\s*(?P<name>[A-Za-z][A-Za-z0-9&().,'\- ]*?)\s{2,}(?P<rest>" + NUM + r"(?:\s+" + NUM + r")*)\s*$")
TOKEN = re.compile(r"(?<!\S)" + NUM + r"(?!\S)")
SLACK = 6                                                    # characters a number's end may sit from its column's edge
TITLE = re.compile(r"Gross\s+Direct\s+Premium\s+Underwritten\s+For\s*&\s*Upto\s+([A-Za-z]+)\s+(\d{4})\s*\(Provisional\s+figures\)\s*\(Rs\.\s*In\s*Crs\.\)",
                   re.I)


def newest(html: str) -> Tuple[str, str]:
    """(the month label 'November 2026', the PDF's address) of the newest report GI Council lists."""
    best: Optional[Tuple[int, int, str, str]] = None
    for path, mon, year in re.findall(r'href="(/Industry%20Statistics/Flash%20Figures/Year_\d{4}/flash-report-([a-z]+)-(\d{4})\.pdf)"', html or ""):
        if mon in MONTHS:
            key = (int(year), MONTHS.index(mon) + 1, f"{mon.capitalize()} {year}", urljoin(LIST, path))
            best = key if best is None or key[:2] > best[:2] else best
    if best is None:
        raise BadAnswer("GI Council's flash figures page lists no report (the page layout may have changed)")
    return best[2], best[3]


def _month_end(year: int, month: int) -> date:
    return date.fromordinal(date(year + (month == 12), month % 12 + 1, 1).toordinal() - 1)


def _num(tok: str) -> Optional[Decimal]:
    tok = tok.strip()
    if tok == "-":
        return None
    return Decimal(tok.rstrip("%").replace(",", ""))


def parse(text: str, month: str, link: str, names: Dict[str, str], listed: Dict[str, str], digest: Optional[str] = None
          ) -> Tuple[List[Figure], List[Figure], List[str], List[str], List[str]]:
    """(insurer figures, industry totals, unmatched names, listed names, refused groups with why) from the report's text."""
    flat = re.sub(r"\s+", " ", text or "")
    m = TITLE.search(flat)
    if not m:
        raise BadAnswer("GI Council's report has no 'Gross Direct Premium Underwritten For & Upto' title in Rs. crore")
    t_month = f"{m.group(1).capitalize()} {m.group(2)}"
    if t_month != month or m.group(1).lower() not in MONTHS:
        raise BadAnswer(f"GI Council's report is for {t_month}, its file name for {month}")
    mi, year = MONTHS.index(m.group(1).lower()) + 1, int(m.group(2))
    end = _month_end(year, mi)
    fy_start = year if mi >= 4 else year - 1
    ytd = f"April {fy_start} - {m.group(1).capitalize()} {year}" if fy_start != year else f"April - {m.group(1).capitalize()} {year}"
    title = re.sub(r"\s+", " ", m.group(0))

    # Each row's numbers are placed in their columns by where they end on the line (the report right-aligns its numbers), the column edges
    # measured from this report's own complete rows: an empty cell (a new insurer has no previous year) stays empty instead of shifting the rest.
    rows_raw: List[Tuple[str, List[Tuple[int, str]], str]] = []
    for line in (text or "").splitlines():
        s = line.rstrip()
        r = LINE.match(s)
        if not r:
            continue
        toks = [(t.end() + r.start("rest"), t.group(0)) for t in TOKEN.finditer(r.group("rest"))]
        if not toks or len(toks) > 8:
            continue
        rows_raw.append((re.sub(r"\s+", " ", r.group("name")).strip(), toks, re.sub(r"\s+", " ", s).strip()))
    full = [t for _, t, _ in rows_raw if len(t) == 8]
    if len(full) < 5:
        raise BadAnswer(f"GI Council's report: {len(full)} complete rows, too few to find its columns")
    edges = [sorted(t[i][0] for t in full)[len(full) // 2] for i in range(8)]

    def place(toks: List[Tuple[int, str]]) -> Optional[List[Optional[Decimal]]]:
        cols: List[Optional[Decimal]] = [None] * 8
        used = set()
        for end_at, tok in toks:
            i = min(range(8), key=lambda k: abs(edges[k] - end_at))
            if abs(edges[i] - end_at) > SLACK or i in used:
                return None
            used.add(i)
            cols[i] = _num(tok)
        return cols

    # A group is every insurer row up to its "<group> Sub Total" row, whatever the report calls the group ("General Insurers" in November,
    # "Private Sector Insurers" in September 2026).
    groups: List[Tuple[str, List[Tuple[str, Optional[List[Optional[Decimal]]], str]], Optional[List[Optional[Decimal]]]]] = []
    pending: List[Tuple[str, Optional[List[Optional[Decimal]]], str]] = []
    grand: Optional[Tuple[List[Optional[Decimal]], str]] = None
    for name, toks, line in rows_raw:
        cols = place(toks)
        low = name.lower()
        if low == "grand total":
            if cols:
                grand = (cols, line)
        elif low.startswith("grand total"):
            continue
        elif re.search(r"sub\s*total$", low):
            groups.append((re.sub(r"\s*sub\s*total$", "", name, flags=re.I), pending, cols))
            pending = []
        else:
            pending.append((name, cols, line))

    figs: List[Figure] = []
    unmatched: List[str] = []
    seen_listed: List[str] = []
    refused: List[str] = []
    if pending:
        refused.append(f"{len(pending)} rows after the last Sub Total (not read): {', '.join(n for n, _, _ in pending[:3])}")
    if len(groups) < 2:
        raise BadAnswer(f"GI Council's report: {len(groups)} groups with a Sub Total found (the layout may have changed)")
    for g, rows, sub in groups:
        if not rows or not sub:
            refused.append(f"{g}: no rows, or its Sub Total could not be read")
            continue
        unread = [n for n, c, _ in rows if c is None]
        if unread:
            refused.append(f"{g}: the columns of {', '.join(unread)} could not be placed")
            continue
        bad = False
        for i in (0, 3):                                     # the month's and the year-to-date premium
            total = sum((c[i] or Decimal(0)) for _, c, _ in rows)  # type: ignore[index]
            if sub[i] is None or abs(total - sub[i]) > Decimal("0.01") * len(rows) + Decimal("0.01"):
                refused.append(f"{g}: the insurers add up to {total} in column {i + 1}, the Sub Total says {sub[i]}")
                bad = True
                break
        if bad:
            continue
        for name, cols, line in rows:
            key = names.get(norm(name))
            if key is None:
                (seen_listed if norm(name) in listed else unmatched).append(name)
                continue
            assert cols is not None
            quote = f"{title}: {line}"
            for i, measure, words, period, unit in (
                    (0, "gross_direct_premium_month", "Gross direct premium underwritten in the month (provisional)", t_month, "rupees crore"),
                    (3, "gross_direct_premium_ytd", "Gross direct premium underwritten, financial year to date (provisional)", ytd, "rupees crore"),
                    (6, "market_share_gdp_ytd", "Share of the non-life industry's gross direct premium, financial year to date (provisional)", ytd,
                     "percent")):
                if cols[i] is None:
                    continue
                figs.append(Figure(company=key, measure=measure, label=words, period=period, period_end=end, value=cols[i], unit=unit,
                                   source_kind="industry_body", source_name=SOURCE, link=link, page=1, quote=quote, reader="gic", source_sha=digest))
    totals: List[Figure] = []
    if grand and grand[0][0] is not None and grand[0][3] is not None:
        for i, measure, words, period in ((0, "non_life_gross_direct_premium_month", "Non-life insurers' gross direct premium in the month "
                                           "(all insurers, provisional)", t_month),
                                          (3, "non_life_gross_direct_premium_ytd", "Non-life insurers' gross direct premium, financial year to "
                                           "date (all insurers, provisional)", ytd)):
            totals.append(Figure(company="industry-total", measure=measure, label=words, period=period, period_end=end, value=grand[0][i],
                                 unit="rupees crore", source_kind="industry_body", source_name=SOURCE, link=link, page=1,
                                 quote=f"{title}: {grand[1]}", reader="gic", source_sha=digest))
    return figs, totals, list(dict.fromkeys(unmatched)), list(dict.fromkeys(seen_listed)), refused


async def read(http, names: Dict[str, str], listed: Dict[str, str], last_link: Optional[str] = None) -> Reading:
    await robots.check(http, LIST)
    month, link = newest((await http.get(LIST, conditional=False)).text)
    if link == last_link:
        return Reading("gic", period=month, link=link, unchanged=True, note="the newest report is the one read last time")
    await robots.check(http, link)
    with tempfile.NamedTemporaryFile(suffix=".pdf") as fh:
        await http.download(link, fh, MAX_BYTES)
        fh.flush()
        fh.seek(0)
        h = hashlib.sha256()
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
        digest = h.hexdigest()
        import pypdf
        text = pypdf.PdfReader(fh.name).pages[0].extract_text(extraction_mode="layout")
    figs, totals, unmatched, seen_listed, refused = parse(text, month, link, names, listed, digest)
    if not figs and refused:
        raise BadAnswer(f"GI Council's {month} report: no group read ({'; '.join(refused)})")
    return Reading("gic", period=month, link=link, sha=digest, figures=figs, totals=[(DOC, t) for t in totals], unmatched=unmatched,
                   listed=seen_listed, note="; ".join(refused), partial=bool(refused))
