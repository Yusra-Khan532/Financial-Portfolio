"""WhatsApp alerts (finlit/whatsapp.py): opt-in only by the member's own "START <code>", paid plans only, STOP at once, the webhook refused without its
HMAC, alerts batched into one message with the disclaimer, daily caps, nothing sent while the gateway is not linked. WAHA itself is faked here: every
call it would get is recorded, nothing leaves the test."""
import json
import time

import pytest

from finlit import whatsapp as W
from finlit.alertengine import CHANNELS
from finlit.alertapi import clean_channels
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, store  # noqa: F401  (fixtures)

HOOK_KEY = "test-hook-key"
CHAT = "919812345678@c.us"


class FakeWaha:
    def __init__(self, status="WORKING"):
        self.status, self.sent, self.calls, self.on_wa = status, [], [], True

    async def call(self, _self, method, path, **kw):
        self.calls.append((method, path))
        if path.startswith("/api/sessions/"):
            return {"status": self.status, "me": {"id": "919000000001@c.us"}}, None, 200
        if path == "/api/contacts/check-exists":
            d = kw["params"]["phone"]
            return ({"numberExists": True, "chatId": f"{d}@c.us"} if self.on_wa else {"numberExists": False}), None, 200
        if path == "/api/sendText":
            if self.status != "WORKING":
                return {"error": "Session status is not as expected"}, "HTTP 422: Session status is not as expected", 422
            self.sent.append((kw["json"]["chatId"], kw["json"]["text"]))
            return {"id": "x"}, None, 201
        return {}, None, 200


@pytest.fixture
def waha(monkeypatch):
    fake = FakeWaha()
    monkeypatch.setenv("WAHA_URL", "http://waha:3000")
    monkeypatch.setenv("WAHA_API_KEY", "k")
    monkeypatch.setenv("WAHA_HOOK_KEY", HOOK_KEY)
    monkeypatch.setenv("WHATSAPP_NUMBER", "")
    monkeypatch.setattr(W.Waha, "call", lambda self, m, p, **kw: fake.call(self, m, p, **kw))
    W._number_cache["at"] = 0.0
    return fake


async def hook(client, payload, key=HOOK_KEY, event="message", eid=None):
    raw = json.dumps({"id": eid or f"evt-{time.time_ns()}", "event": event, "session": "default", "payload": payload}).encode()
    return await client.post("/api/whatsapp/hook", content=raw, headers={"Content-Type": "application/json", "X-Webhook-Hmac": W.sign(raw, key),
                                                                          "X-Webhook-Hmac-Algorithm": "sha512"})


def msg(text, frm=CHAT, **kw):
    return {"id": f"m-{time.time_ns()}", "from": frm, "fromMe": False, "body": text, **kw}


async def _wipe(app):
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM whatsapp_log")
        await conn.execute("DELETE FROM whatsapp_links")


def test_channel_and_message_rules():
    assert "whatsapp" in CHANNELS and clean_channels(["whatsapp", "email"]) == ["app", "email", "whatsapp"]
    items = [{"title": f"RELIANCE crossed {i}", "body": "Price 1,300 is above your level.", "link": "/stocks/RELIANCE"} for i in range(7)]
    text = W.compose(items, "https://finlitventures.com")
    assert text.startswith("*FinLit alerts (7)*") and text.count("• ") == W.PER_MESSAGE and "+2 more" in text
    assert "https://finlitventures.com/stocks/RELIANCE" in text and "not investment advice" in text and "Reply STOP" in text
    assert W.START_RE.match(W.norm("START AB23CD")) and W.START_RE.match(W.norm(" start:  ab23cd ")) and not W.START_RE.match(W.norm("START"))
    assert W.STOP_RE.match(W.norm(" stop\n")) and not W.START_RE.match(W.norm("JOIN" + "\t" * 50000 + "x"))     # a long message is cut, never slow
    assert W.number_of(CHAT) == "+919812345678" and W.number_of("12345@lid") is None and W.mask("+919812345678") == "+91 ••••••5678"
    assert W.wa_link("919000000001", "AB23CD") == "https://wa.me/919000000001?text=START%20AB23CD"
    assert len(W.new_code()) == 6 and not set(W.new_code()) & set("01IO")


async def test_off_without_the_gateway(app, monkeypatch):  # noqa: F811
    monkeypatch.delenv("WAHA_URL", raising=False)
    monkeypatch.delenv("WAHA_HOOK_KEY", raising=False)
    gold = await signed_in(app, "wa-off@example.com", plan="gold")
    r = (await gold.get("/api/me/whatsapp")).json()
    assert r["available"] is False and r["state"] == "none"
    assert (await gold.post("/api/me/whatsapp/connect")).status_code == 503
    assert (await hook(gold, msg("START ABCDEF"))).status_code == 503


