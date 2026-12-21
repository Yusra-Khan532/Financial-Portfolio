"""GET /api/me/brief (task #831, D10): the signed-in member's own morning briefs, newest first (the last 7). Personal: never cached publicly."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..auth.routes import NO_STORE, Ctx, user_ctx

router = APIRouter()
NOTE = ("Your morning brief describes what was filed and published about the companies you hold and follow, each with its figure and source. "
        "It is not a recommendation. Information only, not investment advice.")


@router.get("/api/me/brief")
async def mine(request: Request, days: int = Query(7, ge=1, le=30), ctx: Ctx = Depends(user_ctx)) -> JSONResponse:
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT day, since, items, counts, created_at FROM member_brief WHERE user_id = $1 ORDER BY day DESC LIMIT $2",
                                ctx.user_id, days)
        prefs = await conn.fetchval("SELECT prefs FROM user_state WHERE user_id = $1", ctx.user_id)
    p = json.loads(prefs) if isinstance(prefs, str) else (prefs or {})
    briefs = [{"day": r["day"].isoformat(), "since": r["since"].isoformat(), "createdAt": r["created_at"].isoformat(),
               "lines": json.loads(r["items"]) if isinstance(r["items"], str) else r["items"],
               "counts": json.loads(r["counts"]) if isinstance(r["counts"], str) else r["counts"]} for r in rows]
    return JSONResponse({"briefs": briefs, "on": p.get("morningBrief") is not False, "note": NOTE}, headers=dict(NO_STORE))
