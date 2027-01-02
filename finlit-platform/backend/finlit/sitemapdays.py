"""Task #664: each company page's sitemap day, worked out by a job and kept in Redis, so the website's sitemap never waits for it.

22 Dec 2026, 03:02 IST: the live sitemap answered 503 for a while. Part 2 had the website itself run COMPANY_DATES whenever the hourly copy was gone.
That query reads every results row's own page of feed_items: on a made-up copy of about the live size 16,400 database pages, where the plain list of
companies needs 1,700. On a quiet machine that is a tenth of a second; on the live server with the night's jobs running it can pass the website's 10 s.

Now:
  * the job `indexnow` (a job may take 120 s for a statement) works the days out and keeps them in Redis for 30 days, so a missed run loses nothing;
    the website reads them, and works them out itself only while none are kept (web.py, in the background when an older sitemap can be served);
  * web.py keeps the last good sitemap for 7 days, serves it at once when the hour's copy is over, and builds the new one behind it, one at a time;
  * a page type whose rows cannot be read takes them from that last copy (listed(), below), and the build is tried again after 10 minutes."""
from __future__ import annotations

import html
import json
import logging
import re
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from .exchange_shares import NO_STATEMENTS

log = logging.getLogger(__name__)

KEY = "seo:company-days:v1"
KEEP_S = 30 * 86400
WEB_TRY_S = 4.0

LISTED = ("SELECT c.symbol FROM companies c WHERE EXISTS (SELECT 1 FROM scores s WHERE s.symbol = c.symbol AND s.model = 'v1') "   # nosec B608 - constants only
          "AND NOT " + NO_STATEMENTS + " ORDER BY c.symbol")

# `changed`: the last time the company's own figures were seen to change (seo_facts.changed_at, never a new price); `results`: else the latest results
# day (FinLit's results calendar) on or before its figures were last built, the day those figures changed. Neither known: no date.
COMPANY_DATES = ("SELECT c.symbol, f.changed::date AS changed, max(i.item_date) AS results "   # nosec B608 - constants only
                 "FROM companies c "
                 "LEFT JOIN (SELECT symbol, max(changed_at) AS changed, max(built_at) AS built FROM seo_facts GROUP BY symbol) f ON f.symbol = c.symbol "
                 "LEFT JOIN feed_items i ON i.kind = 'result' AND i.symbol = c.symbol AND i.item_date <= COALESCE(f.built::date, current_date) "
                 "WHERE EXISTS (SELECT 1 FROM scores s WHERE s.symbol = c.symbol AND s.model = 'v1') AND NOT " + NO_STATEMENTS + " "
                 "GROUP BY c.symbol, f.changed ORDER BY c.symbol")


async def refresh(store: Any, timeout: Optional[float] = None) -> Dict[str, str]:
    """Work the days out and keep them: {symbol: "YYYY-MM-DD"}, only the companies whose day is known."""
    async with store.pool.acquire() as conn:
        rows = await conn.fetch(COMPANY_DATES, **({"timeout": timeout} if timeout else {}))
    days = {r["symbol"]: (r["changed"] or r["results"]).isoformat() for r in rows if r["changed"] or r["results"]}
    await store.redis.set(KEY, json.dumps(days), ex=KEEP_S)
    return days


async def companies(store: Any, timeout: float = WEB_TRY_S) -> Tuple[List[Tuple[str, Optional[date]]], bool]:
    """(every company the sitemap lists, with its day or None; whether the days were at hand). Only the plain list can raise."""
    async with store.pool.acquire() as conn:
        symbols = [r["symbol"] for r in await conn.fetch(LISTED)]
    try:
        kept = await store.redis.get(KEY)
        days = json.loads(kept) if kept else await refresh(store, timeout=timeout)
        return [(s, date.fromisoformat(days[s]) if s in days else None) for s in symbols], True
    except Exception:
        log.warning("sitemap: the companies' days are not at hand", exc_info=True)
        return [(s, None) for s in symbols], False


ROW = re.compile(r"<loc>(?:https?://[^/<]+)?/?([^<]*)</loc>(?:<lastmod>(\d{4}-\d\d-\d\d)</lastmod>)?")


def listed(xml: Optional[str]) -> Dict[str, Optional[date]]:
    """What a kept sitemap lists: each address without its leading slash, with its day or None."""
    return {html.unescape(p): date.fromisoformat(d) if d else None for p, d in ROW.findall(xml or "")}


def under(last: Dict[str, Optional[date]], prefix: str) -> List[Tuple[str, Optional[date]]]:
    """The kept rows right under one address, by the last part of their address: under(last, "etfs/") -> [("NIFTYBEES", day), ...]."""
    return [(p[len(prefix):], d) for p, d in last.items() if p.startswith(prefix) and p != prefix and "/" not in p[len(prefix):]]
