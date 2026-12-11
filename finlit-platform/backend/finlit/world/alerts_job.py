"""The world-alerts job (Global Desk Part 19, docs/WORLD.md D118-D119, task #648): every 10 minutes, alerts on new market-moving world stories that
reach a member's saved feeds, holdings and watchlists, and after the evening wrap the daily (and on Sunday the weekly) exposure digest.

It always runs and always records its run (world_alert_runs, and /api/jobs/status through the worker's record_run). While the Global Desk is closed
(world_desk off) or alerts are not released (world_alerts off) it does nothing else and records "held: world_desk off" or "held: world_alerts off";
the only write then is the run row itself and the housekeeping of its own old rows. Rules only: no outside request except the opt-in e-mails
through Amazon SES (mailer.py, the designed mail with its unsubscribe link).
"""
from __future__ import annotations

import logging
import math
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Dict, List, Mapping, Optional, Set

from .. import jsonx
from .. import mailer
from . import alerts as A
from . import desk
from . import flags
from . import stories_view

log = logging.getLogger("finlit.world.alerts")

RUNS_KEEP_DAYS = 90
ROWS_KEEP_DAYS = 400
DIGEST_CAP = 5000
MAIL_PER_RUN = 200
Sender = Callable[[str, Any], Awaitable[str]]


def clock() -> datetime:
    return datetime.now(timezone.utc)


async def _ses_send(to: str, msg: Any) -> str:
    import httpx
    async with httpx.AsyncClient(timeout=20) as http:
        return await mailer.ses_send_raw(http, to, msg.as_bytes())


# ------------------------------------------------------------------------------------------------ what members follow
_MEMBERS = """
SELECT u.id, u.email, u.name, u.role, u.email_verified_at,
       CASE WHEN u.plan_until IS NOT NULL AND u.plan_until < now() THEN 'basic' ELSE u.plan END AS plan,
       p.holdings, p.watchlists, p.email_alerts, p.quiet_start, p.quiet_end, p.daily_cap, p.digest_daily, p.digest_weekly, p.digest_email,
       us.watchlist, us.portfolio
FROM users u
LEFT JOIN world_alert_prefs p ON p.user_id = u.id
LEFT JOIN user_state us ON us.user_id = u.id
WHERE u.status = 'active'
  AND (EXISTS (SELECT 1 FROM world_saved_feeds f WHERE f.user_id = u.id) OR p.user_id IS NOT NULL OR u.role = 'admin'
       OR u.plan IN ('gold', 'platinum'))
"""


def _j(v: Any) -> Any:
    if isinstance(v, (bytes, str)):
        try:
            return jsonx.loads(v)
        except ValueError:
            return None
    return v


def holdings_of(portfolio: Any) -> List[str]:
    """The NSE symbols the member still holds (user_state.portfolio, open lots first in, first out: swot/data.py open_lots)."""
    from ..swot.data import open_lots
    rows = ((_j(portfolio) or {}).get("holdings") or []) if isinstance(_j(portfolio), dict) else []
    return sorted(s for s, lots in open_lots([r for r in rows if isinstance(r, dict)]).items() if s and lots)


_ONE = _MEMBERS.split("WHERE u.status")[0] + "WHERE u.status = 'active' AND u.id = $1"


async def load_members(conn, user_id: Any = None) -> List[A.Member]:
    """Every active member who follows something the job can link (a saved feed, chosen preferences, or a plan with alerts during the day), or
    one member by id (the digest preview)."""
    from ..alertengine import watchlist_symbols
    rows = [dict(r) for r in (await conn.fetch(_ONE, user_id) if user_id is not None else await conn.fetch(_MEMBERS))]
    if not rows:
        return []
    ids = [r["id"] for r in rows]
    feeds: Dict[Any, List[Dict[str, Any]]] = {}
    for f in await conn.fetch("SELECT id, user_id, name, params, alert FROM world_saved_feeds WHERE user_id = ANY($1::uuid[]) ORDER BY created_at, id", ids):
        feeds.setdefault(f["user_id"], []).append({"id": int(f["id"]), "name": f["name"], "params": dict(_j(f["params"]) or {}), "alert": bool(f["alert"])})
    out = []
    for r in rows:
        m = A.Member(id=r["id"], email=r["email"] or "", plan=r["plan"] or "free", admin=r["role"] == "admin", feeds=feeds.get(r["id"], []),
                     holdings=holdings_of(r["portfolio"]), watchlist=watchlist_symbols(_j(r["watchlist"])),
                     prefs=A.prefs_from_row(r if r.get("holdings") is not None else None))
        m.prefs["_name"] = r.get("name")
        m.prefs["_verified"] = r.get("email_verified_at") is not None
        out.append(m)
    return out


