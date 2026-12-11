"""Adapters for the official sources that are not a plain feed (docs/WORLD.md, Part 3, task #578). Each reads only what a reader of the source's
own list sees: the headline, the address of the item, its time (or its date, when the source gives no time) and who published it. Nothing from
an item's body is kept.

    FedRegisterAdapter   fedreg-public-inspection (documents filed for the next day, with the time filed) and fedreg-documents (published
                         documents, dated), narrowed to the trade, export-control and sanctions agencies (TRADE_AGENCIES); key "fr:<number>",
                         so the same document from both lists is one item
    SecFilingsAdapter    sec-8k: EDGAR's current 8-K list, with a User-Agent that names a contact mailbox as the SEC asks (SEC_CONTACT_EMAIL,
                         default FinLit's public contact address); filings whose items are all routine (ROUTINE_ITEMS) are left out
    NseFeedAdapter       nse-announcements and nse-circulars: the exchange's RSS, whose dates read "07-Dec-2026 07:07:36"; an announcement's
                         headline is the company and the subject NSE gives it ("Angel One Limited: Monthly Business Updates")
    BseNoticesAdapter    bse-notices: BSE's notices list (XML in RSS shape), through the relay as other BSE reads are
    PibAdapter           pib-rss: PIB's English feed gives no dates, so each new release's page is read once for its "Posted On" line (at most
                         PIB_PAGES_PER_RUN a run, newest first; the time is kept in Redis for 30 days); a release whose time is not known yet
                         waits for the next run, so the desk never shows a guessed time
    OfacActionsAdapter   ofac-recent: OFAC's recent-actions page (the old RSS file stopped in March 2023), dated
    PbocAdapter          pboc-news: the People's Bank of China's press-release list (no feed): the newest year's page, the time from the release's
                         own address (2026120317105922742 is 3 Dec 2026 17:10:59, Beijing time)

Page readers (OFAC, PBoC, PIB's release pages) ask robots.txt first (world/adapters/robots.py, decision D34). Describes; never advises.
"""
from __future__ import annotations

import html
import os
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
from zoneinfo import ZoneInfo

from ... import jsonx
from defusedxml import ElementTree as ET

from . import robots
from .base import Adapter, BadAnswer, Item
from .feeds import IST, parse as parse_feed
from .http import UA

NEW_YORK = ZoneInfo("America/New_York")
BEIJING = timezone(timedelta(hours=8))
_SPACE = re.compile(r"\s+")


def _clean(s: Any) -> str:
    return _SPACE.sub(" ", html.unescape(str(s or ""))).strip()


def day_start(d: date, tz: Any) -> datetime:
    """A date the publisher gives without a time, placed at the start of that day in its own zone (UTC); the page prints the date only."""
    return datetime(d.year, d.month, d.day, tzinfo=tz).astimezone(timezone.utc)


# ------------------------------------------------------------------------------------------------ Federal Register
TRADE_AGENCIES: Dict[str, str] = {
    "executive-office-of-the-president": "The White House",
    "trade-representative-office-of-united-states": "USTR",
    "industry-and-security-bureau": "US Commerce (BIS)",
    "international-trade-administration": "US Commerce (ITA)",
    "international-trade-commission": "US ITC",
    "foreign-assets-control-office": "OFAC",
}
FEDREG_PER_PAGE = 40


