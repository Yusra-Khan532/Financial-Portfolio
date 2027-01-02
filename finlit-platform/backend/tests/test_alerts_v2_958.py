"""Task #958, step 2: the tables and the API of the new Alerts feature: every check of the pack's "Checks on the server", the copy of today's alerts, other
members' alerts, two requests at once, and the undo."""
import asyncio
import json
from pathlib import Path

import pytest

from finlit.alerts2 import catalog, copyold, instruments, options, text
from test_auth import anon, app, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, store  # noqa: F401  (fixtures)

V2 = "/api/alerts/v2"


# ------------------------------------------------------------------------------------------------------------------ without a database

def test_the_catalogue_is_checked_when_it_is_read(tmp_path):
    good = json.loads(catalog.PATH.read_text())
    for spoil in (lambda d: d["ready_made"].pop(), lambda d: d["ready_made"][0].update(id="price_above"), lambda d: d["automatic"][0].update(default_frequency="x"),
                  lambda d: d["ready_made"][0].update(label="Moves"), lambda d: d["ready_made"][0].update(default_value=4), lambda d: d["ready_made"][1].update(allowed_channels=["sms"])):
        bad = json.loads(json.dumps(good))
        spoil(bad)
        with pytest.raises(catalog.CatalogError, match="alerts.json is not valid"):
            catalog.check(bad)
    (tmp_path / "x.json").write_text("{")
    with pytest.raises(catalog.CatalogError, match="could not be read"):
        catalog.load(tmp_path / "x.json")


def test_values_and_labels():
    assert catalog.label("price_move_day", 5) == "Moves 5% or more in a day, up or down" and catalog.label("price_above", 1316.5) == "Goes above ₹1,316.50"
    assert catalog.label("price_above", 26000, "index") == "Goes above 26,000"
    for alert, v in (("price_move_day", 4), ("price_move_day", None), ("price_above", 0), ("price_above", -1), ("price_above", "1.234"), ("price_above", "nan"), ("price_above", "1e400"),
                     ("price_above", "abc"), ("price_above", True), ("high_52w", 5)):
        with pytest.raises(ValueError):
            catalog.clean_value(alert, v)
    assert catalog.applies("price_above", "one", "etf") and not catalog.applies("price_above", "all_stocks", None) and not catalog.applies("nav_fall_week", "one", "stock")


def test_names_and_figures_as_they_are_written():
    for raw, want in (("Sahyadri Power Ltd.", "Sahyadri Power"), ("Infosys Limited", "Infosys"), ("Acme Pvt. Ltd", "Acme"), ("Unlimited Foods Limited", "Unlimited Foods"), ("Limited", "Limited")):
        assert text.company(raw) == want
    assert text.price(1316.5) == "₹1,316.50" and text.price(800) == "₹800" and text.crore(1240.4) == "₹1,240 Cr" and text.number(12345678) == "1,23,45,678"
    assert text.pct(5.0) == "5%" and text.pct(-5.43) == "5.4%" and text.updown(-3) == "down 3%" and text.updown(0.01) == "unchanged"
    assert text.names(["A", "B"]) == "A and B" and text.names(list("ABCDE")) == "A, B, C and 2 more" and text.names([]) == ""


def test_no_advice_and_no_ltd_in_any_text():
    import re
    words = " ".join(str(v) for a in catalog.DATA["automatic"] + catalog.DATA["ready_made"] for v in (a.get("name"), a.get("description"), a.get("label"), a.get("help"),
                                                                                                       *[x for o in a["frequency_options"] for x in (o["label"], o["help"])]) if v)
    assert not re.search(r"\b(should|recommend\w*|target price|best|top pick|accumulate|ltd|limited)\b", words, re.I)
    # "FIIs buy", "Insiders buy or sell" and "a buyer no longer gets the benefit" say what others did, never what the reader should do
    assert {m for m in re.findall(r"[^ ]+ (?:buy|sell|buys|sells)\b", words)} <= {"FIIs buy", "FIIs sell", "Promoters sell", "Insiders buy", "or sell", "superinvestor buys", "or sells"}


