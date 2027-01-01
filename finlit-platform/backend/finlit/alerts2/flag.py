"""The switch of the new Alerts feature (task #958): the row `alerts_v2` of feature_flags, off by default.

Off means off for everybody, administrators included, so the site looks and works as before. To look at the feature before it opens, a named member is let in
with a row in alert_testers; nobody else sees anything.
"""
from __future__ import annotations

from typing import Any, List


FLAG = "alerts_v2"
OPEN_SQL = ("SELECT coalesce((SELECT enabled FROM feature_flags WHERE name = 'alerts_v2'), false) OR EXISTS ("
            "SELECT 1 FROM alert_testers WHERE user_id = $1)")
# the members the jobs work for: everyone while the switch is on, else only the testers (inside a query that names the members' table u)
MEMBER_SQL = ("(coalesce((SELECT enabled FROM feature_flags WHERE name = 'alerts_v2'), false) "
              "OR EXISTS (SELECT 1 FROM alert_testers t WHERE t.user_id = u.id))")


async def is_open(conn: Any, user_id: Any) -> bool:
    return bool(user_id) and bool(await conn.fetchval(OPEN_SQL, user_id))


async def anyone(conn: Any) -> bool:
    """Whether the jobs have anybody to work for."""
    return bool(await conn.fetchval("SELECT coalesce((SELECT enabled FROM feature_flags WHERE name = 'alerts_v2'), false) "
                                    "OR EXISTS (SELECT 1 FROM alert_testers)"))


async def named(pool: Any, ctx: Any) -> List[str]:
    """["alerts_v2"] in /api/auth/me when the feature is open to this member."""
    if not ctx.authed:
        return []
    try:
        async with pool.acquire() as conn:
            return [FLAG] if await is_open(conn, ctx.user_id) else []
    except Exception:          # no table yet, or a database hiccup: signing in never waits on this
        return []


async def check(conn: Any, ctx: Any) -> None:
    from ..auth.routes import fail        # here, not at the top: the alert engine reads this file's SQL without the web app
    if not await is_open(conn, ctx.user_id):
        raise fail(404, "not_found")
