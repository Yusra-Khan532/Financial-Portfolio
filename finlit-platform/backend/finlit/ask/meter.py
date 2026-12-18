"""FinLit AI plan D11 (task #850, docs/finlit-ai/PLAN.md "Questions without a meter"; NO-API.md B6): once most answers cost nothing, every plan
can ask far more. Behind the Console switch `ask_no_meter` (Console > Data health > Features; off until the owner switches it on, because it
changes what each plan's allowance means).

The rule, one place (`counts`): a question is taken from the plan's month only when an OUTSIDE model wrote its answer. Everything else is free of
the meter: the answer cards (B3), the own writer's ready answers (F6), the local mode and the no-model answers (F2, B7), a repeated question from
the cache, the guard and the advice reply. Most of these were already not counted; the switch adds:

  1. Free routes first, for every plan (Free and a member whose month is used up included): a first question is answered from
     - the own writer's ready answer (F6) when its question is the member's question, word for word once the small words are set aside, and only
       while its 14-day gate has passed (ownwriter.live_ready), so a ready answer is never shown before it scored at least equal to outside mode;
     - else the B3 answer card, when it is in (ladder.card_hook);
     each without a model and without using a question. A follow-up, a "Go deeper" and a test question go to the written answer as before.
  2. Every answer says which it was: `meter` "free" or "counted" on the done event, and `noMeter` on meta, so the panel shows it plainly.
  3. Abuse limits stay, and free answers get their own on top of the 6 a minute per member every question has: at most FREE_PER_DAY a member a
     day and FREE_PER_IP_HOUR an address an hour (Redis). Past either, the question is answered as usual (and counted if a model writes it).
     Redis down: no free route (fail closed), the usual path answers.

The load, measured for 1,000 members' typical day (docs/finlit-ai/NO-METER.md): the switch adds one Redis pipeline and an in-process lookup per
question; the ready answers are read from Postgres at most every READY_SECONDS.
"""
from __future__ import annotations

import logging
import re
import time
from datetime import datetime
from typing import Any, Dict, FrozenSet, Optional, Tuple

log = logging.getLogger("finlit.ask.meter")

FLAG = "ask_no_meter"
FLAG_SECONDS = 30.0
READY_SECONDS = 600.0            # the own writer's kept answers and its gate, read at most every 10 minutes
FREE_PER_DAY = 300               # free answers a member a day (a person reading hard asks well under 100)
FREE_PER_IP_HOUR = 600           # free answers an address an hour (an office or a college behind one address)
FREE_KEY_USER = "ask:free:u:{day}:{user}"
FREE_KEY_IP = "ask:free:ip:{hour}:{ip}"
FREE_SERVED = "ask:free:served:{day}"      # counts by route, a day at a time (no member, no words): the scorecard's view of D11
KEEP_DAYS = 40
FREE_ENGINES = frozenset({"cards", "card", "own-writer", "finlit-data", "guard", "refusal", "computed", "facts", "cache", "local"})
SMALL = frozenset("a an the is are was were be of for in on to and or what whats what's which how does do did its it's it this that me my i "
                  "tell show give please about s".split())
NOTE_FREE = "Free: answered from FinLit's own data without an outside AI model; it did not use a question."

_flag: Dict[str, Any] = {"on": False, "at": -1e9}
_ready: Dict[str, Any] = {"at": -1e9, "ok": False, "answers": {}}


async def on(pool: Any) -> bool:
    """The switch, read at most every FLAG_SECONDS; off when it cannot be read (the plan's allowance as before, the safe side)."""
    if time.monotonic() - _flag["at"] < FLAG_SECONDS:
        return bool(_flag["on"])
    try:
        async with pool.acquire() as conn:
            _flag["on"] = bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", FLAG))
    except Exception:
        _flag["on"] = False
    _flag["at"] = time.monotonic()
    return bool(_flag["on"])


def reset() -> None:
    _flag["at"] = -1e9
    _ready.update(at=-1e9, ok=False, answers={})


def counts(engine: Optional[str], *, outside_wrote: bool) -> bool:
    """The meter's one rule: counted only when an outside model wrote the answer. Pure: tested."""
    if not outside_wrote:
        return False
    return (engine or "") not in FREE_ENGINES


def words(text: str) -> FrozenSet[str]:
    """A question's own words: lower case, without punctuation and the small words. Pure: tested."""
    ws = re.findall(r"[a-z0-9&%.]+", (text or "").lower().replace("'s", " "))
    return frozenset(w.strip(".") for w in ws if w.strip(".") and w.strip(".") not in SMALL)


