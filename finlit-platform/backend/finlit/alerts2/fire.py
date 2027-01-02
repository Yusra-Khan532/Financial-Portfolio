"""When an alert that is true may fire (the pack's alert-rules.md, "Firing again" and "Many stocks on one day"), and saving it.

The order never changes: the alert is saved in Sent alerts (with its row in the bell) before anything is sent, under a dedupe_key that the database keeps
unique for each member. So a run that starts twice, or stops half way and starts again, never gives two alerts.

save(...)     writes alerts for many members at once, and puts those for WhatsApp in the queue (alert_messages); deliver.py sends the queue.
check(...)    goes through the members' own alerts with the figures of one run.
"""
from __future__ import annotations

import json
import logging
from collections import Counter
from datetime import date, datetime, time, timedelta
from typing import Any, Dict, Iterable, List, NamedTuple, Optional, Sequence, Tuple

from ..alertengine import ALERT_LIMITS
from ..auth.entitlements import has
from . import catalog, instruments, rules, words
from .flag import MEMBER_SQL
from .instruments import Key
from .service import member_tier
from .text import IST

log = logging.getLogger("finlit.alerts2.fire")
BATCH = 500
WEEKLY_FREQ = "wks"
FRESH_DAYS = 45           # figures that came out longer ago than this never fire (a share bought today does not tell last quarter's results)


class Event(NamedTuple):
    user: Any
    alert: str
    title: str
    body: str
    dedupe: str
    facts: Dict[str, Any]
    channel: str
    rule: Optional[int] = None
    kind: Optional[str] = None
    code: Optional[str] = None
    isin: Optional[str] = None
    link: Optional[str] = None
    push: bool = False
    group: Optional[str] = None         # "All my stocks": alerts of one rule and day go in one message, then one closing message
    send_at: Optional[datetime] = None  # with a group: the message waits until then, and takes every alert of the group that comes before
    counts: bool = True                 # the two plan alerts do not count towards the month's messages


# ------------------------------------------------------------------------------------------------------------------ saving

async def save(conn: Any, events: Sequence[Event], now: datetime, opts: Dict[str, Any]) -> List[int]:
    """Saves the alerts that were not saved before and queues those for WhatsApp. Returns the ids of the new ones."""
    made: List[int] = []
    for i in range(0, len(events), BATCH):
        part = events[i:i + BATCH]
        async with conn.transaction():
            notes = [r[0] for r in await conn.fetch("SELECT nextval('notifications_id_seq') FROM generate_series(1, $1)", len(part))]
            rows = await conn.fetch(
                "INSERT INTO alert_events (user_id, rule_id, alert, kind, code, isin, title, body, link, facts, channel, dedupe_key, notification_id, created_at) "
                "SELECT x.u, x.r, x.a, x.k, x.c, x.i, x.t, x.b, x.l, x.f::jsonb, x.ch, x.d, x.n, $14 FROM unnest($1::uuid[], $2::bigint[], $3::text[], $4::text[], $5::text[], $6::text[], $7::text[], "
                "$8::text[], $9::text[], $10::text[], $11::text[], $12::text[], $13::bigint[]) AS x(u, r, a, k, c, i, t, b, l, f, ch, d, n) "
                "ON CONFLICT (user_id, dedupe_key) DO NOTHING RETURNING id, user_id, dedupe_key, notification_id",
                [e.user for e in part], [e.rule for e in part], [e.alert for e in part], [e.kind for e in part], [e.code for e in part], [e.isin for e in part], [e.title for e in part],
                [e.body for e in part], [e.link for e in part], [json.dumps(e.facts) for e in part], [e.channel for e in part], [e.dedupe for e in part], notes, now)
            if not rows:
                continue
            by = {(str(e.user), e.dedupe): e for e in part}
            new = [(r["id"], r["notification_id"], by[(str(r["user_id"]), r["dedupe_key"])]) for r in rows]
            await conn.executemany("INSERT INTO notifications (id, user_id, symbol, kind, title, body, link, push, created_at) VALUES ($1, $2, $3, 'alert', $4, $5, $6, $7, $8)",
                                   [(n, e.user, e.code if e.kind in ("stock", "etf") else None, e.title, e.body, e.link, e.push, now) for _, n, e in new])
            await _queue(conn, [(i_, e) for i_, _, e in new if e.channel == "whatsapp"], now, opts)
            made += [i_ for i_, _, _ in new]
    return made