# ------------------------------------------------------------------------------------------------------------------ with the database

async def open_it(app):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE feature_flags SET enabled = true WHERE name = 'alerts_v2'")


async def uid(conn, email="asha@example.com"):
    return await conn.fetchval("SELECT id FROM users WHERE lower(email) = $1", email)


def rule(**kw):
    return {"target": "one", "kind": "stock", "code": "RELIANCE", "alert": "price_move_day", "value": 5, "frequency": "day", "channel": "dashboard", **kw}


async def code_of(r):
    return r.status_code, (r.json().get("detail") or {}).get("status")


@pytest.mark.integration
async def test_closed_while_the_switch_is_off(app, anon):  # noqa: F811
    c = await signed_in(app)
    for call in (c.get(V2), c.get(V2 + "/sent"), c.get(V2 + "/names?q=rel"), c.post(V2 + "/rules", json=rule()), c.patch(V2 + "/settings", json={"pause": "week"}),
                 c.post(V2 + "/community/joined"), c.patch(V2 + "/automatic/results_out", json={"on": False})):
        assert (await call).status_code == 404
    await open_it(app)
    assert (await anon.get(V2)).status_code == 401
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM alert_rules") == 0


@pytest.mark.integration
async def test_the_page_of_a_new_member(app):  # noqa: F811
    await open_it(app)
    c = await signed_in(app, plan="platinum")
    p = (await c.get(V2)).json()
    assert p["rules"] == [] and p["old"] == [] and p["unread"] == 0 and p["has_holdings"] is False and p["closed"] == {}
    assert p["plan"] == {"key": "platinum", "alerts_used": 0, "alerts_limit": 300}
    w = p["whatsapp"]
    assert w["connected"] is False and w["used"] == 0 and w["limit"] == 100 and w["resets_on"].endswith("-01")
    assert p["settings"] == {"quiet_from": "20:00", "quiet_to": "08:00", "weekly_at": "sat_0900", "paused_until": None}
    autos = {a["alert"]: a for a in p["automatic"]}
    assert len(autos) == 13 and autos["results_date_concall"] == {"alert": "results_date_concall", "frequency": "q1", "channel": "whatsapp", "on": True}
    cat = (await c.get(V2 + "/catalog")).json()
    assert {k: cat[k] for k in catalog.DATA} == catalog.DATA and len(cat["news"]) == 10