class FedRegisterAdapter(Adapter):
    sources = ("fedreg-public-inspection", "fedreg-documents")
    name = "Federal Register"

    def accepts(self, src: Dict[str, Any]) -> bool:
        return bool(src.get("endpoint"))

    async def fetch(self, http, src: Dict[str, Any], since: Optional[datetime]) -> Any:
        url = src["endpoint"]
        if src["id"] == "fedreg-documents":
            q: List[Tuple[str, str]] = [("per_page", str(FEDREG_PER_PAGE)), ("order", "newest")]
            q += [("conditions[agencies][]", a) for a in TRADE_AGENCIES]
            q += [("fields[]", f) for f in ("title", "document_number", "html_url", "publication_date", "agencies", "type")]
            url = f"{url}?{urlencode(q)}"
        return (await http.get(url, relay=bool(src.get("relay")))).text

    def normalise(self, raw: Any, src: Dict[str, Any]) -> List[Item]:
        try:
            data = jsonx.loads(raw)
        except jsonx.JSONDecodeError:
            raise BadAnswer("answered, but not with the Federal Register's JSON") from None
        rows = data.get("results") if isinstance(data, dict) else None
        if not isinstance(rows, list):
            raise BadAnswer("answered, but with no list of documents")
        out: List[Item] = []
        for r in rows:
            slugs = [a.get("slug") for a in (r.get("agencies") or []) if isinstance(a, dict)]
            label = next((TRADE_AGENCIES[s] for s in slugs if s in TRADE_AGENCIES), None)
            if label is None:
                continue
            title = _clean(r.get("title") or r.get("subject_1"))
            num, url = r.get("document_number"), r.get("html_url")
            if not (title and num and url):
                continue
            day = False
            at: Optional[datetime] = None
            if r.get("filed_at"):
                try:
                    at = datetime.fromisoformat(str(r["filed_at"]).replace("Z", "+00:00")).astimezone(timezone.utc)
                except ValueError:
                    at = None
            if at is None and r.get("publication_date"):
                try:
                    at, day = day_start(date.fromisoformat(str(r["publication_date"])[:10]), NEW_YORK), True
                except ValueError:
                    at = None
            if at is None:
                continue
            kind = _clean(r.get("type"))
            extra: Dict[str, Any] = {"agency": label}
            if day:
                extra["day"] = True
            if src["id"] == "fedreg-public-inspection":
                extra["early"] = True           # on public inspection: published in the Register on publication_date
            out.append(self.item(src, kind="story", key=f"fr:{num}", title=f"{label}: {title}" + (f" ({kind})" if kind and kind not in title else ""),
                                 as_of=at, url=url, extra=extra))
        out.sort(key=lambda i: i.as_of, reverse=True)
        return out


# ------------------------------------------------------------------------------------------------ SEC EDGAR 8-Ks
ITEM_NAMES: Dict[str, str] = {
    "1.01": "Entry into a material agreement", "1.02": "End of a material agreement", "1.03": "Bankruptcy or receivership",
    "1.05": "Material cybersecurity incident", "2.01": "Completed acquisition or disposal", "2.02": "Results of operations",
    "2.03": "New financial obligation", "2.04": "Obligation accelerated", "2.05": "Exit or restructuring costs", "2.06": "Material impairment",
    "3.01": "Listing notice or delisting", "4.01": "Change of auditor", "4.02": "Earlier statements no longer to be relied on",
    "5.01": "Change in control", "5.02": "Directors or officers change", "7.01": "Regulation FD disclosure", "8.01": "Other events",
}
ROUTINE_ITEMS = frozenset({"3.02", "3.03", "5.03", "5.04", "5.05", "5.06", "5.07", "5.08", "9.01"})
_ITEM = re.compile(r"Item (\d\.\d\d)")


def sec_user_agent() -> str:
    """The SEC asks automated readers to name themselves and a contact address (EDGAR's fair-access rules, 10 requests a second at most)."""
    contact = (os.getenv("SEC_CONTACT_EMAIL", "") or "contact@finlitventures.com").strip()
    return f"{UA} {contact}"


