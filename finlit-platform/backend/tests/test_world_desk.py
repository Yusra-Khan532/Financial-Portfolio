"""Global Desk Part 6 (docs/WORLD.md, task #591; D69-D72): the desk's feed, its filters, the counts, the reading pane's story and the gate.

What must hold: importance v2 (task #646, D111) is India reach + market move + coverage + recency + an official weight only for a market event,
with the recorded weights, worked out on the server; the World tab ranks by level, then a global story before a domestic one of the same level
(D112); a routine notice (a minister's greeting) is in the base with the market gate's reason but never in the feed, its counts or its facets
(D109); every filter narrows the list as its chip says; the counts agree with the
list; one story carries its reports, timeline, importance and an official item's details; the desk's routes answer 403 desk_closed to members
and visitors until the switch is on, administrators always, with a public one-minute cache once open (a member's own watchlist stays private);
the desk's pages are kept out of search until it opens; every line FinLit writes here describes and never advises. Every item here is dated in
March 2032, far from every other test's rows, and the clock is passed in, never read."""
from datetime import datetime, timedelta, timezone

import pytest

from finlit import seo, wording
from finlit.world import cluster, desk, media, register, stories_view, wire
from finlit.world import api as wapi
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

T = datetime(2032, 3, 10, 6, 0, tzinfo=timezone.utc)              # 11:30 IST
ENTS = [("cb:t591-rbi", "central_bank", "Reserve Bank (t591)", "IN", ["rbi-policy"], {}),
        ("cb:t591-fed", "central_bank", "Federal Reserve (t591)", "US", ["us-fed"], {}),
        ("cb:t591-boj", "central_bank", "Bank of Japan (t591)", "JP", [], {}),
        ("co:T591AETHER", "company", "Aether Industries (t591)", "IN", [], {"nse": "T591AETHER", "industry": "IN010101"}),
        ("cty:IN", "country", "India", "IN", [], {}), ("cty:CN", "country", "China", "CN", [], {})]
RBI, FED, BOJ, AETHER, IN, CN = (e[0] for e in ENTS)

# story key -> [(hours before T, source, outlet, outlet domain, headline, kind, names, language, tip)]
STORIES = {
    "rbi": [(1.5, "rbi-press", None, None, "RBI keeps repo rate unchanged at 5.25 per cent", "official", (RBI,), "en", False),
            (1.3, "mint-markets", "Mint", "livemint.com", "RBI keeps repo rate unchanged at 5.25 per cent, stance neutral", "media", (RBI, IN), "en", False),
            (1.2, "et-markets", "The Economic Times", "economictimes.indiatimes.com", "Repo rate unchanged at 5.25 per cent as RBI keeps stance", "media", (RBI, IN), "en", False),
            (1.0, "businessline-markets", "BusinessLine", "thehindubusinessline.com", "RBI keeps repo rate at 5.25 per cent", "media", (RBI,), "en", False)],
    "fed": [(0.9, "bbc-world", "BBC News", "bbc.co.uk", "Fed cuts interest rates by a quarter point", "media", (FED,), "en", False),
            (0.8, "google-news-rss", "Reuters", "reuters.com", "Federal Reserve cuts rates by a quarter point", "media", (FED,), "en", False),
            (0.7, "google-news-rss", "CNBC", "cnbc.com", "Fed cuts rates a quarter point, signals pause", "media", (FED,), "en", False),
            (0.6, "google-news-rss", "Bloomberg", "bloomberg.com", "Fed lowers rates by a quarter point", "media", (FED,), "en", False),
            (0.5, "google-news-rss", "AP News", "apnews.com", "Federal Reserve trims rates by quarter point", "media", (FED,), "en", False)],
    "aether": [(2.0, "et-markets", "The Economic Times", "economictimes.indiatimes.com", "Aether Industries Q3 net profit rises 12% on specialty chemicals demand", "media", (AETHER,), "en", False),
               (1.9, "mint-markets", "Mint", "livemint.com", "Buy Aether Industries; target of Rs 1100: a broker", "media", (AETHER,), "en", True)],
    "china": [(30.0, "gdelt-gkg-translingual", "Dainik Bhaskar", "bhaskar.com", "China's steel exports climb 12% in November", "media", (CN,), "hi", False)],
    "boj": [(50.0, "bbc-world", "BBC News", "bbc.co.uk", "Bank of Japan holds rates steady at its March meeting", "media", (BOJ,), "en", False)],
    # task #646: a routine notice from an official wire, India named; the market gate leaves it out of the feed
    "greet": [(0.4, "pib-rss", None, None, "Union Minister greets citizens of India on Constitution Day", "official", (IN,), "en", False)],
}
BANDS = stories_view.BANDS