@pytest.mark.integration
async def test_every_server_check(app):  # noqa: F811
    await open_it(app)
    c = await signed_in(app, plan="platinum")

    async def post(**kw):
        return await code_of(await c.post(V2 + "/rules", json=rule(**kw)))

    assert await post(alert="nope") == (400, "alert_not_allowed")
    assert await post(alert="nav_fall_week", value=3, frequency="wks") == (400, "alert_not_allowed")                      # a fund alert on a share
    assert await post(target="all_stocks", kind=None, code=None, alert="price_above", value=10, frequency="once") == (400, "alert_not_allowed")
    assert await post(code="NOSUCHSHARE") == (404, "unknown_name") and await post(kind="fund", code="abc", alert="nav_fall_week", value=3, frequency="wks") == (404, "unknown_name")
    assert await post(value=4) == (400, "bad_value") and await post(value=None) == (400, "bad_value")
    assert await post(frequency="now") == (400, "bad_choice") and await post(channel="community") == (400, "bad_choice")
    assert await post(alert="price_above", value=99999, frequency="once", channel="whatsapp") == (400, "bad_choice")       # price levels are for the dashboard
    assert await post(channel="whatsapp") == (400, "whatsapp_not_connected")
    one = (await c.get(V2 + "/one?kind=stock&code=reliance")).json()
    assert one["name"] == "Reliance Industries" and one["price"] > 0 and one["rules"] == [] and one["in_lists"] is False
    low, high = round(one["price"] - 10, 2), round(one["price"] + 10, 2)
    r = await c.post(V2 + "/rules", json=rule(alert="price_above", value=low, frequency="once"))
    assert await code_of(r) == (400, "price_already_passed") and r.json()["detail"]["detail"].startswith("Enter more than today's ₹")
    assert await post(alert="price_above", value=one["price"], frequency="once") == (400, "price_already_passed")            # not above: at the price
    assert await post(alert="price_below", value=high, frequency="once") == (400, "price_already_passed")
    assert await post(alert="price_above", value="12.345", frequency="once") == (400, "bad_value") and await post(alert="price_above", value=0, frequency="once") == (400, "bad_value")
    ok = await c.post(V2 + "/rules", json=rule(alert="price_above", value=high, frequency="once"))
    assert ok.status_code == 201 and ok.json()["label"] == "Goes above " + text.price(high) and ok.json()["status"] == "on"
    assert await post() == (201, None) and await post() == (409, "already_exists")
    assert await code_of(await c.patch(V2 + "/automatic/plan_expiring", json={"on": False})) == (400, "always_on")
    assert await code_of(await c.patch(V2 + "/automatic/ipo_alerts", json={"on": False})) == (404, "not_found")
    assert await code_of(await c.patch(V2 + "/automatic/results_out", json={"frequency": "x"})) == (400, "bad_choice")
    assert await code_of(await c.patch(V2 + "/automatic/prism_score_change", json={"channel": "whatsapp"})) == (400, "bad_choice")
    assert (await c.patch(V2 + "/automatic/results_out", json={"on": False, "frequency": "qs"})).json() == {"alert": "results_out", "frequency": "qs", "channel": "whatsapp", "on": False}
    page = (await c.get(V2)).json()
    assert page["plan"]["alerts_used"] == 2 and {a["alert"]: a["on"] for a in page["automatic"]}["results_out"] is False
    async with app.state.store.pool.acquire() as conn:
        st = await conn.fetchrow("SELECT s.* FROM alert_rule_state s JOIN alert_rules r ON r.id = s.rule_id WHERE r.alert = 'price_above'")
        assert float(st["last_value"]) == pytest.approx(one["price"]) and st["armed"]


@pytest.mark.integration
async def test_change_turn_off_delete_and_undo(app):  # noqa: F811
    await open_it(app)
    c = await signed_in(app, plan="platinum")
    price = (await c.get(V2 + "/one?kind=stock&code=RELIANCE")).json()["price"]
    rid = (await c.post(V2 + "/rules", json=rule(alert="price_above", value=round(price + 10, 2), frequency="once"))).json()["id"]
    assert (await c.patch(f"{V2}/rules/{rid}", json={"on": False})).json()["status"] == "off"
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE scores SET price = price + 20 WHERE symbol = 'RELIANCE'")
    await app.state.store.redis.delete("live:quote")
    back = (await c.patch(f"{V2}/rules/{rid}", json={"on": True})).json()
    assert back["status"] == "on" and back["waits"] is True                                                                  # "It waits for the next cross."
    assert await code_of(await c.patch(f"{V2}/rules/{rid}", json={"value": round(price + 5, 2)})) == (400, "price_already_passed")
    assert (await c.patch(f"{V2}/rules/{rid}", json={"value": round(price + 50, 2), "frequency": "every"})).json()["frequency"] == "every"
    assert await code_of(await c.patch(f"{V2}/rules/{rid}", json={})) == (400, "nothing_to_change")
    assert (await c.delete(f"{V2}/rules/{rid}")).status_code == 200 and (await c.get(V2)).json()["rules"] == []
    assert await code_of(await c.patch(f"{V2}/rules/{rid}", json={"on": False})) == (404, "not_found")
    assert (await c.post(f"{V2}/rules/{rid}/restore")).json()["id"] == rid and len((await c.get(V2)).json()["rules"]) == 1
    # a copy added meanwhile: the deleted one cannot come back beside it
    a = (await c.post(V2 + "/rules", json=rule())).json()["id"]
    await c.delete(f"{V2}/rules/{a}")
    assert (await c.post(V2 + "/rules", json=rule())).status_code == 201
    assert await code_of(await c.post(f"{V2}/rules/{a}/restore")) == (409, "already_exists")


