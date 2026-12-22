"""Sector Pulse "Alert me" (task #333, developer file 30, addition 5): a member picks, for one sector or industry, any of three alerts, sent after the weekly close.

    state   "when its state changes (Sector Pulse)": its state at this week's close differs from its state at last week's close
    box     "when it moves to another box (Sector Rotation)": its confirmed box changed at this week's close (the same rule as rotation_alerts "corner")
    top5    "when it enters or leaves the top 5 by rank": it is in the top 5 this week and was not last week, or the other way round

Task #753 (the Sector Pulse and Sector Rotation packs of 17 Dec 2026) adds the other choices of the pages' alert windows:
    flag    "when a stock in <sector> makes a new 1-year high": a standout stock of the group (a 52-week closing high while the group is still well below
            its own high: the board's leader flags, the pages' Standout stocks) made that high in the week to this close; one alert per stock and week
    bounce  "when any sector starts bouncing back" (slug "any"): a group's state at this close is Bouncing back or Bouncing back after a deep fall and
            a week earlier it was neither
    top3    "when a sector enters the top 3" (slug "any"): a group is in the top 3 by rank at this close and was not at the one before
    week    "a weekly summary after the close" (slug "all"): one message per week with the count of groups in each state and the ones that changed

The choices are kept in the member's preferences as `sectorAlerts`, one entry per alert: "<kind>:<view>:<slug>" (view: sectors or industries, the page's Show
switch), so a sector of the Sectors view and an industry of the Industries view are told apart. Each group with at least one alert counts as one of the member's
alerts (alertapi: ALERT_LIMITS). Task #448 (developer file 42, 02 §1.2): the slug "mine" is one alert for all the member's sectors (or industries): at each run
it is the groups of the shares the member holds then (their portfolio, owned shares), so the sectors of shares added later are covered too; it counts as one
alert. Everything is read from the live release's nightly files; nothing here writes them. Dedupe is auto_alert_sent's primary key
(user, "@<view>:<slug>", kind, the week's closing date). Messages describe what happened; never advice."""
from __future__ import annotations

import json
import logging
import re
from datetime import date, timedelta
from typing import Any, Dict, Iterable, List, Optional, Tuple

from . import sector_data as sd
from .rotation_alerts import events_for

log = logging.getLogger("finlit.sector_alerts")
ENTRY = re.compile(r"^(state|box|top5|flag|bounce|top3|week):(sectors|industries):([a-z0-9][a-z0-9-]{0,79})$")
KINDS = {"state": "sector_state", "box": "sector_box", "top5": "sector_top5", "flag": "sector_flag", "bounce": "sector_bounce", "top3": "sector_top3",
         "week": "sector_week"}
PER_RUN = 20
TOP = 5
FOOTER = "This describes what the group's stocks and returns did; it is information, not investment advice."
TOP3 = 3
BOUNCING = ("thrust_c", "thrust_cap")
RISING = ("thrust_c", "thrust_cap", "confirmed")
ANY, ALL = "any", "all"
WORD = {"thrust_cap": "Bouncing back after a deep fall", "thrust_c": "Bouncing back", "confirmed": "Rising together", "fading": "Losing steam", "washout": "Below trend", "neutral": "No clear signal"}


def parse(entries: Any) -> List[Tuple[str, str, str]]:
    """The valid (kind, view, slug) entries of a member's sectorAlerts preference."""
    out = []
    for e in entries if isinstance(entries, list) else []:
        m = ENTRY.match(e) if isinstance(e, str) else None
        if m:
            out.append((m.group(1), m.group(2), m.group(3)))
    return out


def groups_alerted(prefs: Any) -> int:
    """How many groups carry at least one alert: each counts as one of the member's alerts."""
    if isinstance(prefs, str):
        try:
            prefs = json.loads(prefs)
        except ValueError:
            prefs = {}
    p = prefs if isinstance(prefs, dict) else {}
    return len({(v, s) for _k, v, s in parse(p.get("sectorAlerts"))})


def week_before(dates: List[str], codes: List[Any]) -> Tuple[Optional[str], Optional[Any], Optional[Any]]:
    """(this week's closing date, the state then, the state at the last close at least 7 days earlier) from a group's daily history."""
    if not dates or not codes or len(dates) != len(codes):
        return None, None, None
    last = date.fromisoformat(dates[-1][:10])
    cut = (last - timedelta(days=7)).isoformat()
    prev = next((codes[i] for i in range(len(dates) - 1, -1, -1) if dates[i][:10] <= cut), None)
    return dates[-1][:10], codes[-1], prev


