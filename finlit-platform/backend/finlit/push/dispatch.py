"""Sending web push and making reminders (task #854, FinLit AI plan D15). Run by the member-alert job (worker check-alerts) after it has checked
the alerts, so no new process is started on the server: every 15 minutes in market hours and on weekday evenings at 19:10 IST.

  * push_pending()   the notices flagged for the browser (notifications.push: an alert with the browser channel, FinLit's built-in alerts, a
                     reminder) made in the last day and not pushed yet, to each of the member's devices that takes their kind. A notice is
                     marked pushed once it reached one device, or when the member has no device for it; a failure is tried again, 3 times at
                     most. A device the push service says is gone is marked so and never sent to again.
  * make_reminders() once a day (the evening run): for each member with a device that takes reminders, the companies in their Equity portfolio
                     and watchlists that have results (feed_items, kind 'result') or an earnings call (concall_docs, an earnings-call schedule letter's
                     call_date) on the next trading day (Friday evening covers the weekend and Monday): one notice per member, naming them.
                     Each company and day is reminded once (push_reminders).

Describes dates and names only; never advises. Without the server's VAPID key nothing is sent and no reminder is made ("not switched on yet").
"""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from . import webpush

log = logging.getLogger("finlit.push")

QUEUE_HOURS = 24          # a notice older than this is never pushed (it is in the bell already; a late push would mislead)
MAX_TRIES = 3
PER_RUN = 500             # notices a run
GONE = (404, 410)
NAMES_IN_TITLE = 3


def kind_of(notice_kind: str) -> str:
    """Which device setting a notice needs: reminders for a reminder, alerts for everything else."""
    return "reminders" if notice_kind == "reminder" else "alerts"


def horizon(today: date) -> List[date]:
    """The days a reminder made this evening covers: tomorrow, through the next weekday (Friday: Saturday, Sunday, Monday). Pure: tested."""
    out, d = [], today
    while True:
        d += timedelta(days=1)
        out.append(d)
        if d.weekday() < 5:
            return out


def _names(items: Sequence[Mapping[str, Any]]) -> str:
    n = [str(i.get("company") or i["symbol"]) for i in items]
    return n[0] if len(n) == 1 else ", ".join(n[:-1]) + " and " + n[-1]


def _day(d: date, today: date) -> str:
    return "Tomorrow" if d == today + timedelta(days=1) else f"On {d.strftime('%a')} {d.day} {d.strftime('%b')}"


def reminder_text(items: Sequence[Mapping[str, Any]], today: date) -> Tuple[str, str, str]:
    """(title, body, link) of one member's reminder. items: {symbol, company, what: result|call, on: date}. Pure: tested.
    "Tomorrow: results of TCS and Infosys" / "Results: TCS, Infosys (Tue 22 Dec). Earnings call: HDFC Bank (Tue 22 Dec)." """
    items = sorted(items, key=lambda i: (i["on"], i["what"] != "result", str(i.get("company") or i["symbol"])))
    first = items[0]["on"]
    res = [i for i in items if i["what"] == "result"]
    calls = [i for i in items if i["what"] == "call"]
    head_items = [i for i in items if i["on"] == first]
    kinds = {i["what"] for i in head_items}
    what = "results" if kinds == {"result"} else "earnings calls" if kinds == {"call"} else "results and calls"
    shown = head_items[:NAMES_IN_TITLE]
    more = len(head_items) - len(shown)
    title = f"{_day(first, today)}: {what} of {_names(shown)}" + (f" and {more} more" if more else "")
    parts = []
    for label, group in (("Results", res), ("Earnings call", calls)):
        if group:
            parts.append(f"{label}: " + ", ".join(f"{i.get('company') or i['symbol']} ({i['on'].strftime('%a')} {i['on'].day} {i['on'].strftime('%b')})"
                                                 for i in group[:12]) + (f" and {len(group) - 12} more" if len(group) > 12 else "") + ".")
    body = " ".join(parts) + " From the companies in your portfolio and watchlists. Information only, not investment advice."
    syms = {i["symbol"] for i in items}
    link = f"/stocks/{items[0]['symbol']}" if len(syms) == 1 and not calls else "/results"
    return title, body, link


