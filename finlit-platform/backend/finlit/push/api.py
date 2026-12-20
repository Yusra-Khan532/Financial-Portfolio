"""Web push routes (task #854, FinLit AI plan D15). Every route but the key is the signed-in member's own; changes need the site's Origin and CSRF.

GET    /api/push/key               whether web push is switched on, and the server's public key the browser subscribes with (the same for everyone)
GET    /api/push/devices           the member's devices: what each gets, when it last received one, and whether it was dropped
POST   /api/push/subscribe         {endpoint, keys: {p256dh, auth}, kinds?, label?}: this browser (only a browser push service's address is taken)
PATCH  /api/push/devices/{id}      {kinds}: what this device gets ("alerts", "reminders")
POST   /api/push/unsubscribe       {endpoint}: this browser stops (the row is kept, marked off, never sent to again)
POST   /api/push/test              one test notification to the member's devices now (at most 3 in 10 minutes)
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import jsonx
from ..auth.routes import NO_STORE, Ctx, fail, limit, secure_ctx
from . import webpush

router = APIRouter()
KINDS = ("alerts", "reminders")
MAX_DEVICES = 10
OFF_NOTE = "Notifications on this device are not switched on yet: the team sets them up on the server."


def _json(body) -> Response:
    return Response(jsonx.dumps(body), media_type="application/json", headers=NO_STORE)


class Keys(BaseModel):
    p256dh: str = Field(min_length=20, max_length=200)
    auth: str = Field(min_length=10, max_length=100)


class SubIn(BaseModel):
    endpoint: str = Field(min_length=10, max_length=1000)
    keys: Keys
    kinds: Optional[List[str]] = None
    label: str = Field(default="", max_length=80)


class KindsIn(BaseModel):
    kinds: List[str] = Field(max_length=len(KINDS))


class EndpointIn(BaseModel):
    endpoint: str = Field(min_length=10, max_length=1000)


def _kinds(raw: Optional[List[str]]) -> List[str]:
    if raw is None:
        return list(KINDS)
    bad = [k for k in raw if k not in KINDS]
    if bad:
        raise fail(422, "bad_kind", "A device can get alerts and reminders only.")
    return [k for k in KINDS if k in raw]


def _keys_ok(p256dh: str, auth: str) -> bool:
    try:
        pub, sec = webpush.unb64u(p256dh), webpush.unb64u(auth)
    except Exception:
        return False
    return len(pub) == 65 and pub[0] == 4 and len(sec) == 16


def ref(endpoint: str) -> str:
    """A short name of a browser's address the page compares with its own (the address itself is not sent back)."""
    return hashlib.sha256(endpoint.encode()).hexdigest()[:16]


def _device(r) -> dict:
    host = (r["endpoint"].split("/")[2] if r["endpoint"].count("/") >= 2 else "")
    return {"id": r["id"], "ref": ref(r["endpoint"]), "label": r["label"], "service": host, "kinds": list(r["kinds"] or []), "since": r["created_at"].isoformat(),
            "lastSent": r["last_ok_at"].isoformat() if r["last_ok_at"] else None, "on": r["gone_at"] is None,
            "note": r["last_detail"] if r["gone_at"] is not None else None}


@router.get("/api/push/key")
async def push_key():
    k = webpush.keys()
    return _json({"enabled": True, "publicKey": k[1]} if k else {"enabled": False, "note": OFF_NOTE})


