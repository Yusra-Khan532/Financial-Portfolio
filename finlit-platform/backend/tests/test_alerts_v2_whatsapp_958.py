"""Task #958, step 6: WhatsApp through Meta with a fake sender: the code, the queue (quiet hours, pause, limits, tries), STOP and START, Meta's events twice and
out of order, and that no number, code or token stands in a log. Test cases 26 to 33 and 58 of the pack."""
import asyncio
import logging
import re
from datetime import datetime, time, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from finlit.alerts2 import contacts, deliver, fire, jobs, meta, options
from finlit.alerts2.text import IST
from finlit.auth.crypto import encrypt_secret
from test_alerts_v2_runs_958 import World, at
from test_auth import anon, app  # noqa: F401  (fixtures)
from test_integration import ingested, store  # noqa: F401  (fixtures)

KEY = "test-secret-key-of-32-characters-or-more"
db = pytest.mark.integration


# ------------------------------------------------------------------------------------------------------------------ without a database

def test_the_templates_keep_metas_rules():
    for name, t in meta.TEXT.items():
        n = len(set(re.findall(r"\{\{(\d+)\}\}", t)))
        assert [int(x) for x in re.findall(r"\{\{(\d+)\}\}", t)] == list(range(1, n + 1)), name
        assert not t.startswith("{{") and not t.endswith("}}") and not re.search(r"\}\}\s*\{\{\d+\}\}$", t) and len(t) < 600, name
        assert not re.search(r"\b(buy|sell|hold|best|target|upgrade|offer|discount)\b", t, re.I), name
    assert len(meta.FOOTER) <= 60 and "{{" not in meta.FOOTER and len(meta.BUTTON) <= 25
    assert set(meta.TEXT) | {"finlit_code"} == set(options.OPTIONS["templates"][0])


def test_variables_fit():
    v = meta.fitted("finlit_held", ["12", "a\n b\t  c " + "x" * 2000])
    assert v[0] == "12" and v[1].startswith("a b c x") and len(meta.body("finlit_held", v)) <= 1024
    assert meta.fitted("finlit_price_move", ["Malabar Shipping", "up", "5.4%", "₹611.75", ""])[4] == "-"


def test_the_json_of_a_message_and_the_signature():
    j = meta.template_json("+919812345678", "finlit_code", ["123456"], "123456", "code")
    assert j["to"] == "919812345678" and j["template"]["components"] == [{"type": "body", "parameters": [{"type": "text", "text": "123456"}]},
                                                                          {"type": "button", "sub_type": "url", "index": "0", "parameters": [{"type": "text", "text": "123456"}]}]
    raw, head = meta.sign({"a": 1}, "s3")
    assert meta.signed(raw, head, "s3") and not meta.signed(raw + b" ", head, "s3") and not meta.signed(raw, head, "other") and not meta.signed(raw, "", "s3") and not meta.signed(raw, head, "") and not meta.signed(raw, "sha256=é", "s3")


async def test_the_real_sender_reads_metas_answers(caplog):
    caplog.set_level(logging.DEBUG)
    answers = [httpx.Response(200, json={"messages": [{"id": "wamid.1"}]}), httpx.Response(400, json={"error": {"code": 131026, "message": "number 919812345678"}}), httpx.Response(500, text="<html>"), httpx.ReadTimeout("slow"), httpx.ConnectError("no")]
    seen = []

    def handler(req):
        seen.append(req)
        a = answers[len(seen) - 1]
        if isinstance(a, Exception):
            raise a
        return a
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        s = meta.MetaSender({"token": "TOK-SECRET", "phone_id": "55", "version": "v27.0"}, client)
        got = [await s.template("+919812345678", "finlit_held", ["2", "a"], "e_1", "m1.1") for _ in answers]
    assert got == [meta.Sent(True, "wamid.1"), meta.Sent(False, error="meta:131026"), meta.Sent(False, error="meta:500", unsure=True), meta.Sent(False, error="no answer", unsure=True), meta.Sent(False, error="meta:unreachable")]
    assert str(seen[0].url) == "https://graph.facebook.com/v27.0/55/messages" and seen[0].headers["authorization"] == "Bearer TOK-SECRET"
    assert "9812345678" not in caplog.text and "TOK-SECRET" not in caplog.text


