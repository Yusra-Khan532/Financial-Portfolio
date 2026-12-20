"""Vehicle registrations from FADA's monthly "Vehicle Retail Data" release (FADA compiles it from VAHAN's registrations).

The release's snapshot gives each category's units for the month (two-wheelers, passenger vehicles, commercial vehicles, three-wheelers,
tractors, wheeled construction equipment) and the total; some months give the same as a bullet line ("2W: 18,44,947 | +7.54% - PV: ...").
Kept only when the six categories add up to the total exactly."""

from __future__ import annotations

import re
from datetime import date
from typing import List, Optional, Sequence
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
    pts = [Point(k, month, v, link, published, chk) for k, v in vals.items()]
    pts.append(Point("veh_total", month, total, link, published, chk))
    return pts, None
