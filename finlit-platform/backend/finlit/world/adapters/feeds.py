"""RSS 2.0 and Atom feeds (docs/WORLD.md, Part 22): one adapter for every source in the register whose method is "rss" or "atom" (central banks,
regulators, ministries, exchanges, press-release wires, media). It reads only what a feed reader shows: the headline, the address of the item and
its time. Nothing from the item's body is kept.

Times: a feed's date with no time zone (the RBI's, e.g. "Fri, 04 Dec 2026 19:20:00") is read in the publisher's own zone, India Standard Time for
an Indian source and UTC otherwise; SEBI's "04 Dec, 2026 +0530" is read too. Items with no readable date are dropped, since the desk orders
everything by time (PIB's feed gives no dates at all: Part 3 reads it its own way).
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Dict, List, Optional

from defusedxml import ElementTree as ET

from .base import Adapter, BadAnswer, Item

IST = timezone(timedelta(hours=5, minutes=30))
MAX_ITEMS = 60
_ATOM = "{http://www.w3.org/2005/Atom}"
_SPACE = re.compile(r"\s+")


def _text(el: Any) -> str:
    return _SPACE.sub(" ", (el.text or "") if el is not None else "").strip()


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def when(value: str, region: str = "") -> Optional[datetime]:
    """An RSS (RFC 822) or Atom (ISO 8601) date as UTC; None when it cannot be read."""
    v = (value or "").strip()
    if not v:
        return None
    d: Optional[datetime] = None
    try:
        d = parsedate_to_datetime(v)
    except (TypeError, ValueError, IndexError):
        try:
            d = datetime.fromisoformat(v.replace("Z", "+00:00"))
        except ValueError:
            d = _loose(v)
    if d is None:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=IST if (region or "").upper() == "IN" else timezone.utc)
    return d.astimezone(timezone.utc)


_LOOSE = ("%d %b %Y %H:%M:%S %z", "%d %b %Y %H:%M %z", "%d %b %Y %z", "%d %b %Y %H:%M:%S", "%d %b %Y %H:%M", "%d %b %Y", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d")


def _loose(v: str) -> Optional[datetime]:
    """The dates some publishers write their own way: SEBI's "04 Dec, 2026 +0530" (a comma after the day, no time)."""
    t = re.sub(r"^[A-Za-z]{3},\s*", "", v).replace(",", " ")
    t = _SPACE.sub(" ", t).strip()
    for f in _LOOSE:
        try:
            return datetime.strptime(t, f)
        except ValueError:
            continue
    return None


def parse(text: str, region: str = "") -> List[Dict[str, Any]]:
    """[{title, url, at}] from an RSS 2.0 or Atom document, newest first. Raises BadAnswer when the answer is not a feed."""
    body = (text or "").lstrip("﻿ \r\n\t")
    if not body.startswith("<"):
        raise BadAnswer("answered, but not with a feed")
    try:
        root = ET.fromstring(body.encode("utf-8"))
    except Exception:
        raise BadAnswer("answered, but the feed could not be read (not valid XML)") from None
    out: List[Dict[str, Any]] = []
    if _local(root.tag) == "feed":                                          # Atom
        for e in root.iter(_ATOM + "entry"):
            link = next((l.get("href") for l in e.findall(_ATOM + "link") if l.get("rel") in (None, "alternate") and l.get("href")), None)
            at = when(_text(e.find(_ATOM + "published")) or _text(e.find(_ATOM + "updated")), region)
            title = _text(e.find(_ATOM + "title"))
            if title and link and at:
                out.append({"title": title, "url": link.strip(), "at": at})
    elif _local(root.tag) in ("rss", "RDF"):                                # RSS 2.0 (and RSS 1.0, whose items sit beside the channel)
        for e in root.iter():
            if _local(e.tag) != "item":
                continue
            kids = {_local(c.tag): c for c in e}
            title = _text(kids.get("title"))
            link = _text(kids.get("link")) or _text(kids.get("guid"))
            at = when(_text(kids.get("pubDate")) or _text(kids.get("date")), region)
            if title and link.startswith("http") and at:
                out.append({"title": title, "url": link, "at": at})
    else:
        raise BadAnswer("answered, but not with an RSS or Atom feed")
    out.sort(key=lambda r: r["at"], reverse=True)
    return out[:MAX_ITEMS]


class FeedAdapter(Adapter):
    methods = ("rss", "atom")
    name = "RSS / Atom feed"

    def accepts(self, src: Dict[str, Any]) -> bool:
        """A fixed feed address only. A search feed whose address holds a placeholder (Google News: {query}) is read by the part that supplies
        the search terms (Part 4), and a source with no address yet waits for it."""
        ep = src.get("endpoint") or ""
        return ep.startswith("http") and "{" not in ep

    async def fetch(self, http, src: Dict[str, Any], since: Optional[datetime]) -> Any:
        if not src.get("endpoint"):
            raise BadAnswer("no feed address in the register")
        return (await http.get(src["endpoint"], relay=bool(src.get("relay")))).text

    def normalise(self, raw: Any, src: Dict[str, Any]) -> List[Item]:
        return [self.item(src, kind="story", key=r["url"], title=r["title"], as_of=r["at"], url=r["url"]) for r in parse(raw, src.get("region", ""))]
