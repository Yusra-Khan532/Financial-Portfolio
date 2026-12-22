"""Every outside AI call measured at one choke point (FinLit AI plan F0, NO-API.md; task #780).

ai_cost_log (migration 244) held the calls of six background features. The filing articles, the KPI reads, the answer and bank checkers, the
fact check, the re-ranker, Gemini (earnings calls, company briefs) and the AI router (the Global Desk's tasks) called outside models without a
row. Each of them now goes through this module:

    await ledger.anthropic(client, "doc-articles", route="job:doc-articles", model=..., max_tokens=..., messages=...)   # an Anthropic call
    async with ledger.timed("earnings-call", "gemini", model, route="job:earnings-calls") as rec:                    # any other call
        text = await provider.generate(...); rec.usage = {...}

Each call becomes one row: feature, provider, model, route (the job or the web route), tokens in and out, seconds, the cost (the provider's own
figure when it gives one, else tokens x FinLit's price list: ai/costlog.price) and the outcome (ok, error, quota, timeout). A call that failed is
a row too, with no tokens: a failure costs time and, often, quota.

Light on the 2 GB server: rows are kept in memory and written together (at most every FLUSH_SECONDS, or at FLUSH_ROWS rows, and when a job
process ends: worker.py calls flush()), one INSERT for the batch. Writing never raises and never slows a feature: a batch that cannot be written
is a warning. No prompt, answer, question, member id or document text is kept: only the counts above.
The daily rollup per feature (ai_cost_daily, the job ai-cost-rollup) feeds Console > FinLit AI, "Outside AI by feature"."""
from __future__ import annotations

import asyncio
import logging
import re
import time
from contextlib import asynccontextmanager
from datetime import date
from typing import Any, Dict, List, Optional

log = logging.getLogger("finlit.ai.ledger")

FLUSH_ROWS = 25
FLUSH_SECONDS = 15.0
MAX_BUFFER = 2000              # a database that does not answer never grows the buffer without bound: the oldest rows are dropped, with a warning
OUTCOMES = ("ok", "error", "quota", "timeout")

_buf: List[tuple] = []
_first: Optional[float] = None
_task: Optional[asyncio.Task] = None
_pool_override: Any = None


def outcome_of(e: BaseException) -> str:
    """How a failed call is counted. Pure: tested."""
    name = type(e).__name__.lower()
    if isinstance(e, (asyncio.TimeoutError, asyncio.CancelledError)) or "timeout" in name:      # wait_for cancels the call when time is up
        return "timeout"
    if "quota" in name or "ratelimit" in name or getattr(e, "status_code", None) == 429 or getattr(e, "status", None) == 429:
        return "quota"
    return "error"


def row(feature: str, provider: str, model: str, usage: Optional[Dict[str, Any]], seconds: Optional[float], outcome: str, route: str) -> tuple:
    """The ai_cost_log row of one call. Pure: tested."""
    from ..ask import engine
    from . import costlog
    u = usage or {}
    cost = costlog.price(model, u) if (u.get("input") or u.get("output") or u.get("cost_micro")) else 0.0
    prov = re.sub(r"[^a-z0-9-]+", "-", (provider or "").lower()).strip("-")[:30]
    return (date.fromisoformat(engine.today_ist()), feature[:40], prov if len(prov) >= 2 else "other", (model or "")[:80], int(u.get("input", 0) or 0),
            int(u.get("output", 0) or 0), int(u.get("cache_read", 0) or 0), int(u.get("cache_write", 0) or 0), cost, engine.exact(u),
            round(seconds, 2) if seconds is not None else None, (route or "")[:60], outcome if outcome in OUTCOMES else "error")


def _pool() -> Any:
    if _pool_override is not None:
        return _pool_override
    from . import costlog
    return costlog._pool(None)


def use_pool(pool: Any) -> None:
    """The pool to write to (the web app and the worker set it; tests too)."""
    global _pool_override
    _pool_override = pool


def record(feature: str, provider: str, model: str, usage: Optional[Dict[str, Any]] = None, seconds: Optional[float] = None,
           outcome: str = "ok", route: str = "") -> None:
    """Keep one call's row for the next batch. Never raises."""
    global _first, _task
    try:
        _buf.append(row(feature, provider, model, usage, seconds, outcome, route))
        if len(_buf) > MAX_BUFFER:
            del _buf[: len(_buf) - MAX_BUFFER]
            log.warning("ai ledger: the database did not take the rows; the oldest were dropped")
        now = time.monotonic()
        if _first is None:
            _first = now
        loop = asyncio.get_running_loop()
        if len(_buf) >= FLUSH_ROWS or now - _first >= FLUSH_SECONDS:
            loop.create_task(flush())
        elif _task is None or _task.done():
            _task = loop.create_task(_later())
    except Exception:   # nosec B110 - the ledger must never break the feature
        log.warning("ai ledger: a row could not be kept", exc_info=True)


async def _later() -> None:
    await asyncio.sleep(FLUSH_SECONDS)
    await flush()


async def flush() -> int:
    """Write the kept rows in one INSERT. Returns how many were written. Never raises."""
    global _first
    if not _buf:
        return 0
    rows, _buf[:] = list(_buf), []
    _first = None
    p = _pool()
    if p is None:
        _buf[:0] = rows[-MAX_BUFFER:]
        return 0
    try:
        async with p.acquire() as conn:
            await conn.executemany(
                "INSERT INTO ai_cost_log (day, feature, provider, model, input, output, cache_read, cache_write, cost_usd, exact, seconds, route, outcome) "
                "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)", rows)
        return len(rows)
    except Exception:   # nosec B110
        log.warning("ai ledger: %d rows could not be written; kept for the next batch", len(rows), exc_info=True)
        _buf[:0] = rows[-MAX_BUFFER:]
        return 0


