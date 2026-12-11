"""The India pre-open brief and evening wrap, served (Global Desk Part 11, docs/WORLD.md D89-D92, task #641). Built by finlit/world/brief.py.

    GET /api/world/brief                         the newest edition (the morning brief or the evening wrap, whichever was built last)
    GET /api/world/brief?date=YYYY-MM-DD&edition=morning|evening   one stored edition (a past one too)

Gated like the rest of the Global Desk: members once the world_desk switch is on (403 desk_closed while it is off; administrators always), 401 for a
visitor. Every member gets the headline version (one line per part, each with its source and as-of) and the list of past editions; Gold and Platinum
members (and administrators) get the full edition: every figure with its source, delay and as-of, the stories with their "how it reaches India"
lines, the calendar with its India angles and the optional AI-assisted summary (D92). The rest is cut on the server, never sent. Cached in Redis
per edition and version for 10 minutes; a new edition bumps the version.
Describes; never advises. Information only, not investment advice.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

from .. import jsonx
from fastapi import APIRouter, Request, Response

from ..auth.entitlements import has, sees_all
from ..auth.routes import fail
from ..auth.service import current
from . import brief as B
from . import wording as W
from .api import desk_on

router = APIRouter(prefix="/api/world")

CACHE_SECONDS = 600
HEADERS = {"Cache-Control": "private, max-age=60", "Vary": "Cookie"}
CLOSED = "The Global Desk is being prepared and is not open to members yet."
PAST_LIMIT = 14
LOCKED = ("The full brief (every figure with its source and time, the stories with how each reaches India, the calendar's India angles and the "
          "AI-assisted summary) is part of the Gold and Platinum plans. The headline lines above are for every member.")
WHAT = ("Built automatically before NSE's 09:00 pre-open (from 07:50 IST) and after the evening flows (from 20:30 IST), from FinLit's own stored "
        "figures and stories; a dash gives its reason.")


async def _gate(request: Request):
    """The member's context: signed in once the desk is open; administrators always (D92)."""
    try:
        ctx = await current(request)
    except Exception:   # an unreadable session is a visitor
        ctx = None
    if ctx is not None and ctx.authed and ctx.role == "admin":
        return ctx
    if not await desk_on(request.app.state.store):
        raise fail(403, "desk_closed", CLOSED)
    if ctx is None or not ctx.authed:
        raise fail(401, "auth_required", "Sign in to read the India pre-open brief.")
    return ctx


def full_for(ctx) -> bool:
    """Gold and Platinum (tier gold) and administrators get the full edition; every other member the headline version (D92)."""
    return sees_all(ctx) or has(getattr(ctx, "plan", "basic") or "basic", "gold")


def _json(v: Any) -> Any:
    return jsonx.loads(v) if isinstance(v, (str, bytes)) else v


def shape(row: Dict[str, Any], past: List[Dict[str, Any]], full: bool) -> Dict[str, Any]:
    """One edition as the page reads it; the headline version keeps the headlines, the day and the past editions."""
    body = _json(row["body"]) or {}
    out: Dict[str, Any] = {
        "day": row["day"].isoformat(), "edition": row["edition"], "editionName": B.EDITION_NAME[row["edition"]], "dayKind": row["day_kind"],
        "dayLine": (body.get("day") or {}).get("line"), "weekday": (body.get("day") or {}).get("weekday"),
        "builtAt": row["built_at"].isoformat(timespec="seconds"), "template": row["template_version"],
        "label": B.LABEL, "labelNote": B.LABEL_NOTE, "what": WHAT, "headlines": _json(row["headlines"]) or [], "sources": _json(row["sources"]) or [],
        "late": bool((_json(row["run"]) or {}).get("late")), "disclaimer": B.DISCLAIMER, "past": past, "full": full,
    }
    if full:
        out["body"] = body
        ai = _json(row["ai"]) if row["ai"] else None
        if isinstance(ai, dict) and ai.get("label"):       # Part 16 (D5): an edition stored before it says "AI-assisted · Not reviewed"
            ai = {**ai, "label": W.fixed_label(ai["label"])}
        out["ai"] = ai
        out["aiNote"] = row["ai_note"]
        out["refused"] = len(_json(row["problems"]) or [])
    else:
        out["locked"] = {"line": LOCKED, "plans": ["gold", "platinum"], "href": "/plans"}
    return out


async def load(store, day: Optional[date], edition: Optional[str]) -> Optional[Dict[str, Any]]:
    async with store.pool.acquire() as conn:
        if day is not None and edition:
            row = await conn.fetchrow("SELECT * FROM world_briefs WHERE day = $1 AND edition = $2", day, edition)
        elif day is not None:
            row = await conn.fetchrow("SELECT * FROM world_briefs WHERE day = $1 ORDER BY built_at DESC LIMIT 1", day)
        else:
            row = await conn.fetchrow("SELECT * FROM world_briefs ORDER BY day DESC, (edition = 'evening') DESC LIMIT 1")
        past = [{"day": r["day"].isoformat(), "edition": r["edition"], "editionName": B.EDITION_NAME[r["edition"]], "dayKind": r["day_kind"],
                 "builtAt": r["built_at"].isoformat(timespec="seconds")}
                for r in await conn.fetch("SELECT day, edition, day_kind, built_at FROM world_briefs ORDER BY day DESC, (edition = 'evening') DESC LIMIT $1",
                                          PAST_LIMIT)]
    if row is None:
        return None
    return {"row": dict(row), "past": past}


@router.get("/brief")
async def world_brief(request: Request) -> Response:
    ctx = await _gate(request)
    q = request.query_params
    raw_day = (q.get("date") or "").strip() or None
    edition = (q.get("edition") or "").strip() or None
    if edition and edition not in B.EDITIONS:
        raise fail(400, "bad_edition", "The edition is morning or evening.")
    try:
        day = date.fromisoformat(raw_day) if raw_day else None
    except ValueError:
        raise fail(400, "bad_date", "Dates are written YYYY-MM-DD.") from None
    store = request.app.state.store
    full = full_for(ctx)
    key = None
    try:
        gen = int(await store.redis.get(B.GEN_KEY) or 0)
        key = f"world:brief:v1:{gen}:{'full' if full else 'head'}:{raw_day or 'latest'}:{edition or 'any'}"
        cached = await store.redis.get(key)
    except Exception:
        cached = None
    if cached:
        return Response(content=cached if isinstance(cached, bytes) else str(cached).encode(), media_type="application/json", headers=HEADERS)
    got = await load(store, day, edition)
    if got is None:
        if day is not None:
            raise fail(404, "not_found", "No brief is stored for that day and edition.")
        body = jsonx.dumps({"empty": True, "why": ("No brief is stored yet: the world-brief job builds the first one at 07:50 IST (the morning "
                                                    "brief) or 20:30 IST (the evening wrap)."), "what": WHAT, "label": B.LABEL,
                             "disclaimer": B.DISCLAIMER, "past": [], "full": full})
    else:
        body = jsonx.dumps(shape(got["row"], got["past"], full))
    if key:
        try:
            await store.redis.set(key, body, ex=CACHE_SECONDS)
        except Exception:   # nosec B110 - served uncached
            pass
    return Response(content=body, media_type="application/json", headers=HEADERS)