async def _clean(store):
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM news_items WHERE published_at BETWEEN '2032-03-01' AND '2032-03-31'")
        await conn.execute("DELETE FROM news_stories WHERE first_seen BETWEEN '2032-03-01' AND '2032-03-31'")


async def _seed(store):
    """The five stories, each placed by hand and recomputed by the clusterer's own SQL (cluster.recompute), so nothing depends on the matcher."""
    await register.sync(store.pool)
    ids = {}
    async with store.pool.acquire() as conn:
        for eid, kind, name, country, drivers, codes in ENTS:
            await conn.execute("INSERT INTO entities (id, kind, name, source, country, drivers, codes) VALUES ($1, $2, $3, 'test', $4, $5, $6::jsonb) "
                               "ON CONFLICT (id) DO UPDATE SET kind = $2, name = $3, country = $4, drivers = $5, codes = $6::jsonb",
                               eid, kind, name, country, drivers, __import__("finlit.jsonx", fromlist=["jsonx"]).dumps(codes).decode())
        for key, rows in STORIES.items():
            sid = None
            for k, (h, src, outlet, dom, title, kind, names, lang, tip) in enumerate(rows):
                at = T - timedelta(hours=h)
                url = f"https://{dom or 'example.org'}/t591-{key}-{k}"
                region = "IN" if src in ("rbi-press", "pib-rss", "et-markets", "mint-markets", "businessline-markets") else ("GB" if src == "bbc-world" else None)
                iid = await conn.fetchval(
                    "INSERT INTO news_items (source_id, dedup_hash, dedup_key, url, title, title_simhash, published_at, fetched_at, language, kind, tip_flag, "
                    "tip_reason, outlet, outlet_domain, translated, title_norm, linked_at, country, region, clustered_at, extra) VALUES ($1, $2, $3, $3, $4, $5, $6, $6, $7, "
                    "$8, $9, $10, $11, $12, $13, $14, $6, $15, $15, $6, $16::jsonb) RETURNING id",
                    src, wire.digest(url), url, title, wire.simhash(title), at, lang, kind, tip, "buy" if tip else None, outlet, dom, lang != "en",
                    media.norm_title(title), region, '{"agency": "Monetary Policy Department"}' if kind == "official" else "{}")
                await conn.executemany("INSERT INTO news_item_entities (item_id, entity_id, method, confidence) VALUES ($1, $2, 'exact', 1)", [(iid, e) for e in names])
                if sid is None:
                    sid = await conn.fetchval("INSERT INTO news_stories (title, first_seen, last_seen, coverage, outlets, status, updated_at, lead_item, official) "
                                              "VALUES ($1, $2, $2, 1, 1, 'open', $3, $4, false) RETURNING id", title, at, T, iid)
                await conn.execute("UPDATE news_items SET story_id = $2 WHERE id = $1", iid, sid)
            await cluster.recompute(conn, sid, T)
            ids[key] = sid
    return ids


def _story(base, sid):
    return next(s for s in base["stories"] if s["id"] == sid)


