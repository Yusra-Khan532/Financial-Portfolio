"""WhatsApp alerts for paid members (owner's chat request of 20 Dec 2026), sent free through a self-hosted WAHA gateway (deploy: the `waha` service,
compose profile "whatsapp"; docs/WHATSAPP.md).

Why it is built this way (WAHA links an ordinary WhatsApp number, not Meta's paid API, so the number must never look like a sender of bulk messages):
  * opt-in only: FinLit messages a member only after the member asked, in one of two ways: one tap on "Send my alerts to <sign-up mobile>"
    on the Alerts page (owner, 20 Dec 2026: we already hold users.mobile; checked to be on WhatsApp, at most WHATSAPP_NEW_DAILY new chats a
    day), or "START <code>" sent from any WhatsApp (the code comes from their account page, valid 24 hours). Members are never enrolled
    without asking. "STOP" ends it at once; the account page can end it too;
  * paid plans only (any plan but Free), checked when the member connects and again before every send;
  * batched and paced: one message per member per run with up to five alerts in it, a random gap between members, a daily cap per member and for
    the whole number (WHATSAPP_MEMBER_DAILY, WHATSAPP_DAILY_CAP); alerts older than a day are not sent late;
  * never the only channel: every alert is still in the bell (and e-mail when chosen). When the gateway is down or logged out the sender waits and
    sends what is still fresh once it is back.

Off unless the server sets WAHA_URL (with WAHA_API_KEY and WAHA_HOOK_KEY) in /opt/finlit/.env.aws: the member card then says it is not available.

Routes
    POST /api/whatsapp/hook               WAHA's webhook (inside Docker; HMAC-SHA512 of the raw body in X-Webhook-Hmac, refused without it)
    GET  /api/me/whatsapp                 the member's state, code and wa.me link
    POST /api/me/whatsapp/connect         a new opt-in code (paid plans)
    POST /api/me/whatsapp/use-mobile      send alerts to the sign-up mobile (paid plans; the button press is the opt-in)
    PUT  /api/me/whatsapp                 {"auto": bool}: also send automatic alerts
    DELETE /api/me/whatsapp               stop WhatsApp alerts
    /api/admin/whatsapp/*                 Console > WhatsApp: gateway status, QR to link the number, start/stop/logout, a test message
Worker: `python -m finlit.worker send-whatsapp` (job whatsapp-send).
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import random
import re
import secrets
import time
from typing import Any, Dict, List, Optional, Tuple

import httpx
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel

from .auth.entitlements import PAID_KEYS, plan_key
from .auth.routes import NO_STORE, Ctx, admin_ctx, fail, ip_of, limit, secure_ctx
from .auth.service import audit

router = APIRouter()
admin = APIRouter(prefix="/api/admin/whatsapp")

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"     # no 0/O, 1/I: read off a phone screen
CODE_LEN, CODE_HOURS = 6, 24
PER_MESSAGE = 5                 # alerts in one WhatsApp message; the rest are named as "+N more"
FRESH_HOURS = 24                # an alert older than this is not sent late (it is still in the bell)
AUTO_KINDS = ("alert", "screen", "basket")   # automatic notifications forwarded when the member keeps "auto" on (no alert of their own behind them)
# both are matched on norm(text): spaces collapsed, at most 60 characters, upper case, so neither pattern can backtrack on a long message
START_RE = re.compile(r"^(?:START|JOIN)[ :\-]{0,3}([A-Z0-9]{6})$")
STOP_RE = re.compile(r"^(?:STOP|UNSUBSCRIBE|END|CANCEL)$")
FOOTER = "Information only, not investment advice. Reply STOP to switch off WhatsApp alerts."
STATUSES = ("STOPPED", "STARTING", "SCAN_QR_CODE", "WORKING", "FAILED")


# ------------------------------------------------------------------------------------------------------------------------------ settings

def conf() -> Dict[str, Any]:
    return {"url": os.getenv("WAHA_URL", "").strip().rstrip("/"), "key": os.getenv("WAHA_API_KEY", "").strip(),
            "hook_key": os.getenv("WAHA_HOOK_KEY", "").strip(), "session": os.getenv("WAHA_SESSION", "default").strip() or "default",
            "number": re.sub(r"\D", "", os.getenv("WHATSAPP_NUMBER", "")),
            "member_daily": _int("WHATSAPP_MEMBER_DAILY", 20), "new_daily": _int("WHATSAPP_NEW_DAILY", 20), "daily_cap": _int("WHATSAPP_DAILY_CAP", 250),
            "gap": (_float("WHATSAPP_GAP_MIN_S", 3.0), _float("WHATSAPP_GAP_MAX_S", 8.0))}


def _int(name: str, default: int) -> int:
    try:
        return max(0, int(os.getenv(name, "") or default))
    except ValueError:
        return default


def _float(name: str, default: float) -> float:
    try:
        return max(0.0, float(os.getenv(name, "") or default))
    except ValueError:
        return default


def enabled() -> bool:
    c = conf()
    return bool(c["url"] and c["key"])


def is_paid(stored_plan: Optional[str], role: str = "") -> bool:
    return role == "admin" or plan_key(stored_plan) in PAID_KEYS


def ctx_paid(ctx: Ctx) -> bool:
    return ctx.role == "admin" or ctx.plan_key in PAID_KEYS


# ------------------------------------------------------------------------------------------------------------------------------ the WAHA client

class Waha:
    """A thin client for the few WAHA calls FinLit uses. Every call has a short timeout; errors come back as (None, reason), never raised."""

    def __init__(self, c: Optional[Dict[str, Any]] = None, transport: Optional[httpx.AsyncBaseTransport] = None):
        self.c = c or conf()
        self.transport = transport

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url=self.c["url"], headers={"X-Api-Key": self.c["key"], "Accept": "application/json"}, timeout=15.0,
                                 transport=self.transport)

    async def call(self, method: str, path: str, **kw: Any) -> Tuple[Optional[Any], Optional[str], int]:
        if not self.c["url"]:
            return None, "WAHA_URL is not set", 0
        try:
            async with self._client() as cl:
                r = await cl.request(method, path, **kw)
        except httpx.HTTPError as e:
            return None, f"gateway unreachable ({type(e).__name__})", 0
        try:
            data = r.json() if r.content else {}
        except ValueError:
            data = {"raw": r.text[:300]}
        if r.status_code >= 400:
            msg = data.get("message") or data.get("error") if isinstance(data, dict) else None
            return data, f"HTTP {r.status_code}: {str(msg or r.text)[:200]}", r.status_code
        return data, None, r.status_code

    async def session(self) -> Dict[str, Any]:
        data, err, code = await self.call("GET", f"/api/sessions/{self.c['session']}")
        if code == 404:
            return {"status": "MISSING", "me": None, "error": None}
        if err:
            return {"status": "UNREACHABLE", "me": None, "error": err}
        return {"status": data.get("status") or "UNKNOWN", "me": data.get("me"), "error": None}

    async def start(self) -> Optional[str]:
        s = await self.session()
        if s["status"] == "MISSING":
            _, err, _ = await self.call("POST", "/api/sessions", json={"name": self.c["session"], "start": True})
            return err
        if s["status"] in ("WORKING", "STARTING", "SCAN_QR_CODE"):
            return None
        _, err, _ = await self.call("POST", f"/api/sessions/{self.c['session']}/start")
        return err

    async def stop(self) -> Optional[str]:
        return (await self.call("POST", f"/api/sessions/{self.c['session']}/stop"))[1]

    async def logout(self) -> Optional[str]:
        return (await self.call("POST", f"/api/sessions/{self.c['session']}/logout"))[1]

    async def qr(self) -> Tuple[Optional[str], Optional[str]]:
        data, err, _ = await self.call("GET", f"/api/{self.c['session']}/auth/qr")
        if err or not isinstance(data, dict) or not data.get("data"):
            return None, err or "no QR code (the session is not waiting for a scan)"
        return f"data:{data.get('mimetype') or 'image/png'};base64,{data['data']}", None

    async def typing(self, chat_id: str, on: bool) -> None:
        await self.call("POST", "/api/startTyping" if on else "/api/stopTyping", json={"session": self.c["session"], "chatId": chat_id})

    async def exists(self, digits: str) -> Tuple[Optional[str], Optional[str]]:
        """(chat id, None) when the number is on WhatsApp; (None, reason) otherwise."""
        data, err, _ = await self.call("GET", "/api/contacts/check-exists", params={"phone": digits, "session": self.c["session"]})
        if err:
            return None, err
        if not isinstance(data, dict) or not data.get("numberExists"):
            return None, "not_on_whatsapp"
        return str(data.get("chatId") or f"{digits}@c.us"), None

    async def send(self, chat_id: str, text: str) -> Optional[str]:
        _, err, _ = await self.call("POST", "/api/sendText", json={"session": self.c["session"], "chatId": chat_id, "text": text})
        return err


_number_cache: Dict[str, Any] = {"at": 0.0, "value": ""}


async def bot_number(waha: Optional[Waha] = None) -> str:
    """FinLit's WhatsApp number for the wa.me link: WHATSAPP_NUMBER, else the linked session's own id (cached 10 minutes)."""
    c = conf()
    if c["number"]:
        return c["number"]
    if not enabled():
        return ""
    if time.time() - _number_cache["at"] < 600:
        return _number_cache["value"]
    s = await (waha or Waha()).session()
    me = (s.get("me") or {}).get("id") or ""
    _number_cache.update(at=time.time(), value=re.sub(r"\D", "", me.split("@")[0]) if me.endswith("@c.us") else "")
    return _number_cache["value"]


# ------------------------------------------------------------------------------------------------------------------------------ helpers

def norm(text: Any) -> str:
    return " ".join(str(text or "")[:200].split())[:60].upper()


def new_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LEN))


def sign(raw: bytes, key: str) -> str:
    return hmac.new(key.encode(), raw, hashlib.sha512).hexdigest()


def number_of(chat_id: str) -> Optional[str]:
    """+91XXXXXXXXXX from an Indian '...@c.us' chat id; other countries as +<digits>; None for '@lid' ids that hide the number."""
    if not chat_id.endswith("@c.us"):
        return None
    d = re.sub(r"\D", "", chat_id.split("@")[0])
    return "+" + d if d else None


def mask(number: Optional[str]) -> Optional[str]:
    if not number:
        return None
    return number[:3] + " " + "•" * max(0, len(number) - 7) + number[-4:]


def wa_link(number: str, code: Optional[str]) -> Optional[str]:
    if not number:
        return None
    text = f"START {code}" if code else "START"
    return f"https://wa.me/{number}?text={text.replace(' ', '%20')}"


def absolute(link: Optional[str], site: str) -> str:
    if not link:
        return ""
    return site.rstrip("/") + link if link.startswith("/") else link


def clip(text: str, n: int) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def compose(items: List[Dict[str, Any]], site: str) -> str:
    """One WhatsApp message for a member's waiting alerts: at most PER_MESSAGE written out, the rest counted, then the disclaimer."""
    shown = items[:PER_MESSAGE]
    head = "*FinLit alert*" if len(items) == 1 else f"*FinLit alerts ({len(items)})*"
    parts = [head]
    for n in shown:
        block = f"• *{clip(n['title'], 120)}*"
        if n.get("body"):
            block += "\n" + clip(n["body"], 300)
        link = absolute(n.get("link"), site)
        if link:
            block += "\n" + link
        parts.append(block)
    rest = len(items) - len(shown)
    if rest > 0:
        parts.append(f"+{rest} more in your FinLit bell: {site.rstrip('/')}/alerts")
    parts.append("_" + FOOTER + "_")
    return "\n\n".join(parts)


