"""The Global Desk's routes (docs/WORLD.md). Part 0 adds the two every later part leans on:

    GET /api/world/sources   public: every source in the register (finlit/world/register.py) with what the desk uses it for, how and how often it
                             is read, its practical limits, the credit line printed under its data, and its health ("waiting" until its part ships).
                             Fetch addresses and key names are internal and not listed. Cached in Redis for 5 minutes.
    GET /api/world/status    whether the desk is shown to this caller: on for everyone once the owner turns on the world_desk switch in the Console,
                             always for administrators (who see it marked "Administrators only" while the switch is off). Part 16
                             adds `flags`: the release switches (world_company_stats, world_alerts, world_public_metrics) as this caller sees them.

Part 22 (source adapters) adds the Console's World sources tab, administrators only (role, sign-in code, Origin and CSRF checked):
    GET  /api/world/admin/sources            every fallback group: the source serving it, since when, what was tried on the last check, the newest
                                             items, and each source's health, last success, newest item, last error, rest and adapter
    PUT  /api/world/admin/sources/{id}       {"enabled": false} switches a source off (its group is checked again on the next job run, from the
                                             next source); true switches it back on. Kept in the audit log.
    POST /api/world/admin/groups/{grp}/check checks a group now (a resting source is asked too; a switched-off one never)

Part 25 (widget layer) adds, public:
    GET  /api/world/widgets                  the live widgets' symbol map by slot (strip, board, calendar) from the register's widget rows, the
                                             TradingView partner referral id (TRADINGVIEW_REFERRAL_ID; unset = TradingView's own links), the script host
                                             and locale; a widget switched off in the Console is served as off with its reason (world/widgets.py)
Part 3 (the official wire, task #578) adds, public once the desk is open (the world_desk switch; administrators always):
    GET  /api/world/wire                     the newest items of the official wire (world/wire_view.py): headline, link, source name and credit,
                                             time, linked names, FinLit's own one-line summary only where the AI router gave one, otherwise the
                                             facts-only line. ?region=in|us|eu|asia|global&kind=official|filing|press-release|all&source=&limit=.
                                             Cached in Redis for a minute (the wire job moves the copy's generation on when it stores items), and
                                             only privately in the browser, never at Cloudflare. 403 desk_closed while the desk is closed to the
                                             caller (Part 6, D71; it was 404).
Part 4 (the media lane and stories, task #587) adds, on the same terms:
    GET  /api/world/stories                  one story per event, most important first (world/stories_view.py): the lead headline, link and
                                             outlet, FinLit's own summary where the AI router gave one (labelled) or the facts line, outlets and
                                             first seen, the official anchor, the headlines held back under the no-advice rule (a count).
                                             ?region=&hours=1-72&min_outlets=&limit=. Cached in Redis for a minute under the clusterer's and the
                                             wire's generations.
    GET  /api/world/stories/{id}             one story with its reports (headline, outlet, link, time; never an article's text)
Part 6 (the desk itself, task #591, D69-D72) turns these into the desk's feed, on the same terms; all four desk routes answer 403 desk_closed
while the desk is closed to the caller, like the driver library (Part 9):
    GET  /api/world/stories                  ranked by importance (world/desk.py; v1 D69 until task #646: official anchor, coverage, India relevance, recency; each
                                             story carries its score, level and parts), with the desk's filters: tab=world|us|europe|china|japan|
                                             middle-east|em|india, market=, corporate=, country= (ISO codes or TOP20), outlet=, driver=, sector=,
                                             importance=high|medium, official=1, lang=, q= (words in the headlines and names), symbols= (NSE symbols,
                                             at most 60: the member's watchlist or one instrument), hours=, offset=. A shared view is sent with
                                             Cache-Control public, max-age=60; one with symbols privately; an administrator's is never stored (D71).
                                             The base it filters is one Redis copy for a minute under the clusterer's and the wire's generations.
    GET  /api/world/counts                   the chip counts for the same filters (each group counted with its own filter left out), the region
                                             tabs' counts, "Updated HH:MM IST" and the held-back counter; cached like the list
    GET  /api/world/stories/{id}             adds the importance parts, every report's stored details (an official release's agency, form and
                                             items) and the story's timeline; 404 for a story that is not on the desk
Part 17 (sector heat, task #642, D95) adds two filters to /stories and /counts: tagged= (Part 10's matched drivers, at the card's score) and
reach= (NSE sector codes the story's matched drivers reach through Part 9's active rules), so a heat-map cell opens the desk on exactly its
stories; /counts adds their chips. The base copy's generation now includes the tag job's. The heat map itself: world/sector_heat_api.py.
Task #646 (the market gate, D109-D112): /stories, /counts and /wire list only world news that moves a market and reaches an Indian sector or
listed share (world/market_gate.py); each story and wire item carries the gate's decision as `market` (the reason, the sectors with their
Sector Pulse links and the shares with their company pages). /stories ranks by importance v2 (reach, market move, coverage, recency, an
official weight only for a market event), global before domestic of the same level on the World tab. reach= also matches the sectors the gate
found. Administrators only:
    GET  /api/world/admin/gate               "Not market-moving (last 48 h)": the stories the gate kept and left out, by lead source and by
                                             reason, and the newest left out with their reason. ?hours=1-72.
Describes; never advises. Information only, not investment advice.
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import orjson
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from ..auth.routes import Ctx, admin_ctx, fail, ip_of
from ..auth.service import audit, current
from . import cluster, desk, media, register, resolver, stories_view, topics, widgets, wire, wire_view
from .adapters import adapter_for
from .adapters.http import Http

router = APIRouter(prefix="/api/world")

FLAG = "world_desk"
_flag: Dict[str, Any] = {"at": 0.0, "on": False}
CACHE_KEY = "world:sources:v1"
CACHE_SECONDS = 300
DISCLAIMER = ("FinLit's Global Desk describes world events, markets and the routes by which they reach Indian sectors, from the sources listed here. "
              "It is not a recommendation. Information only, not investment advice.")
AI_NOTE = ("Rules and FinLit's own data come first. Where a model helps (sorting stories, a one-line summary, "
           "translation), its text is labelled \"AI-assisted\", every number in it comes from FinLit's database, it is checked against FinLit's "
           "no-advice word list before it is shown, and when no model is available a facts-only card is shown instead. No member's portfolio or "
           "question is sent to a service that keeps or trains on it.")
USES_LABEL = {"wire": "Official announcements", "news": "News coverage", "coverage": "Coverage and tone", "markets": "World markets",
              "macro": "Economy", "calendar": "Economic calendar", "entities": "Names and companies", "exposure": "Company exposure",
              "freight": "Shipping and freight", "rates": "Interest-rate expectations", "translation": "Translation", "ai": "AI assistance",
              "compute": "Computing"}
METHOD_LABEL = {"rss": "RSS feed", "atom": "Atom feed", "json": "Data feed (JSON)", "csv": "Data file (CSV)", "xml": "Data feed (XML)",
                "bulk": "Bulk files", "page": "Public web page", "api": "Data service (API)", "widget": "Embedded widget",
                "computed": "Computed by FinLit"}
DELAY_LABEL = {"realtime": "Live", "intraday": "During the session", "delayed-15m": "Delayed 15 min", "eod": "End of day", "daily": "Daily",
               "weekly": "Weekly", "monthly": "Monthly", "release": "On release", "static": "Reference"}


async def desk_on(store) -> bool:
    """Whether the world_desk switch is on for everyone. Read from the database at most every 20 seconds."""
    if time.monotonic() - _flag["at"] > 20:
        try:
            async with store.pool.acquire() as conn:
                _flag["on"] = bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", FLAG))
        except Exception:
            _flag["on"] = False
        _flag["at"] = time.monotonic()
    return bool(_flag["on"])


def refresh_text(seconds: int) -> str:
    if seconds <= 0:
        return "When it changes"
    if seconds < 3600:
        m = round(seconds / 60)
        return "Every minute" if m <= 1 else f"Every {m} minutes"
    if seconds < 86400:
        h = round(seconds / 3600)
        return "Every hour" if h == 1 else f"Every {h} hours"
    d = round(seconds / 86400)
    return "Once a day" if d == 1 else ("Once a week" if d == 7 else f"Every {d} days")


def _iso(v: Optional[datetime]) -> Optional[str]:
    return v.astimezone(timezone.utc).isoformat() if v else None


def public_row(r: Dict[str, Any], now: datetime, serving: Optional[set] = None) -> Dict[str, Any]:
    """A source as the public Sources page shows it. A source not in use yet (planned) always reads "waiting", whatever a test check found."""
    active = r["status"] == "active"
    return {"id": r["id"], "name": r["name"], "kind": r["kind"], "uses": [USES_LABEL.get(u, u) for u in (r.get("uses") or [])],
            "region": r["region"], "homepage": r["homepage"], "method": METHOD_LABEL.get(r["method"], r["method"]),
            "refresh": refresh_text(int(r["refresh_s"])), "delay": DELAY_LABEL.get(r["delay"], r["delay"]), "limits": r["limits"],
            "attribution": r["attribution"], "note": r["note"], "part": r["part"], "status": r["status"],
            "health": register.health(r, now) if active else ("off" if not r.get("enabled", True) else "waiting"),
            "inUse": bool(active and serving and r["id"] in serving), "lastSuccess": _iso(r.get("last_success_at")), "newestItem": _iso(r.get("newest_item_at")),
            "topic": r.get("grp") or r.get("group"), "priority": r.get("priority")}   # task #572: the topic (fallback group) and its place in the backup chain


def _seed_rows() -> List[Dict[str, Any]]:
    return [{**s, "grp": s["group"], "enabled": True} for s in register.seed()]


async def build(store) -> Dict[str, Any]:
    """Every non-retired source: those in use today first, then by the part that brings them, primary first within its group. Falls back to the seed in code if the table cannot be read."""
    now = datetime.now(timezone.utc)
    try:
        async with store.pool.acquire() as conn:
            rows = [dict(r) for r in await conn.fetch("SELECT * FROM world_sources WHERE status <> 'retired' ORDER BY status = 'active' DESC, part, grp, priority, name")]
            served = {r["grp"]: r["serving"] for r in await conn.fetch("SELECT grp, serving FROM world_groups WHERE serving IS NOT NULL")}
    except Exception:
        rows, served = [], {}
    serving = set(served.values())
    # Part 3 (D33): the wire reads every source of a wire group, so each wire source that answered fresh is in use, not only the group's first
    serving |= {r["id"] for r in rows if register.is_wire(r) and r["status"] == "active" and register.health(r, now) == "ok"}
    # Part 4 (D53): the same for the media lane, which reads every outlet of a media group side by side
    serving |= {r["id"] for r in rows if register.is_media(r) and r["status"] == "active" and register.health(r, now) == "ok"}
    if not rows:
        rows = sorted(_seed_rows(), key=lambda r: (r["status"] != "active", r["part"], r["grp"], r["priority"], r["name"]))
    items = [public_row(r, now, serving) for r in rows]
    # task #572: the page is organised by topic (what the desk reads) and area (the coverage map's rows); a topic's serving source must be one shown
    shown = {i["id"] for i in items}
    return {"sources": items, "count": len(items), "active": sum(1 for i in items if i["status"] == "active"),
            "topics": topics.topics(rows, {g: s for g, s in served.items() if s in shown}), "areas": topics.areas(),
            "aiNote": AI_NOTE, "disclaimer": DISCLAIMER, "asOf": now.isoformat()}


@router.get("/sources")
async def sources(request: Request) -> Response:
    store = request.app.state.store
    cached = None
    try:
        cached = await store.redis.get(CACHE_KEY)
    except Exception:
        cached = None
    if cached:
        body = cached if isinstance(cached, bytes) else str(cached).encode()
    else:
        body = orjson.dumps(await build(store))
        try:
            await store.redis.set(CACHE_KEY, body, ex=CACHE_SECONDS)
        except Exception:
            pass
    return Response(content=body, media_type="application/json", headers={"Cache-Control": "public, max-age=300, stale-while-revalidate=600"})


@router.get("/status")
async def status(request: Request) -> Response:
    on = await desk_on(request.app.state.store)
    admin = False
    if not on:
        try:
            admin = (await current(request)).role == "admin"
        except Exception:
            admin = False
    body = {"desk": on or admin, "adminOnly": (not on) and admin}
    try:   # Part 16: the release switches as this caller sees them (Parts 17 to 19 read them here)
        from . import flags
        body["flags"] = await flags.for_caller(request)
    except Exception:   # nosec B110 - an unreadable switch counts as off; the desk's own answer still goes out
        body["flags"] = {"companyStats": False, "alerts": False, "publicMetrics": False, "adminOnly": []}
    return Response(content=orjson.dumps(body), media_type="application/json", headers={"Cache-Control": "private, no-store", "Vary": "Cookie"})


# ---------------------------------------------------------------- Part 3: the official wire (public once the desk is open)
async def desk_for(request: Request) -> Optional[str]:
    """"everyone" when the world_desk switch is on, "admin" for an administrator while it is off, None for anyone else."""
    if await desk_on(request.app.state.store):
        return "everyone"
    try:
        return "admin" if (await current(request)).role == "admin" else None
    except Exception:
        return None


CLOSED = "The Global Desk is being prepared and is not open to members yet."


async def desk_gate(request: Request) -> str:
    """Part 6 (D71): the desk's routes answer like the driver library (Part 9, D44): "everyone" once the switch is on, "admin" for an
    administrator while it is off, and 403 desk_closed for anyone else."""
    who = await desk_for(request)
    if who is None:
        raise fail(403, "desk_closed", CLOSED)
    return who


@router.get("/wire")
async def wire_route(request: Request, region: str = "", kind: str = "official", source: str = "", limit: int = 20) -> Response:
    who = await desk_gate(request)
    region = region if region in wire_view.BANDS else ""
    kind = kind if kind in wire_view.KINDS else "official"
    source = source if register._ID.match(source or "") else ""
    limit = max(1, min(wire_view.MAX_LIMIT, limit))
    store = request.app.state.store
    try:
        gen = int(await store.redis.get(wire.GEN_KEY) or 0)
    except Exception:
        gen = 0
    key = f"world:wire:v2:{gen}:{region}:{kind}:{source}:{limit}"     # v2 (task #646): the market gate
    try:
        cached = await store.redis.get(key)
    except Exception:
        cached = None
    if cached:
        body = cached if isinstance(cached, bytes) else str(cached).encode()
    else:
        body = orjson.dumps(await wire_view.latest(store, region=region, kind=kind, source=source, limit=limit))
        try:
            await store.redis.set(key, body, ex=wire_view.CACHE_S)
        except Exception:
            pass
    return Response(content=body, media_type="application/json",
                    headers={"Cache-Control": "private, max-age=60" if who == "everyone" else "private, no-store", "Vary": "Cookie"})


# ---------------------------------------------------------------- Part 4: stories; Part 6: the desk (open once the desk is open)
def clock() -> datetime:
    """The desk routes' time (importance's recency and the hours filter move with it); the tests set it."""
    return datetime.now(timezone.utc)


def desk_headers(who: str, personal: bool = False) -> Dict[str, str]:
    """Part 6 (D71): one answer for everyone while the desk is open, so any cache may keep it a minute; a member's own list (a watchlist filter)
    only in that member's browser; an administrator's view while the desk is closed is never kept."""
    if who == "everyone" and not personal:
        return {"Cache-Control": "public, max-age=60"}
    if who == "everyone":
        return {"Cache-Control": "private, max-age=60", "Vary": "Cookie"}
    return {"Cache-Control": "private, no-store", "Vary": "Cookie"}


async def desk_base(request: Request, now: Optional[datetime] = None) -> Dict[str, Any]:
    """The desk's shared copy (world/desk.py via stories_view.build_base): Redis, a minute, under the clusterer's, the wire's and (Part 17) the
    tag job's generations, so a story's Part 10 drivers (the tagged and reach filters) are never older than the tags themselves."""
    from .impact import GEN_KEY as TAG_GEN
    store = request.app.state.store
    try:
        gen = (f"{int(await store.redis.get(cluster.GEN_KEY) or 0)}.{int(await store.redis.get(wire.GEN_KEY) or 0)}"
               f".{int(await store.redis.get(TAG_GEN) or 0)}")
    except Exception:
        gen = "0"
    now = now or clock()
    key = f"{desk.BASE_KEY}{gen}:{now:%Y%m%d%H}"          # the window moves with the hour as well
    try:
        cached = await store.redis.get(key)
    except Exception:
        cached = None
    if cached:
        return orjson.loads(cached)
    base = await stories_view.build_base(store, now)
    try:
        await store.redis.set(key, orjson.dumps(base), ex=desk.BASE_S)
    except Exception:   # nosec B110 - the copy is a convenience; the next request builds it again
        pass
    return base


def _filters(tab: str, region: str, hours: int, min_outlets: int, market: str, corporate: str, country: str, outlet: str, driver: str, sector: str,
             importance: str, official: str, lang: str, symbols: str, q: str, tagged: str = "", reach: str = "") -> desk.Filters:
    return desk.parse(tab=tab, region=region, hours=hours, min_outlets=min_outlets, market=market, corporate=corporate, country=country,
                      outlet=outlet, driver=driver, sector=sector, importance=importance, official=official, lang=lang, symbols=symbols, q=q,
                      bands=tuple(wire_view.BANDS), tagged=tagged, reach=reach)


@router.get("/stories")
async def stories_route(request: Request, region: str = "", hours: int = 48, min_outlets: int = 1, limit: int = 20, offset: int = 0, tab: str = "",
                        market: str = "", corporate: str = "", country: str = "", outlet: str = "", driver: str = "", sector: str = "",
                        importance: str = "", official: str = "", lang: str = "", symbols: str = "", q: str = "", tagged: str = "",
                        reach: str = "") -> Response:
    """Part 17 (D95): tagged= (Part 10's drivers) and reach= (NSE sectors reached through Part 9's rules) open the desk on a heat-map cell."""
    who = await desk_gate(request)
    f = _filters(tab, region, hours, min_outlets, market, corporate, country, outlet, driver, sector, importance, official, lang, symbols, q,
                 tagged, reach)
    now = clock()
    base = await desk_base(request, now)
    body = await stories_view.latest(request.app.state.store, filters=f, limit=max(1, min(stories_view.MAX_LIMIT, limit)), now=now,
                                     offset=max(0, min(2000, offset)), base=base)
    return Response(content=orjson.dumps(body), media_type="application/json", headers=desk_headers(who, f.personal))


@router.get("/counts")
async def counts_route(request: Request, hours: int = 48, tab: str = "", market: str = "", corporate: str = "", country: str = "", outlet: str = "",
                       driver: str = "", sector: str = "", importance: str = "", official: str = "", lang: str = "", symbols: str = "",
                       q: str = "", tagged: str = "", reach: str = "") -> Response:
    """Part 6: the numbers on the desk's region tabs and filter chips, the held-back counter and "Updated HH:MM IST"."""
    who = await desk_gate(request)
    f = _filters(tab, "", hours, 1, market, corporate, country, outlet, driver, sector, importance, official, lang, symbols, q, tagged, reach)
    now = clock()
    body = await stories_view.counts(request.app.state.store, f, now=now, base=await desk_base(request, now))
    return Response(content=orjson.dumps(body), media_type="application/json", headers=desk_headers(who, f.personal))


