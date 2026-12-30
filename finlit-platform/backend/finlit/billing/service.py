"""What a payment does to a member's plan. Every way a payment can reach FinLit (the page, the gateway's return, the webhook, the page's later check)
ends in settle(), which is safe to run any number of times for the same payment, in any order.

The rules (docs/PAYMENTS.md): one payment buys one year. Nothing renews by itself, so nothing is ever charged that the member did not press Pay for.
A plan is started only by a payment the gateway itself says is captured, for the full amount, in rupees."""
from __future__ import annotations

import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Tuple

from ..auth.entitlements import KEY_RANK, plan_key
from ..auth.service import audit, forget_cached
from ..seo_pages import COMPANY
from .conf import Conf
from .gateway import Gateway, GatewayError
from .prices import NAMES

log = logging.getLogger("finlit.billing")
RENEW_DAYS = 60              # a plan can be paid for again in its last 60 days; the new year is added to the end of the old one
REUSE_MIN = 20               # the same member, plan and price within this time: the same order, not a second one
REASONS = {"duplicate": "Paid twice", "billing_error": "Billing error", "technical": "Technical failure on FinLit's side", "law": "Required by law"}
IST = timezone(timedelta(hours=5, minutes=30))
ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


class Refused(Exception):
    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code, self.detail = code, detail


def now() -> datetime:
    return datetime.now(timezone.utc)


def day(d: Optional[datetime]) -> str:
    if d is None:
        return ""
    d = d.astimezone(IST)
    return f"{d.day} {d:%B %Y}"


def rupees(paise: int) -> str:
    """₹ in the Indian style: ₹10,000 or ₹1,20,000.50."""
    whole, part = divmod(int(paise), 100)
    s = str(whole)
    head, tail = s[:-3], s[-3:]
    while head:
        tail, head = head[-2:] + "," + tail, head[:-2]
    return "₹" + tail + (f".{part:02d}" if part else "")


def decide(stored_plan: Optional[str], until: Optional[datetime], want: str, at: datetime) -> str:
    """What buying `want` would be for a member holding `stored_plan` until `until`: "new", "renew" or "upgrade". Refused when it would give them
    nothing, or take away something they have."""
    have = plan_key(stored_plan)
    if have == "free" or (until is not None and until <= at):
        return "new"
    if have == want:
        if until is None:
            raise Refused("already_included", "You already have this plan, with no end date.")
        if until - at > timedelta(days=RENEW_DAYS):
            raise Refused("already_included", f"You already have this plan until {day(until)}. You can renew it in its last {RENEW_DAYS} days.")
        return "renew"
    if KEY_RANK[have] > KEY_RANK[want] or (have == "combined" and want in ("mfetf", "equity")):
        raise Refused("already_included", "Your plan already includes this one.")
    if have in ("mfetf", "equity") and want in ("mfetf", "equity"):
        raise Refused("choose_combined", "This plan would replace the one you have. The Combined plan has both.")
    if until is None:
        raise Refused("ask_team", "The FinLit team gave you your plan with no end date. Please write to us before you change it, so you do not lose it.")
    return "upgrade"


async def standing(conn, user_id: str, lock: bool = False):
    q = "SELECT id, email, name, plan, plan_until FROM users WHERE id = $1"
    return await conn.fetchrow(f"{q} FOR UPDATE" if lock else q, user_id)


async def new_order(pool, c: Conf, user_id: str, plan: str, amount_paise: int) -> Any:
    """The order to pay: the open one for the same plan and price when there is one, else a new one made at the gateway."""
    async with pool.acquire() as conn:
        u = await standing(conn, user_id)
        decide(u["plan"], u["plan_until"], plan, now())
        old = await conn.fetchrow("SELECT * FROM billing_orders WHERE user_id = $1 AND plan = $2 AND amount_paise = $3 AND mode = $4 AND status = 'created' "
                                  "AND gateway_order_id IS NOT NULL AND created_at > now() - make_interval(mins => $5) ORDER BY id DESC LIMIT 1",
                                  user_id, plan, amount_paise, c.mode, REUSE_MIN)
    if old:
        return old
    ref = "FL-" + "".join(secrets.choice(ALPHABET) for _ in range(10))
    gid = await Gateway(c).create_order(ref, amount_paise, plan)     # no database connection is held while the gateway answers
    async with pool.acquire() as conn:
        return await conn.fetchrow("INSERT INTO billing_orders (ref, user_id, email, name, plan, plan_name, amount_paise, mode, gateway_order_id) "
                                   "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9) RETURNING *", ref, user_id, u["email"], u["name"], plan, NAMES[plan],
                                   amount_paise, c.mode, gid)


