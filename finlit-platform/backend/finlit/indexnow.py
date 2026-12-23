"""Task #664 (search pipeline S4, part 1): IndexNow tells Bing, and the other engines that share IndexNow, which public addresses are new or changed,
so they need not wait to crawl them. Bing knew 1,794 of the sitemap's 8,947 addresses on 13 Dec 2026 (browser prompt P2) and put IndexNow first among
its recommendations.

The key. IndexNow checks that the site owns the addresses with a key file at the site's root. The key is derived from the server's SECRET_KEY (an HMAC
with its own label), so nothing is kept in the repository and nothing has to be set up. It is public by design (served at /<key>.txt) and tells
nothing about the secret.

What is sent (the light job `indexnow`, a few times a day; docs/JOBS.md):
  * a company page whose own figures changed after it was last sent (seo_facts.changed_at; finlit/seofacts.py digest: a new price is no change);
  * an address of the live sitemap that was never sent. IndexNow's FAQ says it is not meant for every address of a site at once, so these go a few
    at a time (NEVER_SENT_A_RUN), companies whose figures changed most recently first: about 1,500 a day, the 11,418 of 22 Dec 2026 in about 8 days.
Nothing else, and never an unchanged address twice: IndexNow treats repeated unchanged addresses as spam. Only in production, only addresses on the
site's own host, and only once the key file answers.

The first call (22 Dec 2026: the first run sent 10,000 addresses and was answered 403, key not valid, though the key file answered). Until IndexNow has
accepted something, a run sends one address, the home page. Refused with 403: the run ends as `waiting` with IndexNow's own words, and for GRACE_H hours
from the first refusal that is no broken job, because the engine may not have read the key file yet; after that it fails like any other job. Answered
202 (key still being checked): the rest waits for the next run. Answered 200: the run goes on.
"""
from __future__ import annotations

import hashlib
import hmac
import html
import logging
import re
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote, urlsplit

import httpx
from fastapi import FastAPI
from fastapi.responses import PlainTextResponse

log = logging.getLogger(__name__)

ENDPOINT = "https://api.indexnow.org/indexnow"
MAX_URLS = 500            # addresses a call (IndexNow's own limit is 10,000)
CHANGED_A_RUN = 2_000     # changed company pages a run; the rest stay due
NEVER_SENT_A_RUN = 250    # addresses never sent before, a run: the first backlog goes out over days
GRACE_H = 48              # a 403 before IndexNow ever accepted a call is no broken job for this long
REFUSED_KEY = "indexnow:refused-since"   # Redis: when the first of those refusals came (unix seconds)
LABEL = b"finlit indexnow key v1"
ACCEPTED = (200, 202)   # 202: received, the key is still being checked
URL_SAFE = "/%:@!$&'()*+,;=-._~?"   # what RFC 3986 allows in a path and query as it is, and an escape already there; anything else is escaped
LOC = re.compile(r"<loc>([^<]{1,2048})</loc>")


def key(secret: str) -> str:
    """The site's IndexNow key: 32 hex characters derived from SECRET_KEY. The same secret always gives the same key."""
    return hmac.new(secret.encode("utf-8"), LABEL, hashlib.sha256).hexdigest()[:32]


def mount(app: FastAPI, settings: Any) -> str:
    """Serve the key file at /<key>.txt. Call before the website's catch-all route. Returns the key."""
    k = key(settings.secret_key)

    @app.api_route(f"/{k}.txt", methods=["GET", "HEAD"], include_in_schema=False)
    async def indexnow_key() -> PlainTextResponse:
        return PlainTextResponse(k, headers={"Cache-Control": "public, max-age=86400"})

    return k


def sitemap_paths(xml: str, base: str) -> List[str]:
    """The addresses a sitemap lists on the site's own host, as paths ("/", "/stocks/TCS"), each once, in the sitemap's order."""
    want = urlsplit(base)
    out: Dict[str, None] = {}
    for loc in LOC.findall(xml):
        u = urlsplit(html.unescape(loc.strip()))
        if u.scheme == want.scheme and u.netloc == want.netloc:
            out.setdefault((u.path or "/") + (f"?{u.query}" if u.query else ""), None)
    return list(out)


async def listed_paths(client: httpx.AsyncClient, base: str) -> List[str]:
    """Every address the live sitemap lists. Since task #664 part 3 /sitemap.xml is an index: each of its parts on the site's own host is read (a part
    that does not answer 200 stops the job, so nothing is sent from half a list); a flat sitemap is read as it is."""
    r = await client.get(f"{base}/sitemap.xml")
    if r.status_code != 200:
        return []
    if "<sitemapindex" not in r.text:
        return sitemap_paths(r.text, base)
    out: Dict[str, None] = {}
    for part in sitemap_paths(r.text, base):
        rp = await client.get(base + part)
        if rp.status_code != 200:
            raise RuntimeError(f"the sitemap part {part} answered {rp.status_code}: nothing sent from half a list")
        for p in sitemap_paths(rp.text, base):
            out.setdefault(p, None)
    return list(out)


async def due(conn: Any, listed: List[str]) -> Tuple[List[str], List[str]]:
    """Of the listed paths: the company pages whose facts changed after they were sent (oldest change first), and those never sent (companies by their
    latest change, newest first, then the sitemap's order)."""
    sent = {r["path"]: r["sent_at"] for r in await conn.fetch("SELECT path, sent_at FROM indexnow_sent")}
    changed = {f"/stocks/{r['symbol']}": r["changed"] for r in
               await conn.fetch("SELECT symbol, max(changed_at) AS changed FROM seo_facts WHERE changed_at IS NOT NULL GROUP BY symbol")}
    again = sorted((p for p in listed if p in sent and p in changed and changed[p] > sent[p]), key=lambda p: changed[p])
    never = [p for p in listed if p not in sent]
    return again, sorted((p for p in never if p in changed), key=lambda p: changed[p], reverse=True) + [p for p in never if p not in changed]


