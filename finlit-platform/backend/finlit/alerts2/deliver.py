"""Sends the queue (alert_messages) to WhatsApp: `python -m finlit.worker alerts2 send` (task #958, step 6; the rules are section 5 of the pack's alert-rules.md).

The alert is already saved and in the bell when it comes here, so nothing is ever lost: whatever is not sent stays on the dashboard, with the reason in Sent alerts.

  waiting    its time has come, or comes at send_after
  held       quiet hours or a pause; what is held goes as one message when that ends. After more than a day it is not sent
  sending    given to Meta. Without an answer within 10 minutes it is tried again; Meta's own event (with our mark) settles it before that
  sent, delivered, read, failed     from Meta. A status never moves backwards
  skipped    WhatsApp off, the month's messages used, or too old

Before every single message the number, the pause, the quiet hours and the month's limit are read again, under the member's lock: STOP works at once, and two
runs at once cannot send one message twice or pass the limit.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time as clock
from datetime import datetime, time, timedelta
from typing import Any, Dict, List, NamedTuple, Optional

from ..auth.crypto import decrypt_secret
from . import fire, meta, options, words
from . import service as svc
from .flag import MEMBER_SQL, anyone
from .text import IST, long_day

log = logging.getLogger("finlit.alerts2.deliver")
AGAIN_MIN = (5, 10, 15)               # three more tries in 30 minutes
LEASE_MIN = 10
OLD = timedelta(days=1)
AT_ONCE = 4
LEAST_FAILED = 3                      # fewer failures in an hour are no news for the team
RANK = {"waiting": 0, "held": 0, "sending": 1, "sent": 2, "delivered": 3, "read": 4}
HOUR_KEY = "alerts2:wa:hour:{:%Y%m%d%H}"


class Ready(NamedTuple):
    id: int
    tries: int
    phone: str
    template: str
    variables: List[str]
    button: str
    counts: bool
    user: Any
    limit: int


def quiet_end(now: datetime, a: Optional[time], b: Optional[time]) -> Optional[datetime]:
    """When the quiet hours that run now end; None outside them."""
    if a is None or b is None:
        return None
    t = now.astimezone(IST)
    inside = a <= t.time() < b if a < b else (t.time() >= a or t.time() < b)
    if not inside:
        return None
    end = t.replace(hour=b.hour, minute=b.minute, second=0, microsecond=0)
    return end if end > t else end + timedelta(days=1)


def mark_of(mid: int, tries: int) -> str:
    return f"m{mid}.{tries}"


async def _skip(conn: Any, ids: List[int], reason: str) -> None:
    await conn.execute("UPDATE alert_messages SET status = 'skipped', reason = $2 WHERE id = ANY($1::bigint[])", ids, reason)


async def _hold(conn: Any, ids: List[int], reason: str, until: Any) -> None:
    await conn.execute("UPDATE alert_messages SET status = 'held', reason = $2, send_after = $3 WHERE id = ANY($1::bigint[])", ids, reason, until)


async def missed(conn: Any, mid: int, tries: int, error: str, now: datetime, wait: bool = True) -> None:
    """One try did not work: again later, or "WhatsApp failed, kept here"."""
    if tries > len(AGAIN_MIN):
        await conn.execute("UPDATE alert_messages SET status = 'failed', reason = $2, sent_at = NULL WHERE id = $1", mid, error[:40])
    else:
        await conn.execute("UPDATE alert_messages SET status = 'waiting', reason = $2, sent_at = NULL, meta_id = NULL, send_after = $3 WHERE id = $1", mid, error[:40],
                           now + timedelta(minutes=AGAIN_MIN[tries - 1] if wait else 0))


async def _tell(redis: Any, ok: bool, error: str = "") -> None:
    k = HOUR_KEY.format(datetime.now(IST))
    await redis.hincrby(k, "ok" if ok else "bad", 1)
    if error:
        await redis.hincrby(k, "e:" + error[:40], 1)
    await redis.expire(k, 7200)


async def next_one(conn: Any, secret_key: str, user: Any, now: datetime, opts: Dict[str, Any]) -> Optional[Ready]:
    """The member's next message that may go now, marked as `sending`; None when there is none. Holds, joins and skips on the way."""
    async with conn.transaction():
        await svc.member_lock(conn, user)
        rows = await conn.fetch("SELECT * FROM alert_messages WHERE user_id = $1 AND status IN ('waiting', 'held', 'sending') AND send_after <= $2 ORDER BY due_at, id FOR UPDATE", user, now)
        for r in [r for r in rows if r["status"] == "sending"]:
            await missed(conn, r["id"], r["tries"], "no answer", now, wait=False)
        rows = [r for r in rows if r["status"] != "sending" or r["tries"] <= len(AGAIN_MIN)]
        if not rows:
            return None
        c = await conn.fetchrow(f"SELECT w.phone_enc, u.plan, u.plan_until, u.role FROM whatsapp_contacts w JOIN users u ON u.id = w.user_id WHERE w.user_id = $1 AND w.confirmed_at IS NOT NULL "
                                f"AND w.stopped_at IS NULL AND u.status = 'active' AND {MEMBER_SQL}", user)   # nosec B608 - MEMBER_SQL is a constant
        phone = decrypt_secret(secret_key, c["phone_enc"]) if c else None
        limit = svc.plan_messages(opts, svc.member_tier(c["plan"], c["plan_until"], c["role"], now)[0]) if c else 0
        if not phone or not limit:
            await _skip(conn, [r["id"] for r in rows], "off")
            return None
        for r in [r for r in rows if r["due_at"] < now - OLD]:
            await _skip(conn, [r["id"]], "pause" if r["reason"] == "pause" else "old")
        rows = [r for r in rows if r["due_at"] >= now - OLD]
        if not rows:
            return None
        s = await conn.fetchrow("SELECT quiet_from, quiet_to, paused_until FROM alert_settings WHERE user_id = $1", user)
        paused = svc.paused_until(s, now)
        if paused:                                            # looked at again every hour; what gets more than a day old meanwhile is not sent
            await _hold(conn, [r["id"] for r in rows], "pause", now + timedelta(hours=1) if paused == "always" else min(s["paused_until"], now + timedelta(hours=1)))
            return None
        a, b = (s["quiet_from"], s["quiet_to"]) if s else tuple(time.fromisoformat(x) for x in svc.QUIET_TIMES)
        end = quiet_end(now, a, b)
        if end:
            await _hold(conn, [r["id"] for r in rows], "quiet", end)
            return None
        held = [r for r in rows if r["status"] == "held"]
        if len(held) > 1:                                     # all that was held goes as one
            first, rest = held[0], [r["id"] for r in held[1:]]
            await conn.execute("INSERT INTO alert_message_events (message_id, event_id) SELECT $1, event_id FROM alert_message_events WHERE message_id = ANY($2::bigint[]) ON CONFLICT DO NOTHING", first["id"], rest)
            await conn.execute("DELETE FROM alert_message_events WHERE message_id = ANY($1::bigint[])", rest)
            await conn.execute("UPDATE alert_messages SET counts = $2 WHERE id = $1", first["id"], any(r["counts"] for r in held))
            await _skip(conn, rest, "joined")
            rows = [r for r in rows if r["id"] not in rest]
        used = await conn.fetchval("SELECT count(*) FROM alert_messages WHERE user_id = $1 AND counts AND (sent_at >= $2 OR (status = 'sending' AND send_after > $3))", user, svc.month_start(now), now)
        if used >= limit:
            over = {r["id"] for r in await conn.fetch("SELECT id FROM alert_messages WHERE id = ANY($1::bigint[]) AND counts", [r["id"] for r in rows])}
            await _skip(conn, list(over), "limit")
            rows = [r for r in rows if r["id"] not in over]
        for r in rows:
            ev = [{**dict(e), "facts": json.loads(e["facts"]) if isinstance(e["facts"], str) else e["facts"]} for e in
                  await conn.fetch("SELECT e.* FROM alert_events e JOIN alert_message_events l ON l.event_id = e.id WHERE l.message_id = $1 ORDER BY e.id", r["id"])]
            if not ev:
                await _skip(conn, [r["id"]], "empty")
                continue
            name, vs = words.template(ev)
            vs = meta.fitted(name, vs)
            tries = r["tries"] + 1
            counts = await conn.fetchval("UPDATE alert_messages SET status = 'sending', reason = NULL, tries = $2, template = $3, variables = $4::jsonb, send_after = $5 WHERE id = $1 RETURNING counts",
                                         r["id"], tries, name, json.dumps(vs), now + timedelta(minutes=LEASE_MIN))
            return Ready(r["id"], tries, phone, opts["templates"][name], vs, f"e_{ev[-1]['id']}", counts, user, limit)
        return None