async def settle(app, c: Conf, gateway_order_id: str, pay: Dict[str, Any]) -> str:
    """One payment, as the gateway describes it, applied to its order. Returns what happened: paid, already, waiting, failed, review, unknown."""
    pool = app.state.store.pool
    pid, status = str(pay.get("id") or ""), pay.get("status")
    started = False
    async with pool.acquire() as conn, conn.transaction():
        o = await conn.fetchrow("SELECT * FROM billing_orders WHERE gateway_order_id = $1 AND mode = $2 FOR UPDATE", gateway_order_id, c.mode)
        if o is None or not pid or pay.get("order_id") != gateway_order_id:
            return "unknown"
        if o["status"] != "created":
            if o["payment_id"] != pid and status == "captured":          # money taken twice on one order: only the team can put that right
                await conn.execute("UPDATE billing_orders SET review = 'second_payment', last_error = $2, updated_at = now() WHERE id = $1", o["id"],
                                   f"A second payment, {pid[:40]}, was taken on this order. Refund it in the gateway's dashboard.")
                return "review"
            return "already"
        if status == "failed":
            await conn.execute("UPDATE billing_orders SET last_error = $2, updated_at = now() WHERE id = $1", o["id"],
                               str(pay.get("error_description") or "The payment did not go through.")[:300])
            return "failed"
        if status not in ("captured", "refunded"):
            return "waiting"
        method = str(pay.get("method") or "")[:20] or None
        paid = pay.get("amount")
        receipt = ("TEST-" if c.mode == "test" else "FLR-") + f"{now().astimezone(IST):%Y}-{await conn.fetchval('SELECT nextval($1::regclass)', 'billing_receipt_seq'):06d}"
        review, kind, start, end, u = None, None, None, None, None
        if paid != o["amount_paise"] or pay.get("currency") != "INR":
            review = "amount_mismatch"
        elif status == "refunded":
            review = "refunded_before_start"
        elif o["user_id"] is None:
            review = "account_deleted"
        else:
            u = await standing(conn, str(o["user_id"]), lock=True)
            try:
                kind = decide(u["plan"], u["plan_until"], o["plan"], now())
            except Refused as r:
                review = "duplicate" if plan_key(u["plan"]) == o["plan"] else r.code     # the plan is already there: this money bought nothing
        if kind:
            start = u["plan_until"] if kind == "renew" else now()
            end = await conn.fetchval("SELECT $1::timestamptz + interval '1 year'", start)
            await conn.execute("UPDATE users SET plan = $2, plan_until = $3 WHERE id = $1", u["id"], o["plan"], end)
            await conn.execute("UPDATE plan_requests SET status = 'granted', resolved_at = now() WHERE user_id = $1 AND status = 'open' AND plan = $2", u["id"], o["plan"])
            started = True
        await conn.execute("UPDATE billing_orders SET status = 'paid', payment_id = $2, method = $3, kind = $4, period_start = $5, period_end = $6, prev_plan = $7, "
                           "prev_until = $8, receipt_no = $9, review = $10, last_error = NULL, paid_at = now(), updated_at = now() WHERE id = $1",
                           o["id"], pid, method, kind, start, end, u["plan"] if kind else None, u["plan_until"] if kind else None, receipt, review)
    if o["user_id"]:
        await forget_cached(app, str(o["user_id"]))
    await audit(pool, str(o["user_id"]) if o["user_id"] else None, "payment_received", o["ref"], plan=o["plan"], amount=o["amount_paise"], mode=c.mode, review=review)
    if review:
        log.error("payment %s needs the team: %s", o["ref"], review)
    await send_receipt(app, o["ref"])
    return "paid" if started else "review"


