"""Saved lists' spread and risk, worked out each morning (task #929, the packs' Speed: "work out score and risk for saved lists at night and keep the
answer"). Worker: `portfolio-notes --warm`.

Only the two answers that hold no member data are kept (share names in, percentages and betas out: portfolio_page.api page_key and risk_key), in the same
shared copies the routes read, until the evening's new closes. The answers by value and the portfolio score use quantities, so by the owner's rule
(member_cache) they are kept for 5 minutes only and are not worked out here; both reuse the price records this run has read. One list at a time, a
deadline, no provider call for a company."""

from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import Any, Dict
from zoneinfo import ZoneInfo

log = logging.getLogger("finlit.portfolio_pages.warm")
SEEN_DAYS = 14
UNTIL_HOUR = 19          # IST: the evening's closes are stored after this


class _Open:
    async def hit(self, *_a: Any, **_k: Any):
        return True, 0


def seconds_left(now: datetime) -> int:
    end = now.replace(hour=UNTIL_HOUR, minute=0, second=0, microsecond=0)
    return int(((end if end > now else end + timedelta(days=1)) - now).total_seconds())


async def run(store, settings, max_minutes: float = 8.0) -> Dict[str, int]:
    from ..auth.service import ANON
    from ..diversification import api as div
    from ..portfolio_page import api as pp
    from . import lists
    t0, out, done = time.monotonic(), {"lists": 0, "worked": 0, "failed": 0, "left": 0}, set()
    request: Any = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(store=store, settings=settings, limiter=_Open())), headers={}, scope={"type": "http", "state": {"client_ip": "127.0.0.1"}})
    async with store.pool.acquire() as conn:
        users = [r["id"] for r in await conn.fetch("SELECT u.id FROM users u JOIN user_state s ON s.user_id = u.id WHERE u.status = 'active' AND s.portfolio IS NOT NULL "
                                                   "AND u.last_login_at > now() - make_interval(days => $1) ORDER BY u.last_login_at DESC", SEEN_DAYS)]
    for uid in users:
        syms = list(await lists.saved(store.pool, uid))[:pp.MAX_SYMBOLS]
        name = tuple(sorted(syms))
        if not syms or name in done:
            continue
        done.add(name)
        out["lists"] += 1
        if time.monotonic() - t0 > max_minutes * 60:
            out["left"] += 1
            continue
        week, ttl = div.unfinished_week(div.now_ist()), seconds_left(datetime.now(ZoneInfo("Asia/Kolkata")))
        keys = (pp.page_key(syms, week), pp.risk_key(syms, week))
        try:
            await store.redis.delete(*keys)        # worked out on the night's closes, not kept from the evening before
            await pp.page(request, pp.PageIn(symbols=syms), ANON)
            await pp.risk_page(request, pp.RiskIn(symbols=syms), ANON)
            for k in keys:
                await store.redis.expire(k, ttl)
            out["worked"] += 1
        except Exception:      # one list's trouble must not stop the rest
            out["failed"] += 1
            log.warning("a saved list could not be worked out ahead", exc_info=True)
    return out
