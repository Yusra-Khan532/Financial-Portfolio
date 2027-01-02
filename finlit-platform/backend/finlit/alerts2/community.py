"""The posts for FinLit's WhatsApp Community (task #958, step 7). Meta has no official way for software to post there, so FinLit prepares the text and a
person posts it: Copy, then Posted, on /admin/community. Nothing here sends anything.

  IPO dates       opens today, last day to apply     ready at 9:00
  IPO allotment   due today                          ready at 9:00, to be posted when the registrar shows it: FinLit has the planned day, not the minute
  IPO listing     lists today                        ready at 9:00
  Market close    indices, FII and DII, sectors      when the FII and DII figures are in, by 18:30 without them
  News insight    a News Journal post is published   at the next run, within 10 minutes

A text is worked out again until it is posted, so a figure that changes or comes in later is in it. A figure that is missing is said to be missing.
"""
from __future__ import annotations

import json
import logging
from datetime import date, datetime, time, timedelta
from typing import Any, Dict, List, NamedTuple, Optional

from . import options
from .text import IST, company, crore, day, number, pct, updown

log = logging.getLogger("finlit.alerts2.community")
SITE = "https://finlitventures.com"
END = "Information only, not investment advice."
CLOSE_FROM, CLOSE_WITHOUT, CLOSE_BY, CLOSE_SAVED = time(16, 0), time(18, 20), time(18, 30), time(15, 45)     # the run is every 10 minutes
KEEP_WAITING = timedelta(days=2)             # a text that old is of no use any more: "Missed"
# one index for each sector, so that one sector is not named twice
SECTORS = {"NIFBAN": "Bank", "NIFIT": "IT", "NIFAUT": "Auto", "NIFFMC": "FMCG", "NIFPHA": "Pharma", "NIFMET": "Metal", "NIFREA": "Realty", "NIFENE": "Energy", "NIFMED": "Media", "NIFPSUBAN": "PSU Bank",
           "NIFFINSER": "Financial Services", "NIFHEAIND": "Healthcare", "NIFCONDUR": "Consumer Durables", "NIFOILGAS": "Oil and Gas"}


class Post(NamedTuple):
    kind: str
    key: str
    title: str
    lines: List[str]
    ready: datetime
    due: datetime
    note: Optional[str] = None               # for the team member, not part of the text

    @property
    def body(self) -> str:
        return "\n".join([*self.lines, "", END])


def _at(d: date, t: time) -> datetime:
    return datetime.combine(d, t, IST)


def _ipo(r: Any) -> str:
    return company(r["name"]) + (" (SME)" if r["kind"] == "sme" else "")


def _band(r: Any) -> str:
    lo, hi = r["price_low"], r["price_high"]
    if not hi:
        return ""
    return f"price band ₹{number(lo)} to ₹{number(hi)}" if lo and lo != hi else f"price ₹{number(hi)}"


def ipo_posts(rows: List[Any], today: date, late: timedelta) -> List[Post]:
    def details(r: Any) -> Dict[str, Any]:
        d = r["details"]
        return (json.loads(d) if isinstance(d, str) else d) or {}
    nine, out = _at(today, time(9)), []
    opens = [r for r in rows if r["open_date"] == today]
    last = [r for r in rows if r["close_date"] == today]
    lines: List[str] = []
    if opens:
        lines += ["*IPO opens today*"] + [", ".join(x for x in (_ipo(r), _band(r), f"lot of {number(r['lot_size'], 0)} shares" if r["lot_size"] else "", f"open until {day(r['close_date'])}") if x) for r in opens]
    if last:
        lines += ([""] if lines else []) + ["*Last day to apply*"] + [", ".join(x for x in (_ipo(r), _band(r)) if x) for r in last]
    if lines:
        out.append(Post("ipo", f"ipo:dates:{today}", "IPO opens, last day to apply", [*lines, "", f"Dates and documents: {SITE}/ipo"], nine, nine + late))
    allot = [r for r in rows if str(details(r).get("allotmentDate") or "")[:10] == today.isoformat()]
    if allot:
        out.append(Post("ipo", f"ipo:allotment:{today}", "IPO allotment", ["*IPO allotment is out*"] + [_ipo(r) + (f". Status at the registrar, {company(details(r)['registrar'])}" if details(r).get("registrar") else "") for r in allot]
                        + ["", f"Dates and documents: {SITE}/ipo"], nine, _at(today, time(21)), "Planned for today. Post it only when the registrar's site shows the allotment, and take out a company that is not out yet."))
    lists = [r for r in rows if r["listing_date"] == today]
    if lists:
        out.append(Post("ipo", f"ipo:listing:{today}", "IPO listing day", ["*Lists today*"] + [", ".join(x for x in (_ipo(r), ("on " + " and ".join(details(r)["exchange"])) if isinstance(details(r).get("exchange"), list) and details(r)["exchange"] else "",
                        f"issue price ₹{number(details(r).get('issuePrice') or r['price_high'])}" if details(r).get("issuePrice") or r["price_high"] else "") if x) for r in lists] + ["", f"All IPOs: {SITE}/ipo"], nine, nine + late))
    return out