def test_keys_decide(monkeypatch):
    for k in ("META_WA_TOKEN", "META_WA_PHONE_ID", "META_WA_APP_SECRET", "META_WA_VERIFY_TOKEN", "WHATSAPP_META_FAKE"):
        monkeypatch.delenv(k, raising=False)
    assert meta.sender() is None
    monkeypatch.setenv("WHATSAPP_META_FAKE", "1")
    assert meta.sender() is meta.FAKE
    monkeypatch.setenv("ENVIRONMENT", "production")
    assert meta.sender() is None                     # never in production
    for k in ("META_WA_TOKEN", "META_WA_PHONE_ID", "META_WA_APP_SECRET", "META_WA_VERIFY_TOKEN"):
        monkeypatch.setenv(k, "x")
    assert isinstance(meta.sender(), meta.MetaSender)


def test_quiet_hours():
    a, b = time(20), time(8)
    assert deliver.quiet_end(at(21), a, b) == at(8) + timedelta(days=1) and deliver.quiet_end(at(7, 59), a, b) == at(8) and deliver.quiet_end(at(8), a, b) is None and deliver.quiet_end(at(19, 59), a, b) is None
    assert deliver.quiet_end(at(13), time(12), time(14)) == at(14) and deliver.quiet_end(at(13), None, None) is None


def test_words_of_a_reply():
    for w in ("stop", "Stop.", "STOP!!", "please stop", "Stop these messages", "unsubscribe"):
        assert contacts.STOP.fullmatch(contacts.said({"text": {"body": w}})), w
    for w in ("Don't stop", "what is a stop loss", "", "hello"):
        assert not contacts.STOP.fullmatch(contacts.said({"text": {"body": w}})), w
    assert contacts.said({"button": {"text": "STOP"}}) == "STOP" and contacts.said({"image": {}}) == ""


def test_the_page_shows_the_words_that_are_kept():
    src = (Path(__file__).parents[2] / "frontend/src/alerts2/dialogs.tsx").read_text()
    assert f'AGREED = "{contacts.AGREED[0]}"' in src


# ------------------------------------------------------------------------------------------------------------------ the queue, on a real database

class Phone(World):
    def __init__(self, store):  # noqa: F811
        super().__init__(store)
        self.wa = meta.FakeSender()

    async def on(self, name="asha", phone="+919812345678", plan="platinum"):
        u = await self.member(name, plan)
        await self.sql("INSERT INTO whatsapp_contacts (user_id, phone_enc, phone_hash, phone_end, agreed_text, agreed_at, confirmed_at, changed_at) VALUES ($1, $2, $3, $4, 'yes', now(), $5, $5)",
                       u, encrypt_secret(KEY, phone), contacts.number_hash(KEY, phone), phone[-4:], at(8) - timedelta(days=9))
        return u

    async def alert(self, u, n, now, counts=True, name=None, **kw):
        async with self.pool.acquire() as conn:
            return await fire.save(conn, [fire.Event(u, "price_above", f"{name or 'Satpura'} went above ₹{n}", "b", f"k{n}", {"name": name or "Satpura", "what": f"went above ₹{n}", "latest": "₹1", "as_of": "23 Dec", "line": "l"},
                                                     "whatsapp", counts=counts, **kw)], now, await options.read(conn))

    async def send(self, now):
        return await deliver.run(self.store, KEY, now, self.wa, self.tell)

    async def event(self, status, wid, mark=None, **kw):
        d = {"entry": [{"changes": [{"field": "messages", "value": {"metadata": {"phone_number_id": "55"}, "statuses": [{"id": wid, "status": status, "recipient_id": "919812345678", "biz_opaque_callback_data": mark, **kw}]}}]}]}
        return await contacts.take(self.store, KEY, "55", d)

    async def write(self, words_, when, number="919812345678", **kw):
        m = {"from": number, "timestamp": str(int(when.timestamp())), "type": "text", "text": {"body": words_}, **kw}
        d = {"entry": [{"changes": [{"field": "messages", "value": {"metadata": {"phone_number_id": "55"}, "messages": [{k: v for k, v in m.items() if v is not None}]}}]}]}
        return [t for _, t in (await contacts.take(self.store, KEY, "55", d))[0]]

    async def states(self):
        return [(r["status"], r["reason"]) for r in await self.queue()]


