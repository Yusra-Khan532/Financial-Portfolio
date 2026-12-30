"""The payment addresses (docs/PAYMENTS.md).

    GET  /api/billing/status                 may this account pay, in which mode, and the prices when it may
    POST /api/me/billing/orders              {plan}: the order the page then pays
    GET  /api/me/billing/orders/{ref}        one order; still open, the gateway is asked (at most every few seconds)
    POST /api/me/billing/orders/{ref}/verify what the page got back from the gateway: signature checked, then the gateway asked
    GET  /api/me/billing                     the member's payments and receipts; POST .../cancel and .../resume: will not renew, and back
    POST /api/billing/return                 where the bank's page sends the browser after a card payment
    POST /api/billing/webhook                the gateway's own messages, signed
    GET  /api/admin/billing, POST /api/admin/billing/{ref}/refund, /check, /reviewed      Console > Payments
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from typing import Any, Dict, Literal, Optional
from urllib.parse import parse_qs

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict, Field

from ..auth.entitlements import plan_key
from ..auth.routes import NO_STORE, Ctx, admin_ctx, fail, ip_of, limit, secure_ctx, user_ctx
from ..auth.service import audit, current
from . import prices, service
from .conf import conf, open_to, switched_on
from .gateway import Gateway, GatewayError, hook_signature_ok, payment_signature_ok

log = logging.getLogger("finlit.billing")
router = APIRouter()
REF = re.compile(r"^FL-[2-9A-HJ-NP-Z]{10}$")
MAX_BODY = 256 * 1024


def _json(body: Any, status: int = 200) -> Response:
    return Response(content=json.dumps(body), media_type="application/json", headers=NO_STORE, status_code=status)


def _iso(d) -> Optional[str]:
    return d.isoformat() if d else None


def _busy(e: GatewayError):
    return fail(502 if e.sure else 503, "gateway", "The payment could not be started just now. No money was taken. Please try again in a few minutes.")


def _prices(request: Request) -> Dict[str, int]:
    try:
        return prices.yearly(request.app.state.settings.frontend_dist)
    except Exception:
        log.exception("the plan prices could not be read; nothing can be sold")
        raise fail(503, "no_prices", "The plan prices could not be read just now. Please try again in a few minutes.") from None


def order_view(o: Any) -> Dict[str, Any]:
    return {"ref": o["ref"], "plan": o["plan"], "planName": o["plan_name"], "amountPaise": o["amount_paise"], "status": o["status"], "method": o["method"],
            "started": bool(o["kind"]) and o["ended_at"] is None, "from": _iso(o["period_start"]), "to": _iso(o["period_end"]), "receiptNo": o["receipt_no"],
            "paidAt": _iso(o["paid_at"]), "createdAt": _iso(o["created_at"]), "refundedPaise": o["refunded_paise"], "error": o["last_error"] if o["status"] == "created" else None,
            "checking": bool(o["review"]) and not o["kind"], "test": o["mode"] == "test", "cancelled": o["cancelled_at"] is not None}


async def may_pay(request: Request, ctx: Ctx = Depends(secure_ctx)) -> Ctx:
    if not await open_to(request.app.state.store.pool, ctx, conf()):
        raise fail(404, "not_open", "Paid plans are not on sale yet.")
    return ctx


async def _own(request: Request, ctx: Ctx, ref: str) -> Any:
    async with request.app.state.store.pool.acquire() as conn:
        o = await conn.fetchrow("SELECT * FROM billing_orders WHERE ref = $1 AND user_id = $2", ref, ctx.user_id) if REF.match(ref) else None
    if o is None:
        raise fail(404, "not_found", "There is no such payment on your account.")
    return o


# ------------------------------------------------------------------------------------------------------------------ paying
@router.get("/api/billing/status")
async def status(request: Request):
    ctx, c = await current(request), conf()
    if not await open_to(request.app.state.store.pool, ctx, c):
        return _json({"open": False})
    return _json({"open": True, "mode": c.mode, "keyId": c.key_id, "prices": _prices(request)})


class OrderIn(BaseModel):
    model_config = ConfigDict(extra="forbid")      # an amount sent by the browser is refused, not ignored
    plan: Literal["mfetf", "equity", "combined", "gold", "platinum"]


@router.post("/api/me/billing/orders", status_code=201)
async def create(request: Request, body: OrderIn, ctx: Ctx = Depends(may_pay)):
    await limit(request, "bill_order", ctx.user_id, 12, 3600)
    c, pool = conf(), request.app.state.store.pool
    amount = _prices(request)[body.plan] * 100
    try:
        o = await service.new_order(pool, c, ctx.user_id, body.plan, amount)
    except service.Refused as r:
        raise fail(409, r.code, r.detail) from None
    except GatewayError as e:
        raise _busy(e) from None
    async with pool.acquire() as conn:
        u = await conn.fetchrow("SELECT plan, plan_until, mobile FROM users WHERE id = $1", ctx.user_id)
    await audit(pool, ctx.user_id, "payment_started", o["ref"], ip_of(request), plan=body.plan, amount=amount, mode=c.mode)
    kind = service.decide(u["plan"], u["plan_until"], body.plan, service.now())
    return _json({**order_view(o), "gatewayOrderId": o["gateway_order_id"], "keyId": c.key_id, "kind": kind, "email": ctx.email, "mobile": u["mobile"],
                  "havePlan": plan_key(u["plan"]) if kind != "new" else None, "haveUntil": _iso(u["plan_until"]) if kind != "new" else None}, 201)


@router.get("/api/me/billing/orders/{ref}")
async def one(request: Request, ref: str, ctx: Ctx = Depends(user_ctx)):
    o, c, pool = await _own(request, ctx, ref), conf(), request.app.state.store.pool
    if o["status"] == "created" and o["mode"] == c.mode:
        async with pool.acquire() as conn:          # one look at the gateway every 4 seconds for an order, however many tabs ask
            due = await conn.fetchval("UPDATE billing_orders SET checked_at = now() WHERE id = $1 AND (checked_at IS NULL OR checked_at < now() - interval '4 seconds') RETURNING 1", o["id"])
        if due:
            try:
                await service.check(request.app, c, o)
            except GatewayError:
                pass                                # still open: the page asks again, and the webhook also tells
            o = await _own(request, ctx, ref)
    return _json(order_view(o))


class VerifyIn(BaseModel):
    paymentId: str = Field(pattern=r"^pay_[A-Za-z0-9]{6,40}$")
    signature: str = Field(pattern=r"^[0-9a-f]{64}$")


@router.post("/api/me/billing/orders/{ref}/verify")
async def verify(request: Request, ref: str, body: VerifyIn, ctx: Ctx = Depends(secure_ctx)):
    await limit(request, "bill_verify", ctx.user_id, 60, 3600)
    o, c = await _own(request, ctx, ref), conf()
    if o["mode"] != c.mode or not payment_signature_ok(c, o["gateway_order_id"], body.paymentId, body.signature):
        raise fail(400, "bad_signature", "This payment could not be confirmed. If money was taken, it will show here within a few minutes.")
    try:                                            # the signature says who sent it; the gateway says whether the money is there, and how much
        await service.settle(request.app, c, o["gateway_order_id"], await Gateway(c).payment(body.paymentId))
    except GatewayError:
        pass
    return _json(order_view(await _own(request, ctx, ref)))


@router.post("/api/billing/return", include_in_schema=False)
async def came_back(request: Request, order: str = Query("", max_length=20)):
    """The bank's page posts the browser here (another site, so no session cookie comes with it). Nothing in the post is believed without its signature; the
    order's own page then shows how it went."""
    c, ref = conf(), order if REF.match(order) else ""
    raw = await request.body() if int(request.headers.get("content-length") or 0) <= MAX_BODY else b""
    form = {k: v[0] for k, v in parse_qs(raw.decode("utf-8", "replace")).items()}
    pid, sig = form.get("razorpay_payment_id", ""), form.get("razorpay_signature", "")
    if ref and c.mode and re.fullmatch(r"pay_[A-Za-z0-9]{6,40}", pid):
        async with request.app.state.store.pool.acquire() as conn:
            gid = await conn.fetchval("SELECT gateway_order_id FROM billing_orders WHERE ref = $1 AND mode = $2", ref, c.mode)
        if gid and payment_signature_ok(c, gid, pid, sig):
            try:
                await service.settle(request.app, c, gid, await Gateway(c).payment(pid))
            except GatewayError:
                pass
    return RedirectResponse(f"/checkout?order={ref}&back=1" if ref else "/account/billing", status_code=303, headers=NO_STORE)