@router.get("/stories/{story_id}")
async def story_route(story_id: int, request: Request) -> Response:
    who = await desk_gate(request)
    if story_id <= 0:
        raise fail(404, "not_found", "No such story.")
    store = request.app.state.store
    try:
        gen = f"{int(await store.redis.get(cluster.GEN_KEY) or 0)}.{int(await store.redis.get(wire.GEN_KEY) or 0)}"
    except Exception:
        gen = "0"
    key = f"world:stories:v3:{gen}:one:{story_id}"     # v3 (task #646): the market gate
    try:
        cached = await store.redis.get(key)
    except Exception:
        cached = None
    if cached:
        body = cached if isinstance(cached, bytes) else str(cached).encode()
    else:
        body = orjson.dumps(await stories_view.latest(store, story_id=story_id, limit=1, members=30, now=clock()))
        try:
            await store.redis.set(key, body, ex=stories_view.CACHE_S)
        except Exception:   # nosec B110 - the copy is a convenience
            pass
    if not orjson.loads(body).get("stories"):
        raise fail(404, "not_found", "No such story.")
    return Response(content=body, media_type="application/json", headers=desk_headers(who))


# ---------------------------------------------------------------- Part 25: the widget layer's configuration (public)
async def widget_config(request: Request) -> Dict[str, Any]:
    """The widget rows of the register (the seed in code when the table cannot be read), with the referral id from the server's environment."""
    store = request.app.state.store
    try:
        async with store.pool.acquire() as conn:
            rows = [dict(r) for r in await conn.fetch("SELECT * FROM world_sources WHERE method = 'widget' AND status <> 'retired'")]
    except Exception:
        rows = []
    if not rows or all(r.get("widget") is None for r in rows):     # table unreadable, or the start-up sync has not written the symbol map yet
        rows = [r for r in _seed_rows() if r["method"] == "widget"]
    return widgets.build(rows, DELAY_LABEL, widgets.referral_id(getattr(request.app.state, "settings", None)))


