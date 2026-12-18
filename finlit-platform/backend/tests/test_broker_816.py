"""Task #816 (FinLit AI plan D14): broker import, read-only.

The plan: "a member links one broker account to bring in holdings only (never orders, never trading permission), first one broker; ... consent and
removal in one click; nothing stored beyond the holdings. Needs the broker's developer account (for the team)." These tests prove: the link is offered
only with the switch on and the app's key and secret set; the consent starts a one-use state for this member only; the callback refuses an unknown,
used or another member's state without asking the broker; the token is used once and never stored (only the holdings wait 10 minutes, then are read
once); the holdings come back as a holdings CSV the Equity portfolio's import reads by ISIN; nothing but holdings is asked of the broker.
"""
from __future__ import annotations

from decimal import Decimal

import pytest

from finlit import brokerlink as B
from test_auth import app, new_client, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration
HOLDINGS = {"status": "success", "data": [
    {"isin": "INE002A01018", "company_name": "RELIANCE INDUSTRIES LTD", "trading_symbol": "RELIANCE", "quantity": 10, "t1_quantity": 2,
     "average_price": 1250.55},
    {"isin": "INE467B01029", "company_name": "TATA CONSULTANCY SERV LT", "trading_symbol": "TCS", "quantity": 3, "average_price": 0},
    {"isin": "BAD", "trading_symbol": "X", "quantity": 5},
    {"isin": "INE009A01021", "trading_symbol": "INFY", "quantity": 0, "average_price": 1400}]}


def test_the_holdings_answer_becomes_rows_and_a_holdings_csv():
    rows, skipped = B.parse_holdings(HOLDINGS)
    assert skipped == 2                                                     # no valid ISIN; a quantity of 0
    assert rows[0] == {"isin": "INE002A01018", "name": "RELIANCE INDUSTRIES LTD", "symbol": "RELIANCE", "qty": Decimal("12"), "avg": Decimal("1250.55")}
    assert rows[1]["avg"] is None                                           # 0 is "not known", never a price
    csv = B.to_csv(rows).splitlines()
    assert csv == ["ISIN,Instrument,Quantity,Average price", "INE002A01018,RELIANCE INDUSTRIES LTD,12,1250.55", "INE467B01029,TATA CONSULTANCY SERV LT,3,"]
    with pytest.raises(ValueError):
        B.parse_holdings({"status": "error"})


def test_read_only_and_nothing_stored_by_design():
    src = open(B.__file__).read()
    assert src.count("api.upstox.com") == 3 and "order" not in B.HOLDINGS_URL and "funds" not in B.HOLDINGS_URL
    assert "del token" in src and "redis.set(f\"broker:import" in src and "token" not in src.split("redis.set(f\"broker:import")[1].split(")")[0]
    assert any("trade" in n for n in B.NEVER)


async def _switch(app, on: bool):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ('broker_link', $1) ON CONFLICT (name) DO UPDATE SET enabled = $1", on)


@pg
async def test_the_link_is_offered_only_when_switched_on_and_registered(app, monkeypatch):  # noqa: F811
    c = await signed_in(app, "eq@example.com", plan="gold")
    monkeypatch.delenv("BROKER_UPSTOX_API_KEY", raising=False)
    await _switch(app, False)
    s = (await c.get("/api/me/broker/status")).json()
    assert s["offered"] is False and "being set up" in s["why"] and s["broker"]["name"] == "Upstox"
    assert (await c.post("/api/me/broker/upstox/start")).status_code == 503
    await _switch(app, True)
    assert (await c.get("/api/me/broker/status")).json()["offered"] is False          # switched on, but the app is not registered
    monkeypatch.setenv("BROKER_UPSTOX_API_KEY", "test-key")
    monkeypatch.setenv("BROKER_UPSTOX_API_SECRET", "test-secret")
    r = await c.get("/api/me/broker/status")
    assert r.json()["offered"] is True and r.headers["cache-control"] == "private, no-store"
    async with new_client(app) as anon:
        assert (await anon.get("/api/me/broker/status")).status_code == 401
    await _switch(app, False)
    await c.aclose()