@pytest.fixture
async def p(store):  # noqa: F811
    await store.redis.flushdb()
    x = Phone(store)
    await x.sql("UPDATE feature_flags SET enabled = true WHERE name = 'alerts_v2'")
    return x


@db
async def test_a_message_goes_once_with_its_button(p):
    u = await p.on()
    (e,), now = await p.alert(u, 155, at(11)), at(11)
    a, b = await asyncio.gather(p.send(now), p.send(now))                 # two runs at once
    assert a["sent"] + b["sent"] == 1 and len(p.wa.sent) == 1
    to, name, v, button, mark = p.wa.sent[0]
    assert (to, name, v, button) == ("+919812345678", "finlit_ready_alert", ["Satpura", "went above ₹155", "₹1", "23 Dec"], f"e_{e}") and re.fullmatch(r"m\d+\.1", mark)
    assert await p.states() == [("sent", None)] and (await p.send(at(11, 5)))["sent"] == 0


@db
async def test_quiet_hours_hold_and_send_one_message(p):
    u = await p.on()
    await p.alert(u, 1, at(21))
    await p.alert(u, 2, at(22), name="Malabar")
    await p.send(at(22))
    assert await p.states() == [("held", "quiet")] * 2 and not p.wa.sent
    assert {r["send_after"].astimezone(IST) for r in await p.queue()} == {at(8) + timedelta(days=1)}
    await p.send(at(8) + timedelta(days=1))
    assert [x[1:3] for x in p.wa.sent] == [("finlit_held", ["2", "Satpura went above ₹1, Malabar went above ₹2"])]
    assert await p.states() == [("sent", None), ("skipped", "joined")] and [r["n"] for r in await p.queue()] == [2, 0]


@db
async def test_a_short_pause_waits_and_a_long_one_does_not_send_old_alerts(p):
    u = await p.on()
    await p.sql("INSERT INTO alert_settings (user_id, paused_from, paused_until) VALUES ($1, $2, 'infinity')", u, at(10))
    await p.alert(u, 1, at(11))
    await p.send(at(11))
    assert await p.states() == [("held", "pause")]
    await p.sql("UPDATE alert_settings SET paused_until = $2 WHERE user_id = $1", u, at(13))          # the member resumes after two hours
    await p.send(at(13))
    assert len(p.wa.sent) == 1
    await p.sql("UPDATE alert_settings SET paused_until = 'infinity' WHERE user_id = $1", u)
    await p.alert(u, 2, at(14))
    for h in (14, 20, 30, 39):
        await p.send(at(0) + timedelta(hours=h))
    assert (await p.states())[1] == ("skipped", "pause") and len(p.wa.sent) == 1


@db
async def test_three_more_tries_then_kept_here(p):
    from finlit.alerts2.service import place
    u = await p.on()
    await p.alert(u, 1, at(11))
    p.wa.fail = meta.Sent(False, error="meta:131026")
    for m in (0, 1, 5, 10, 15, 29, 30, 31, 60):
        await p.send(at(11, 0) + timedelta(minutes=m))
    assert len(p.wa.sent) == 4 and await p.states() == [("failed", "meta:131026")]
    assert place({"channel": "whatsapp", "wa": "failed", "wa_reason": "meta:131026"})["text"] == "WhatsApp failed, kept here"
    assert await p.sql("SELECT 1 FROM alert_events") and not (await p.sql("SELECT count(*) FROM alert_messages WHERE sent_at IS NOT NULL"))[0][0]
    assert len(p.told) == 1 and "131026" in p.told[0][1] and "98123" not in p.told[0][1]