async def _took(conn: Any, m: Ready, meta_id: str, now: datetime, opts: Dict[str, Any]) -> None:
    await conn.execute("UPDATE alert_messages SET status = CASE WHEN status = 'sending' THEN 'sent' ELSE status END, meta_id = coalesce(meta_id, $2), sent_at = coalesce(sent_at, $3) WHERE id = $1", m.id, meta_id, now)
    if m.counts:
        await notices(conn, m.user, m.limit, now, opts)


async def notices(conn: Any, user: Any, limit: int, now: datetime, opts: Dict[str, Any]) -> None:
    """The plan alert at 80% and at 100% of the month's messages. It does not count itself."""
    used = await svc.used_messages(conn, user, now)
    step = 100 if used >= limit else 80 if used * 100 >= limit * 80 else 0
    if step:
        back = long_day(svc.next_month(now))
        title = f"All {limit} WhatsApp messages of this month are used" if step == 100 else f"{used} of {limit} WhatsApp messages used this month"
        await fire.save(conn, [fire.Event(user, "whatsapp_limit", title, f"{'Alerts stay' if step == 100 else 'When they run out, alerts stay'} on your dashboard until {back}. Nothing is lost.",
                                          f"auto:whatsapp_limit:{step}:{svc.month_start(now):%Y-%m}", {"tpl": ["finlit_limit", [str(used), str(limit), back]]}, "whatsapp", link="/alerts", counts=False)], now, opts)


