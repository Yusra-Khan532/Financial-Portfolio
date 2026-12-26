"""DGFT's lists (task #884): notifications (https://www.dgft.gov.in/CP/?opt=notification), public notices (opt=public-notice) and trade
notices (opt=trade-notice). The three pages share one layout (seen 20 Dec 2026 for notifications and public notices; the trade notices page is
checked by the job on each run): a table `metaTable` whose rows each hold

    serial | number ("64/2025-26", or "Corrigendum to Notification No. 60/2025-26 dated 23.02.2026") | year | subject | date (dd/mm/yyyy) |
    a hidden upload time (dd/mm/yyyy hh:mm:ss) | a link to the PDF on content.dgft.gov.in

Every row is parsed. A row without a number, a date or an official link is refused (with the reason), never guessed. The HS codes and chapters
are taken from the subject only where it states them ("ITC (HS) code 71131144", "Chapter 95", "HS Code 1101", "CTH 7113", "Exim Code 170114");
a range ("Chapter 01-39": a whole schedule) is not spread over its chapters, and a chapter of the Foreign Trade Policy itself is not an HS chapter.
"""

from __future__ import annotations

import hashlib
import html as _html
import re
from datetime import date, datetime
from typing import List, Optional, Tuple
from urllib.parse import quote, urlsplit

from .. import industries
from ..families import DGFT_FILE_HOSTS
from ..store import Notice

INVISIBLE = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff\u00ad]")
_TABLE = re.compile(r"(?is)<table[^>]*\bid=[\"']metaTable[\"'][^>]*>(.*?)</table>")
_BODY = re.compile(r"(?is)<tbody[^>]*>(.*?)</tbody>")
_ROW = re.compile(r"(?is)<tr[^>]*>(.*?)</tr>")
_CELL = re.compile(r"(?is)<td[^>]*>(.*?)</td>")
_HREF = re.compile(r"(?is)<a\b[^>]*\bhref=[\"']([^\"']+)[\"']")
_DATE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")
_STAMP = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})\s+(\d{1,2}):(\d{2}):(\d{2})$")
_FY = re.compile(r"\b(\d{4})\s*[-.]\s*(\d{4}|\d{2})\b")
# "Corrigendum to Notification No. 60/2025-26", "Corrigendum to the Public Notice no. 16/2024.25"
_CORRECTS = re.compile(r"(?i)corrigendum\s+to\s+(?:the\s+)?(?:notification|public\s+notice|trade\s+notice)\s*(?:no\.?|number)?\s*"
                       r"(\d{1,3}\s*/\s*(?:\d{4}(?:\s*[-.]\s*\d{2,4})?|\d{2})(?!\d))")
# Chapters: "Chapter 17", "Chapter-12", "Chapter - 27", "Chapter 71of", "Chapter 29 and 38", "Chapter 70, 73, 84 and 85"
_CHAPTER = re.compile(r"(?i)\bchapters?\s*[-–]?\s*(\d{1,2})(?!\d)((?:\s*(?:,|and|&)\s*\d{1,2}(?!\d))*)(\s*[-–]\s*\d{1,2}(?!\d))?(\s*of\s+(?:the\s+)?(?:foreign\s+trade\s+policy|ftp))?")
# Codes: after "ITC (HS) code(s)", "HS Code", "HSN", "Exim Code", "CTH", or a bare "ITC (HS)" / "HS" (a bare one needs 6 or 8 digits: "ITC (HS) 2022" is a year)
_GROUP = r"\d{2,8}(?:\s\d{2}){0,3}"
_CODES = re.compile(r"(?i)(?:\bI[TТ][CС]\s*\(?\s*HS\s*\)?|\bHSN?\b|\bExim\b|\bCTH\b)(\s*codes?\b)?\s*(?:no\.?\s*)?(" + _GROUP + r")((?:\s*(?:,|and|&)\s*" + _GROUP + r")*)(?!\d)")


def clean(s: str) -> str:
    """A cell's text as published: tags out, entities decoded, invisible characters out, spaces collapsed."""
    t = re.sub(r"(?s)<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", INVISIBLE.sub("", _html.unescape(t))).strip()


def fy(s: str) -> str:
    """'2025-2026' and '2024.25' -> '2025-26' / '2024-25' (a financial year), else the text unchanged."""
    def one(m):
        a, b = m.group(1), m.group(2)
        b2 = b[2:] if len(b) == 4 else b
        return f"{a}-{b2}" if int(b2) == (int(a) + 1) % 100 else m.group(0)
    return _FY.sub(one, s)


def number_key(number: str) -> str:
    return fy(re.sub(r"\s+", "", number).lower())


def year_key(number: str, year: str) -> str:
    """The financial year a notice is numbered in: from its number ("64/2025-26"), else from the year column as published."""
    m = re.search(r"/(\d{4}-\d{2})\b", number_key(number))
    if m:
        return m.group(1)
    return fy(re.sub(r"\s+", "", year)) or "-"


def corrects(number: str, title: str) -> Optional[str]:
    """The number of the notice a corrigendum corrects, as a number key, when its number or title names it."""
    for text in (number, title):
        m = _CORRECTS.search(text)
        if m:
            return number_key(m.group(1))
    return None


