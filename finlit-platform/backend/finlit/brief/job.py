"""The `member-brief` job (task #831, D10): on weekday mornings (the MORNING window, 05:00 to 08:00 IST), one brief per member with something new
since their last brief (at most 3 days back), stored in member_brief, announced by one bell item; each trend break of a holding also gets its own
bell item, once (member_trend_alert). Members are those whose plan has the equity portfolio and watchlists, active and verified, who have not
switched the brief off (prefs.morningBrief = false). Resumable: a member who already has today's brief is skipped."""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from . import build

log = logging.getLogger("finlit.brief")
IST = timezone(timedelta(hours=5, minutes=30))
LOOKBACK_DAYS = 3
PLANS = ("silver", "gold", "equity", "combined", "platinum")      # the plans with the equity portfolio and watchlists (as targetalerts)

MEMBERS_SQL = """
SELECT u.id, s.watchlist, s.portfolio, s.prefs, (SELECT max(b.created_at) FROM member_brief b WHERE b.user_id = u.id) AS last_brief,
       EXISTS (SELECT 1 FROM member_brief b WHERE b.user_id = u.id AND b.day = $1) AS done
FROM users u JOIN user_state s ON s.user_id = u.id
WHERE u.status = 'active' AND u.email_verified_at IS NOT NULL AND u.plan = ANY($2::text[]) AND (u.plan_until IS NULL OR u.plan_until > now())
ORDER BY u.id"""


def _prefs(v: Any) -> Dict[str, Any]:
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except ValueError:
            return {}
    return v if isinstance(v, dict) else {}


def brief_body(lines) -> str:
    """The bell item's text: the first three lines, as the page shows them."""
    out = []
    for x in lines[:3]:
        who = f"{x['company']}: " if x.get("company") else ""
        out.append(f"{who}{x['title']}" + (f" ({x['figure']})" if x.get("figure") and x["kind"] != "trend" else ""))
    return "\n".join(out)


async def run(st, now: Optional[datetime] = None, max_minutes: float = 15.0, clock=time.monotonic) -> Dict[str, Any]:
    t0 = clock()
    now = now or datetime.now(timezone.utc)
    today = now.astimezone(IST).date()
    out: Dict[str, Any] = {"day": today.isoformat(), "members": 0, "briefs": 0, "lines": 0, "trendAlerts": 0, "empty": 0, "already": 0, "off": 0}
    async with st.pool.acquire() as conn:
        members = await conn.fetch(MEMBERS_SQL, today, list(PLANS))
        has_trades = bool(await conn.fetchval("SELECT to_regclass('public.insider_trade') IS NOT NULL"))
        everyone = sorted({s for m in members for part in build.member_symbols(m["watchlist"], m["portfolio"]) for s in part})
        quarters = await build.quarters_by_symbol(conn, everyone) if everyone else {}
    out["members"] = len(members)
    policy_cache: Dict[Any, Any] = {}
    for m in members:
        if (clock() - t0) / 60 >= max_minutes:
            out["stopped"] = f"time budget of {max_minutes:g} min used; the next run continues"
            break
        if m["done"]:
            out["already"] += 1
            continue
        if _prefs(m["prefs"]).get("morningBrief") is False:
            out["off"] += 1
            continue
        held, followed = build.member_symbols(m["watchlist"], m["portfolio"])
        since = max(m["last_brief"] or now - timedelta(days=1), now - timedelta(days=LOOKBACK_DAYS))
        async with st.pool.acquire() as conn:
            key = since.replace(minute=0, second=0, microsecond=0)
            if key not in policy_cache:
                policy_cache[key] = await build.policy_lines(conn, since, now)
            lines = await build.lines_for(conn, held, followed, since, now, quarters, policy_cache[key], has_trades)
            if not lines:
                out["empty"] += 1
                continue
            async with conn.transaction():
                bid = await conn.fetchval("INSERT INTO member_brief (user_id, day, since, items, counts) VALUES ($1, $2, $3, $4::jsonb, $5::jsonb) "
                                          "ON CONFLICT (user_id, day) DO NOTHING RETURNING id",
                                          m["id"], today, since, json.dumps(lines, default=str), json.dumps(build.counts(lines)))
                if bid is None:
                    out["already"] += 1
                    continue
                await conn.execute("INSERT INTO notifications (user_id, kind, title, body, link) VALUES ($1, 'brief', $2, $3, '/brief')",
                                   m["id"], build.bell_title(today, lines), brief_body(lines))
                for x in lines:
                    if x["kind"] != "trend":
                        continue
                    new = await conn.fetchval("INSERT INTO member_trend_alert (user_id, symbol, quarter, measure) VALUES ($1, $2, $3, $4) "
                                              "ON CONFLICT DO NOTHING RETURNING 1", m["id"], x["symbol"], x["quarter"], x["measure"])
                    if new:
                        await conn.execute("INSERT INTO notifications (user_id, symbol, kind, title, body, link) VALUES ($1, $2, 'trend', $3, $4, $5)",
                                           m["id"], x["symbol"], f"{x['symbol']}: {x['title'].lower()}", x["figure"], x["link"])
                        out["trendAlerts"] += 1
        out["briefs"] += 1
        out["lines"] += len(lines)
    out["minutes"] = round((clock() - t0) / 60, 2)
    out["status"] = "ok"
    return out
