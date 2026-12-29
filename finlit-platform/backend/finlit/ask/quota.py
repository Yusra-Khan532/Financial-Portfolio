"""Ask FinLit AI: each member's monthly allowance of questions (founder, 17 Nov 2026: Silver 50 and Gold 100 a month, now by plan: Combined 60, Gold 500, Platinum 1000, the owner
22 Dec 2026, entitlements.AI_QUESTIONS_BY_PLAN; Basic has none:
Basic members keep the instant listed questions only), and, apart from it, of AI summaries of the FinLit Prism card (task #228, team note of
19 Nov 2026: 10 a month on Silver and Gold, "keeping it seperate from chatbot question limit").

A question is taken from the allowance when its answer starts (`take`), atomically, so two tabs cannot both use the last one. If the answer could not be
given at all (the AI service failed before writing anything), it is given back (`give_back`). The month is the calendar month in India (IST)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, Literal, Optional
from zoneinfo import ZoneInfo

from ..auth.entitlements import AI_QUESTIONS_BY_PLAN, LIMITS, sees_all

IST = ZoneInfo("Asia/Kolkata")
Kind = Literal["question", "summary"]
# Each kind has its own table and its own plan limit. Fixed statements per kind (no table name is ever built from input).
_LIMIT_KEY = {"question": "ai_questions_per_month", "summary": "ai_summaries_per_month"}
_SQL = {
    "question": {
        "used": "SELECT used FROM ai_usage WHERE user_id = $1 AND month = $2",
        "take": "INSERT INTO ai_usage (user_id, month, used) VALUES ($1, $2, 1) "
                "ON CONFLICT (user_id, month) DO UPDATE SET used = ai_usage.used + 1, updated_at = now() WHERE ai_usage.used < $3 RETURNING used",
        "give_back": "UPDATE ai_usage SET used = GREATEST(used - 1, 0), updated_at = now() WHERE user_id = $1 AND month = $2",
    },
    "summary": {
        "used": "SELECT used FROM ai_summary_usage WHERE user_id = $1 AND month = $2",
        "take": "INSERT INTO ai_summary_usage (user_id, month, used) VALUES ($1, $2, 1) "
                "ON CONFLICT (user_id, month) DO UPDATE SET used = ai_summary_usage.used + 1, updated_at = now() WHERE ai_summary_usage.used < $3 RETURNING used",
        "give_back": "UPDATE ai_summary_usage SET used = GREATEST(used - 1, 0), updated_at = now() WHERE user_id = $1 AND month = $2",
    },
}


def month_of(now: Optional[datetime] = None) -> date:
    d = (now or datetime.now(IST)).astimezone(IST).date()
    return d.replace(day=1)


def next_month(m: date) -> date:
    return date(m.year + (m.month == 12), m.month % 12 + 1, 1)


def allowance(ctx, kind: Kind = "question") -> int:
    """Questions (or AI summaries) a month for this member's plan. An administrator counts as the top plan, Platinum (task #875, 22 Dec 2026, the
    coordinator: was Gold's figure; Platinum's 1000 since the owner's 22 Dec figures), or as the plan being previewed with "view as".
    Task #565: questions follow the plan itself where the Plans page gives it its own figure (Combined 60, Gold 500, Platinum 1000; AI_QUESTIONS_BY_PLAN)."""
    if sees_all(ctx):
        top = int(LIMITS["gold"][_LIMIT_KEY[kind]])
        return int(AI_QUESTIONS_BY_PLAN.get("platinum", top)) if kind == "question" else top
    tier_cap = int(LIMITS.get(ctx.plan, LIMITS["basic"])[_LIMIT_KEY[kind]])
    if kind == "question" and tier_cap > 0:
        return int(AI_QUESTIONS_BY_PLAN.get(getattr(ctx, "plan_key", "") or "", tier_cap))
    return tier_cap


async def used(pool, user_id: str, month: date, kind: Kind = "question") -> int:
    async with pool.acquire() as conn:
        n = await conn.fetchval(_SQL[kind]["used"], user_id, month)
    return int(n or 0)


async def take(pool, user_id: str, limit: int, month: date, kind: Kind = "question") -> Optional[int]:
    """Uses one question (or summary) and returns how many are now used, or None when the allowance is already used up (nothing changes then)."""
    if limit <= 0:
        return None
    async with pool.acquire() as conn:
        n = await conn.fetchval(_SQL[kind]["take"], user_id, month, limit)
    return int(n) if n is not None else None


async def give_back(pool, user_id: str, month: date, kind: Kind = "question") -> None:
    async with pool.acquire() as conn:
        await conn.execute(_SQL[kind]["give_back"], user_id, month)


def status(limit: int, n: int, month: date) -> Dict[str, Any]:
    return {"limit": limit, "used": min(n, limit), "left": max(limit - n, 0), "resets": next_month(month).isoformat()}


# ---------------------------------------------------------------------------------------------------- task #771: Postgres down, settled later
OWED_KEY = "ask:quota:owed:{kind}:{month}:{user}"
OWED_DAYS = 40


async def owe(redis, user_id: str, month: date, kind: Kind = "question") -> int:
    """Task #771 (FinLit AI B7): the allowance table could not be written (Postgres did not answer), so the question is answered and owed: one more
    in Redis, settled into the table by the member's next question that reaches it (`settle`). Returns the number owed now; raises when Redis
    does not answer either (then the caller answers from FinLit's data without a model, and nothing is owed)."""
    k = OWED_KEY.format(kind=kind, month=month.isoformat(), user=user_id)
    async with redis.pipeline(transaction=False) as p:
        p.incr(k)
        p.expire(k, OWED_DAYS * 86400)
        n, _ = await p.execute()
    return int(n)


async def settle(pool, redis, user_id: str, month: date, limit: int, kind: Kind = "question") -> int:
    """Questions owed from a Postgres outage added to the month's count (never past the allowance). Returns how many were settled; 0 when none was
    owed or Redis does not answer. Never raises."""
    try:
        k = OWED_KEY.format(kind=kind, month=month.isoformat(), user=user_id)
        owed = int(await redis.getdel(k) or 0)
    except Exception:
        return 0
    if owed <= 0:
        return 0
    table = "ai_usage" if kind == "question" else "ai_summary_usage"      # one of two fixed names, never from input
    try:
        async with pool.acquire() as conn:
            await conn.execute(f"INSERT INTO {table} (user_id, month, used) VALUES ($1, $2, LEAST($3::int, $4::int)) "    # nosec B608 - fixed table name
                               f"ON CONFLICT (user_id, month) DO UPDATE SET used = LEAST({table}.used + $3::int, $4::int), updated_at = now()",
                               user_id, month, owed, limit)
    except Exception:
        import logging
        logging.getLogger("finlit.ask").warning("ask: %d owed question(s) could not be settled; kept owed", owed, exc_info=True)
        try:                                         # not settled: owed again, for the next question
            await redis.incrby(k, owed)
            await redis.expire(k, OWED_DAYS * 86400)
        except Exception:   # nosec B110 - both stores failing in the same second: the owed questions are lost, in the member's favour
            pass
        return 0
    return owed


async def unowe(redis, user_id: str, month: date, kind: Kind = "question") -> None:
    """An owed question whose answer could not be given is taken back off what is owed."""
    try:
        k = OWED_KEY.format(kind=kind, month=month.isoformat(), user=user_id)
        if int(await redis.decr(k)) < 0:
            await redis.set(k, 0, ex=OWED_DAYS * 86400)
    except Exception:   # nosec B110 - in the member's favour
        pass
