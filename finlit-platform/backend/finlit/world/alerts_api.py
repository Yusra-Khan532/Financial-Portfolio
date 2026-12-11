"""Saved feeds, alerts and exposure digests: the routes (Global Desk Part 19, docs/WORLD.md D117-D120, task #648).

    GET    /api/world/feeds              the member's saved feeds, each in plain words with its desk address, and the plan's number
    POST   /api/world/feeds              save the desk's current filters under a name (the desk's own parameters, checked by world/desk.py)
    PATCH  /api/world/feeds/{id}         rename it, change its filters or switch its alerts
    DELETE /api/world/feeds/{id}
    GET    /api/world/alerts             the member's alerts (sent, waiting for quiet hours to end, or past the day's cap)
    GET    /api/world/alerts/prefs       PUT the member's choices: holdings and watchlists, e-mail, quiet hours, the daily cap, the digests
    GET    /api/world/digests            the member's stored digests; /digests/{id} one of them
    GET    /api/world/digest/preview     the digest of the last 24 hours (or 7 days) as it would be built now

Every route answers 403 desk_closed while the Global Desk is closed to the caller (world_desk, as Part 18), 401 to a visitor. Feeds are part of the
desk; alerts, preferences and digests also need the world_alerts switch (flags.shown: an administrator previews them while it is off), else 403
alerts_closed. Every answer is the member's own: private, never stored by a cache.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import asyncpg
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from .. import jsonx
from ..auth.routes import fail, secure_ctx, user_ctx
from ..auth.service import Ctx
from . import alerts as A
from . import desk
from . import flags
from .api import desk_gate

router = APIRouter(prefix="/api/world")

NO_STORE = {"Cache-Control": "private, no-store", "Vary": "Cookie"}
ALERTS_CLOSED = "Global Desk alerts and digests are being prepared and are not open to members yet."
STATUS_LABEL = {"sent": "Sent", "queued": "Waiting for your quiet hours to end", "capped": "Past your daily number; in your digest",
                "expired": "Held in quiet hours too long; in your digest"}
ALERTS_LINE = ("Alerts on new world stories that FinLit counts as market-moving and that reach your saved feeds, holdings or watchlists. "
               "One alert a story; none in your quiet hours; at most your daily number.")
LIST_MAX = 100


def clock() -> datetime:
    """The routes' time; the tests set it."""
    return datetime.now(timezone.utc)


def _reply(body: Any, status: int = 200) -> Response:
    return Response(content=jsonx.dumps(body), status_code=status, media_type="application/json", headers=NO_STORE)


async def _alerts_gate(request: Request) -> None:
    if not await flags.shown(request, flags.ALERTS):
        raise fail(403, "alerts_closed", ALERTS_CLOSED)


def _admin(ctx: Ctx) -> bool:
    return ctx.role == "admin"


async def _names(request: Request) -> Dict[str, Dict[str, str]]:
    """The words for a feed's filter values: drivers from the library (Part 9), sectors from NSE's list, markets and corporate kinds from the desk."""
    from .channels_api import lib
    try:
        library = await lib(request)
    except Exception:
        library = {}
    drivers = {d["code"]: d["name"] for d in library.get("drivers") or ()}
    _ind, secs = desk.sectors_map()
    tabs = {t[0]: t[1] for t in desk.TABS}
    return {"driver": drivers, "tagged": drivers, "sector": dict(secs), "reach": dict(secs), "market": dict(desk.MARKETS),
            "corporate": {c[0]: c[1] for c in desk.CORPORATE}, "tab": tabs}


def feed_json(r: Any, names: Dict[str, Dict[str, str]]) -> Dict[str, Any]:
    params = dict(jsonx.loads(r["params"]) if isinstance(r["params"], (str, bytes)) else r["params"] or {})
    return {"id": int(r["id"]), "name": r["name"], "params": params, "query": A.feed_query(params), "href": A.feed_href(params, int(r["id"])),
            "parts": A.feed_parts(params, names), "alert": bool(r["alert"]), "createdAt": r["created_at"].isoformat(),
            "updatedAt": r["updated_at"].isoformat()}


class FeedIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    params: Dict[str, Any] = Field(default_factory=dict)
    alert: bool = True


class FeedPatch(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=80)
    params: Optional[Dict[str, Any]] = None
    alert: Optional[bool] = None


# ------------------------------------------------------------------------------------------------ saved feeds
@router.get("/feeds")
async def feeds_list(request: Request, ctx: Ctx = Depends(user_ctx)) -> Response:
    await desk_gate(request)
    names = await _names(request)
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM world_saved_feeds WHERE user_id = $1 ORDER BY created_at, id", ctx.user_id)
    lim = A.feed_limit(ctx.plan_key, _admin(ctx))
    return _reply({"feeds": [feed_json(r, names) for r in rows], "limit": lim, "full": len(rows) >= lim,
                   "fullText": A.feeds_full_text(lim) if len(rows) >= lim else None, "alerts": await flags.shown(request, flags.ALERTS),
                   "label": A.LABEL})


