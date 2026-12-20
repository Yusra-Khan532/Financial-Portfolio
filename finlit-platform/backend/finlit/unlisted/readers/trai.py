"""TRAI's monthly telecom subscription press release (family (g) of the plan's A12 list): the operator-wise "Top five" broadband tables.

TRAI lists each month's release on https://www.trai.gov.in/release-publication/reports/telecom-subscriptions-reports ("Telecom Subscription
Data as on October, 2026", a PDF of about 6 MB and 25 pages, measured 18 Dec 2026). The reader takes the newest entry; when it is the release read
last time nothing is downloaded. Otherwise the PDF is streamed to a temporary file (never held whole in memory, at most MAX_BYTES) and the text of
its first PAGES pages is read with pypdf, where TRAI prints three tables of the five largest providers, in million subscribers:

    Top five Broadband (Wired & Wireless) Service providers                    -> broadband_subscribers
    Top Five Fixed Wired Access Broadband Service providers                    -> wired_broadband_subscribers
    Top five Wireless (Fixed wireless & mobile) Access Broadband Service ...   -> wireless_broadband_subscribers

Rules: a table is read only when it has its five numbered rows and each value is a plain number under 2,000 million; the month in each heading
must be the release's own month; otherwise that table is refused whole (the others still count). Listed operators (Bharti Airtel, Vodafone Idea)
are left to their own filings; a name the register does not hold is listed as unmatched, never stored. The operator-wise wireless (mobile)
subscriber tables in the annexures are laid out as charts and state columns that pypdf does not read reliably: not read (said in
docs/finlit-ai/UNLISTED.md).
"""
from __future__ import annotations

import hashlib
import re
import tempfile
from datetime import date
from typing import Dict, List, Optional, Tuple
from urllib.parse import urljoin

from ...world.adapters import robots
from ...world.adapters.base import BadAnswer
from ..store import Figure, norm
from . import Reading

LIST = "https://www.trai.gov.in/release-publication/reports/telecom-subscriptions-reports"
SOURCE = "TRAI, telecom subscription data (press release)"
MAX_BYTES = 25_000_000
PAGES = 6
MAX_MILLION = 2000.0
MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
TABLES = (
    (r"Top\s+five\s+Broadband\s*\(\s*Wired\s*&\s*Wireless\s*\)\s*Service\s+providers", "broadband_subscribers",
     "Broadband subscribers (wired and wireless), end of month"),
    (r"Top\s+five\s+Fixed\s+Wired\s+Access\s+Broadband\s+Service\s+providers", "wired_broadband_subscribers",
     "Fixed wired broadband subscribers, end of month"),
    (r"Top\s+five\s+Wireless\s*\(\s*Fixed\s+wireless\s*&\s*mobile\s*\)\s*Access\s+Broadband\s+Service\s+providers", "wireless_broadband_subscribers",
     "Wireless (fixed wireless and mobile) broadband subscribers, end of month"),
)
ROW = re.compile(r"([1-5])\.\s+([A-Za-z][A-Za-z0-9&().,'\- ]*?)\s+(\d{1,4}(?:\.\d+)?)(?=\s+(?:[1-5]\.\s|Market\s+Share))")


def newest(html: str) -> Tuple[str, str]:
    """(the month label 'October 2026', the PDF's address) of the newest release on TRAI's list page. BadAnswer when there is none."""
    m = re.search(r"Telecom\s+Subscription\s+Data\s+as\s+on\s+([A-Za-z]+),?\s+(\d{4})\s*</div>[\s\S]{0,800}?href=\"([^\"]+\.pdf)\"", html or "", re.I)
    if not m or m.group(1).lower() not in MONTHS:
        raise BadAnswer("TRAI's list page shows no telecom subscription release (the page layout may have changed)")
    return f"{m.group(1).capitalize()} {m.group(2)}", urljoin(LIST, m.group(3))


def month_end(label: str) -> date:
    mon, y = label.split()
    i = MONTHS.index(mon.lower()) + 1
    return date.fromordinal(date(int(y) + (i == 12), i % 12 + 1, 1).toordinal() - 1)


def parse(pages: List[str], month: str, link: str, names: Dict[str, str], listed: Dict[str, str], digest: Optional[str] = None
          ) -> Tuple[List[Figure], List[str], List[str], List[str]]:
    """(figures, unmatched names, listed names, refused tables with why) from the release's page texts."""
    figs: List[Figure] = []
    unmatched: List[str] = []
    seen_listed: List[str] = []
    refused: List[str] = []
    end = month_end(month)
    for head, measure, words in TABLES:
        found = None
        for no, text in enumerate(pages, 1):
            flat = re.sub(r"\s+", " ", text or "")
            m = re.search("(" + head + r")\s+at\s+the\s+end\s+of\s+([A-Za-z]+)\s+(\d{4})(.*?)Market\s+Share", flat, re.I)
            if m:
                found = (no, m)
                break
        if not found:
            refused.append(f"{measure}: table not found")
            continue
        no, m = found
        heading, t_month = m.group(1), f"{m.group(2).capitalize()} {m.group(3)}"
        if t_month != month:
            refused.append(f"{measure}: the table is for {t_month}, the release for {month}")
            continue
        body = m.group(4) + " Market Share"
        rows = ROW.findall(body)
        if [r[0] for r in rows] != ["1", "2", "3", "4", "5"] or any(float(r[2]) >= MAX_MILLION for r in rows):
            refused.append(f"{measure}: {len(rows)} rows read, not the five numbered rows")
            continue
        for n, name, value in rows:
            name = name.strip().rstrip(".").strip()
            key = names.get(norm(name))
            if key is None:
                (seen_listed if norm(name) in listed else unmatched).append(name)
                continue
            quote = f"{heading} at the end of {t_month}: {n}. {name} {value} (subscriber base in million)"
            figs.append(Figure(company=key, measure=measure, label=words, period=month, period_end=end, value=value, unit="million subscribers",
                               source_kind="regulator_table", source_name=SOURCE, link=link, page=no, quote=quote, reader="trai", source_sha=digest))
    return figs, list(dict.fromkeys(unmatched)), list(dict.fromkeys(seen_listed)), refused


def pdf_pages(path: str, pages: int = PAGES) -> List[str]:
    import pypdf
    r = pypdf.PdfReader(path)
    return [r.pages[i].extract_text() or "" for i in range(min(pages, len(r.pages)))]


async def read(http, names: Dict[str, str], listed: Dict[str, str], last_link: Optional[str] = None) -> Reading:
    await robots.check(http, LIST)
    month, link = newest((await http.get(LIST, conditional=False)).text)
    if link == last_link:
        return Reading("trai", period=month, link=link, unchanged=True, note="the newest release is the one read last time")
    await robots.check(http, link)
    with tempfile.NamedTemporaryFile(suffix=".pdf") as fh:
        await http.download(link, fh, MAX_BYTES)
        fh.flush()
        fh.seek(0)
        h = hashlib.sha256()
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
        digest = h.hexdigest()
        texts = pdf_pages(fh.name)
    figs, unmatched, seen_listed, refused = parse(texts, month, link, names, listed, digest)
    if len(refused) == len(TABLES):
        raise BadAnswer(f"TRAI's {month} release: no table read ({'; '.join(refused)})")
    return Reading("trai", period=month, link=link, sha=digest, figures=figs, unmatched=unmatched, listed=seen_listed, note="; ".join(refused),
                   partial=bool(refused))