async def test_opt_in_needs_a_paid_plan_and_the_members_own_start(app, anon, waha):  # noqa: F811
    await _wipe(app)
    free = await signed_in(app, "wa-free@example.com")
    r = await free.post("/api/me/whatsapp/connect")
    assert r.status_code == 403 and r.json()["detail"]["status"] == "plan_required"
    assert (await anon.get("/api/me/whatsapp")).status_code == 401

    gold = await signed_in(app, "wa-gold@example.com", plan="gold")
    st = (await gold.post("/api/me/whatsapp/connect")).json()
    assert st["state"] == "pending" and len(st["code"]) == 6 and st["link"] == f"https://wa.me/919000000001?text=START%20{st['code']}"
    assert st["botNumber"] == "+919000000001"

    # the webhook is refused without the right signature
    assert (await hook(anon, msg(f"START {st['code']}"), key="wrong")).status_code == 401
    assert (await anon.post("/api/whatsapp/hook", json={"event": "message"})).status_code == 401
    # a wrong code: one polite reply, no link
    assert (await hook(anon, msg("START ZZZZZZ"))).json()["done"] == "bad_code"
    assert "not valid" in waha.sent[-1][1]
    # the right code from the member's own WhatsApp links it
    assert (await hook(anon, msg(f"start {st['code'].lower()}"))).json()["done"] == "connected"
    assert waha.sent[-1][0] == CHAT and "You're connected" in waha.sent[-1][1]
    me = (await gold.get("/api/me/whatsapp")).json()
    assert me["state"] == "active" and me["number"] == "+91 ••••••5678" and me["code"] is None
    # a repeated webhook delivery is dropped; messages from me, groups and status are ignored
    eid = "same-event"
    await hook(anon, msg("hello"), eid=eid)
    assert (await hook(anon, msg("hello"), eid=eid)).json()["done"] == "duplicate"
    assert (await hook(anon, msg("STOP", frm="1203630@g.us"))).json()["done"] == "ignored"
    assert (await hook(anon, msg("STOP", fromMe=True))).json()["done"] == "ignored"
    # STOP ends it at once
    assert (await hook(anon, msg("Stop"))).json()["done"] == "stopped"
    assert (await gold.get("/api/me/whatsapp")).json()["state"] == "stopped"
    # a session.status event is kept for the Console
    assert (await hook(anon, {"status": "WORKING"}, event="session.status")).status_code == 200


async def test_sender_batches_caps_and_waits_for_the_gateway(app, waha, monkeypatch):  # noqa: F811
    await _wipe(app)
    gold = await signed_in(app, "wa-send@example.com", plan="platinum")
    code = (await gold.post("/api/me/whatsapp/connect")).json()["code"]
    await hook(gold, msg(f"START {code}"))
    pool = app.state.store.pool
    async with pool.acquire() as conn:
        uid = await conn.fetchval("SELECT id FROM users WHERE email = 'wa-send@example.com'")
        aid_wa = await conn.fetchval("INSERT INTO alerts (user_id, symbol, metric, op, value, channels) VALUES ($1, 'TCS', 'price', 'above', 1, "
                                     "ARRAY['app','whatsapp']) RETURNING id", uid)
        aid_app = await conn.fetchval("INSERT INTO alerts (user_id, symbol, metric, op, value, channels) VALUES ($1, 'INFY', 'price', 'above', 1, "
                                      "ARRAY['app']) RETURNING id", uid)
        ins = "INSERT INTO notifications (user_id, alert_id, symbol, kind, title, body, link) VALUES ($1, $2, $3, $4, $5, 'b', '/stocks/X')"
        await conn.execute(ins, uid, aid_wa, "TCS", "alert", "TCS above 1")          # chosen for WhatsApp: sent
        await conn.execute(ins, uid, aid_app, "INFY", "alert", "INFY above 1")       # in-app only: not sent
        await conn.execute(ins, uid, None, None, "screen", "New match in your screen")   # automatic: sent while auto is on
        await conn.execute(ins, uid, None, None, "system", "Plan updated")           # system notes never go to WhatsApp
        await conn.execute("INSERT INTO notifications (user_id, alert_id, kind, title, created_at) VALUES ($1, $2, 'alert', 'Old one', now() - interval '2 days')",
                           uid, aid_wa)                                                   # stale: never sent late
    slept = []

    async def nosleep(s):
        slept.append(s)
    waha.sent.clear()
    out = await W.send_pending(pool, "https://finlitventures.com", sleep=nosleep)
    assert out["sent"] == 1 and out["status"] == "ok"
    text = waha.sent[-1][1]
    assert "TCS above 1" in text and "New match in your screen" in text and "INFY" not in text and "Plan updated" not in text and "Old one" not in text
    # nothing new: nothing sent again
    assert (await W.send_pending(pool, "https://finlitventures.com", sleep=nosleep))["sent"] == 0
    # auto off: automatic ones stay in the bell only
    assert (await gold.put("/api/me/whatsapp", json={"auto": False})).json()["auto"] is False
    async with pool.acquire() as conn:
        await conn.execute(ins, uid, None, None, "screen", "Another match")
    assert (await W.send_pending(pool, "https://finlitventures.com", sleep=nosleep))["sent"] == 0
    # the daily cap holds a member's alerts back
    monkeypatch.setenv("WHATSAPP_MEMBER_DAILY", "1")
    async with pool.acquire() as conn:
        await conn.execute(ins, uid, aid_wa, "TCS", "alert", "TCS above 2")
    assert (await W.send_pending(pool, "https://finlitventures.com", sleep=nosleep))["skipped_cap"] == 1
    monkeypatch.setenv("WHATSAPP_MEMBER_DAILY", "20")
    # gateway not linked: waits, nothing lost
    waha.status = "SCAN_QR_CODE"
    assert (await W.send_pending(pool, "https://finlitventures.com", sleep=nosleep))["status"] == "waiting"
    waha.status = "WORKING"
    assert (await W.send_pending(pool, "https://finlitventures.com", sleep=nosleep))["sent"] == 1 and "TCS above 2" in waha.sent[-1][1]
    # a lapsed plan stops sending
    async with pool.acquire() as conn:
        await conn.execute("UPDATE users SET plan = 'free' WHERE id = $1", uid)
        await conn.execute(ins, uid, aid_wa, "TCS", "alert", "TCS above 3")
    assert (await W.send_pending(pool, "https://finlitventures.com", sleep=nosleep))["skipped_plan"] == 1
    # leaving from the account page
    assert (await gold.delete("/api/me/whatsapp")).json()["state"] == "stopped"