def chapters_in(title: str) -> Tuple[List[int], List[str]]:
    """(HS chapters, HS codes) the subject states. A code's chapter is its first two digits."""
    chs: List[int] = []
    codes: List[str] = []
    for m in _CODES.finditer(title):
        kw = m.group(0)[: m.start(2) - m.start(0)].lower()
        coded = bool(m.group(1)) or any(k in kw for k in ("hsn", "exim", "cth"))
        for g in [m.group(2)] + re.findall(_GROUP, m.group(3) or ""):
            d = re.sub(r"\s", "", g)
            if len(d) not in (4, 6, 8) or (not coded and len(d) == 4):
                continue
            if d not in codes:
                codes.append(d)
    for m in _CHAPTER.finditer(title):
        if m.group(3) or m.group(4):               # a range (a whole schedule) or a chapter of the Foreign Trade Policy: not an HS chapter
            continue
        for c in [m.group(1)] + re.findall(r"\d{1,2}", m.group(2) or ""):
            n = int(c)
            if 1 <= n <= 97 and n != 77 and n not in chs:
                chs.append(n)
    for d in codes:
        n = int(d[:2])
        if 1 <= n <= 97 and n != 77 and n not in chs:
            chs.append(n)
    return chs, codes


def official(link: str) -> Optional[str]:
    """The link as a clean https address on DGFT's own hosts, else None."""
    link = link.strip()
    try:
        p = urlsplit(link)
    except ValueError:
        return None
    if p.scheme != "https" or (p.hostname or "").lower() not in DGFT_FILE_HOSTS:
        return None
    return quote(link, safe=":/?=&%#()+,;@!$'*~-._")


def _date(s: str) -> Optional[date]:
    m = _DATE.match(s)
    if not m:
        return None
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


def _stamp(s: str) -> Optional[datetime]:
    m = _STAMP.match(s)
    if not m:
        return None
    try:
        return datetime(*(int(m.group(i)) for i in (3, 2, 1, 4, 5, 6)))
    except ValueError:
        return None


def rows_in(page: str) -> Optional[List[str]]:
    """The data rows of the list's table, or None when the page has no such table (another layout)."""
    t = _TABLE.search(page)
    if not t:
        return None
    b = _BODY.search(t.group(1))
    return _ROW.findall(b.group(1) if b else t.group(1))


def parse(page: str, family: str) -> Tuple[Optional[List[Notice]], List[str]]:
    """(notices, refused rows with why). notices is None when the page does not have the list's layout."""
    rows = rows_in(page)
    if rows is None:
        return None, []
    out: List[Notice] = []
    refused: List[str] = []
    for i, r in enumerate(rows, start=1):
        cells = _CELL.findall(r)
        if not cells:                                  # a header row inside the body
            continue
        txt = [clean(c) for c in cells]
        href = _HREF.search(r)
        serial = txt[0] if txt else str(i)
        if len(txt) < 6:
            refused.append(f"row {serial}: {len(txt)} cells, not the list's layout")
            continue
        number, year, title, issued_s = txt[1], txt[2], txt[3], txt[4]
        stamp = txt[5] if len(txt) >= 7 else ""
        issued = _date(issued_s)
        link = official(_html.unescape(href.group(1))) if href else None
        why = [w for w, bad in (("no number", not number), ("no date of issue" if not issued_s else f"date '{issued_s[:20]}' is not dd/mm/yyyy", issued is None),
                                ("no official link" if not href else "the link is not on DGFT's own site", link is None), ("no title", not title)) if bad]
        if why:
            refused.append(f"row {serial} ({number[:40] or 'no number'}): " + ", ".join(why))
            continue
        chs, codes = chapters_in(title)
        src = "\x1f".join([family, number, year, title, issued_s, stamp, link or ""])
        kind = "corrigendum" if re.match(r"(?i)\s*corrigendum", number) or re.match(r"(?i)\s*corrigendum", title) else "notice"
        target = corrects(number, title) if kind == "corrigendum" else None
        # A corrigendum's number is often only "Corrigendum": it is told apart by the notice it corrects and its own date of issue
        key = f"corrigendum/{target or number_key(number)}/{issued.isoformat()}" if kind == "corrigendum" else number_key(number)  # type: ignore[union-attr]
        out.append(Notice(family=family, kind=kind, number=number, number_key=key, year=year or None,
                          year_key=year_key(number, year), title=title, issued=issued, link=link, hs_codes=codes, hs_chapters=chs,  # type: ignore[arg-type]
                          industries=industries.for_chapters(chs), corrects=target,
                          listed_at=_stamp(stamp), source_sha=hashlib.sha256(src.encode("utf-8")).hexdigest()))
    return out, refused


def captcha(page: str) -> bool:
    """A page without the list that asks for a captcha (DGFT's normal pages carry captcha widgets for its sign-in forms, so this is asked only
    when the list's table is missing)."""
    return rows_in(page) is None and bool(re.search(r"(?i)captcha|are you a robot|access denied", page))