async def log(conn, direction: str, body: str, user_id: Any = None, chat_id: Optional[str] = None, status: str = "ok",
              error: Optional[str] = None, wa_id: Optional[str] = None) -> bool:
    """Write one log row; False when this wa_id was already logged (a repeated webhook delivery)."""
    r = await conn.fetchval("INSERT INTO whatsapp_log (user_id, chat_id, direction, body, status, error, wa_id) VALUES ($1, $2, $3, $4, $5, $6, $7) "
                            "ON CONFLICT (wa_id) WHERE wa_id IS NOT NULL DO NOTHING RETURNING id",
                            user_id, chat_id, direction, body[:2000], status, (error or None) and error[:300], wa_id)
    return r is not None


async def recent_reply(conn, chat_id: str, minutes: int) -> bool:
    return bool(await conn.fetchval("SELECT 1 FROM whatsapp_log WHERE chat_id = $1 AND direction = 'out' AND created_at > now() - make_interval(mins => $2) "
                                    "LIMIT 1", chat_id, minutes))


# ------------------------------------------------------------------------------------------------------------------------------ incoming messages

async def handle_message(pool, waha: Waha, site: str, payload: Dict[str, Any], event_id: Optional[str]) -> str:
    """One message a person sent to FinLit's number. Returns what was done (for the log and the tests)."""
    chat = str(payload.get("from") or "")
    if payload.get("fromMe") or not chat or chat.endswith("@g.us") or chat.endswith("@newsletter") or chat.startswith("status@"):
        return "ignored"
    text = norm(payload.get("body"))
    async with pool.acquire() as conn:
        if not await log(conn, "in", str(payload.get("body") or "")[:500], chat_id=chat, wa_id=event_id or payload.get("id")):
            return "duplicate"
        m = START_RE.match(text)
        if m:
            row = await conn.fetchrow("SELECT l.user_id, l.code_expires, u.plan, u.plan_until, u.role FROM whatsapp_links l JOIN users u ON u.id = l.user_id "
                                      "WHERE l.code = $1", m.group(1))   # pending, or active/stopped asking to re-link
            if not row or (row["code_expires"] and row["code_expires"].timestamp() < time.time()):
                if not await recent_reply(conn, chat, 60):
                    await _reply(conn, waha, chat, None, "That code is not valid or has expired. Open Alerts > WhatsApp on FinLit to get a new one.")
                return "bad_code"
            plan = row["plan"] if not (row["plan_until"] and row["plan_until"].timestamp() < time.time()) else "free"
            if not is_paid(plan, row["role"]):
                await _reply(conn, waha, chat, row["user_id"], "WhatsApp alerts are part of FinLit's paid plans. Your bell and e-mail alerts keep working.")
                return "not_paid"
            async with conn.transaction():
                # the chat may have belonged to another account before: only one active account per chat
                await conn.execute("UPDATE whatsapp_links SET state = 'stopped', stopped_at = now(), updated_at = now() "
                                   "WHERE chat_id = $1 AND state = 'active' AND user_id <> $2", chat, row["user_id"])
                start_id = await conn.fetchval("SELECT coalesce(max(id), 0) FROM notifications WHERE user_id = $1", row["user_id"])
                await conn.execute("UPDATE whatsapp_links SET state = 'active', chat_id = $2, number = $3, code = NULL, code_expires = NULL, "
                                   "verified_at = now(), stopped_at = NULL, last_sent_id = $4, via = 'code', updated_at = now() WHERE user_id = $1",
                                   row["user_id"], chat, number_of(chat), start_id)
            await _reply(conn, waha, chat, row["user_id"],
                         "You're connected. FinLit will send your alerts here: the alerts you set to WhatsApp"
                         " and, unless you switch them off, your automatic portfolio and screen alerts. At most a few messages a day.\n\n_" + FOOTER + "_")
            return "connected"
        link = await conn.fetchrow("SELECT user_id FROM whatsapp_links WHERE chat_id = $1 AND state = 'active'", chat)
        if STOP_RE.match(text):
            if link:
                await conn.execute("UPDATE whatsapp_links SET state = 'stopped', stopped_at = now(), updated_at = now() WHERE user_id = $1", link["user_id"])
                await _reply(conn, waha, chat, link["user_id"], "WhatsApp alerts are off. Your alerts stay in the FinLit bell. Send START with a new code "
                                                                "from your account to switch them back on.")
                return "stopped"
            return "ignored"
        if link and not await recent_reply(conn, chat, 12 * 60):
            await _reply(conn, waha, chat, link["user_id"], "This number only sends FinLit alerts and does not read replies. "
                                                            f"Manage your alerts at {site.rstrip('/')}/alerts. Reply STOP to switch WhatsApp alerts off.")
            return "help"
        return "ignored"


