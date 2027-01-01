"""The background runs of the Alerts feature (`python -m finlit.worker alerts2 <run>`; jobs/registry.py starts them, docs/ALERTS-V2.md).

  market    every 5 minutes in market hours: price, volume, circuit and 52-week alerts
  evening   after the day's figures are in, and again in the morning for what the night worked out: averages, RSI, results, scores, owners, funds
  news      every few minutes while there are new filings: company news for the review page, and what was approved to the members (news.py)
  send      every minute while a message waits: the WhatsApp queue (deliver.py)
  hourly    every 10 minutes, 8 am to 10 pm: results dates and results, calls, corporate actions, shareholding, plans that end, the weekly and monthly messages

Every run can be started twice, or stopped half way and started again: each alert is saved once (alert_events.dedupe_key). While the feature is open to
nobody, a run ends at once and reads nothing else.
"""
from __future__ import annotations

import json
import logging
import time as clock
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional

from . import auto, catalog, community, deliver, facts as figures, fire, news, options
from .flag import MEMBER_SQL, anyone
from .text import IST

log = logging.getLogger("finlit.alerts2.jobs")
HOURS = (8, 22)
TOLD_KEY = "alerts2:told:{what}:{day}"
DONE_KEY = "alerts2:done:{what}"
MANY_OLD = 0.5             # more than half of the names without a fresh price: the feed has stopped
SETTLE_MIN = 20            # not in the first minutes of the day: many shares have not traded yet
KEEP_DELETED_DAYS = 30

Tell = Callable[[str, str], Awaitable[None]]


def teller(store: Any, settings: Any) -> Tell:
    """A mail to the team, to the address that gets the errors list (ERRORS_NOTIFY_EMAIL, else FEEDBACK_NOTIFY_EMAIL); none set: the log has it."""
    async def tell(subject: str, text: str) -> None:
        from .. import errortrack
        from ..auth.mailer import ConsoleMailer, ResendMailer
        to = errortrack.mail_to(settings)
        log.warning("%s: %s", subject, text)
        if to:
            mailer = ResendMailer(settings.resend_api_key, settings.mail_from) if settings.mail_mode == "resend" and settings.resend_api_key else ConsoleMailer(store.pool)
            await mailer.send(to, subject, text)
    return tell


async def tell_once(redis: Any, tell: Optional[Tell], what: str, now: datetime, subject: str, text: str) -> bool:
    """One mail a day for each cause."""
    if tell is None or not await redis.set(TOLD_KEY.format(what=what, day=now.astimezone(IST).date()), 1, nx=True, ex=2 * 86400):
        return False
    try:
        await tell(subject, text)
    except Exception:
        log.exception("the team could not be told: %s", subject)
    return True


# ------------------------------------------------------------------------------------------------------------------ the three runs

async def market(store: Any, now: datetime, client: Any = None, tell: Optional[Tell] = None) -> Dict[str, Any]:
    if not figures.in_session(now):
        return {"status": "closed"}
    async with store.pool.acquire() as conn:
        if not await anyone(conn):
            return {"status": "off"}
        opts = await options.read(conn)
        todo, keys = await fire.prepare(conn, "market_hours", now)
    if not keys:
        return {"status": "ok", "alerts": len(todo), "names": 0}
    got, count = await figures.market(store, client, keys, now, opts["price_max_age_min"])
    t = now.astimezone(IST)
    if len(got) < len(keys) * (1 - MANY_OLD) and t >= t.replace(hour=9, minute=15, second=0) + timedelta(minutes=SETTLE_MIN):
        await tell_once(store.redis, tell, "prices", now, "FinLit alerts: prices are old",
                        f"At {t:%H:%M} IST, {len(keys) - len(got)} of {len(keys)} names had no price of the last {opts['price_max_age_min']} minutes. Their alerts are not checked until fresh prices arrive.")
    async with store.pool.acquire() as conn:
        did = await fire.check(conn, todo, got, now, opts)
    return {"status": "ok", "alerts": len(todo), **count, **did}


async def evening(store: Any, now: datetime) -> Dict[str, Any]:
    async with store.pool.acquire() as conn:
        if not await anyone(conn):
            return {"status": "off"}
        opts = await options.read(conn)
        todo, keys = await fire.prepare(conn, "evening", now)
        got = await figures.evening(conn, keys, {r["alert"] for r, _ in todo}, now) if keys else {}
        did = await fire.check(conn, todo, got, now, opts)
        ms = await auto.members(conn, now)
        did["prism"] = len(await fire.save(conn, await auto.prism_changes(conn, ms, now, opts), now, opts))
        await tidy(conn, now)
    return {"status": "ok", "alerts": len(todo), "names": len(keys), **did}


async def _marked(redis: Any, what: str, run: Callable[[], Awaitable[Any]]) -> Any:
    """A message that goes once a week or a month is worked out once; the table still makes sure it is sent once when Redis has lost the mark."""
    key = DONE_KEY.format(what=what)
    if await redis.get(key):
        return 0
    out = await run()
    await redis.set(key, 1, ex=3 * 86400)
    return out