@pytest.mark.integration
async def test_another_members_alert_is_not_found(app):  # noqa: F811
    await open_it(app)
    a, b = await signed_in(app, plan="platinum"), await signed_in(app, "ravi@example.com", plan="platinum")
    rid = (await a.post(V2 + "/rules", json=rule())).json()["id"]
    for call in (b.patch(f"{V2}/rules/{rid}", json={"on": False}), b.delete(f"{V2}/rules/{rid}"), b.post(f"{V2}/rules/{rid}/restore"), a.patch(f"{V2}/rules/r_x", json={"on": False}),
                 a.delete(f"{V2}/rules/{rid[2:]}"), a.delete(f"{V2}/rules/r_99999999999999999999")):
        assert await code_of(await call) == (404, "not_found")
    async with app.state.store.pool.acquire() as conn:
        ev = await conn.fetchval("INSERT INTO alert_events (user_id, alert, title, body, dedupe_key) VALUES ($1, 'price_move_day', 't', 'b', 'k') RETURNING id", await uid(conn))
    assert (await b.get(V2)).json()["rules"] == [] and (await b.get(f"{V2}/sent")).json()["sent"] == []
    assert (await b.post(V2 + "/sent/read", json={"ids": [f"e_{ev}"]})).status_code == 200 and (await a.get(V2 + "/sent")).json()["unread"] == 1
    assert (await a.get(V2)).json()["rules"][0]["status"] == "on"


@pytest.mark.integration
async def test_plan_limit_and_plans(app):  # noqa: F811
    await open_it(app)
    c = await signed_in(app)                                                                                               # Free: 3 alerts
    ids = [(await c.post(V2 + "/rules", json=rule(value=v))).json()["id"] for v in (2, 3, 5)]
    r = await c.post(V2 + "/rules", json=rule(value=7))
    assert await code_of(r) == (409, "plan_limit") and r.json()["detail"]["detail"] == "Your plan allows 3 alerts. Turn one off, or see Plans."
    await c.patch(f"{V2}/rules/{ids[0]}", json={"on": False})
    assert (await c.post(V2 + "/rules", json=rule(value=7))).status_code == 201
    assert await code_of(await c.patch(f"{V2}/rules/{ids[0]}", json={"on": True})) == (409, "plan_limit")                   # also when turning one on
    assert (await c.post("/api/alerts", json={"symbol": "RELIANCE", "metric": "price", "op": "above", "value": 99999})).json()["detail"]["status"] == "plan_limit"   # today's form counts them too
    closed = (await c.get(V2)).json()["closed"]
    assert closed["prism_below"] == "This alert is part of the Gold and Platinum plans." and closed["pe_below"] == "This alert is part of every paid plan." and "price_above" not in closed
    assert await code_of(await c.post(V2 + "/rules", json=rule(alert="pe_below", value=20, frequency="now"))) == (403, "plan_required")
    assert (await c.get(V2)).json()["whatsapp"]["in_plan"] is False


@pytest.mark.integration
async def test_two_requests_at_once(app):  # noqa: F811
    await open_it(app)
    c = await signed_in(app)
    got = await asyncio.gather(*[c.post(V2 + "/rules", json=rule()) for _ in range(5)])
    assert sorted(r.status_code for r in got) == [201, 409, 409, 409, 409]
    got = await asyncio.gather(*[c.post(V2 + "/rules", json=rule(value=v, alert=a)) for v in (2, 3, 7, 10) for a in ("price_rise_day", "price_fall_day")])
    assert sorted(r.status_code for r in got) == [201, 201, 409, 409, 409, 409, 409, 409]
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM alert_rules WHERE status = 'on'") == 3


OLD = [("price", "above", 99999, "once", "active", ["app"], None), ("price", "below", 1, "every", "paused", ["app", "browser"], "my note"), ("move_abs", "above", 5, "every", "active", ["app"], None),
       ("change_pct", "below", -3, "once", "done", ["app"], None), ("rsi14", "above", 70, "every", "active", ["app"], None), ("rsi14", "above", 70, "once", "active", ["app"], None),
       ("move_abs", "above", 4, "every", "active", ["app"], None), ("return_1m", "above", 10, "once", "active", ["app"], None), ("price", "above", 88888, "once", "active", ["app", "whatsapp"], None),
       ("move_abs", "above", 5, "once", "active", ["app"], None)]