@db
async def test_no_answer_waits_for_metas_event(p):
    u = await p.on()
    await p.alert(u, 1, at(11))
    await p.alert(u, 2, at(11))
    p.wa.fail = meta.Sent(False, error="no answer", unsure=True)
    await p.send(at(11))
    assert await p.states() == [("sending", None)] * 2
    await p.event("delivered", "wamid.9", p.wa.sent[0][4])                # Meta had it after all
    p.wa.fail = None
    await p.send(at(11, 5))
    assert len(p.wa.sent) == 2
    await p.send(at(11, 11))                                               # the other: tried again after 10 minutes
    assert len(p.wa.sent) == 3 and await p.states() == [("delivered", None), ("sent", None)]


@db
async def test_events_twice_and_out_of_order(p):
    u = await p.on()
    await p.alert(u, 1, at(11))
    await p.send(at(11))
    wid = "wamid.fake.1"
    for s in ("read", "delivered", "sent", "read", "failed", "delivered"):
        await p.event(s, wid)
        assert await p.states() == [("read", None)]
    assert (await p.sql("SELECT count(*) FROM alert_messages WHERE counts AND sent_at IS NOT NULL"))[0][0] == 1
    await p.alert(u, 2, at(11, 1))
    await p.send(at(11, 1))
    for _ in range(3):                                                     # one failure told three times is one failure
        await p.event("failed", "wamid.fake.2", p.wa.sent[1][4], errors=[{"code": 131049}])
    r = (await p.queue())[1]
    assert (r["status"], r["reason"], r["tries"], r["sent_at"]) == ("waiting", "meta:131049", 1, None)


@db
async def test_only_a_number_of_metas_error_reaches_the_log(p, caplog):
    for code in ("1\nERROR all is lost", "131026", 131049, None, ["x"]):
        await p.event("failed", "wamid.unknown", "code", errors=[{"code": code}])
    assert [r.getMessage() for r in caplog.records if "was not delivered" in r.getMessage()] == [f"a WhatsApp code was not delivered: meta:{c}" for c in (None, 131026, 131049, None, None)]


@db
async def test_the_months_limit_and_its_two_notices(p):
    u = await p.on()
    async with p.pool.acquire() as conn:
        await options.put(conn, "whatsapp_per_month", {**options.OPTIONS["whatsapp_per_month"][0], "platinum": 5}, "t")
    for n in range(1, 8):
        await p.alert(u, n, at(11, n))
        await p.send(at(11, n))
    names = [x[1] for x in p.wa.sent]
    assert names.count("finlit_ready_alert") == 5 and [x[2] for x in p.wa.sent if x[1] == "finlit_limit"] == [["4", "5", "1 January"], ["5", "5", "1 January"]]
    assert (await p.sql("SELECT count(*) FROM alert_messages WHERE reason = 'limit'"))[0][0] == 2 and (await p.sql("SELECT count(*) FROM alert_events"))[0][0] == 9
    later = datetime(2027, 1, 1, 9, tzinfo=IST)
    await p.alert(u, 99, later)
    await p.send(later)
    assert p.wa.sent[-1][2][1] == "went above ₹99"                         # the first of the month: it starts again