# ------------------------------------------------------------------------------------------------ importance v2 (task #646, D111)
def test_importance_is_reach_move_coverage_recency_and_an_official_market_event_with_the_recorded_weights():
    full = desk.importance(1000.0, 1.0, 12, True, T, T)
    assert full["score"] == 100.0 and full["level"] == "high"
    assert full["parts"] == {"reach": 35.0, "move": 20.0, "coverage": 25.0, "recency": 10.0, "official": 10.0}
    one = desk.importance(1.0, 0.5, 1, False, T - timedelta(hours=6), T)
    assert one["parts"] == {"reach": 10.7, "move": 10.0, "coverage": 6.8, "recency": 5.0, "official": 0.0} and one["level"] == "medium"
    assert desk.importance(3.0, 0, 1, False, T, T)["parts"]["reach"] == 23.2 and desk.importance(6.0, 0, 1, False, T, T)["parts"]["reach"] == 31.1
    assert desk.importance(0, 0, 3, False, T, T)["parts"]["coverage"] == 13.5 and desk.importance(0, 0, 6, False, T, T)["parts"]["coverage"] == 19.0
    assert desk.importance(0, 0, 40, False, T, T)["parts"]["coverage"] == 25.0                       # capped at 12 outlets
    assert desk.importance(0, 2.0, 1, False, T, T)["parts"]["move"] == 20.0                          # the move share is capped at 1
    assert desk.importance(0, 0, 1, False, T - timedelta(hours=12), T)["parts"]["recency"] == 2.5
    assert desk.importance(0, 0, 1, False, T + timedelta(hours=2), T)["parts"]["recency"] == 10.0     # a future time counts as now
    assert desk.importance(0, 0, 0, False, T, T)["level"] == "low"
    assert (desk.HIGH, desk.MEDIUM) == (59.0, 30.0)
    # task #646: one outlet reaches High only with a market move or a direct link (desk.strong_single)
    assert desk.importance(6.0, 1.0, 1, True, T, T, single_ok=False)["level"] == "medium"
    assert desk.importance(6.0, 1.0, 1, True, T, T, single_ok=True)["level"] == "high"
    assert desk.importance(6.0, 1.0, 2, True, T, T, single_ok=False)["level"] == "high"
    assert desk.strong_single({"sized": True}) and desk.strong_single({"event": {"code": "market-move"}})
    assert desk.strong_single({"sectors": [{"weight": 1.0}]}) and desk.strong_single({"shares": [{"symbol": "TCS"}]})
    assert not desk.strong_single({"event": {"code": "tariff"}, "sectors": [{"weight": 0.75}]}) and not desk.strong_single(None)
    assert desk.W_REACH + desk.W_MOVE + desk.W_COVERAGE + desk.W_RECENCY + desk.W_OFFICIAL == 100.0
    # reach reads the gate's sectors by their link, and each named share as half a sector (at most three)
    m = {"sectors": [{"weight": 1.0}, {"weight": 0.75}], "shares": [{"symbol": f"S{i}"} for i in range(5)]}
    assert desk.reach_sum(m) == 1.75 + 1.5 and desk.reach_sum(None) == 0.0
    # an official release scores its official part only when it reports a market event; being official alone counts for nothing
    s = {"outlets": 1, "lastSeen": T.isoformat(), "market": {"kept": True, "sectors": [{"weight": 1.0}], "shares": [], "move": 0.6, "officialEvent": False}}
    assert desk.score(s, T)["parts"]["official"] == 0.0
    s["market"]["officialEvent"] = True
    assert desk.score(s, T)["parts"]["official"] == 10.0


def test_the_world_tab_ranks_by_level_then_global_before_domestic():
    def st(i, score, level, scope):
        return {"id": i, "lastSeen": T.isoformat(), "scope": scope, "importance": {"score": score, "level": level}}
    xs = [st(1, 80.0, "high", "domestic"), st(2, 60.0, "high", "global"), st(3, 54.0, "medium", "domestic"), st(4, 31.0, "medium", "global"),
          st(5, 20.0, "low", "global")]
    assert [x["id"] for x in sorted(xs, key=lambda x: desk.rank_key(x, True))] == [2, 1, 4, 3, 5]
    assert [x["id"] for x in sorted(xs, key=lambda x: desk.rank_key(x, False))] == [1, 2, 3, 4, 5]   # other tabs: level, then score
    assert desk.scope_of(["IN"]) == "domestic" and desk.scope_of(["IN", "US"]) == "global" and desk.scope_of([]) == "global"
    assert desk.kept({"market": {"kept": False}}) is False and desk.kept({}) is True


