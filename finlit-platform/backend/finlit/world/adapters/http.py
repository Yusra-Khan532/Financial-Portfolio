"""How every Global Desk adapter asks a source (docs/WORLD.md, Part 22). One place for the manners, so no adapter can over-poll:

  * one httpx client, a plain User-Agent naming FinLit, a time-out on every request (REQUEST_S);
  * per-host caps: one request at a time to a host, at least GAP_S between two requests to it, and at most PER_RUN requests to it in one run
    (a run that needs more stops asking that host and says so);
  * conditional requests: the ETag and Last-Modified a source sent are kept in Redis with the answer, so an unchanged feed answers 304 and costs
    it almost nothing; the kept copy is used as the answer. A request made with conditional=False is neither sent conditionally nor kept (Part 3:
    a one-off page such as a PIB release, read once for its time, never fills Redis);
  * the relay: a source whose register row says relay (its host refuses the AWS server's address) is asked through FinLit's Cloudflare Worker
    (deploy/amfi-relay/, GET /fetch?u=<address>, X-Relay-Key) when AMFI_RELAY_URL is set; when the relay is not set, or refuses, it is asked
    directly.
"""
from __future__ import annotations

import asyncio
import hashlib
import os
import time
from dataclasses import dataclass, field
from typing import Any, Dict, Optional
from urllib.parse import quote, urlsplit

import httpx
from ... import jsonx
from .base import BadAnswer, NoAnswer

UA = "FinLit/1.0 (+https://finlitventures.com; Global Desk)"   # product/version first: FRED drops a request without it (world/series.py)
REQUEST_S = 15.0
GAP_S = 1.0
PER_RUN = 20
KEEP_S = 7 * 86400          # how long a kept answer (for a 304) is held
MAX_KEEP_BYTES = 2_000_000  # answers larger than this are not kept (bulk files)


@dataclass
class Answer:
    url: str
    status: int
    text: str
    headers: Dict[str, str]
    not_modified: bool = False
    via: str = "direct"


@dataclass
class _Host:
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    last: float = 0.0
    count: int = 0


