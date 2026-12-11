"""Global Desk Part 19 (docs/WORLD.md D117-D120, task #648): saved feeds, alerts and exposure digests.

The pure part on planted inputs: a saved feed is the desk's own parameters, checked; the market gate's hook (task #646); how a story reaches a
holding, a watchlist stock, a fund and a saved feed; the plan cuts (feeds on every plan, the plan's number of them; alerts during the day on
holdings and watchlists for Gold and Platinum; shares and funds in the digest by area); the words of an alert and the wording check that withholds
it; quiet hours, the daily cap and the digest's clock; the digest grouped by holding and by driver with the channel line. Then the job against the
database (held while world_desk or world_alerts is off, one alert a story a member, quiet hours, the cap, the digest and its e-mail) and the routes
(desk_closed, alerts_closed, the feed limit, the member's own rows only)."""
from datetime import datetime, timedelta, timezone

import pytest

from finlit.auth import entitlements as ent
from finlit.world import alerts as A
from finlit.world import alerts_api as AA
from finlit.world import alerts_job as J
from finlit.world import api as wapi
from finlit.world import channels as C
from finlit.world import channels_api as CA
from finlit.world import flags
from finlit.world import register, wire
from finlit.world import wording as W
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, store  # noqa: F401  (fixtures)

NOW = datetime(2026, 12, 10, 6, 0, tzinfo=timezone.utc)
PAINTS = C.find("basic_industry", "Paints")["code"]
IT_SOFTWARE = C.find("industry", "IT - Software")["code"]
ASIAN = {"sector": "Consumer Durables", "industry": "Consumer Durables", "basic_industry": "Paints"}
INFY = {"sector": "Information Technology", "industry": "IT - Software", "basic_industry": "Computers - Software & Consulting"}


def rule(code, name, strength, level):
    return {"code": code, "levelLabel": level, "name": name, "strength": strength, "strengthLabel": C.STRENGTH_LABEL[strength], "effect": "headwind",
            "effectLabel": "Headwind", "line": f"A line about {name}.", "why": "A reason.", "pulse": None}


def library():
    crude = {"code": "crude-oil", "name": "Crude oil", "channels": [{"name": "Input cost", "rules": [rule(PAINTS, "Paints", "strong", "Basic industry")]}]}
    rupee = {"code": "rupee", "name": "Rupee", "channels": [{"name": "Export earnings", "rules": [rule(IT_SOFTWARE, "IT - Software", "moderate", "Industry")]}]}
    return {"drivers": [crude, rupee]}


def story(i, hours_ago, tags=(), ents=(), level="medium", title=None, market=None, first_h=None):
    s = {"id": i, "title": title or f"Story {i}", "lead": {"outlet": "Example Times"}, "outlets": 3, "facts": f"Reported by 3 outlets ({i}).",
         "lastSeen": (NOW - timedelta(hours=hours_ago)).isoformat(), "firstSeen": (NOW - timedelta(hours=first_h if first_h is not None else hours_ago)).isoformat(),
         "importance": {"score": 50.0, "level": level, "label": level.title()}, "tabs": ["world"], "markets": [], "corporate": [], "countries": [],
         "outletNames": ["Example Times"], "drivers": [], "sectors": [], "official": False, "languages": ["en"], "entities": [],
         "entityIds": [f"co:{e}" for e in ents], "tagged": [{"code": d, "name": {"crude-oil": "Crude oil", "rupee": "Rupee"}[d], "score": 0.9} for d in tags],
         "reach": []}
    if market is not None:
        s["market"] = market
    return s


FACT = {"type": "input_import_share", "label": "Raw materials priced off crude oil, share of raw materials", "shown": "38%", "fyLabel": "FY26",
        "source": {"title": "Annual Report 2025-26", "page": 112}}


def member(plan="gold", holdings=("ASIANPAINT",), watchlist=("INFY",), feeds=(), prefs=None, admin=False):
    m = A.Member(id="u1", email="m@example.com", plan=plan, admin=admin, feeds=list(feeds), holdings=list(holdings), watchlist=list(watchlist),
                 prefs={**A.PREFS_DEFAULT, **(prefs or {})})
    m.places = {"ASIANPAINT": A.place_of("ASIANPAINT", "Asian Paints", ASIAN, [FACT]), "INFY": A.place_of("INFY", "Infosys", INFY, [])}
    return m