def same_question(a: str, b: str) -> bool:
    """Two questions are the same when their own words are the same set (word order and small words aside). Never "near": a ready answer
    about TCS must never answer a question about Infosys. Pure: tested."""
    wa, wb = words(a), words(b)
    return bool(wa) and wa == wb


async def _ready_answers(pool: Any) -> Tuple[bool, Dict[FrozenSet[str], Dict[str, str]]]:
    if time.monotonic() - _ready["at"] < READY_SECONDS:
        return bool(_ready["ok"]), _ready["answers"]
    ok, answers = False, {}
    try:
        from . import ownwriter
        gate = await ownwriter.live_ready(pool)
        ok = bool(gate.get("ready"))
        if ok:
            async with pool.acquire() as conn:
                rows = await conn.fetch("SELECT DISTINCT ON (key) key, question, text, sources FROM own_answers WHERE status = 'kept' "
                                        "AND writer = 'model' AND written_at > now() - interval '72 hours' ORDER BY key, written_at DESC")
            import json
            from ..world.offload.writer_tasks import shown
            for r in rows:
                src = json.loads(r["sources"]) if isinstance(r["sources"], str) else (r["sources"] or [])
                w = words(r["question"])
                if w:
                    answers[w] = {"key": r["key"], "text": shown(r["text"], src)}
    except Exception:
        log.warning("meter: the own writer's ready answers could not be read; none served", exc_info=True)
        ok, answers = False, {}
    _ready.update(at=time.monotonic(), ok=ok, answers=answers)
    return ok, answers


async def ready_answer(pool: Any, question: str) -> Optional[Dict[str, str]]:
    """The own writer's ready answer to this very question, once its gate has passed; None otherwise."""
    ok, answers = await _ready_answers(pool)
    if not ok:
        return None
    w = words(question)
    return answers.get(w) if w else None


def _day(tz: Any = None) -> str:
    from .service import IST
    return datetime.now(tz or IST).date().isoformat()


async def allow(redis: Any, user_id: str, ip: str, now: Optional[datetime] = None) -> bool:
    """One more free answer for this member and this address? Counts it when yes. Fail closed: Redis down means no free route."""
    from .service import IST
    t = now or datetime.now(IST)
    ku = FREE_KEY_USER.format(day=t.date().isoformat(), user=user_id)
    ki = FREE_KEY_IP.format(hour=t.strftime("%Y-%m-%dT%H"), ip=ip or "-")
    try:
        async with redis.pipeline(transaction=False) as p:
            p.incr(ku)
            p.expire(ku, 2 * 86400)
            p.incr(ki)
            p.expire(ki, 2 * 3600)
            nu, _, ni, _ = await p.execute()
    except Exception:
        log.warning("meter: Redis did not answer; no free route for this question", exc_info=True)
        return False
    return int(nu) <= FREE_PER_DAY and int(ni) <= FREE_PER_IP_HOUR


async def served(redis: Any, route: str) -> None:
    """A free answer served, by route ("ready", "card"), a day at a time. Never raises."""
    try:
        k = FREE_SERVED.format(day=_day())
        await redis.hincrby(k, route[:20], 1)
        await redis.expire(k, KEEP_DAYS * 86400)
    except Exception:
        log.debug("meter: a free answer was not counted", exc_info=True)


async def free_answer(store: Any, gw: Any, question: str, symbol: Optional[str]) -> Optional[Dict[str, Any]]:
    """The free routes in order: the ready answer (F6), then the answer card (B3, when it is in). {"route", "text", "pages", "tools"} or None."""
    got = await ready_answer(store.pool, question)
    if got:
        return {"route": "ready", "text": got["text"], "pages": [], "tools": [], "key": got["key"]}
    from . import ladder
    if ladder.card_hook is not None:
        import asyncio
        try:
            c = await asyncio.wait_for(ladder.card_hook(gw, question, symbol, []), timeout=4.0)
        except Exception:
            log.info("meter: no answer card in time; the usual path answers", exc_info=True)
            c = None
        if isinstance(c, dict) and str(c.get("text") or "").strip():
            return {"route": "card", "text": str(c["text"]).strip(), "pages": list(c.get("pages") or []), "tools": list(c.get("tools") or [])}
    return None
