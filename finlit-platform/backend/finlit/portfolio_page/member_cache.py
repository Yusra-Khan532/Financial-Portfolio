"""Task #660 A1a: a member's own computed portfolio answers, kept for 5 minutes.

The owner's rule (13 Dec 2026): "cache only the computed results (portfolio score, risk, overview) per member for 5 minutes, keyed to the holdings; never
store or cache quantities themselves. Clear it when holdings change."

- What is kept: the answer the route already sends (the score's words and figures; the risk figures by value, which are shares in percent and betas).
  Never the request, never a quantity.
- The key: the member, the member's holdings generation and an HMAC (the server's SECRET_KEY) of the route, the plan, the week and the request body.
  The HMAC cannot be turned back into the quantities without the server's key, and it changes whenever any share or quantity changes.
- Clearing: PUT /api/me/portfolio, Clear portfolio and Undo (auth.routes.save_state for "portfolio") bump the member's generation, so every answer kept
  for the old holdings stops being read at once; it then runs out within 5 minutes.
- One member's answers are never read for another member or another plan: the member id and the plan are in the key.
- Answer at once, refresh behind (01_WHY_STILL_OPEN A1a: "answer from the cache within 1 s and refresh in the background"): an answer older than its
  fresh time is still sent at once, and one background run (a lock per key) works it out again and keeps it for another 5 minutes.
- Redis down: nothing is kept and the answer is worked out as before.

The answers that hold no member data (/page, /risk without quantities, /overview) keep their own shared caches by share names and plan.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import logging
from typing import Awaitable, Callable, Optional, Set, Tuple

Work = Callable[[], Awaitable[Tuple[bytes, bool]]]    # the answer to send, and whether it may be kept

TTL_SECONDS = 5 * 60
GEN_TTL_SECONDS = 24 * 3600     # longer than any kept answer, so a generation never falls back to one whose answers are still kept
FRESH_SECONDS = 2 * 60          # older than this, the kept answer is still sent at once and worked out again behind it
PREFIX = "pfmem"
log = logging.getLogger("finlit.portfolio_page.member_cache")
_running: Set["asyncio.Task[None]"] = set()     # background refreshes, held so they are not dropped before they finish


def _gen_key(user_id: str) -> str:
    return f"{PREFIX}:gen:{user_id}"


async def key_for(redis, secret: str, route: str, user_id: str, plan: str, week: str, body: bytes) -> Optional[str]:
    """The Redis key for this member's answer, or None when Redis cannot be read (then nothing is kept)."""
    try:
        gen = int(await redis.get(_gen_key(user_id)) or 0)
    except Exception:
        return None
    mac = hmac.new(secret.encode(), b"\0".join([route.encode(), plan.encode(), week.encode(), body]), hashlib.sha256).hexdigest()[:40]
    return f"{PREFIX}:{route}:{user_id}:{gen}:{mac}"


async def read(redis, key: Optional[str]) -> Optional[bytes]:
    if not key:
        return None
    try:
        return await redis.get(key)
    except Exception:
        return None


async def keep(redis, key: Optional[str], payload: bytes, ttl: int = TTL_SECONDS) -> None:
    if not key:
        return
    try:
        await redis.set(key, payload, ex=ttl)
    except Exception:
        pass


async def holdings_changed(redis, user_id: str) -> None:
    """Called whenever the member's saved holdings change: the answers kept for the old holdings are no longer read."""
    try:
        await redis.incr(_gen_key(user_id))
        await redis.expire(_gen_key(user_id), GEN_TTL_SECONDS)
    except Exception:
        pass


async def answer(redis, key: Optional[str], work: Work, ttl: int = TTL_SECONDS, fresh: int = FRESH_SECONDS) -> bytes:
    """The kept answer when there is one (and, when it is older than `fresh` seconds, one refresh behind it); otherwise `work()` now, kept for `ttl`
    seconds when `work` says it may be (an answer with companies still being prepared is not kept: it is asked again soon)."""
    hit = await read(redis, key)
    if hit is not None:
        try:
            left = await redis.ttl(key)
        except Exception:
            left = ttl
        if left is not None and 0 <= left < ttl - fresh:
            _refresh(redis, key, work, ttl)
        return hit
    payload, ok = await work()
    if ok:
        await keep(redis, key, payload, ttl)
    return payload


def _refresh(redis, key: str, work: Work, ttl: int) -> None:
    async def run() -> None:
        try:
            if not await redis.set(key + ":busy", 1, nx=True, ex=60):   # one refresh per answer at a time
                return
            payload, ok = await work()
            if ok:
                await keep(redis, key, payload, ttl)
        except Exception:
            log.warning("background refresh of a kept portfolio answer failed; the next ask works it out", exc_info=True)
    t = asyncio.get_running_loop().create_task(run())
    _running.add(t)
    t.add_done_callback(_running.discard)
