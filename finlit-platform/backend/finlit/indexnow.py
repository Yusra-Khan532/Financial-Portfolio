"""Task #664 (search pipeline S4, part 1): IndexNow tells Bing, and the other engines that share IndexNow, which public addresses are new or changed,
so they need not wait to crawl them. Bing knew 1,794 of the sitemap's 8,947 addresses on 13 Dec 2026 (browser prompt P2) and put IndexNow first among
its recommendations.

The key. IndexNow checks that the site owns the addresses with a key file at the site's root. The key is derived from the server's SECRET_KEY (an HMAC
with its own label), so nothing is kept in the repository and nothing has to be set up. It is public by design (served at /<key>.txt) and tells
nothing about the secret.

What is sent (the light job `indexnow`, a few times a day; docs/JOBS.md):
  * every address in the live sitemap that was never sent (on the first run, the whole sitemap, once);
  * a company page whose own figures changed after it was last sent (seo_facts.changed_at; finlit/seofacts.py digest: a new price is no change).
Nothing else, and never an unchanged address twice: IndexNow treats repeated unchanged addresses as spam. At most 10,000 addresses a call (its
limit). Only in production, only addresses on the site's own host, and only once the key file answers.
"""
from __future__ import annotations

import hashlib
import hmac
import html
import logging
import re
from datetime import datetime
from typing import Any, Dict, List, Optional
from urllib.parse import urlsplit

import httpx
from fastapi import FastAPI
from fastapi.responses import PlainTextResponse

log = logging.getLogger(__name__)

ENDPOINT = "https://api.indexnow.org/indexnow"
MAX_URLS = 10_000
LABEL = b"finlit indexnow key v1"
ACCEPTED = (200, 202)   # 202: received, the key is still being checked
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


async def due(conn: Any, listed: List[str]) -> List[str]:
    """Of the listed paths: those never sent, and the company pages whose facts changed after they were sent."""
    sent = {r["path"]: r["sent_at"] for r in await conn.fetch("SELECT path, sent_at FROM indexnow_sent")}
    changed = {f"/stocks/{r['symbol']}": r["changed"] for r in
               await conn.fetch("SELECT symbol, max(changed_at) AS changed FROM seo_facts WHERE changed_at IS NOT NULL GROUP BY symbol")}
    return [p for p in listed if p not in sent or (p in changed and changed[p] > sent[p])]


async def submit(client: httpx.AsyncClient, base: str, k: str, paths: List[str]) -> int:
    """One IndexNow call; returns its HTTP status."""
    body = {"host": urlsplit(base).netloc, "key": k, "keyLocation": f"{base}/{k}.txt", "urlList": [base + p for p in paths]}
    r = await client.post(ENDPOINT, json=body, headers={"Content-Type": "application/json; charset=utf-8"})
    return r.status_code


MARK = ("INSERT INTO indexnow_sent(path, sent_at) VALUES ($1, $2) "
        "ON CONFLICT (path) DO UPDATE SET sent_at = EXCLUDED.sent_at")


async def run(store: Any, settings: Any, client: Optional[httpx.AsyncClient] = None) -> Dict[str, Any]:
    """The job: send what is due. Raises when the key file, the sitemap or IndexNow does not answer as it should, so the job shows as failed and the
    addresses stay due for the next run."""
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
        listed = await listed_paths(client, base)
        if not listed:
            raise RuntimeError(f"the sitemap lists no address on {base}")
        async with store.pool.acquire() as conn:
            started = await conn.fetchval("SELECT now()")   # a change after this moment is sent on the next run
            todo = await due(conn, listed)
        sent = 0
        for i in range(0, len(todo), MAX_URLS):
            chunk = todo[i:i + MAX_URLS]
            status = await submit(client, base, k, chunk)
            if status not in ACCEPTED:
                raise RuntimeError(f"IndexNow answered {status} for {len(chunk)} addresses ({sent} sent before it)")
            async with store.pool.acquire() as conn:
                await conn.executemany(MARK, [(p, started) for p in chunk])
            sent += len(chunk)
        return {"listed": len(listed), "due": len(todo), "sent": sent, "at": started.isoformat() if isinstance(started, datetime) else str(started)}
    finally:
        if own:
            await client.aclose()