async def load_places(conn, symbols: Set[str]) -> Dict[str, A.Place]:
    """Each followed symbol's name, NSE place and accepted figures (Part 13's verified rows, the newest year of each figure)."""
    from . import exposure as X
    if not symbols:
        return {}
    syms = sorted(symbols)
    names = {r["symbol"]: r["name"] for r in await conn.fetch("SELECT symbol, name FROM companies WHERE symbol = ANY($1::text[])", syms)}
    cls = {r["symbol"]: {"sector": r["sector"] or "", "industry": r["industry"] or "", "basic_industry": r["basic_industry"] or ""}
           for r in await conn.fetch("SELECT symbol, sector, industry, basic_industry FROM company_classification WHERE symbol = ANY($1::text[])", syms)}
    facts: Dict[str, Dict[Any, Dict[str, Any]]] = {}
    try:
        for f in await conn.fetch("SELECT * FROM company_exposure WHERE symbol = ANY($1::text[]) AND status = 'verified' ORDER BY symbol, type, metric, fy DESC", syms):
            facts.setdefault(f["symbol"], {}).setdefault((f["type"], f["metric"]), dict(f))
    except Exception:   # nosec B110 - Part 13's table is an addition here: rule links work without it
        facts = {}
    out = {}
    for s in syms:
        if s not in names and s not in cls:
            continue
        pub = []
        for f in (facts.get(s) or {}).values():
            try:
                pub.append(X.public_fact(f))
            except Exception:   # nosec B112 - a figure of an unknown type is left out, never the company
                continue
        out[s] = A.place_of(s, names.get(s) or s, cls.get(s) or {}, pub)
    return out


async def load_funds(store, conn, members: List[A.Member], every_member: bool = False) -> None:
    """Each member's funds (the MF portfolio's codes) with their latest monthly portfolios (Part 18's roll-up)."""
    from .. import portfolios
    want = [m for m in members if m.parts["funds"] and (every_member or m.prefs.get("digestDaily") or m.prefs.get("digestWeekly"))]
    if not want:
        return
    codes: Dict[Any, List[int]] = {}
    for r in await conn.fetch("SELECT DISTINCT user_id, code FROM mf_holdings WHERE user_id = ANY($1::uuid[])", [m.id for m in want]):
        codes.setdefault(r["user_id"], []).append(int(r["code"]))
    every = sorted({c for cs in codes.values() for c in cs})
    if not every:
        return
    names = {int(r["code"]): r["name"] for r in await conn.fetch("SELECT code, name FROM mf_schemes WHERE code = ANY($1::int[])", every)}
    ports: Dict[int, Any] = {}
    for c in every:
        try:
            ports[c] = await portfolios.get_portfolio(store.pool, str(c))
        except Exception:
            ports[c] = None
    syms = sorted({h["stockSymbol"] for p in ports.values() for h in (p or {}).get("holdings") or () if h.get("stockSymbol")})
    basics = {r["symbol"]: r["basic_industry"] for r in await conn.fetch(
        "SELECT symbol, basic_industry FROM company_classification WHERE symbol = ANY($1::text[])", syms) if r["basic_industry"]} if syms else {}
    for m in want:
        m.funds = [A.fund_of(str(c), names.get(c, str(c)), ports.get(c), basics) for c in codes.get(m.id, [])]


# ------------------------------------------------------------------------------------------------ delivery
async def _notify(conn, user_id: Any, title: str, body: str, link: str) -> int:
    return int(await conn.fetchval("INSERT INTO notifications (user_id, kind, title, body, link, push) VALUES ($1, 'world', $2, $3, $4, false) RETURNING id",
                                   user_id, title[:200], body[:1000], link))


