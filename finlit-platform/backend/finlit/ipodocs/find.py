"""Where an offer document's link comes from (task #927, point 5), in this order: our data source (the IPO record, then the IPO calendar), SEBI's lists,
the company's website, the lead managers' websites. The exchanges' own links come with our data source; they are never looked for.

A link is only a candidate: job.py reads the document's first page before anybody is offered it."""
from __future__ import annotations

import html as htmlmod
import re
from datetime import date, datetime
from typing import Any, Dict, Iterable, List, NamedTuple, Optional
from urllib.parse import urljoin, urlsplit

from . import rules

OURS = {"drhp": "DRHP", "rhp": "RHP", "prospectus": "PROSPECTUS"}


class Link(NamedTuple):
    ipo_id: int
    doc_type: str               # what the source calls it; the document's first page has the last word
    url: str
    found_by: str               # record, calendar, sebi, company, manager


def from_docs(ipo_id: int, docs: Optional[Dict[str, Any]], found_by: str) -> List[Link]:
    """The links of an IPO record (detail.documents) or a calendar row (details.docs)."""
    out = []
    for k, kind in OURS.items():
        u = rules.https((docs or {}).get(k))
        if u.startswith("https://") and "." in rules.host_of(u):
            out.append(Link(ipo_id, kind, u, found_by))
    return out


# ------------------------------------------------------------------------------------------------ SEBI
_LIST = "https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListing=yes&sid=3&ssid=15&smid="
SEBI_LISTS = (_LIST + "10", _LIST + "11", _LIST + "12")        # draft offer documents; red herring documents filed with the RoC; final offer documents
_ROW = re.compile(r"<td>\s*([A-Z][a-z]{2} \d{2}, \d{4})\s*</td>\s*<td>\s*<a\s+href=\"(https://www\.sebi\.gov\.in/filings/public-issues/[^\"]+\.html)\"[^>]*?title=\"([^\"<]+)", re.S)


class Filing(NamedTuple):
    url: str
    company: str
    doc_type: str
    filed_on: Optional[date]


def sebi_list(page: str) -> List[Filing]:
    """The filings a SEBI list names: "Chandan Steel Limited - UDRHP - 1", "Dec 30, 2026". An addendum, a corrigendum and a debt issue are left out."""
    out = []
    for day, url, title in _ROW.findall(page or ""):
        title = re.sub(r"\s+", " ", htmlmod.unescape(title)).strip()
        kind = rules.title_type(title)
        m = re.match(r"^(.*?)\s*[-–—]\s*(?:u?drhp|rhp|draft|red|updated|prospectus)\b", title, re.I)
        if kind and m and m.group(1).strip():
            out.append(Filing(url, m.group(1).strip(), kind, datetime.strptime(day, "%b %d, %Y").date()))
    return out


def sebi_pdf(page: str, page_url: str) -> Optional[str]:
    """The full document on a SEBI filing page. The page shows it in a frame (/web/?file=<PDF>); the abridged prospectus and an addendum are plain links
    beside it, so the framed one comes first, then a PDF from the attached documents whose name is none of those."""
    for u in re.findall(r"<(?:iframe|embed|object)[^>]+(?:src|data)\s*=\s*['\"]([^'\"]+)['\"]", page or "", re.I):
        inner = rules.unwrap(urljoin(page_url, htmlmod.unescape(u)))
        if urlsplit(inner).path.lower().endswith(".pdf"):
            return inner
    for u in re.findall(r"['\"]([^'\"]*?/attachdocs/[^'\"]+?\.pdf)['\"]", page or "", re.I):
        if not re.search(r"abridged|addend|corrigend", u, re.I):
            return rules.unwrap(urljoin(page_url, htmlmod.unescape(u)))
    return None


def sebi_title(page: str) -> Optional[str]:
    """What a SEBI filing page calls its document, from the page's title: "SEBI | Oswal Cables Limited - RHP"."""
    m = re.search(r"<title>(.*?)</title>", page or "", re.S | re.I)
    return rules.title_type(re.sub(r"\s+", " ", htmlmod.unescape(m.group(1)))) if m else None


def match_filings(filings: Iterable[Any], issues: Iterable[Any]) -> List[Link]:
    """SEBI's filings against the IPO records by exact name, and only when one record alone fits: the filing comes before the issue closes and no more
    than 30 months before it opens. Two records of one name and time are left alone."""
    by: Dict[str, List[Any]] = {}
    for i in issues:
        by.setdefault(rules.name_key(i["name"]), []).append(i)
    out = []
    for f in filings:
        fit = [i for i in by.get(f["name_key"], ()) if f["filed_on"] is None or i["open_date"] is None
               or -45 <= (i["open_date"] - f["filed_on"]).days <= 900]
        if f["name_key"] and len(fit) == 1:
            out.append(Link(fit[0]["ig_id"], f["doc_type"], f["url"], "sebi"))
    return out


# ------------------------------------------------------------------------------------------------ the company's and the lead managers' websites
_A = re.compile(r"<a\b[^>]*?href\s*=\s*['\"]([^'\"#]+)['\"][^>]*>(.*?)</a>", re.S | re.I)
_LEADS = re.compile(r"investor|\bipo\b|offer ?doc|drhp|\brhp\b|prospectus|disclosure|public ?issue", re.I)


def anchors(page: str, page_url: str) -> List[tuple]:
    """(address, words) of a page's links, in order, each once."""
    seen, out = set(), []
    for href, inner in _A.findall(page or ""):
        u = rules.https(urljoin(page_url, htmlmod.unescape(href.strip())))
        if u.startswith("https://") and u not in seen:
            seen.add(u)
            out.append((u, re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", htmlmod.unescape(inner))).strip()))
    return out


def documents_on(page: str, page_url: str, company: Optional[str] = None) -> List[tuple]:
    """(type, address) of the offer documents a page links. `company`: on a lead manager's page, only links whose words or file name carry its name."""
    out = []
    for u, text in anchors(page, page_url):
        if not urlsplit(u).path.lower().endswith(".pdf"):
            continue
        kind = rules.title_type(text) or rules.title_type(urlsplit(u).path.rsplit("/", 1)[-1])
        both = "".join(rules.words(text)) + " " + "".join(rules.words(urlsplit(u).path))
        if kind and not re.search(r"addend|corrigend|abridged", text + u, re.I) and (company is None or len(company) >= 5 and company in both):
            out.append((kind, u))
    return out


def next_pages(page: str, page_url: str, limit: int = 3) -> List[str]:
    """Pages of the same site whose link speaks of investors, the IPO or offer documents."""
    site = rules.site_of(page_url)
    return [u for u, text in anchors(page, page_url)
            if rules.site_of(u) == site and not re.search(r"\.(pdf|zip|docx?|xlsx?|jpe?g|png)$", urlsplit(u).path, re.I)
            and (_LEADS.search(text) or _LEADS.search(urlsplit(u).path)) and u.rstrip("/") != page_url.rstrip("/")][:limit]