def top5_event(row: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    h = [x for x in row.get("rank_history") or [] if isinstance(x, dict)]
    if len(h) < 2 or h[-1].get("rank") is None or h[-2].get("rank") is None:
        return None
    now, before = h[-1]["rank"], h[-2]["rank"]
    if (now <= TOP) == (before <= TOP):
        return None
    return {"kind": "top5", "period": str(h[-1].get("date")), "in": now <= TOP, "rank": now, "ranked": row.get("ranked")}


def top3_event(row: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The group entered the top 3 by rank at this close (leaving it is not asked for)."""
    h = [x for x in row.get("rank_history") or [] if isinstance(x, dict)]
    if len(h) < 2 or h[-1].get("rank") is None or h[-2].get("rank") is None:
        return None
    now, before = h[-1]["rank"], h[-2]["rank"]
    if now <= TOP3 < before:
        return {"kind": "top3", "period": str(h[-1].get("date")), "rank": now, "ranked": row.get("ranked")}
    return None


def flag_events(board: Any, slug: str, day: Optional[str]) -> List[Dict[str, Any]]:
    """The group's standout stocks whose latest 52-week closing high fell in the week to this close (5 sessions), one per stock."""
    out: List[Dict[str, Any]] = []
    if not day or not isinstance(board, dict):
        return out
    for f in board.get("leader_flags") or []:
        if not isinstance(f, dict) or f.get("group_slug") != slug or not f.get("symbol"):
            continue
        ago = f.get("sessions_ago")
        if isinstance(ago, int) and 0 <= ago <= 4:
            out.append({"kind": "flag", "period": f"{day}:{f['symbol']}", "stock": f.get("name") or f["symbol"], "symbol": f["symbol"], "ago": ago})
    return out


def events(rel, view: str, slug: str) -> List[Dict[str, Any]]:
    """This week's events for one group of one view (empty until the week has closed)."""
    base = rel / sd.LEVELS_DIR if view == "sectors" else rel
    out: List[Dict[str, Any]] = []
    rmap = sd.read_json(base / "rotation" / "_map.json")
    closed = isinstance(rmap, dict) and rmap.get("week_closed")
    if not closed:
        return out
    row = next((r for r in rmap.get("rows", []) if isinstance(r, dict) and r.get("slug") == slug), None)
    if row:
        out += [{**e, "kind": "box"} for e in events_for(row, True) if e["kind"] == "corner"]
        for t in (top5_event(row), top3_event(row)):
            if t:
                out.append(t)
    board = sd.read_json(base / "sectors" / "_board.json")
    if isinstance(board, dict) and slug in sd.board_slugs(board) and sd.SLUG.match(slug):
        page = sd.read_json(base / "sectors" / f"{slug}.json")
        hist = (page or {}).get("history") if isinstance(page, dict) else None
        if isinstance(hist, dict):
            day, now, prev = week_before(list(hist.get("dates") or []), list(hist.get("state_code") or []))
            if day and now and prev and now != prev:
                out.append({"kind": "state", "period": day, "from": WORD.get(prev, str(prev)), "to": WORD.get(now, str(now))})
                if now in BOUNCING and prev not in BOUNCING:
                    out.append({"kind": "bounce", "period": day, "from": WORD.get(prev, str(prev)), "to": WORD.get(now, str(now))})
            out += flag_events(board, slug, day)
    return out


def week_summary(rel, view: str) -> Optional[Dict[str, Any]]:
    """The weekly summary (slug "all"): how many groups of the view are in each state at this close and which changed state; None until the week has closed."""
    base = rel / sd.LEVELS_DIR if view == "sectors" else rel
    rmap = sd.read_json(base / "rotation" / "_map.json")
    board = sd.read_json(base / "sectors" / "_board.json")
    if not (isinstance(rmap, dict) and rmap.get("week_closed")) or not isinstance(board, dict):
        return None
    count: Dict[str, int] = {}
    changed: List[str] = []
    day = None
    for r in board.get("rows") or []:
        if not isinstance(r, dict) or not r.get("slug") or not r.get("state_code"):
            continue
        count[r["state_code"]] = count.get(r["state_code"], 0) + 1
        page = sd.read_json(base / "sectors" / f"{r['slug']}.json") if sd.SLUG.match(str(r["slug"])) else None
        hist = (page or {}).get("history") if isinstance(page, dict) else None
        if isinstance(hist, dict):
            d, now, prev = week_before(list(hist.get("dates") or []), list(hist.get("state_code") or []))
            day = day or d
            if d and now and prev and now != prev:
                changed.append(f"{r.get('name') or r['slug']} ({WORD.get(prev, prev)} to {WORD.get(now, now)})")
    if not count or not day:
        return None
    return {"kind": "week", "period": day, "count": count, "total": sum(count.values()), "changed": changed}


def name_of(rel, view: str, slug: str) -> str:
    base = rel / sd.LEVELS_DIR if view == "sectors" else rel
    board = sd.read_json(base / "sectors" / "_board.json")
    row = next((r for r in (board or {}).get("rows", []) if isinstance(r, dict) and r.get("slug") == slug), None) if isinstance(board, dict) else None
    return (row or {}).get("name") or slug


def message(name: str, view: str, ev: Dict[str, Any]) -> Tuple[str, str]:
    unit = "sector" if view == "sectors" else "industry"
    if ev["kind"] == "state":
        return (f"{name} is now {ev['to']} on Sector Pulse",
                f"At this week's close {name} reads {ev['to']}; a week earlier it read {ev['from']}. {FOOTER}")
    if ev["kind"] == "box":
        return (f"{name} moved from {ev['from']} to {ev['to']} on Sector Rotation",
                f"{name} was {ev['from']} and has been {ev['to']} since this week's close, after two weekly closes there. {FOOTER}")
    if ev["kind"] == "bounce":
        return (f"{name} started bouncing back on Sector Pulse",
                f"At this week's close {name} reads {ev['to']}; a week earlier it read {ev['from']}. {FOOTER}")
    if ev["kind"] == "flag":
        when = "at this week's close" if ev["ago"] == 0 else ("one session before this week's close" if ev["ago"] == 1 else f"{ev['ago']} sessions before this week's close")
        return (f"{ev['stock']} made a new 1-year high, in {name}",
                f"{ev['stock']} closed at a new 1-year high {when}, while {name} is still well below its own high (a standout stock on Sector Pulse). "
                f"A price high says nothing about the business. {FOOTER}")
    if ev["kind"] == "week":
        c, n = ev["count"], ev["total"]
        units = f"{unit}s" if n != 1 else unit
        parts = [f"{c.get(k, 0)} {w.lower()}" for k, w in (("thrust_cap", WORD["thrust_cap"]), ("thrust_c", WORD["thrust_c"]), ("confirmed", WORD["confirmed"]),
                                                            ("fading", WORD["fading"]), ("washout", WORD["washout"]), ("neutral", WORD["neutral"])) if c.get(k)]
        rising = sum(c.get(k, 0) for k in RISING)
        ch = "; ".join(ev["changed"]) if ev["changed"] else f"no {unit} changed state"
        return (f"Sector Pulse, the week to {ev['period']}: {rising} of {n} {units} rising",
                f"At this week's close: {', '.join(parts)}. Changed this week: {ch}. {FOOTER}")
    where = f"rank {ev['rank']} of {ev['ranked']}" if ev.get("ranked") else f"rank {ev['rank']}"
    if ev["kind"] == "top3":
        return (f"{name} entered the top {TOP3} {unit}s by rank", f"At this week's close {name} is {where} on Sector Rotation. {FOOTER}")
    return ((f"{name} entered the top {TOP} {unit}s by rank" if ev["in"] else f"{name} left the top {TOP} {unit}s by rank"),
            f"At this week's close {name} is {where} on Sector Rotation. {FOOTER}")


MINE = "mine"


def held_symbols(portfolio: Any) -> List[str]:
    """The member's shares, each once: the portfolio's holdings that are owned (owned is not false) and not a sale."""
    if isinstance(portfolio, str):
        try:
            portfolio = json.loads(portfolio)
        except ValueError:
            portfolio = {}
    hs = portfolio.get("holdings") if isinstance(portfolio, dict) else None
    out: List[str] = []
    for h in hs if isinstance(hs, list) else []:
        sym = str(h.get("symbol") or "").strip().upper() if isinstance(h, dict) else ""
        if sym and h.get("owned") is not False and h.get("side") != "sell" and sym not in out:
            out.append(sym)
    return out


def groups_of(rel, view: str, symbols: Iterable[str]) -> List[str]:
    """The Sector Pulse groups (slugs) of these shares in one view, as /api/sectors/membership answers it; shares with no group are left out."""
    from .sector_api import _group_maps, _nse_classes   # imported here: sector_api is the web layer
    base = rel / sd.LEVELS_DIR if view == "sectors" else rel
    board = sd.read_json(base / "sectors" / "_board.json")
    if not isinstance(board, dict):
        return []
    by_ind, by_sec = _group_maps(board)
    cls, out = _nse_classes(), []
    for sym in symbols:
        if sym not in cls:
            continue
        ind, sec = cls[sym]
        hit = (by_sec.get(sec) if sec else None) if view == "sectors" else (by_ind.get(ind) or (by_sec.get(sec) if sec else None))
        if hit and hit["slug"] not in out:
            out.append(hit["slug"])
    return out


def wanted(entries: Iterable[Tuple[str, str, str]], mine: Optional[Dict[str, List[str]]] = None,
           every: Optional[Dict[str, List[str]]] = None) -> Dict[Tuple[str, str], set]:
    """(view, slug) -> the kinds asked. A "mine" entry adds its kinds to each of the member's groups in that view (`mine`: view -> slugs); an "any" entry to
    every group of the view (`every`: view -> slugs). The weekly summary stays one entry, (view, "all")."""
    out: Dict[Tuple[str, str], set] = {}
    for k, v, s in entries:
        slugs = (mine or {}).get(v, []) if s == MINE else (every or {}).get(v, []) if s == ANY else [s]
        for slug in slugs:
            out.setdefault((v, slug), set()).add(k)
    return out


def all_slugs(rel, view: str) -> List[str]:
    """Every group of the view on the live board (for the "any" alerts)."""
    base = rel / sd.LEVELS_DIR if view == "sectors" else rel
    board = sd.read_json(base / "sectors" / "_board.json")
    return [r["slug"] for r in (board or {}).get("rows", []) if isinstance(r, dict) and r.get("slug")] if isinstance(board, dict) else []


async def auto_sector_alerts(pool, mailer, site_url: str, release=None) -> int:
    """Send the Sector Pulse alerts (state, box, top 5, and since task #753 flag, bounce, top 3, the weekly summary) the members set with "Alert me", after each new board. Gold and Platinum members only since 5 Dec 2026
    (owner: the sector feature is for Gold and Platinum), as the sector pages are; a lower plan's old "Alert me" is kept but sends nothing."""
    from .alertengine import deliver   # imported here: alertengine imports this module's caller
    rel = release or sd.live_release()
    if rel is None:
        return 0
    cache: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    slug_cache: Dict[Tuple[str, str], List[str]] = {}
    sent = 0
    async with pool.acquire() as conn:
        users = await conn.fetch(
            "SELECT u.id, u.email, s.prefs, s.portfolio FROM users u JOIN user_state s ON s.user_id = u.id "
            "WHERE u.status = 'active' AND u.email_verified_at IS NOT NULL AND u.plan IN ('gold', 'platinum') "
            "AND (u.plan_until IS NULL OR u.plan_until > now())")
        for u in users:
            prefs = json.loads(u["prefs"]) if isinstance(u["prefs"], str) else (u["prefs"] or {})
            entries = parse(prefs.get("sectorAlerts"))
            mine: Dict[str, List[str]] = {}
            for view in {v for _, v, sl in entries if sl == MINE}:
                try:
                    mine[view] = groups_of(rel, view, held_symbols(u["portfolio"]))
                except Exception:
                    log.exception("sector alert: the member's groups could not be read")
            every: Dict[str, List[str]] = {}
            for view in {v for _, v, sl in entries if sl == ANY}:
                if (view, ANY) not in slug_cache:
                    try:
                        slug_cache[(view, ANY)] = all_slugs(rel, view)
                    except Exception:
                        log.exception("sector alert: the board could not be read")
                        slug_cache[(view, ANY)] = []
                every[view] = slug_cache[(view, ANY)]
            asked = wanted(entries, mine, every)
            n = 0
            for (view, slug), kinds in asked.items():
                if (view, slug) not in cache:
                    try:
                        if slug == ALL:
                            w = week_summary(rel, view)
                            cache[(view, slug)] = [w] if w else []
                        else:
                            cache[(view, slug)] = events(rel, view, slug)
                    except Exception:
                        log.exception("sector alert events failed for %s:%s", view, slug)
                        cache[(view, slug)] = []
                for ev in cache[(view, slug)]:
                    if ev["kind"] not in kinds or n >= PER_RUN:
                        continue
                    try:
                        key = f"@{view}:{slug}"
                        new = await conn.fetchval("INSERT INTO auto_alert_sent (user_id, symbol, kind, period) VALUES ($1, $2, $3, $4) ON CONFLICT DO NOTHING RETURNING 1",
                                                  u["id"], key, KINDS[ev["kind"]], ev["period"])
                        if not new:
                            continue
                        title, body = message(name_of(rel, view, slug), view, ev)
                        link = ("/sectors" + ("" if view == "sectors" else "?show=industries")) if slug == ALL else \
                            f"/sectors/{slug}" + ("?show=sectors" if view == "sectors" else "")
                        await deliver(conn, mailer, site_url, {"id": u["id"], "email": u["email"], "prefs": u["prefs"]},
                                      {"id": None, "symbol": key, "channels": ["app", "browser"]}, title, body, link)
                        n += 1
                        sent += 1
                    except Exception:   # one member's trouble must not stop the rest
                        log.exception("sector alert failed for %s", slug)
    log.info("Sector Pulse alerts: %d sent", sent)
    return sent