@router.post("/feeds")
async def feeds_add(body: FeedIn, request: Request, ctx: Ctx = Depends(secure_ctx)) -> Response:
    await desk_gate(request)
    name = A.clean_name(body.name)
    if not name:
        raise fail(422, "bad_name", "Give the feed a name of 1 to 60 characters.")
    params = A.normalize_feed(body.params)
    lim = A.feed_limit(ctx.plan_key, _admin(ctx))
    async with request.app.state.store.pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute("SELECT pg_advisory_xact_lock(hashtext('world_feeds:' || $1::text))", ctx.user_id)
            n = int(await conn.fetchval("SELECT count(*) FROM world_saved_feeds WHERE user_id = $1", ctx.user_id))
            if n >= lim:
                raise fail(403, "feeds_full", A.feeds_full_text(lim), limit=lim)
            try:
                row = await conn.fetchrow("INSERT INTO world_saved_feeds (user_id, name, params, alert) VALUES ($1, $2, $3::jsonb, $4) RETURNING *",
                                          ctx.user_id, name, jsonx.dumps(params).decode(), body.alert)
            except asyncpg.UniqueViolationError:
                raise fail(409, "name_taken", "You already have a saved feed with this name.")
    return _reply({"feed": feed_json(row, await _names(request))}, 201)


@router.patch("/feeds/{feed_id}")
async def feeds_edit(feed_id: int, body: FeedPatch, request: Request, ctx: Ctx = Depends(secure_ctx)) -> Response:
    await desk_gate(request)
    sets: List[str] = []
    args: List[Any] = [feed_id, ctx.user_id]
    if body.name is not None:
        name = A.clean_name(body.name)
        if not name:
            raise fail(422, "bad_name", "Give the feed a name of 1 to 60 characters.")
        args.append(name)
        sets.append(f"name = ${len(args)}")
    if body.params is not None:
        args.append(jsonx.dumps(A.normalize_feed(body.params)).decode())
        sets.append(f"params = ${len(args)}::jsonb")
    if body.alert is not None:
        args.append(body.alert)
        sets.append(f"alert = ${len(args)}")
    if not sets:
        raise fail(422, "nothing_to_change", "Nothing to change.")
    async with request.app.state.store.pool.acquire() as conn:
        try:
            row = await conn.fetchrow(f"UPDATE world_saved_feeds SET {', '.join(sets)}, updated_at = now() WHERE id = $1 AND user_id = $2 RETURNING *",  # nosec B608 - fixed column names; values are bound
                                      *args)
        except asyncpg.UniqueViolationError:
            raise fail(409, "name_taken", "You already have a saved feed with this name.")
    if row is None:
        raise fail(404, "not_found", "No such saved feed.")
    return _reply({"feed": feed_json(row, await _names(request))})


@router.delete("/feeds/{feed_id}")
async def feeds_delete(feed_id: int, request: Request, ctx: Ctx = Depends(secure_ctx)) -> Response:
    await desk_gate(request)
    async with request.app.state.store.pool.acquire() as conn:
        gone = await conn.fetchval("DELETE FROM world_saved_feeds WHERE id = $1 AND user_id = $2 RETURNING id", feed_id, ctx.user_id)
    if gone is None:
        raise fail(404, "not_found", "No such saved feed.")
    return _reply({"deleted": int(gone)})


# ------------------------------------------------------------------------------------------------ alerts and preferences
def _plan_info(ctx: Ctx) -> Dict[str, Any]:
    parts = A.plan_parts(ctx.plan_key, _admin(ctx))
    locks = []
    if not parts["instant"]:
        locks.append(A.LOCK_INSTANT)
    if not parts["shares"]:
        locks.append(A.LOCK_SHARES)
    if not parts["funds"]:
        locks.append(A.LOCK_FUNDS)
    return {"parts": parts, "locks": locks}


@router.get("/alerts")
async def alerts_list(request: Request, ctx: Ctx = Depends(user_ctx)) -> Response:
    await desk_gate(request)
    await _alerts_gate(request)
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT id, story_id, title, body, link, status, reached, created_at, sent_at FROM world_member_alerts "
                                "WHERE user_id = $1 AND status IN ('sent', 'queued', 'capped', 'expired') ORDER BY created_at DESC, id DESC LIMIT $2",
                                ctx.user_id, LIST_MAX)
    now = clock()
    out = []
    for r in rows:
        reached = jsonx.loads(r["reached"]) if isinstance(r["reached"], (str, bytes)) else (r["reached"] or [])
        out.append({"id": int(r["id"]), "storyId": int(r["story_id"]), "title": r["title"], "body": r["body"], "href": r["link"],
                    "status": r["status"], "statusLabel": STATUS_LABEL.get(r["status"], r["status"]),
                    "when": desk.hhmm_day(r["sent_at"] or r["created_at"], now), "at": (r["sent_at"] or r["created_at"]).isoformat(),
                    "reached": [{"where": x.get("where"), "whereLabel": A.WHERE_LABEL.get(x.get("where"), ""), "name": x.get("name"),
                                 "symbol": x.get("symbol"), "kindLabel": x.get("kindLabel") or ("Matches the feed" if x.get("where") == "feed" else ""),
                                 "line": x.get("line")} for x in reached]})
    return _reply({"alerts": out, "line": ALERTS_LINE, "label": A.LABEL, "disclaimer": A.DISCLAIMER, "released": await flags.alerts_released(
        request.app.state.store), **_plan_info(ctx)})