async def _contact(conn, m: A.Member) -> Optional[Dict[str, Any]]:
    """The member's row on the mail list (added as a FinLit member when missing, as mailer.sync_members does): its id for the unsubscribe link
    and its status (an unsubscribed address is never written to)."""
    if not m.email or "@" not in m.email:
        return None
    await conn.execute("INSERT INTO mail_contacts (email, name, source) VALUES (lower($1), $2, $3) ON CONFLICT (email) DO NOTHING",
                       m.email, m.prefs.get("_name"), mailer.MEMBERS)
    row = await conn.fetchrow("SELECT id, status FROM mail_contacts WHERE email = lower($1)", m.email)
    return dict(row) if row else None


async def mail(conn, settings: Any, m: A.Member, subject: str, body: str, why: str, button: str, href: str, send: Optional[Sender]) -> str:
    """One designed mail to one member; returns what happened ("sent", or why not). Never raises."""
    if send is None and not mailer.ses_config():
        return "not sent: e-mail is not set up on the server"
    if not m.prefs.get("_verified"):
        return "not sent: the address is not confirmed"
    problems = mailer.wording_problems(subject, body)
    if problems:
        return "withheld: " + ", ".join(problems)[:200]
    c = await _contact(conn, m)
    if not c:
        return "not sent: no address"
    if c["status"] != "active":
        return f"not sent: the address is {c['status']}"
    site = getattr(settings, "public_site_url", "https://finlitventures.com")
    msg = mailer.build_message(subject, body, why, m.email, None, mailer.unsub_url(settings, int(c["id"])), button, f"{site}{href}", "html")
    try:
        await (send or _ses_send)(m.email, msg)
        return "sent"
    except Exception as e:
        log.warning("world alert mail to a member failed: %s", type(e).__name__)
        return f"failed: {type(e).__name__}"[:200]


async def _sent_today(conn, user_id: Any, now: datetime) -> int:
    return int(await conn.fetchval("SELECT count(*) FROM world_member_alerts WHERE user_id = $1 AND status = 'sent' AND sent_at >= $2",
                                   user_id, A.day_start(now)))


async def _deliver(conn, m: A.Member, row_id: int, title: str, body: str, link: str, now: datetime) -> str:
    """Send one alert in the app now, or hold it: quiet hours (queued) or the daily cap (capped: it waits in the digest)."""
    p = m.prefs
    if A.in_quiet(now, int(p["quietStart"]), int(p["quietEnd"])):
        await conn.execute("UPDATE world_member_alerts SET status = 'queued', reason = 'quiet hours' WHERE id = $1", row_id)
        return "queued"
    if await _sent_today(conn, m.id, now) >= int(p["dailyCap"]):
        await conn.execute("UPDATE world_member_alerts SET status = 'capped', reason = 'daily cap reached' WHERE id = $1", row_id)
        return "capped"
    nid = await _notify(conn, m.id, title, body, link)
    await conn.execute("UPDATE world_member_alerts SET status = 'sent', sent_at = $2, notification_id = $3 WHERE id = $1",
                       row_id, now, nid)
    return "sent"


# ------------------------------------------------------------------------------------------------ the run
async def _record(conn, rid: int, status: str, reason: Optional[str], counts: Mapping[str, Any]) -> None:
    await conn.execute("UPDATE world_alert_runs SET finished_at = now(), status = $2, reason = $3, counts = $4::jsonb WHERE id = $1",
                       rid, status, reason, jsonx.dumps(dict(counts)).decode())


async def _housekeeping(conn, now: datetime) -> None:
    await conn.execute("DELETE FROM world_alert_runs WHERE started_at < $1", now - timedelta(days=RUNS_KEEP_DAYS))
    await conn.execute("DELETE FROM world_member_alerts WHERE id IN (SELECT id FROM world_member_alerts WHERE created_at < $1 LIMIT 5000)",
                       now - timedelta(days=ROWS_KEEP_DAYS))
    await conn.execute("DELETE FROM world_digests WHERE id IN (SELECT id FROM world_digests WHERE built_at < $1 LIMIT 5000)",
                       now - timedelta(days=ROWS_KEEP_DAYS))