async def check(app, c: Conf, o: Any) -> str:
    """Ask the gateway how an order went, and settle it. Asked by the order's own id from the database, never by an id a browser sent."""
    items = await Gateway(c).order_payments(o["gateway_order_id"])
    best = next((p for s in ("captured", "refunded", "authorized") for p in items if p.get("status") == s), None) or (items[0] if items else None)
    return await settle(app, c, o["gateway_order_id"], best) if best else "waiting"


# ------------------------------------------------------------------------------------------------------------------ receipts

def receipt_of(o: Any) -> Dict[str, Any]:
    """The receipt, as the page and the email show it. No tax line but this: the company is not registered for GST, so none is charged."""
    return {"receiptNo": o["receipt_no"], "ref": o["ref"], "paidAt": o["paid_at"].isoformat() if o["paid_at"] else None, "name": o["name"], "email": o["email"],
            "planName": o["plan_name"], "amountPaise": o["amount_paise"], "method": o["method"], "paymentId": o["payment_id"],
            "from": o["period_start"].isoformat() if o["period_start"] else None, "to": o["period_end"].isoformat() if o["period_end"] else None,
            "refundedPaise": o["refunded_paise"], "test": o["mode"] == "test", "company": COMPANY}


def receipt_mail(o: Any, site: str) -> Tuple[str, str]:
    test = "TEST PAYMENT: no real money was taken.\n\n" if o["mode"] == "test" else ""
    if o["kind"]:
        what = f"Your {o['plan_name']} plan runs from {day(o['period_start'])} to {day(o['period_end'])}. It does not renew by itself."
    else:
        what = "This payment did not start a plan. The FinLit team is checking it and will write to you."
    how = {"card": "Card", "upi": "UPI"}.get(o["method"] or "", (o["method"] or "").title())
    return ((f"[Test] " if o["mode"] == "test" else "") + f"Your FinLit payment receipt {o['receipt_no']}",
            f"Hello{' ' + o['name'] if o['name'] else ''},\n\n{test}We have received your payment. Thank you.\n\n"
            f"Receipt: {o['receipt_no']}\nDate: {day(o['paid_at'])}\nPlan: {o['plan_name']}, one year\nAmount: {rupees(o['amount_paise'])}\nGST: not charged\n"
            + (f"Paid by: {how}\n" if how else "") + f"Payment reference: {o['ref']}\n\n{what}\n\n"
            f"See or print your receipt:\n{site.rstrip('/')}/account/billing\n\n"
            f"FinLit Ventures is run by {COMPANY['name']} (CIN {COMPANY['cin']}).\nRegistered office: {COMPANY['office']}\n"
            "Questions about a payment: contact@finlitventures.com\n\nInformation only, not investment advice.")


async def send_receipt(app, ref: str) -> None:
    """The receipt by email, once. A mail that cannot be sent never undoes a payment: it is logged, and the receipt is on the account page."""
    pool = app.state.store.pool
    async with pool.acquire() as conn:
        o = await conn.fetchrow("UPDATE billing_orders SET receipt_sent_at = now() WHERE ref = $1 AND receipt_sent_at IS NULL AND receipt_no IS NOT NULL RETURNING *", ref)
    if o is None:
        return
    try:
        await app.state.mailer.send(o["email"], *receipt_mail(o, app.state.settings.public_site_url))
    except Exception:
        log.exception("the receipt for %s was not sent", ref)
        async with pool.acquire() as conn:
            await conn.execute("UPDATE billing_orders SET receipt_sent_at = NULL WHERE ref = $1", ref)


# ------------------------------------------------------------------------------------------------------------------ refunds

