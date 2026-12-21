"""Task #854 (FinLit AI plan D15): web push on the installable app, and reminders before a holding's results or call.

What must hold: the message encryption is RFC 8291's exactly (its worked example, byte for byte) and a browser can read what FinLit sends; the
VAPID token is signed by the server's key for the push service's origin; FinLit posts only to the browsers' own push services (never to an
address a page makes up); without the server's key nothing is offered, taken or sent; a member manages only their own devices; each notice
flagged for the browser is pushed once to the devices that take its kind, a dropped device is marked and never sent to again, a failure is
tried 3 times at most, an old notice is never pushed; a reminder names the member's own companies with results or an earnings call on the next
trading day (Friday covers the weekend), once per company and day, describing dates only.
"""
import json
from datetime import date, datetime, timedelta, timezone

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

from finlit.push import dispatch as D, webpush as W
from test_auth import anon, app, signed_in  # noqa: F401  (fixtures and the sign-in helper)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

# RFC 8291 Appendix A
RFC = {"plain": b"When I grow up, I want to be a watermelon", "as_private": "yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw",
       "as_public": "BP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A8",
       "ua_private": "q1dXpw3UpT5VOmu_cf_v6ih07Aems3njxI-JWgLcM94",
       "ua_public": "BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4",
       "salt": "DGv6ra1nlYgDCS1FRnbzlw", "auth": "BTBZMqHH6r4Tts7J_aSIgg",
       "body": "DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_yl95bQpu6cVPTpK4M"
               "qgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN"}
SERVER_KEY = W.b64u(ec.generate_private_key(ec.SECP256R1()).private_numbers().private_value.to_bytes(32, "big"))
FCM = "https://fcm.googleapis.com/fcm/send/t854-"


def browser():
    """A browser's own key pair and auth secret, as PushManager.subscribe() makes them."""
    k = ec.generate_private_key(ec.SECP256R1())
    return k, W.b64u(W._raw_public(k.public_key())), W.b64u(b"0123456789abcdef")


# ------------------------------------------------------------------------------------------------ pure: the message and the identity
def test_the_encryption_is_rfc_8291s_worked_example_byte_for_byte():
    asp = W.private_from(W.unb64u(RFC["as_private"]))
    assert W.b64u(W._raw_public(asp.public_key())) == RFC["as_public"]
    body = W.encrypt(RFC["plain"], W.unb64u(RFC["ua_public"]), W.unb64u(RFC["auth"]), as_private=asp, salt=W.unb64u(RFC["salt"]))
    assert W.b64u(body) == RFC["body"]
    assert W.decrypt(body, W.private_from(W.unb64u(RFC["ua_private"])), W.unb64u(RFC["auth"])) == RFC["plain"]


def test_each_message_is_fresh_and_only_its_browser_can_read_it():
    k, pub, auth = browser()
    a, b = W.encrypt(b"hello", W.unb64u(pub), W.unb64u(auth)), W.encrypt(b"hello", W.unb64u(pub), W.unb64u(auth))
    assert a != b and W.decrypt(a, k, W.unb64u(auth)) == b"hello"                     # a new key and salt each time
    other, _, _ = browser()
    with pytest.raises(Exception):
        W.decrypt(a, other, W.unb64u(auth))
    with pytest.raises(ValueError):
        W.encrypt(b"x", b"\x04" + b"1" * 10, W.unb64u(auth))