# ------------------------------------------------------------------------------------------------ the queue
async def push_pending(store, http: Any, vkeys: Any, now: Optional[datetime] = None, limit: int = PER_RUN) -> Dict[str, int]:
    now = now or datetime.now(timezone.utc)
    out = {"notices": 0, "sent": 0, "devices": 0, "noDevice": 0, "failed": 0, "gone": 0}
    async with store.pool.acquire() as conn:
        rows = [dict(r) for r in await conn.fetch(
            "SELECT id, user_id, kind, title, body, link FROM notifications WHERE push AND pushed_at IS NULL AND push_tries < $1 AND created_at >= $2 "
            "ORDER BY created_at LIMIT $3", MAX_TRIES, now - timedelta(hours=QUEUE_HOURS), limit)]
        subs: Dict[Any, List[Dict[str, Any]]] = {}
        users = list({r["user_id"] for r in rows})
        if users:
            for s in await conn.fetch("SELECT id, user_id, endpoint, p256dh, auth, kinds FROM push_subscriptions WHERE user_id = ANY($1::uuid[]) "
                                      "AND gone_at IS NULL", users):
                subs.setdefault(s["user_id"], []).append(dict(s))
    for n in rows:
        out["notices"] += 1
        devices = [s for s in subs.get(n["user_id"], []) if kind_of(n["kind"]) in (s["kinds"] or [])]
        if not devices:
            out["noDevice"] += 1
            async with store.pool.acquire() as conn:
                await conn.execute("UPDATE notifications SET pushed_at = $2 WHERE id = $1", n["id"], now)
            continue
        msg = webpush.payload(n["title"], n["body"] or "", n["link"] or "/", f"finlit-{n['id']}")   # the page's own tag: shown once, never twice
        reached = gone = 0
        for s in devices:
            status, detail = await webpush.send(http, s, msg, vkeys)
            out["devices"] += 1
            async with store.pool.acquire() as conn:
                if status in (200, 201, 202):
                    reached += 1
                    await conn.execute("UPDATE push_subscriptions SET last_ok_at = $2, fails = 0, last_detail = 'sent' WHERE id = $1", s["id"], now)
                elif status in GONE:
                    gone += 1
                    out["gone"] += 1
                    await conn.execute("UPDATE push_subscriptions SET gone_at = $2, last_detail = $3 WHERE id = $1", s["id"], now,
                                       f"{status}: the browser dropped this subscription")
                    s["kinds"] = []                      # not sent to again in this run
                else:
                    await conn.execute("UPDATE push_subscriptions SET last_fail_at = $2, fails = fails + 1, last_detail = $3 WHERE id = $1",
                                       s["id"], now, f"{status}: {detail}"[:200])
        async with store.pool.acquire() as conn:
            if reached or gone == len(devices):
                out["sent"] += bool(reached)
                await conn.execute("UPDATE notifications SET pushed_at = $2 WHERE id = $1", n["id"], now)
            else:
                out["failed"] += 1
                await conn.execute("UPDATE notifications SET push_tries = push_tries + 1 WHERE id = $1", n["id"])
    return out


# ------------------------------------------------------------------------------------------------ reminders
async def make_reminders(store, today: date) -> Dict[str, int]:
    from ..superinvestors_follow import member_stocks
    days = horizon(today)
    out = {"members": 0, "reminders": 0, "notices": 0}
    async with store.pool.acquire() as conn:
        members = await conn.fetch(
            "SELECT DISTINCT u.user_id, u.portfolio, u.watchlist FROM user_state u JOIN push_subscriptions s ON s.user_id = u.user_id "
            "WHERE s.gone_at IS NULL AND 'reminders' = ANY(s.kinds)")
        for m in members:
            syms = sorted({s for s, _isin, _w in member_stocks(m["portfolio"], m["watchlist"])})
            if not syms:
                continue
            out["members"] += 1
            res = await conn.fetch(
                "SELECT DISTINCT ON (symbol, item_date) symbol, company, item_date AS on FROM feed_items WHERE kind = 'result' "
                "AND symbol = ANY($1::text[]) AND item_date = ANY($2::date[]) ORDER BY symbol, item_date, id DESC", syms, days)
            calls = await conn.fetch(
                "SELECT DISTINCT ON (c.symbol, c.call_date) c.symbol, coalesce(n.name, c.symbol) AS company, c.call_date AS on FROM concall_docs c "
                "LEFT JOIN companies n ON n.symbol = c.symbol WHERE c.kind = 'schedule' AND c.earnings AND c.symbol = ANY($1::text[]) "
                "AND c.call_date = ANY($2::date[]) ORDER BY c.symbol, c.call_date", syms, days)
            items = [{"symbol": r["symbol"], "company": r["company"], "what": "result", "on": r["on"]} for r in res] + \
                    [{"symbol": r["symbol"], "company": r["company"], "what": "call", "on": r["on"]} for r in calls]
            fresh = []
            for i in items:
                if await conn.fetchval("INSERT INTO push_reminders (user_id, symbol, what, on_date) VALUES ($1, $2, $3, $4) "
                                       "ON CONFLICT DO NOTHING RETURNING 1", m["user_id"], i["symbol"], i["what"], i["on"]):
                    fresh.append(i)
            if not fresh:
                continue
            title, body, link = reminder_text(fresh, today)
            await conn.execute("INSERT INTO notifications (user_id, symbol, kind, title, body, link, push) VALUES ($1, $2, 'reminder', $3, $4, $5, true)",
                               m["user_id"], fresh[0]["symbol"] if len({i['symbol'] for i in fresh}) == 1 else None, title, body, link)
            out["reminders"] += len(fresh)
            out["notices"] += 1
    return out


async def run(store, *, reminders: bool, today: Optional[date] = None, http: Any = None, env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]:
    """The member-alert job's share. Never raises: a fault is returned in the counts and never stops the alerts."""
    vkeys = webpush.keys(env)
    if not vkeys:
        return {"status": "off", "note": "web push is not switched on yet (VAPID_PRIVATE_KEY is not set on the server)"}
    out: Dict[str, Any] = {"status": "ok"}
    try:
        if reminders:
            from ..calendars import today_ist
            out["reminders"] = await make_reminders(store, today or today_ist())
    except Exception as e:
        log.exception("push reminders failed")
        out["reminders"] = {"error": type(e).__name__}
    own = http is None
    try:
        if own:
            import httpx
            http = httpx.AsyncClient(timeout=10.0)
        out["push"] = await push_pending(store, http, vkeys)
    except Exception as e:
        log.exception("push sending failed")
        out["push"] = {"error": type(e).__name__}
    finally:
        if own and http is not None:
            await http.aclose()
    return out