# ------------------------------------------------------------------------------------------------ saved feeds
def test_a_saved_feed_is_the_desks_own_parameters_checked_and_in_one_order():
    p = A.normalize_feed({"hold": "1", "driver": "rupee,crude-oil,BAD CODE", "tab": "us", "importance": "high", "hours": "48", "q": "  oil   prices ",
                          "sym": "reliance", "sector": "in0301", "junk": "x", "official": "yes", "wl": "0", "market": "shares,nothing"})
    assert list(p) == ["tab", "market", "driver", "sector", "importance", "official", "q", "sym", "hold"]
    assert p == {"tab": "us", "market": "shares", "driver": "rupee,crude-oil", "sector": "IN0301", "importance": "high", "official": "1", "q": "oil prices",
                 "sym": "RELIANCE", "hold": "1"}
    assert A.normalize_feed({"tab": "nowhere", "hours": "abc"}) == {}
    assert A.feed_href(p, 7).startswith("/world?tab=us&market=shares&driver=rupee,crude-oil") and A.feed_href(p, 7).endswith("&hold=1&feed=7")
    assert A.feed_href({}) == "/world"
    names = {"driver": {"rupee": "Rupee", "crude-oil": "Crude oil"}}
    assert A.feed_parts(p, names)[2] == "Driver: Rupee, Crude oil" and "My holdings" in A.feed_parts(p, names)
    assert A.feed_parts({}, {}) == ["Every story on the desk"]
    assert A.clean_name("  Energy   watch ") == "Energy watch" and A.clean_name("") is None and A.clean_name("x" * 61) is None
    assert A.clean_name("<b>") is None


def test_my_holdings_and_my_watchlists_are_read_in_when_the_feed_is_matched():
    f = A.feed_filters({"hold": "1"}, watchlist=["INFY"], holdings=["ASIANPAINT"])
    assert f.symbols == ("ASIANPAINT",)
    assert A.feed_filters({"wl": "1", "hold": "1"}, ["INFY"], ["ASIANPAINT"]).symbols == ("INFY", "ASIANPAINT")
    assert A.feed_filters({"hold": "1"}, [], []).symbols == ("-",)            # follows nothing: the feed matches no story
    assert A.feed_filters({}, ["INFY"], []).symbols == ()
    s = story(1, 30, ents=("ASIANPAINT",))
    assert A.feed_matches(s, f)                                               # 30 hours old: the window is read from the story itself
    assert not A.feed_matches(story(2, 1, ents=("TCS",)), f)


def test_feed_limits_follow_the_plan_placement_table_and_never_copy_a_price():
    assert ent.WORLD_FEEDS_BY_PLAN == {"free": 1, "mfetf": 3, "equity": 3, "combined": 5, "gold": 10, "platinum": 25}
    assert set(ent.WORLD_FEEDS_BY_PLAN) == set(ent.PLAN_KEYS)
    assert A.feed_limit("basic") == 1 and A.feed_limit("silver") == 5 and A.feed_limit("free", admin=True) == 25
    assert A.feeds_full_text(1) == "Your plan keeps 1 saved feed. Delete one to save another, or see the plans."
    assert "₹" not in A.feeds_full_text(5)


def test_plan_parts():
    assert A.plan_parts("free") == {"feeds": True, "shares": False, "funds": False, "instant": False}
    assert A.plan_parts("mfetf") == {"feeds": True, "shares": False, "funds": True, "instant": False}
    assert A.plan_parts("equity") == {"feeds": True, "shares": True, "funds": False, "instant": False}
    assert A.plan_parts("combined") == {"feeds": True, "shares": True, "funds": True, "instant": False}
    assert A.plan_parts("gold")["instant"] and A.plan_parts("platinum")["instant"] and A.plan_parts("free", admin=True)["instant"]


# ------------------------------------------------------------------------------------------------ the market gate's hook (#646)
def test_story_is_market_moving_takes_the_gates_decision_else_the_desks_measure():
    assert A.story_is_market_moving(story(1, 1, market={"kept": True}, level="low"))
    assert not A.story_is_market_moving(story(1, 1, tags=("crude-oil",), market={"kept": False, "reason": "no market line"}))
    assert A.story_is_market_moving(story(1, 1, tags=("crude-oil",)))                         # medium, and a Part 10 driver
    assert A.story_is_market_moving(story(1, 1, ents=("ASIANPAINT",), level="high"))          # high, and a listed company named
    assert not A.story_is_market_moving(story(1, 1, tags=("crude-oil",), level="low"))
    assert not A.story_is_market_moving(story(1, 1))                                          # medium, but nothing that reaches India
    gate = {"kept": True, "shares": [{"symbol": "INFY", "name": "Infosys"}]}
    assert A.named_symbols(story(1, 1, ents=("TCS",), market=gate)) == {"TCS", "INFY"}


