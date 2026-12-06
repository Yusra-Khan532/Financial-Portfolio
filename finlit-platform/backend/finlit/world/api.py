"""The Global Desk's routes (docs/WORLD.md). Part 0 adds the two every later part leans on:

    GET /api/world/sources   public: every source in the register (finlit/world/register.py) with what the desk uses it for, how and how often it
                             is read, its practical limits, the credit line printed under its data, and its health ("waiting" until its part ships).
                             Fetch addresses and key names are internal and not listed. Cached in Redis for 5 minutes.
    GET /api/world/status    whether the desk is shown to this caller: on for everyone once the owner turns on the world_desk switch in the Console,
                             always for administrators (who see it marked "Administrators only" while the switch is off).
Describes; never advises. Information only, not investment advice.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import orjson
from fastapi import APIRouter, Request, Response

from ..auth.service import current
from . import register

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


def public_row(r: Dict[str, Any], now: datetime) -> Dict[str, Any]:
    return {"id": r["id"], "name": r["name"], "kind": r["kind"], "uses": [USES_LABEL.get(u, u) for u in (r.get("uses") or [])],
            "region": r["region"], "homepage": r["homepage"], "method": METHOD_LABEL.get(r["method"], r["method"]),
            "refresh": refresh_text(int(r["refresh_s"])), "delay": DELAY_LABEL.get(r["delay"], r["delay"]), "limits": r["limits"],
            "attribution": r["attribution"], "note": r["note"], "part": r["part"], "status": r["status"],
            "health": register.health(r, now), "lastSuccess": _iso(r.get("last_success_at")), "newestItem": _iso(r.get("newest_item_at"))}


def _seed_rows() -> List[Dict[str, Any]]:
    return [{**s, "grp": s["group"], "enabled": True} for s in register.seed()]


async def build(store) -> Dict[str, Any]:
    """Every non-retired source: those in use today first, then by the part that brings them, primary first within its group. Falls back to the seed in code if the table cannot be read."""
    now = datetime.now(timezone.utc)
    try:
        async with store.pool.acquire() as conn:
            rows = [dict(r) for r in await conn.fetch("SELECT * FROM world_sources WHERE status <> 'retired' ORDER BY status = 'active' DESC, part, grp, priority, name")]
    except Exception:
        rows = []
    if not rows:
        rows = sorted(_seed_rows(), key=lambda r: (r["status"] != "active", r["part"], r["grp"], r["priority"], r["name"]))
    items = [public_row(r, now) for r in rows]
    return {"sources": items, "count": len(items), "active": sum(1 for i in items if i["status"] == "active"),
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
    return Response(content=orjson.dumps(body), media_type="application/json", headers={"Cache-Control": "private, no-store", "Vary": "Cookie"})