@router.get("/widgets")
async def widget_route(request: Request) -> Response:
    store = request.app.state.store
    try:
        cached = await store.redis.get(widgets.CACHE_KEY)
    except Exception:
        cached = None
    if cached:
        body = cached if isinstance(cached, bytes) else str(cached).encode()
    else:
        body = orjson.dumps(await widget_config(request))
        try:
            await store.redis.set(widgets.CACHE_KEY, body, ex=widgets.CACHE_SECONDS)
        except Exception:
            pass
    return Response(content=body, media_type="application/json", headers={"Cache-Control": "public, max-age=300, stale-while-revalidate=600"})


# ---------------------------------------------------------------- Part 22: the Console's World sources tab (administrators only)

def _admin_source(r: Dict[str, Any], now: datetime) -> Dict[str, Any]:
    ad = adapter_for(r)
    return {"id": r["id"], "name": r["name"], "priority": r["priority"], "status": r["status"], "part": r["part"], "method": METHOD_LABEL.get(r["method"], r["method"]),
            "endpoint": r["endpoint"], "relay": r["relay"], "keyEnv": r["key_env"], "keySet": (bool(os.getenv(r["key_env"], "").strip()) if r["key_env"] else None),
            "refresh": refresh_text(int(r["refresh_s"])), "delay": DELAY_LABEL.get(r["delay"], r["delay"]), "maxAgeH": r["max_age_h"],
            "enabled": r["enabled"], "health": register.health(r, now), "adapter": ad.name if ad else None,
            "lastSuccess": _iso(r.get("last_success_at")), "lastError": r.get("last_error"), "lastErrorAt": _iso(r.get("last_error_at")),
            "lastAttempt": _iso(r.get("last_attempt_at")), "newestItem": _iso(r.get("newest_item_at")), "items": r.get("items_last"),
            "failCount": r.get("fail_count") or 0, "retryAt": _iso(r.get("retry_at")), "backoffS": r.get("backoff_s"), "attribution": r["attribution"]}


