"""Today's alerts (the table `alerts`) on the new page (the pack's step 1, point 2).

An old alert is copied into alert_rules when one of the 32 ready-made alerts says exactly the same: the same condition, a value the new form offers, and the
same way of firing again. Every other old alert (a 1-month return, a filing of a list, a value of 4%, ...) stays where it is: today's engine keeps checking it,
it still shows under "Alerts you added", and nothing is lost or changed. The old table is only read. A copied alert is checked by the new jobs and left out
by the old engine while the feature is open (alertengine.evaluate), so it never fires twice; with the switch off, the old engine has all of them again.

The copy can run any number of times: alert_rules.old_id is unique, so an alert is copied once. `python -m finlit.worker copy-alerts` prints how many were
read, copied and skipped, with the reason for each skip (--dry-run changes nothing). The page also copies the member's own new ones when it is opened.
"""
from __future__ import annotations

from collections import Counter
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from . import catalog
from .flag import OPEN_SQL

# old metric and direction -> (new alert, what the old value is multiplied by)
SAME: Dict[Tuple[str, str], Tuple[str, int]] = {
    ("price", "above"): ("price_above", 1), ("price", "below"): ("price_below", 1),
    ("move_abs", "above"): ("price_move_day", 1), ("change_pct", "above"): ("price_rise_day", 1), ("change_pct", "below"): ("price_fall_day", -1),
    ("volume_x", "above"): ("volume_spike", 1), ("rsi14", "above"): ("rsi_above", 1), ("rsi14", "below"): ("rsi_below", 1),
    ("pe", "below"): ("pe_below", 1), ("dividend_yield", "above"): ("dividend_yield_above", 1),
    ("promoter_chg", "below"): ("promoter_sell", -1), ("fii_chg", "above"): ("fii_buy", 1), ("fii_chg", "below"): ("fii_sell", -1),
}
STATUS = {"active": "on", "paused": "off", "done": "sent"}


def mapped(a: Any) -> Tuple[Optional[Dict[str, Any]], str]:
    """(the new alert's fields, "") or (None, why it stays where it is)."""
    if a["list_ref"] or not a["symbol"]:
        return None, "about a whole list"
    hit = SAME.get((a["metric"], a["op"]))
    if not hit:
        return None, "no ready-made alert says the same"
    alert, sign = hit
    if a["value"] is None:
        return None, "no value"
    try:
        value = catalog.clean_value(alert, Decimal(a["value"]) * sign)
    except ValueError:
        return None, "a value the new form does not offer"
    new = catalog.READY[alert]
    freq = a["repeat"] if new["checked"] == "market_hours" else "now" if a["repeat"] == "every" else None
    if freq not in catalog.frequencies(new):
        return None, "\"once\" is not a choice of the new alert"
    if "whatsapp" in (a["channels"] or []):
        return None, "sent on today's WhatsApp connection"
    return {"alert": alert, "value": value, "frequency": freq, "status": STATUS[a["status"]], "note": a["note"], "push": "browser" in (a["channels"] or [])}, ""


async def copy(conn: Any, users: Optional[List[Any]] = None, dry: bool = False) -> Dict[str, Any]:
    """Copies what is not copied yet, for some members or for all. {"read", "copied", "already", "skipped": {reason: count}}."""
    rows = await conn.fetch("SELECT a.*, r.id AS has FROM alerts a LEFT JOIN alert_rules r ON r.old_id = a.id WHERE $1::uuid[] IS NULL OR a.user_id = ANY($1::uuid[]) ORDER BY a.created_at, a.id", users)
    out: Dict[str, Any] = {"read": len(rows), "copied": 0, "already": 0}
    skipped: Counter = Counter()
    for a in rows:
        if a["has"]:
            out["already"] += 1
            continue
        new, why = mapped(a)
        if new is None:
            skipped[why] += 1
            continue
        if dry:
            out["copied"] += 1
            continue
        async with conn.transaction():
            # the same alert twice (one "once", one "every") is one alert on the new page: the second stays an old one
            rid = await conn.fetchval("INSERT INTO alert_rules (user_id, target, kind, code, alert, value, frequency, channel, status, note, push, old_id, last_sent_at, created_at) "
                                      "VALUES ($1, 'one', 'stock', $2, $3, $4, $5, 'dashboard', $6, $7, $8, $9, $10, $11) ON CONFLICT DO NOTHING RETURNING id",
                                      a["user_id"], a["symbol"], new["alert"], new["value"], new["frequency"], new["status"], new["note"], new["push"], a["id"], a["last_fired_at"], a["created_at"])
            if rid is None:
                skipped["the same alert is there already"] += 1
                continue
            # where the old engine last saw it, so nothing fires just because it was moved; a level keeps the price of that check
            level = catalog.READY[new["alert"]]["value_type"] == "price"
            await conn.execute("INSERT INTO alert_rule_state (rule_id, kind, code, armed, last_value, last_fired_at) VALUES ($1, 'stock', $2, $3, $4, $5)",
                               rid, a["symbol"], not a["met"], a["last_value"] if level else None, a["last_fired_at"])
            out["copied"] += 1
    out["skipped"] = dict(skipped)
    return out


async def forget(conn: Any, old_id: Any) -> None:
    """The old alert was changed or deleted through today's addresses: its copy goes, and is made again from what the old one says now (if it is there)."""
    await conn.execute("DELETE FROM alert_rules WHERE old_id = $1", old_id)


ADDED_SQL = ("SELECT count(*) FROM alert_rules WHERE user_id = $1 AND old_id IS NULL AND status = 'on' AND deleted_at IS NULL "
             "AND (" + OPEN_SQL.removeprefix("SELECT ") + ")")   # nosec B608 - constants only


async def added(conn: Any, user_id: Any) -> int:
    """Alerts that are on and were added on the new page, for the plan's limit in today's form."""
    return int(await conn.fetchval(ADDED_SQL, user_id))
