"""robots.txt for the Global Desk's page readers (docs/WORLD.md, Part 3, decision D34).

Feeds and data services (RSS, Atom, JSON, XML) are published for programs to read, so they are read as published. A public web page that FinLit
reads for its links (method "page": OFAC's recent actions, the People's Bank of China's press releases, a PIB release read for its time) is read
only when the site's robots.txt lets FinLit's User-Agent read that address. The answer is kept in Redis for a day per host, so a site is asked for
its robots.txt at most once a day; the request goes through the same Http as the page (one at a time per host, the per-run cap).

Missing file (any 4xx): every address may be read (RFC 9309). The site not answering or answering 5xx: nothing is read from it this run, and the
check is made again next run (the result is not kept).
"""
from __future__ import annotations

import urllib.robotparser
from typing import Any, Dict, Optional
from urllib.parse import urlsplit

from .base import BadAnswer, NoAnswer
from .http import UA

KEEP_S = 86400
_local: Dict[str, str] = {}         # when there is no Redis (tests, a one-off check): kept for the life of the process


def _key(host: str) -> str:
    return "world:robots:" + host


async def _rules(http: Any, scheme: str, host: str) -> Optional[str]:
    """The robots.txt text for a host ("" for none), from Redis when kept; None when the site could not be asked."""
    redis = getattr(http, "redis", None)
    try:
        kept = await redis.get(_key(host)) if redis is not None else _local.get(host)
    except Exception:
        kept = None
    if kept is not None:
        return kept.decode() if isinstance(kept, bytes) else str(kept)
    try:
        text = (await http.get(f"{scheme}://{host}/robots.txt", conditional=False)).text
    except NoAnswer as e:
        if e.status is not None and 400 <= e.status < 500:
            text = ""
        else:
            return None
    if redis is not None:
        try:
            await redis.set(_key(host), text, ex=KEEP_S)
        except Exception:
            pass
    else:
        _local[host] = text
    return text


def allows(text: str, url: str, agent: str = UA) -> bool:
    if not text.strip():
        return True
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(text.splitlines())
    return rp.can_fetch(agent, url)


async def check(http: Any, url: str) -> None:
    """Raises BadAnswer, in words for the Console, when robots.txt asks automated readers to stay off this address or could not be read."""
    p = urlsplit(url)
    host = p.hostname or ""
    text = await _rules(http, p.scheme or "https", host)
    if text is None:
        raise BadAnswer(f"robots.txt on {host} could not be read; the page is not read this run")
    if not allows(text, url):
        raise BadAnswer(f"robots.txt on {host} asks automated readers to stay off this page, so FinLit does not read it")