@pytest.mark.integration
async def test_todays_alerts_are_copied_once_and_none_is_lost(app, monkeypatch):  # noqa: F811
    c = await signed_in(app, plan="platinum")
    async with app.state.store.pool.acquire() as conn:
        u = await uid(conn)
        for m, op, v, rep, st, ch, note in OLD:
            await conn.execute("INSERT INTO alerts (user_id, symbol, metric, op, value, repeat, status, channels, note, met, last_value) VALUES ($1, 'RELIANCE', $2, $3, $4, $5, $6, $7, $8, false, 50)", u, m, op, v, rep, st, ch, note)
        await conn.execute("INSERT INTO alerts (user_id, symbol, metric, op, channels, list_ref, kinds) VALUES ($1, '', 'discover_filing', 'event', '{app}', 'mine', '{order}')", u)
        before = [dict(r) for r in await conn.fetch("SELECT * FROM alerts ORDER BY id")]
        dry = await copyold.copy(conn, dry=True)
        assert await conn.fetchval("SELECT count(*) FROM alert_rules") == 0
        first = await copyold.copy(conn)
        assert first["read"] == 11 and first["copied"] == 5 and sum(first["skipped"].values()) == 6 and dry["read"] == 11
        assert first["skipped"] == {"\"once\" is not a choice of the new alert": 1, "a value the new form does not offer": 1, "no ready-made alert says the same": 1,
                                    "sent on today's WhatsApp connection": 1, "the same alert is there already": 1, "about a whole list": 1}
        again = await copyold.copy(conn)
        assert again["copied"] == 0 and again["already"] == 5 and await conn.fetchval("SELECT count(*) FROM alert_rules") == 5
        assert [dict(r) for r in await conn.fetch("SELECT * FROM alerts ORDER BY id")] == before                              # the old table is only read
        rows = {(r["alert"], r["frequency"]): r for r in await conn.fetch("SELECT * FROM alert_rules")}
        assert {k: (float(r["value"]), r["status"], r["push"], r["note"]) for k, r in rows.items()} == {
            ("price_above", "once"): (99999, "on", False, None), ("price_below", "every"): (1, "off", True, "my note"), ("price_move_day", "every"): (5, "on", False, None),
            ("price_fall_day", "once"): (3, "sent", False, None), ("rsi_above", "now"): (70, "on", False, None)}
    # the old engine: all of them while the switch is off, only the ones that were not copied while it is on
    from finlit import alertengine as eng
    asked = []

    async def values(conn, symbols, metrics):
        asked.append(set(metrics))
        return {}
    monkeypatch.setattr(eng, "load_values", values)
    await eng.evaluate(app.state.store.pool, None, "http://x")
    await open_it(app)
    await eng.evaluate(app.state.store.pool, None, "http://x")
    assert asked == [{"price", "move_abs", "rsi14", "return_1m"}, {"price", "move_abs", "rsi14", "return_1m"}]                # a 4% move, "once" RSI and the WhatsApp one stay with it
    page = (await c.get(V2)).json()
    assert len(page["rules"]) == 5 and len(page["old"]) == 6 and page["plan"]["alerts_used"] == 3 + 6
    assert next(o for o in page["old"] if o["metric"] == "return_1m")["name"] == "Reliance Industries"
    # an old alert removed through today's address takes its copy with it; one changed there is copied again as it is now
    gone = next(r for r in before if r["metric"] == "price" and r["value"] == 99999)["id"]
    assert (await c.delete(f"/api/alerts/{gone}")).status_code == 200
    mv = next(r for r in before if r["metric"] == "move_abs" and r["value"] == 5 and r["repeat"] == "every")["id"]
    assert (await c.patch(f"/api/alerts/{mv}", json={"value": 7})).status_code == 200
    page = (await c.get(V2)).json()
    assert {(r["alert"], r["value"]) for r in page["rules"] if r["status"] == "on"} >= {("price_move_day", 7.0), ("price_move_day", 5.0)} and not any(r["alert"] == "price_above" for r in page["rules"])


