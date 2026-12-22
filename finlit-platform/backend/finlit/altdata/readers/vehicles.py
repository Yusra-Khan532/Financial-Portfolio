"""Vehicle registrations from FADA's monthly "Vehicle Retail Data" release (FADA compiles it from VAHAN's registrations).

The release's snapshot gives each category's units for the month (two-wheelers, passenger vehicles, commercial vehicles, three-wheelers,
tractors, wheeled construction equipment) and the total; some months give the same as a bullet line ("2W: 18,44,947 | +7.54% - PV: ...").
Kept only when the six categories add up to the total exactly.

Task #893: the release's maker-wise tables ("<class> OEM <Mon'YY>", read by A12b's own parser, finlit/unlisted/readers/fada.py oem_tables) give
each LISTED maker's retail units and market share for the month (the reviewed table finlit/altdata/makers.py), and the tractors' growth on last
year is kept when the tractor table agrees with it. A maker table is kept only when every row's share is its units over the table's Total, the
Total equals the snapshot's category and the table is for the release's month; a share FADA does not print is never computed, and a figure FADA
does not give is not stored (never 0)."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Dict, List, Optional, Sequence, Tuple
from urllib.parse import quote, urljoin

from ..store import Point
from . import INDIAN, mon, num

FAMILY = "vehicles"
LIST = "https://www.fada.in/press-release-list.php"
VAHAN = "https://vahan.parivahan.gov.in/vahan4dashboard/"
# A monthly retail release, never a festive-period or provisional one (those cover days, not a month).
RELEASE = re.compile(r"vehicle\s*retail\s*data|press[_\s]*release[_\s]*(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[_\s]*'?\d{2}", re.I)
NOT_MONTHLY = re.compile(r"festive|navratri|provisional|days", re.I)
CATS = (("veh_2w", r"Two[-\s]?Wheelers?|2W"), ("veh_pv", r"Passenger\s+Vehicles?|PV"), ("veh_cv", r"Commercial\s+Vehicles?|CV"),
        ("veh_3w", r"Three[-\s]?Wheelers?|3W"), ("veh_tractor", r"Tractors?|Trac"), ("veh_ce", r"(?:Wheeled\s+)?CE|Construction\s+Equipment"))


def links_in(html: str, base: str = LIST) -> List[str]:
    """FADA's monthly retail releases on its press-release list, newest first, as the list orders them."""
    out = []
    for m in re.finditer(r"href=[\"']([^\"']+\.pdf)[\"']", html or "", re.I):
        raw = m.group(1)
        name = raw.rsplit("/", 1)[-1]
        if RELEASE.search(name) and not NOT_MONTHLY.search(name):
            u = urljoin(base, quote(raw, safe="/:%'"))
            if u not in out:
                out.append(u)
    return out


def month_of(text: str) -> Optional[date]:
    m = re.search(r"retail\s+data\s+for\s+([A-Za-z]{3,9})\s*['’`]?\s*(\d{2,4})", text, re.I)
    if not m or not mon(m.group(1)):
        return None
    y = int(m.group(2))
    return date(y + 2000 if y < 100 else y, mon(m.group(1)), 1)