class SecFilingsAdapter(Adapter):
    sources = ("sec-8k",)
    name = "SEC EDGAR 8-K list"

    def accepts(self, src: Dict[str, Any]) -> bool:
        return bool(src.get("endpoint"))

    async def fetch(self, http, src: Dict[str, Any], since: Optional[datetime]) -> Any:
        return (await http.get(src["endpoint"], headers={"User-Agent": sec_user_agent()})).text

    def normalise(self, raw: Any, src: Dict[str, Any]) -> List[Item]:
        out: List[Item] = []
        for r in parse_feed(raw, src.get("region", "")):
            form, _, rest = r["title"].partition(" - ")
            company = rest.split(" (", 1)[0].strip() or rest.strip()
            items = list(dict.fromkeys(_ITEM.findall(r.get("desc") or "")))
            material = [i for i in items if i not in ROUTINE_ITEMS]
            if not company or not form.startswith("8-K") or (items and not material):
                continue
            what = "; ".join(ITEM_NAMES.get(i, f"Item {i}") for i in material[:2])
            out.append(self.item(src, kind="story", key=r["url"], title=f"{company} files {form.strip()}" + (f": {what}" if what else ""),
                                 as_of=r["at"], url=r["url"], extra={"form": form.strip(), "items": material}))
        return out


# ------------------------------------------------------------------------------------------------ NSE and BSE
class NseFeedAdapter(Adapter):
    sources = ("nse-announcements", "nse-circulars")
    name = "NSE feed"

    def accepts(self, src: Dict[str, Any]) -> bool:
        return bool(src.get("endpoint"))

    async def fetch(self, http, src: Dict[str, Any], since: Optional[datetime]) -> Any:
        return (await http.get(src["endpoint"], relay=bool(src.get("relay")))).text

    def normalise(self, raw: Any, src: Dict[str, Any]) -> List[Item]:
        out: List[Item] = []
        for r in parse_feed(raw, "IN"):
            title = r["title"]
            subject = (r.get("desc") or "").rpartition("SUBJECT:")[2].strip() if "SUBJECT:" in (r.get("desc") or "") else ""
            if subject and subject.lower() not in title.lower():
                title = f"{title}: {subject}"
            out.append(self.item(src, kind="story", key=r["url"], title=title, as_of=r["at"], url=r["url"], extra={"day": True} if r["day"] else {}))
        return out


class BseNoticesAdapter(Adapter):
    sources = ("bse-notices",)
    name = "BSE notices (XML)"

    def accepts(self, src: Dict[str, Any]) -> bool:
        return bool(src.get("endpoint"))

    async def fetch(self, http, src: Dict[str, Any], since: Optional[datetime]) -> Any:
        return (await http.get(src["endpoint"], relay=bool(src.get("relay")))).text

    def normalise(self, raw: Any, src: Dict[str, Any]) -> List[Item]:
        return [self.item(src, kind="story", key=r["url"], title=r["title"], as_of=r["at"], url=r["url"], extra={"day": True} if r["day"] else {})
                for r in parse_feed(raw, "IN")]


# ------------------------------------------------------------------------------------------------ PIB
PIB_PAGES_PER_RUN = 8
PIB_KEEP_S = 30 * 86400
PIB_PAGE = "https://pib.gov.in/PressReleaseIframePage.aspx?PRID={prid}"
_PIB_POSTED = re.compile(r"(\d{1,2}) ([A-Za-z]{3}) (\d{4}) (\d{1,2}):(\d{2}) ?([AaPp][Mm])")
_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}


def pib_posted(page: str) -> Optional[datetime]:
    """The "Posted On: 06 DEC 2026 7:52PM by PIB Delhi" line of a release page, as UTC; None when the page has none."""
    m = _PIB_POSTED.search(page or "")
    if not m:
        return None
    d, mon, y, hh, mm, ap = m.groups()
    month = _MONTHS.get(mon.lower())
    if month is None:
        return None
    h = int(hh) % 12 + (12 if ap.lower() == "pm" else 0)
    try:
        return datetime(int(y), month, int(d), h, int(mm), tzinfo=IST).astimezone(timezone.utc)
    except ValueError:
        return None


# The ministry line of a release page, above its title (task #646, D110): the element whose class names the ministry ("MinistryNameSubhead").
_PIB_MINISTRY = re.compile(r'class="[^"]*Ministry[^"]*"[^>]*>\s*([^<]{3,120}?)\s*<', re.I)