def test_regions_drivers_sectors_markets_and_corporate_words():
    assert desk.tabs_of(["IN", "DE"]) == ["world", "europe", "india"]
    assert desk.tabs_of(["SA"]) == ["world", "middle-east", "em"] and desk.tabs_of(["HK"]) == ["world", "china"]
    assert desk.tabs_of([]) == ["world"]
    assert desk.countries_of([{"country": "UK"}, {"country": None}], "IN", "IN") == ["GB"]            # names first
    assert desk.countries_of([], "IN", "IN") == ["IN"] and desk.countries_of([], None, "EU") == ["EU"]   # else the leading outlet's home
    ctx = desk.Context(drivers={"rbi-policy": {"name": "RBI repo decision", "sort": 1}, "crude-oil": {"name": "Crude oil", "sort": 5},
                                "earnings-season": {"name": "Earnings season", "sort": 9}, "us-fed": {"name": "US Fed decision", "sort": 4}},
                       entity_drivers={"cb:fed": {"us-fed"}})
    rbi = [{"id": RBI, "kind": "central_bank", "country": "IN", "drivers": ["rbi-policy"]}]
    assert desk.drivers_of(rbi, ["Brent crude jumps as RBI holds"], ["IN"], ctx) == ["rbi-policy", "crude-oil"]   # a name first, then a phrase
    assert desk.drivers_of([], ["Net profit rises 12%"], ["US"], ctx) == []                       # a strict rule needs its place (India)
    assert desk.drivers_of([], ["Net profit rises 12%"], ["IN"], ctx) == ["earnings-season"]
    assert desk.drivers_of([{"id": "cb:fed", "kind": "central_bank"}], [""], [], ctx) == ["us-fed"]         # through the driver's own names
    assert desk.drivers_of([{"id": "cmd:gold", "kind": "commodity", "drivers": ["crude-oil"]}], [""], [], ctx) == []   # a commodity name does not carry one
    assert desk.sectors_of([{"kind": "company", "industry": "IN010101"}, {"kind": "sector", "nse": "IN0801", "level": "sector"},
                            {"kind": "sector", "nse": "IN050101", "level": "industry", "parent": "IN0501"}]) == ["IN0101", "IN0801", "IN0501"]
    assert desk.markets_of([{"kind": "company"}, {"kind": "currency"}], ["crude-oil", "us-fed"]) == ["shares", "currencies", "commodities", "rates"]
    assert desk.corporate_of(["Tata Steel bags Rs 500 crore order", "Infosys appoints new CFO"], True) == ["orders", "people"]
    assert desk.corporate_of(["Infosys Q3 results"], False) == []                                     # only a story that names a company
    assert desk.corporate_of(["Reorders of the day"], True) == []                                     # whole words only


def test_the_filters_are_checked_and_anything_unknown_is_dropped():
    f = desk.parse(tab="nope", region="xx", hours=500, min_outlets=0, market="shares,bad", corporate="deals", country="in,top20,zz9",
                   outlet="Mint", driver="crude-oil,Bad Code!", sector="in0101,IN99X", importance="extreme", official="1", lang="en,hindi",
                   symbols="tcs,INFY,bad sym", q="  repo   rate  ", bands=tuple(BANDS))
    assert (f.tab, f.region, f.hours, f.min_outlets) == ("world", "", 72, 1)
    assert f.market == ("shares",) and f.corporate == ("deals",) and f.country == ("IN", "TOP20") and f.outlet == ("Mint",)
    assert f.driver == ("crude-oil",) and f.sector == ("IN0101",) and f.importance == "" and f.official is True and f.lang == ("en",)
    assert f.symbols == ("TCS", "INFY") and f.q == "repo rate" and f.personal
    assert not desk.parse(symbols="TCS").personal                                                  # one instrument is not a member's list
    assert len(desk.parse(symbols=",".join(f"S{i}" for i in range(100))).symbols) == 60


def test_the_timeline_lists_the_first_report_official_releases_and_each_new_outlet():
    def rep(i, mins, outlet, kind="media", label="News report"):
        return {"id": i, "publishedAt": (T + timedelta(minutes=mins)).isoformat(), "outlet": outlet, "kind": kind, "kindLabel": label}
    tl = desk.timeline([rep(3, 20, "Mint"), rep(1, 0, "BSE", "official", "Official release"), rep(2, 10, "The Economic Times"),
                        rep(4, 30, "Mint"), rep(5, 24 * 60, "BBC News")])
    texts = [s["text"] for s in tl["steps"]]
    assert texts == ["First reported by BSE (official release)", "The Economic Times reports it (2 outlets)", "Mint reports it (3 outlets)",
                     "BBC News reports it (4 outlets)"]
    assert tl["steps"][0]["when"] == "11:30 IST" and tl["steps"][-1]["when"] == "11 Mar, 11:30 IST" and tl["more"] == 0
    many = desk.timeline([rep(i, i, f"Outlet {i}") for i in range(15)], limit=12)
    assert len(many["steps"]) == 12 and many["more"] == 3 and many["moreText"] == "3 more steps after these"
    assert desk.official_detail({"form": "8-K", "items": ["2.02", "8.01"]}) == ["Form: 8-K", "Items: Results of operations; Other events"]


