"""FADA's monthly vehicle retail release (family (f) of the plan's A12 list; SIAM's maker-wise detail is sold by subscription and never read).

FADA (the Federation of Automobile Dealers Associations) lists its press releases on https://www.fada.in/ and publishes each month's retail data
as a PDF (November 2026: 13 pages, about 740 KB, released 7 Dec 2026), gathered with the Ministry of Road Transport & Highways from the RTOs
(Vahan). Its last pages hold one maker-wise table per vehicle class, "<class> OEM <Mon'YY>":

    <maker>  units this month | market share % | units the same month last year | market share %   ...   Total

Rules: the newest release is the first retail-data PDF on the home page (not a festive-period or event release); it is downloaded only when it is
not the one read last time. A table is read only when its Total row is found, and every row's printed market share is its units over the Total
(within the two-decimal rounding); a table that fails is refused whole. Group rows ("SKODA AUTO VOLKSWAGEN GROUP" above its companies) are rows
like any other and are only read when the register names them; a name printed twice in one table ("VE COMMERCIAL VEHICLES LTD", the group line
and then a division) is read from its first row, the company's total. Read for each unlisted maker the register holds: the month's retail units and
market share of its class, as FADA prints them; listed makers are left to their own filings. Each class's Total becomes its industry's
official total (unlisted_industry_total: Automobiles, or Agricultural, Commercial & Construction Vehicles). Measured on the October and November 2026 releases: the same six tables (two-wheeler,
three-wheeler, commercial vehicle, construction equipment, passenger vehicle, tractor), every row's share checking.
"""
from __future__ import annotations

import hashlib
import re
import tempfile
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Dict, List, Optional, Tuple
from urllib.parse import quote, urljoin

from ...world.adapters import robots
from ...world.adapters.base import BadAnswer
from ..store import Figure, norm
from . import Reading

HOME = "https://www.fada.in/"
SOURCE = "FADA, vehicle retail data (with MoRTH, from the RTOs)"
MAX_BYTES = 10_000_000
DOC = "A-I-automobile-and-auto-components--automobiles"
MON = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
CLASSES = {"two-wheeler": ("2w", "two-wheeler"), "three-wheeler": ("3w", "three-wheeler"), "commercial vehicle": ("cv", "commercial vehicle"),
           "wheeled - construction equipment": ("ce", "wheeled construction equipment"), "pv": ("pv", "passenger vehicle"),
           "tractor": ("tractor", "tractor")}
# The industry document each class's total belongs to (NSE: cars and two- and three-wheelers are Automobiles; commercial vehicles, tractors and
# construction vehicles are Agricultural, Commercial & Construction Vehicles).
OTHER = "A-I-capital-goods--agricultural-commercial-construction-vehicles"
CLASS_DOC = {"2w": DOC, "3w": DOC, "pv": DOC, "cv": OTHER, "ce": OTHER, "tractor": OTHER}
HEAD = re.compile(r"^\s*([A-Za-z][A-Za-z\- ]*?)\s+OEM\s+([A-Za-z]{3})'(\d{2})\b", re.M)
V = r"(?:\d{1,3}(?:,\d{2})*(?:,\d{3})|\d+|-)"
ROW = re.compile(r"^\s*(?P<name>[A-Za-z][A-Za-z0-9&().,'/\- ]*?)\s+(?P<v1>" + V + r")\s+(?P<s1>\d+(?:\.\d+)?%)\s+(?P<v2>" + V + r")\s+(?P<s2>\d+(?:\.\d+)?%)\s*$")


WRAP = re.compile(r"^[A-Z][A-Z0-9&().,/\- ]{7,}$")


