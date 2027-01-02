"""What the Alerts page needs and every change a member makes to their alerts (the pack's 3-spec/api.md), with the checks of the table "Checks on the server".
The page checks most of these too; the server decides. Two requests at the same moment are put in line by a lock on the member (member_lock), so the same alert
cannot be added twice and the plan's limit cannot be passed.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from ..alertapi import previewing
from ..alertengine import ALERT_LIMITS
from ..auth.entitlements import has, part_of, plan_key, sees_all, tier_of
from ..auth.routes import Ctx, fail
from . import catalog, instruments, options, text

QUIET_TIMES = ("20:00", "08:00")
WEEKLY = ("fri_1900", "sat_0900", "sun_1800")
SENT_PAGE = 30


def now_ist() -> datetime:
    return datetime.now(text.IST)


async def member_lock(conn: Any, user_id: Any) -> None:
    await conn.execute("SELECT pg_advisory_xact_lock(hashtextextended('alerts2:' || $1::text, 0))", str(user_id))


# ------------------------------------------------------------------------------------------------------------------ plan

def plan_open(ctx: Ctx, alert: str) -> bool:
    return sees_all(ctx) or has(ctx.plan, catalog.tier(alert))


def closed_text(alert: str) -> str:
    return f"This alert is part of {part_of(catalog.tier(alert))}."


async def used(conn: Any, user_id: Any) -> int:
    """The plan's alerts that are taken: alerts that are on, the old alerts that could not be copied and are still on, and what counted before (Sector
    Pulse alerts, saved baskets, ready-made lists)."""
    from ..presets.listalerts import count as lists_alerted
    from ..screener.basket_log import alert_slots_used
    from ..sector_alerts import groups_alerted
    n = await conn.fetchval("SELECT (SELECT count(*) FROM alert_rules WHERE user_id = $1 AND status = 'on' AND deleted_at IS NULL) + "
                            "(SELECT count(*) FROM alerts a WHERE a.user_id = $1 AND a.status = 'active' AND NOT EXISTS (SELECT 1 FROM alert_rules r WHERE r.old_id = a.id))", user_id)
    n += groups_alerted(await conn.fetchval("SELECT prefs FROM user_state WHERE user_id = $1", user_id))
    return int(n) + await alert_slots_used(conn, user_id) + await lists_alerted(conn, user_id)


async def room(conn: Any, ctx: Ctx) -> None:
    cap = ALERT_LIMITS[ctx.plan]
    if await used(conn, ctx.user_id) >= cap:
        raise fail(409, "plan_limit", f"Your plan allows {cap} alerts. Turn one off, or see Plans.", limit=cap)


# ------------------------------------------------------------------------------------------------------------------ WhatsApp, as the page shows it

def month_start(now: datetime) -> datetime:
    return now.astimezone(text.IST).replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def next_month(now: datetime) -> date:
    return (month_start(now) + timedelta(days=32)).replace(day=1).date()


async def used_messages(conn: Any, user_id: Any, now: datetime) -> int:
    """WhatsApp messages sent this month that count (not the code, not the two plan alerts)."""
    return int(await conn.fetchval("SELECT count(*) FROM alert_messages WHERE user_id = $1 AND counts AND sent_at >= $2", user_id, month_start(now)))


def plan_messages(opts: Dict[str, Any], key: Optional[str]) -> int:
    return int(opts["whatsapp_per_month"].get(plan_key(key), 0))


async def whatsapp(conn: Any, user_id: Any, key: str, opts: Dict[str, Any], now: datetime) -> Dict[str, Any]:
    c = await conn.fetchrow("SELECT phone_end, confirmed_at, stopped_at FROM whatsapp_contacts WHERE user_id = $1", user_id)
    on = bool(c and c["confirmed_at"] and not c["stopped_at"])
    limit = plan_messages(opts, key)
    return {"connected": on, "phone_end": c["phone_end"] if on else None, "stopped": bool(c and c["confirmed_at"] and c["stopped_at"]),
            "used": await used_messages(conn, user_id, now), "limit": limit, "resets_on": next_month(now).isoformat(), "in_plan": limit > 0}


async def connected(conn: Any, user_id: Any) -> bool:
    return bool(await conn.fetchval("SELECT 1 FROM whatsapp_contacts WHERE user_id = $1 AND confirmed_at IS NOT NULL AND stopped_at IS NULL", user_id))


# ------------------------------------------------------------------------------------------------------------------ the page

def rule_json(r: Any, known: Dict[Tuple[str, str], Dict[str, Any]], prices: Optional[Dict[Tuple[str, str], float]] = None) -> Dict[str, Any]:
    key = (r["kind"], r["code"])
    return {"id": f"r_{r['id']}", "target": r["target"], "kind": r["kind"], "code": r["code"], "isin": r["isin"],
            "name": (known.get(key) or {}).get("name") or r["code"], "alert": r["alert"], "value": float(r["value"]) if r["value"] is not None else None,
            "label": catalog.label(r["alert"], r["value"], r["kind"]), "frequency": r["frequency"], "channel": r["channel"], "status": r["status"], "note": r["note"],
            "price": (prices or {}).get(key), "last_sent_at": r["last_sent_at"].isoformat() if r["last_sent_at"] else None}


def automatic_json(a: Dict[str, Any], row: Any) -> Dict[str, Any]:
    f = row["frequency"] if row and row["frequency"] in catalog.frequencies(a) else a["default_frequency"]
    ch = row["channel"] if row and row["channel"] in a["allowed_channels"] else a["default_channel"]
    return {"alert": a["id"], "frequency": f, "channel": ch, "on": True if a["always_on"] or not row else row["is_on"]}


async def automatic(conn: Any, users: List[Any]) -> Dict[str, Dict[str, Dict[str, Any]]]:
    """{member id: {alert id: {frequency, channel, on}}} with the defaults where the member changed nothing."""
    rows = {(str(r["user_id"]), r["alert"]): r for r in await conn.fetch("SELECT * FROM alert_automatic WHERE user_id = ANY($1::uuid[])", users)}
    return {str(u): {i: automatic_json(catalog.AUTO[i], rows.get((str(u), i))) for i in catalog.PERSONAL} for u in users}


def hhmm(t: Any) -> Optional[str]:
    return t.strftime("%H:%M") if t else None


def paused_until(s: Any, now: datetime) -> Optional[str]:
    """None: not paused; "always": until the member turns it on; else the moment it ends."""
    p = s["paused_until"] if s else None
    if not p:
        return None
    if p.year >= 9999:              # 'infinity': the last day there is, without a zone
        return "always"
    return p.astimezone(text.IST).isoformat() if p > now else None


def settings_json(s: Any, now: datetime) -> Dict[str, Any]:
    return {"quiet_from": hhmm(s["quiet_from"]) if s else QUIET_TIMES[0], "quiet_to": hhmm(s["quiet_to"]) if s else QUIET_TIMES[1],
            "weekly_at": s["weekly_at"] if s else "sat_0900", "paused_until": paused_until(s, now)}


UNREAD_SQL = """
SELECT (SELECT count(*) FROM alert_events e LEFT JOIN notifications n ON n.id = e.notification_id WHERE e.user_id = $1 AND e.read_at IS NULL AND n.read_at IS NULL)
     + (SELECT count(*) FROM notifications n WHERE n.user_id = $1 AND n.read_at IS NULL AND (NOT $2 OR n.kind <> 'system') AND NOT EXISTS (SELECT 1 FROM alert_events e WHERE e.notification_id = n.id))