@router.post("/api/billing/webhook", include_in_schema=False)
async def webhook(request: Request):
    c = conf()
    if not c.mode:
        raise fail(503, "not_configured", "Payments are not set up on this server.")
    raw = await request.body()
    if len(raw) > MAX_BODY or not hook_signature_ok(c.hook_secrets, raw, request.headers.get("x-razorpay-signature", "")):
        raise fail(401, "bad_signature", "The webhook signature does not match.")
    try:
        ev = json.loads(raw)
    except ValueError:
        ev = None
    if not isinstance(ev, dict):
        raise fail(422, "bad_json", "The webhook body is not JSON.")
    eid = request.headers.get("x-razorpay-event-id", "")[:100] or hashlib.sha256(raw).hexdigest()
    return _json({"ok": True, "done": await service.handle_event(request.app, c, eid, ev)})


# ------------------------------------------------------------------------------------------------------------------ the member's own payments
@router.get("/api/me/billing")
async def mine(request: Request, ctx: Ctx = Depends(user_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM billing_orders WHERE user_id = $1 AND status <> 'created' ORDER BY paid_at DESC LIMIT 50", ctx.user_id)
        u = await conn.fetchrow("SELECT plan, plan_until FROM users WHERE id = $1", ctx.user_id)
    live = next((o for o in rows if o["kind"] and not o["ended_at"] and o["period_end"] == u["plan_until"] and o["period_end"] > service.now()), None)
    return _json({"payments": [{**order_view(o), "receipt": service.receipt_of(o)} for o in rows], "renewDays": service.RENEW_DAYS,
                  "current": {"ref": live["ref"], "plan": live["plan"], "planName": live["plan_name"], "until": _iso(live["period_end"]),
                              "cancelled": live["cancelled_at"] is not None} if live else None})


async def _set_cancelled(request: Request, ctx: Ctx, on: bool) -> Response:
    pool = request.app.state.store.pool
    async with pool.acquire() as conn:
        ref = await conn.fetchval("UPDATE billing_orders o SET cancelled_at = CASE WHEN $2 THEN now() END, updated_at = now() FROM users u WHERE u.id = $1 AND o.user_id = u.id "
                                  "AND o.kind IS NOT NULL AND o.ended_at IS NULL AND o.period_end = u.plan_until AND o.period_end > now() RETURNING o.ref", ctx.user_id, on)
    if ref is None:
        raise fail(409, "nothing_to_cancel", "There is no paid plan running on your account.")
    await audit(pool, ctx.user_id, "plan_cancelled" if on else "plan_cancel_undone", ref, ip_of(request))
    return await mine(request, ctx)


@router.post("/api/me/billing/cancel")
async def cancel(request: Request, ctx: Ctx = Depends(secure_ctx)):
    return await _set_cancelled(request, ctx, True)


@router.post("/api/me/billing/resume")
async def resume(request: Request, ctx: Ctx = Depends(secure_ctx)):
    return await _set_cancelled(request, ctx, False)


# ------------------------------------------------------------------------------------------------------------------ Console > Payments
@router.get("/api/admin/billing")
async def admin_list(request: Request, show: Literal["all", "review", "paid", "open"] = "all", q: str = Query("", max_length=80), ctx: Ctx = Depends(admin_ctx)):
    c, pool = conf(), request.app.state.store.pool
    where = {"all": "true", "review": "o.review IS NOT NULL", "paid": "o.status <> 'created'", "open": "o.status = 'created'"}[show]
    async with pool.acquire() as conn:
        rows = await conn.fetch(f"SELECT o.*, (SELECT json_agg(json_build_object('amountPaise', r.amount_paise, 'reason', r.reason, 'status', r.status, 'note', r.note, 'by', r.asked_by, "  # nosec B608 - `where` is one of four fixed texts
                                f"'at', r.created_at) ORDER BY r.id) FROM billing_refunds r WHERE r.order_id = o.id) AS refunds FROM billing_orders o WHERE {where} "
                                "AND ($1 = '' OR lower(o.email) LIKE '%' || $1 || '%' OR lower(o.ref) = $1 OR lower(o.receipt_no) = $1 OR lower(o.payment_id) = $1) ORDER BY o.id DESC LIMIT 100", q.strip().lower())
        sums = await conn.fetch("SELECT mode, count(*) FILTER (WHERE status <> 'created') AS paid, COALESCE(sum(amount_paise) FILTER (WHERE status <> 'created'), 0) AS taken, "
                                "COALESCE(sum(refunded_paise), 0) AS back, count(*) FILTER (WHERE review IS NOT NULL) AS review FROM billing_orders GROUP BY mode")
        last = await conn.fetchrow("SELECT event, result, received_at FROM billing_events ORDER BY received_at DESC LIMIT 1")
    return _json({"mode": c.mode, "missing": c.missing(), "switch": await switched_on(pool), "reasons": service.REASONS,
                  "totals": {s["mode"]: {"paid": s["paid"], "takenPaise": int(s["taken"]), "refundedPaise": int(s["back"]), "review": s["review"]} for s in sums},
                  "lastEvent": {"event": last["event"], "result": last["result"], "at": _iso(last["received_at"])} if last else None,
                  "orders": [{**order_view(o), "email": o["email"], "review": o["review"], "note": o["last_error"], "kind": o["kind"], "paymentId": o["payment_id"],
                              "ended": o["ended_at"] is not None, "refunds": json.loads(o["refunds"]) if o["refunds"] else []} for o in rows]})


class RefundIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: Literal["duplicate", "billing_error", "technical", "law"]
    amountPaise: Optional[int] = Field(default=None, ge=100, le=100_000_000)     # empty: all that is left
    note: str = Field(default="", max_length=300)
    endPlan: bool = False


@router.post("/api/admin/billing/{ref}/refund")
async def admin_refund(request: Request, ref: str, body: RefundIn, ctx: Ctx = Depends(admin_ctx)):
    try:
        return _json(await service.refund(request.app, conf(), ref, body.amountPaise, body.reason, body.note.strip(), body.endPlan, ctx.email or ""))
    except service.Refused as r:
        raise fail(409, r.code, r.detail) from None
    except GatewayError:
        raise fail(503, "no_answer", "The payment service did not answer, so it is not known whether the refund was made. Press Refund again: it is never paid twice.") from None


@router.post("/api/admin/billing/{ref}/check")
async def admin_check(request: Request, ref: str, ctx: Ctx = Depends(admin_ctx)):
    c = conf()
    async with request.app.state.store.pool.acquire() as conn:
        o = await conn.fetchrow("SELECT * FROM billing_orders WHERE ref = $1", ref)
    if o is None or o["mode"] != c.mode:
        raise fail(404, "not_found", "There is no such order in this mode.")
    try:
        return _json({"result": await service.check(request.app, c, o)})
    except GatewayError as e:
        raise fail(503, "gateway", e.why) from None


@router.post("/api/admin/billing/{ref}/reviewed")
async def admin_reviewed(request: Request, ref: str, ctx: Ctx = Depends(admin_ctx)):
    pool = request.app.state.store.pool
    async with pool.acquire() as conn:
        was = await conn.fetchval("WITH old AS (SELECT id, review FROM billing_orders WHERE ref = $1 FOR UPDATE) UPDATE billing_orders o SET review = NULL, updated_at = now() "
                                  "FROM old WHERE o.id = old.id AND old.review IS NOT NULL RETURNING old.review", ref)
    if was is None:
        raise fail(404, "not_found", "This payment is not waiting for a check.")
    await audit(pool, ctx.user_id, "payment_reviewed", ref, ip_of(request), was=was)
    return _json({"status": "saved"})