# ------------------------------------------------------------------------------------------------ how a story reaches what a member follows
def test_direct_filing_and_rule_links_are_labelled_and_only_strong_ones_alert():
    routes = A.library_routes(library())
    asian = A.place_of("ASIANPAINT", "Asian Paints", ASIAN, [FACT])
    infy = A.place_of("INFY", "Infosys", INFY, [])
    d = A.symbol_link(story(1, 1, ents=("ASIANPAINT",)), asian, routes)
    assert d["how"] == "direct" and d["kindLabel"] == "Names the company" and d["line"] == "The story's reports name Asian Paints."
    f = A.symbol_link(story(2, 1, tags=("crude-oil",)), asian, routes)
    assert f["how"] == "filing" and f["kindLabel"] == "Linked through a filing"
    assert f["line"] == "Crude oil: linked through raw materials priced off crude oil, share of raw materials: 38% (Annual Report 2025-26, FY26, p. 112)"
    no_fact = A.place_of("ASIANPAINT", "Asian Paints", ASIAN, [])
    r = A.symbol_link(story(2, 1, tags=("crude-oil",)), no_fact, routes)
    assert r["how"] == "rule" and r["strength"] == "strong" and r["line"].startswith("Crude oil reaches Paints (basic industry) through the input cost channel")
    m = A.symbol_link(story(3, 1, tags=("rupee",)), infy, routes)
    assert m["how"] == "rule" and m["strength"] == "moderate"
    assert A.instant_ok(d) and A.instant_ok(f) and A.instant_ok(r) and not A.instant_ok(m)
    assert A.symbol_link(story(4, 1, tags=("rupee",)), asian, routes) is None


def test_reaches_by_plan_feeds_for_everyone_holdings_during_the_day_on_gold():
    routes = A.library_routes(library())
    feed = {"id": 5, "name": "Energy", "params": {"driver": "", "tagged": "crude-oil"}, "alert": True}
    s = story(1, 1, tags=("crude-oil",))
    free = member("free", feeds=[feed])
    assert [r["where"] for r in A.reaches(s, free, routes, library(), for_alert=True)] == ["feed"]
    eq = member("equity", feeds=[feed])
    assert [r["where"] for r in A.reaches(s, eq, routes, library(), for_alert=True)] == ["feed"]                 # digest only for shares
    assert [r["where"] for r in A.reaches(s, eq, routes, library(), for_alert=False)] == ["feed", "holding"]
    gold = member("gold", feeds=[{**feed, "alert": False}])
    assert [r["where"] for r in A.reaches(s, gold, routes, library(), for_alert=True)] == ["holding"]          # the feed's alerts are off
    gold.prefs["holdings"] = False
    assert A.reaches(s, gold, routes, library(), for_alert=True) == []
    rupee = story(2, 1, tags=("rupee",))                                      # a clear (moderate) rule link: in the digest, never an alert
    g2 = member("gold")
    assert A.reaches(rupee, g2, routes, library(), for_alert=True) == []
    assert [r["where"] for r in A.reaches(rupee, g2, routes, library(), for_alert=False)] == ["watchlist"]


def test_a_fund_is_reached_through_its_holdings():
    port = {"asOf": "2034-06-30", "holdings": [
        {"name": "Asian Paints", "stockSymbol": "ASIANPAINT", "pct": 4.0, "assetClass": "equity", "sector": "Consumer Durables", "industry": "Consumer Durables"},
        {"name": "Cash", "pct": 2.0, "assetClass": "cash"}]}
    fu = A.fund_of("120503", "Example Flexi Cap Fund", port, {"ASIANPAINT": "Paints"})
    link = A.fund_link(story(1, 1, tags=("crude-oil",)), fu, library())
    assert link["how"] == "rule" and link["share"] == 4.0
    assert link["line"] == "4.0% of the fund's weight is in 1 holding that Crude oil reaches through FinLit's channel rules."
    named = A.fund_link(story(2, 1, ents=("ASIANPAINT",)), fu, library())
    assert named["how"] == "direct" and named["line"] == "The story's reports name Asian Paints, 4.0% of the fund's weight."
    assert A.fund_link(story(3, 1, tags=("rupee",)), fu, library()) is None