@pytest.mark.integration
async def test_settings_and_community(app):  # noqa: F811
    await open_it(app)
    c = await signed_in(app)
    s = (await c.patch(V2 + "/settings", json={"quiet_from": "22:00", "quiet_to": "07:00", "weekly_at": "fri_1900"})).json()
    assert (s["quiet_from"], s["quiet_to"], s["weekly_at"]) == ("22:00", "07:00", "fri_1900")
    assert (await c.patch(V2 + "/settings", json={"quiet_from": None, "quiet_to": None})).json()["quiet_from"] is None
    for bad in ({"quiet_from": "9 pm", "quiet_to": "08:00"}, {"quiet_from": "20:00"}, {"quiet_from": "08:00", "quiet_to": "08:00"}, {"weekly_at": "mon_0900"}, {"pause": "year"}):
        assert await code_of(await c.patch(V2 + "/settings", json=bad)) == (400, "bad_choice")
    assert (await c.patch(V2 + "/settings", json={"pause": "always"})).json()["paused_until"] == "always"
    assert (await c.patch(V2 + "/settings", json={"pause": "tomorrow"})).json()["paused_until"].endswith("08:00:00+05:30")
    assert (await c.get(V2)).json()["settings"]["paused_until"] and (await c.patch(V2 + "/settings", json={"pause": None})).json()["paused_until"] is None
    assert (await c.get(V2)).json()["community"] == {"invite_url": None, "tapped_join": False}
    await c.post(V2 + "/community/joined")
    async with app.state.store.pool.acquire() as conn:
        await options.put(conn, "community_invite", "https://chat.whatsapp.com/abc", "team")
        with pytest.raises(ValueError):
            await options.put(conn, "community_invite", "https://evil.example/abc", "team")
        with pytest.raises(ValueError):
            await options.put(conn, "whatsapp_per_month", {"free": 1}, "team")
    assert (await c.get(V2)).json()["community"] == {"invite_url": "https://chat.whatsapp.com/abc", "tapped_join": True}


@pytest.mark.integration
async def test_sent_alerts(app):  # noqa: F811
    await open_it(app)
    c = await signed_in(app)
    async with app.state.store.pool.acquire() as conn:
        u = await uid(conn)
        n = await conn.fetchval("INSERT INTO notifications (user_id, kind, title, link) VALUES ($1, 'alert', 't', '/alerts/sent') RETURNING id", u)
        for i in range(35):
            await conn.execute("INSERT INTO alert_events (user_id, alert, title, body, dedupe_key, notification_id, channel) VALUES ($1, 'price_move_day', $2, 'b', $3, $4, $5)",
                               u, f"Alert {i}", f"k{i}", n if i == 34 else None, "whatsapp" if i >= 32 else "dashboard")
        ids = [r["id"] for r in await conn.fetch("SELECT id FROM alert_events ORDER BY id")]
        for eid, st, why in ((ids[34], "failed", None), (ids[33], "skipped", "limit"), (ids[32], "delivered", None)):
            m = await conn.fetchval("INSERT INTO alert_messages (user_id, group_key, template, status, reason) VALUES ($1, $2, 'x', $3, $4) RETURNING id", u, str(eid), st, why)
            await conn.execute("INSERT INTO alert_message_events VALUES ($1, $2)", m, eid)
    one = (await c.get(V2 + "/sent")).json()
    assert len(one["sent"]) == 30 and one["unread"] == 35 and [x["place"]["text"] for x in one["sent"][:4]] == ["WhatsApp failed, kept here", "WhatsApp limit used, kept here", "WhatsApp", "Dashboard"]
    two = (await c.get(f"{V2}/sent?cursor={one['next']}")).json()
    assert len(two["sent"]) == 5 and two["next"] is None
    assert (await c.post(V2 + "/sent/read", json={"ids": [f"e_{ids[34]}", "x", "e_"]})).json()["unread"] == 34
    assert (await c.get("/api/notifications")).json()["unread"] == 0                                                         # the bell shows the same one
    assert len((await c.get(f"{V2}/sent?unread=1&cursor={one['next']}")).json()["sent"]) == 5 and len((await c.get(V2 + "/sent?cursor=junk")).json()["sent"]) == 30
    # the other notices of the bell (today's alerts, saved screens) stand in the same list and the same count
    async with app.state.store.pool.acquire() as conn:
        old = await conn.fetchval("INSERT INTO notifications (user_id, kind, title, body, link, symbol) VALUES ($1, 'screen', 'A new match', 'b', '/screener', 'TCS') RETURNING id", u)
    top = (await c.get(V2 + "/sent?unread=1")).json()
    assert top["unread"] == 35 and top["sent"][0]["id"] == f"n_{old}" and top["sent"][0]["title"] == "A new match" and top["sent"][0]["rule"] is None
    assert (await c.post(V2 + "/sent/read", json={"ids": [f"n_{old}"]})).json()["unread"] == 34
    assert await code_of(await c.post(V2 + "/sent/read", json={})) == (400, "nothing_to_change")
    assert (await c.post(V2 + "/sent/read", json={"all": True})).json()["unread"] == 0


