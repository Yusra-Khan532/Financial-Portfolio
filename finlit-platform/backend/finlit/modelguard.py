"""Protects the scoring model from being copied by collecting scores company by company.

Each score is public for the company it belongs to, so someone could open every company and rebuild the model by regression. An honest reader opens a
few dozen companies a day; a copier opens thousands. This layer counts DISTINCT companies per visitor per day and per minute and slows the rest:

* a daily budget of distinct companies (higher for a signed-in member, much lower for a visitor already flagged);
* a per-minute budget of NEW companies, which stops a fast sequential crawl while leaving normal browsing alone;
* trap addresses that no page links to and robots.txt forbids: a client that asks for one is a blind crawler, and is flagged for a week.

Re-opening a company already counted today is always free, so refreshing a page or switching tabs never costs anything. Prices and trading data are
market data, not the model, and are not counted. If Redis is down the guard steps aside (reads stay up); the ordinary rate limit still applies.

More room for visitors (task #720): many phones in India share one IPv4 address, so a crowd counts as one visitor. The switch `guard_visitor_room`
(Console > Feature switches, off unless an administrator turns it on, no deploy) gives a visitor's IPv4 address ROOM_VISITOR instead of the visitor
numbers, and lets a trap address hold it for ROOM_FLAG_SECONDS. A signed-in reader, and an IPv6 visitor (counted by a network of their own), keep
theirs either way. Whether it is needed shows in Console > Monitoring: every refusal is counted by kind of reader and reason (guardcount.py).
"""
import asyncio
import hashlib
import ipaddress
import logging
import re
import time
from datetime import datetime, timezone
from typing import Optional, Tuple

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from . import guardcount
from .security import _bucket_ip, client_ip

log = logging.getLogger("finlit.modelguard")

PER_COMPANY = re.compile(r"^/api/(?:stocks|prism)/([A-Za-z0-9&_.\-]{1,24})(?:/([A-Za-z0-9_\-]+))?/?$")
NOT_THE_MODEL = {"price", "trading", "intraday", "logo", "quote"}
SKIP_FIRST = {"search-index", "compare", "screener"}                       # lists and tools, each with its own limits
TRAPS = ("/api/stocks/_all", "/api/stocks/export", "/api/scores", "/api/scores/export", "/api/v1/scores", "/api/prism/export")
FLAG_SECONDS = 7 * 24 * 3600

# distinct companies a day / NEW companies a minute
BUDGET = {"visitor": (300, 40), "member": (1500, 90), "flagged": (30, 4)}

# the switch guard_visitor_room (migration 338, off): a visitor's IPv4 address while it is on
ROOM = "guard_visitor_room"
ROOM_VISITOR = (1000, 120)
ROOM_FLAG_SECONDS = 24 * 3600
SHORT = "day"                  # the value of a mark that lasts ROOM_FLAG_SECONDS
ROOM_READ_SECONDS = 20
_room = {"at": float("-inf"), "on": False, "task": None}


async def read_room(store) -> None:
    """Read the switch. A database that cannot be read leaves it as it was last read."""
    try:
        async with store.pool.acquire(timeout=5) as conn:
            _room["on"] = bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", ROOM))
    except Exception:
        log.info("model guard: the switch %s was not read", ROOM)


def room_on(store) -> bool:
    """The switch as last read. Asked for again in the background every ROOM_READ_SECONDS, so no page ever waits for the database here."""
    if store is not None and time.monotonic() - _room["at"] > ROOM_READ_SECONDS:
        _room["at"] = time.monotonic()
        _room["task"] = asyncio.create_task(read_room(store))
    return _room["on"]


def reset_room() -> None:
    """Read the switch again at the next request (an administrator changed it; tests)."""
    _room["at"] = float("-inf")


def shared_kind(ip: str) -> bool:
    """An IPv4 address, which many people can share."""
    try:
        return ipaddress.ip_address(ip).version == 4
    except ValueError:          # no address known
        return False