def test_the_vapid_token_is_signed_by_the_servers_key_for_the_push_services_origin():
    key, pub, subject = W.keys({"VAPID_PRIVATE_KEY": SERVER_KEY})
    assert subject == "https://finlitventures.com" and len(W.unb64u(pub)) == 65
    h = W.vapid(FCM + "abc", key, pub, subject, now=1_800_000_000)
    assert h.startswith("vapid t=") and h.endswith(f", k={pub}")
    token = h[len("vapid t="):].split(",")[0]
    head, claims, sig = token.split(".")
    assert json.loads(W.unb64u(head)) == {"typ": "JWT", "alg": "ES256"}
    assert json.loads(W.unb64u(claims)) == {"aud": "https://fcm.googleapis.com", "exp": 1_800_000_000 + 12 * 3600, "sub": "https://finlitventures.com"}
    raw = W.unb64u(sig)
    pk = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), W.unb64u(pub))
    pk.verify(encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big")), f"{head}.{claims}".encode(),
              ec.ECDSA(hashes.SHA256()))                                               # raises if the signature is wrong
    assert W.keys({}) is None and W.keys({"VAPID_PRIVATE_KEY": "not-a-key!"}) is None
    assert W.keys({"VAPID_PRIVATE_KEY": SERVER_KEY, "VAPID_SUBJECT": "mailto:team@example.org"})[2] == "mailto:team@example.org"


@pytest.mark.parametrize("url,ok", [
    ("https://fcm.googleapis.com/fcm/send/abc", True), ("https://updates.push.services.mozilla.com/wpush/v2/abc", True),
    ("https://web.push.apple.com/QGc", True), ("https://wns2-pn1p.notify.windows.com/w/?token=abc", True),
    ("http://fcm.googleapis.com/fcm/send/abc", False), ("https://fcm.googleapis.com.evil.example/x", False),
    ("https://evil.example/fcm.googleapis.com", False), ("https://fcm.googleapis.com:8443/x", False),
    ("https://user:pw@fcm.googleapis.com/x", False), ("https://169.254.169.254/latest", False), ("https://localhost/x", False),
    ("javascript:alert(1)", False), ("", False),
])
def test_only_the_browsers_push_services_are_ever_posted_to(url, ok):
    assert W.endpoint_ok(url) is ok


def test_the_message_opens_only_a_page_of_this_site_and_stays_small():
    p = json.loads(W.payload("TCS results", "x" * 5000, "https://evil.example/", "finlit-1"))
    assert p["url"] == "/" and p["tag"] == "finlit-1" and len(json.dumps(p)) <= W.MAX_PAYLOAD
    assert json.loads(W.payload("t", "b", "//evil.example/x", "finlit-2"))["url"] == "/"
    assert json.loads(W.payload("t", "b", "/stocks/TCS#quarter", "finlit-3"))["url"] == "/stocks/TCS#quarter"


def test_the_keys_command_prints_a_working_private_key(capsys):
    assert W.main(["webpush", "keys"]) == 0
    line = capsys.readouterr().out.splitlines()[0]
    assert line.startswith("VAPID_PRIVATE_KEY=") and W.keys({"VAPID_PRIVATE_KEY": line.split("=", 1)[1]}) is not None


# ------------------------------------------------------------------------------------------------ pure: reminders
def test_a_reminder_covers_tomorrow_through_the_next_weekday():
    assert D.horizon(date(2026, 12, 22)) == [date(2026, 12, 23)]                                   # Tuesday: Wednesday
    assert D.horizon(date(2026, 12, 25)) == [date(2026, 12, 26), date(2026, 12, 27), date(2026, 12, 28)]   # Friday: to Monday


def test_a_reminder_names_the_companies_and_the_days_and_never_advises():
    today = date(2026, 12, 21)
    t, b, link = D.reminder_text([{"symbol": "TCS", "company": "Tata Consultancy Services Ltd", "what": "result", "on": date(2026, 12, 22)}], today)
    assert t == "Tomorrow: results of Tata Consultancy Services Ltd" and link == "/stocks/TCS"
    assert b.startswith("Results: Tata Consultancy Services Ltd (Tue 22 Dec).") and "not investment advice" in b
    items = [{"symbol": s, "company": s.title(), "what": "result", "on": date(2026, 12, 22)} for s in ("AAA", "BBB", "CCC", "DDD")] + \
            [{"symbol": "EEE", "company": "Eee", "what": "call", "on": date(2026, 12, 22)}]
    t, b, link = D.reminder_text(items, today)
    assert t == "Tomorrow: results and calls of Aaa, Bbb and Ccc and 2 more" and link == "/results"
    assert "Earnings call: Eee (Tue 22 Dec)." in b
    t, _, _ = D.reminder_text([{"symbol": "AAA", "company": "Aaa", "what": "call", "on": date(2026, 12, 28)}], date(2026, 12, 25))
    assert t == "On Mon 28 Dec: earnings calls of Aaa"
    from finlit import wording
    assert not wording.problems(t) and not wording.problems(b)