@pytest.mark.integration
async def test_pick_one_and_what_the_member_holds(app):  # noqa: F811
    await open_it(app)
    c = await signed_in(app, plan="platinum")
    got = (await c.get(V2 + "/names?q=relian")).json()["names"]
    assert got[0]["code"] == "RELIANCE" and got[0]["name"] == "Reliance Industries" and got[0]["price"] > 0
    assert (await c.get(V2 + "/names?q=nifty bank")).json()["names"][0] == {"kind": "index", "code": "NIFBAN", "name": "Nifty Bank", "price": None}
    assert (await c.get(V2 + "/names?q=%25_")).json()["names"] == [] and (await c.get(V2 + "/names?q=r")).json()["names"] == []
    async with app.state.store.pool.acquire() as conn:
        u = await uid(conn)
        await conn.execute("INSERT INTO user_state (user_id, portfolio, watchlist) VALUES ($1, $2::jsonb, $3::jsonb) ON CONFLICT (user_id) DO UPDATE SET portfolio = EXCLUDED.portfolio, watchlist = EXCLUDED.watchlist",
                           u, json.dumps({"holdings": [{"symbol": "RELIANCE"}]}), json.dumps({"lists": [{"id": "a", "symbols": ["RELIANCE", "TCS"]}]}))
        m = (await instruments.mine(conn, [u]))[str(u)]
        assert m.held == ["RELIANCE"] and m.stocks == ["RELIANCE", "TCS"] and m.any_held
    assert (await c.get(V2)).json()["has_holdings"] is True and (await c.get(V2 + "/one?kind=stock&code=RELIANCE")).json()["in_lists"] is True


@pytest.mark.integration
async def test_the_migrations_can_be_undone_and_done_again(app):  # noqa: F811
    store_ = app.state.store
    undo = Path(catalog.__file__).with_name("undo.sql").read_text()
    async with store_.pool.acquire() as conn:
        mine = {"alert_rules", "alert_rule_state", "alert_automatic", "alert_settings", "whatsapp_contacts", "alert_events", "alert_messages", "alert_message_events", "alert_weekly", "company_news", "company_news_filings",
                "community_posts", "alert_options", "alert_testers"}
        tables = {r[0] for r in await conn.fetch("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")}
        assert mine <= tables
        await conn.execute(undo)
        assert {r[0] for r in await conn.fetch("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")} == tables - mine
        assert await conn.fetchval("SELECT count(*) FROM feature_flags WHERE name = 'alerts_v2'") == 0
    await store_.migrate()
    async with store_.pool.acquire() as conn:
        assert mine <= {r[0] for r in await conn.fetch("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")}