async def run(store: Any, secret_key: str, now: datetime, sender: Any = None, tell: Any = None, max_minutes: float = 4.0, ticking: bool = False) -> Dict[str, Any]:
    """Sends what is due. `ticking`: the clock goes on during the run (the real run); a test gives one moment."""
    async with store.pool.acquire() as conn:
        if not await anyone(conn):
            return {"status": "off"}
        opts = await options.read(conn)
        if not opts["whatsapp_sending"]:
            return {"status": "stopped", "detail": "the setting whatsapp_sending is off"}
        sender = sender or meta.sender()
        if sender is None:
            return {"status": "not_configured", "detail": "the META_WA_ keys are not set (docs/ALERTS-V2.md)"}
        users = [r["user_id"] for r in await conn.fetch("SELECT user_id FROM alert_messages WHERE status IN ('waiting', 'held', 'sending') AND send_after <= $1 GROUP BY user_id ORDER BY min(send_after)", now)]
    t0, did, todo = clock.monotonic(), {"sent": 0, "failed": 0}, iter(users)

    async def one(user: Any) -> None:
        while clock.monotonic() - t0 < max_minutes * 60:
            at = now + timedelta(seconds=clock.monotonic() - t0) if ticking else now
            async with store.pool.acquire() as conn:
                if ticking and not (await options.read(conn))["whatsapp_sending"]:       # turned off in the middle of a run
                    return
                m = await next_one(conn, secret_key, user, at, opts)
            if m is None:
                return
            got = await sender.template(m.phone, m.template, m.variables, m.button, mark_of(m.id, m.tries))
            await _tell(store.redis, got.ok, "" if got.ok else got.error or "")
            did["sent" if got.ok else "failed"] += 1
            async with store.pool.acquire() as conn:
                if got.ok:
                    await _took(conn, m, got.id, at, opts)
                elif not got.unsure:                          # unsure: Meta's event tells, or the lease ends
                    await missed(conn, m.id, m.tries, got.error or "failed", at)

    async def work() -> None:
        for u in todo:
            try:
                await one(u)
            except Exception:                                 # one member's message never stops the others
                did["errors"] = did.get("errors", 0) + 1
                log.exception("the messages of a member could not be sent")
    await asyncio.gather(*(work() for _ in range(AT_ONCE)))
    await watch(store, tell, now, opts)
    return {"status": "ok", "members": len(users), **did}


