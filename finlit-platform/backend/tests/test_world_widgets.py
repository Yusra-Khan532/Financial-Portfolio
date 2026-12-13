"""Global Desk Part 25 (docs/WORLD.md, task #571): the widget layer. The symbol map lives in the register (`world_sources.widget`, migration 182,
seeded from world/register_data.py), GET /api/world/widgets serves it with the TradingView partner referral id from the server's environment, a
widget switched off in the Console is served as off with its reason, and the site's Content-Security-Policy allows exactly the widget hosts."""
import json
from datetime import datetime, timezone

import pytest

from finlit import web
from finlit.world import api as wapi
from finlit.world import register, widgets
from finlit.wording import problems
from test_auth import anon, app, make_admin  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)
from test_world_adapters import JOB_GROUPS, _mfa_admin  # JOB_GROUPS: rates-us and, since Part 3, the wire groups

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)
WIDGETS = [s for s in register.seed() if s["method"] == "widget"]


def _w(**o):
    w = dict(slot="strip", element="tv-ticker-tape", attrs={"item-size": "compact"}, symbols=(("FX:EURUSD", "Euro in US dollars"),), fallback=("sp500",))
    w.update(o)
    return w


# ------------------------------------------------------------------------------------------------ the symbol map in the seed
def test_three_widgets_one_per_slot_in_use():
    assert {s["id"]: s["widget"]["slot"] for s in WIDGETS} == {"tv-ticker-tape": "strip", "tv-market-overview": "board", "tv-economic-calendar": "calendar"}
    assert all(s["status"] == "active" and s["part"] == 25 and s["kind"] == "widget" for s in WIDGETS)
    assert all(s.get("widget") is None for s in register.seed() if s["method"] != "widget")       # only widgets carry a map
    strip = next(s["widget"] for s in WIDGETS if s["id"] == "tv-ticker-tape")
    syms = [p[0] for p in strip["symbols"]]
    # live FX, crypto and CFD world indices (the spec), with the rupee first
    assert syms[0] == "FX_IDC:USDINR" and "BITSTAMP:BTCUSD" in syms and "FOREXCOM:SPXUSD" in syms and "FOREXCOM:JP225" in syms
    assert not any(s.startswith(("NSE:", "NSEIX:", "MCX:")) for s in syms)       # the widgets lack them; FinLit's own tiles cover them
    board = next(s["widget"] for s in WIDGETS if s["id"] == "tv-market-overview")
    assert [n for n, _ in board["sections"]][0] == "India abroad" and ("NYSE:INFY", "Infosys ADR") in board["sections"][0][1]


def test_widget_labels_describe_never_advise():
    words = [l for s in WIDGETS for _, l in (s["widget"].get("symbols") or ())]
    words += [n for s in WIDGETS for n, _ in (s["widget"].get("sections") or ())]
    words += [l for s in WIDGETS for _, syms in (s["widget"].get("sections") or ()) for _, l in syms]
    words += list(widgets.WHAT.values()) + [widgets.OFF_WHY] + [s["note"] for s in WIDGETS] + [s["limits"] for s in WIDGETS]
    bad = {w: problems(w) for w in words if problems(w)}
    assert bad == {}, bad


@pytest.mark.parametrize("w,method,problem", [
    (_w(slot="sidebar"), "widget", "slot"), (_w(element="iframe"), "widget", "element"), (_w(attrs={"theme": "dark"}), "widget", "attrs"),
    (_w(attrs={"symbol-url": "https://x"}), "widget", "attrs"), (_w(symbols=(("AAPL", "Apple"),)), "widget", "EXCHANGE:SYMBOL"),
    (_w(symbols=(("FX:EURUSD", " "),)), "widget", "EXCHANGE:SYMBOL"), (_w(symbols=()), "widget", "no symbols"),
    (_w(sections=(("FX", (("FX:EURUSD", "Euro"),)),)), "widget", "both symbols and sections"), (_w(fallback=("S&P",)), "widget", "fallback"),
    (_w(colour="red"), "widget", "unknown key"), (_w(), "rss", "only to a source whose method is widget"), ("strip", "widget", "symbol map"),
])
def test_validate_widget_names_each_bad_map(w, method, problem):
    out = register.validate_widget(w, method)
    assert out and problem in " ".join(out), out