def newest(html: str) -> str:
    """The newest monthly retail-data release FADA's home page links: of its press-release PDFs that are monthly retail data (not a festive-period
    or event release), the one whose file name carries the latest month ('Nov_26', 'November 2026')."""
    best: Optional[Tuple[Tuple[int, int], str]] = None
    for x in re.findall(r'href="(images/press-release/[^"]+\.pdf)"', html or ""):
        if not re.search(r"retail\s*data|press_release_[a-z]{3}_\d{2}\.pdf$", x, re.I) or \
                re.search(r"festive|navratri|days|training|centre|dussehra|diwali", x, re.I):
            continue
        m = re.search(r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[\s_'-]*(?:20)?(\d{2})(?!\d)", x, re.I)
        if not m:
            continue
        key = (2000 + int(m.group(2)), MON[m.group(1).lower()])
        if best is None or key > best[0]:
            best = (key, x)
    if best is None:
        raise BadAnswer("FADA's home page shows no monthly vehicle retail release (the page layout may have changed)")
    return urljoin(HOME, quote(best[1], safe="/'()_-.%"))


def _units(v: str) -> Optional[Decimal]:
    return None if v == "-" else Decimal(v.replace(",", ""))


@dataclass
class OemTable:
    """One maker-wise table as FADA prints it, read and checked by oem_tables (shared with alt-data's vehicles family, task #893)."""
    cls: str                     # 2w, 3w, cv, ce, pv, tractor
    words: str                   # "two-wheeler", ...
    head: str                    # "Tractor OEM Nov'26"
    page: int                    # 1-based page number
    year: int
    month: int
    rows: List[Tuple[str, Optional[Decimal], Decimal, str, Optional[Decimal]]]   # name, units, share %, the line as read, last year's units
    total: Decimal
    total_line: str
    total_last: Optional[Decimal]   # the Total row's units for the same month last year

    @property
    def period(self) -> str:
        return f"{date(self.year, self.month, 1):%B} {self.year}"

    @property
    def period_end(self) -> date:
        return date.fromordinal(date(self.year + (self.month == 12), self.month % 12 + 1, 1).toordinal() - 1)


def oem_tables(pages: List[str]) -> Tuple[Optional[str], List[OemTable], List[str]]:
    """(month 'November 2026' or None, the tables that check, refused tables with why). A table is kept only when its Total row is found and
    every row's printed market share is its units over the Total (within the two-decimal rounding); a table for another month than the first
    one found is refused."""
    tables: List[OemTable] = []
    refused: List[str] = []
    month: Optional[str] = None
    for no, text in enumerate(pages, 1):
        h = HEAD.search(text or "")
        if not h or h.group(1).strip().lower() not in CLASSES or h.group(2).lower() not in MON:
            continue
        cls, words = CLASSES[h.group(1).strip().lower()]
        mi, year = MON[h.group(2).lower()], 2000 + int(h.group(3))
        this = f"{date(year, mi, 1):%B} {year}"
        if month and this != month:
            refused.append(f"{cls}: the table is for {this}, the release for {month}")
            continue
        month = this
        rows = []
        total: Optional[Tuple[Decimal, str, Optional[Decimal]]] = None
        prev = ""
        for line in (text or "")[h.end():].splitlines():
            s = re.sub(r"\s+", " ", line).strip()
            r = ROW.match(s)
            if not r:
                prev = s if WRAP.match(s) else ""     # an upper-case line with no numbers: the first part of a maker's name that wraps
                continue
            if prev:
                s = f"{prev} {s}"
                r = ROW.match(s)
                prev = ""
                if not r:
                    continue
            if r.group("name").strip().lower() == "total":
                v = _units(r.group("v1"))
                if v:
                    total = (v, s, _units(r.group("v2")))
                break
            rows.append((r.group("name").strip(), _units(r.group("v1")), Decimal(r.group("s1").rstrip("%")), s, _units(r.group("v2"))))
        if not total or not rows:
            refused.append(f"{cls}: no Total row")
            continue
        off = [n for n, v, sh, _, _ in rows if v is not None and abs(v / total[0] * 100 - sh) > Decimal("0.006")]
        if off:
            refused.append(f"{cls}: the market share of {', '.join(off[:3])} is not its units over the Total")
            continue
        tables.append(OemTable(cls, words, f"{h.group(1).strip()} OEM {h.group(2)}'{h.group(3)}", no, year, mi, rows, total[0], total[1], total[2]))
    return month, tables, refused


def parse(pages: List[str], link: str, names: Dict[str, str], listed: Dict[str, str], digest: Optional[str] = None
          ) -> Tuple[str, List[Figure], List[Figure], List[str], List[str], List[str]]:
    """(month 'November 2026', figures, class totals, unmatched names, listed names, refused tables with why) from the release's page texts."""
    figs: List[Figure] = []
    totals: List[Figure] = []
    unmatched: List[str] = []
    seen_listed: List[str] = []
    month, tables, refused = oem_tables(pages)
    for t in tables:
        cls, words, this, end, no, label_head = t.cls, t.words, t.period, t.period_end, t.page, t.head
        taken = set()
        for name, v, sh, line, _ in t.rows:
            if v is None:
                continue
            key = names.get(norm(name))
            if key is not None and key in taken:
                continue                 # a name printed twice: its first row is the group line (the company's total), the next a division of it
            if key is not None:
                taken.add(key)
            if key is None:
                if not name.lower().startswith("others"):
                    (seen_listed if norm(name) in listed else unmatched).append(name)
                continue
            quote_ = f"FADA vehicle retail data, {label_head}: {line}"
            figs.append(Figure(company=key, measure=f"retail_units_{cls}", label=f"Retail registrations, {words}s (FADA, from the RTOs)",
                               period=this, period_end=end, value=v, unit="vehicles", source_kind="industry_body", source_name=SOURCE,
                               link=link, page=no, quote=quote_, reader="fada", source_sha=digest))
            figs.append(Figure(company=key, measure=f"retail_share_{cls}", label=f"Share of {words} retail registrations (FADA)",
                               period=this, period_end=end, value=sh, unit="percent", source_kind="industry_body", source_name=SOURCE,
                               link=link, page=no, quote=quote_, reader="fada", source_sha=digest))
        totals.append(Figure(company="industry-total", measure=f"retail_units_{cls}_all", label=f"Retail registrations, all {words}s (FADA)",
                             period=this, period_end=end, value=t.total, unit="vehicles", source_kind="industry_body", source_name=SOURCE,
                             link=link, page=no, quote=f"FADA vehicle retail data, {label_head}: {t.total_line}", reader="fada", source_sha=digest))
    if month is None:
        raise BadAnswer("FADA's release has no maker-wise (OEM) table")
    return month, figs, totals, list(dict.fromkeys(unmatched)), list(dict.fromkeys(seen_listed)), refused


async def read(http, names: Dict[str, str], listed: Dict[str, str], last_link: Optional[str] = None) -> Reading:
    await robots.check(http, HOME)
    link = newest((await http.get(HOME, conditional=False)).text)
    if link == last_link:
        return Reading("fada", link=link, unchanged=True, note="the newest release is the one read last time")
    await robots.check(http, link)
    import pypdf
    with tempfile.NamedTemporaryFile(suffix=".pdf") as fh:
        await http.download(link, fh, MAX_BYTES)
        fh.flush()
        fh.seek(0)
        hsh = hashlib.sha256()
        for chunk in iter(lambda: fh.read(65536), b""):
            hsh.update(chunk)
        reader = pypdf.PdfReader(fh.name)
        pages = [reader.pages[i].extract_text() or "" for i in range(len(reader.pages))]
    month, figs, totals, unmatched, seen_listed, refused = parse(pages, link, names, listed, hsh.hexdigest())
    if not figs and refused:
        raise BadAnswer(f"FADA's {month} release: no table read ({'; '.join(refused)})")
    return Reading("fada", period=month, link=link, sha=hsh.hexdigest(), figures=figs, totals=[(CLASS_DOC[t.measure.split('_')[2]], t) for t in totals], unmatched=unmatched,
                   listed=seen_listed, note="; ".join(refused), partial=bool(refused))