# ------------------------------------------------------------------------------------------------ the routes
async def _sub(m, endpoint, pub, auth, **extra):
    return await m.post("/api/push/subscribe", json={"endpoint": endpoint, "keys": {"p256dh": pub, "auth": auth}, **extra})


@pytest.mark.asyncio
async def test_without_the_servers_key_nothing_is_offered_or_taken(app, anon, monkeypatch):  # noqa: F811
    monkeypatch.delenv("VAPID_PRIVATE_KEY", raising=False)
    r = await anon.get("/api/push/key")
    assert r.status_code == 200 and r.json()["enabled"] is False and "not switched on yet" in r.json()["note"]
    m = await signed_in(app, "push854-off@example.com")
    _, pub, auth = browser()
    assert (await _sub(m, FCM + "off", pub, auth)).status_code == 409
    assert (await m.post("/api/push/test")).status_code == 409


@pytest.mark.asyncio
async def test_a_member_switches_a_device_on_chooses_what_it_gets_and_switches_it_off(app, anon, monkeypatch):  # noqa: F811
    monkeypatch.setenv("VAPID_PRIVATE_KEY", SERVER_KEY)
    key = (await anon.get("/api/push/key")).json()
    assert key["enabled"] is True and key["publicKey"] == W.keys({"VAPID_PRIVATE_KEY": SERVER_KEY})[1]
    assert (await anon.get("/api/push/devices")).status_code == 401
    _, pub, auth = browser()
    assert (await anon.post("/api/push/subscribe", json={"endpoint": FCM + "a", "keys": {"p256dh": pub, "auth": auth}})).status_code in (401, 403)
    m = await signed_in(app, "push854-a@example.com")
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM push_subscriptions WHERE endpoint LIKE $1", FCM + "%")
    assert (await _sub(m, "https://evil.example/collect", pub, auth)).status_code == 422          # never an address a page makes up
    assert (await _sub(m, FCM + "a", "AAAA" * 10, auth)).status_code == 422                       # keys that are not a browser's
    assert (await _sub(m, FCM + "a", pub, auth, kinds=["everything"])).status_code == 422
    r = await _sub(m, FCM + "a", pub, auth, label="Phone")
    assert r.status_code == 200 and r.json()["device"]["kinds"] == ["alerts", "reminders"] and r.json()["device"]["service"] == "fcm.googleapis.com"
    did = r.json()["device"]["id"]
    r = await m.patch(f"/api/push/devices/{did}", json={"kinds": ["reminders"]})
    assert r.status_code == 200 and r.json()["device"]["kinds"] == ["reminders"]
    other = await signed_in(app, "push854-b@example.com")                     # another member can neither see nor change it
    assert (await other.patch(f"/api/push/devices/{did}", json={"kinds": []})).status_code == 404
    assert (await other.get("/api/push/devices")).json()["devices"] == []
    d = (await m.get("/api/push/devices")).json()
    assert d["enabled"] and [x["label"] for x in d["devices"]] == ["Phone"] and d["devices"][0]["on"]
    assert (await m.post("/api/push/unsubscribe", json={"endpoint": FCM + "a"})).json() == {"off": True}
    d = (await m.get("/api/push/devices")).json()["devices"]
    assert d[0]["on"] is False and d[0]["note"] == "switched off by the member"                  # kept, marked off
    # the same browser signed in to another account moves to that account
    assert (await _sub(other, FCM + "a", pub, auth)).status_code == 200
    assert (await m.get("/api/push/devices")).json()["devices"] == [] and len((await other.get("/api/push/devices")).json()["devices"]) == 1
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM push_subscriptions WHERE endpoint LIKE $1", FCM + "%")