def said(r: httpx.Response, k: str) -> str:
    """What IndexNow answered, in its own words: at most 300 characters on one line, the key cut out."""
    text = r.text
    try:
        d = r.json()
        parts = [str(d[x]) for x in ("errorCode", "code", "message") if d.get(x)] if isinstance(d, dict) else []
        text = ": ".join(parts) or text
    except ValueError:
        pass
    text = " ".join(re.sub(re.escape(k), "<key>", text, flags=re.I).split())
    return text[:300] or "no text"


async def submit(client: httpx.AsyncClient, base: str, k: str, paths: List[str]) -> httpx.Response:
    """One IndexNow call. No keyLocation: the key file is at the root, where IndexNow looks by itself (its documentation's recommended option 1)."""
    body = {"host": urlsplit(base).netloc, "key": k, "urlList": [base + quote(p, safe=URL_SAFE) for p in paths]}
    return await client.post(ENDPOINT, json=body, headers={"Content-Type": "application/json; charset=utf-8"})


class Refused(RuntimeError):
    """IndexNow did not accept a call."""

    def __init__(self, status: int, words: str, n: int, sent: int):
        super().__init__(f"IndexNow answered {status} for {n} address{'' if n == 1 else 'es'} ({sent} sent before it): {words}")
        self.status = status


MARK = ("INSERT INTO indexnow_sent(path, sent_at) VALUES ($1, $2) "
        "ON CONFLICT (path) DO UPDATE SET sent_at = EXCLUDED.sent_at")


async def _refused_for_h(redis: Any) -> float:
    """Hours since IndexNow first refused this site's key (the first refusal starts the count)."""
    now = time.time()
    await redis.set(REFUSED_KEY, str(now), nx=True, ex=60 * 86400)
    since = await redis.get(REFUSED_KEY)
    return (now - float(since)) / 3600 if since is not None else 0.0


async def run(store: Any, settings: Any, client: Optional[httpx.AsyncClient] = None) -> Dict[str, Any]:
    """The job: send what is due. Raises when the key file, the sitemap or IndexNow does not answer as it should, so the job shows as failed and the
    addresses stay due for the next run. {"waiting": why} instead while IndexNow has not accepted the key yet (see the module's text)."""
    base = settings.public_site_url.rstrip("/")
    if not settings.is_production or not base.startswith("https://"):
        return {"skipped": "not production"}
    k = key(settings.secret_key)
    own = client is None
    client = client or httpx.AsyncClient(timeout=60, headers={"User-Agent": "FinLit IndexNow"}, follow_redirects=False)
    try:
        r = await client.get(f"{base}/{k}.txt")
        if r.status_code != 200 or r.text.strip() != k:
            raise RuntimeError(f"the key file {base}/<key>.txt answered {r.status_code}, not the key: IndexNow would refuse the call")
        if "noindex" in r.headers.get("x-robots-tag", "").lower():
            raise RuntimeError(f"the key file {base}/<key>.txt carries noindex: IndexNow may refuse the call")
        try:   # the companies' days for the sitemap, worked out here because a job may take the time the website may not (finlit/sitemapdays.py)
            from . import sitemapdays
            await sitemapdays.refresh(store)
        except Exception:
            log.warning("the companies' sitemap days could not be refreshed; the earlier ones stay", exc_info=True)
        listed = await listed_paths(client, base)
        if not listed:
            raise RuntimeError(f"the sitemap lists no address on {base}")
        async with store.pool.acquire() as conn:
            started = await conn.fetchval("SELECT now()")   # a change after this moment is sent on the next run
            again, never = await due(conn, listed)
            first = not await conn.fetchval("SELECT EXISTS (SELECT 1 FROM indexnow_sent)")   # IndexNow never accepted anything yet
        sent = 0

        async def send(chunk: List[str]) -> int:
            nonlocal sent
            r = await submit(client, base, k, chunk)
            if r.status_code not in ACCEPTED:
                raise Refused(r.status_code, said(r, k), len(chunk), sent)
            async with store.pool.acquire() as conn:
                await conn.executemany(MARK, [(p, started) for p in chunk])
            sent += len(chunk)
            return r.status_code

        def out(**more: Any) -> Dict[str, Any]:
            return {"listed": len(listed), "due": len(again) + len(never), "sent": sent, "left": len(again) + len(never) - sent,
                    "at": started.isoformat() if isinstance(started, datetime) else str(started), **more}

        todo = again[:CHANGED_A_RUN] + never[:NEVER_SENT_A_RUN]
        if first:
            home = "/" if "/" in never else never[0]
            try:
                status = await send([home])
            except Refused as e:
                if e.status != 403:
                    raise
                hours = await _refused_for_h(store.redis)
                if hours >= GRACE_H:
                    raise
                return out(waiting=f"{e}. Nothing else was sent; the next run asks again (refused for {hours:.0f} h so far, a failure from {GRACE_H} h)")
            await store.redis.delete(REFUSED_KEY)
            if status == 202:
                return out(note="IndexNow took the home page and is still checking the key; the rest follows from the next run")
            todo = [p for p in todo if p != home]
        for i in range(0, len(todo), MAX_URLS):
            await send(todo[i:i + MAX_URLS])
        return out()
    finally:
        if own:
            await client.aclose()