def pib_ministry(page: str) -> Optional[str]:
    """The ministry (or office) a PIB release page names, or None when the page has no such line."""
    m = _PIB_MINISTRY.search(page or "")
    return html.unescape(" ".join(m.group(1).split())) if m else None


def pib_rows(text: str) -> List[Dict[str, Any]]:
    """[{prid, title, url}] from PIB's feed (which carries no dates), highest release number (newest) first."""
    body = (text or "").lstrip("﻿ \r\n\t")
    if not body.startswith("<"):
        raise BadAnswer("answered, but not with a feed")
    try:
        root = ET.fromstring(body.encode("utf-8"))
    except Exception:
        raise BadAnswer("answered, but the feed could not be read (not valid XML)") from None
    out, seen = [], set()
    for e in root.iter("item"):
        title = _clean(e.findtext("title"))
        link = _clean(e.findtext("link"))
        prid = (parse_qs(urlsplit(link).query).get("PRID") or [""])[0]
        if title and prid.isdigit() and prid not in seen:
            seen.add(prid)
            out.append({"prid": prid, "title": title, "url": PIB_PAGE.format(prid=prid)})
    out.sort(key=lambda r: int(r["prid"]), reverse=True)
    return out


class PibAdapter(Adapter):
    sources = ("pib-rss",)
    name = "PIB feed and release pages"
    _local: Dict[str, str] = {}

    def accepts(self, src: Dict[str, Any]) -> bool:
        return bool(src.get("endpoint"))

    async def _known(self, redis: Any, prid: str) -> Optional[str]:
        try:
            v = await redis.get(f"world:pib:posted:{prid}") if redis is not None else self._local.get(prid)
        except Exception:
            return None
        return (v.decode() if isinstance(v, bytes) else str(v)) if v else None

    async def _remember(self, redis: Any, prid: str, iso: str) -> None:
        if redis is None:
            self._local[prid] = iso
            return
        try:
            await redis.set(f"world:pib:posted:{prid}", iso, ex=PIB_KEEP_S)
        except Exception:
            pass

    async def fetch(self, http, src: Dict[str, Any], since: Optional[datetime]) -> Any:
        rows = pib_rows((await http.get(src["endpoint"])).text)
        redis = getattr(http, "redis", None)
        posted: Dict[str, str] = {}
        ministry: Dict[str, str] = {}
        asked = 0
        for r in rows:
            known = await self._known(redis, r["prid"])
            if known:                # "time" or, since task #646, "time|ministry"
                iso, _, mn = known.partition("|")
                posted[r["prid"]] = iso
                if mn:
                    ministry[r["prid"]] = mn
                continue
            if asked >= PIB_PAGES_PER_RUN:
                continue
            asked += 1
            try:
                await robots.check(http, r["url"])
                page = (await http.get(r["url"], conditional=False)).text
            except Exception:       # one release page not answering leaves that release for the next run
                continue
            at = pib_posted(page)
            if at is not None:
                posted[r["prid"]] = at.isoformat()
                mn = pib_ministry(page)
                if mn:
                    ministry[r["prid"]] = mn
                await self._remember(redis, r["prid"], posted[r["prid"]] + (f"|{mn}" if mn else ""))
        return {"rows": rows, "posted": posted, "ministry": ministry}

    def normalise(self, raw: Any, src: Dict[str, Any]) -> List[Item]:
        out = []
        for r in raw["rows"]:
            iso = raw["posted"].get(r["prid"])
            if iso:
                mn = (raw.get("ministry") or {}).get(r["prid"])
                out.append(self.item(src, kind="story", key=f"pib:{r['prid']}", title=r["title"], as_of=datetime.fromisoformat(iso), url=r["url"],
                                     extra={"ministry": mn} if mn else {}))
        return out