# ------------------------------------------------------------------------------------------------ the words of an alert
def test_alert_words_and_the_wording_check():
    routes = A.library_routes(library())
    s = story(1, 1, tags=("crude-oil",), title="Brent crude climbs on supply worries", level="high")
    m = member("gold", feeds=[{"id": 5, "name": "Energy", "params": {"tagged": "crude-oil"}, "alert": True}])
    rs = A.reaches(s, m, routes, library(), for_alert=True)
    w = A.words_for(s, rs)
    assert w["status"] == "ok" and w["title"] == "Brent crude climbs on supply worries" and w["reason"] is None
    assert w["body"].startswith("A high-importance story about Crude oil touches 1 of your holdings, and matches your saved feed “Energy”.")
    assert "Asian Paints, crude oil: linked through raw materials priced off crude oil" in w["body"] and w["body"].endswith("Exposure, not a forecast.")
    assert flags.alert_problems(w["title"] + " " + w["body"]) == []
    # a headline that fails the alert check is not shown in the alert: FinLit's own words name the story instead
    bad = story(2, 1, tags=("crude-oil",), title="Analysts say buy oil marketers now")
    w2 = A.words_for(bad, A.reaches(bad, m, routes, library(), for_alert=True))
    assert w2["status"] == "ok" and w2["title"] == "A world story about Crude oil reaches what you follow" and w2["reason"].startswith("headline not shown")
    # FinLit's own words that would fail too (a member named a feed with a call to act): the alert is withheld with the phrases
    m3 = member("free", holdings=(), watchlist=(), feeds=[{"id": 6, "name": "Buy now list", "params": {"tagged": "crude-oil"}, "alert": True}])
    w3 = A.words_for(bad, A.reaches(bad, m3, routes, library(), for_alert=True))
    assert w3["status"] == "withheld" and w3["reason"].startswith("alert wording:")


# ------------------------------------------------------------------------------------------------ quiet hours, the cap, the clock
def test_quiet_hours_in_ist_and_the_digest_clock():
    at = lambda h, m=0: datetime(2034, 7, 9, h, m, tzinfo=A.IST).astimezone(timezone.utc)     # noqa: E731
    assert A.in_quiet(at(23), 22, 7) and A.in_quiet(at(3), 22, 7) and not A.in_quiet(at(7), 22, 7) and not A.in_quiet(at(12), 22, 7)
    assert A.in_quiet(at(13), 13, 15) and not A.in_quiet(at(15), 13, 15) and not A.in_quiet(at(3), 5, 5)
    assert A.day_start(at(1)) == datetime(2034, 7, 8, 18, 30, tzinfo=timezone.utc)
    assert not A.digest_due(at(20, 59), True) and A.digest_due(at(21, 0), True) and not A.digest_due(at(21, 10), False) and A.digest_due(at(21, 45), False)
    due = A.periods_due(at(21, 10))                                           # 9 July 2034 is a Sunday: the day's and the week's
    assert [p for p, _s, _e in due] == ["daily", "weekly"] and due[0][2] == at(21) and due[1][1] == at(21) - timedelta(days=7)
    assert [p for p, _s, _e in A.periods_due(at(21, 10) + timedelta(days=1))] == ["daily"]
    assert A.period_text(at(21) - timedelta(days=1), at(21)) == "8 Jul, 21:00 to 9 Jul 2034, 21:00 IST"
    assert A.clean_prefs({"dailyCap": 7, "quietStart": 24, "quietEnd": 6, "digestDaily": "yes", "emailAlerts": True}, A.PREFS_DEFAULT) == {
        **A.PREFS_DEFAULT, "quietEnd": 6, "emailAlerts": True}


# ------------------------------------------------------------------------------------------------ the digest
def test_the_digest_groups_by_holding_and_by_driver_newest_first():
    routes = A.library_routes(library())
    m = member("gold", feeds=[{"id": 5, "name": "Energy", "params": {"tagged": "crude-oil"}, "alert": True}])
    ss = [story(1, 10, tags=("crude-oil",)), story(2, 3, ents=("ASIANPAINT",), level="high"), story(3, 5, tags=("rupee",)),
          story(4, 2, tags=("crude-oil",), market={"kept": False}), story(5, 30, tags=("crude-oil",))]
    d = A.assemble_digest(m, ss, "daily", NOW - timedelta(days=1), NOW, library(), routes, NOW)
    assert d["stories"] == 3 and d["empty"] is None and d["locked"] == {}                         # 4: not kept by the gate; 5: before the period
    asian = d["holdings"][0]
    assert asian["name"] == "Asian Paints" and asian["href"] == "/stocks/ASIANPAINT" and [x["id"] for x in asian["stories"]] == [2, 1]
    assert [x["how"] for x in asian["stories"]] == ["direct", "filing"]
    assert [g["name"] for g in d["watchlist"]] == ["Infosys"] and d["watchlist"][0]["stories"][0]["kindLabel"] == "Linked through a channel rule"
    assert [x["id"] for x in d["feeds"][0]["stories"]] == [1] and d["feeds"][0]["href"] == "/world?tagged=crude-oil&feed=5"
    assert [g["code"] for g in d["drivers"]] == ["crude-oil", "rupee"]                             # the library's own order
    assert d["drivers"][1]["channel"] == "How this reaches India: through the export earnings channel."
    assert d["drivers"][0]["reaches"] == ["Asian Paints"]
    free = A.assemble_digest(member("free"), ss, "daily", NOW - timedelta(days=1), NOW, library(), routes, NOW)
    assert free["stories"] == 0 and free["empty"] == A.NOTHING_FOLLOWED and set(free["locked"]) == {"shares", "funds"}
    subject, body = A.digest_text(d, "https://finlitventures.com")
    assert subject == "Daily exposure digest: 3 world stories reached what you follow"
    assert "BY HOLDING" in body and "https://finlitventures.com/world/story/2" in body and body.rstrip().endswith(A.DISCLAIMER)
    for line in A.digest_lines(d) + A.digest_lines(free) + [subject]:
        assert flags.alert_problems(line) == [], line


