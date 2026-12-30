"""Payments (finlit/billing, docs/PAYMENTS.md): off as shipped, test money only for administrators and named accounts, prices only from goliveData.js,
a plan started only by what the gateway itself says, once, whatever order the messages come in, and refunds that are never paid twice. Razorpay is
faked here: every call it would get is recorded, nothing leaves the test."""
import hashlib
import hmac
import json
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from finlit.auth import crypto
from finlit.billing import conf as C, prices, service
from finlit.billing.gateway import Gateway, GatewayError
from finlit.web import PAY_HEADERS, SITE_HEADERS, headers_for
from test_auth import anon, app, last_mail, make_admin, new_client, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, store  # noqa: F401  (fixtures)

SECRET, HOOK, OLD_HOOK = "test-key-secret", "test-hook-secret", "test-hook-before"
ME = "pay-me@example.com"
YEAR = timedelta(days=365)
P = prices.from_source(prices.SOURCE.read_text(encoding="utf-8"))


def hexed(key, msg):
    return hmac.new(key.encode(), msg, hashlib.sha256).hexdigest()


class FakeRazorpay:
    def __init__(self):
        self.calls, self.orders, self.pays, self.made, self.down, self.lose = [], {}, {}, [], False, False

    def pay(self, order_id, status="captured", pid=None, amount=None, **kw):
        pid = pid or f"pay_{len(self.pays) + 1:08d}"
        self.pays[pid] = {"id": pid, "order_id": order_id, "status": status, "amount": amount or self.orders[order_id], "currency": "INR", "method": "upi",
                          "vpa": "someone@bank", "contact": "+919812345678", **kw}
        return self.pays[pid]

    async def call(self, _gw, method, path, body=None):
        self.calls.append((method, path, body))
        if self.down:
            raise GatewayError("no answer", sure=False)
        if path == "/orders":
            oid = f"order_{len(self.orders) + 1:08d}"
            self.orders[oid] = body["amount"]
            return {"id": oid, "amount": body["amount"], "status": "created"}
        if path.startswith("/orders/"):
            return {"items": [p for p in self.pays.values() if p["order_id"] == path.split("/")[2]]}
        pid = path.split("/")[2]
        if path.endswith("/refund"):
            if any(r["receipt"] == body["receipt"] for r in self.made):
                raise GatewayError("duplicate receipt", sure=True)
            r = {"id": f"rfnd_{len(self.made) + 1:06d}", "payment_id": pid, "amount": body["amount"], "receipt": body["receipt"], "status": "processed"}
            self.made.append(r)
            if self.lose:                       # made, but the answer never came back
                self.lose = False
                raise GatewayError("no answer", sure=False)
            return r
        if path.endswith("/refunds"):
            return {"items": [r for r in self.made if r["payment_id"] == pid]}
        return self.pays[pid]


