"""WhatsApp for the Alerts feature: connecting a number with a code, turning it off, and the events Meta sends back (task #958, step 6).

  POST   /api/alerts/v2/whatsapp/start    {"phone", "agreed_text"}: sends a 6-digit code
  POST   /api/alerts/v2/whatsapp/verify   {"code"}
  DELETE /api/alerts/v2/whatsapp          off at once; the number is removed
  GET    /api/webhooks/whatsapp           Meta's one question when the address is entered there
  POST   /api/webhooks/whatsapp           deliveries, STOP / START, template changes; the signature is checked before the body is read

The number is kept encrypted, with a keyed hash to find it and its last 4 digits to show. The code is kept as a keyed hash. No number, code or token is logged.
The database is changed before Meta gets its 200, so that an event that could not be kept is sent again by Meta; answers and mails go out after it.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from asyncpg.exceptions import UniqueViolationError
from fastapi import APIRouter, BackgroundTasks, Depends, Request
from fastapi.responses import PlainTextResponse, Response
from pydantic import BaseModel, Field

from .. import jsonx
from ..auth.crypto import encrypt_secret, normalise_mobile
from ..auth.routes import NO_STORE, Ctx, fail, secure_ctx
from . import deliver, flag, meta, options
from . import service as svc

log = logging.getLogger("finlit.alerts2.contacts")
router = APIRouter()
V2 = "/api/alerts/v2/whatsapp"
HOOK = "/api/webhooks/whatsapp"

# the words above "Send code" on the page (frontend/src/alerts2/dialogs.tsx, AGREED). When they change, the earlier ones stay in this list
AGREED = ("By tapping Send code you agree to get FinLit alerts on WhatsApp. Reply STOP to end them.",)
CODE_MIN, CODE_TRIES, CODES_A_DAY = 10, 5, 5
ONLY_ALERTS = "This number only sends alerts. For help, open FinLit."
STOPPED = "WhatsApp alerts are off. Your alerts stay on your FinLit dashboard. Reply START to turn WhatsApp on again."
STARTED = "WhatsApp alerts are on again. Reply STOP to end."
STOP = re.compile(r"(PLEASE )?(STOP|UNSUBSCRIBE)( .{0,40})?")
START = re.compile(r"(PLEASE )?START( .{0,40})?")
UNKNOWN_KEY = "alerts2:wa:told:{}"


def number_hash(secret_key: str, phone: str) -> str:
    return hmac.new(("finlit-wa-number:" + secret_key).encode(), phone.encode(), hashlib.sha256).hexdigest()


def code_hash(secret_key: str, user_id: Any, code: str) -> str:
    return hmac.new(("finlit-wa-code:" + secret_key).encode(), f"{user_id}:{code}".encode(), hashlib.sha256).hexdigest()


class StartIn(BaseModel):
    phone: str = Field(max_length=32)
    agreed_text: str = Field(max_length=300)


class CodeIn(BaseModel):
    code: str = Field(max_length=12)


def answer(body: Any) -> Response:
    return Response(jsonx.dumps(body), media_type="application/json", headers=NO_STORE)


async def _space(request: Request, user_id: Any, number: str) -> None:
    """One code a minute and five a day, for the member and for the number."""
    hit = request.app.state.limiter.hit
    for name, count, seconds, words in (("wacode1", 1, 60, "Wait a minute, then ask for a new code."), ("wacode24", CODES_A_DAY, 86400, "You have asked for 5 codes today. Try again tomorrow.")):
        for key in (f"u:{user_id}", f"n:{number}"):
            ok, retry = await hit(name, key, count, seconds)
            if not ok:
                raise fail(429, "too_many", words, retryAfter=retry)


@router.post(V2 + "/start")
async def start(body: StartIn, request: Request, ctx: Ctx = Depends(secure_ctx)):
    store, key, sender = request.app.state.store, request.app.state.settings.secret_key, meta.sender()
    async with store.pool.acquire() as conn:
        await flag.check(conn, ctx)
        opts = await options.read(conn)
        if sender is None or not opts["whatsapp_sending"]:
            raise fail(503, "not_ready", "WhatsApp is not ready yet. Your alerts stay on the dashboard.")
        if not svc.plan_messages(opts, ctx.plan_key):
            raise fail(403, "not_in_plan", "WhatsApp is part of every paid plan.")
        phone = normalise_mobile(body.phone)
        if not phone:
            raise fail(400, "bad_phone", "Enter a 10-digit Indian mobile number.")
        if body.agreed_text not in AGREED:
            raise fail(400, "bad_choice", "Reload the page and try again.")
        if await svc.connected(conn, ctx.user_id):
            raise fail(409, "already_connected", "WhatsApp is already connected. Turn it off first to use another number.")
        number = number_hash(key, phone)
        if await conn.fetchval("SELECT 1 FROM whatsapp_contacts WHERE phone_hash = $1 AND confirmed_at IS NOT NULL AND user_id <> $2", number, ctx.user_id):
            raise fail(409, "number_in_use", "This number is connected to another FinLit account.")
    await _space(request, ctx.user_id, number)
    code = f"{secrets.randbelow(1_000_000):06d}"
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO whatsapp_contacts (user_id, phone_enc, phone_hash, phone_end, agreed_text, agreed_at, code_hash, code_expires_at) VALUES ($1, $2, $3, $4, $5, now(), $6, $7) "
                           "ON CONFLICT (user_id) DO UPDATE SET phone_enc = EXCLUDED.phone_enc, phone_hash = EXCLUDED.phone_hash, phone_end = EXCLUDED.phone_end, agreed_text = EXCLUDED.agreed_text, "
                           "agreed_at = now(), code_hash = EXCLUDED.code_hash, code_expires_at = EXCLUDED.code_expires_at, code_tries = 0, "
                           # the same number keeps its confirmation: a code that never arrives takes nothing away
                           "confirmed_at = CASE WHEN whatsapp_contacts.phone_hash = EXCLUDED.phone_hash THEN whatsapp_contacts.confirmed_at END, "
                           "stopped_at = CASE WHEN whatsapp_contacts.phone_hash = EXCLUDED.phone_hash THEN whatsapp_contacts.stopped_at END, "
                           "meta_user = CASE WHEN whatsapp_contacts.phone_hash = EXCLUDED.phone_hash THEN whatsapp_contacts.meta_user END",
                           ctx.user_id, encrypt_secret(key, phone), number, phone[-4:], body.agreed_text, code_hash(key, ctx.user_id, code), datetime.now(timezone.utc) + timedelta(minutes=CODE_MIN))
    got = await sender.template(phone, opts["templates"]["finlit_code"], [code], code, "code")
    if not got.ok and not got.unsure:
        log.warning("a WhatsApp code was not taken: %s", got.error)
        raise fail(502, "not_sent", "WhatsApp did not take the code. Check the number, or try again in a minute.")
    return answer({"phone_end": phone[-4:], "minutes": CODE_MIN})


@router.post(V2 + "/verify")
async def verify(body: CodeIn, request: Request, ctx: Ctx = Depends(secure_ctx)):
    store, key = request.app.state.store, request.app.state.settings.secret_key
    code = re.sub(r"\s", "", body.code)
    if not re.fullmatch(r"[0-9]{6}", code):
        raise fail(400, "bad_code", "Enter the 6-digit code.")
    async with store.pool.acquire() as conn:
        await flag.check(conn, ctx)
        # the try is counted before the code is looked at, so two calls at once cannot share one
        r = await conn.fetchrow("UPDATE whatsapp_contacts SET code_tries = code_tries + 1 WHERE user_id = $1 AND code_hash IS NOT NULL AND code_expires_at > now() AND code_tries < $2 RETURNING code_hash, code_tries",
                                ctx.user_id, CODE_TRIES)
        if r is None:
            tries = await conn.fetchval("SELECT code_tries FROM whatsapp_contacts WHERE user_id = $1 AND code_hash IS NOT NULL", ctx.user_id)
            raise fail(400, "code_over", "That was 5 tries. Ask for a new code." if (tries or 0) >= CODE_TRIES else "This code has ended. Ask for a new code.")
        if not hmac.compare_digest(r["code_hash"], code_hash(key, ctx.user_id, code)):
            left = CODE_TRIES - r["code_tries"]
            raise fail(400, "bad_code" if left else "code_over", f"That code is not right. {left} {'try' if left == 1 else 'tries'} left." if left else "That was 5 tries. Ask for a new code.")
        try:
            await conn.execute("UPDATE whatsapp_contacts SET confirmed_at = now(), stopped_at = NULL, changed_at = now(), code_hash = NULL, code_expires_at = NULL, code_tries = 0 WHERE user_id = $1", ctx.user_id)
        except UniqueViolationError:
            raise fail(409, "number_in_use", "This number is connected to another FinLit account.")
        return answer(await svc.whatsapp(conn, ctx.user_id, ctx.plan_key, await options.read(conn), svc.now_ist()))


@router.delete(V2)
async def off(request: Request, ctx: Ctx = Depends(secure_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        await flag.check(conn, ctx)
        await conn.execute("DELETE FROM whatsapp_contacts WHERE user_id = $1", ctx.user_id)
        return answer(await svc.whatsapp(conn, ctx.user_id, ctx.plan_key, await options.read(conn), svc.now_ist()))


# ------------------------------------------------------------------------------------------------------------------ Meta's events

def _keys() -> Dict[str, str]:
    c = meta.conf()
    if not c["app_secret"] or not c["verify"]:
        raise fail(404, "not_found")
    return c


@router.get(HOOK, include_in_schema=False)
async def asked(request: Request):
    c, q = _keys(), request.query_params
    if q.get("hub.mode") != "subscribe" or not hmac.compare_digest(q.get("hub.verify_token", "").encode(), c["verify"].encode()):
        raise fail(403, "bad_token", "The verify token does not match.")
    return PlainTextResponse(q.get("hub.challenge", "")[:200], headers=NO_STORE)


@router.post(HOOK, include_in_schema=False)
async def events(request: Request, after: BackgroundTasks):
    c, raw = _keys(), await request.body()
    if not meta.signed(raw, request.headers.get("x-hub-signature-256", ""), c["app_secret"]):
        raise fail(401, "bad_signature", "The signature does not match.")
    try:
        d = json.loads(raw)
    except ValueError:
        raise fail(400, "bad_json", "The body is not JSON.")
    store = request.app.state.store
    replies, notes = await take(store, request.app.state.settings.secret_key, c["phone_id"], d)
    if replies or notes:
        after.add_task(_after, store, request.app.state.settings, replies, notes)
    return Response("{}", media_type="application/json", headers=NO_STORE)


async def _after(store: Any, settings: Any, replies: List[Tuple[str, str]], notes: List[Tuple[str, str, str]]) -> None:
    from .jobs import tell_once, teller
    s = meta.sender()
    for to, words in replies:
        got = await s.text(to, words) if s else None
        if got and not got.ok:
            log.warning("an answer on WhatsApp was not taken: %s", got.error)
    for what, subject, words in notes:
        await tell_once(store.redis, teller(store, settings), what, datetime.now(timezone.utc), subject, words)


def _dicts(v: Any) -> List[Dict[str, Any]]:
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def _when(v: Any) -> datetime:
    try:
        return datetime.fromtimestamp(int(v), timezone.utc)
    except (TypeError, ValueError, OverflowError, OSError):
        return datetime.now(timezone.utc)


def _number(v: Any) -> Optional[str]:
    d = re.sub(r"[^0-9]", "", str(v or ""))
    return "+" + d if 8 <= len(d) <= 15 else None


async def take(store: Any, secret_key: str, phone_id: str, d: Any) -> Tuple[List[Tuple[str, str]], List[Tuple[str, str, str]]]:
    """Keeps what one call of Meta says. Returns the answers to send and the notes for the team."""
    replies: List[Tuple[str, str]] = []
    notes: List[Tuple[str, str, str]] = []
    for entry in _dicts(d.get("entry") if isinstance(d, dict) else None):
        for ch in _dicts(entry.get("changes")):
            v, field = ch.get("value"), ch.get("field")
            if not isinstance(v, dict):
                continue
            if field == "messages" and (v.get("metadata") or {}).get("phone_number_id") == phone_id:
                async with store.pool.acquire() as conn:
                    for s in _dicts(v.get("statuses")):
                        await _learn(conn, secret_key, s.get("recipient_id"), s.get("recipient_user_id"))
                        await deliver.status(conn, store.redis, s)
                    for m in _dicts(v.get("messages")):
                        r = await heard(conn, store.redis, secret_key, m)
                        if r:
                            replies.append(r)
            elif field in ("template_category_update", "message_template_status_update"):
                n = _template_note(field, v)
                if n:
                    notes.append(n)
    return replies, notes


def _template_note(field: str, v: Dict[str, Any]) -> Optional[Tuple[str, str, str]]:
    name = re.sub(r"[^a-z0-9_]", "", str(v.get("message_template_name") or "").lower())[:64] or "a template"

    def word(k: str) -> str:
        return re.sub(r"[^A-Z_]", "", str(v.get(k) or "").upper())[:40]
    if field == "template_category_update":
        soon = word("correct_category")
        return f"wa-category-{name}", f"FinLit alerts: WhatsApp template {name} changes category", (
            f"Meta will move {name} to {soon} in 24 hours." if soon else f"Meta moved {name} from {word('previous_category') or 'its category'} to {word('new_category')}.") + " A Marketing message costs more than a Utility one."
    if word("event") in ("REJECTED", "PAUSED", "DISABLED", "PENDING_DELETION"):
        return f"wa-template-{name}", f"FinLit alerts: WhatsApp template {name} is {word('event').lower()}", f"Reason at Meta: {word('reason') or 'not given'}. Its messages fail until it is approved again; the alerts stay on the dashboard."
    return None


async def _learn(conn: Any, secret_key: str, number: Any, meta_user: Any) -> None:
    """Meta's own id of a person. Since 2026 a STOP of somebody with a WhatsApp username can come without the number."""
    n = _number(number)
    if n and isinstance(meta_user, str) and 3 < len(meta_user) <= 160:
        await conn.execute("UPDATE whatsapp_contacts SET meta_user = $2 WHERE phone_hash = $1 AND meta_user IS DISTINCT FROM $2", number_hash(secret_key, n), meta_user)