async def _reply(conn, waha: Waha, chat: str, user_id: Any, text: str) -> None:
    err = await waha.send(chat, text)
    await log(conn, "out", text, user_id=user_id, chat_id=chat, status="failed" if err else "ok", error=err)


@router.post("/api/whatsapp/hook", include_in_schema=False)
async def hook(request: Request):
    c = conf()
    if not c["hook_key"]:
        raise fail(503, "not_configured", "WhatsApp is not set up on this server.")
    raw = await request.body()
    got = request.headers.get("x-webhook-hmac", "")
    if not got or not hmac.compare_digest(got.lower(), sign(raw, c["hook_key"])):
        raise fail(401, "bad_signature", "The webhook signature does not match.")
    try:
        ev = json.loads(raw)
    except ValueError:
        raise fail(422, "bad_json", "The webhook body is not JSON.")
    pool = request.app.state.store.pool
    site = _site(request)
    kind = ev.get("event")
    if kind == "message" and isinstance(ev.get("payload"), dict):
        done = await handle_message(pool, Waha(c), site, ev["payload"], ev.get("id"))
        return Response(content=json.dumps({"ok": True, "done": done}), media_type="application/json")
    if kind == "session.status":
        p = ev.get("payload") or {}
        async with pool.acquire() as conn:
            await log(conn, "status", str(p.get("status") or "")[:40], error=json.dumps(p.get("reason") or p.get("data") or "")[:300] or None,
                      wa_id=ev.get("id"))
    return Response(content=json.dumps({"ok": True}), media_type="application/json")