def test_validate_widget_accepts_a_calendar_without_symbols_and_the_seed_checks_maps():
    assert register.validate_widget(dict(slot="calendar", element="tv-economic-calendar", attrs={"countries": "in,us"})) == []
    row = dict(next(iter(WIDGETS)))
    row["widget"] = _w(slot="nowhere")
    assert "slot" in " ".join(register.validate([row]))
    row = dict(register.seed()[0], widget=_w())
    assert "method is widget" in " ".join(register.validate([row]))           # a feed cannot carry a widget map


# ------------------------------------------------------------------------------------------------ the answer
def _rows():
    return [{**s, "grp": s["group"], "enabled": True} for s in WIDGETS]


def test_build_without_and_with_the_referral_id(monkeypatch):
    out = widgets.build(_rows(), wapi.DELAY_LABEL, None, NOW)
    assert set(out["widgets"]) == {"strip", "board", "calendar"} and out["referral"] is None and out["symbolUrl"] is None
    assert out["scriptHost"] == "https://widgets.tradingview-widget.com" and out["locale"] == "en"
    s = out["widgets"]["strip"]
    assert s["element"] == "tv-ticker-tape" and s["on"] and s["why"] is None and s["delay"] == "Live"
    assert s["symbols"][0] == {"symbol": "FX_IDC:USDINR", "label": "US dollar in rupees"} and s["attrs"]["hide-chart"] is True
    assert s["attribution"] == "Market data and widget by TradingView." and "usdinr" in s["fallback"]
    assert out["widgets"]["board"]["delay"] == "Delayed 15 min" and out["widgets"]["board"]["sections"][0]["name"] == "India abroad"
    assert out["widgets"]["calendar"]["attrs"] == {"countries": "in,us,eu,gb,jp,cn"} and out["widgets"]["calendar"]["delay"] == "On release"
    ref = widgets.build(_rows(), wapi.DELAY_LABEL, "finlit42", NOW)
    assert ref["referral"] == "finlit42" and ref["symbolUrl"] == "https://www.tradingview.com/symbols/{tvexchange}-{tvsymbol}/?aff_id=finlit42"
    monkeypatch.setenv(widgets.REFERRAL_ENV, " 12345 ")
    assert widgets.referral_id() == "12345"
    monkeypatch.setenv(widgets.REFERRAL_ENV, "x\" onload=alert(1)")
    assert widgets.referral_id() is None                                       # only a plain id is ever passed to the page
    monkeypatch.delenv(widgets.REFERRAL_ENV)
    assert widgets.referral_id() is None


def test_build_serves_an_off_widget_with_its_reason_and_skips_retired_rows():
    rows = _rows()
    rows[0]["enabled"] = False
    out = widgets.build(rows, wapi.DELAY_LABEL, None, NOW)
    assert out["widgets"]["strip"]["on"] is False and out["widgets"]["strip"]["why"] == widgets.OFF_WHY
    rows[2]["status"] = "retired"
    assert "calendar" not in widgets.build(rows, wapi.DELAY_LABEL, None, NOW)["widgets"]
    # a second widget in the same slot stands in while the first is off
    spare = {**_rows()[0], "id": "tv-spare", "priority": 3}
    rows = _rows()
    rows[0]["enabled"] = False
    assert widgets.build(rows + [spare], wapi.DELAY_LABEL, None, NOW)["widgets"]["strip"]["id"] == "tv-spare"


# ------------------------------------------------------------------------------------------------ the table and the route
@pytest.mark.asyncio
async def test_sync_writes_the_symbol_map(app):  # noqa: F811
    pool = app.state.store.pool
    assert await register.sync(pool) == len(register.seed())
    async with pool.acquire() as conn:
        raw = await conn.fetchval("SELECT widget FROM world_sources WHERE id = 'tv-ticker-tape'")
        assert await conn.fetchval("SELECT count(*) FROM world_sources WHERE widget IS NOT NULL") == 3
        assert await conn.fetchval("SELECT widget FROM world_sources WHERE id = 'fed-h15'") is None
    m = json.loads(raw)
    assert m["slot"] == "strip" and m["symbols"][0] == ["FX_IDC:USDINR", "US dollar in rupees"] and m["attrs"]["hide-chart"] is True