def closing(now: datetime, opts: Dict[str, Any]) -> datetime:
    """When the day's second message goes: at 3:45 pm, or in the usual few minutes when that has passed."""
    h, m = opts["closing_message_at"].split(":")
    return max(now.astimezone(IST).replace(hour=int(h), minute=int(m), second=0, microsecond=0), now + timedelta(minutes=opts["group_wait_min"]))


async def _queue(conn: Any, events: Sequence[Tuple[int, Event]], now: datetime, opts: Dict[str, Any]) -> None:
    """One message for each alert, except that the alerts of one "All my stocks" rule on one day go in at most two: the first waits some minutes for
    others, what comes later goes in one closing message."""
    groups: Dict[Tuple[Any, str], List[Tuple[int, Event]]] = {}
    for i, e in events:
        groups.setdefault((e.user, e.group or f"e{i}"), []).append((i, e))
    for (user, key), items in groups.items():
        one = items[0][1].group is None
        mid = None
        if not one:
            first = await conn.fetchrow("SELECT id, status, send_after FROM alert_messages WHERE user_id = $1 AND group_key = $2 FOR UPDATE", user, key + ":1")
            if first and first["status"] == "waiting" and first["send_after"] > now:
                mid = first["id"]
            elif first:
                mid = await conn.fetchval("INSERT INTO alert_messages (user_id, group_key, template, send_after, due_at, created_at) VALUES ($1, $2, '', $3, $3, $4) ON CONFLICT (user_id, group_key) DO UPDATE SET "
                                          "template = alert_messages.template RETURNING id", user, key + ":2", closing(now, opts), now)
            key += ":1"
        if mid is None:
            at = max(now, items[0][1].send_at or now + (timedelta(0) if one else timedelta(minutes=opts["group_wait_min"])))
            mid = await conn.fetchval("INSERT INTO alert_messages (user_id, group_key, template, counts, send_after, due_at, created_at) VALUES ($1, $2, '', $3, $4, $4, $5) RETURNING id",
                                      user, key, items[0][1].counts, at, now)
        await conn.executemany("INSERT INTO alert_message_events (message_id, event_id) VALUES ($1, $2) ON CONFLICT DO NOTHING", [(mid, i) for i, _ in items])


async def weekly(conn: Any, rows: Sequence[Dict[str, Any]], now: datetime) -> int:
    """Puts lines in the next weekly message: one for each name and alert; a later figure of the same week takes the place of the earlier one."""
    if not rows:
        return 0
    await conn.executemany("INSERT INTO alert_weekly (user_id, rule_id, alert, kind, code, line, channel, dedupe_key, created_at) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9) "
                           "ON CONFLICT (user_id, dedupe_key) DO UPDATE SET line = EXCLUDED.line, channel = EXCLUDED.channel WHERE alert_weekly.sent_at IS NULL",
                           [(r["user"], r.get("rule"), r["alert"], r.get("kind"), r.get("code"), r["line"], r["channel"], r["dedupe"], now) for r in rows])
    return len(rows)


# ------------------------------------------------------------------------------------------------------------------ the members' own alerts

RULES_SQL = f"""
SELECT r.*, u.plan, u.plan_until, u.role FROM alert_rules r JOIN users u ON u.id = r.user_id
WHERE r.status = 'on' AND r.deleted_at IS NULL AND u.status = 'active' AND u.email_verified_at IS NOT NULL AND {MEMBER_SQL} ORDER BY r.user_id, r.id
"""   # nosec B608 - MEMBER_SQL is a constant