async def hourly(store: Any, now: datetime) -> Dict[str, Any]:
    t = now.astimezone(IST)
    async with store.pool.acquire() as conn:
        if not await anyone(conn):
            return {"status": "off"}
        opts, did = await options.read(conn), {}
        ms = await auto.members(conn, now)

        async def add(what: str, make: Callable[..., Awaitable[List[fire.Event]]]) -> None:
            did[what] = len(await fire.save(conn, await make(conn, ms, now, opts), now, opts))

        async def holders() -> None:
            events, late = await auto.shareholding(conn, ms, now, opts)
            did["shareholding"], did["late_filings"] = len(await fire.save(conn, events, now, opts)), await fire.weekly(conn, late, now)

        async def week() -> None:
            n = 0
            for at in auto.SLOTS:
                slot = auto.slot_of(at, now)
                if slot:
                    n += await _marked(store.redis, f"weekly:{at}:{slot.date()}", lambda at=at: auto.weekly_messages(conn, [m for m in ms if m.weekly_at == at], now, opts))
            did["weekly_messages"] = n

        async def month() -> None:
            if t.day == 1 and t.hour >= 9:
                did["monthly_messages"] = await _marked(store.redis, f"monthly:{t:%Y-%m}", lambda: auto.monthly_messages(conn, ms, now, opts))

        async def posts() -> None:
            did["community"] = await community.prepare(conn, store.redis, now)

        # one kind that fails leaves the others running; the run then ends with an error, so the jobs page shows it
        failed = []
        for what, step in (("results_dates", lambda: add("results_dates", auto.results_dates)), ("results_out", lambda: add("results_out", auto.results_out)),
                           ("corporate_actions", lambda: add("corporate_actions", auto.corporate_actions)), ("plan_expiring", lambda: add("plan_expiring", auto.plan_expiring)),
                           ("shareholding", holders), ("weekly", week), ("monthly", month), ("community", posts)):
            if what in ("results_dates", "corporate_actions", "plan_expiring") and t.hour < 9:
                continue                                # a reminder is for the morning, not for 8 o'clock
            try:
                await step()
            except Exception:
                log.exception("alerts, %s", what)
                failed.append(what)
    return {"status": "failed" if failed else "ok", "members": len(ms), **did, **({"failed": failed} if failed else {})}


async def tidy(conn: Any, now: datetime) -> None:
    """Alerts the member removed are kept 30 days (Undo, and questions to the team), then go. What was sent stays in Sent alerts."""
    await conn.execute("DELETE FROM alert_rules WHERE deleted_at < $1", now - timedelta(days=KEEP_DELETED_DAYS))
    # a number that was typed but never confirmed is not kept
    await conn.execute("DELETE FROM whatsapp_contacts WHERE confirmed_at IS NULL AND agreed_at < $1", now - timedelta(days=1))


# ------------------------------------------------------------------------------------------------------------------ is there anything to do (jobs/probes.py)

async def market_due(store: Any) -> bool:
    now = datetime.now(timezone.utc)
    if not figures.in_session(now):
        return False
    async with store.pool.acquire() as conn:
        return bool(await conn.fetchval(f"SELECT EXISTS (SELECT 1 FROM alert_rules r JOIN users u ON u.id = r.user_id WHERE r.status = 'on' AND r.deleted_at IS NULL AND r.alert = ANY($1::text[]) AND {MEMBER_SQL})",   # nosec B608
                                        [i for i, a in catalog.READY.items() if a["checked"] == "market_hours"]))


async def hourly_due(store: Any) -> bool:
    if not HOURS[0] <= datetime.now(IST).hour < HOURS[1]:
        return False
    async with store.pool.acquire() as conn:
        return await anyone(conn)


# ------------------------------------------------------------------------------------------------------------------ the command

async def run(store: Any, settings: Any, what: str, days: int = 30, sample: bool = False, max_minutes: float = 4.0) -> int:
    now, t0 = datetime.now(timezone.utc), clock.perf_counter()
    if what == "trial":
        from . import trial
        async with store.pool.acquire() as conn:
            print(json.dumps(await trial.run(conn, now, days, sample), indent=1, default=str))
        return 0
    if what == "market":
        from ..dhan import DhanClient
        async with DhanClient(settings, store.redis) as dc:
            out = await market(store, now, dc, teller(store, settings))
    elif what == "send":
        out = await deliver.run(store, settings.secret_key, now, None, teller(store, settings), max_minutes, ticking=True)
    else:
        out = await {"evening": evening, "hourly": hourly, "news": lambda s, t: news.run(s, t, max_minutes=max_minutes)}[what](store, now)
    print(json.dumps({"run": what, **out, "seconds": round(clock.perf_counter() - t0, 1)}, default=str))
    return 1 if out.get("status") == "failed" else 0
