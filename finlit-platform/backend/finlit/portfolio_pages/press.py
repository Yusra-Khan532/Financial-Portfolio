"""In the news (task #929): the press headlines of the past week that name a share on the member's list, for the "In the news" tab of What changed on the
Equity portfolio and All my investments.

The source is the Global Desk's media lane (news_items, kind 'media'): the headline as the outlet printed it, its outlet, date and address, never an
article's text. The desk's own rules are kept as they are: nothing is given while the desk is closed to the caller (the world_desk switch; an administrator
sees it), a tip or brokerage-call headline is never given, and a company is matched by its exact or normalised name, never by a near spelling. A headline
with a call word (buy, target, outperform) is left out too, the stricter rule of the company briefs. One headline a company, its newest."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List
from zoneinfo import ZoneInfo

DAYS = 7
MOST = 30                # companies in one answer
IST = ZoneInfo("Asia/Kolkata")
SQL = """
SELECT substr(ie.entity_id, 4) AS s, i.title, i.url, i.published_at, COALESCE(i.outlet, w.name) AS outlet
FROM news_item_entities ie JOIN news_items i ON i.id = ie.item_id JOIN world_sources w ON w.id = i.source_id
WHERE ie.entity_id = ANY($1::text[]) AND ie.method IN ('exact', 'normalised') AND i.kind = 'media' AND i.display_class = 'headline' AND NOT i.tip_flag
  AND i.language = 'en' AND NOT i.translated AND i.published_at > $2 AND i.published_at <= $3
ORDER BY i.published_at DESC, i.id DESC
LIMIT 600
"""


def pick(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The newest headline of each company, newest first; `rows` are newest first. Pure: tested."""
    from ..world_lines import calls
    out: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        if r["s"] not in out and not calls(r["title"]):
            out[r["s"]] = {"s": r["s"], "d": r["published_at"].astimezone(IST).date().isoformat(), "t": " ".join(r["title"].split()), "o": r["outlet"], "u": r["url"]}
    return list(out.values())[:MOST]


async def press(pool: Any, syms: List[str], who: Any, now: datetime) -> Dict[str, Any]:
    """{open, days, rows}. `who`: world/api.py desk_for (None while the desk is closed to the caller)."""
    if who is None or not syms:
        return {"open": who is not None, "days": DAYS, "rows": []}
    async with pool.acquire() as conn:
        rows = await conn.fetch(SQL, [f"co:{s}" for s in syms], now - timedelta(days=DAYS), now)
    return {"open": True, "days": DAYS, "rows": pick([dict(r) for r in rows])}