async def _prefs(conn, user_id: Any) -> Dict[str, Any]:
    row = await conn.fetchrow("SELECT * FROM world_alert_prefs WHERE user_id = $1", user_id)
    return A.prefs_from_row(dict(row) if row else None)


@router.get("/alerts/prefs")
async def prefs_get(request: Request, ctx: Ctx = Depends(user_ctx)) -> Response:
    await desk_gate(request)
    await _alerts_gate(request)
    async with request.app.state.store.pool.acquire() as conn:
        p = await _prefs(conn, ctx.user_id)
    return _reply({"prefs": p, "capChoices": list(A.CAP_CHOICES), **_plan_info(ctx)})


@router.put("/alerts/prefs")
async def prefs_put(body: Dict[str, Any], request: Request, ctx: Ctx = Depends(secure_ctx)) -> Response:
    await desk_gate(request)
    await _alerts_gate(request)
    async with request.app.state.store.pool.acquire() as conn:
        p = A.clean_prefs(body, await _prefs(conn, ctx.user_id))
        cols = list(A.PREFS_COLUMNS.values())
        vals = [p[k] for k in A.PREFS_COLUMNS]
        ph = ", ".join(f"${i + 2}" for i in range(len(cols)))
        upd = ", ".join(f"{c} = EXCLUDED.{c}" for c in cols)
        await conn.execute(f"INSERT INTO world_alert_prefs (user_id, {', '.join(cols)}) VALUES ($1, {ph}) "  # nosec B608 - fixed column names; values are bound
                           f"ON CONFLICT (user_id) DO UPDATE SET {upd}, updated_at = now()", ctx.user_id, *vals)
    return _reply({"prefs": p, "capChoices": list(A.CAP_CHOICES), **_plan_info(ctx)})


# ------------------------------------------------------------------------------------------------ digests
@router.get("/digests")
async def digests_list(request: Request, ctx: Ctx = Depends(user_ctx)) -> Response:
    await desk_gate(request)
    await _alerts_gate(request)
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT id, period, period_start, period_end, stories, built_at FROM world_digests WHERE user_id = $1 "
                                "ORDER BY period_end DESC, period, id DESC LIMIT 60", ctx.user_id)
    return _reply({"digests": [{"id": int(r["id"]), "period": r["period"], "label": A.PERIOD_LABEL[r["period"]],
                                "periodText": A.period_text(r["period_start"], r["period_end"]), "stories": int(r["stories"]),
                                "builtAt": r["built_at"].isoformat()} for r in rows]})


@router.get("/digests/{digest_id}")
async def digest_one(digest_id: int, request: Request, ctx: Ctx = Depends(user_ctx)) -> Response:
    await desk_gate(request)
    await _alerts_gate(request)
    async with request.app.state.store.pool.acquire() as conn:
        row = await conn.fetchrow("SELECT id, body FROM world_digests WHERE id = $1 AND user_id = $2", digest_id, ctx.user_id)
    if row is None:
        raise fail(404, "not_found", "No such digest.")
    body = jsonx.loads(row["body"]) if isinstance(row["body"], (str, bytes)) else dict(row["body"])
    return _reply({"digest": {**body, "id": int(row["id"])}})


@router.get("/digest/preview")
async def digest_preview(request: Request, period: str = "daily", ctx: Ctx = Depends(user_ctx)) -> Response:
    """The member's digest of the last 24 hours (or 7 days) to now, built from what is stored now: what the stored edition will say."""
    from . import alerts_job as J
    from . import stories_view
    from .channels_api import lib
    await desk_gate(request)
    await _alerts_gate(request)
    period = period if period in A.PERIOD_LABEL else "daily"
    now = clock()
    start = now - timedelta(days=7 if period == "weekly" else 1)
    store = request.app.state.store
    library = await lib(request)
    async with store.pool.acquire() as conn:
        members = await J.load_members(conn, ctx.user_id)
        if not members:
            raise fail(404, "not_found", "No such member.")
        m = members[0]
        if _admin(ctx):
            m.admin = True
        await J.load_funds(store, conn, [m], every_member=True)
        places = await J.load_places(conn, set(m.holdings + m.watchlist))
        m.places = {s: places[s] for s in m.holdings + m.watchlist if s in places}
        stories = J._scored(await stories_view.collect(conn, now, hours=int((now - start).total_seconds() // 3600) + 1, cap=J.DIGEST_CAP))
    d = A.assemble_digest(m, stories, period, start, now, library, A.library_routes(library), now)
    return _reply({"digest": {**d, "preview": True}})