def _group_job(grp: str) -> str:
    """The job that reads a group: world-wire for a wire group (Part 3), world-news for a media group (Part 4), world-sources otherwise."""
    if grp.startswith("wire-"):
        return "world-wire"
    if grp in register.MEDIA_GROUPS:
        return "world-news"
    return "world-sources"


async def admin_view(store) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    async with store.pool.acquire() as conn:
        rows = [dict(r) for r in await conn.fetch("SELECT * FROM world_sources WHERE status <> 'retired' ORDER BY grp, priority, id")]
        state = {r["grp"]: dict(r) for r in await conn.fetch("SELECT * FROM world_groups")}
    groups: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        g = groups.setdefault(r["grp"], {"group": r["grp"], "topic": topics.topic(r["grp"])[1], "area": topics.topic(r["grp"])[0], "sources": []})   # task #572
        g["sources"].append(_admin_source(r, now))
    out = []
    for name, g in groups.items():
        st = state.get(name) or {}
        items = st.get("items") or []
        items = orjson.loads(items) if isinstance(items, (str, bytes)) else items
        tried = st.get("tried") or []
        tried = orjson.loads(tried) if isinstance(tried, (str, bytes)) else tried
        built = any(s["adapter"] for s in g["sources"])
        active = any(s["status"] == "active" for s in g["sources"])
        by_job = any(s["adapter"] and s["status"] == "active" for s in g["sources"])     # served by a job: world-sources, or world-wire for a wire group (Part 3)
        out.append({**g, "serving": st.get("serving"), "servingSince": _iso(st.get("serving_since")), "checkedAt": _iso(st.get("checked_at")),
                    "newestAt": _iso(st.get("newest_at")), "note": st.get("note") or "", "tried": tried, "items": items[:5], "itemCount": len(items),
                    "built": built, "active": active, "byJob": by_job, "job": _group_job(name) if by_job else None})
    out.sort(key=lambda g: (not g["byJob"], not g["built"], g["group"]))
    return {"groups": out, "asOf": now.isoformat(), "counts": {"groups": len(out), "byJob": sum(g["byJob"] for g in out), "sources": len(rows),
                                                              "withAdapter": sum(1 for g in out for s in g["sources"] if s["adapter"]),
                                                              "off": sum(1 for g in out for s in g["sources"] if not s["enabled"])}}