# ------------------------------------------------------------------------------------------------ OFAC recent actions (a page)
_OFAC_LINK = re.compile(r'href="(/recent-actions/\d{8}[\w-]*)"[^>]*>([^<]+)</a>')
_OFAC_DATE = re.compile(r"(January|February|March|April|May|June|July|August|September|October|November|December) (\d{1,2}), (\d{4})")
_MONTH_NAMES = {m: i for i, m in enumerate(("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                                            "November", "December"), 1)}


def ofac_rows(page: str, base: str = "https://ofac.treasury.gov") -> List[Dict[str, Any]]:
    out = []
    for block in (page or "").split("views-row")[1:]:
        link, when = _OFAC_LINK.search(block), _OFAC_DATE.search(block)
        if not (link and when):
            continue
        d = date(int(when.group(3)), _MONTH_NAMES[when.group(1)], int(when.group(2)))
        out.append({"title": _clean(link.group(2)), "url": urljoin(base, link.group(1)), "at": day_start(d, NEW_YORK)})
    return out


class OfacActionsAdapter(Adapter):
    sources = ("ofac-recent",)
    name = "OFAC recent actions (page)"

    def accepts(self, src: Dict[str, Any]) -> bool:
        return bool(src.get("endpoint")) and src.get("method") == "page"

    async def fetch(self, http, src: Dict[str, Any], since: Optional[datetime]) -> Any:
        await robots.check(http, src["endpoint"])
        return (await http.get(src["endpoint"])).text

    def normalise(self, raw: Any, src: Dict[str, Any]) -> List[Item]:
        base = f"{urlsplit(src['endpoint']).scheme}://{urlsplit(src['endpoint']).hostname}"
        return [self.item(src, kind="story", key=r["url"], title=r["title"], as_of=r["at"], url=r["url"], extra={"day": True})
                for r in ofac_rows(raw, base)]


# ------------------------------------------------------------------------------------------------ People's Bank of China (a page)
_PBOC_YEAR = re.compile(r'href="(/en/3688110/3688172/\w+/index\.html)"[^>]*>\s*(\d{4})\s*<')
_PBOC_ITEM = re.compile(r'href="(/en/3688110/3688172/\w+/(\d{14})\d*/index\.html)"[^>]*?title="([^"]+)"')


def pboc_year_page(index: str) -> Optional[str]:
    """The address of the newest year's list on the press-release index."""
    years = [(int(y), href) for href, y in _PBOC_YEAR.findall(index or "")]
    return max(years)[1] if years else None


def pboc_rows(page: str) -> List[Dict[str, Any]]:
    out, seen = [], set()
    for href, stamp, title in _PBOC_ITEM.findall(page or ""):
        if href in seen:
            continue
        seen.add(href)
        try:
            at = datetime.strptime(stamp, "%Y%m%d%H%M%S").replace(tzinfo=BEIJING).astimezone(timezone.utc)
        except ValueError:
            continue
        out.append({"title": _clean(title), "path": href, "at": at})
    out.sort(key=lambda r: r["at"], reverse=True)
    return out


class PbocAdapter(Adapter):
    sources = ("pboc-news",)
    name = "PBoC press releases (page)"

    def accepts(self, src: Dict[str, Any]) -> bool:
        return bool(src.get("endpoint"))

    async def fetch(self, http, src: Dict[str, Any], since: Optional[datetime]) -> Any:
        await robots.check(http, src["endpoint"])
        index = (await http.get(src["endpoint"])).text
        year = pboc_year_page(index)
        if year is None:
            return index                # the index itself lists releases in some layouts
        url = urljoin(src["endpoint"], year)
        await robots.check(http, url)
        return (await http.get(url)).text

    def normalise(self, raw: Any, src: Dict[str, Any]) -> List[Item]:
        return [self.item(src, kind="story", key=urljoin(src["endpoint"], r["path"]), title=r["title"], as_of=r["at"], url=urljoin(src["endpoint"], r["path"]))
                for r in pboc_rows(raw)]