async def load_rules(conn: Any, when: str, now: datetime) -> List[Any]:
    """The alerts that are on and that the member's plan has today: an alert of a higher plan waits, and so do the newest ones above the plan's number."""
    out, n = [], Counter()
    for r in await conn.fetch(RULES_SQL):
        a = catalog.READY.get(r["alert"])
        if not a:
            continue
        _, tier = member_tier(r["plan"], r["plan_until"], r["role"], now)
        n[r["user_id"]] += 1
        if a["checked"] == when and has(tier, catalog.tier(r["alert"])) and n[r["user_id"]] <= ALERT_LIMITS[tier]:
            out.append(r)
    return out


def names_of(r: Any, mine: Dict[str, instruments.Mine]) -> List[Key]:
    if r["target"] == "one":
        return [(r["kind"], r["code"])]
    m = mine[str(r["user_id"])]
    kinds = catalog.READY[r["alert"]]["applies_to"]
    if r["target"] == "all_funds":
        return [("fund", c) for c in m.funds]
    return [("stock", s) for s in m.stocks] + ([("etf", s) for s in m.etfs] if "etf" in kinds else [])


def targets(rows: Sequence[Any], mine: Dict[str, instruments.Mine]) -> Tuple[List[Tuple[Any, List[Key]]], List[Key]]:
    out = [(r, names_of(r, mine)) for r in rows]
    return out, sorted({k for _, ks in out for k in ks})


async def prepare(conn: Any, when: str, now: datetime) -> Tuple[List[Tuple[Any, List[Key]]], List[Key]]:
    rows = await load_rules(conn, when, now)
    mine = await instruments.mine(conn, sorted({r["user_id"] for r in rows if r["target"] != "one"}))
    return targets(rows, mine)


def _dedupe(r: Any, key: Key, tail: str) -> str:
    return f"rule:{r['id']}:{key[0]}:{key[1]}:{tail}"


def group_of(r: Any, today: date) -> Optional[str]:
    return None if r["target"] == "one" else f"rule:{r['id']}:{today.isoformat()}"


def same_side(a: float, b: float, v: float) -> bool:
    return (a <= v) == (b <= v) and (a >= v) == (b >= v)