def test_every_line_finlit_writes_here_passes_the_alert_profile():
    texts = [A.TITLE, A.LABEL, A.DIGEST_LINE, A.EMPTY_DIGEST, A.NOTHING_FOLLOWED, *A.METHOD, A.DISCLAIMER, A.ALERT_FOOT, A.LOCK_SHARES, A.LOCK_FUNDS,
             A.LOCK_INSTANT, A.feeds_full_text(3), A.WHY_ALERTS, A.WHY_DIGEST, *A.PERIOD_LABEL.values(), *A.WHERE_LABEL.values(), A.FUND_LABEL,
             AA.ALERTS_CLOSED, AA.ALERTS_LINE, *AA.STATUS_LABEL.values(), A.HELD_OFF, A.HELD_DESK]
    for t in texts:
        assert W.check(t, "alert") == [] and W.check(t, "desk") == [], t
    subject, body = A.alerts_mail_text([{"title": "A story", "body": "A body.", "link": "/world/story/1"}], "https://finlitventures.com")
    assert W.check(subject + " " + body, "alert") == []


# ------------------------------------------------------------------------------------------------ the job, against the database
JT = datetime(2034, 7, 9, 15, 40, tzinfo=timezone.utc)      # Sunday 9 July 2034, 21:10 IST: after the evening wrap, outside default quiet hours


async def _desk(app, on):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ('world_desk', $1) ON CONFLICT (name) DO UPDATE SET enabled = $1", on)
    wapi._flag["at"] = 0.0


async def _switch(app, name, on):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ($1, $2) ON CONFLICT (name) DO UPDATE SET enabled = $2", name, on)
    flags.reset()


