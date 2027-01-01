"""Task #621, pack 01 (Changes view): "Tell me when this list changes" on a ready-made list of the Advanced stock screener.

A member turns it on for one list (with its options); the alert run that follows a saved close tells the member once, in the bell and by e-mail where
the member gets alert e-mails, when that close's saved list differs from the one before (who joined, who left and why, in the list's own words). Only
changes saved after the member turned it on count. Dedupe is the primary key of auto_alert_sent (member, list, kind list_change, options and close),
so a repeat of the alert run never sends it twice. Each list turned on counts as one alert against the plan's alert allowance. Describes the list;
never advises."""
from __future__ import annotations

import logging
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from .history import reason_now


log = logging.getLogger("finlit.presets.listalerts")
KIND = "list_change"
PER_RUN = 10           # at most this many per member per run, so a first run cannot flood anyone
FOOTER = "This describes the list; it is not advice."
NAMES_SHOWN = 6


async def count(conn, user_id: Any) -> int:
    """How many lists the member has asked to hear about (each counts as one alert). 0 when the table is not there yet."""
    try:
        return int(await conn.fetchval("SELECT count(*) FROM screen_list_alerts WHERE user_id = $1", user_id) or 0)
    except Exception:
        return 0


def _names(xs: List[str]) -> str:
    shown = xs[:NAMES_SHOWN]
    more = len(xs) - len(shown)
    return ", ".join(shown) + (f" and {more} more" if more > 0 else "")


def message(name: str, day: date, joined: List[str], left: List[Tuple[str, Optional[str]]]) -> Tuple[str, str]:
    """"<List>: 2 joined, 1 left" / "After the 7 Dec close: joined A, B. Left: C (its trend weakened). ..." """
    d = f"{day.day} {day.strftime('%b')}"
    title = f"{name}: {len(joined)} joined, {len(left)} left"
    parts = [f"After the {d} close, the saved list changed."]
    if joined:
        parts.append(f"Joined: {_names(joined)}.")
    if left:
        why = [f"{s} ({r})" if r else s for s, r in left]
        parts.append(f"Left: {_names(why)}.")
    parts.append(FOOTER)
    return title, " ".join(parts)


async def _change(conn, preset_id: str, chips: str, since: date) -> Optional[Tuple[date, List[str], List[Tuple[str, Optional[str]]]]]:
    """The latest saved close of the list and what changed against the saved list before it, if that close is on or after `since`."""
    days = await conn.fetch("SELECT session FROM screen_runs WHERE preset_id=$1 AND chips=$2 ORDER BY session DESC LIMIT 2", preset_id, chips)
    if len(days) < 2 or days[0]["session"] < since:
        return None
    now_d, prev_d = days[0]["session"], days[1]["session"]
    rows = await conn.fetch("SELECT session, symbol FROM screen_snapshots WHERE preset_id=$1 AND chips=$2 AND session = ANY($3::date[])", preset_id, chips, [now_d, prev_d])
    now = {r["symbol"] for r in rows if r["session"] == now_d}
    before = {r["symbol"] for r in rows if r["session"] == prev_d}
    joined, gone = sorted(now - before), sorted(before - now)
    if not joined and not gone:
        return None
    why = {r["symbol"]: reason_now(r["left_reason"]) for r in await conn.fetch(
        "SELECT symbol, left_reason FROM screen_spells WHERE preset_id=$1 AND chips=$2 AND left_on = $3", preset_id, chips, now_d)}
    return now_d, joined, [(s, why.get(s)) for s in gone]


async def auto_list_alerts(pool, mailer, site_url: str) -> int:
    """Runs with the other built-in alerts (alertengine.evaluate). Nothing is sent while the Track record switch is off."""
    from ..alertengine import deliver
    from .registry import BY_ID
    sent = 0
    async with pool.acquire() as conn:
        try:
            on = bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = 'p1_track'"))
        except Exception:
            on = False
        if not on:
            return 0
        subs = await conn.fetch(
            "SELECT a.user_id, a.preset_id, a.chips, a.created_at, u.email, s.prefs FROM screen_list_alerts a JOIN users u ON u.id = a.user_id "
            "LEFT JOIN user_state s ON s.user_id = u.id WHERE u.status = 'active' AND u.email_verified_at IS NOT NULL AND u.plan IN ('gold', 'platinum') "
            "AND (u.plan_until IS NULL OR u.plan_until > now()) ORDER BY a.user_id, a.created_at")
        per: Dict[Any, int] = {}
        changes: Dict[Tuple[str, str, date], Any] = {}
        for a in subs:
            if per.get(a["user_id"], 0) >= PER_RUN:
                continue
            p = BY_ID.get(a["preset_id"])
            if p is None:
                continue
            since = a["created_at"].date()
            key = (a["preset_id"], a["chips"], since)
            try:
                if key not in changes:
                    changes[key] = await _change(conn, a["preset_id"], a["chips"], since)
                ch = changes[key]
                if not ch:
                    continue
                day, joined, left = ch
                new = await conn.fetchval("INSERT INTO auto_alert_sent (user_id, symbol, kind, period) VALUES ($1, $2, $3, $4) ON CONFLICT DO NOTHING RETURNING 1",
                                          a["user_id"], a["preset_id"], KIND, f"{a['chips']}|{day.isoformat()}")
                if not new:
                    continue
                title, body = message(p.name, day, joined, left)
                await deliver(conn, mailer, site_url, {"id": a["user_id"], "email": a["email"], "prefs": a["prefs"]},
                              {"id": None, "symbol": None, "channels": ["app", "browser", "email"]}, title, body, f"/advanced-score-screener?preset={a['preset_id']}")
                per[a["user_id"]] = per.get(a["user_id"], 0) + 1
                sent += 1
            except Exception:   # one member's trouble must not stop the rest
                log.exception("list-change alert failed for %s", a["preset_id"])
    log.info("list-change alerts: %d sent", sent)
    return sent