@db
async def test_stop_and_start(p):
    u = await p.on()
    await p.alert(u, 1, at(11))
    assert await p.write("Stop.", at(11)) == [contacts.STOPPED] and await p.write("STOP", at(11)) == []
    await p.send(at(11))
    assert not p.wa.sent and await p.states() == [("skipped", "off")]
    assert await p.write("START", at(10)) == []                            # an older START that comes late
    assert await p.write("start", at(12)) == [contacts.STARTED] and await p.write("STOP", at(11)) == []     # the same for an older STOP
    await p.alert(u, 2, at(12))
    await p.send(at(12))
    assert len(p.wa.sent) == 1
    now = datetime.now(timezone.utc)
    assert await p.write("hello", now) == [contacts.ONLY_ALERTS] and await p.write("who is this", now) == []
    assert await p.write("START", now, "917000000001") == [contacts.ONLY_ALERTS] and await p.write("hi", now, "917000000001") == []      # never confirmed here
    assert await p.write("hi", now - timedelta(days=3), "917000000002") == []


@db
async def test_stop_without_the_number(p):
    await p.on()
    await p.event("sent", "wamid.x", recipient_user_id="IN.123")           # a delivery tells Meta's id of the person
    assert await p.write("STOP", at(11), None, from_user_id="IN.999") == []
    assert await p.write("STOP", at(11), None, from_user_id="IN.123") == [contacts.STOPPED]
    assert (await p.sql("SELECT stopped_at FROM whatsapp_contacts"))[0][0]


@db
async def test_off_switch_plan_and_old(p):
    u, free = await p.on(), await p.on("ravi", "+919812345679", "free")
    await p.alert(u, 1, at(11))
    await p.alert(free, 1, at(11))
    async with p.pool.acquire() as conn:
        await options.put(conn, "whatsapp_sending", False, "t")
    assert (await p.send(at(11)))["status"] == "stopped" and not p.wa.sent
    async with p.pool.acquire() as conn:
        await options.put(conn, "whatsapp_sending", True, "t")
    await p.send(at(11) + timedelta(days=1, minutes=1))
    assert not p.wa.sent and await p.states() == [("skipped", "old"), ("skipped", "off")]
    await p.sql("UPDATE feature_flags SET enabled = false WHERE name = 'alerts_v2'")
    assert (await p.send(at(11)))["status"] == "off"


@db
async def test_template_changes_are_told(p):
    d = {"entry": [{"changes": [{"field": "template_category_update", "value": {"message_template_name": "finlit_weekly", "correct_category": "MARKETING", "new_category": "UTILITY"}},
                                {"field": "message_template_status_update", "value": {"message_template_name": "finlit_held", "event": "REJECTED", "reason": "INVALID_FORMAT"}},
                                {"field": "message_template_status_update", "value": {"message_template_name": "finlit_held", "event": "APPROVED"}}]}, "x", {"changes": None}]}
    _, notes = await contacts.take(p.store, KEY, "55", d)
    assert len(notes) == 2 and "MARKETING in 24 hours" in notes[0][2] and "rejected" in notes[1][1]
    for junk in (None, [], {"entry": 5}, {"entry": [{"changes": [{"field": "messages", "value": {"metadata": {"phone_number_id": "55"}, "statuses": [{"status": "sent"}, {"id": "x", "status": "failed", "errors": ["a"]}], "messages": [{}, {"from": "1"}]}}]}]}):
        assert await contacts.take(p.store, KEY, "55", junk) == ([], [])


@db
async def test_an_unconfirmed_number_is_not_kept(p):
    u = await p.on()
    await p.sql("UPDATE whatsapp_contacts SET confirmed_at = NULL, agreed_at = $1", at(8))
    async with p.pool.acquire() as conn:
        await jobs.tidy(conn, at(7) + timedelta(days=1))
        assert await conn.fetchval("SELECT 1 FROM whatsapp_contacts WHERE user_id = $1", u)
        await jobs.tidy(conn, at(9) + timedelta(days=1))
        assert not await conn.fetchval("SELECT 1 FROM whatsapp_contacts WHERE user_id = $1", u)


# ------------------------------------------------------------------------------------------------------------------ the page's calls and Meta's address

WA = "/api/alerts/v2/whatsapp"
AGREE = contacts.AGREED[0]


