"""The crawler lane (#899, 22 Dec 2026): a crawler's request never builds a report on the visitor lane.

crawlers.CrawlerCount names the bot a request claims to be (crawlers.bot_of) and sets BOT for that request only. While it is set, Store.enqueue
puts a build on the low pre-warm queue (drain-queue takes it only when no visitor waits) instead of the visitor lane, and never raises the reader
flag that the bulk jobs and the FinEdge capture give way to; the dedupe keys a crawler sets (refresh, repair, complete) are its own (key()), so a
visitor who comes next is never held back by them. The MCP connector's requests (/mcp: a member's or an administrator's tool call, and the
connector's own calls to the site's routes, user-agent finlit-mcp) stay on the visitor lane.

Each build a bot class queued is counted in the crawler day hash (crawl:day:YYYY-MM-DD, field "<bot>|build"; Console > Monitoring).
"""
from __future__ import annotations

import logging
from contextvars import ContextVar
from datetime import datetime
from typing import Any, Optional
from zoneinfo import ZoneInfo

log = logging.getLogger("finlit.botlane")
IST = ZoneInfo("Asia/Kolkata")
KEY = "crawl:day:"
DAYS_KEPT = 100
BOT: ContextVar[Optional[str]] = ContextVar("finlit_crawler", default=None)


def current() -> Optional[str]:
    """The bot this request comes from, or None (a person, the MCP connector, a job: anything outside a crawler's request)."""
    return BOT.get()


def key(k: str) -> str:
    """A dedupe key as this request should set it: a crawler's own ("bot:" + k), so it never holds back a visitor's build."""
    return "bot:" + k if BOT.get() else k


def day_key(now: Optional[datetime] = None) -> str:
    return KEY + (now or datetime.now(IST)).astimezone(IST).date().isoformat()


async def count_build(redis: Any, bot: str, now: Optional[datetime] = None) -> None:
    k = day_key(now)
    async with redis.pipeline(transaction=False) as pipe:
        pipe.hincrby(k, f"{bot}|build", 1)
        pipe.expire(k, DAYS_KEPT * 86400)
        await pipe.execute()