# ------------------------------------------------------------------------------------------------ the feed on stored stories
@pytest.mark.asyncio
async def test_the_feed_ranks_india_first_and_every_filter_narrows_it(store):  # noqa: F811
    await _clean(store)
    try:
        ids = await _seed(store)
        base = await stories_view.build_base(store, T)
        rbi, fed, aether = _story(base, ids["rbi"]), _story(base, ids["fed"]), _story(base, ids["aether"])
        assert rbi["official"] and rbi["outlets"] == 4 and fed["outlets"] == 5 and not fed["official"]
        assert rbi["countries"] == ["IN"] and rbi["tabs"] == ["world", "india"] and fed["tabs"] == ["world", "us"]
        assert rbi["driver"]["code"] == "rbi-policy" and fed["driver"]["code"] == "us-fed"
        assert aether["sectors"] == [{"code": "IN0101", "name": "Chemicals"}] and aether["corporate"] == ["results"] and aether["markets"] == ["shares"]
        assert aether["hiddenTips"] == 1 and "Mint" not in aether["outletNames"]                   # the tip is counted, its outlet never shown
        assert _story(base, ids["china"])["tabs"] == ["world", "china"] and _story(base, ids["china"])["languages"] == ["hi"]
        # task #646: every story carries the gate's decision; the routine notice is in the copy, dropped, with its reason
        greet = _story(base, ids["greet"])
        assert greet["market"]["kept"] is False and greet["market"]["notice"] == "greeting" and greet["market"]["reason"].startswith("dropped: ")
        assert rbi["market"]["kept"] and rbi["market"]["officialEvent"] and rbi["scope"] == "domestic" and fed["scope"] == "global"
        assert {"code": "IN0101", "name": "Chemicals"}.items() <= aether["market"]["sectors"][0].items()
        assert aether["market"]["shares"][0]["symbol"] == "T591AETHER" and aether["market"]["shares"][0]["href"] == "/stocks/T591AETHER"
        assert all(x["href"] for x in rbi["market"]["sectors"]) and not wording.problems(rbi["market"]["reason"])

        v = await stories_view.latest(store, now=T, limit=50, filters=desk.parse(hours=72), base=base)
        order = [s["id"] for s in v["stories"]]
        mine = [x for x in order if x in ids.values()]
        assert ids["greet"] not in order                                                            # never in the feed
        lv = {x: v["stories"][order.index(x)]["importance"]["level"] for x in mine}
        assert lv[ids["rbi"]] == lv[ids["fed"]] == "high" and mine.index(ids["fed"]) < mine.index(ids["rbi"])   # global first at the same level
        top = v["stories"][order.index(ids["rbi"])]["importance"]
        assert top["parts"]["official"] == 10.0 and top["parts"]["move"] == 20.0                   # the RBI's own rate decision: a market event
        keys = [stories_view.desk.rank_key(s, True) for s in v["stories"]]
        assert keys == sorted(keys)

        async def pick(**kw):
            r = await stories_view.latest(store, now=T, limit=50, filters=desk.parse(bands=tuple(BANDS), **kw), base=base)
            return [s["id"] for s in r["stories"] if s["id"] in ids.values()]

        assert await pick(tab="india") == [ids["rbi"], ids["aether"]]
        assert await pick(tab="us") == [ids["fed"]] and await pick(tab="china", hours=72) == [ids["china"]]
        assert await pick(tab="japan") == [] and await pick(tab="japan", hours=72) == [ids["boj"]]           # 50 hours old
        assert await pick(official="1") == [ids["rbi"]]                                                 # the official notice is not there
        assert ids["aether"] in await pick(reach="IN0101")                                   # the gate's sectors answer reach= too
        assert await pick(driver="us-fed") == [ids["fed"]] and await pick(driver="rbi-policy,us-fed") == [ids["fed"], ids["rbi"]]
        assert await pick(sector="IN0101") == [ids["aether"]] and await pick(corporate="results") == [ids["aether"]]
        assert await pick(market="rates") == [ids["fed"], ids["rbi"]] and await pick(market="shares") == [ids["aether"]]
        assert await pick(country="US") == [ids["fed"]] and set(await pick(country="TOP20", hours=72)) == set(ids.values()) - {ids["greet"]}
        assert await pick(outlet="reuters") == [ids["fed"]] and await pick(outlet="Mint") == [ids["rbi"]]
        assert await pick(lang="hi", hours=72) == [ids["china"]]
        assert ids["rbi"] in await pick(importance="high") and ids["aether"] in await pick(importance="medium")
        assert ids["aether"] not in await pick(importance="high")
        assert await pick(symbols="T591AETHER") == [ids["aether"]] and await pick(symbols="T591AETHER,TCS") == [ids["aether"]]
        assert await pick(q="repo rate") == [ids["rbi"]] and await pick(q="quarter point") == [ids["fed"]]
        assert await pick(tab="india", official="1") == [ids["rbi"]]                                   # every filter at once
        paged = await stories_view.latest(store, now=T, limit=1, offset=1, filters=desk.parse(tab="india"), base=base)
        assert paged["total"] >= 2 and paged["offset"] == 1 and paged["count"] == 1

        c = await stories_view.counts(store, desk.parse(tab="india"), now=T, base=base)
        tabs = {t["id"]: t["n"] for t in c["tabs"]}
        assert tabs["india"] >= 2 and tabs["us"] >= 1 and [t["id"] for t in c["tabs"]] == list(desk.TAB_IDS)
        assert c["total"] == (await stories_view.latest(store, now=T, limit=50, filters=desk.parse(tab="india"), base=base))["total"]
        assert {"code": "IN0101", "name": "Chemicals"}.items() <= next(x for x in c["sectors"] if x["code"] == "IN0101").items()
        assert c["official"] >= 1 and any(d["code"] == "rbi-policy" for d in c["drivers"]) and c["top20Codes"][:3] == ["US", "CN", "DE"]
        everything = await stories_view.counts(store, desk.parse(hours=72), now=T, base=base)
        assert everything["total"] == (await stories_view.latest(store, now=T, limit=50, filters=desk.parse(hours=72), base=base))["total"]
        report = stories_view.gate_report(base, T, hours=48)
        left = [x for x in report["items"] if x["id"] == ids["greet"]]
        assert left and left[0]["notice"] == "greeting" and left[0]["source"] == "pib-rss" and report["dropped"] >= 1
        assert any(r["code"] == "greeting" and r["label"] for r in report["byReason"]) and any(r["source"] == "pib-rss" for r in report["bySource"])
        assert c["totals"]["heldBackText"].endswith("under FinLit's no-advice rule") and c["totals"]["updatedText"].startswith("Updated ")
    finally:
        await _clean(store)