@pg
async def test_consent_callback_and_one_time_import(app, monkeypatch):  # noqa: F811
    monkeypatch.setenv("BROKER_UPSTOX_API_KEY", "test-key")
    monkeypatch.setenv("BROKER_UPSTOX_API_SECRET", "test-secret")
    await _switch(app, True)
    asked: list = []

    async def exchange(client, code):
        asked.append(("token", code))
        return "secret-token-123"

    async def holdings(client, token):
        asked.append(("holdings", token))
        return HOLDINGS
    monkeypatch.setattr(B, "_exchange", exchange)
    monkeypatch.setattr(B, "_holdings", holdings)
    c = await signed_in(app, "eq2@example.com", plan="gold")
    other = await signed_in(app, "other@example.com", plan="gold")
    try:
        r = await c.post("/api/me/broker/upstox/start")
        url = r.json()["url"]
        assert url.startswith("https://api.upstox.com/v2/login/authorization/dialog?") and "client_id=test-key" in url and "response_type=code" in url
        state = url.split("state=")[1].split("&")[0]
        # another member's browser cannot use this member's state, and nothing is asked of the broker
        r = await other.get("/api/me/broker/upstox/callback", params={"code": "abcd1234", "state": state}, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/holdings?broker_error=expired" and asked == []
        # the state was spent by that try (one use): the member links again
        state = (await c.post("/api/me/broker/upstox/start")).json()["url"].split("state=")[1].split("&")[0]
        r = await c.get("/api/me/broker/upstox/callback", params={"code": "abcd1234", "state": state}, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"].startswith("/holdings?broker=")
        assert asked == [("token", "abcd1234"), ("holdings", "secret-token-123")]
        nonce = r.headers["location"].split("broker=")[1]
        # the token is nowhere: not in Redis, not in the audit log
        keys = [k.decode() if isinstance(k, bytes) else k async for k in app.state.store.redis.scan_iter("broker:*")]
        for k in keys:
            assert "secret-token-123" not in str(await app.state.store.redis.get(k))
        async with app.state.store.pool.acquire() as conn:
            logged = await conn.fetch("SELECT action, meta::text AS meta FROM audit_events WHERE action LIKE 'broker_link%' ORDER BY id")
        assert [x["action"] for x in logged][-1] == "broker_link_read" and not any("secret-token" in x["meta"] or "INE00" in x["meta"] for x in logged)
        # the same state again: refused
        assert (await c.get("/api/me/broker/upstox/callback", params={"code": "abcd1234", "state": state}, follow_redirects=False)
                ).headers["location"].endswith("expired")
        # another member cannot read this member's import; the member reads it once
        assert (await other.get(f"/api/me/broker/import/{nonce}")).status_code == 404
        r = await c.get(f"/api/me/broker/import/{nonce}")
        body = r.json()
        assert r.headers["cache-control"] == "private, no-store" and body["lines"] == 2 and body["skipped"] == 2
        assert body["csv"].startswith("ISIN,Instrument,Quantity,Average price\nINE002A01018,") and body["file"] == "Upstox holdings.csv"
        assert (await c.get(f"/api/me/broker/import/{nonce}")).status_code == 404                     # gone after one read
        # the member said no on the broker's page
        state = (await c.post("/api/me/broker/upstox/start")).json()["url"].split("state=")[1].split("&")[0]
        r = await c.get("/api/me/broker/upstox/callback", params={"error": "access_denied", "state": state}, follow_redirects=False)
        assert r.headers["location"] == "/holdings?broker_error=declined"
    finally:
        await _switch(app, False)
        await c.aclose()
        await other.aclose()


@pg
async def test_a_plan_without_the_equity_portfolio_cannot_link(app, monkeypatch):  # noqa: F811
    monkeypatch.setenv("BROKER_UPSTOX_API_KEY", "test-key")
    monkeypatch.setenv("BROKER_UPSTOX_API_SECRET", "test-secret")
    await _switch(app, True)
    c = await signed_in(app, "free@example.com")
    try:
        assert (await c.post("/api/me/broker/upstox/start")).status_code == 403
    finally:
        await _switch(app, False)
        await c.aclose()