async def check(conn: Any, todo: Sequence[Tuple[Any, List[Key]]], facts: Dict[Key, Dict[str, Any]], now: datetime, opts: Dict[str, Any]) -> Dict[str, int]:
    """One run over the members' alerts. Returns what it did: {"checked", "no_figure", "fired", "weekly"}."""
    today, count = now.astimezone(IST).date(), Counter()
    stated = [r["id"] for r, _ in todo if r["alert"] in rules.CROSSING or r["frequency"] == "every"]
    state = {(s["rule_id"], s["kind"], s["code"]): s for s in await conn.fetch("SELECT * FROM alert_rule_state WHERE rule_id = ANY($1::bigint[])", stated)} if stated else {}
    put: List[Tuple[Any, ...]] = []
    hits: List[Tuple[Any, Key, rules.Seen, str]] = []
    off: List[int] = []
    for r, keys in todo:
        fn, v = rules.RULES[r["alert"]], float(r["value"]) if r["value"] is not None else None
        crossing, freq = r["alert"] in rules.CROSSING, r["frequency"]
        added = r["created_at"].astimezone(IST).date()
        for key in keys:
            f = facts.get(key)
            st = state.get((r["id"], *key)) if crossing or freq == "every" else None
            last = float(st["last_value"]) if st and st["last_value"] is not None else None
            seen = fn(f, v, last) if f else None
            if seen is None:
                count["no_figure"] += 1
                continue
            count["checked"] += 1
            of = f["day"] if "day" in f and "at" not in f else today
            on, armed = seen.on, st["armed"] if st else True
            if on and seen.since is not None and seen.since < max(added, today - timedelta(days=FRESH_DAYS)):
                on = False                                    # these figures were out before the alert was added
            fired = None
            if on and "rows" in seen.say:                     # trades: each filed row is an alert of its own, once
                oldest = max(added, today - timedelta(days=FRESH_DAYS))
                rows = [x for x in seen.say["rows"] if x["on"] >= oldest]
                for x in rows[:1] if freq == "once" else rows:
                    hits.append((r, key, seen._replace(say={"rows": [x]}), x["ref"]))
                if freq == "once" and rows:
                    off.append(r["id"])
            elif on:
                if freq == "every":
                    gap = not st or not st["last_fired_at"] or (now - st["last_fired_at"]).total_seconds() >= opts["every_time_gap_min"] * 60
                    if (armed or crossing) and gap:
                        hits.append((r, key, seen, now.astimezone(IST).strftime("%Y-%m-%dT%H:%M")))
                        fired = now
                elif freq == WEEKLY_FREQ:
                    hits.append((r, key, seen, "w" + (seen.key or "%d-%02d" % of.isocalendar()[:2])))
                else:                                         # the day of the figures, not of the run: the morning's second evening run finds the same alert
                    hits.append((r, key, seen, seen.key or of.isoformat()))
                    if freq == "once":
                        off.append(r["id"])
            if freq == "every" or crossing:
                ready = not seen.on if freq == "every" else True
                moved = crossing and v is not None and seen.now is not None and (last is None or not same_side(last, seen.now, v))
                if st is None or moved or ready != armed or fired:
                    put.append((r["id"], key[0], key[1], ready, seen.now if crossing else None, fired or (st["last_fired_at"] if st else None)))
    known = await instruments.find(conn, {k for _, k, _, _ in hits}) if hits else {}
    events, lines = [], []
    for r, key, seen, tail in hits:
        name = (known.get(key) or {}).get("name") or key[1]
        f = facts[key]
        at = f["at"] if "at" in f else f.get("day") or seen.say.get("quarter") or seen.since or today
        said = words.ready(r["alert"], name, key[0], r["value"], seen.say, at, r["frequency"] == "once")
        if r["frequency"] == WEEKLY_FREQ:
            lines.append({"user": r["user_id"], "rule": r["id"], "alert": r["alert"], "kind": key[0], "code": key[1], "channel": r["channel"], "dedupe": _dedupe(r, key, tail),
                          "line": f"{name}: {said.what}" if said.what else said.line})
        else:
            events.append(Event(r["user_id"], r["alert"], said.title, said.body, _dedupe(r, key, tail), words.event_facts(r["alert"], name, key[0], r["value"], said, seen.say, at), r["channel"],
                                r["id"], key[0], key[1], (known.get(key) or {}).get("isin") or r["isin"], instruments.link(*key), bool(r["push"]), group_of(r, today)))
    async with conn.transaction():
        made = await save(conn, events, now, opts)
        count["fired"] = len(made)
        count["weekly"] = await weekly(conn, lines, now)
        for i in range(0, len(put), BATCH * 10):
            part = put[i:i + BATCH * 10]
            await conn.execute("INSERT INTO alert_rule_state (rule_id, kind, code, armed, last_value, last_fired_at, checked_at) SELECT x.*, $7 FROM unnest($1::bigint[], $2::text[], $3::text[], $4::boolean[], "
                               "$5::numeric[], $6::timestamptz[]) AS x ON CONFLICT (rule_id, kind, code) DO UPDATE SET armed = EXCLUDED.armed, last_value = EXCLUDED.last_value, "
                               "last_fired_at = EXCLUDED.last_fired_at, checked_at = EXCLUDED.checked_at", *([p[j] for p in part] for j in range(6)), now)
        if made:
            await conn.execute("UPDATE alert_rules SET last_sent_at = $2 WHERE id IN (SELECT rule_id FROM alert_events WHERE id = ANY($1::bigint[]))", made, now)
        if off:                                               # once, then off: also when the alert itself was saved by an earlier run that stopped here
            await conn.execute("UPDATE alert_rules SET status = 'sent', updated_at = $2 WHERE id = ANY($1::bigint[]) AND status = 'on'", sorted(set(off)), now)
    return dict(count)


def at_time(d: date, hhmm: str) -> datetime:
    h, m = hhmm.split(":")
    return datetime.combine(d, time(int(h), int(m)), IST)


def either(*xs: Iterable[Any]) -> List[Any]:
    return list(dict.fromkeys(x for it in xs for x in it))
