"""Tell me (task #929, change 10): New for you as a notice in the app and the browser, as often as the member chose on a portfolio page.

  prefs.portfolioNotes   c  only when something changes: an evening with a new industry, filing or results item
                         d  every trading evening
                         w  Saturday morning, the week in one note
                         n  never;  no choice made: nothing is sent

Runs as the worker command `portfolio-notes`: weekday evenings after the close (c, d) and Saturday morning (w). Each item is told once, and one note a day at
most: auto_alert_sent (user, "@portfolio", kind, the item's id or the day). Alert emails are off by the owner's rule (mailpolicy.ALERT_EMAILS), so a note is
a bell notice and, where the member allowed it, a browser notice. The items are the page's own (whatsnew.py). Describes; never advice."""

from __future__ import annotations

import json
import logging
from datetime import date
from types import SimpleNamespace
from typing import Any, Dict, List, Optional

log = logging.getLogger("finlit.portfolio_pages.tell")
KEY = "@portfolio"
FOOTER = "This describes what happened around your list; it is information, not investment advice."
CHANGES = ("Industry", "Companies", "Coming up")
LINES = 4
PLANS_MF, PLANS_EQ = ("mfetf", "combined", "silver", "gold", "platinum"), ("equity", "combined", "silver", "gold", "platinum")


def due(choice: Optional[str], day: date) -> bool:
    """Saturday is the weekly note's day; Monday to Friday the evening ones'."""
    return choice == "w" if day.weekday() == 5 else choice in ("c", "d") if day.weekday() < 5 else False


def note(choice: str, items: List[Dict[str, Any]]) -> Optional[Dict[str, str]]:
    """The notice for these items (already without the ones told before), or None when there is nothing to tell."""
    tell = [i for i in items if choice != "c" or i["k"] in CHANGES]
    if not tell:
        return None
    n = len(tell)
    head = tell[0]["h"] if n == 1 else f"{'This week' if choice == 'w' else 'New'} around your investments: {n} things"
    lines = [f"{i['h']}." for i in tell[:LINES]] if n > 1 else [x for x in (tell[0]["m"], tell[0]["y"]) if x]
    return {"title": head, "body": " ".join(lines + ([f"And {n - LINES} more."] if n > LINES else []) + [FOOTER])}


def page_of(plan: str) -> Optional[str]:
    mf, eq = plan in PLANS_MF, plan in PLANS_EQ
    return "all" if mf and eq else "equity" if eq else "etf" if mf else None


LINK = {"all": "/my-investments", "equity": "/holdings", "etf": "/etf-portfolio"}


async def run(store, settings, mailer, site_url: str, today: Optional[date] = None) -> Dict[str, int]:
    from ..alertengine import deliver
    from .api import items_for, today_ist
    day = today or today_ist()
    out = {"members": 0, "sent": 0, "failed": 0}
    app = SimpleNamespace(state=SimpleNamespace(store=store, settings=settings))
    async with store.pool.acquire() as conn:
        users = await conn.fetch(
            "SELECT u.id, u.email, u.plan, u.role, s.prefs FROM users u JOIN user_state s ON s.user_id = u.id WHERE u.status = 'active' AND u.email_verified_at IS NOT NULL "
            "AND s.prefs ->> 'portfolioNotes' IN ('c', 'd', 'w') AND (u.plan_until IS NULL OR u.plan_until > now())")
    for u in users:
        prefs = json.loads(u["prefs"]) if isinstance(u["prefs"], str) else (u["prefs"] or {})
        choice, page = prefs.get("portfolioNotes"), page_of(u["plan"])
        if page is None or not due(choice, day):
            continue
        out["members"] += 1
        try:      # one member's trouble must not stop the rest
            items = await items_for(app, str(u["id"]), page, u["plan"] in ("gold", "platinum"), {"mf": u["plan"] in PLANS_MF, "eq": u["plan"] in PLANS_EQ})
            async with store.pool.acquire() as conn, conn.transaction():
                told = {r["period"] for r in await conn.fetch("SELECT period FROM auto_alert_sent WHERE user_id = $1 AND symbol = $2 AND kind = $3 AND period = ANY($4::text[])",
                                                              u["id"], KEY, f"note_{choice}", [i["id"] for i in items])}
                fresh = [i for i in items if i["id"] not in told]
                words = note(choice, fresh)
                if words is None:
                    continue
                once = await conn.fetchval("INSERT INTO auto_alert_sent (user_id, symbol, kind, period) VALUES ($1, $2, 'portfolio_note', $3) ON CONFLICT DO NOTHING RETURNING 1",
                                           u["id"], KEY, day.isoformat())
                if not once:
                    continue
                await conn.executemany("INSERT INTO auto_alert_sent (user_id, symbol, kind, period) VALUES ($1, $2, $3, $4) ON CONFLICT DO NOTHING",
                                       [(u["id"], KEY, f"note_{choice}", i["id"]) for i in fresh])
                await deliver(conn, mailer, site_url, {"id": u["id"], "email": u["email"], "prefs": u["prefs"]}, {"id": None, "symbol": None, "channels": ["app", "browser"]},
                              words["title"], words["body"], LINK[page])
            out["sent"] += 1
        except Exception:
            out["failed"] += 1
            log.exception("portfolio note failed for one member")
    return out
