"""The media lane's two aggregator adapters (docs/WORLD.md, Part 4, task #587, D53). Publisher feeds (The Economic Times, Mint, the BBC ...) are
plain RSS and go through feeds.FeedAdapter; these two read sources that name another outlet for each item.

  GoogleNewsAdapter  google-news-rss: the register's search feed address holds a {query} placeholder (D16), so the generic feed adapter leaves it
                     alone; this one asks it once per search in world/media_data.SEARCHES (India edition, and the US edition ported from the
                     lab-global-mood branch), one request at a time. Each item's outlet is the feed's own <source> element (name and address);
                     the " - Outlet" ending Google adds to the headline is taken off. The link is Google's own address for the article (it
                     forwards to the publisher), kept as given.
  CurrentsAdapter    currents-api: Currents' latest business news (JSON), asked with the key in CURRENTS_API_KEY (the Authorization header, never
                     the address, so the key never reaches a log line or the answer cache's key). Only the headline, address, time and language are
                     read; its description field is never kept.

Nothing from an item's body is kept by either.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlsplit, urlunsplit

from ... import jsonx
from defusedxml import ElementTree as ET

from ..media_data import SEARCHES
from .base import Adapter, BadAnswer, Item, NoAnswer
from .feeds import _SPACE, when

MAX_PER_SEARCH = 60


def _text(el: Any) -> str:
    return _SPACE.sub(" ", (el.text or "") if el is not None else "").strip()


def parse_google(text: str, region: str = "") -> List[Dict[str, Any]]:
    """[{title, url, at, outlet, outlet_url}] from a Google News search feed, newest first. Raises BadAnswer when the answer is not that feed."""
    body = (text or "").lstrip("﻿ \r\n\t")
    if not body.startswith("<"):
        raise BadAnswer("answered, but not with a feed")
    try:
        root = ET.fromstring(body.encode("utf-8"))
    except Exception:
        raise BadAnswer("answered, but the feed could not be read (not valid XML)") from None
    if root.tag != "rss":
        raise BadAnswer("answered, but not with an RSS feed")
    out: List[Dict[str, Any]] = []
    for e in root.iter("item"):
        title = _text(e.find("title"))
        link = _text(e.find("link"))
        at = when(_text(e.find("pubDate")), region)
        src = e.find("source")
        outlet = _text(src)
        outlet_url = (src.get("url") or "").strip() if src is not None else ""
        if outlet and title.endswith(" - " + outlet):
            title = title[: -len(outlet) - 3].strip()
        if title and link.startswith("https://") and at:
            out.append({"title": title, "url": link, "at": at, "outlet": outlet[:120], "outlet_url": outlet_url[:300]})
    out.sort(key=lambda r: r["at"], reverse=True)
    return out


def search_url(endpoint: str, query: str, edition: tuple) -> str:
    """The search address for one query: the register's address (its scheme, host and path) with the query and the edition's hl, gl and ceid."""
    import httpx
    p = urlsplit(endpoint)
    base = urlunsplit((p.scheme, p.netloc, p.path, "", ""))
    hl, gl, ceid = edition
    return str(httpx.URL(base, params={"q": f"{query} when:1d", "hl": hl, "gl": gl, "ceid": ceid}))


class GoogleNewsAdapter(Adapter):
    sources = ("google-news-rss",)
    name = "Google News search feeds"

    def accepts(self, src: Dict[str, Any]) -> bool:
        return "{query}" in (src.get("endpoint") or "")

    async def fetch(self, http, src: Dict[str, Any], since: Optional[datetime]) -> Any:
        answers, errors = [], []
        for key, _name, query, edition in SEARCHES:
            try:
                answers.append((key, edition[1], (await http.get(search_url(src["endpoint"], query, edition), relay=bool(src.get("relay")))).text))
            except NoAnswer as e:
                errors.append(f"{key}: {e}")
        if not answers:
            raise NoAnswer("no search answered (" + "; ".join(errors[:3]) + ")")
        return answers

    def normalise(self, raw: Any, src: Dict[str, Any]) -> List[Item]:
        out: Dict[str, Item] = {}
        for key, gl, text in raw:
            try:
                rows = parse_google(text, gl)
            except BadAnswer:
                continue
            for r in rows[:MAX_PER_SEARCH]:
                if r["url"] in out:
                    continue
                out[r["url"]] = self.item(src, kind="story", key=r["url"], title=r["title"], as_of=r["at"], url=r["url"],
                                          extra={"outlet": r["outlet"], "outlet_url": r["outlet_url"], "search": key, "edition": gl})
        return sorted(out.values(), key=lambda i: i.as_of, reverse=True)


def _currents_time(v: str) -> Optional[datetime]:
    try:
        return datetime.strptime((v or "").strip(), "%Y-%m-%d %H:%M:%S %z").astimezone(timezone.utc)
    except ValueError:
        return when(v)


class CurrentsAdapter(Adapter):
    sources = ("currents-api",)
    name = "Currents API"

    def accepts(self, src: Dict[str, Any]) -> bool:
        return (src.get("endpoint") or "").startswith("https://")

    async def fetch(self, http, src: Dict[str, Any], since: Optional[datetime]) -> Any:
        key = os.getenv(src.get("key_env") or "CURRENTS_API_KEY", "").strip()
        if not key:
            raise NoAnswer(f"{src.get('key_env') or 'CURRENTS_API_KEY'} is not set on the server")
        return (await http.get(src["endpoint"], conditional=False, headers={"Authorization": key})).text

    def normalise(self, raw: Any, src: Dict[str, Any]) -> List[Item]:
        try:
            body = jsonx.loads(raw or b"{}")
        except jsonx.JSONDecodeError:
            raise BadAnswer("answered, but not with JSON") from None
        if not isinstance(body, dict) or body.get("status") not in ("ok", None) or not isinstance(body.get("news"), list):
            raise BadAnswer("answered, but without a news list" + (f" ({str(body.get('msg') or body.get('status'))[:80]})" if isinstance(body, dict) else ""))
        out: List[Item] = []
        for n in body["news"]:
            if not isinstance(n, dict):
                continue
            url, title, at = str(n.get("url") or "").strip(), " ".join(str(n.get("title") or "").split()), _currents_time(str(n.get("published") or ""))
            if url.startswith(("https://", "http://")) and title and at:
                out.append(self.item(src, kind="story", key=url, title=title[:600], as_of=at, url=url,
                                     extra={"language": str(n.get("language") or "en")[:8]}))
        return out
