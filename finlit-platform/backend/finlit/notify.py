"""Launch-notification sign-ups from the website ("Coming soon: get notified")."""

from __future__ import annotations

import csv
import io
from typing import Optional

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from .auth import crypto
from .auth.routes import NO_STORE, admin_ctx, fail, limit, pre_session_guard, secure_ctx
from .auth.service import current
from .security import client_ip

router = APIRouter(prefix="/api")


class NotifyIn(BaseModel):
    email: str = Field(max_length=254)
    source: str = Field(default="home", max_length=24, pattern=r"^[a-z0-9_-]*$")
    website: Optional[str] = Field(default=None, max_length=100)   # hidden field: only bots fill it in


@router.post("/notify", status_code=202)
async def notify(request: Request, body: NotifyIn):
    """Always answers the same way, so nobody can use this to find out who has signed up."""
    ip = client_ip(request.scope, request.app.state.settings.client_ip_header)
    await limit(request, "notify-ip", ip, 8, 3600)
    email = crypto.normalise_email(body.email)
    if not email:
        raise fail(422, "invalid_email", "Please enter a valid email address.")
    if not body.website:
        async with request.app.state.store.pool.acquire() as conn:
            await conn.execute("INSERT INTO notify_signups (email, source) VALUES ($1, $2) ON CONFLICT (email) DO NOTHING", email, body.source or "home")
    return Response(content='{"status":"ok"}', status_code=202, media_type="application/json", headers=NO_STORE)


class PlanNoticeIn(BaseModel):
    """"Notify me" on a locked part (task #961, fix 4). A signed-in member sends no address: the account's own is used."""
    plan: str = Field(pattern=r"^(mfetf|equity|combined|gold|platinum)$")
    email: Optional[str] = Field(default=None, max_length=254)
    feature: str = Field(default="", max_length=120)
    page: str = Field(default="", max_length=200, pattern=r"^(/[^?#\s]*)?$")
    website: Optional[str] = Field(default=None, max_length=100)   # hidden field: only bots fill it in


@router.post("/notify/plan", status_code=202)
async def notify_plan(request: Request, body: PlanNoticeIn):
    """One email when the plan opens. The same answer for a new address and a repeated one, so it never says who has signed up."""
    pre_session_guard(request)
    ctx = await current(request)
    if ctx.authed:
        await secure_ctx(request)          # a member's request must come from our pages (Origin and CSRF token)
    await limit(request, "notify-ip", client_ip(request.scope, request.app.state.settings.client_ip_header), 8, 3600)
    email = crypto.normalise_email(body.email or (ctx.email if ctx.authed else "") or "")
    if not email:
        raise fail(422, "invalid_email", "Please enter a valid email address.")
    if not body.website:
        async with request.app.state.store.pool.acquire() as conn:
            await conn.execute("INSERT INTO plan_notices (email, plan, feature, page, user_id) VALUES ($1, $2, $3, $4, $5) ON CONFLICT (email, plan) DO NOTHING",
                               email, body.plan, body.feature.strip(), body.page, ctx.user_id if ctx.authed and email == crypto.normalise_email(ctx.email or "") else None)
    return Response(content='{"status":"ok"}', status_code=202, media_type="application/json", headers=NO_STORE)


@router.get("/admin/notify/plans")
async def plan_notice_list(request: Request, _ctx=Depends(admin_ctx)):
    """Who asked to hear about which plan, newest first, as a CSV file for the one launch email."""
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT email, plan, feature, page, created_at FROM plan_notices ORDER BY created_at DESC LIMIT 20000")
    buf = io.StringIO()
    w = csv.writer(buf); w.writerow(["email", "plan", "feature", "page", "asked"])
    for r in rows:
        w.writerow([_cell(r["email"]), r["plan"], _cell(r["feature"]), _cell(r["page"]), r["created_at"].isoformat()])
    return Response(content=buf.getvalue(), media_type="text/csv", headers={**NO_STORE, "Content-Disposition": 'attachment; filename="finlit-plan-notices.csv"'})


def _cell(v: str) -> str:
    """A cell a spreadsheet never runs as a formula."""
    return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


@router.get("/admin/notify")
async def notify_list(request: Request, format: str = "json", _ctx=Depends(admin_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT email, source, created_at FROM notify_signups ORDER BY created_at DESC LIMIT 5000")
        total = await conn.fetchval("SELECT count(*) FROM notify_signups")
    if format == "csv":
        buf = io.StringIO()
        w = csv.writer(buf); w.writerow(["email", "source", "signed_up"])
        for r in rows:
            w.writerow([r["email"], r["source"], r["created_at"].isoformat()])
        return Response(content=buf.getvalue(), media_type="text/csv", headers={**NO_STORE, "Content-Disposition": 'attachment; filename="finlit-notify-list.csv"'})
    import json
    return Response(content=json.dumps({"total": total, "items": [{"email": r["email"], "source": r["source"], "at": r["created_at"].isoformat()} for r in rows[:200]]}),
                    media_type="application/json", headers=NO_STORE)