async def watch(store: Any, tell: Any, now: datetime, opts: Dict[str, Any]) -> None:
    """The team is told when more than 5% (a setting) of an hour's messages fail."""
    from .jobs import tell_once
    h = {(k.decode() if isinstance(k, bytes) else k): int(v) for k, v in (await store.redis.hgetall(HOUR_KEY.format(datetime.now(IST)))).items()}
    ok, bad = h.get("ok", 0), h.get("bad", 0)
    if bad >= LEAST_FAILED and 100 * bad > opts["whatsapp_fail_pct"] * (ok + bad):
        why = ", ".join(f"{k[2:]} ({v})" for k, v in sorted(h.items(), key=lambda x: -x[1]) if k.startswith("e:"))
        await tell_once(store.redis, tell, "whatsapp", now, "FinLit alerts: WhatsApp messages fail", f"{bad} of {ok + bad} WhatsApp messages failed this hour. Meta's reasons: {why or 'not given'}. The alerts stay on the dashboard; "
                        "each message is tried 3 more times in 30 minutes.")


async def due(store: Any) -> bool:
    """Whether a run has anything to send."""
    if meta.sender() is None:
        return False
    async with store.pool.acquire() as conn:
        if not await conn.fetchval("SELECT EXISTS (SELECT 1 FROM alert_messages WHERE status IN ('waiting', 'held', 'sending') AND send_after <= now())"):
            return False
        return await anyone(conn) and bool((await options.read(conn))["whatsapp_sending"])


async def status(conn: Any, redis: Any, s: Dict[str, Any]) -> None:
    """One delivery event of Meta: sent, delivered, read, failed. It can come twice, out of order, and before our own record of the send."""
    st, wid = s.get("status"), str(s.get("id") or "")[:200]
    st = "read" if st == "played" else st
    if st not in ("sent", "delivered", "read", "failed") or not wid:
        return
    mark = re.fullmatch(r"m([0-9]{1,18})\.([0-9]{1,4})", str(s.get("biz_opaque_callback_data") or ""))
    errors = s.get("errors") if isinstance(s.get("errors"), list) else []
    code = str(errors[0].get("code")) if errors and isinstance(errors[0], dict) else ""
    code = int(code) if re.fullmatch(r"[0-9]{1,9}", code) else None          # Meta's error number and nothing else: it goes into the log and the record
    async with conn.transaction():
        r = await conn.fetchrow("SELECT * FROM alert_messages WHERE meta_id = $1 FOR UPDATE", wid)
        if r is None and mark:                                # our record of the send is missing: the mark says which try of which message it was
            r = await conn.fetchrow("SELECT * FROM alert_messages WHERE id = $1 AND tries = $2 AND meta_id IS NULL AND (status = 'sending' OR reason = 'no answer') FOR UPDATE", int(mark.group(1)), int(mark.group(2)))
        if r is None:
            if st == "failed" and s.get("biz_opaque_callback_data") == "code":
                log.warning("a WhatsApp code was not delivered: meta:%s", code)
            return
        if st == "failed":
            if RANK.get(r["status"], 9) <= RANK["sent"]:
                await missed(conn, r["id"], r["tries"], f"meta:{code}", datetime.now(IST))
                await _tell(redis, False, f"meta:{code}")
            return
        if r["status"] == "failed" and r["reason"] != "no answer":
            return
        if RANK[st] > RANK.get(r["status"], 0):
            await conn.execute("UPDATE alert_messages SET status = $2, meta_id = $3, sent_at = coalesce(sent_at, now()), reason = NULL WHERE id = $1", r["id"], st, wid)
