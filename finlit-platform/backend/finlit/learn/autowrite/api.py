"""Task #862 (A3-auto, step c): GET /api/admin/learn/deep-auto, the Console panel's data (administrators only, never cached).

The switch (deep_auto_publish, off until the shadow numbers pass), the queue (the next docs the pipeline may write, and the ranks the A3 sessions
hold), each doc's latest version (written, held with its reasons, published, superseded) and the shadow scores (store.summary)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response

from ... import jsonx
from ...auth.routes import Ctx, admin_ctx
from . import store

admin = APIRouter(prefix="/api/admin/learn")


@admin.get("/deep-auto")
async def deep_auto(request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    async with request.app.state.store.pool.acquire() as conn:
        try:
            body = await store.summary(conn)
        except Exception:          # noqa: BLE001 - before migration 322 the table is not there yet: say so
            body = {"switch": False, "queue": None, "docs": [], "shadow": None, "counts": {}, "note": "not set up (migration 322)"}
    return Response(content=jsonx.dumps(body), media_type="application/json", headers={"Cache-Control": "no-store"})