async def refund(app, c: Conf, ref: str, amount_paise: Optional[int], reason: str, note: str, end_plan: bool, who: str) -> Dict[str, Any]:
    """Give money back, for one of the refund policy's reasons. The row is written before the gateway is asked, so a call with no answer can be tried
    again (same amount) and is never paid out twice."""
    pool = app.state.store.pool
    async with pool.acquire() as conn, conn.transaction():
        o = await conn.fetchrow("SELECT * FROM billing_orders WHERE ref = $1 FOR UPDATE", ref)
        if o is None or not o["payment_id"]:
            raise Refused("not_paid", "There is no payment on this order.")
        if o["mode"] != c.mode:
            raise Refused("other_mode", f"This is a {o['mode']} payment, and the server's keys are not {o['mode']} keys now.")
        r = await conn.fetchrow("SELECT * FROM billing_refunds WHERE order_id = $1 AND status = 'asked'", o["id"])
        left = o["amount_paise"] - o["refunded_paise"]
        if r is None:
            amount = amount_paise or left
            if not 0 < amount <= left:
                raise Refused("too_much", f"Only {rupees(left)} is left to refund on this payment.")
            r = await conn.fetchrow("INSERT INTO billing_refunds (order_id, amount_paise, reason, note, end_plan, asked_by) VALUES ($1, $2, $3, $4, $5, $6) RETURNING *",
                                    o["id"], amount, reason, note or None, end_plan, who)
            retry = False
        else:
            if amount_paise and amount_paise != r["amount_paise"]:
                raise Refused("one_waiting", f"A refund of {rupees(r['amount_paise'])} is still waiting for the gateway's answer. Try that one again first.")
            retry = True
    receipt, gw, made = f"rf-{c.mode}-{r['id']}", Gateway(c), None
    try:
        if retry:
            made = next((x for x in await gw.refunds(o["payment_id"]) if x.get("receipt") == receipt), None)
        made = made or await gw.refund(o["payment_id"], r["amount_paise"], receipt)
    except GatewayError as e:
        if e.sure:
            async with pool.acquire() as conn:
                await conn.execute("UPDATE billing_refunds SET status = 'failed', updated_at = now() WHERE id = $1", r["id"])
            raise Refused("refused", e.why) from None
        raise
    await refund_seen(app, c, made, own=r["id"])
    await audit(pool, None, "payment_refunded", ref, amount=r["amount_paise"], reason=r["reason"], by=who)
    return {"status": "refunded", "amountPaise": r["amount_paise"]}


async def refund_seen(app, c: Conf, rf: Dict[str, Any], own: Optional[int] = None) -> str:
    """A refund as the gateway describes it (its answer, or a webhook), written down once; the order's total and the member's plan follow."""
    pool, rid, pid = app.state.store.pool, str(rf.get("id") or ""), str(rf.get("payment_id") or "")
    status = rf.get("status") if rf.get("status") in ("processed", "failed") else "pending"
    if not rid or type(rf.get("amount")) is not int or rf["amount"] <= 0:
        return "unknown"
    async with pool.acquire() as conn, conn.transaction():
        o = await conn.fetchrow("SELECT * FROM billing_orders WHERE payment_id = $1 AND mode = $2 FOR UPDATE", pid, c.mode)
        if o is None:
            return "unknown"
        r = await conn.fetchrow("SELECT * FROM billing_refunds WHERE gateway_refund_id = $1", rid)
        if r is None and own is None:       # the webhook can come before the answer to our own call: its receipt says which refund it is
            tag = str(rf.get("receipt") or "")
            own = int(tag.rsplit("-", 1)[1]) if tag.startswith(f"rf-{c.mode}-") and tag.rsplit("-", 1)[1].isdigit() else None
        if r is None and own is not None:
            r = await conn.fetchrow("UPDATE billing_refunds SET gateway_refund_id = $2 WHERE id = $1 AND order_id = $3 AND gateway_refund_id IS NULL RETURNING *", own, rid, o["id"])
        if r is None:                       # made in the gateway's own dashboard
            r = await conn.fetchrow("INSERT INTO billing_refunds (order_id, gateway_refund_id, amount_paise, reason, status) VALUES ($1, $2, $3, 'gateway', 'pending') RETURNING *",
                                    o["id"], rid, rf["amount"])
            await conn.execute("UPDATE billing_orders SET review = COALESCE(review, 'refunded_outside') WHERE id = $1", o["id"])
        if r["status"] in ("processed", "failed") and status == "pending":
            status = r["status"]            # an older message, arriving late
        await conn.execute("UPDATE billing_refunds SET status = $2, updated_at = now() WHERE id = $1", r["id"], status)
        back = int(await conn.fetchval("SELECT COALESCE(sum(amount_paise), 0) FROM billing_refunds WHERE order_id = $1 AND status IN ('pending', 'processed')", o["id"]))
        state = "refunded" if back >= o["amount_paise"] else "part_refunded" if back else "paid"
        review = "refund_failed" if status == "failed" else None if o["review"] in ("duplicate", "refund_failed") and state == "refunded" else o["review"]
        if status == "failed" or review != o["review"]:
            await conn.execute("UPDATE billing_orders SET review = $2 WHERE id = $1", o["id"], review)
        await conn.execute("UPDATE billing_orders SET refunded_paise = $2, status = $3, updated_at = now() WHERE id = $1", o["id"], min(back, o["amount_paise"]), state)
        if r["end_plan"] and status != "failed":
            await _end_plan(conn, o)
    if o["user_id"]:
        await forget_cached(app, str(o["user_id"]))
    return status