class _Rec:
    def __init__(self) -> None:
        self.usage: Dict[str, Any] = {}


@asynccontextmanager
async def timed(feature: str, provider: str, model: str, route: str = ""):
    """Time a call and keep its row; set rec.usage inside the block when the reply gives it. A raised error is counted, then raised again."""
    rec, t0 = _Rec(), time.monotonic()
    try:
        yield rec
    except BaseException as e:
        record(feature, provider, model, rec.usage, time.monotonic() - t0, outcome_of(e), route)
        raise
    record(feature, provider, model, rec.usage, time.monotonic() - t0, "ok", route)


async def anthropic(client: Any, feature: str, route: str = "", **kwargs: Any) -> Any:
    """client.messages.create(**kwargs), measured."""
    from . import costlog
    async with timed(feature, "claude", str(kwargs.get("model") or ""), route) as rec:
        msg = await client.messages.create(**kwargs)
        rec.usage = costlog.anthropic_usage(msg)
    return msg


# ------------------------------------------------------------------------------------------------------------------------------ the daily rollup
ROLLUP = """
INSERT INTO ai_cost_daily (day, feature, provider, model, calls, errors, input, output, cost_usd, seconds_sum, seconds_max, updated_at)
SELECT day, feature, provider, model, count(*), count(*) FILTER (WHERE outcome <> 'ok'), sum(input), sum(output), sum(cost_usd),
       coalesce(sum(seconds), 0), coalesce(max(seconds), 0), now()
FROM ai_cost_log WHERE day >= $1 GROUP BY day, feature, provider, model
ON CONFLICT (day, feature, provider, model) DO UPDATE SET calls = EXCLUDED.calls, errors = EXCLUDED.errors, input = EXCLUDED.input,
    output = EXCLUDED.output, cost_usd = EXCLUDED.cost_usd, seconds_sum = EXCLUDED.seconds_sum, seconds_max = EXCLUDED.seconds_max, updated_at = now()
"""


async def rollup(pool: Any, days: int = 3) -> Dict[str, Any]:
    """The last `days` days (India time) summed per day, feature, provider and model into ai_cost_daily (rewritten, so a late row counts)."""
    from datetime import timedelta
    from ..ask import engine
    since = date.fromisoformat(engine.today_ist()) - timedelta(days=days - 1)
    async with pool.acquire() as conn:
        res = await conn.execute(ROLLUP, since)
    return {"status": "ok", "since": since.isoformat(), "rows": int(res.split()[-1])}


async def by_feature(pool: Any) -> Dict[str, Any]:
    """Outside AI by feature: calls, failed calls, tokens and cost today, over 7 and over 30 days (from the rollup), for the Console."""
    from datetime import timedelta
    from ..ask import engine
    from . import costlog
    today = date.fromisoformat(engine.today_ist())
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT feature, array_agg(DISTINCT provider) AS providers, array_agg(DISTINCT model) AS models, "
            "sum(calls) FILTER (WHERE day = $1) AS calls_1, sum(cost_usd) FILTER (WHERE day = $1) AS cost_1, "
            "sum(calls) FILTER (WHERE day > $1 - 7) AS calls_7, sum(errors) FILTER (WHERE day > $1 - 7) AS errors_7, "
            "sum(cost_usd) FILTER (WHERE day > $1 - 7) AS cost_7, sum(calls) AS calls_30, sum(cost_usd) AS cost_30, "
            "sum(input) AS input_30, sum(output) AS output_30, sum(seconds_sum) AS seconds_30, max(updated_at) AS updated "
            "FROM ai_cost_daily WHERE day > $1 - 30 GROUP BY feature ORDER BY sum(cost_usd) DESC NULLS LAST, feature", today)
    f = lambda v: round(float(v or 0), 4)  # noqa: E731
    def label(f: str) -> str:
        if f.startswith("router:"):                 # the AI router writes one feature per task ("router:impact")
            return f"{costlog.FEATURES['router']}: {f.split(':', 1)[1]}"
        return costlog.FEATURES.get(f, f)
    out = [{"feature": r["feature"], "label": label(r["feature"]), "providers": sorted(p for p in r["providers"] if p),
            "models": sorted(m for m in r["models"] if m), "today": {"calls": int(r["calls_1"] or 0), "costUsd": f(r["cost_1"])},
            "week": {"calls": int(r["calls_7"] or 0), "failed": int(r["errors_7"] or 0), "costUsd": f(r["cost_7"])},
            "month": {"calls": int(r["calls_30"] or 0), "costUsd": f(r["cost_30"]), "inputTokens": int(r["input_30"] or 0),
                      "outputTokens": int(r["output_30"] or 0), "secondsPerCall": round(float(r["seconds_30"] or 0) / int(r["calls_30"]), 2) if r["calls_30"] else None},
            "updatedAt": r["updated"].isoformat(timespec="minutes") if r["updated"] else None} for r in rows]
    return {"today": today.isoformat(), "features": out, "totalUsd": {"today": f(sum(x["today"]["costUsd"] for x in out)),
            "week": f(sum(x["week"]["costUsd"] for x in out)), "month": f(sum(x["month"]["costUsd"] for x in out))},
            "note": "FinLit AI's own answers are counted in ask_cost_log (Console > FinLit AI, Cost); everything else that calls an outside model is here."}