@pytest.fixture
def fake(monkeypatch):
    f = meta.FakeSender()
    monkeypatch.setattr(meta, "sender", lambda: f)
    for k, v in (("META_WA_APP_SECRET", "app-secret"), ("META_WA_VERIFY_TOKEN", "verify-me"), ("META_WA_PHONE_ID", "55")):
        monkeypatch.setenv(k, v)
    return f


async def ready(app):  # noqa: F811
    await app.state.store.redis.flushdb()
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE feature_flags SET enabled = true WHERE name = 'alerts_v2'")
        await conn.execute("UPDATE users SET plan = 'platinum', plan_until = now() + interval '1 year'")
    await app.state.store.redis.flushdb()


async def soon(app):  # noqa: F811
    """A minute later: the one-a-minute count is over."""
    r = app.state.store.redis
    for k in await r.keys("*wacode1*"):
        await r.delete(k)


def status(r):
    return r.status_code, (r.json().get("detail") or {}).get("status")


@db
async def test_connect_wrong_codes_and_off(app, anon, fake, caplog):  # noqa: F811
    from test_auth import signed_in
    caplog.set_level(logging.DEBUG)
    c = await signed_in(app)
    await ready(app)
    assert status(await c.post(WA + "/start", json={"phone": "12345", "agreed_text": AGREE})) == (400, "bad_phone")
    assert status(await c.post(WA + "/start", json={"phone": "98123 45678", "agreed_text": "no"})) == (400, "bad_choice")
    r = await c.post(WA + "/start", json={"phone": "98123 45678", "agreed_text": AGREE})
    assert r.json() == {"phone_end": "5678", "minutes": 10} and fake.sent[0][:2] == ("+919812345678", "finlit_code")
    code = fake.sent[0][2][0]
    assert status(await c.post(WA + "/start", json={"phone": "9812345678", "agreed_text": AGREE})) == (429, "too_many")
    wrong = f"{(int(code) + 1) % 1_000_000:06d}"
    said = [(await c.post(WA + "/verify", json={"code": wrong})).json()["detail"]["detail"] for _ in range(6)]
    assert said[0] == "That code is not right. 4 tries left." and said[3] == "That code is not right. 1 try left." and said[4] == said[5] == "That was 5 tries. Ask for a new code."
    assert status(await c.post(WA + "/verify", json={"code": code})) == (400, "code_over")                 # the right one is too late now
    await soon(app)
    await c.post(WA + "/start", json={"phone": "9812345678", "agreed_text": AGREE})
    new = fake.sent[1][2][0]
    async with app.state.store.pool.acquire() as conn:
        row = dict(await conn.fetchrow("SELECT * FROM whatsapp_contacts"))
        assert not any("9812345678" in str(v) or new == str(v) for v in row.values()) and row["agreed_text"] == AGREE and row["agreed_at"]
    w = (await c.post(WA + "/verify", json={"code": f" {new} "})).json()
    assert (w["connected"], w["phone_end"], w["limit"]) == (True, "5678", 100)
    assert status(await c.post(WA + "/start", json={"phone": "9812345679", "agreed_text": AGREE})) == (409, "already_connected")
    page = (await c.get("/api/alerts/v2")).text
    assert "9812345678" not in page and "5678" in page
    assert (await c.delete(WA)).json()["connected"] is False
    async with app.state.store.pool.acquire() as conn:
        assert not await conn.fetchval("SELECT count(*) FROM whatsapp_contacts")
    assert "9812345678" not in caplog.text and new not in caplog.text and code not in caplog.text


@db
async def test_a_number_belongs_to_one_account(app, anon, fake):  # noqa: F811
    from test_auth import signed_in
    a, b = await signed_in(app), await signed_in(app, "ravi@example.com")
    await ready(app)
    async def start(c, n="9812345678"):
        await soon(app)
        return await c.post(WA + "/start", json={"phone": n, "agreed_text": AGREE})
    await start(b)
    code_b = fake.sent[-1][2][0]
    await start(a)
    assert (await a.post(WA + "/verify", json={"code": fake.sent[-1][2][0]})).status_code == 200          # a typed number holds nothing: who confirms first has it
    assert status(await b.post(WA + "/verify", json={"code": code_b})) == (409, "number_in_use")
    r = await start(b)
    assert status(r) == (409, "number_in_use") and "another FinLit account" in r.text