async def test_console_routes_are_admin_only(app, anon, waha):  # noqa: F811
    from finlit.auth import crypto
    for method, path in (("get", "/api/admin/whatsapp"), ("get", "/api/admin/whatsapp/qr"), ("post", "/api/admin/whatsapp/start")):
        assert (await getattr(anon, method)(path)).status_code in (401, 403), path
    member = await signed_in(app, "wa-member@example.com", plan="gold")
    assert (await member.get("/api/admin/whatsapp")).status_code == 403
    a = await make_admin(app, "wa-boss@example.com")
    secret = (await a.post("/api/me/mfa/setup")).json()["secret"]
    assert (await a.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    st = (await a.get("/api/admin/whatsapp")).json()
    assert st["configured"] is True and st["status"] == "WORKING" and st["number"] == "+919000000001" and "active" in st
    assert (await a.post("/api/admin/whatsapp/start")).status_code == 200
    assert (await a.post("/api/admin/whatsapp/test")).status_code == 409        # the test goes only to the admin's own linked WhatsApp
    assert (await a.post("/api/admin/whatsapp/nope")).status_code == 404


async def test_use_the_sign_up_mobile_with_one_tap(app, waha, monkeypatch):  # noqa: F811
    """Owner, 20 Dec 2026: members gave their mobile at sign-up, so a paid member can send alerts there with one tap (that tap is the opt-in)."""
    await _wipe(app)
    pool = app.state.store.pool
    free = await signed_in(app, "wa-mob-free@example.com")
    assert (await free.post("/api/me/whatsapp/use-mobile")).status_code == 403          # paid plans only
    gold = await signed_in(app, "wa-mob@example.com", plan="gold")
    async with pool.acquire() as conn:
        await conn.execute("UPDATE users SET mobile = NULL WHERE mobile = '+919812345670'")
        await conn.execute("UPDATE users SET mobile = NULL WHERE lower(email) = 'wa-mob@example.com'")
    assert (await gold.post("/api/me/whatsapp/use-mobile")).json()["detail"]["status"] == "no_mobile"
    async with pool.acquire() as conn:
        await conn.execute("UPDATE users SET mobile = '+919812345670' WHERE lower(email) = 'wa-mob@example.com'")
    st = (await gold.get("/api/me/whatsapp")).json()
    assert st["mobile"] == "+91 ••••••5670" and st["state"] == "none"               # the card can offer the number, masked
    waha.on_wa = False
    assert (await gold.post("/api/me/whatsapp/use-mobile")).json()["detail"]["status"] == "not_on_whatsapp"
    waha.on_wa = True
    waha.status = "SCAN_QR_CODE"
    assert (await gold.post("/api/me/whatsapp/use-mobile")).status_code == 503         # the gateway is not linked: nothing changes
    waha.status = "WORKING"
    waha.sent.clear()
    st = (await gold.post("/api/me/whatsapp/use-mobile")).json()
    assert st["state"] == "active" and st["via"] == "mobile" and st["number"] == "+91 ••••••5670"
    assert waha.sent == [("919812345670@c.us", W.WELCOME)] and "Reply STOP" in W.WELCOME
    # STOP from that WhatsApp ends it, as for the code route
    assert (await hook(gold, msg("STOP", frm="919812345670@c.us"))).json()["done"] == "stopped"
    # the daily cap on new chats
    monkeypatch.setenv("WHATSAPP_NEW_DAILY", "1")
    assert (await gold.post("/api/me/whatsapp/use-mobile")).json()["detail"]["status"] == "busy"