# ------------------------------------------------------------------------------------------------------------------------------ member routes

def _site(request: Request) -> str:
    s = getattr(request.app.state, "settings", None)
    return getattr(s, "public_site_url", "") or os.getenv("PUBLIC_SITE_URL", "")


async def member_state(request: Request, ctx: Ctx) -> Dict[str, Any]:
    async with request.app.state.store.pool.acquire() as conn:
        r = await conn.fetchrow("SELECT * FROM whatsapp_links WHERE user_id = $1", ctx.user_id)
        mobile = await conn.fetchval("SELECT mobile FROM users WHERE id = $1", ctx.user_id)
        sent = await conn.fetchval("SELECT count(*) FROM whatsapp_log WHERE user_id = $1 AND direction = 'out' AND status = 'ok' "
                                   "AND created_at > now() - interval '30 days'", ctx.user_id) if r else 0
    number = await bot_number() if enabled() else ""
    state = r["state"] if r else "none"
    code = r["code"] if r and r["code"] and r["code_expires"] and r["code_expires"].timestamp() > time.time() else None
    return {"available": enabled(), "paid": ctx_paid(ctx), "state": state, "auto": r["auto"] if r else True,
            "number": mask(r["number"]) if r else None, "code": code,
            "codeExpires": r["code_expires"].isoformat() if code else None,
            "link": wa_link(number, code) if code else None, "botNumber": ("+" + number) if number else None,
            "verifiedAt": r["verified_at"].isoformat() if r and r["verified_at"] else None, "sent30d": int(sent or 0),
            "mobile": mask(mobile), "via": r["via"] if r else None}