@pytest.mark.asyncio
async def test_at_most_ten_devices(app, monkeypatch):  # noqa: F811
    monkeypatch.setenv("VAPID_PRIVATE_KEY", SERVER_KEY)
    m = await signed_in(app, "push854-many@example.com")
    _, pub, auth = browser()
    for i in range(10):
        assert (await _sub(m, f"{FCM}many{i}", pub, auth)).status_code == 200
    assert (await _sub(m, f"{FCM}many10", pub, auth)).json()["detail"]["status"] == "too_many_devices"
    assert (await _sub(m, f"{FCM}many3", pub, auth)).status_code == 200                           # the same device again is fine
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM push_subscriptions WHERE endpoint LIKE $1", FCM + "%")


# ------------------------------------------------------------------------------------------------ sending
class FakePush:
    """The push services: records each post; answers by the address's last word (gone, fail, else 201)."""
    def __init__(self):
        self.posts = []

    async def post(self, url, content=None, headers=None, timeout=None):
        self.posts.append((url, content, headers))
        status = 410 if url.endswith("gone") else 500 if url.endswith("fail") else 201

        class R:
            status_code, text = status, "" if status == 201 else "no"
        return R()


async def _user(conn, email):
    await conn.execute("INSERT INTO users (email, password_hash) VALUES ($1, 'x') ON CONFLICT DO NOTHING", email)
    return await conn.fetchval("SELECT id FROM users WHERE email = $1", email)