"""


async def unread_count(conn: Any, ctx: Ctx) -> int:
    """What the bell counts: the new alerts, and the other notices (today's alerts, saved screens, the account's notices)."""
    return int(await conn.fetchval(UNREAD_SQL, ctx.user_id, previewing(ctx)))


async def page(conn: Any, redis: Any, ctx: Ctx) -> Dict[str, Any]:
    from ..alertapi import alert_json
    now, opts = now_ist(), await options.read(conn)
    rules = await conn.fetch("SELECT * FROM alert_rules WHERE user_id = $1 AND deleted_at IS NULL ORDER BY id DESC", ctx.user_id)
    keys = [(r["kind"], r["code"]) for r in rules if r["target"] == "one"]
    known = await instruments.find(conn, keys)
    old = await conn.fetch("SELECT * FROM alerts a WHERE user_id = $1 AND NOT EXISTS (SELECT 1 FROM alert_rules r WHERE r.old_id = a.id) ORDER BY created_at DESC", ctx.user_id)
    old_names = await instruments.find(conn, [("stock", r["symbol"]) for r in old if r["symbol"]])
    s = await conn.fetchrow("SELECT * FROM alert_settings WHERE user_id = $1", ctx.user_id)
    mine = (await instruments.mine(conn, [ctx.user_id]))[str(ctx.user_id)]
    autos = (await automatic(conn, [ctx.user_id]))[str(ctx.user_id)]
    return {"whatsapp": await whatsapp(conn, ctx.user_id, ctx.plan_key, opts, now),
            "plan": {"key": ctx.plan_key, "alerts_used": await used(conn, ctx.user_id), "alerts_limit": ALERT_LIMITS[ctx.plan]},
            "has_holdings": mine.any_held or bool(mine.watched),
            "community": {"invite_url": opts["community_invite"] or None, "tapped_join": bool(s and s["community_tapped_at"])},
            "settings": settings_json(s, now),
            "rules": [rule_json(r, known) for r in rules],
            "old": [{**alert_json(r), "name": (old_names.get(("stock", r["symbol"])) or {}).get("name") or r["symbol"] or None} for r in old],
            "automatic": list(autos.values()),
            "closed": {i: closed_text(i) for i in (*catalog.READY, *catalog.PERSONAL) if not plan_open(ctx, i)},
            "unread": await unread_count(conn, ctx)}


# ------------------------------------------------------------------------------------------------------------------ alerts the member adds

def _not_allowed() -> Exception:
    return fail(400, "alert_not_allowed", "This alert does not apply here.")


def _choices(alert: str, frequency: str, channel: str) -> None:
    a = catalog.READY[alert]
    if frequency not in catalog.frequencies(a) or channel not in a["allowed_channels"]:
        raise fail(400, "bad_choice", "Choose how often and where from the list.")


def _value(alert: str, value: Any) -> Optional[Decimal]:
    try:
        return catalog.clean_value(alert, value)
    except ValueError:
        raise fail(400, "bad_value", "Enter a price above 0." if catalog.READY[alert]["value_type"] == "price" else "Choose a value from the list.")


def _passed(alert: str, value: Decimal, last: Optional[float], kind: str) -> Optional[str]:
    """"Goes above" must be above, and "Falls below" below, the last price (at the moment the alert is set)."""
    if last is None:
        return None
    now = Decimal(str(last)).quantize(Decimal("0.01"))
    if alert == "price_above" and value <= now:
        return f"Enter more than today's {text.price(now, kind)}"
    if alert == "price_below" and value >= now:
        return f"Enter less than today's {text.price(now, kind)}"
    return None


async def _same(conn: Any, r: Dict[str, Any], but: int = 0) -> bool:
    return bool(await conn.fetchval("SELECT 1 FROM alert_rules WHERE user_id = $1 AND target = $2 AND kind IS NOT DISTINCT FROM $3 AND code IS NOT DISTINCT FROM $4 AND alert = $5 "
                                    "AND value IS NOT DISTINCT FROM $6::numeric AND status = 'on' AND deleted_at IS NULL AND id <> $7",
                                    r["user_id"], r["target"], r["kind"], r["code"], r["alert"], r["value"], but))


def _exists() -> Exception:
    return fail(409, "already_exists", "You already have this alert.")


async def _whatsapp_ok(conn: Any, ctx: Ctx, channel: str) -> None:
    if channel == "whatsapp" and not await connected(conn, ctx.user_id):
        raise fail(400, "whatsapp_not_connected", "Connect WhatsApp in Settings first.")


async def _start_state(conn: Any, rule_id: int, kind: str, code: str, last: Optional[float]) -> None:
    """A price level starts from the price of now, so the first check after it is set already sees a crossing."""
    await conn.execute("DELETE FROM alert_rule_state WHERE rule_id = $1", rule_id)
    if last is not None:
        await conn.execute("INSERT INTO alert_rule_state (rule_id, kind, code, last_value) VALUES ($1, $2, $3, $4)", rule_id, kind, code, last)


def _is_level(alert: str) -> bool:
    return catalog.READY[alert]["value_type"] == "price"


async def add(conn: Any, redis: Any, ctx: Ctx, body: Dict[str, Any]) -> Dict[str, Any]:
    target, kind, code, alert = body["target"], body.get("kind"), body.get("code"), body["alert"]
    if target != "one":
        kind = code = None
    if alert not in catalog.READY or not catalog.applies(alert, target, kind):
        raise _not_allowed()
    if not plan_open(ctx, alert):
        raise fail(403, "plan_required", closed_text(alert), plan=catalog.tier(alert))
    _choices(alert, body["frequency"], body["channel"])
    value = _value(alert, body.get("value"))
    known, last = {}, None
    if target == "one":
        known = await instruments.find(conn, [(kind, code)], isins=True)
        if (kind, code) not in known:
            raise fail(404, "unknown_name", "We could not find that name.")
        if _is_level(alert):
            last = (await instruments.last_prices(conn, redis, [(kind, code)])).get((kind, code))
            why = _passed(alert, value, last, kind)
            if why:
                raise fail(400, "price_already_passed", why)
    async with conn.transaction():
        await member_lock(conn, ctx.user_id)
        await _whatsapp_ok(conn, ctx, body["channel"])
        new = {"user_id": ctx.user_id, "target": target, "kind": kind, "code": code, "alert": alert, "value": value}
        if await _same(conn, new):
            raise _exists()
        await room(conn, ctx)
        row = await conn.fetchrow("INSERT INTO alert_rules (user_id, target, kind, code, isin, alert, value, frequency, channel) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9) RETURNING *",
                                  ctx.user_id, target, kind, code, (known.get((kind, code)) or {}).get("isin"), alert, value, body["frequency"], body["channel"])
        if _is_level(alert):
            await _start_state(conn, row["id"], kind, code, last)
    return rule_json(row, known)


def rule_id(raw: str) -> int:
    """r_12 -> 12; anything else is not an alert."""
    n = raw[2:] if raw.startswith("r_") else ""
    if not (n.isascii() and n.isdigit() and len(n) < 18):
        raise fail(404, "not_found")
    return int(n)


async def _mine(conn: Any, ctx: Ctx, rid: int, deleted: bool = False) -> Any:
    r = await conn.fetchrow("SELECT * FROM alert_rules WHERE id = $1 AND user_id = $2 AND (deleted_at IS NOT NULL) = $3 FOR UPDATE", rid, ctx.user_id, deleted)
    if not r:
        raise fail(404, "not_found")
    return r


async def change(conn: Any, redis: Any, ctx: Ctx, rid: int, fields: Dict[str, Any]) -> Dict[str, Any]:
    """Value, frequency, place, or on and off. A price level that is turned on again after the price has passed it waits for the next cross (`waits`)."""
    async with conn.transaction():
        await member_lock(conn, ctx.user_id)
        r = await _mine(conn, ctx, rid)
        alert, kind, code = r["alert"], r["kind"], r["code"]
        value = _value(alert, fields["value"]) if "value" in fields else r["value"]
        frequency, channel = fields.get("frequency") or r["frequency"], fields.get("channel") or r["channel"]
        _choices(alert, frequency, channel)
        on = fields["on"] if fields.get("on") is not None else r["status"] == "on"
        turned_on, new_value = on and r["status"] != "on", value != r["value"]
        if channel != r["channel"]:                # an alert already on WhatsApp can be turned on while WhatsApp is off: it goes to the dashboard meanwhile
            await _whatsapp_ok(conn, ctx, channel)
        if turned_on and not plan_open(ctx, alert):
            raise fail(403, "plan_required", closed_text(alert), plan=catalog.tier(alert))
        last, waits = None, False
        if _is_level(alert) and (turned_on or new_value):
            last = (await instruments.last_prices(conn, redis, [(kind, code)])).get((kind, code))
            why = _passed(alert, value, last, kind)
            if why and new_value:
                raise fail(400, "price_already_passed", why)
            waits = bool(why) and turned_on
        if on:
            if await _same(conn, {**dict(r), "value": value}, but=rid):
                raise _exists()
            if turned_on:
                await room(conn, ctx)
        status = "on" if on else "sent" if r["status"] == "sent" and fields.get("on") is None else "off"
        row = await conn.fetchrow("UPDATE alert_rules SET value = $2, frequency = $3, channel = $4, status = $5, updated_at = now() WHERE id = $1 RETURNING *",
                                  rid, value, frequency, channel, status)
        if _is_level(alert) and (turned_on or new_value):
            await _start_state(conn, rid, kind, code, last)
        elif turned_on or new_value:
            await conn.execute("DELETE FROM alert_rule_state WHERE rule_id = $1", rid)
        known = await instruments.find(conn, [(kind, code)]) if r["target"] == "one" else {}
    return {**rule_json(row, known), "waits": waits}


async def delete(conn: Any, ctx: Ctx, rid: int) -> None:
    async with conn.transaction():
        await _mine(conn, ctx, rid)
        await conn.execute("UPDATE alert_rules SET deleted_at = now(), updated_at = now() WHERE id = $1", rid)


async def restore(conn: Any, ctx: Ctx, rid: int) -> Dict[str, Any]:
    async with conn.transaction():
        await member_lock(conn, ctx.user_id)
        r = await _mine(conn, ctx, rid, deleted=True)
        if r["status"] == "on":
            if await _same(conn, dict(r), but=rid):
                raise _exists()
            await room(conn, ctx)
        row = await conn.fetchrow("UPDATE alert_rules SET deleted_at = NULL, updated_at = now() WHERE id = $1 RETURNING *", rid)
        known = await instruments.find(conn, [(r["kind"], r["code"])]) if r["target"] == "one" else {}
    return rule_json(row, known)


# ------------------------------------------------------------------------------------------------------------------ automatic alerts and settings

async def change_automatic(conn: Any, ctx: Ctx, alert: str, fields: Dict[str, Any]) -> Dict[str, Any]:
    a = catalog.AUTO.get(alert)
    if not a or not a["personal"]:
        raise fail(404, "not_found")
    if a["always_on"]:
        raise fail(400, "always_on", "This alert is always on.")
    async with conn.transaction():
        await member_lock(conn, ctx.user_id)
        now = (await automatic(conn, [ctx.user_id]))[str(ctx.user_id)][alert]
        frequency, channel = fields.get("frequency") or now["frequency"], fields.get("channel") or now["channel"]
        on = now["on"] if fields.get("on") is None else fields["on"]
        if frequency not in catalog.frequencies(a) or channel not in a["allowed_channels"]:
            raise fail(400, "bad_choice", "Choose how often and where from the list.")
        if channel != now["channel"]:
            await _whatsapp_ok(conn, ctx, channel)
        if on and fields.get("on") is not None and not plan_open(ctx, alert):
            raise fail(403, "plan_required", closed_text(alert), plan=catalog.tier(alert))
        row = await conn.fetchrow("INSERT INTO alert_automatic (user_id, alert, frequency, channel, is_on) VALUES ($1, $2, $3, $4, $5) ON CONFLICT (user_id, alert) DO UPDATE SET "
                                  "frequency = EXCLUDED.frequency, channel = EXCLUDED.channel, is_on = EXCLUDED.is_on, updated_at = now() RETURNING *",
                                  ctx.user_id, alert, frequency, channel, on)
    return automatic_json(a, row)


def _time(v: Optional[str]) -> Any:
    if v is None:
        return None
    try:
        return datetime.strptime(v, "%H:%M").time()
    except ValueError:
        raise fail(400, "bad_choice", "Choose the quiet hours from the list.")


PAUSES = {"tomorrow": 1, "week": 7, "always": 0}


def pause_end(choice: Optional[str], now: datetime) -> Optional[datetime]:
    """Until tomorrow, or a week from now, 8:00 am. "always" has no end and is kept as 'infinity' (change_settings)."""
    return (now + timedelta(days=PAUSES[choice])).replace(hour=8, minute=0, second=0, microsecond=0) if choice else None


async def change_settings(conn: Any, ctx: Ctx, fields: Dict[str, Any]) -> Dict[str, Any]:
    now = now_ist()
    async with conn.transaction():
        await member_lock(conn, ctx.user_id)
        await conn.execute("INSERT INTO alert_settings (user_id) VALUES ($1) ON CONFLICT (user_id) DO NOTHING", ctx.user_id)
        if "quiet_from" in fields or "quiet_to" in fields:
            a, b = _time(fields.get("quiet_from")), _time(fields.get("quiet_to"))
            if (a is None) != (b is None) or (a is not None and a == b):
                raise fail(400, "bad_choice", "Choose the quiet hours from the list.")
            await conn.execute("UPDATE alert_settings SET quiet_from = $2, quiet_to = $3 WHERE user_id = $1", ctx.user_id, a, b)
        if "weekly_at" in fields:
            if fields["weekly_at"] not in WEEKLY:
                raise fail(400, "bad_choice", "Choose the day of the weekly message from the list.")
            await conn.execute("UPDATE alert_settings SET weekly_at = $2 WHERE user_id = $1", ctx.user_id, fields["weekly_at"])
        if "pause" in fields:
            if fields["pause"] is not None and fields["pause"] not in PAUSES:
                raise fail(400, "bad_choice", "Choose how long to pause from the list.")
            if fields["pause"] == "always":
                await conn.execute("UPDATE alert_settings SET paused_from = now(), paused_until = 'infinity' WHERE user_id = $1", ctx.user_id)
            else:
                end = pause_end(fields["pause"], now)
                # a pause that is ended keeps its start until now, so the queue can tell a long pause from a short one (rules, section 5)
                await conn.execute("UPDATE alert_settings SET paused_from = CASE WHEN $2::timestamptz IS NULL THEN paused_from ELSE now() END, "
                                   "paused_until = CASE WHEN $2::timestamptz IS NULL AND paused_until > now() THEN now() ELSE $2 END WHERE user_id = $1", ctx.user_id, end)
        # messages that wait for the end of a pause or of the quiet hours are looked at again with the new times
        await conn.execute("UPDATE alert_messages SET send_after = now() WHERE user_id = $1 AND status = 'held'", ctx.user_id)
        s = await conn.fetchrow("SELECT * FROM alert_settings WHERE user_id = $1", ctx.user_id)
    return settings_json(s, now_ist())


async def joined(conn: Any, ctx: Ctx) -> None:
    """FinLit cannot see who is in a WhatsApp Community: only that the member tapped Join is kept."""
    await conn.execute("INSERT INTO alert_settings (user_id, community_tapped_at) VALUES ($1, now()) ON CONFLICT (user_id) DO UPDATE SET community_tapped_at = now()", ctx.user_id)


# ------------------------------------------------------------------------------------------------------------------ Sent alerts

SENT_SQL = """
SELECT * FROM (
  SELECT 'e' AS src, e.id, e.alert, e.kind, e.code, e.title, e.body, e.link, e.facts, e.channel, e.created_at, (e.read_at IS NOT NULL OR n.read_at IS NOT NULL) AS seen,
         e.rule_id, CASE WHEN r.deleted_at IS NOT NULL THEN 'deleted' ELSE r.status END AS rule_status, m.status AS wa, m.reason AS wa_reason
  FROM alert_events e LEFT JOIN notifications n ON n.id = e.notification_id LEFT JOIN alert_rules r ON r.id = e.rule_id
  LEFT JOIN LATERAL (SELECT x.status, x.reason FROM alert_message_events l JOIN alert_messages x ON x.id = l.message_id WHERE l.event_id = e.id ORDER BY x.id DESC LIMIT 1) m ON true
  WHERE e.user_id = $1
  UNION ALL
  SELECT 'n', n.id, NULL, NULL, n.symbol, n.title, n.body, n.link, '{}'::jsonb, 'dashboard', n.created_at, n.read_at IS NOT NULL, NULL, NULL, NULL, NULL
  FROM notifications n WHERE n.user_id = $1 AND (NOT $6 OR n.kind <> 'system') AND NOT EXISTS (SELECT 1 FROM alert_events e WHERE e.notification_id = n.id)
) x
WHERE ($2::timestamptz IS NULL OR (created_at, src, id) < ($2, $3::text, $4::bigint)) AND (NOT $5 OR NOT seen) AND ($8::text IS NULL OR src || '_' || id = $8)
ORDER BY created_at DESC, src DESC, id DESC LIMIT $7
"""
SENT_ID = re.compile(r"([en])_(\d{1,18})", re.ASCII)


def place(r: Any) -> Dict[str, Any]:
    """Where it went, in words."""
    wa = r["wa"]
    if r["channel"] == "dashboard" or wa is None:
        return {"on": "dashboard", "text": "Dashboard"}
    if wa in ("sent", "delivered", "read"):
        return {"on": "whatsapp", "text": "WhatsApp"}
    if wa == "failed":
        return {"on": "dashboard", "text": "WhatsApp failed, kept here"}
    if wa == "skipped":
        return {"on": "dashboard", "text": {"limit": "WhatsApp limit used, kept here", "off": "WhatsApp is off, kept here", "pause": "Paused, kept here"}.get(r["wa_reason"], "Kept here")}
    return {"on": "whatsapp", "text": "Waiting for WhatsApp"}


def event_json(r: Any) -> Dict[str, Any]:
    f = json.loads(r["facts"]) if isinstance(r["facts"], str) else (r["facts"] or {})
    return {"id": f"{r['src']}_{r['id']}", "alert": r["alert"], "kind": r["kind"], "code": r["code"], "title": r["title"], "body": r["body"], "link": r["link"], "lines": f.get("lines") or [],
            "rule": {"id": f"r_{r['rule_id']}", "status": r["rule_status"]} if r["rule_id"] else None,
            "place": place(r), "read": r["seen"], "created_at": r["created_at"].isoformat()}


def _cursor(raw: Optional[str]) -> Tuple[Optional[datetime], Optional[str], Optional[int]]:
    """Where the last page ended: <microseconds>.<e or n>_<number>. Anything else starts again from the top."""
    at, _, last = (raw or "").partition(".")
    m = SENT_ID.fullmatch(last)
    if not m or not (at.isascii() and at.isdigit() and len(at) < 18):
        return None, None, None
    return datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(microseconds=int(at)), m[1], int(m[2])


async def sent(conn: Any, ctx: Ctx, unread: bool, cursor: Optional[str], one: Optional[str] = None) -> Dict[str, Any]:
    """Every alert sent, and every other notice of the bell, newest first."""
    rows = await conn.fetch(SENT_SQL, ctx.user_id, *_cursor(cursor), unread, previewing(ctx), SENT_PAGE + 1, one)
    shown, last = rows[:SENT_PAGE], rows[min(len(rows), SENT_PAGE) - 1] if rows else None
    more = f"{(last['created_at'] - datetime(1970, 1, 1, tzinfo=timezone.utc)) // timedelta(microseconds=1)}.{last['src']}_{last['id']}" if len(rows) > SENT_PAGE else None
    return {"sent": [event_json(r) for r in shown], "next": more, "unread": await unread_count(conn, ctx)}


async def read(conn: Any, ctx: Ctx, ids: Optional[List[str]]) -> int:
    """Marks the alerts read here and in the bell, which shows the same ones. None: all of them."""
    got = [m for m in (SENT_ID.fullmatch(i) for i in ids or []) if m]
    events, notices = [int(m[2]) for m in got if m[1] == "e"], [int(m[2]) for m in got if m[1] == "n"]
    async with conn.transaction():
        rows = await conn.fetch("UPDATE alert_events SET read_at = now() WHERE user_id = $1 AND read_at IS NULL AND ($2 OR id = ANY($3::bigint[])) RETURNING notification_id", ctx.user_id, ids is None, events)
        notices += [r["notification_id"] for r in rows if r["notification_id"]]
        await conn.execute("UPDATE notifications SET read_at = now() WHERE user_id = $1 AND (NOT $4 OR kind <> 'system') AND ($2 OR id = ANY($3::bigint[])) AND read_at IS NULL",
                           ctx.user_id, ids is None, notices, previewing(ctx))
    return await unread_count(conn, ctx)


def member_tier(plan: Optional[str], until: Optional[datetime], role: Optional[str], now: datetime) -> Tuple[str, str]:
    """(plan key, tier) of a stored member, for the jobs: a plan that has ended is Free; an administrator sees every plan's features."""
    key = "free" if until and until < now else plan_key(plan)
    return ("platinum", "gold") if role == "admin" else (key, tier_of(key))