def published_of(text: str) -> Optional[date]:
    """The release's own date ("07th December'26, New Delhi"), or None."""
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})\s*['’`]\s*(\d{2}),\s*New\s+Delhi", text or "")
    if not m or not mon(m.group(2)):
        return None
    try:
        return date(2000 + int(m.group(3)), mon(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


def tractor_growth(text: str) -> Optional[float]:
    """The tractors' growth on last year as the release states it: the snapshot's YoY column (its header names YoY before MoM) or the bullet
    line ("Tractors: 83,092 | +11.17%", "Tractors: 78,226 (−39.68%)")."""
    pct = r"([+\-−–]?\s*\d+(?:\.\d+)?)\s*%"
    snap = re.search(r"Retail\s+Snapshot(.*?)Source:", text, re.I | re.S)
    if snap and re.search(r"Units\s+YoY\s*%\s+MoM", snap.group(1), re.I):
        m = re.search(rf"^\s*Tractors?\s+(?:{INDIAN})\s+{pct}", snap.group(1), re.I | re.M)
    else:
        m = re.search(rf"Tractors?\s*:\s*(?:{INDIAN})\s*[|(]\s*{pct}", text, re.I)
    if not m:
        return None
    return float(re.sub(r"\s", "", m.group(1)).replace("−", "-").replace("–", "-"))


def _units(text: str, label: str) -> Optional[float]:
    m = re.search(rf"^\s*(?:{label})\s*[:|]?\s*({INDIAN})\b", text, re.I | re.M)
    return num(m.group(1)) if m else None


def parse(pages: Sequence[str], link: str, published: Optional[date] = None) -> tuple:
    """(points, None) or ([], the reason), from the release's first pages."""
    text = "\n".join(pages[:3])
    month = month_of(text)
    if month is None:
        return [], "the release's month (Vehicle Retail Data for <month>) was not found"
    snap = re.search(r"Retail\s+Snapshot(.*?)Source:", text, re.I | re.S)
    vals = {}
    if snap:
        body = snap.group(1)
        for key, label in CATS:
            v = _units(body, label)
            if v is not None:
                vals[key] = v
        total = _units(body, r"Total")
    else:                                    # the bullet form: "Overall Retail: 25,31,067 units" and "2W: 18,44,947 | ..."
        t = re.search(rf"Overall\s+Retail\s*:\s*({INDIAN})", text, re.I)
        total = num(t.group(1)) if t else None
        for key, label in CATS:
            m = re.search(rf"(?<![A-Za-z])(?:{label})\s*:\s*({INDIAN})", text)
            if m:
                vals[key] = num(m.group(1))
    if total is None or len(vals) != len(CATS):
        return [], f"the snapshot was not read whole ({len(vals)} of {len(CATS)} categories, total {'found' if total else 'missing'})"
    if sum(vals.values()) != total:
        return [], f"the categories ({sum(vals.values()):,.0f}) do not add up to the total ({total:,.0f})"
    chk = "the six categories add up to the total"
    published = published or published_of(text)
    pts = [Point(k, month, v, link, published, chk) for k, v in vals.items()]
    pts.append(Point("veh_total", month, total, link, published, chk))
    return pts, None


def _group_parts(rows: list, i: int) -> Optional[List[str]]:
    """The rows after row i that add up to it (FADA's group line printed above its companies), or None."""
    want, got = rows[i][1], Decimal(0)
    for j in range(i + 1, len(rows)):
        if rows[j][1] is None:
            continue
        got += rows[j][1]
        if got == want:
            return [r[0] for r in rows[i + 1:j + 1]]
        if got > want:
            return None
    return None


def makers(pages: Sequence[str], link: str, month: date, cats: Dict[str, float], published: Optional[date] = None,
           known: Sequence[str] = ()) -> Tuple[List[Point], List[str], Optional[float]]:
    """Task #893. (the listed makers' points, notes, the tractor table's growth on last year in % or None) from the release's maker-wise tables,
    each table checked against the snapshot's category totals (`cats`: series key -> units). `known`: names (matching form) the unlisted
    register reads, so only names in no list are reported as new."""
    from ...unlisted.readers.fada import oem_tables
    from ...unlisted.store import norm
    from ..makers import CLASS_TOTAL, NOT_MAPPED, by_row

    label, tables, refused = oem_tables(list(pages))
    notes = [f"maker table refused: {r}" for r in refused]
    if label is None:
        return [], notes + ["no maker-wise table in the release"], None
    table_month = date(tables[0].year, tables[0].month, 1) if tables else None
    if table_month and table_month != month:
        return [], notes + [f"the maker tables are for {table_month:%b %Y}, the release for {month:%b %Y}"], None
    rows_of = by_row()
    skip = {norm(n) for n in NOT_MAPPED} | set(known)
    pts: List[Point] = []
    new: List[str] = []
    growth = None
    for t in tables:
        snap = cats.get(CLASS_TOTAL[t.cls])
        if snap is None or Decimal(str(int(snap))) != t.total:
            notes.append(f"{t.head}: its Total ({t.total:,}) is not the snapshot's {t.words}s ({snap:,.0f}); not read" if snap is not None
                         else f"{t.head}: no snapshot total to check it against; not read")
            continue
        base = (f"FADA, {t.head}, page {t.page}: every row's share is its units over the Total ({t.total:,}), which equals the snapshot's "
                f"{t.words}s")
        if t.cls == "tractor" and t.total_last:
            growth = float(((t.total / t.total_last - 1) * 100))
        taken = set()
        for i, (name, units, share, line, _) in enumerate(t.rows):
            mk = rows_of.get((t.cls, norm(name)))
            if mk is None:
                if not name.lower().startswith("others") and norm(name) not in skip:
                    new.append(name)
                continue
            if mk.slug in taken:
                continue                     # printed twice: the first row (FADA's group line) was read
            taken.add(mk.slug)
            again = [r for r in t.rows[i + 1:] if norm(r[0]) == norm(name)]
            chk = f'{base}; the row: "{line}"'
            if again:
                parts = _group_parts(t.rows, i)
                if parts is None:
                    notes.append(f"{t.head}: {name} is printed twice and the rows after its first do not add up to it; not read")
                    continue
                chk += f"; FADA's group line, the sum of: {', '.join(parts)}"
            if units is None:
                notes.append(f"{t.head}: {name}: units not given (FADA prints '-'); nothing stored")
                continue
            pts.append(Point(mk.units_key, month, float(units), link, published, chk[:900]))
            pts.append(Point(mk.share_key, month, float(share), link, published, chk[:900]))
        missing = [m.name for m in rows_of.values() if m.cls == t.cls and m.slug not in taken]
        if missing:
            notes.append(f"{t.head}: not given this month: {', '.join(missing)}")
    if new:
        notes.append("names in FADA's maker tables not in the reviewed table (finlit/altdata/makers.py) or the unlisted register: "
                     + ", ".join(dict.fromkeys(new)))
    return pts, notes, growth


def read_release(pages: Sequence[str], link: str, known: Sequence[str] = ()) -> tuple:
    """Task #893: the whole release. (points, None, notes) or ([], the reason, None): the snapshot (parse), then the listed makers' tables and the
    tractors' growth on last year, which is kept only when the tractor table's own growth (its Total against last year's) agrees with it within
    the two-decimal rounding."""
    pts, bad = parse(pages, link)
    if bad:
        return [], bad, None
    month = pts[0].month
    published = pts[0].published
    cats = {p.series: p.value for p in pts}
    mk, notes, table_growth = makers(pages, link, month, cats, published, known)
    stated = tractor_growth("\n".join(pages[:3]))
    if stated is None:
        notes.append("the release states no growth on last year for tractors")
    elif table_growth is None:
        notes.append("the tractors' growth on last year is kept only when FADA's tractor table confirms it; no tractor table was read")
    elif abs(stated - table_growth) > 0.0051:
        notes.append(f"the tractors' stated growth ({stated:+.2f}%) is not the tractor table's ({table_growth:+.4f}%); not kept")
    else:
        pts.append(Point("veh_tractor_yoy", month, stated, link, published,
                         f"stated in the release; the tractor table's Total against last year's gives {table_growth:+.4f}%"))
    return pts + mk, None, "; ".join(notes) or None