@pytest.mark.asyncio
async def test_each_notice_is_pushed_once_to_the_devices_that_take_it(store):  # noqa: F811
    now = datetime(2026, 12, 21, 13, 40, tzinfo=timezone.utc)
    vkeys = W.keys({"VAPID_PRIVATE_KEY": SERVER_KEY})
    k1, pub1, auth = browser()
    _, pub2, _ = browser()
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM push_subscriptions WHERE endpoint LIKE $1", FCM + "%")
        u, v, w = await _user(conn, "push854-s1@example.com"), await _user(conn, "push854-s2@example.com"), await _user(conn, "push854-s3@example.com")
        await conn.execute("DELETE FROM notifications WHERE user_id = ANY($1::uuid[])", [u, v, w])
        await conn.executemany("INSERT INTO push_subscriptions (user_id, endpoint, p256dh, auth, kinds) VALUES ($1, $2, $3, $4, $5)", [
            (u, FCM + "u-phone", pub1, auth, ["alerts", "reminders"]), (u, FCM + "u-laptop", pub2, auth, ["reminders"]),
            (v, FCM + "v-gone", pub2, auth, ["alerts"]), (w, FCM + "w-fail", pub2, auth, ["alerts"])])
        ids = {}
        for key, uid, kind, push, at in [("alert", u, "alert", True, now - timedelta(minutes=5)), ("quiet", u, "alert", False, now),
                                         ("old", u, "alert", True, now - timedelta(hours=30)), ("gone", v, "alert", True, now),
                                         ("fail", w, "alert", True, now)]:
            ids[key] = await conn.fetchval("INSERT INTO notifications (user_id, symbol, kind, title, body, link, push, created_at) VALUES "
                                           "($1, 'TCS', $2, 'TCS price above 4,000', 'Now 4,012.50', '/stocks/TCS', $3, $4) RETURNING id",
                                           uid, kind, push, at)
    # Task #854 follow-up: push_pending reads every pending push notice of the last 24 hours before `now`; notices other tests in the shard made at
    # the real time (20 Dec) fell in that window and were counted. They are set aside for this test (push = false) and put back afterwards.
    async with store.pool.acquire() as conn:
        others = [r["id"] for r in await conn.fetch(
            "UPDATE notifications SET push = false WHERE push AND pushed_at IS NULL AND created_at >= $1 AND NOT (user_id = ANY($2::uuid[])) RETURNING id",
            now - timedelta(hours=D.QUEUE_HOURS), [u, v, w])]
    try:
        http = FakePush()
        out = await D.push_pending(store, http, vkeys, now=now)
        assert out == {"notices": 3, "sent": 1, "devices": 3, "noDevice": 0, "failed": 1, "gone": 1}
        phone = [p for p in http.posts if p[0].endswith("u-phone")]
        assert len(phone) == 1 and not any(p[0].endswith("u-laptop") for p in http.posts)              # the laptop takes reminders only
        url, body, headers = phone[0]
        assert headers["Content-Encoding"] == "aes128gcm" and headers["TTL"] == str(12 * 3600) and headers["Authorization"].startswith("vapid t=")
        msg = json.loads(W.decrypt(body, k1, W.unb64u(auth)))
        assert msg == {"title": "TCS price above 4,000", "body": "Now 4,012.50", "url": "/stocks/TCS", "tag": f"finlit-{ids['alert']}"}
        async with store.pool.acquire() as conn:
            st = {r["id"]: dict(r) for r in await conn.fetch("SELECT id, pushed_at, push_tries FROM notifications WHERE id = ANY($1::bigint[])", list(ids.values()))}
            subs = {r["endpoint"].rsplit("-", 1)[1]: dict(r) for r in await conn.fetch("SELECT endpoint, gone_at, fails, last_ok_at FROM push_subscriptions "
                                                                                         "WHERE endpoint LIKE $1", FCM + "%")}
        assert st[ids["alert"]]["pushed_at"] and st[ids["gone"]]["pushed_at"]                          # pushed; or nowhere left to push it
        assert st[ids["quiet"]]["pushed_at"] is None and st[ids["old"]]["pushed_at"] is None             # not flagged; too old: never pushed
        assert st[ids["fail"]]["pushed_at"] is None and st[ids["fail"]]["push_tries"] == 1
        assert subs["phone"]["last_ok_at"] and subs["gone"]["gone_at"] and subs["fail"]["fails"] == 1
        # the next runs: nothing is pushed twice; the failure is tried until its third try, then left
        http2 = FakePush()
        out = await D.push_pending(store, http2, vkeys, now=now)
        assert out["notices"] == 1 and [p[0] for p in http2.posts] == [FCM + "w-fail"]
        await D.push_pending(store, FakePush(), vkeys, now=now)
        assert (await D.push_pending(store, FakePush(), vkeys, now=now))["notices"] == 0
        async with store.pool.acquire() as conn:
            assert await conn.fetchval("SELECT push_tries FROM notifications WHERE id = $1", ids["fail"]) == 3
            await conn.execute("DELETE FROM push_subscriptions WHERE endpoint LIKE $1", FCM + "%")
            await conn.execute("DELETE FROM notifications WHERE user_id = ANY($1::uuid[])", [u, v, w])
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE notifications SET push = true WHERE id = ANY($1::bigint[])", others)