def _json(body: Any, status: int = 200) -> Response:
    return Response(content=json.dumps(body), media_type="application/json", headers=NO_STORE, status_code=status)


@router.get("/api/me/whatsapp")
async def me_get(request: Request, ctx: Ctx = Depends(secure_ctx)):
    return _json(await member_state(request, ctx))


@router.post("/api/me/whatsapp/connect")
async def me_connect(request: Request, ctx: Ctx = Depends(secure_ctx)):
    if not enabled():
        raise fail(503, "not_available", "WhatsApp alerts are not switched on yet. Your bell and e-mail alerts work as before.")
    if not ctx_paid(ctx):
        raise fail(403, "plan_required", "WhatsApp alerts are part of every paid plan.", plan="silver")
    await limit(request, "wa_connect", str(ctx.user_id), 10, 3600)
    async with request.app.state.store.pool.acquire() as conn:
        for _ in range(5):
            code = new_code()
            try:
                await conn.execute("INSERT INTO whatsapp_links (user_id, code, code_expires, state) VALUES ($1, $2, now() + make_interval(hours => $3), 'pending') "
                                   "ON CONFLICT (user_id) DO UPDATE SET code = EXCLUDED.code, code_expires = EXCLUDED.code_expires, "
                                   "state = CASE WHEN whatsapp_links.state = 'active' THEN 'active' ELSE 'pending' END, updated_at = now()",
                                   ctx.user_id, code, CODE_HOURS)
                break
            except Exception as e:   # a code collision (unique), vanishingly rare: try another
                if "whatsapp_links_code_key" not in str(e):
                    raise
    await audit(request.app.state.store.pool, str(ctx.user_id), "whatsapp.code", None, ip_of(request))
    return _json(await member_state(request, ctx))