async def _flagged(redis, who: str, room: bool) -> bool:
    """Marked for asking a trap address. A mark set while the address has more room lasts one day (SHORT); one set before that, for a week, then
    holds the address on its first day only."""
    if not await redis.exists(f"mg:flag:{who}"):
        return False
    if not room or await redis.get(f"mg:flag:{who}") in (SHORT, SHORT.encode()):
        return True
    return int(await redis.ttl(f"mg:flag:{who}")) > FLAG_SECONDS - ROOM_FLAG_SECONDS


def _day() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d")


def seconds_to_midnight() -> int:
    now = datetime.now(timezone.utc)
    return int(86400 - (now.hour * 3600 + now.minute * 60 + now.second)) + 1


class ModelGuardMiddleware:
    def __init__(self, app: ASGIApp, cookie: str, header: Optional[str] = None):
        self.app, self.cookie, self.header = app, cookie, header

    def identity(self, scope: Scope) -> Tuple[str, bool, bool]:
        ip = _bucket_ip(client_ip(scope, self.header))
        raw = dict(scope["headers"]).get(b"cookie", b"").decode("latin-1", "ignore")
        return hashlib.sha256(ip.encode()).hexdigest()[:20], f"{self.cookie}=" in raw, shared_kind(ip)

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http" or scope["method"] not in ("GET", "HEAD"):
            return await self.app(scope, receive, send)
        path = scope["path"].rstrip("/") or "/"
        redis = getattr(getattr(scope["app"].state, "limiter", None), "redis", None)
        trap = path.lower() in TRAPS
        m = None if trap else PER_COMPANY.match(path)
        if redis is None or not (trap or m):
            return await self.app(scope, receive, send)
        if m and (m.group(1).lower() in SKIP_FIRST or (m.group(2) or "").lower() in NOT_THE_MODEL):
            return await self.app(scope, receive, send)
        who, member, v4 = self.identity(scope)
        try:
            room = v4 and room_on(getattr(scope["app"].state, "store", None))
            if trap:
                await redis.set(f"mg:flag:{who}", SHORT if room else "1", ex=ROOM_FLAG_SECONDS if room else FLAG_SECONDS)
                log.warning("model guard: client %s asked for a trap address (%s) and is flagged for a %s", who, path, "day" if room else "week")
                return await self.app(scope, receive, send)            # the app answers 404 as for any unknown address
            sym = m.group(1).upper()
            flagged = await _flagged(redis, who, room)
            daily, burst = BUDGET["flagged"] if flagged else BUDGET["member"] if member else ROOM_VISITOR if room else BUDGET["visitor"]
            key = f"mg:syms:{who}:{_day()}"
            async with redis.pipeline(transaction=False) as pipe:
                pipe.sadd(key, sym)
                pipe.scard(key)
                pipe.expire(key, 90000)
                added, count, _ = await pipe.execute()
            if not added:
                return await self.app(scope, receive, send)            # a company already opened today: free
            retry = 0
            reason = "day" if count > daily else "minute"
            if count > daily:
                retry = seconds_to_midnight()
            else:
                minute = int(time.time()) // 60
                bkey = f"mg:burst:{who}:{minute}"
                async with redis.pipeline(transaction=False) as pipe:
                    pipe.incr(bkey)
                    pipe.expire(bkey, 70)
                    n, _ = await pipe.execute()
                if n > burst:
                    retry = (minute + 1) * 60 - int(time.time())
            if retry:
                await redis.srem(key, sym)
                await guardcount.count(redis, guardcount.reader_of(scope, flagged, member, v4), reason, who)
                log.warning("model guard: client %s slowed (%d distinct companies today, flagged=%s)", who, count, flagged)
                response = JSONResponse({"status": "rate_limited", "detail": "You have opened a lot of companies very quickly. Please slow down and try again shortly."},
                                        status_code=429, headers={"Retry-After": str(max(retry, 1)), "Cache-Control": "no-store"})
                return await response(scope, receive, send)
        except Exception:                                              # Redis trouble: step aside, never take the site down
            log.warning("model guard unavailable", exc_info=True)
        return await self.app(scope, receive, send)