def said(m: Dict[str, Any]) -> str:
    """The words of a message or of a button, in capitals, without signs."""
    t = m.get("text") or m.get("button") or {}
    w = (t.get("body") or t.get("text") or "") if isinstance(t, dict) else ""
    return " ".join(re.sub(r"[^A-Za-z ]", " ", str(w)[:200]).upper().split())


async def heard(conn: Any, redis: Any, secret_key: str, m: Dict[str, Any]) -> Optional[Tuple[str, str]]:
    """One message from a person: (to, answer) or None. Events can come twice, late and out of order: an older one never undoes a newer one."""
    number, who, t = _number(m.get("from")), m.get("from_user_id"), _when(m.get("timestamp"))
    to = number or (who if isinstance(who, str) and re.fullmatch(r"[A-Z]{2}\.[A-Za-z0-9.]{1,150}", who) else None)
    if to is None or m.get("type") in ("system", "reaction", "unsupported"):
        return None
    if number:
        await _learn(conn, secret_key, number, who)
    h = number_hash(secret_key, number) if number else None
    words = said(m)
    async with conn.transaction():
        c = await conn.fetchrow("SELECT * FROM whatsapp_contacts WHERE confirmed_at IS NOT NULL AND (phone_hash = $1 OR ($1::text IS NULL AND meta_user = $2)) FOR UPDATE", h, who if isinstance(who, str) else None)
        if c and STOP.fullmatch(words):
            if c["stopped_at"] or t < (c["changed_at"] or c["confirmed_at"]) - timedelta(minutes=1):
                return None
            await conn.execute("UPDATE whatsapp_contacts SET stopped_at = now(), changed_at = $2 WHERE user_id = $1", c["user_id"], t)
            return to, STOPPED
        if c and START.fullmatch(words):
            if not c["stopped_at"] or t < (c["changed_at"] or c["confirmed_at"]):
                return None
            await conn.execute("UPDATE whatsapp_contacts SET stopped_at = NULL, changed_at = $2 WHERE user_id = $1", c["user_id"], t)
            return to, STARTED
        if datetime.now(timezone.utc) - t > timedelta(hours=23):          # an old message that Meta sends again: too late to answer
            return None
        if c:
            first = await conn.fetchval("UPDATE whatsapp_contacts SET told_at = now() WHERE user_id = $1 AND (told_at IS NULL OR told_at < now() - interval '1 day') RETURNING true", c["user_id"])
            return (to, ONLY_ALERTS) if first else None
    key = h or number_hash(secret_key, str(who))
    return (to, ONLY_ALERTS) if await redis.set(UNKNOWN_KEY.format(key), 1, nx=True, ex=86400) else None
