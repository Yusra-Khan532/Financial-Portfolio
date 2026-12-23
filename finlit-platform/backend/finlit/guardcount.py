"""How often the model guard (modelguard.py) turned a reader away, for administrators (task #720).

One hash a day (mg:day:YYYY-MM-DD, India dates) holds the refusals by kind of reader and reason: "day" is the limit on different companies in a day,
"minute" the one on new companies in a minute. Beside it one Redis HyperLogLog a day per kind (mg:seen:YYYY-MM-DD:<kind>) estimates how many different
addresses were turned away: it can say about how many, never which. So one copier refused a thousand times and a crowd of people behind one or many
addresses can be told apart. No address, page, member or User-Agent is kept.

    GET /api/admin/model-guard?days=14   administrators: newest day first (Console > Monitoring)
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from starlette.types import Scope

from .auth.routes import NO_STORE, Ctx, admin_ctx
from .crawlers import bot_of

log = logging.getLogger("finlit.modelguard")
IST = ZoneInfo("Asia/Kolkata")
DAYS_KEPT = 100
READERS = ("visitor4", "visitor6", "member", "bot", "flagged")
REASONS = ("day", "minute")


def day_of(now: Optional[datetime] = None) -> str:
    return (now or datetime.now(IST)).astimezone(IST).date().isoformat()


def reader_of(scope: Scope, flagged: bool, member: bool, v4: bool) -> str:
    """The kind of reader turned away. A bot is one that names itself in its User-Agent (crawlers.py)."""
    if flagged:
        return "flagged"
    if bot_of(dict(scope["headers"]).get(b"user-agent", b"").decode("latin-1")[:400]):
        return "bot"
    return "member" if member else "visitor4" if v4 else "visitor6"


async def count(redis: Any, reader: str, reason: str, who: str) -> None:
    """Add one refusal. `who` is the guard's own digest of the address; only the estimate sees it. A fault here never changes the answer."""
    day = day_of()
    try:
        async with redis.pipeline(transaction=False) as pipe:
            pipe.hincrby(f"mg:day:{day}", f"{reader}|{reason}", 1)
            pipe.expire(f"mg:day:{day}", DAYS_KEPT * 86400)
            pipe.pfadd(f"mg:seen:{day}:{reader}", who)
            pipe.expire(f"mg:seen:{day}:{reader}", DAYS_KEPT * 86400)
            await pipe.execute()
    except Exception:
        log.debug("a refusal was not counted", exc_info=True)


admin = APIRouter(prefix="/api/admin")


@admin.get("/model-guard")
async def refusals(request: Request, days: int = 14, ctx: Ctx = Depends(admin_ctx)):
    """Refusals per day (India dates), newest first: {date, refused: {reader: {day, minute, addresses}}}. A kind with none is left out."""
    days = max(1, min(days, DAYS_KEPT))
    redis, today, out = request.app.state.store.redis, datetime.now(IST), []   # type: Any, datetime, List[Dict[str, Any]]
    for i in range(days):
        day = day_of(today - timedelta(days=i))
        raw = {(k.decode() if isinstance(k, bytes) else str(k)): int(v) for k, v in (await redis.hgetall(f"mg:day:{day}")).items()}
        refused = {}
        for reader in READERS:
            n = {reason: raw.get(f"{reader}|{reason}", 0) for reason in REASONS}
            if any(n.values()):
                refused[reader] = {**n, "addresses": int(await redis.pfcount(f"mg:seen:{day}:{reader}"))}
        out.append({"date": day, "refused": refused})
    from . import modelguard
    await modelguard.read_room(request.app.state.store)
    return JSONResponse({"days": out, "room": modelguard.room_on(None)}, headers=NO_STORE)