WELCOME = ("Hello from FinLit. You asked for your FinLit alerts on WhatsApp, so they will come to this number: the alerts you set to WhatsApp"
           " and, unless you switch them off, your automatic portfolio and screen alerts. At most a few messages a day.\n\n_" + FOOTER + "_")


@router.post("/api/me/whatsapp/use-mobile")
async def me_use_mobile(request: Request, ctx: Ctx = Depends(secure_ctx)):
    """Owner's request of 20 Dec 2026: send alerts to the mobile number the member gave at sign-up (users.mobile, migration 138). Only when the
    member presses the button (that press is the opt-in: FinLit never starts a chat with a member who has not asked), only if the number is on
    WhatsApp, and at most WHATSAPP_NEW_DAILY new chats a day for the whole number (first messages are what WhatsApp watches most)."""
    if not enabled():
        raise fail(503, "not_available", "WhatsApp alerts are not switched on yet. Your bell and e-mail alerts work as before.")
    if not ctx_paid(ctx):
        raise fail(403, "plan_required", "WhatsApp alerts are part of every paid plan.", plan="silver")
    await limit(request, "wa_mobile", str(ctx.user_id), 5, 3600)
    pool = request.app.state.store.pool
    async with pool.acquire() as conn:
        mobile = await conn.fetchval("SELECT mobile FROM users WHERE id = $1", ctx.user_id)
        if not mobile:
            raise fail(409, "no_mobile", "Your account has no mobile number. Use the code instead: send START and the code from your WhatsApp.")
        new_today = await conn.fetchval("SELECT count(*) FROM whatsapp_links WHERE via = 'mobile' AND verified_at > now() - interval '24 hours'")
        if new_today >= conf()["new_daily"]:
            raise fail(429, "busy", "Many members connected today. Please try again tomorrow, or connect now by sending START and a code from your WhatsApp.")
    w = Waha()
    if (await w.session())["status"] != "WORKING":
        raise fail(503, "gateway_down", "FinLit's WhatsApp is not connected just now. Please try again later; your bell alerts keep working.")
    chat, err = await w.exists(re.sub(r"\D", "", mobile))
    if err == "not_on_whatsapp":
        raise fail(409, "not_on_whatsapp", f"{mask(mobile)} is not on WhatsApp. Use the code from the WhatsApp you have instead.")
    if err or not chat:
        raise fail(502, "gateway_error", "WhatsApp could not be reached just now. Please try again in a minute.")
    async with pool.acquire() as conn:
        busy = await conn.fetchval("SELECT user_id FROM whatsapp_links WHERE chat_id = $1 AND state = 'active' AND user_id <> $2", chat, ctx.user_id)
        if busy:
            raise fail(409, "in_use", "This WhatsApp number already gets another FinLit account's alerts. Reply STOP on it first.")
        send_err = await w.send(chat, WELCOME)
        await log(conn, "out", WELCOME, user_id=ctx.user_id, chat_id=chat, status="failed" if send_err else "ok", error=send_err)
        if send_err:
            raise fail(502, "gateway_error", "The first message could not be sent. Please try again in a minute.")
        start_id = await conn.fetchval("SELECT coalesce(max(id), 0) FROM notifications WHERE user_id = $1", ctx.user_id)
        await conn.execute("INSERT INTO whatsapp_links (user_id, state, chat_id, number, via, last_sent_id, verified_at) VALUES ($1, 'active', $2, $3, 'mobile', $4, now()) "
                           "ON CONFLICT (user_id) DO UPDATE SET state = 'active', chat_id = $2, number = $3, via = 'mobile', code = NULL, code_expires = NULL, "
                           "last_sent_id = $4, verified_at = now(), stopped_at = NULL, updated_at = now()", ctx.user_id, chat, mobile, start_id)
    await audit(pool, str(ctx.user_id), "whatsapp.use_mobile", None, ip_of(request))
    return _json(await member_state(request, ctx))


class Prefs(BaseModel):
    auto: bool