async def _ipos(conn: Any, today: date, late: timedelta) -> List[Post]:
    rows = await conn.fetch("SELECT * FROM ipos WHERE open_date BETWEEN $1::date - 60 AND $1::date AND (open_date = $1 OR close_date = $1 OR listing_date = $1 OR details->>'allotmentDate' LIKE $2) ORDER BY kind, name",
                            today, today.isoformat() + "%")
    return ipo_posts(rows, today, late)


async def closes(redis: Any, now: datetime) -> Dict[str, Dict[str, Any]]:
    """Today's closing level and move of each index, from the copies the site keeps; {} until they were read again after the close."""
    from ..indices import DHAN_KEY, overlay, read_saved, session_open
    t = now.astimezone(IST)
    saved = read_saved(await redis.get("idx:feed"))
    if not saved or session_open(t):
        return {}
    dh = (read_saved(await redis.get(DHAN_KEY)) or {}).get("v")
    fresh = datetime.fromtimestamp(saved["t"], IST) >= _at(t.date(), CLOSE_SAVED)
    items = overlay({"key": [], **saved["v"]}, dh, t)["items"]
    return {x["code"]: x for x in items if str(x.get("date") or "")[:10] == t.date().isoformat() and x.get("close") is not None and x.get("changePct") is not None and (fresh or x["source"] == "dhan")}


def _flow(v: float) -> str:
    return f"{'bought' if v >= 0 else 'sold'} a net {crore(abs(v))}"


def close_post(idx: Dict[str, Dict[str, Any]], flows: Any, now: datetime, late: timedelta) -> Optional[Post]:
    today = now.astimezone(IST).date()
    if "NIF50" not in idx or "SNSXSENSEX" not in idx:
        return None
    has = flows is not None and flows["fii_net"] is not None and flows["dii_net"] is not None
    if not has and now < _at(today, CLOSE_WITHOUT):
        return None
    moves = sorted(((float(idx[c]["changePct"]), n) for c, n in SECTORS.items() if c in idx), reverse=True)
    up, down = [m for m in moves if round(m[0], 1) > 0][:3], [m for m in reversed(moves) if round(m[0], 1) < 0][:3]
    lines = [f"*Market close, {day(today)}*"] + [f"{n}: {number(idx[c]['close'])}, {updown(idx[c]['changePct'])}" for c, n in (("NIF50", "NIFTY 50"), ("SNSXSENSEX", "SENSEX"))]
    lines += [f"FIIs {_flow(flows['fii_net'])}. DIIs {_flow(flows['dii_net'])} (shares, the exchange's first figures)."] if has else ["FII and DII figures are not out yet."]
    lines += [f"Sectors up: {', '.join(f'{n} {pct(v)}' for v, n in up)}"] if up else []
    lines += [f"Sectors down: {', '.join(f'{n} {pct(v)}' for v, n in down)}"] if down else []
    by = _at(today, CLOSE_BY)
    return Post("close", f"close:{today}", "Market close note", [*lines, "", f"More: {SITE}/markets"], min(now, by) if has else by, by + late, None if has else "The FII and DII figures are added here when they are in.")


async def _close(conn: Any, redis: Any, now: datetime, late: timedelta) -> List[Post]:
    t = now.astimezone(IST)
    if t.time() < CLOSE_FROM:
        return []
    flows = await conn.fetchrow("SELECT fii_net, dii_net FROM flows_daily WHERE d = $1 AND fii_source IN ('nse', 'manual') AND dii_source IN ('nse', 'manual')", t.date())
    p = close_post(await closes(redis, now), flows, now, late)
    return [p] if p else []