def _scored(stories: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Each story with its Part 6 importance as it stood at its latest report (the desk scores at the moment it is read; the job reads a story
    after the fact, so its recency part is taken at the story's own last report, never at the job's clock)."""
    for s in stories:
        s["importance"] = desk.score(s, datetime.fromisoformat(s["lastSeen"]))
    return stories


async def run(store, settings: Any = None, now: Optional[datetime] = None, max_minutes: float = 3.0, send: Optional[Sender] = None,
              library: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    from .api import desk_on
    from . import channels as C
    if settings is None:
        from ..config import get_settings
        settings = get_settings()
    now = now or clock()
    t0 = time.monotonic()
    deadline = t0 + max_minutes * 60
    counts: Dict[str, Any] = {"members": 0, "new": 0, "sent": 0, "queued": 0, "capped": 0, "withheld": 0, "expired": 0, "released": 0,
                              "digests": 0, "mailed": 0}
    async with store.pool.acquire() as conn:
        rid = int(await conn.fetchval("INSERT INTO world_alert_runs (started_at, status) VALUES ($1, 'running') RETURNING id", now))
        try:
            await _housekeeping(conn, now)
        except Exception as e:      # housekeeping waits for the next run; it never fails one
            log.warning("world-alerts housekeeping: %s", type(e).__name__)
        if not await desk_on(store):
            await _record(conn, rid, "held", A.HELD_DESK, counts)
            return {"status": "held", "reason": A.HELD_DESK, **counts}
        if not await flags.alerts_released(store):
            await _record(conn, rid, "held", A.HELD_OFF, counts)
            return {"status": "held", "reason": A.HELD_OFF, **counts}
    try:
        result = await _work(store, settings, now, deadline, send, library, counts, C)
    except Exception as e:
        async with store.pool.acquire() as conn:
            await _record(conn, rid, "failed", f"{type(e).__name__}: {e}"[:300], counts)
        raise
    async with store.pool.acquire() as conn:
        await _record(conn, rid, result["status"], result.get("reason"), counts)
    return {**result, **counts}


async def _work(store, settings: Any, now: datetime, deadline: float, send: Optional[Sender], library: Optional[Mapping[str, Any]],
                counts: Dict[str, Any], C: Any) -> Dict[str, Any]:
    library = library if library is not None else await C.library(store.pool, now)
    routes_of = A.library_routes(library)
    partial = None
    async with store.pool.acquire() as conn:
        wrap = bool(await conn.fetchval("SELECT 1 FROM world_briefs WHERE day = $1 AND edition = 'evening'", A.day_key(now)))
        due = A.periods_due(now) if A.digest_due(now, wrap) else []
        members = await load_members(conn)
        counts["members"] = len(members)
        if not members:
            return {"status": "ok", "reason": "no member follows anything yet"}
        if due:
            await load_funds(store, conn, members)
        syms = {s for m in members for s in (m.holdings + m.watchlist)}
        places = await load_places(conn, syms)
        for m in members:
            m.places = {s: places[s] for s in m.holdings + m.watchlist if s in places}
        ctx = await desk.load_context(conn)
        fresh = _scored(await stories_view.collect(conn, now, ctx=ctx, hours=A.NEW_H))
        new = [s for s in fresh if A.is_new(s, now) and A.story_is_market_moving(s)]
        counts["new"] = len(new)

        # 1. alerts held in quiet hours, now that they are over (or expired, when the story is older than QUEUE_H)
        for m in members:
            if A.in_quiet(now, int(m.prefs["quietStart"]), int(m.prefs["quietEnd"])):
                continue
            for q in await conn.fetch("SELECT id, title, body, link, created_at FROM world_member_alerts WHERE user_id = $1 AND status = 'queued' "
                                      "ORDER BY created_at, id", m.id):
                if q["created_at"] < now - timedelta(hours=A.QUEUE_H):
                    await conn.execute("UPDATE world_member_alerts SET status = 'expired', reason = 'held in quiet hours too long' WHERE id = $1", q["id"])
                    counts["expired"] += 1
                    continue
                st = await _deliver(conn, m, int(q["id"]), q["title"], q["body"], q["link"], now)
                counts["released" if st == "sent" else st] += 1

        # 2. new stories
        mailed: Dict[Any, List[Dict[str, Any]]] = {}
        for m in members:
            if time.monotonic() > deadline:
                partial = "stopped at the run's deadline; the rest next run"
                break
            if not new:
                break
            seen = {int(r["story_id"]) for r in await conn.fetch(
                "SELECT story_id FROM world_member_alerts WHERE user_id = $1 AND story_id = ANY($2::bigint[])", m.id, [int(s["id"]) for s in new])}
            for s in sorted(new, key=lambda x: (x["firstSeen"], int(x["id"]))):
                if int(s["id"]) in seen:
                    continue
                rs = A.reaches(s, m, routes_of, library, for_alert=True)
                if not rs:
                    continue
                w = A.words_for(s, rs)
                link = f"/world/story/{int(s['id'])}"
                status = "withheld" if w["status"] == "withheld" else "queued"
                rid = await conn.fetchval(
                    "INSERT INTO world_member_alerts (user_id, story_id, story_version, reached, title, body, link, status, reason, created_at) "
                    "VALUES ($1, $2, $3, $4::jsonb, $5, $6, $7, $8, $9, $10) ON CONFLICT (user_id, story_id) DO NOTHING RETURNING id",
                    m.id, int(s["id"]), int(s.get("version") or 0), jsonx.dumps(rs).decode(), w["title"][:300], w["body"][:2000], link, status,
                    w["reason"], now)
                if rid is None:
                    continue
                if status == "withheld":
                    log.warning("world alert withheld (story %s): %s", s["id"], w["reason"])
                    counts["withheld"] += 1
                    continue
                st = await _deliver(conn, m, int(rid), w["title"], w["body"], link, now)
                counts[st] += 1
                if st == "sent" and m.prefs.get("emailAlerts"):
                    mailed.setdefault(m.id, []).append({"id": int(rid), "title": w["title"], "body": w["body"], "link": link})

        # 3. the opt-in alert e-mail: one a member a run, never in quiet hours (an alert is only sent outside them)
        site = getattr(settings, "public_site_url", "https://finlitventures.com")
        by_id = {m.id: m for m in members}
        for uid, rows in list(mailed.items())[:MAIL_PER_RUN]:
            subject, body = A.alerts_mail_text(rows, site)
            st = await mail(conn, settings, by_id[uid], subject, body, A.WHY_ALERTS, "Open your alerts", "/world/alerts", send)
            await conn.execute("UPDATE world_member_alerts SET email_status = $2, emailed_at = CASE WHEN $2 = 'sent' THEN now() END WHERE id = ANY($1::bigint[])",
                               [r["id"] for r in rows], st)
            counts["mailed"] += st == "sent"

        # 4. digests
        for period, start, end in due:
            want = [m for m in members if m.prefs.get("digestDaily" if period == "daily" else "digestWeekly")]
            if not want:
                continue
            have = {r["user_id"] for r in await conn.fetch("SELECT user_id FROM world_digests WHERE period = $1 AND period_start = $2", period, start)}
            want = [m for m in want if m.id not in have]
            if not want:
                continue
            hours = int(math.ceil((now - start).total_seconds() / 3600)) + 1
            stories = _scored(await stories_view.collect(conn, now, ctx=ctx, hours=hours, cap=DIGEST_CAP))
            for m in want:
                if time.monotonic() > deadline:
                    partial = "stopped at the run's deadline; the rest next run"
                    break
                d = A.assemble_digest(m, stories, period, start, end, library, routes_of, now)
                did = await conn.fetchval(
                    "INSERT INTO world_digests (user_id, period, period_start, period_end, body, stories, built_at) VALUES ($1, $2, $3, $4, $5::jsonb, $6, $7) "
                    "ON CONFLICT (user_id, period, period_start) DO NOTHING RETURNING id", m.id, period, start, end, jsonx.dumps(d).decode(), d["stories"], now)
                if did is None:
                    continue
                counts["digests"] += 1
                if d["stories"]:
                    n = d["stories"]
                    await _notify(conn, m.id, d["label"], f"{n} world {'story' if n == 1 else 'stories'} reached what you follow, {d['periodText']}.",
                                  f"/world/digest?id={int(did)}")
                    await conn.execute("UPDATE world_digests SET notified = true WHERE id = $1", did)
                    if m.prefs.get("digestEmail"):
                        subject, body = A.digest_text(d, site)
                        st = await mail(conn, settings, m, subject, body, A.WHY_DIGEST, "Open the digest", f"/world/digest?id={int(did)}", send)
                        await conn.execute("UPDATE world_digests SET email_status = $2, emailed_at = CASE WHEN $2 = 'sent' THEN now() END WHERE id = $1", did, st)
                        counts["mailed"] += st == "sent"
    return {"status": "partial" if partial else "ok", "reason": partial}