@router.put("/api/me/whatsapp")
async def me_prefs(body: Prefs, request: Request, ctx: Ctx = Depends(secure_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        n = await conn.execute("UPDATE whatsapp_links SET auto = $2, updated_at = now() WHERE user_id = $1", ctx.user_id, body.auto)
    if n.endswith(" 0"):
        raise fail(404, "not_connected", "Connect WhatsApp first.")
    return _json(await member_state(request, ctx))


@router.delete("/api/me/whatsapp")
async def me_stop(request: Request, ctx: Ctx = Depends(secure_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE whatsapp_links SET state = 'stopped', code = NULL, code_expires = NULL, stopped_at = now(), updated_at = now() "
                           "WHERE user_id = $1", ctx.user_id)
    await audit(request.app.state.store.pool, str(ctx.user_id), "whatsapp.stop", None, ip_of(request))
    return _json(await member_state(request, ctx))


# ------------------------------------------------------------------------------------------------------------------------------ Console

async def counts(conn) -> Dict[str, Any]:
    links = {r["state"]: r["n"] for r in await conn.fetch("SELECT state, count(*) AS n FROM whatsapp_links GROUP BY state")}
    day = await conn.fetchrow("SELECT count(*) FILTER (WHERE direction = 'out' AND status = 'ok') AS sent, "
                              "count(*) FILTER (WHERE direction = 'out' AND status = 'failed') AS failed, "
                              "count(*) FILTER (WHERE direction = 'in') AS received FROM whatsapp_log WHERE created_at > now() - interval '24 hours'")
    last = await conn.fetchrow("SELECT body, error, created_at FROM whatsapp_log WHERE direction = 'status' ORDER BY id DESC LIMIT 1")
    return {"active": links.get("active", 0), "pending": links.get("pending", 0), "stopped": links.get("stopped", 0),
            "sent24h": day["sent"], "failed24h": day["failed"], "received24h": day["received"],
            "lastEvent": {"status": last["body"], "detail": last["error"], "at": last["created_at"].isoformat()} if last else None}


@admin.get("")
async def admin_status(request: Request, ctx: Ctx = Depends(admin_ctx)):
    c = conf()
    s = await Waha(c).session() if enabled() else {"status": "NOT_CONFIGURED", "me": None, "error": None}
    async with request.app.state.store.pool.acquire() as conn:
        n = await counts(conn)
    return _json({"configured": enabled(), "hookKey": bool(c["hook_key"]), "session": c["session"], "status": s["status"], "error": s["error"],
                  "me": s["me"], "number": ("+" + await bot_number()) if enabled() and await bot_number() else None,
                  "caps": {"memberDaily": c["member_daily"], "daily": c["daily_cap"]}, **n})


@admin.get("/qr")
async def admin_qr(request: Request, ctx: Ctx = Depends(admin_ctx)):
    if not enabled():
        raise fail(503, "not_configured", "Set WAHA_URL and WAHA_API_KEY on the server first.")
    img, err = await Waha().qr()
    if err:
        raise fail(409, "no_qr", err)
    return _json({"image": img})


@admin.post("/{action}")
async def admin_action(action: str, request: Request, ctx: Ctx = Depends(admin_ctx)):
    if action not in ("start", "stop", "logout", "test"):
        raise fail(404, "unknown", "Unknown action.")
    if not enabled():
        raise fail(503, "not_configured", "Set WAHA_URL and WAHA_API_KEY on the server first.")
    w = Waha()
    if action == "test":
        async with request.app.state.store.pool.acquire() as conn:
            link = await conn.fetchrow("SELECT chat_id FROM whatsapp_links WHERE user_id = $1 AND state = 'active'", ctx.user_id)
            if not link:
                raise fail(409, "not_connected", "Connect your own WhatsApp on the Alerts page first; the test goes only to you.")
            text = compose([{"title": "Test message", "body": "WhatsApp alerts are working.", "link": "/alerts"}], _site(request))
            err = await w.send(link["chat_id"], text)
            await log(conn, "out", text, user_id=ctx.user_id, chat_id=link["chat_id"], status="failed" if err else "ok", error=err)
    else:
        err = await getattr(w, action)()
    await audit(request.app.state.store.pool, str(ctx.user_id), "whatsapp." + action, None, ip_of(request), error=err)
    if err:
        raise fail(502, "gateway_error", err)
    _number_cache["at"] = 0.0
    return _json({"ok": True})


# ------------------------------------------------------------------------------------------------------------------------------ the sender job

PENDING_SQL = """
SELECT n.id, n.title, n.body, n.link, n.created_at
FROM notifications n LEFT JOIN alerts a ON a.id = n.alert_id
WHERE n.user_id = $1 AND n.id > $2 AND n.created_at > now() - make_interval(hours => $5)
  AND ((n.alert_id IS NOT NULL AND 'whatsapp' = ANY(a.channels))
       OR ($3 AND n.alert_id IS NULL AND n.kind = ANY($4::text[])))
  AND NOT EXISTS (SELECT 1 FROM alert_events e WHERE e.notification_id = n.id)   -- task #958: the new Alerts send their own
ORDER BY n.id LIMIT 50
"""


async def send_pending(pool, site: str, waha: Optional[Waha] = None, sleep=asyncio.sleep) -> Dict[str, Any]:
    """The whatsapp-send job: one batched message per connected paid member with fresh alerts, paced and capped."""
    c = conf()
    waha = waha or Waha(c)
    out: Dict[str, Any] = {"members": 0, "sent": 0, "failed": 0, "skipped_cap": 0, "skipped_plan": 0}
    s = await waha.session()
    out["session"] = s["status"]
    if s["status"] != "WORKING":
        out["status"] = "waiting"     # alerts stay in the bell; what is still fresh goes out once the number is linked again
        return out
    async with pool.acquire() as conn:
        links = await conn.fetch("SELECT l.user_id, l.chat_id, l.auto, l.last_sent_id, u.role, "
                                 "CASE WHEN u.plan_until IS NOT NULL AND u.plan_until < now() THEN 'free' ELSE u.plan END AS plan "
                                 "FROM whatsapp_links l JOIN users u ON u.id = l.user_id WHERE l.state = 'active' AND u.status = 'active' "
                                 "ORDER BY l.verified_at")
        sent_today = await conn.fetchval("SELECT count(*) FROM whatsapp_log WHERE direction = 'out' AND status = 'ok' "
                                         "AND created_at > date_trunc('day', now() AT TIME ZONE 'Asia/Kolkata') AT TIME ZONE 'Asia/Kolkata'")
    first = True
    for link in links:
        async with pool.acquire() as conn:
            top = await conn.fetchval("SELECT coalesce(max(id), 0) FROM notifications WHERE user_id = $1", link["user_id"])
            if not is_paid(link["plan"], link["role"]):
                out["skipped_plan"] += 1
                await conn.execute("UPDATE whatsapp_links SET last_sent_id = $2 WHERE user_id = $1", link["user_id"], top)
                continue
            items = [dict(r) for r in await conn.fetch(PENDING_SQL, link["user_id"], link["last_sent_id"], link["auto"], list(AUTO_KINDS), FRESH_HOURS)]
            if not items:
                if top > link["last_sent_id"]:
                    await conn.execute("UPDATE whatsapp_links SET last_sent_id = $2 WHERE user_id = $1", link["user_id"], top)
                continue
            mine = await conn.fetchval("SELECT count(*) FROM whatsapp_log WHERE user_id = $1 AND direction = 'out' AND status = 'ok' "
                                       "AND created_at > now() - interval '24 hours'", link["user_id"])
            if mine >= c["member_daily"] or sent_today >= c["daily_cap"]:
                out["skipped_cap"] += 1       # left waiting: the cursor does not move, and FRESH_HOURS drops them if the cap holds all day
                continue
            if not first:
                await sleep(random.uniform(*c["gap"]))
            first = False
            text = compose(items, site)
            await waha.typing(link["chat_id"], True)
            await sleep(min(4.0, 1.0 + len(text) / 400))
            err = await waha.send(link["chat_id"], text)
            await log(conn, "out", text, user_id=link["user_id"], chat_id=link["chat_id"], status="failed" if err else "ok", error=err)
            out["members"] += 1
            if err:
                out["failed"] += 1
                if "not as expected" in err or "unreachable" in err:
                    out["status"] = "gateway_lost"
                    break                    # the gateway went away mid-run: stop, keep the rest queued
                continue
            out["sent"] += 1
            sent_today += 1
            await conn.execute("UPDATE whatsapp_links SET last_sent_id = $2 WHERE user_id = $1", link["user_id"], max(i["id"] for i in items))
    out.setdefault("status", "ok")
    return out


async def prune(pool, days: int = 30) -> int:
    async with pool.acquire() as conn:
        r = await conn.execute("DELETE FROM whatsapp_log WHERE created_at < now() - make_interval(days => $1)", days)
    return int(r.split()[-1])