@db
async def test_five_codes_a_day_and_a_code_that_ends(app, anon, fake):  # noqa: F811
    from test_auth import signed_in
    c = await signed_in(app)
    await ready(app)
    got = []
    for _ in range(6):
        await soon(app)
        got.append(status(await c.post(WA + "/start", json={"phone": "9812345678", "agreed_text": AGREE})))
    assert got == [(200, None)] * 5 + [(429, "too_many")]
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE whatsapp_contacts SET code_expires_at = now() - interval '1 second'")
    r = await c.post(WA + "/verify", json={"code": fake.sent[-1][2][0]})
    assert status(r) == (400, "code_over") and "has ended" in r.text


@db
async def test_closed_without_keys_plan_or_switch(app, anon, fake, monkeypatch):  # noqa: F811
    from test_auth import signed_in
    c = await signed_in(app)
    body = {"phone": "9812345678", "agreed_text": AGREE}
    assert (await c.post(WA + "/start", json=body)).status_code == 404 and (await c.delete(WA)).status_code == 404
    await ready(app)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE users SET plan = 'free', plan_until = NULL")
    await app.state.store.redis.flushdb()
    r = await c.post(WA + "/start", json=body)
    assert r.status_code in (401, 403) and not fake.sent
    monkeypatch.setattr(meta, "sender", lambda: None)
    for k in ("META_WA_APP_SECRET", "META_WA_VERIFY_TOKEN"):
        monkeypatch.delenv(k)
    assert (await anon.post(contacts.HOOK, content=b"{}")).status_code == 404 and (await anon.get(contacts.HOOK)).status_code == 404


@db
async def test_metas_address(app, anon, fake):  # noqa: F811
    from test_auth import signed_in
    c = await signed_in(app)
    await ready(app)
    q = {"hub.mode": "subscribe", "hub.challenge": "12345", "hub.verify_token": "verify-me"}
    r = await anon.get(contacts.HOOK, params=q)
    assert (r.status_code, r.text) == (200, "12345") and (await anon.get(contacts.HOOK, params={**q, "hub.verify_token": "no"})).status_code == 403
    await c.post(WA + "/start", json={"phone": "9812345678", "agreed_text": AGREE})
    await c.post(WA + "/verify", json={"code": fake.sent[0][2][0]})
    m = {"from": "919812345678", "timestamp": str(int(datetime.now(timezone.utc).timestamp())), "type": "text", "text": {"body": "STOP"}}
    raw, head = meta.sign({"entry": [{"changes": [{"field": "messages", "value": {"metadata": {"phone_number_id": "55"}, "messages": [m]}}]}]}, "app-secret")
    assert (await anon.post(contacts.HOOK, content=raw)).status_code == 401 and (await anon.post(contacts.HOOK, content=raw + b" ", headers={"x-hub-signature-256": head})).status_code == 401
    assert (await c.get("/api/alerts/v2")).json()["whatsapp"]["connected"] is True                        # an unsigned STOP changed nothing
    for _ in range(2):
        assert (await anon.post(contacts.HOOK, content=raw, headers={"x-hub-signature-256": head})).status_code == 200
    w = (await c.get("/api/alerts/v2")).json()["whatsapp"]
    assert (w["connected"], w["stopped"]) == (False, True) and fake.texts == [("+919812345678", contacts.STOPPED)]        # confirmed once
    big, head = meta.sign({"entry": [], "x": "y" * 200_000}, "app-secret")
    assert (await anon.post(contacts.HOOK, content=big, headers={"x-hub-signature-256": head})).status_code == 200 and (await anon.post(contacts.HOOK, content=big)).status_code == 413