@pytest.mark.asyncio
async def test_one_story_carries_its_reports_timeline_importance_and_official_details(store):  # noqa: F811
    await _clean(store)
    try:
        ids = await _seed(store)
        one = (await stories_view.latest(store, now=T, story_id=ids["rbi"], limit=1, members=30))["stories"][0]
        assert one["title"] == STORIES["rbi"][0][4] and one["lead"]["kind"] == "official"
        assert [r["outlet"] for r in one["reports"]][1:] == ["Mint", "The Economic Times", "BusinessLine"]
        assert one["reports"][0]["detail"] == ["Agency: Monetary Policy Department"] and "detail" not in one["reports"][1]
        steps = one["timeline"]["steps"]
        assert steps[0]["text"].startswith("First reported by ") and steps[0]["text"].endswith("(official release)") and steps[-1]["outlets"] == 4
        assert one["importance"]["level"] == "high" and one["lastSeenText"] == "10:30 IST"
        assert all(not wording.problems(s["text"]) for s in steps)
    finally:
        await _clean(store)


# ------------------------------------------------------------------------------------------------ the routes and the gate (D71)
@pytest.mark.asyncio
async def test_the_desk_routes_follow_the_switch_and_cache_like_part_9(app, anon, monkeypatch):  # noqa: F811
    store = app.state.store
    await _clean(store)
    monkeypatch.setattr(wapi, "clock", lambda: T)
    try:
        ids = await _seed(store)
        await cluster.new_generation(store)
        async with store.pool.acquire() as conn:
            await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ('world_desk', false) ON CONFLICT (name) DO UPDATE SET enabled = false")
        wapi._flag["at"] = 0.0
        member = await signed_in(app, "desk-member-591@example.com")
        for c in (anon, member):
            for path in ("/api/world/stories", "/api/world/counts", f"/api/world/stories/{ids['rbi']}", "/api/world/wire"):
                r = await c.get(path)
                assert r.status_code == 403 and r.json()["detail"]["status"] == "desk_closed", path
        admin = await make_admin(app, "desk-admin-591@example.com")
        r = await admin.get("/api/world/stories?tab=india&limit=50")
        assert r.status_code == 200 and r.headers["cache-control"] == "private, no-store"
        got = [s["id"] for s in r.json()["stories"] if s["id"] in ids.values()]
        assert got == [ids["rbi"], ids["aether"]] and r.json()["desk"]["tab"] == "india"
        lst = (await admin.get("/api/world/stories?limit=50")).json()
        mine = [s for s in lst["stories"] if s["id"] in ids.values()]
        assert mine[0]["id"] == ids["fed"] and [s["scope"] for s in mine if s["importance"]["level"] == "high"][-1] == "domestic"   # D112
        assert ids["greet"] not in [s["id"] for s in lst["stories"]]
        import time
        from finlit.auth import crypto
        secret = (await admin.post("/api/me/mfa/setup")).json()["secret"]
        assert (await admin.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
        g = await admin.get("/api/world/admin/gate")
        assert g.status_code == 200 and any(x["id"] == ids["greet"] for x in g.json()["items"])
        assert (await member.get("/api/world/admin/gate")).status_code in (401, 403)
        keys = [k async for k in store.redis.scan_iter(match=desk.BASE_KEY + "*")]
        assert keys                                                                                   # the shared copy is in Redis
        c = await admin.get("/api/world/counts?tab=world")
        assert c.status_code == 200 and c.json()["tabs"][0]["id"] == "world" and "heldBackText" in c.json()["totals"]
        one = await admin.get(f"/api/world/stories/{ids['rbi']}")
        assert one.status_code == 200 and one.json()["stories"][0]["timeline"]["steps"]
        assert (await admin.get("/api/world/stories/999999999")).status_code == 404

        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE feature_flags SET enabled = true WHERE name = 'world_desk'")
        wapi._flag["at"] = 0.0
        for path in ("/api/world/stories?tab=india", "/api/world/counts", f"/api/world/stories/{ids['fed']}", "/api/world/stories?symbols=T591AETHER"):
            r = await anon.get(path)
            assert r.status_code == 200 and r.headers["cache-control"] == "public, max-age=60", path
        r = await member.get("/api/world/stories?symbols=T591AETHER,TCS,INFY")                     # a member's own watchlist: kept in that browser only
        assert r.status_code == 200 and r.headers["cache-control"] == "private, max-age=60" and r.json()["desk"]["symbols"] == 3
        assert [s["id"] for s in r.json()["stories"] if s["id"] in ids.values()] == [ids["aether"]]
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE feature_flags SET enabled = false WHERE name = 'world_desk'")
        wapi._flag["at"] = 0.0
        await _clean(store)


# ------------------------------------------------------------------------------------------------ search, wording
def test_the_desk_pages_stay_out_of_search_until_the_desk_opens():
    assert seo.is_private("world") and seo.is_private("world/story/123") and seo.is_known("world/story/123") is True
    assert not seo.is_private("world/sources") and not seo.is_private("world/gauges") and "world/sources" in seo.PUBLIC
    assert seo.is_known("world/nope/1") is False


def test_every_line_the_desk_writes_describes_and_never_advises():
    lines = [label for _, label, _ in desk.TABS] + [label for _, label in desk.MARKETS] + [label for _, label, _ in desk.CORPORATE]
    lines += list(desk.LEVEL_LABEL.values()) + [stories_view.held_back_text(0), stories_view.held_back_text(3), stories_view.updated_text(T),
                                                wapi.CLOSED, "Medium and above"]
    for line in lines:
        assert not wording.problems(line), line