async def _end_plan(conn, o: Any) -> None:
    """Take back the year this payment gave, and nothing else: only while the member's plan is still exactly what this payment set."""
    if not o["kind"] or o["ended_at"] or o["user_id"] is None:
        return
    u = await standing(conn, str(o["user_id"]), lock=True)
    if u["plan"] == o["plan"] and u["plan_until"] == o["period_end"]:
        keep = o["prev_until"] is not None and o["prev_until"] > now()
        await conn.execute("UPDATE users SET plan = $2, plan_until = $3 WHERE id = $1", u["id"], o["prev_plan"] if keep else "free", o["prev_until"] if keep else None)
        await conn.execute("UPDATE billing_orders SET ended_at = now() WHERE id = $1", o["id"])
    else:
        await conn.execute("UPDATE billing_orders SET review = 'plan_not_ended' WHERE id = $1", o["id"])


# ------------------------------------------------------------------------------------------------------------------ webhooks

async def handle_event(app, c: Conf, event_id: str, ev: Dict[str, Any]) -> str:
    """One webhook delivery. A repeat of an event already dealt with does nothing; one whose first try broke is done again."""
    pool, kind = app.state.store.pool, str(ev.get("event") or "")[:60]
    async with pool.acquire() as conn:
        await conn.execute("INSERT INTO billing_events (event_id, event) VALUES ($1, $2) ON CONFLICT DO NOTHING", event_id, kind)
        if await conn.fetchval("SELECT processed_at IS NOT NULL FROM billing_events WHERE event_id = $1", event_id):
            return "duplicate"
    payload = ev.get("payload") if isinstance(ev.get("payload"), dict) else {}

    def entity(name: str) -> Dict[str, Any]:
        e = (payload.get(name) or {}).get("entity") if isinstance(payload.get(name), dict) else None  # type: ignore[union-attr]
        return e if isinstance(e, dict) else {}

    pay, result = entity("payment"), "ignored"
    if kind in ("payment.captured", "payment.failed", "order.paid"):
        result = await settle(app, c, str(pay.get("order_id") or ""), pay)
    elif kind in ("refund.created", "refund.processed", "refund.failed"):
        result = await refund_seen(app, c, entity("refund"))
    elif kind.startswith("payment.dispute."):
        pid = str(entity("dispute").get("payment_id") or pay.get("id") or "")
        async with pool.acquire() as conn:
            hit = await conn.fetchval("UPDATE billing_orders SET review = $2, updated_at = now() WHERE payment_id = $1 AND mode = $3 RETURNING ref",
                                      pid, "dispute_" + kind.rsplit(".", 1)[1][:30], c.mode)
        result = "review" if hit else "unknown"
    async with pool.acquire() as conn:
        await conn.execute("UPDATE billing_events SET processed_at = now(), result = $2, order_ref = (SELECT ref FROM billing_orders WHERE gateway_order_id = $3 OR payment_id = $4 LIMIT 1) "
                           "WHERE event_id = $1", event_id, result, str(pay.get("order_id") or "") or None, str(pay.get("id") or entity("refund").get("payment_id") or "") or None)
    return result