class Http:
    def __init__(self, client: Optional[httpx.AsyncClient] = None, redis: Any = None, gap_s: float = GAP_S, per_run: int = PER_RUN,
                 relay: Optional[str] = None, relay_key: Optional[str] = None):
        self._own = client is None
        self.client = client or httpx.AsyncClient(timeout=REQUEST_S, follow_redirects=True, headers={"User-Agent": UA})
        self.redis = redis
        self.gap_s, self.per_run = gap_s, per_run
        self.relay = (relay if relay is not None else os.getenv("AMFI_RELAY_URL", "")).strip().rstrip("/")
        self.relay_key = (relay_key if relay_key is not None else os.getenv("AMFI_RELAY_KEY", "")).strip()
        self.hosts: Dict[str, _Host] = {}
        self.calls = 0

    async def close(self) -> None:
        if self._own:
            await self.client.aclose()

    async def __aenter__(self) -> "Http":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.close()

    def _key(self, url: str) -> str:
        return "world:http:" + hashlib.sha256(url.encode()).hexdigest()[:40]

    async def _kept(self, url: str) -> Optional[Dict[str, Any]]:
        if self.redis is None:
            return None
        try:
            raw = await self.redis.get(self._key(url))
            return jsonx.loads(raw) if raw else None
        except Exception:
            return None

    async def _keep(self, url: str, r: httpx.Response) -> None:
        if self.redis is None or len(r.content) > MAX_KEEP_BYTES:
            return
        etag, lm = r.headers.get("etag"), r.headers.get("last-modified")
        if not etag and not lm:
            return
        try:
            await self.redis.set(self._key(url), jsonx.dumps({"etag": etag, "lm": lm, "text": r.text, "ct": r.headers.get("content-type", "")}), ex=KEEP_S)
        except Exception:
            pass

    async def get(self, url: str, params: Optional[Dict[str, str]] = None, relay: bool = False, conditional: bool = True,
                  headers: Optional[Dict[str, str]] = None) -> Answer:
        full = str(httpx.URL(url, params=params)) if params else url
        host = urlsplit(full).hostname or ""
        h = self.hosts.setdefault(host, _Host())
        async with h.lock:
            if h.count >= self.per_run:
                raise NoAnswer(f"not asked: {host} already had {self.per_run} requests this run (the per-host cap)")
            wait = self.gap_s - (time.monotonic() - h.last)
            if wait > 0:
                await asyncio.sleep(wait)
            h.count += 1
            self.calls += 1
            try:
                return await self._ask(full, relay, conditional, headers or {})
            finally:
                h.last = time.monotonic()

    async def download(self, url: str, sink: Any, max_bytes: int) -> int:
        """A bulk file (Part 5: GDELT's 15-minute zips) streamed into `sink`, a file object, in 64 KB pieces, so it never sits in memory whole;
        the same per-host manners as get() (one at a time, GAP_S apart, PER_RUN a run), never kept in Redis. Returns the bytes written. An HTTP
        error raises NoAnswer with `.status` set (GDELT answers 404 for a file its manifest names before it is up); more than max_bytes raises
        BadAnswer."""
        host = urlsplit(url).hostname or ""
        h = self.hosts.setdefault(host, _Host())
        async with h.lock:
            if h.count >= self.per_run:
                raise NoAnswer(f"not asked: {host} already had {self.per_run} requests this run (the per-host cap)")
            wait = self.gap_s - (time.monotonic() - h.last)
            if wait > 0:
                await asyncio.sleep(wait)
            h.count += 1
            self.calls += 1
            n = 0
            try:
                async with self.client.stream("GET", url, headers={"User-Agent": UA}) as r:
                    if r.status_code >= 400:
                        e = NoAnswer(f"answered HTTP {r.status_code}")
                        e.status = r.status_code        # type: ignore[attr-defined]
                        raise e
                    async for chunk in r.aiter_bytes(65536):
                        n += len(chunk)
                        if n > max_bytes:
                            raise BadAnswer(f"the file is larger than {max_bytes:,} bytes")
                        sink.write(chunk)
            except httpx.TimeoutException:
                raise NoAnswer(f"no answer within {REQUEST_S:g} s") from None
            except httpx.HTTPError as e:
                raise NoAnswer(f"could not connect ({type(e).__name__})") from None
            finally:
                h.last = time.monotonic()
            return n

    async def _ask(self, url: str, relay: bool, conditional: bool, headers: Dict[str, str]) -> Answer:
        kept = await self._kept(url) if conditional else None
        hdr = {"User-Agent": UA, **dict(headers)}     # FinLit names itself on every request, a client handed in (tests, a shared one) too
        if kept:
            if kept.get("etag"):
                hdr["If-None-Match"] = kept["etag"]
            if kept.get("lm"):
                hdr["If-Modified-Since"] = kept["lm"]
        via = "direct"
        r: Optional[httpx.Response] = None
        if relay and self.relay:
            try:
                rr = await self.client.get(f"{self.relay}/fetch?u={quote(url, safe='')}", headers={**hdr, "X-Relay-Key": self.relay_key})
                if rr.status_code not in (401, 403, 404):       # the relay refusing this host: ask directly instead
                    r, via = rr, "relay"
            except httpx.HTTPError:
                r = None
        if r is None:
            try:
                r = await self.client.get(url, headers=hdr or None)
            except httpx.TimeoutException:
                raise NoAnswer(f"no answer within {REQUEST_S:g} s") from None
            except httpx.HTTPError as e:
                raise NoAnswer(f"could not connect ({type(e).__name__})") from None
        if r.status_code == 304 and kept:
            return Answer(url, 304, kept.get("text") or "", {"content-type": kept.get("ct") or ""}, True, via)
        if r.status_code >= 400:
            raise NoAnswer(f"answered HTTP {r.status_code}", status=r.status_code)
        if conditional:
            await self._keep(url, r)
        return Answer(url, r.status_code, r.text, {k.lower(): v for k, v in r.headers.items()}, False, via)
