"""The weekly "week ahead" email, for members who switched it on in Account → Appearance.

One plain-text message: result dates for the stocks they follow, IPOs open or opening and how their stocks moved. Task #283 PR C (21 Nov 2026): the
"score changes" block read the retired FinLit IQ's history; FinLit Prism is FinLit's only company score, so the block is gone.
Sent at most once per ISO week per member.
"""

from __future__ import annotations

import json
import logging
from datetime import date, timedelta
from typing import List

from . import mailpolicy, member_mail
from .auth.mailer import Mailer

log = logging.getLogger("finlit.digest")


async def build(conn, user_id, symbols: List[str], today: date, site_url: str) -> str | None:
    horizon = today + timedelta(days=7)
    results = await conn.fetch("SELECT symbol, company, item_date, period FROM feed_items WHERE kind = 'result' AND item_date BETWEEN $1 AND $2 "
                               "AND (cardinality($3::text[]) = 0 OR symbol = ANY($3::text[])) ORDER BY item_date, symbol LIMIT 12", today, horizon, symbols)
    ipos = await conn.fetch("SELECT name, open_date, close_date, price_high, lot_size FROM ipos WHERE close_date >= $1 AND open_date <= $2 ORDER BY open_date LIMIT 6", today, horizon)
    moves = await conn.fetch("SELECT DISTINCT ON (symbol) symbol, name, change_pct, return_1m FROM scores WHERE symbol = ANY($1::text[]) AND change_pct IS NOT NULL "
                             "ORDER BY symbol, updated_at DESC", symbols) if symbols else []
    moves = sorted(moves, key=lambda r: abs(float(r["change_pct"])), reverse=True)[:5]
    if not (results or ipos or moves):
        return None
    out = ["Your week ahead on FinLit", ""]
    if results:
        out += ["RESULTS THIS WEEK"] + [f"  {r['item_date']:%a %d %b}  {r['symbol'] or r['company']}  {r['period'] or ''}".rstrip() for r in results] + [""]
    if ipos:
        out += ["IPO: OPEN OR OPENING"] + [f"  {r['name']}: {r['open_date']:%d %b} to {r['close_date']:%d %b}" + (f", up to ₹{float(r['price_high']):,.0f}, lot {r['lot_size']}" if r["price_high"] and r["lot_size"] else "") for r in ipos] + [""]
    if moves:
        out += ["YOUR BIGGEST MOVERS"] + [f"  {r['symbol']:<12} {float(r['change_pct']):+.1f}% today" for r in moves] + [""]
    out += [f"Open your dashboard: {site_url}/dashboard", "", "You get this because you switched on the weekly email. Turn it off in Account → Appearance. Information only, not investment advice.", "", "FinLit Ventures"]
    return "\n".join(out)


WHY = "You get this because you switched on the weekly email on FinLit."   # the footer line above the unsubscribe link (task #668)


async def send_digests(pool, mailer: Mailer, site_url: str, today: date | None = None) -> int:
    if not mailpolicy.ALERT_EMAILS:   # the weekly email is off (the owner, 19 Nov 2026; mailpolicy.py): the job runs and sends nothing
        log.info("weekly digest: off, nothing sent")
        return 0
    today = today or date.today()
    week = today - timedelta(days=today.weekday())
    sent = 0
    async with pool.acquire() as conn:
        users = await conn.fetch("SELECT u.id, u.email, s.watchlist, s.prefs FROM user_state s JOIN users u ON u.id = s.user_id "
                                 "WHERE u.status = 'active' AND u.email_verified_at IS NOT NULL AND (s.prefs ->> 'digest') = 'true'")
        for u in users:
            if await conn.fetchval("SELECT 1 FROM digest_log WHERE user_id = $1 AND week = $2", u["id"], week):
                continue
            wl = json.loads(u["watchlist"]) if isinstance(u["watchlist"], str) else (u["watchlist"] or {})
            symbols = sorted({s for lst in wl.get("lists", []) for s in lst.get("symbols", [])})
            body = await build(conn, u["id"], symbols, today, site_url)
            if not body:
                continue
            try:
                # task #668: the footer's unsubscribe link and the one-click headers; never to an address that unsubscribed
                if await member_mail.send(conn, mailer, u["email"], "Your week ahead on FinLit", body, WHY) != "sent":
                    continue
            except Exception:
                log.exception("digest mail failed")
                continue
            await conn.execute("INSERT INTO digest_log (user_id, week) VALUES ($1, $2) ON CONFLICT DO NOTHING", u["id"], week)
            sent += 1
    log.info("digests: %d sent", sent)
    return sent
