"""GST collections from the GST Network's monthly release ("GST Gross and Net Collections as on <date>", amounts in Rs crore).

The release's own sums are checked before anything is kept: gross domestic + gross imports = total gross; CGST + SGST + IGST = total gross;
total gross - total refund = total net (each within 2 crore of rounding). The month is the one the release is "as on", and its table's column
heading must name the same month."""

from __future__ import annotations

import re
from datetime import date
from typing import List, Optional, Sequence
from urllib.parse import urljoin

from ..store import Point
from . import INDIAN, mon, num

FAMILY = "gst"
NEWS = "https://www.gst.gov.in/newsandupdates"
# The GST portal's news list as its own page loads it (JSON): each month's "Gross and Net GST revenue collections for the month of <Month>,
# <year>" item carries the release file's link, so each release is found by itself (route 1).
NEWS_API = "https://www.gst.gov.in/fomessage/newsupdates"
RELEASE_TITLE = re.compile(r"gst\s+revenue\s+collections?\s+for\s+the\s+month\s+of\s+([A-Za-z]+)\s*,?\s*(\d{4})", re.I)
FILE_HOST = "tutorial.gst.gov.in"
LINK = re.compile(r"href=[\"']([^\"']*tutorial\.gst\.gov\.in/downloads/news/[^\"']+\.pdf)[\"']", re.I)
WORDS = re.compile(r"gst.*(revenue|collection|data)|(revenue|collection|data).*gst", re.I)
SLACK = 2.0


def links_in(html: str, base: str = NEWS) -> List[str]:
    """The release files the GST portal's news page links (tutorial.gst.gov.in/downloads/news/*.pdf whose name speaks of GST revenue)."""
    out = []
    for m in LINK.finditer(html or ""):
        u = urljoin(base, m.group(1))
        if WORDS.search(u.rsplit("/", 1)[-1].replace("_", " ")) and u not in out:
            out.append(u)
    return out


def releases_in_news(body: str) -> List[tuple]:
    """(month, link) of each GST revenue release in the portal's news list (JSON), newest month first."""
    import json
    try:
        items = json.loads(body).get("data") or []
    except Exception:
        return []
    out = []
    for it in items:
        m = RELEASE_TITLE.search(str(it.get("title") or ""))
        if not m or not mon(m.group(1)):
            continue
        month = date(int(m.group(2)), mon(m.group(1)), 1)
        found = links_in(str(it.get("content") or "")) or links_in(f'href="{it.get("linkURl") or ""}"')
        if found:
            out.append((month, found[0]))
    out.sort(key=lambda x: x[0], reverse=True)
    return out


def _row(text: str, label: str) -> Optional[List[float]]:
    m = re.search(rf"^\s*{label}\s+((?:(?:{INDIAN})(?:\.\d+)?%?\s*)+)$", text, re.I | re.M)
    if not m:
        return None
    return [num(x) for x in re.findall(rf"(?:{INDIAN})(?:\.\d+)?%?", m.group(1)) if not x.endswith("%")]


def _block(text: str, start: str, end: str) -> str:
    a = re.search(start, text, re.I)
    if not a:
        return ""
    b = re.search(end, text[a.end():], re.I)
    return text[a.end():a.end() + b.start()] if b else text[a.end():]


def parse(pages: Sequence[str], link: str) -> tuple:
    """(points, None) or ([], the reason)."""
    text = "\n".join(pages)
    m = re.search(r"as\s+on\s+(\d{1,2})\s*/\s*(\d{1,2})\s*/\s*(\d{4})", text, re.I)
    if not m:
        return [], "the release's date (as on dd/mm/yyyy) was not found"
    month = date(int(m.group(3)), int(m.group(2)), 1)
    head = re.search(r"GST Collections\s+([A-Za-z]{3})-(\d{2})\s+([A-Za-z]{3})-(\d{2})", text)
    if not head or mon(head.group(3)) != month.month or 2000 + int(head.group(4)) != month.year:
        return [], "the table's month heading does not match the release's date"
    rows = {}
    for key, label in (("dom", r"Gross Domestic Revenue"), ("imp", r"Gross Import Revenue"), ("gross", r"Total Gross GST Revenue"),
                       ("refund", r"Total Refund"), ("net", r"Total Net GST Revenue")):
        r = _row(text, label)
        if not r or len(r) < 2:
            return [], f"the row '{label}' was not read"
        rows[key] = r[1]                     # columns: last year's month, this month, (growth), last year's to date, this year's to date
    a3 = _block(text, r"A\.3\.?\s*Gross GST Revenue", r"Total Gross GST Revenue")
    parts = [(_row(a3, t) or [0, 0])[1] for t in ("CGST", "SGST", "IGST")]
    checks = [(rows["dom"] + rows["imp"], rows["gross"], "domestic + imports = gross"),
              (sum(parts), rows["gross"], "CGST + SGST + IGST = gross"),
              (rows["gross"] - rows["refund"], rows["net"], "gross - refunds = net")]
    for got, want, what in checks:
        if abs(got - want) > SLACK:
            return [], f"the release does not add up: {what} ({got:,.0f} against {want:,.0f})"
    pub = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    chk = "domestic + imports = gross; CGST + SGST + IGST = gross; gross - refunds = net"
    keys = (("gst_gross", "gross"), ("gst_gross_domestic", "dom"), ("gst_gross_imports", "imp"), ("gst_refunds", "refund"), ("gst_net", "net"))
    return [Point(k, month, rows[v], link, pub, chk) for k, v in keys], None