async def _insights(conn: Any, now: datetime, late: timedelta) -> List[Post]:
    rows = await conn.fetch("SELECT slug, title, summary, published_at FROM news_journal_posts WHERE status = 'published' AND published_at > $1 ORDER BY published_at", now - timedelta(days=1))
    return [Post("insight", f"insight:{r['slug']}", "News insight", [f"*{' '.join(r['title'].split())}*", *([" ".join(r["summary"].split())] if r["summary"].strip() else []), "", f"Read: {SITE}/news/journal/{r['slug']}"],
                 r["published_at"], r["published_at"] + late) for r in rows]


async def prepare(conn: Any, redis: Any, now: datetime) -> int:
    """Puts the day's texts on the page. Returns how many are new."""
    opts, t = await options.read(conn), now.astimezone(IST)
    late, posts, failed = timedelta(minutes=opts["community_late_min"]), [], None
    for make in (lambda: _ipos(conn, t.date(), late), lambda: _close(conn, redis, now, late), lambda: _insights(conn, now, late)):
        try:
            posts += await make()
        except Exception as e:                # one kind without its figures leaves the others
            log.exception("a Community text could not be prepared")
            failed = e
    new = 0
    for p in posts:
        new += bool(await conn.fetchval("INSERT INTO community_posts (kind, dedupe_key, title, body, note, ready_at, due_at, created_at) VALUES ($1, $2, $3, $4, $5, $6, $7, $8) "
                                        "ON CONFLICT (dedupe_key) DO UPDATE SET body = EXCLUDED.body, note = EXCLUDED.note WHERE community_posts.posted_at IS NULL RETURNING xmax = 0",
                                        p.kind, p.key, p.title, p.body, p.note, p.ready, p.due, now))
    if failed:
        raise failed
    return new


# ------------------------------------------------------------------------------------------------------------------ the page

SHOW_SQL = {"waiting": "posted_at IS NULL AND ready_at > $1", "posted": "posted_at IS NOT NULL", "missed": "posted_at IS NULL AND ready_at <= $1"}


def as_json(r: Any, now: datetime) -> Dict[str, Any]:
    return {"id": r["id"], "kind": r["kind"], "title": r["title"], "body": r["body"], "note": r["note"], "ready_at": r["ready_at"].isoformat(), "due_at": r["due_at"].isoformat(),
            "posted_at": r["posted_at"].isoformat() if r["posted_at"] else None, "posted_by": r["posted_by"],
            "state": "posted" if r["posted_at"] else "missed" if r["ready_at"] <= now - KEEP_WAITING else "late" if r["due_at"] < now else "waiting"}


async def listing(conn: Any, show: str, now: datetime, before: Optional[int] = None, limit: int = 40) -> Dict[str, Any]:
    args: List[Any] = [now - KEEP_WAITING, before, limit + 1] if "$1" in SHOW_SQL[show] else [before, limit + 1]
    k = len(args) - 1
    rows = await conn.fetch(f"SELECT * FROM community_posts WHERE {SHOW_SQL[show]} AND (${k}::bigint IS NULL OR id < ${k}) ORDER BY id DESC LIMIT ${k + 1}", *args)   # nosec B608 - constants
    c = await conn.fetchrow("SELECT count(*) FILTER (WHERE posted_at IS NULL AND ready_at > $1) AS waiting, count(*) FILTER (WHERE posted_at IS NULL AND ready_at > $1 AND due_at < $2) AS late, "
                            "count(*) FILTER (WHERE posted_at IS NOT NULL) AS posted, count(*) FILTER (WHERE posted_at IS NULL AND ready_at <= $1) AS missed FROM community_posts", now - KEEP_WAITING, now)
    return {"posts": [as_json(r, now) for r in rows[:limit]], "next": rows[limit - 1]["id"] if len(rows) > limit else None, "counts": dict(c)}


async def mark(conn: Any, pid: int, posted: bool, by: Optional[str], now: datetime) -> Dict[str, Any]:
    r = await conn.fetchrow("UPDATE community_posts SET posted_at = CASE WHEN $2 THEN coalesce(posted_at, $4) END, posted_by = CASE WHEN $2 THEN coalesce(posted_by, $3) END WHERE id = $1 RETURNING *", pid, posted, by, now)
    if r is None:
        raise LookupError(pid)
    return as_json(r, now)