@router.get("/admin/sources")
async def admin_sources(request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    return Response(content=orjson.dumps(await admin_view(request.app.state.store)), media_type="application/json", headers={"Cache-Control": "no-store"})


@router.get("/admin/gate")
async def admin_gate(request: Request, hours: int = 48, ctx: Ctx = Depends(admin_ctx)) -> Response:
    """Task #646 (D109): the Console's "Not market-moving (last 48 h)": what the market gate kept and left out, by source and by reason."""
    now = clock()
    base = await desk_base(request, now)
    body = stories_view.gate_report(base, now, hours=max(1, min(desk.WINDOW_H, int(hours))))
    from datetime import timedelta
    from . import narrow
    today = now.astimezone(wire_view.IST).date()
    at_source = await narrow.counts(getattr(request.app.state.store, "redis", None), [(today - timedelta(days=1)).isoformat(), today.isoformat()])
    body["atSource"] = {"days": [(today - timedelta(days=1)).isoformat(), today.isoformat()],
                        "rows": sorted(({"source": k, "n": sum(v.values()), "reasons": [{"code": c, "label": narrow.REASONS.get(c, c), "n": n}
                                                                                         for c, n in sorted(v.items())]}
                                        for k, v in at_source.items()), key=lambda r: (-r["n"], r["source"]))}
    return Response(content=orjson.dumps(body), media_type="application/json", headers={"Cache-Control": "no-store"})


class SourceSwitch(BaseModel):
    enabled: bool
    note: str = Field("", max_length=300)


@router.put("/admin/sources/{sid}")
async def admin_switch(sid: str, body: SourceSwitch, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    store = request.app.state.store
    async with store.pool.acquire() as conn:
        row = await conn.fetchrow("UPDATE world_sources SET enabled = $2, updated_at = now() WHERE id = $1 AND status <> 'retired' RETURNING grp, enabled", sid, body.enabled)
        if row is None:
            raise fail(404, "not_found", "No such source.")
        await conn.execute("UPDATE world_groups SET checked_at = NULL WHERE grp = $1", row["grp"])     # checked again on the next run
    await audit(store.pool, ctx.user_id, "world_source_on" if body.enabled else "world_source_off", sid, ip_of(request), note=body.note, group=row["grp"])
    try:
        await store.redis.delete(CACHE_KEY, widgets.CACHE_KEY)      # the Sources page and (Part 25) the widget layer show the switch at once
    except Exception:
        pass
    return Response(content=orjson.dumps({"id": sid, "enabled": row["enabled"], "group": row["grp"]}), media_type="application/json")


@router.post("/admin/groups/{grp}/check")
async def admin_check(grp: str, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    store = request.app.state.store
    async with store.pool.acquire() as conn:
        known = await conn.fetchval("SELECT count(*) FROM world_sources WHERE grp = $1 AND status <> 'retired'", grp)
    if not known:
        raise fail(404, "not_found", "No such group.")
    async with Http(redis=getattr(store, "redis", None)) as http:
        if grp.startswith("wire-"):            # Part 3: a wire group is read source by source (world/wire.py)
            result = await wire.check_group(store, http, grp)
        elif grp in register.MEDIA_GROUPS:     # Part 4: so is a media group (world/media.py)
            result = await media.check_group(store, http, grp)
        else:
            result = await resolver.resolve_group(store, http, grp, force=True)
    await audit(store.pool, ctx.user_id, "world_group_check", grp, ip_of(request), serving=result["serving"], answered=result["answered"])
    return Response(content=orjson.dumps(result), media_type="application/json", headers={"Cache-Control": "no-store"})