@router.get("/api/push/devices")
async def devices(request: Request, ctx: Ctx = Depends(secure_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT id, endpoint, label, kinds, created_at, last_ok_at, gone_at, last_detail FROM push_subscriptions "
                                "WHERE user_id = $1 ORDER BY gone_at IS NOT NULL, created_at DESC LIMIT 30", ctx.user_id)
    return _json({"enabled": webpush.keys() is not None, "devices": [_device(r) for r in rows], "kinds": list(KINDS)})


@router.post("/api/push/subscribe")
async def subscribe(request: Request, body: SubIn, ctx: Ctx = Depends(secure_ctx)):
    await limit(request, "push-subscribe", ctx.user_id, 20, 3600)
    if webpush.keys() is None:
        raise fail(409, "push_off", OFF_NOTE)
    if not webpush.endpoint_ok(body.endpoint):
        raise fail(422, "bad_endpoint", "This browser's notification service is not one FinLit can send to.")
    if not _keys_ok(body.keys.p256dh, body.keys.auth):
        raise fail(422, "bad_keys", "This browser's notification keys could not be read. Try switching notifications off and on again.")
    kinds = _kinds(body.kinds)
    async with request.app.state.store.pool.acquire() as conn:
        n = await conn.fetchval("SELECT count(*) FROM push_subscriptions WHERE user_id = $1 AND gone_at IS NULL AND endpoint <> $2", ctx.user_id, body.endpoint)
        if n >= MAX_DEVICES:
            raise fail(409, "too_many_devices", f"Notifications are on for {MAX_DEVICES} devices already. Switch one off in Account first.")
        # the same browser signed in to another account moves to this one: a browser's address belongs to one member at a time
        r = await conn.fetchrow(
            "INSERT INTO push_subscriptions (user_id, endpoint, p256dh, auth, kinds, label) VALUES ($1, $2, $3, $4, $5, $6) "
            "ON CONFLICT (endpoint) DO UPDATE SET user_id = EXCLUDED.user_id, p256dh = EXCLUDED.p256dh, auth = EXCLUDED.auth, kinds = EXCLUDED.kinds, "
            "label = EXCLUDED.label, gone_at = NULL, fails = 0, last_detail = NULL "
            "RETURNING id, endpoint, label, kinds, created_at, last_ok_at, gone_at, last_detail",
            ctx.user_id, body.endpoint, body.keys.p256dh, body.keys.auth, kinds, body.label.strip())
    return _json({"device": _device(r)})


@router.patch("/api/push/devices/{device_id}")
async def set_kinds(request: Request, device_id: int, body: KindsIn, ctx: Ctx = Depends(secure_ctx)):
    kinds = _kinds(body.kinds)
    async with request.app.state.store.pool.acquire() as conn:
        r = await conn.fetchrow("UPDATE push_subscriptions SET kinds = $3 WHERE id = $1 AND user_id = $2 "
                                "RETURNING id, endpoint, label, kinds, created_at, last_ok_at, gone_at, last_detail", device_id, ctx.user_id, kinds)
    if not r:
        raise fail(404, "not_found", "No such device.")
    return _json({"device": _device(r)})


@router.post("/api/push/unsubscribe")
async def unsubscribe(request: Request, body: EndpointIn, ctx: Ctx = Depends(secure_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        n = await conn.execute("UPDATE push_subscriptions SET gone_at = now(), last_detail = 'switched off by the member' "
                               "WHERE endpoint = $1 AND user_id = $2 AND gone_at IS NULL", body.endpoint, ctx.user_id)
    return _json({"off": n.endswith(" 1")})


@router.post("/api/push/test")
async def test_push(request: Request, ctx: Ctx = Depends(secure_ctx)):
    await limit(request, "push-test", ctx.user_id, 3, 600)
    vkeys = webpush.keys()
    if vkeys is None:
        raise fail(409, "push_off", OFF_NOTE)
    async with request.app.state.store.pool.acquire() as conn:
        subs = [dict(r) for r in await conn.fetch("SELECT id, endpoint, p256dh, auth FROM push_subscriptions WHERE user_id = $1 AND gone_at IS NULL",
                                                  ctx.user_id)]
    if not subs:
        raise fail(409, "no_device", "Switch notifications on for this device first.")
    msg = webpush.payload("FinLit notifications are on", "This is how your alerts and reminders will look on this device.", "/account",
                          f"finlit-test-{int(datetime.now(timezone.utc).timestamp())}")
    import httpx
    sent, now = 0, datetime.now(timezone.utc)
    async with httpx.AsyncClient(timeout=10.0) as http:
        for s in subs:
            status, detail = await webpush.send(http, s, msg, vkeys)
            async with request.app.state.store.pool.acquire() as conn:
                if status in (200, 201, 202):
                    sent += 1
                    await conn.execute("UPDATE push_subscriptions SET last_ok_at = $2, fails = 0, last_detail = 'sent' WHERE id = $1", s["id"], now)
                elif status in (404, 410):
                    await conn.execute("UPDATE push_subscriptions SET gone_at = $2, last_detail = $3 WHERE id = $1", s["id"], now,
                                       f"{status}: the browser dropped this subscription")
                else:
                    await conn.execute("UPDATE push_subscriptions SET last_fail_at = $2, fails = fails + 1, last_detail = $3 WHERE id = $1",
                                       s["id"], now, f"{status}: {detail}"[:200])
    return _json({"devices": len(subs), "sent": sent})