async def _admin(app, email):  # noqa: F811
    from finlit.auth import crypto
    import time
    c = await make_admin(app, email)
    secret = (await c.post("/api/me/mfa/setup")).json()["secret"]
    assert (await c.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    return c


async def _clean(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM world_member_alerts WHERE story_id IN (SELECT id FROM news_stories WHERE first_seen BETWEEN '2034-07-01' AND '2034-07-31')")
        await conn.execute("DELETE FROM news_items WHERE published_at BETWEEN '2034-07-01' AND '2034-07-31'")
        await conn.execute("DELETE FROM news_stories WHERE first_seen BETWEEN '2034-07-01' AND '2034-07-31'")
        await conn.execute("DELETE FROM company_exposure WHERE extracted_by = 'test-648'")
        await conn.execute("DELETE FROM world_digests WHERE period_start BETWEEN '2034-06-01' AND '2034-07-31'")
        await conn.execute("DELETE FROM world_alert_runs")
        await conn.execute("DELETE FROM notifications WHERE kind = 'world'")
        await conn.execute("DELETE FROM world_briefs WHERE day BETWEEN '2034-07-01' AND '2034-07-31'")
        await conn.execute("DELETE FROM world_saved_feeds")
        await conn.execute("DELETE FROM world_alert_prefs")
        await conn.execute("DELETE FROM world_member_alerts")


@pytest.fixture
async def clean(app):  # noqa: F811
    """Each database test starts and ends with none of its stories, rows or switches left for the next test file."""
    await _clean(app.state.store)
    yield
    await _desk(app, False)
    await _switch(app, "world_alerts", False)
    await _clean(app.state.store)


async def _seed(store):  # noqa: F811
    """RELIANCE (its NSE place is in the test database): a story naming it an hour before the clock, a crude-oil story 3 hours before, one
    accepted figure from its report."""
    await register.sync(store.pool)
    await C.sync_seed(store.pool)
    await CA.forget(store)
    out = {}
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO entities (id, name, kind, source) VALUES ('co:RELIANCE', 'Reliance Industries', 'company', 'test') ON CONFLICT (id) DO NOTHING")
        for key, hours, title, ents, driver in (("named", 1, "Reliance Industries signs a new crude supply deal", ["co:RELIANCE"], None),
                                                 ("crude", 3, "Brent crude climbs on supply worries", [], "crude-oil")):
            at = JT - timedelta(hours=hours)
            url = f"https://example.org/t648-{key}"
            iid = await conn.fetchval(
                "INSERT INTO news_items (source_id, dedup_hash, dedup_key, url, title, title_simhash, published_at, fetched_at, language, kind, tip_flag, "
                "outlet, country) VALUES ('et-markets', $1, $2, $2, $3, $4, $5, $5, 'en', 'media', false, 'The Economic Times', 'IN') RETURNING id",
                wire.digest(url), url, title, wire.simhash(title), at)
            sid = await conn.fetchval("INSERT INTO news_stories (title, first_seen, last_seen, lead_item, outlets, status, entities) "
                                      "VALUES ($1, $2, $2, $3, 8, 'open', $4::text[]) RETURNING id", title, at, iid, ents)
            await conn.execute("UPDATE news_items SET story_id = $1 WHERE id = $2", sid, iid)
            if driver:
                await conn.execute("INSERT INTO story_drivers (story_id, driver, method, methods, terms, score, items, rule_version, story_version) "
                                   "VALUES ($1, $2, 'keyword', '{keyword}', '{brent crude}', 0.9, 1, 'test', 1)", sid, driver)
            out[key] = sid
        await conn.execute(
            "INSERT INTO company_exposure (symbol, level, fy, type, metric, value, unit, basis, source_doc_url, source_title, page, cited_text, quote_check, extracted_by, "
            "status, verified_by, verified_at) VALUES ('RELIANCE', 'company', 2026, 'input_import_share', 'imported_materials', 72, 'pct', 'disclosed', "
            "'https://example.org/ril-ar.pdf', 'Integrated Annual Report 2025-26', 205, 'Imported raw materials were 72%', 'found', 'test-648', 'verified', "
            "'test-648', now())")
    return out


async def _hold(app, email, symbol="RELIANCE"):
    async with app.state.store.pool.acquire() as conn:
        uid = await conn.fetchval("SELECT id FROM users WHERE lower(email) = $1", email)
        await conn.execute("INSERT INTO user_state (user_id, portfolio) VALUES ($1, $2::jsonb) ON CONFLICT (user_id) DO UPDATE SET portfolio = EXCLUDED.portfolio",
                           uid, '{"holdings": [{"symbol": "%s", "owned": true, "qty": 10, "price": 1000, "date": "2034-01-02"}]}' % symbol)
    return uid


@pytest.mark.asyncio
async def test_the_job_is_held_while_either_switch_is_off_and_still_records_its_run(app, clean):  # noqa: F811
    store = app.state.store
    await _clean(store)
    await _seed(store)
    await signed_in(app, "p19-held@example.com", plan="gold")
    await _hold(app, "p19-held@example.com")
    await _desk(app, False)
    await _switch(app, "world_alerts", True)
    r = await J.run(store, settings=app.state.settings, now=JT)
    assert r["status"] == "held" and r["reason"] == "held: world_desk off"
    await _desk(app, True)
    await _switch(app, "world_alerts", False)
    r = await J.run(store, settings=app.state.settings, now=JT)
    assert r["status"] == "held" and r["reason"] == "held: world_alerts off" and r["sent"] == 0
    async with store.pool.acquire() as conn:
        runs = await conn.fetch("SELECT status, reason, finished_at FROM world_alert_runs ORDER BY id")
        assert [(x["status"], x["reason"]) for x in runs] == [("held", "held: world_desk off"), ("held", "held: world_alerts off")]
        assert all(x["finished_at"] for x in runs)
        assert await conn.fetchval("SELECT count(*) FROM world_member_alerts") == 0
        assert await conn.fetchval("SELECT count(*) FROM notifications WHERE kind = 'world'") == 0
    from finlit.jobs import registry, status
    job = next(j for j in registry.build_jobs({}) if j.name == "world-alerts")              # on the schedule, every 10 minutes, and on /api/jobs/status
    assert job.args == ("refresh-world-alerts", "--max-minutes", "3") and job.interval_min == 10 and "world-alerts" in registry.LIMIT_POLICY
    body = await status.build(store, store.redis, now=JT, env={})
    assert any(r["name"] == "world-alerts" for r in body["jobs"])
    assert body["worldAlerts"]["status"] == "held" and body["worldAlerts"]["reason"] == "held: world_alerts off" and "counts" not in body["worldAlerts"]


@pytest.mark.asyncio
async def test_alerts_once_a_story_a_member_quiet_hours_cap_and_the_digest(app, clean):  # noqa: F811
    store = app.state.store
    await _clean(store)
    ids = await _seed(store)
    await _desk(app, True)
    await _switch(app, "world_alerts", True)
    await signed_in(app, "p19-gold@example.com", plan="gold")
    gid = await _hold(app, "p19-gold@example.com")
    await signed_in(app, "p19-free@example.com")
    await _hold(app, "p19-free@example.com")
    async with store.pool.acquire() as conn:
        fid = await conn.fetchval("SELECT id FROM users WHERE email = 'p19-free@example.com'")
        await conn.execute("INSERT INTO world_saved_feeds (user_id, name, params) VALUES ($1, 'Energy', '{\"tagged\": \"crude-oil\"}')", fid)
        await conn.execute("INSERT INTO world_alert_prefs (user_id, digest_daily, digest_weekly, digest_email, email_alerts) VALUES ($1, true, true, true, true)", gid)
        await conn.execute("INSERT INTO world_briefs (day, edition, day_kind, built_at, template_version) VALUES ('2034-07-09', 'evening', 'weekend', $1, 'test')",
                           JT - timedelta(minutes=30))                     # the evening wrap is stored: the digest need not wait for 21:45
    sent = []

    async def send(to, msg):
        sent.append((to, msg["Subject"], msg.get_body(("plain",)).get_content()))
        return "id"

    r = await J.run(store, settings=app.state.settings, now=JT, send=send)
    assert r["status"] == "ok" and r["new"] == 2
    async with store.pool.acquire() as conn:
        rows = {(str(x["user_id"]), x["story_id"]): dict(x) for x in await conn.fetch("SELECT * FROM world_member_alerts")}
        g_named, g_crude = rows[(str(gid), ids["named"])], rows[(str(gid), ids["crude"])]
        assert g_named["status"] == "sent" and g_crude["status"] == "sent" and g_named["link"] == f"/world/story/{ids['named']}"
        assert "touches 1 of your holdings" in g_named["body"] and "Reliance Industries Ltd: named in the story's reports." in g_named["body"]
        assert "linked through imported raw materials" in g_crude["body"]
        assert (str(fid), ids["named"]) not in rows                                    # Free: holdings only in a digest (none on Free), the feed is crude-oil
        assert rows[(str(fid), ids["crude"])]["status"] == "sent" and "matches your saved feed “Energy”" in rows[(str(fid), ids["crude"])]["body"]
        n = await conn.fetch("SELECT title, link FROM notifications WHERE kind = 'world' AND user_id = $1 ORDER BY id", gid)
        assert len([x for x in n if x["link"].startswith("/world/story/")]) == 2
        d = await conn.fetch("SELECT period, stories, notified, email_status, body FROM world_digests WHERE user_id = $1 ORDER BY period", gid)
        assert [(x["period"], x["stories"], x["notified"], x["email_status"]) for x in d] == [("daily", 2, True, "sent"), ("weekly", 2, True, "sent")]
    alert_mail = [s for s in sent if s[1].startswith("Global Desk:")]
    assert len(alert_mail) == 1 and alert_mail[0][0] == "p19-gold@example.com" and "/world/alerts" in alert_mail[0][2]
    assert any(s[1].startswith("Daily exposure digest: 2 world stories") for s in sent) and "Unsubscribe:" in sent[-1][2]
    # a second run: nothing twice
    r2 = await J.run(store, settings=app.state.settings, now=JT + timedelta(minutes=10), send=send)
    assert r2["sent"] == 0 and r2["digests"] == 0
    # quiet hours: a new story at 23:00 IST waits, and is sent when they end; the daily number holds the rest
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE world_alert_prefs SET daily_cap = 1, email_alerts = false WHERE user_id = $1", gid)
        await conn.execute("DELETE FROM world_member_alerts WHERE user_id = $1", gid)
    late = datetime(2034, 7, 9, 17, 35, tzinfo=timezone.utc)                     # 23:05 IST
    r3 = await J.run(store, settings=app.state.settings, now=late, send=send)
    assert r3["queued"] == 2
    morning = datetime(2034, 7, 10, 2, 0, tzinfo=timezone.utc)                    # 07:30 IST the next day: within 12 hours
    r4 = await J.run(store, settings=app.state.settings, now=morning, send=send)
    assert r4["released"] == 1 and r4["capped"] == 1
    async with store.pool.acquire() as conn:
        st = sorted(x["status"] for x in await conn.fetch("SELECT status FROM world_member_alerts WHERE user_id = $1", gid))
        assert st == ["capped", "sent"]
        assert await conn.fetchval("SELECT count(*) FROM world_alert_runs WHERE status = 'ok'") == 4


# ------------------------------------------------------------------------------------------------ the routes
@pytest.mark.asyncio
async def test_routes_gates_feed_limit_and_own_rows(app, anon, monkeypatch, clean):  # noqa: F811
    store = app.state.store
    await _clean(store)
    await _seed(store)
    monkeypatch.setattr(AA, "clock", lambda: JT)
    await _desk(app, False)
    await _switch(app, "world_alerts", False)
    free = await signed_in(app, "p19-rfree@example.com")
    gold = await signed_in(app, "p19-rgold@example.com", plan="gold")
    assert (await anon.get("/api/world/feeds")).status_code == 401
    r = await free.get("/api/world/feeds")
    assert r.status_code == 403 and r.json()["detail"]["status"] == "desk_closed"
    admin = await _admin(app, "p19-admin@example.com")
    r = await admin.get("/api/world/alerts")
    assert r.status_code == 200 and r.json()["parts"]["instant"] and r.headers["cache-control"] == "private, no-store"
    await _desk(app, True)
    r = await free.get("/api/world/alerts")
    assert r.status_code == 403 and r.json()["detail"]["status"] == "alerts_closed"
    # saved feeds are part of the desk: every plan, the plan's number
    r = await free.post("/api/world/feeds", json={"name": "Energy", "params": {"tagged": "crude-oil", "hold": "1", "bad": "x"}})
    assert r.status_code == 201 and r.json()["feed"]["params"] == {"tagged": "crude-oil", "hold": "1"}
    feed = r.json()["feed"]
    assert feed["href"] == f"/world?tagged=crude-oil&hold=1&feed={feed['id']}" and "My holdings" in feed["parts"]
    r = await free.post("/api/world/feeds", json={"name": "Rupee", "params": {"tagged": "rupee"}})
    assert r.status_code == 403 and r.json()["detail"]["status"] == "feeds_full" and r.json()["detail"]["limit"] == 1
    assert (await gold.post("/api/world/feeds", json={"name": "energy", "params": {}})).status_code == 201
    assert (await gold.post("/api/world/feeds", json={"name": "ENERGY", "params": {}})).status_code == 409
    lst = (await free.get("/api/world/feeds")).json()
    assert lst["limit"] == 1 and lst["full"] and lst["alerts"] is False and [f["name"] for f in lst["feeds"]] == ["Energy"]
    assert (await gold.patch(f"/api/world/feeds/{feed['id']}", json={"name": "Mine now"})).status_code == 404        # another member's feed
    r = await free.patch(f"/api/world/feeds/{feed['id']}", json={"name": "Energy watch", "alert": False})
    assert r.status_code == 200 and r.json()["feed"]["name"] == "Energy watch" and r.json()["feed"]["alert"] is False
    assert (await gold.delete(f"/api/world/feeds/{feed['id']}")).status_code == 404
    assert (await free.delete(f"/api/world/feeds/{feed['id']}")).status_code == 200
    # alerts open: preferences, the alert list, digests and the preview
    await _switch(app, "world_alerts", True)
    r = await gold.put("/api/world/alerts/prefs", json={"dailyCap": 3, "quietStart": 23, "digestDaily": True, "junk": 1})
    assert r.status_code == 200 and r.json()["prefs"]["dailyCap"] == 3 and r.json()["prefs"]["quietStart"] == 23 and r.json()["prefs"]["digestDaily"]
    assert (await gold.get("/api/world/alerts/prefs")).json()["prefs"]["dailyCap"] == 3
    f = (await free.get("/api/world/alerts/prefs")).json()
    assert f["prefs"] == A.PREFS_DEFAULT and A.LOCK_INSTANT in f["locks"]
    await _hold(app, "p19-rgold@example.com")
    p = await gold.get("/api/world/digest/preview")
    assert p.status_code == 200
    body = p.json()["digest"]
    assert body["preview"] and body["stories"] == 2 and body["holdings"][0]["symbol"] == "RELIANCE"
    assert (await gold.get("/api/world/digests")).json()["digests"] == []
    assert (await gold.get("/api/world/digests/999999")).status_code == 404