@pytest.mark.asyncio
async def test_the_widgets_route_is_public_and_follows_the_console_switch(app, anon, monkeypatch):  # noqa: F811
    store = app.state.store
    await register.sync(store.pool)
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE world_sources SET enabled = true WHERE method = 'widget'")
    await store.redis.delete(widgets.CACHE_KEY)
    monkeypatch.delenv(widgets.REFERRAL_ENV, raising=False)
    r = await anon.get("/api/world/widgets")
    assert r.status_code == 200 and "public" in r.headers["cache-control"]
    b = r.json()
    assert set(b["widgets"]) == {"strip", "board", "calendar"} and all(w["on"] for w in b["widgets"].values())
    assert b["referral"] is None and b["symbolUrl"] is None and b["widgets"]["strip"]["symbols"][0]["symbol"] == "FX_IDC:USDINR"

    # the partner id from the server's environment (a new answer once the cache turns over)
    monkeypatch.setenv(widgets.REFERRAL_ENV, "777")
    assert (await anon.get("/api/world/widgets")).json()["referral"] is None              # still the cached answer
    await store.redis.delete(widgets.CACHE_KEY)
    assert (await anon.get("/api/world/widgets")).json()["symbolUrl"].endswith("aff_id=777")

    # an administrator pauses the strip in Console > World sources: the page is told at once and shows the fallback tile
    admin = await _mfa_admin(app, "world-widgets@example.com")
    assert (await admin.put("/api/world/admin/sources/tv-ticker-tape", json={"enabled": False, "note": "drill"})).status_code == 200
    s = (await anon.get("/api/world/widgets")).json()["widgets"]["strip"]
    assert s["on"] is False and s["why"] == widgets.OFF_WHY
    assert (await admin.put("/api/world/admin/sources/tv-ticker-tape", json={"enabled": True})).status_code == 200
    assert (await anon.get("/api/world/widgets")).json()["widgets"]["strip"]["on"] is True
    v = (await admin.get("/api/world/admin/sources")).json()
    assert not any(g["group"] == "widget-live" and g["byJob"] for g in v["groups"])   # widgets have no adapter: no job ever fetches them
    assert v["counts"]["byJob"] == JOB_GROUPS
    pub = {s["id"]: s for s in (await anon.get("/api/world/sources")).json()["sources"]}
    assert pub["tv-ticker-tape"]["status"] == "active" and pub["tv-ticker-tape"]["method"] == "Embedded widget"


# ------------------------------------------------------------------------------------------------ the site's Content-Security-Policy
def _csp():
    return {d.split()[0]: d.split()[1:] for d in web.SITE_HEADERS["Content-Security-Policy"].split("; ")}


def test_csp_allows_exactly_the_widget_hosts():
    c = _csp()
    assert c["script-src"] == ["'self'", "https://widgets.tradingview-widget.com", "https://www.googletagmanager.com"]   # + Google Analytics (task #685)
    assert c["frame-src"] == ["'self'", "https://widgets.tradingview-widget.com", "https://www.tradingview-widget.com"]
    assert c["connect-src"] == ["'self'", "https://snowplow-pixel.tradingview.com", "https://*.google-analytics.com", "https://*.analytics.google.com",
                                "https://www.googletagmanager.com"]   # + Google Analytics' hits (task #685)
    assert c["img-src"] == ["'self'", "data:", "https:"]                       # the symbol logos (s3-symbol-logo.tradingview.com)
    # everything else stays as strict as before
    assert c["default-src"] == ["'self'"] and c["object-src"] == ["'none'"] and c["frame-ancestors"] == ["'none'"] and c["base-uri"] == ["'none'"]
    assert c["font-src"] == ["'self'"] and c["worker-src"] == ["'self'"] and "'unsafe-eval'" not in web.SITE_HEADERS["Content-Security-Policy"]
    assert widgets.SCRIPT_HOST in c["script-src"]                              # the host the page loads from is the one the policy allows
