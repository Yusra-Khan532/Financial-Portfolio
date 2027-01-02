"""The team's side of the new Alerts (task #958), for administrators signed in with the authenticator code. The two pages are /admin/alerts-news and
/admin/community; nothing on the site links to them.

  GET  /api/admin/alerts2/news?show=waiting|late|approved|rejected&before=    the review list, and how the sorting does
  POST /api/admin/alerts2/news/{id}                                           {"approve": true, "kind", "headline"} or {"approve": false}
  GET  /api/admin/alerts2/community?show=waiting|posted|missed&before=        the texts for the WhatsApp Community
  POST /api/admin/alerts2/community/{id}                                      {"posted": true}, or false to take it back
  GET  /api/admin/alerts2/settings                                            every setting with its value and what it is, and who may look before the feature opens
  PUT  /api/admin/alerts2/settings/{name}                                     {"value": ...}
  POST /api/admin/alerts2/testers    DELETE /api/admin/alerts2/testers/{id}   a member who may look before the feature opens
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import jsonx
from ..auth.routes import NO_STORE, Ctx, admin_ctx, audit, fail, ip_of
from . import community, meta, news, newskinds, options
from . import service as svc

router = APIRouter(prefix="/api/admin/alerts2")


def answer(body: Any) -> Response:
    return Response(jsonx.dumps(body), media_type="application/json", headers=NO_STORE)


class NewsDecision(BaseModel):
    approve: bool
    kind: Optional[str] = Field(default=None, max_length=20)
    headline: Optional[str] = Field(default=None, max_length=300)


class SettingIn(BaseModel):
    value: Any


class TesterIn(BaseModel):
    email: str = Field(max_length=254)


@router.get("/news")
async def get_news(request: Request, show: Literal["waiting", "late", "approved", "rejected"] = Query("waiting"), before: Optional[int] = Query(None, ge=1), ctx: Ctx = Depends(admin_ctx)):
    now = datetime.now(timezone.utc)
    async with request.app.state.store.pool.acquire() as conn:
        opts = await options.read(conn)
        return answer({**await news.listing(conn, show, now, before), "counts": await news.counts(conn, now), "kinds": newskinds.KINDS, "review": opts["news_review"]})


@router.post("/news/{nid}")
async def decide_news(request: Request, nid: int, body: NewsDecision, ctx: Ctx = Depends(admin_ctx)):
    pool = request.app.state.store.pool
    async with pool.acquire() as conn:
        by = await conn.fetchval("SELECT email FROM users WHERE id = $1", ctx.user_id)
        try:
            out = await news.decide(conn, nid, body.approve, body.kind, body.headline, by, datetime.now(timezone.utc))
        except LookupError:
            raise fail(404, "not_found") from None
        except news.Refused as e:
            raise fail(409, "not_taken", str(e)) from None
    await audit(pool, ctx.user_id, "alerts_news_" + out["review"], str(nid), ip_of(request), kind=out["kind"])
    return answer(out)


class PostedIn(BaseModel):
    posted: bool


@router.get("/community")
async def get_posts(request: Request, show: Literal["waiting", "posted", "missed"] = Query("waiting"), before: Optional[int] = Query(None, ge=1), ctx: Ctx = Depends(admin_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        return answer({**await community.listing(conn, show, datetime.now(timezone.utc), before), "invite": (await options.read(conn))["community_invite"] or None})


@router.post("/community/{pid}")
async def mark_post(request: Request, pid: int, body: PostedIn, ctx: Ctx = Depends(admin_ctx)):
    pool = request.app.state.store.pool
    async with pool.acquire() as conn:
        by = await conn.fetchval("SELECT email FROM users WHERE id = $1", ctx.user_id)
        try:
            out = await community.mark(conn, pid, body.posted, by, datetime.now(timezone.utc))
        except LookupError:
            raise fail(404, "not_found") from None
    await audit(pool, ctx.user_id, "alerts_community_posted" if body.posted else "alerts_community_not_posted", str(pid), ip_of(request))
    return answer(out)


@router.get("/settings")
async def get_settings(request: Request, ctx: Ctx = Depends(admin_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        now = await options.read(conn)
        testers = await conn.fetch("SELECT u.id, u.email FROM alert_testers t JOIN users u ON u.id = t.user_id ORDER BY u.email")
        on = await conn.fetchval("SELECT coalesce((SELECT enabled FROM feature_flags WHERE name = 'alerts_v2'), false)")
        wa = {"ready": meta.sender() is not None, "numbers": await conn.fetchval("SELECT count(*) FROM whatsapp_contacts WHERE confirmed_at IS NOT NULL AND stopped_at IS NULL"),
              "month": await conn.fetchval("SELECT count(*) FROM alert_messages WHERE sent_at >= $1", svc.month_start(svc.now_ist()))}
    return answer({"on": on, "whatsapp": {**wa, "cost": round(wa["month"] * now["whatsapp_message_cost"], 2) or None}, "settings": [{"name": k, "what": v[1], "value": now[k], "start": v[0]} for k, v in options.OPTIONS.items()], "testers": [{"id": str(t["id"]), "email": t["email"]} for t in testers]})


@router.put("/settings/{name}")
async def put_setting(request: Request, name: str, body: SettingIn, ctx: Ctx = Depends(admin_ctx)):
    pool = request.app.state.store.pool
    async with pool.acquire() as conn:
        by = await conn.fetchval("SELECT email FROM users WHERE id = $1", ctx.user_id)
        try:
            await options.put(conn, name, body.value, by)
        except ValueError:
            raise fail(400, "not_a_value", "That value does not fit this setting.") from None
    await audit(pool, ctx.user_id, "alerts_setting", name, ip_of(request))
    return answer({"name": name, "value": body.value})


@router.post("/testers")
async def add_tester(request: Request, body: TesterIn, ctx: Ctx = Depends(admin_ctx)):
    pool = request.app.state.store.pool
    async with pool.acquire() as conn:
        uid = await conn.fetchval("SELECT id FROM users WHERE lower(email) = lower($1) AND status = 'active'", body.email.strip())
        if uid is None:
            raise fail(404, "unknown_member", "There is no active member with that email.")
        await conn.execute("INSERT INTO alert_testers (user_id, added_by) VALUES ($1, $2) ON CONFLICT DO NOTHING", uid, str(ctx.user_id))
    await audit(pool, ctx.user_id, "alerts_tester_added", str(uid), ip_of(request))
    return answer({"id": str(uid), "email": body.email.strip().lower()})


@router.delete("/testers/{uid}")
async def drop_tester(request: Request, uid: UUID, ctx: Ctx = Depends(admin_ctx)):
    pool = request.app.state.store.pool
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM alert_testers WHERE user_id = $1", uid)
    await audit(pool, ctx.user_id, "alerts_tester_removed", str(uid), ip_of(request))
    return answer({"id": str(uid)})