@pytest.mark.asyncio
async def test_reminders_name_the_members_own_companies_once(store):  # noqa: F811
    today = date(2031, 6, 6)                                       # a Friday: the reminders cover Saturday to Monday
    _, pub, auth = browser()
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM push_subscriptions WHERE endpoint LIKE $1", FCM + "%")
        await conn.execute("DELETE FROM feed_items WHERE dedupe LIKE 'push854%'")
        await conn.execute("DELETE FROM concall_docs WHERE link LIKE 'https://example.org/push854%'")
        u, quiet, none = (await _user(conn, "push854-r1@example.com"), await _user(conn, "push854-r2@example.com"),
                          await _user(conn, "push854-r3@example.com"))
        await conn.execute("DELETE FROM notifications WHERE user_id = ANY($1::uuid[])", [u, quiet, none])
        await conn.execute("DELETE FROM push_reminders WHERE user_id = ANY($1::uuid[])", [u, quiet, none])
        for uid, pf, wl in [(u, [{"id": "1", "symbol": "PSHA", "qty": 5, "price": 1}, {"id": "2", "symbol": "PSHS", "qty": 5, "price": 1, "side": "sell"}],
                             [{"name": "Main", "symbols": ["PSHB"]}]),
                            (quiet, [{"id": "1", "symbol": "PSHA", "qty": 5, "price": 1}], []), (none, [{"id": "1", "symbol": "PSHA", "qty": 1, "price": 1}], [])]:
            await conn.execute("INSERT INTO user_state (user_id, portfolio, watchlist) VALUES ($1, $2::jsonb, $3::jsonb) ON CONFLICT (user_id) DO UPDATE "
                               "SET portfolio = $2::jsonb, watchlist = $3::jsonb", uid, json.dumps({"holdings": pf}), json.dumps({"lists": wl}))
        await conn.executemany("INSERT INTO push_subscriptions (user_id, endpoint, p256dh, auth, kinds) VALUES ($1, $2, $3, $4, $5)",
                               [(u, FCM + "r1", pub, auth, ["alerts", "reminders"]), (quiet, FCM + "r2", pub, auth, ["alerts"])])
        await conn.execute("INSERT INTO feed_items (kind, title, symbol, company, item_date, auto, dedupe) VALUES "
                           "('result', 'Board meeting', 'PSHA', 'Push A Ltd', $1, true, 'push854a'), ('result', 'Board meeting', 'PSHS', 'Push Sold Ltd', $1, true, 'push854s'), "
                           "('result', 'Board meeting', 'PSHC', 'Push C Ltd', $1, true, 'push854c'), ('result', 'Board meeting', 'PSHA', 'Push A Ltd', $2, true, 'push854late')",
                           date(2031, 6, 9), date(2031, 6, 10))
        await conn.execute("INSERT INTO concall_docs (link, symbol, kind, filed, call_date, earnings) VALUES "
                           "('https://example.org/push854b', 'PSHB', 'schedule', $1, $2, true), ('https://example.org/push854x', 'PSHB', 'schedule', $1, $2, false)",
                           date(2031, 6, 1), date(2031, 6, 7))
    out = await D.make_reminders(store, today)
    assert out == {"members": 1, "reminders": 2, "notices": 1}       # the member without a reminders device gets none; PSHC and Tuesday are not theirs
    async with store.pool.acquire() as conn:
        n = await conn.fetch("SELECT kind, title, body, link, push FROM notifications WHERE user_id = $1", u)
        assert await conn.fetchval("SELECT count(*) FROM notifications WHERE user_id = ANY($1::uuid[])", [quiet, none]) == 0
    assert len(n) == 1 and n[0]["kind"] == "reminder" and n[0]["push"] and n[0]["link"] == "/results"
    assert n[0]["title"] == "Tomorrow: earnings calls of PSHB"                                     # Saturday, from a Friday evening
    assert "Results: Push A Ltd (Mon 9 Jun)." in n[0]["body"] and "Earnings call: PSHB (Sat 7 Jun)." in n[0]["body"] and "Push Sold" not in n[0]["body"]
    assert (await D.make_reminders(store, today))["notices"] == 0                                  # once per company and day
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM push_subscriptions WHERE endpoint LIKE $1", FCM + "%")
        await conn.execute("DELETE FROM feed_items WHERE dedupe LIKE 'push854%'")
        await conn.execute("DELETE FROM concall_docs WHERE link LIKE 'https://example.org/push854%'")
        await conn.execute("DELETE FROM notifications WHERE user_id = ANY($1::uuid[])", [u, quiet, none])


@pytest.mark.asyncio
async def test_the_job_share_is_off_without_the_key_and_never_raises(store):  # noqa: F811
    out = await D.run(store, reminders=True, env={})
    assert out["status"] == "off" and "not switched on yet" in out["note"]

    class Broken:
        pool = None
    out = await D.run(Broken(), reminders=True, env={"VAPID_PRIVATE_KEY": SERVER_KEY}, http=FakePush())
    assert out["status"] == "ok" and out["reminders"]["error"] == "AttributeError" and out["push"]["error"] == "AttributeError"