@pytest.fixture
def rzp(monkeypatch):
    fake = FakeRazorpay()
    for k, v in {"RAZORPAY_KEY_ID": "rzp_test_abc", "RAZORPAY_KEY_SECRET": SECRET, "RAZORPAY_WEBHOOK_SECRET": HOOK, "RAZORPAY_WEBHOOK_SECRET_OLD": OLD_HOOK,
                 "PAYMENTS_LIVE": "", "PAYMENTS_TEST_EMAILS": f" {ME.upper()} , other@example.com"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(Gateway, "_call", lambda self, m, p, b=None: fake.call(self, m, p, b))
    C.reset()
    yield fake
    C.reset()


async def hook(c, event, pay=None, eid=None, key=HOOK, **parts):
    raw = json.dumps({"event": event, "payload": {k: {"entity": v} for k, v in {"payment": pay, **parts}.items() if v}}).encode()
    return await c.post("/api/billing/webhook", content=raw, headers={"X-Razorpay-Signature": hexed(key, raw), **({"x-razorpay-event-id": eid} if eid else {})})


async def sql(app, q, *a, one=True):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        return await (conn.fetchrow if one else conn.fetch)(q, *a)


async def buy(app, c, rzp, plan):  # noqa: F811
    o = (await c.post("/api/me/billing/orders", json={"plan": plan})).json()
    pay = rzp.pay(o["gatewayOrderId"])
    r = await c.post(f"/api/me/billing/orders/{o['ref']}/verify", json={"paymentId": pay["id"], "signature": hexed(SECRET, f"{o['gatewayOrderId']}|{pay['id']}".encode())})
    assert r.status_code == 200, r.text
    return o, pay, r.json()


# ---------------------------------------------------------------------------------------------------------------- no database
def test_prices_come_from_the_one_price_source(tmp_path):
    js = prices.SOURCE.read_text(encoding="utf-8")
    shown = [int(x.replace(",", "")) for x in re.findall(r'"₹([\d,]+) a year"', js[js.index("export const PLANS"):])][:4]
    assert [P["mfetf"], P["equity"], P["gold"], P["platinum"]] == shown and P["combined"] > max(P["mfetf"], P["equity"])
    (tmp_path / "plan-prices.json").write_text(json.dumps({**P, "gold": 7}))
    assert prices.yearly(str(tmp_path))["gold"] == 7                      # the build being served wins
    assert prices.yearly(None) == P == prices.yearly(str(tmp_path / "none"))
    for bad in ({**P, "gold": 0}, {**P, "gold": "5500"}, {**P, "gold": True}, {k: v for k, v in P.items() if k != "gold"}, []):
        with pytest.raises(ValueError):
            prices._checked(bad)
    with pytest.raises(ValueError):                                       # plans in another order are never priced as each other
        prices.from_source(js.replace('"Gold",\n   "₹', '"Silver",\n   "₹', 1))
    for f in (Path(service.__file__).parent).glob("*.py"):                # and no price is written in the payment code
        assert not any(str(v) in f.read_text() or f"{v:,}" in f.read_text().replace("₹10,000 or", "") for v in P.values()), f.name


def test_mode_follows_the_key_and_a_live_key_needs_its_own_yes():
    full = dict(key_secret="s", hook_secrets=("h",))
    assert C.Conf(key_id="rzp_test_x", **full).mode == "test"
    assert C.Conf(key_id="rzp_live_x", **full).mode == "" and C.Conf(key_id="rzp_live_x", **full).missing() == ["PAYMENTS_LIVE"]
    assert C.Conf(key_id="rzp_live_x", live_allowed=True, **full).mode == "live"
    assert C.Conf(key_id="rzp_test_x", key_secret="s").mode == "" and C.Conf(key_id="other", **full).mode == ""
    assert "s3cret" not in repr(C.Conf(key_id="rzp_test_x", key_secret="s3cret", hook_secrets=("s3cret",)))


def test_what_buying_a_plan_would_be():
    at = datetime(2027, 1, 1, tzinfo=timezone.utc)
    far, near, gone = at + timedelta(days=200), at + timedelta(days=30), at - timedelta(days=1)
    d = lambda have, until, want: service.decide(have, until, want, at)  # noqa: E731
    assert d("free", None, "gold") == d("basic", None, "gold") == d("platinum", gone, "mfetf") == "new"
    assert d("gold", near, "gold") == "renew"
    assert d("mfetf", far, "combined") == d("combined", far, "gold") == d("gold", far, "platinum") == "upgrade"
    for have, until, want, code in (("gold", far, "gold", "already_included"), ("gold", None, "gold", "already_included"), ("platinum", far, "gold", "already_included"),
                                    ("combined", far, "equity", "already_included"), ("mfetf", far, "equity", "choose_combined"), ("gold", None, "platinum", "ask_team")):
        with pytest.raises(service.Refused) as e:
            d(have, until, want)
        assert e.value.code == code, (have, want)


def test_only_the_payment_page_may_reach_razorpay():
    assert "razorpay" not in SITE_HEADERS["Content-Security-Policy"]
    for p in ("", "plans", "account/billing", "checkout/x", "stocks/TCS"):
        assert headers_for(p) is SITE_HEADERS
    csp = headers_for("checkout")["Content-Security-Policy"]
    assert headers_for("/checkout/") is PAY_HEADERS and "script-src 'self' https://checkout.razorpay.com;" in csp
    assert "google" not in csp and "tradingview" not in csp and "'unsafe-eval'" not in csp and "script-src 'self' 'unsafe" not in csp
    assert set(PAY_HEADERS) == set(SITE_HEADERS)


def test_money_and_dates_read_as_in_india():
    assert [service.rupees(x) for x in (100, 550000, 12000050, 100000000)] == ["₹1", "₹5,500", "₹1,20,000.50", "₹10,00,000"]
    assert service.day(datetime(2026, 12, 31, 20, 0, tzinfo=timezone.utc)) == "1 January 2027"


# ---------------------------------------------------------------------------------------------------------------- who may pay
async def test_off_as_shipped(app, anon, monkeypatch):  # noqa: F811
    for k in ("RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET", "RAZORPAY_WEBHOOK_SECRET", "RAZORPAY_WEBHOOK_SECRET_OLD"):
        monkeypatch.delenv(k, raising=False)
    assert (await sql(app, "SELECT enabled FROM feature_flags WHERE name = 'payments'"))["enabled"] is False
    c = await signed_in(app, ME)
    assert (await c.get("/api/billing/status")).json() == {"open": False}
    assert (await c.post("/api/me/billing/orders", json={"plan": "gold"})).status_code == 404
    assert (await anon.post("/api/billing/webhook", content=b"{}")).status_code == 503


async def test_test_money_is_never_open_to_everyone(app, anon, rzp, monkeypatch):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE feature_flags SET enabled = true WHERE name = 'payments'")
    C.reset()
    try:
        other = await signed_in(app, "somebody@example.com")
        assert (await other.get("/api/billing/status")).json() == {"open": False}          # the switch is on, the keys are test keys: still shut
        assert (await other.post("/api/me/billing/orders", json={"plan": "gold"})).status_code == 404
        assert (await anon.get("/api/billing/status")).json() == {"open": False}
        assert (await anon.post("/api/me/billing/orders", json={"plan": "gold"})).status_code == 401
        me = await signed_in(app, ME)
        st = (await me.get("/api/billing/status"))
        assert st.json() == {"open": True, "mode": "test", "keyId": "rzp_test_abc", "prices": P} and st.headers["cache-control"] == "no-store"
        monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_live_abc")                              # a live key alone opens nothing
        assert (await me.get("/api/billing/status")).json() == {"open": False}
        monkeypatch.setenv("PAYMENTS_LIVE", "yes")
        assert (await other.get("/api/billing/status")).json()["mode"] == "live"
    finally:
        async with app.state.store.pool.acquire() as conn:
            await conn.execute("UPDATE feature_flags SET enabled = false WHERE name = 'payments'")


# ---------------------------------------------------------------------------------------------------------------- paying
async def test_a_payment_starts_one_year_once(app, rzp):  # noqa: F811
    c = await signed_in(app, ME)
    assert (await c.post("/api/me/billing/orders", json={"plan": "gold", "amount": 100})).status_code == 422          # the browser never says the price
    assert (await c.post("/api/me/billing/orders", json={"plan": "free"})).status_code == 422
    r = await c.post("/api/me/billing/orders", json={"plan": "gold"})
    o = r.json()
    assert r.status_code == 201 and o["amountPaise"] == P["gold"] * 100 and o["kind"] == "new"
    sent = rzp.calls[-1][2]
    assert sent["amount"] == P["gold"] * 100 and sent["receipt"] == o["ref"] and sent["payment"]["capture"] == "automatic" and ME not in json.dumps(sent)
    assert (await c.post("/api/me/billing/orders", json={"plan": "gold"})).json()["ref"] == o["ref"]                  # pressed twice: the same order

    pay = rzp.pay(o["gatewayOrderId"])
    url, good = f"/api/me/billing/orders/{o['ref']}/verify", hexed(SECRET, f"{o['gatewayOrderId']}|{pay['id']}".encode())
    assert (await c.post(url, json={"paymentId": pay["id"], "signature": "0" * 64})).status_code == 400
    assert (await sql(app, "SELECT plan FROM users WHERE email = $1", ME))["plan"] == "free"
    done = (await c.post(url, json={"paymentId": pay["id"], "signature": good})).json()
    assert done["status"] == "paid" and done["started"] and done["receiptNo"].startswith("TEST-") and done["method"] == "upi"
    assert (await c.get("/api/auth/me")).json()["user"]["plan"] == "gold"                                             # at once, not after the cache's two minutes
    u = await sql(app, "SELECT plan_until FROM users WHERE email = $1", ME)
    assert abs(u["plan_until"] - datetime.now(timezone.utc) - YEAR) < timedelta(days=2)

    for ev in ("payment.captured", "order.paid", "payment.captured"):     # the gateway tells it three more times, and a late failure of an earlier try
        assert (await hook(c, ev, pay)).status_code == 200
    await hook(c, "payment.failed", {**pay, "id": "pay_earlier00", "status": "failed"})
    await c.post(url, json={"paymentId": pay["id"], "signature": good})
    assert (await sql(app, "SELECT plan_until FROM users WHERE email = $1", ME))["plan_until"] == u["plan_until"]
    mails = await sql(app, "SELECT subject, body FROM outbox WHERE to_email = $1 AND subject LIKE '%receipt%'", ME, one=False)
    assert "nsubscribe" not in mails[0]["body"]                            # an account mail: it reaches a member who stopped the alert mails too
    assert len(mails) == 1 and service.rupees(P["gold"] * 100) in mails[0]["body"] and "TEST PAYMENT" in mails[0]["body"] and "Bodhvest" in mails[0]["body"]
    mine = (await c.get("/api/me/billing")).json()
    assert len(mine["payments"]) == 1 and mine["current"]["ref"] == o["ref"]
    kept = json.dumps([dict(x) for t in ("billing_orders", "billing_events") for x in await sql(app, f"SELECT * FROM {t}", one=False)], default=str)
    assert "someone@bank" not in kept and "9812345678" not in kept                                                    # no UPI ID, no phone number
    again = await c.post("/api/me/billing/orders", json={"plan": "gold"})
    assert again.status_code == 409 and again.json()["detail"]["status"] == "already_included"


async def test_the_webhook_alone_is_enough_and_must_be_signed(app, anon, rzp):  # noqa: F811
    c = await signed_in(app, ME)
    o = (await c.post("/api/me/billing/orders", json={"plan": "equity"})).json()
    pay = rzp.pay(o["gatewayOrderId"])
    assert (await hook(anon, "payment.captured", pay, key="wrong")).status_code == 401
    assert (await anon.post("/api/billing/webhook", json={"event": "payment.captured"})).status_code == 401
    assert (await hook(anon, "payment.captured", {**pay, "order_id": "order_unknown"})).json()["done"] == "unknown"
    assert (await hook(anon, "payment.captured", {**pay, "status": "authorized"})).json()["done"] == "waiting"
    assert (await hook(anon, "payment.captured", pay, eid="evt_1", key=OLD_HOOK)).json()["done"] == "paid"            # signed just before the secret changed
    assert (await hook(anon, "payment.captured", pay, eid="evt_1")).json()["done"] == "duplicate"
    assert (await hook(anon, "payment.captured", pay, eid="evt_2")).json()["done"] == "already"
    assert (await c.get("/api/auth/me")).json()["user"]["plan"] == "equity"


async def test_a_webhook_that_broke_is_done_when_it_comes_again(app, anon, rzp, monkeypatch):  # noqa: F811
    c = await signed_in(app, ME)
    o = (await c.post("/api/me/billing/orders", json={"plan": "equity"})).json()
    pay, real = rzp.pay(o["gatewayOrderId"]), service.settle

    async def broken(*a, **k):
        raise RuntimeError("the database went away")
    monkeypatch.setattr(service, "settle", broken)
    try:
        assert (await hook(anon, "payment.captured", pay, eid="evt_9")).status_code == 500
    except RuntimeError:
        pass                                                              # the test client hands the error on; the server answers 500
    monkeypatch.setattr(service, "settle", real)
    assert (await hook(anon, "payment.captured", pay, eid="evt_9")).json()["done"] == "paid"


async def test_a_failed_try_then_a_good_one_and_a_lost_message(app, anon, rzp):  # noqa: F811
    c = await signed_in(app, ME)
    o = (await c.post("/api/me/billing/orders", json={"plan": "gold"})).json()
    bad = rzp.pay(o["gatewayOrderId"], status="failed", error_description="Your bank declined the payment.")
    await hook(anon, "payment.failed", bad)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE billing_orders SET checked_at = now()")
    v = (await c.get(f"/api/me/billing/orders/{o['ref']}")).json()
    assert v["status"] == "created" and v["error"] == "Your bank declined the payment."
    rzp.pay(o["gatewayOrderId"])                                           # paid, but neither the page nor a webhook says so
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE billing_orders SET checked_at = now() - interval '1 minute'")
    n = len(rzp.calls)
    v = (await c.get(f"/api/me/billing/orders/{o['ref']}")).json()
    assert v["status"] == "paid" and v["started"] and v["error"] is None and len(rzp.calls) == n + 1
    other = await signed_in(app, "other@example.com")
    assert (await other.get(f"/api/me/billing/orders/{o['ref']}")).status_code == 404                                 # nobody sees another member's payment


async def test_the_banks_page_sends_the_browser_back(app, anon, rzp):  # noqa: F811
    c = await signed_in(app, ME)
    o = (await c.post("/api/me/billing/orders", json={"plan": "gold"})).json()
    pay = rzp.pay(o["gatewayOrderId"], method="card")
    form = {"razorpay_payment_id": pay["id"], "razorpay_order_id": o["gatewayOrderId"], "razorpay_signature": "0" * 64}
    r = await anon.post(f"/api/billing/return?order={o['ref']}", data=form)
    assert r.status_code == 303 and r.headers["location"] == f"/checkout?order={o['ref']}&back=1"
    assert (await sql(app, "SELECT status FROM billing_orders WHERE ref = $1", o["ref"]))["status"] == "created"
    form["razorpay_signature"] = hexed(SECRET, f"{o['gatewayOrderId']}|{pay['id']}".encode())
    await anon.post(f"/api/billing/return?order={o['ref']}", data=form)
    assert (await sql(app, "SELECT status, method FROM billing_orders WHERE ref = $1", o["ref"]))["status"] == "paid"
    r = await anon.post("/api/billing/return?order=https://evil.test", data=form)
    assert r.headers["location"] == "/account/billing"                    # never sent anywhere but FinLit's own pages
    for odd in ("FL-ZZZZZZZZZZ", o["ref"] + "%0A", o["ref"].lower()):     # no such order, or not written as FinLit writes it
        assert (await anon.post(f"/api/billing/return?order={odd}", data=form)).headers["location"] == "/account/billing"
    assert not any(pay["id"] in path for _, path, _ in rzp.calls)         # an id a browser sent is never part of an address asked for


async def test_a_wrong_amount_starts_nothing_and_asks_for_the_team(app, anon, rzp):  # noqa: F811
    c = await signed_in(app, ME)
    o = (await c.post("/api/me/billing/orders", json={"plan": "platinum"})).json()
    assert (await hook(anon, "payment.captured", rzp.pay(o["gatewayOrderId"], amount=100))).json()["done"] == "review"
    row = await sql(app, "SELECT status, review, kind FROM billing_orders WHERE ref = $1", o["ref"])
    assert dict(row) == {"status": "paid", "review": "amount_mismatch", "kind": None}
    assert (await c.get("/api/auth/me")).json()["user"]["plan"] == "free"
    assert "did not start a plan" in (await last_mail(app, ME))["body"]


async def test_the_gateway_down_takes_no_money_and_leaves_nothing(app, rzp):  # noqa: F811
    c, rzp.down = await signed_in(app, ME), True
    r = await c.post("/api/me/billing/orders", json={"plan": "gold"})
    assert r.status_code == 503 and "No money was taken" in r.json()["detail"]["detail"]
    assert (await sql(app, "SELECT count(*) AS n FROM billing_orders"))["n"] == 0


# ---------------------------------------------------------------------------------------------------------------- renewal, upgrade, cancellation, refunds
async def test_renewing_adds_a_year_and_paying_twice_is_caught(app, anon, rzp):  # noqa: F811
    c = await signed_in(app, ME)
    end = datetime.now(timezone.utc) + timedelta(days=20)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE users SET plan = 'gold', plan_until = $2 WHERE email = $1", ME, end)
    first = (await c.post("/api/me/billing/orders", json={"plan": "gold"})).json()
    assert first["kind"] == "renew" and first["haveUntil"]
    async with app.state.store.pool.acquire() as conn:                    # a second tab, later: another order for the same thing
        await conn.execute("UPDATE billing_orders SET created_at = now() - interval '1 hour'")
    second = (await c.post("/api/me/billing/orders", json={"plan": "gold"})).json()
    assert second["ref"] != first["ref"]
    await hook(anon, "payment.captured", rzp.pay(first["gatewayOrderId"]))
    u = await sql(app, "SELECT plan_until FROM users WHERE email = $1", ME)
    assert timedelta(days=364) < u["plan_until"] - end < timedelta(days=367)
    assert (await hook(anon, "payment.captured", rzp.pay(second["gatewayOrderId"]))).json()["done"] == "review"
    assert (await sql(app, "SELECT review FROM billing_orders WHERE ref = $1", second["ref"]))["review"] == "duplicate"
    assert (await sql(app, "SELECT plan_until FROM users WHERE email = $1", ME))["plan_until"] == u["plan_until"]


async def test_cancelling_keeps_the_plan_to_its_end(app, rzp):  # noqa: F811
    c = await signed_in(app, ME)
    assert (await c.post("/api/me/billing/cancel")).status_code == 409
    await buy(app, c, rzp, "gold")
    before = await sql(app, "SELECT plan, plan_until FROM users WHERE email = $1", ME)
    assert (await c.post("/api/me/billing/cancel")).json()["current"]["cancelled"] is True
    assert await sql(app, "SELECT plan, plan_until FROM users WHERE email = $1", ME) == before
    assert (await c.post("/api/me/billing/resume")).json()["current"]["cancelled"] is False
    async with app.state.store.pool.acquire() as conn:                    # and when the year is over the member is on Free, by itself
        await conn.execute("UPDATE users SET plan_until = now() - interval '1 minute' WHERE email = $1", ME)
    await service.forget_cached(app, str((await sql(app, "SELECT id FROM users WHERE email = $1", ME))["id"]))
    assert (await c.get("/api/auth/me")).json()["user"]["plan"] == "free"


async def test_refunds(app, anon, rzp):  # noqa: F811
    c = await signed_in(app, ME)
    until = datetime.now(timezone.utc) + timedelta(days=100)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE users SET plan = 'equity', plan_until = $2 WHERE email = $1", ME, until)
    o, pay, _ = await buy(app, c, rzp, "gold")
    url = f"/api/admin/billing/{o['ref']}/refund"
    assert (await c.post(url, json={"reason": "technical"})).status_code == 403
    admin = await make_admin(app)
    secret = (await admin.post("/api/me/mfa/setup")).json()["secret"]
    assert (await admin.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    assert (await admin.post(url, json={"reason": "changed my mind"})).status_code == 422                             # only the policy's own reasons
    assert (await admin.post(url, json={"reason": "technical", "amountPaise": P["gold"] * 100 + 100})).status_code == 409
    r = await admin.post(url, json={"reason": "technical", "amountPaise": 50000})
    assert r.status_code == 200, r.text
    assert (await sql(app, "SELECT status FROM billing_orders WHERE ref = $1", o["ref"]))["status"] == "part_refunded"
    assert (await c.get("/api/auth/me")).json()["user"]["plan"] == "gold"

    rzp.lose = True                                                       # the refund is made, the answer is lost: asked again, it is found, not paid twice
    assert (await admin.post(url, json={"reason": "billing_error", "endPlan": True})).status_code == 503
    assert (await admin.post(url, json={"reason": "billing_error", "endPlan": True})).status_code == 200
    assert [x["amount"] for x in rzp.made] == [50000, P["gold"] * 100 - 50000]
    await hook(anon, "refund.processed", pay, refund=rzp.made[1])
    row = await sql(app, "SELECT status, refunded_paise, ended_at FROM billing_orders WHERE ref = $1", o["ref"])
    assert row["status"] == "refunded" and row["refunded_paise"] == P["gold"] * 100 and row["ended_at"]
    u = await sql(app, "SELECT plan, plan_until FROM users WHERE email = $1", ME)
    assert u["plan"] == "equity" and u["plan_until"] == until             # what the member had before is back
    assert (await admin.post(url, json={"reason": "technical"})).status_code == 409

    await hook(anon, "refund.failed", pay, refund={**rzp.made[1], "status": "failed"})
    row = await sql(app, "SELECT status, refunded_paise, review FROM billing_orders WHERE ref = $1", o["ref"])
    assert dict(row) == {"status": "part_refunded", "refunded_paise": 50000, "review": "refund_failed"}
    got = (await admin.get("/api/admin/billing?show=review")).json()
    assert got["mode"] == "test" and got["missing"] == [] and got["orders"][0]["review"] == "refund_failed" and len(got["orders"][0]["refunds"]) == 2
    assert SECRET not in json.dumps(got) and HOOK not in json.dumps(got)
    assert (await admin.post(f"/api/admin/billing/{o['ref']}/reviewed")).status_code == 200


async def test_a_refund_made_in_the_dashboard_and_a_dispute_are_seen(app, anon, rzp):  # noqa: F811
    c = await signed_in(app, ME)
    o, pay, _ = await buy(app, c, rzp, "gold")
    await hook(anon, "refund.processed", pay, refund={"id": "rfnd_outside", "payment_id": pay["id"], "amount": 10000, "status": "processed"})
    row = await sql(app, "SELECT refunded_paise, review FROM billing_orders WHERE ref = $1", o["ref"])
    assert dict(row) == {"refunded_paise": 10000, "review": "refunded_outside"}
    await hook(anon, "payment.dispute.created", pay, dispute={"id": "disp_1", "payment_id": pay["id"]})
    assert (await sql(app, "SELECT review FROM billing_orders WHERE ref = $1", o["ref"]))["review"] == "dispute_created"


async def test_the_payment_record_outlives_the_account(app, rzp):  # noqa: F811
    from test_auth import PW
    c = await signed_in(app, ME)
    o, _, _ = await buy(app, c, rzp, "gold")
    assert (await c.request("DELETE", "/api/me", json={"password": PW})).status_code == 200
    row = await sql(app, "SELECT user_id, status FROM billing_orders WHERE ref = $1", o["ref"])
    assert row["user_id"] is None and row["status"] == "paid"
