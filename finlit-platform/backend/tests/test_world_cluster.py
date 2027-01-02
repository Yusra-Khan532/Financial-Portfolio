"""Global Desk Part 4 (docs/WORLD.md, task #587; D55, D56): story clustering and the stories route.

What must hold: the six reports of one event (the BASF and Aether Industries joint venture, worded six ways by five outlets and the exchange)
are one story, anchored on the official item, with its outlets, first and last seen, names, languages and the tip headline it holds back
counted; two look-alike headlines about different companies (TCS's and Infosys's results) are never one story; a tip never starts a story; a
headline in another language joins on shared names; the embedding step joins what words alone miss and is skipped without the model; a
story's summary comes only from the AI router and only when it passes the checks; the route is behind the world_desk switch like the wire.
Every item here is dated in April 2031, far from every other test's rows; no test reaches the network or the clock."""
from datetime import datetime, timedelta, timezone

import pytest

from finlit import wording
from finlit.world import advice, cluster, embed, media, register, stories_view, wire
from finlit.world import api as wapi
from test_auth import anon, app, make_admin  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)
from test_world_wire import FakeRouter

T = datetime(2031, 4, 14, 6, 0, tzinfo=timezone.utc)              # 11:30 IST
ENTS = [("xco:t587-basf", "company", "BASF"), ("co:T587AETHER", "company", "Aether Industries"), ("co:T587TCS", "company", "Tata Consultancy Services"),
        ("co:T587INFY", "company", "Infosys"), ("cb:t587-rbi", "central_bank", "Reserve Bank (test)"), ("cty:IN", "country", "India"),
        ("cb:t587-fed", "central_bank", "Federal Reserve (test)")]
BASF, AETHER, TCS, INFY, RBI, IN, FED = (e[0] for e in ENTS)

# (minutes after T-6h, source, outlet, outlet domain, headline, kind, names, language)
EVENT = [
    (0, "bse-notices", None, None, "Aether Industries Limited: joint venture agreement with BASF SE for specialty chemicals", "official", (AETHER, BASF), "en"),
    (12, "et-markets", "The Economic Times", "economictimes.indiatimes.com", "BASF and Aether Industries form joint venture for specialty chemicals in India", "media", (AETHER, BASF, IN), "en"),
    (25, "mint-markets", "Mint", "livemint.com", "Aether Industries, BASF sign JV pact to make specialty chemicals", "media", (AETHER, BASF), "en"),
    (40, "businessline-markets", "BusinessLine", "thehindubusinessline.com", "BASF, Aether Industries to set up joint venture in Gujarat", "media", (AETHER, BASF), "en"),
    (55, "ndtv-profit", "NDTV Profit", "ndtvprofit.com", "Aether Industries shares jump after BASF JV announcement", "media", (AETHER, BASF), "en"),
    (70, "google-news-rss", "Reuters", "reuters.com", "Germany's BASF teams up with India's Aether in chemicals venture", "media", (AETHER, BASF, IN), "en"),
    (95, "gdelt-gkg-translingual", "Dainik Bhaskar", "bhaskar.com", "बीएएसएफ और एथर इंडस्ट्रीज का संयुक्त उद्यम", "media", (AETHER, BASF), "hi"),
]
OTHERS = [
    (5, "mint-markets", "Mint", "livemint.com", "Buy Aether Industries; target of Rs 1100: Motilal Oswal", "media", (AETHER,), "en"),     # a tip: joins, never shown
    (30, "et-markets", "The Economic Times", "economictimes.indiatimes.com", "TCS Q3 net profit rises 9% as deal wins grow", "media", (TCS,), "en"),
    (35, "mint-markets", "Mint", "livemint.com", "Infosys Q3 net profit rises 8% as deal wins grow", "media", (INFY,), "en"),
    (45, "rbi-press", None, None, "RBI keeps repo rate unchanged at 5.25 per cent", "official", (RBI,), "en"),
    (60, "mint-markets", "Mint", "livemint.com", "RBI holds repo rate at 5.25 per cent, keeps stance neutral", "media", (RBI, IN), "en"),
    (80, "bbc-world", "BBC News", "bbc.co.uk", "Fed cuts interest rates by a quarter point", "media", (FED,), "en"),
    (90, "mint-markets", "Mint", "livemint.com", "Stocks to buy today: three picks for the week from an analyst", "media", (), "en"),       # a tip alone
]


async def _clean(store):
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ai_cards WHERE story_id IN (SELECT 'story:' || id FROM news_stories WHERE first_seen BETWEEN '2031-04-01' AND '2031-05-31')")
        await conn.execute("DELETE FROM news_items WHERE published_at BETWEEN '2031-04-01' AND '2031-05-31'")
        await conn.execute("DELETE FROM news_stories WHERE first_seen BETWEEN '2031-04-01' AND '2031-05-31'")


async def _seed(store, rows):
    await register.sync(store.pool)
    ids = {}
    async with store.pool.acquire() as conn:
        await conn.executemany("INSERT INTO entities (id, kind, name, source) VALUES ($1, $2, $3, 'test') ON CONFLICT (id) DO NOTHING", ENTS)
        for mins, sid, outlet, dom, title, kind, names, lang in rows:
            at = T - timedelta(hours=6) + timedelta(minutes=mins)
            reason, rule = advice.check(title) if kind == "media" else (None, None)
            url = f"https://{dom or 'example.org'}/t587-{mins}-{sid}"
            iid = await conn.fetchval(
                "INSERT INTO news_items (source_id, dedup_hash, dedup_key, url, title, title_simhash, published_at, fetched_at, language, kind, tip_flag, "
                "tip_reason, outlet, outlet_domain, translated, title_norm, linked_at, extra) VALUES ($1, $2, $3, $3, $4, $5, $6, $6, $7, $8, $9, $10, $11, $12, "
                "$13, $14, $6, $15::jsonb) RETURNING id",
                sid, wire.digest(url), url, title, wire.simhash(title), at, lang, kind, reason is not None, reason, outlet, dom, lang != "en",
                media.norm_title(title), '{"tip_rule": "%s"}' % rule if rule else "{}")
            await conn.executemany("INSERT INTO news_item_entities (item_id, entity_id, method, confidence) VALUES ($1, $2, 'exact', 1)", [(iid, e) for e in names])
            ids[title] = iid
    return ids


async def _story(store, iid):
    async with store.pool.acquire() as conn:
        sid = await conn.fetchval("SELECT story_id FROM news_items WHERE id = $1", iid)
        return dict(await conn.fetchrow("SELECT * FROM news_stories WHERE id = $1", sid)) if sid else None


# ------------------------------------------------------------------------------------------------ words, MinHash
def test_headline_words_minhash_and_jaccard():
    a = cluster.tokens("BASF and Aether Industries form joint venture for specialty chemicals in India")
    b = cluster.tokens("Aether Industries, BASF sign JV pact to make specialty chemicals")
    assert {"joint", "venture", "basf", "aether", "industry", "chemical"} <= a & b                     # JV is a joint venture; plurals trimmed
    assert "and" not in a and "the" not in cluster.tokens("the RBI")
    assert 0.5 < cluster.jaccard(a, b) < 0.7 and cluster.jaccard(a, frozenset()) == 0
    sa, sb = cluster.minhash(a), cluster.minhash(b)
    assert len(sa) == cluster.BANDS * cluster.ROWS and sa == cluster.minhash(set(a))                  # stable, whatever the order
    agree = sum(x == y for x, y in zip(sa, sb)) / len(sa)
    assert abs(agree - cluster.jaccard(a, b)) < 0.3                                                   # MinHash estimates Jaccard


def _it(i, title, ents=(), companies=(), at=T, kind="media", tip=False, vec=(), lang="en"):
    return cluster.It(id=i, kind=kind, tip=tip, at=at, title=title, simhash=wire.simhash(title), words=cluster.tokens(title), strong=frozenset(ents),
                      companies=frozenset(companies), language=lang, vec=vec)


def test_the_guard_two_companies_never_one_story_however_alike_the_words():
    tcs = _it(1, "TCS Q3 net profit rises 9% as deal wins grow", {TCS}, {TCS})
    infy = _it(2, "Infosys Q3 net profit rises 8% as deal wins grow", {INFY}, {INFY}, at=T + timedelta(minutes=5))
    st = cluster.Story(id=1, first=T, last=T)
    st.add(tcs)
    assert cluster.match(infy, st) is None
    infy_no_names = _it(3, "Infosys Q3 net profit rises 8% as deal wins grow", at=T + timedelta(minutes=5))
    assert cluster.match(infy_no_names, st)[0] == "near-duplicate"                                   # without names, the words decide


def test_the_embedding_step_joins_what_words_miss_and_is_skipped_without_vectors():
    v1 = [1.0, 0.0, 0.0]
    v2 = [0.9, 0.43588989, 0.0]                         # cosine 0.90
    lead = _it(1, "Federal Reserve lowers its benchmark rate by 25 basis points", {FED}, vec=v1)
    other = _it(2, "US central bank trims borrowing costs again", {FED}, at=T + timedelta(hours=1), vec=v2)
    st = cluster.Story(id=1, first=T, last=T)
    st.add(lead)
    assert cluster.match(other, st) == ("entities", 0.9)                                              # one shared name and cosine >= 0.85
    assert cluster.match(_it(3, "US central bank trims borrowing costs again", {FED}, at=T + timedelta(hours=1)), st) is None   # no vectors
    far = _it(4, "US central bank trims borrowing costs again", {FED}, at=T + timedelta(hours=49), vec=v2)
    assert cluster.match(far, st) is None                                                             # more than 48 hours after its last item
    assert embed.cosine(v1, v2) == pytest.approx(0.9) and embed.cosine(v1, []) == 0.0


def test_a_tip_joins_but_never_starts_a_story_and_an_official_item_anchors():
    stories, index, made = {}, cluster.Index(), []

    def new(it):
        made.append(it.id)
        return 100 + len(made)
    items = [_it(1, "Stocks to buy today: three picks", tip=True), _it(2, "Aether Industries shares jump after BASF JV announcement", {AETHER, BASF}, {AETHER, BASF}),
             _it(3, "Buy Aether Industries; target of Rs 1100", {AETHER}, {AETHER}, tip=True, at=T + timedelta(minutes=1)),
             _it(4, "Aether Industries Limited: joint venture agreement with BASF SE", {AETHER, BASF}, kind="official", at=T + timedelta(minutes=2))]
    out = {it.id: how for it, how, _ in cluster.assign(items, stories, index, new)}
    assert out == {1: None, 2: "first", 3: "entities", 4: "anchor"} and made == [2]
    assert stories[101].anchored and len(stories[101].members) == 3


# ------------------------------------------------------------------------------------------------ the job against the database
@pytest.mark.asyncio
async def test_six_reports_of_one_event_are_one_story_anchored_on_the_official_item(store):  # noqa: F811
    await _clean(store)
    try:
        ids = await _seed(store, EVENT + OTHERS)
        out = await cluster.run(store, now=T, embedder=None, summaries=False)
        assert out["status"] == "ok" and out["items"] == len(EVENT + OTHERS) and out["embedding"] == "none"
        s = await _story(store, ids[EVENT[0][4]])
        members = {t: (await _story(store, i) or {}).get("id") for t, i in ids.items()}
        assert all(members[e[4]] == s["id"] for e in EVENT)                                            # all seven, the Hindi report too
        assert members[OTHERS[0][4]] == s["id"]                                                        # the tip joined ...
        assert s["coverage"] == len(EVENT) and s["hidden_tips"] == 1 and s["outlets"] == len(EVENT)    # ... and is counted, not shown
        assert s["official"] and s["anchor_item"] == ids[EVENT[0][4]] == s["lead_item"] and s["title"] == EVENT[0][4]
        assert s["first_seen"] == T - timedelta(hours=6) and s["last_seen"] == T - timedelta(hours=6) + timedelta(minutes=95)
        assert s["entities"][:2] == [AETHER, BASF] or set(s["entities"][:2]) == {AETHER, BASF}
        assert IN not in s["entities"] and set(s["languages"]) == {"en", "hi"} and s["status"] == "open"
        # the look-alike results are two stories; the RBI's decision and Mint's report of it one, anchored; the tip alone no story
        assert members[OTHERS[1][4]] != members[OTHERS[2][4]] and None not in (members[OTHERS[1][4]], members[OTHERS[2][4]])
        rbi = await _story(store, ids[OTHERS[3][4]])
        assert members[OTHERS[4][4]] == rbi["id"] and rbi["official"] and rbi["outlets"] == 2
        assert members[OTHERS[6][4]] is None
        async with store.pool.acquire() as conn:
            how = {r["id"]: r["cluster_how"] for r in await conn.fetch("SELECT id, cluster_how FROM news_items WHERE id = ANY($1::bigint[])", list(ids.values()))}
            left = await conn.fetchval("SELECT count(*) FROM news_items WHERE id = ANY($1::bigint[]) AND clustered_at IS NULL", list(ids.values()))
        assert how[ids[EVENT[0][4]]] == "first" and how[ids[OTHERS[6][4]]] is None and left == 0
        assert {how[ids[e[4]]] for e in EVENT[1:]} <= {"near-duplicate", "entities", "embedding"}
        # a later report joins the open story and moves its version on; a run with nothing new changes nothing
        again = await cluster.run(store, now=T + timedelta(minutes=5), embedder=None, summaries=False)
        assert again["items"] == 0
        late = await _seed(store, [(300, "scmp", "South China Morning Post", "scmp.com", "BASF picks India's Aether for specialty chemicals joint venture", "media", (AETHER, BASF), "en")])
        await cluster.run(store, now=T, embedder=None, summaries=False)
        s2 = await _story(store, next(iter(late.values())))
        assert s2["id"] == s["id"] and s2["version"] == s["version"] + 1 and s2["outlets"] == s["outlets"] + 1
        # 72 hours after its last report the story is closed
        await cluster.run(store, now=T + timedelta(hours=80), embedder=None, summaries=False)
        assert (await _story(store, ids[EVENT[0][4]]))["status"] == "closed"
    finally:
        await _clean(store)


@pytest.mark.asyncio
async def test_vectors_are_stored_with_their_model_and_dropped_after_four_days(store):  # noqa: F811
    await _clean(store)

    def fake(texts):
        return [[1.0, 0.0] if "BASF" in t or "Aether" in t else [0.0, 1.0] for t in texts]
    fake.version = "fake-v1"
    try:
        ids = await _seed(store, EVENT[:3])
        out = await cluster.run(store, now=T, embedder=fake, summaries=False)
        assert out["embedding"] == "fake-v1" and out["vectors"] == 3
        async with store.pool.acquire() as conn:
            rows = await conn.fetch("SELECT model, vec FROM news_item_vectors WHERE item_id = ANY($1::bigint[])", list(ids.values()))
            assert {r["model"] for r in rows} == {"fake-v1"} and all(list(r["vec"]) == [1.0, 0.0] for r in rows)
            await conn.execute("UPDATE news_item_vectors SET at = $2 WHERE item_id = ANY($1::bigint[])", list(ids.values()), T - timedelta(days=5))
        out = await cluster.run(store, now=T, embedder=None, summaries=False)
        assert out["vectorsDropped"] >= 3
    finally:
        await _clean(store)


@pytest.mark.asyncio
async def test_the_model_is_optional(monkeypatch, store):  # noqa: F811
    monkeypatch.setattr(embed, "MODEL_DIR", embed.Path("/nonexistent/finlit-embed"))
    embed.model.cache_clear()
    try:
        assert embed.model() is None
        await _clean(store)
        out = await cluster.run(store, now=T, summaries=False)
        assert out["status"] == "ok" and out["embedding"] == "not in this image" and out["vectors"] == 0
    finally:
        embed.model.cache_clear()


# ------------------------------------------------------------------------------------------------ summaries (D56)
@pytest.mark.asyncio
async def test_a_story_summary_only_from_the_router_and_only_when_it_passes(store):  # noqa: F811
    await _clean(store)
    try:
        ids = await _seed(store, EVENT[:4])
        await cluster.run(store, now=T, embedder=None, summaries=False)
        assert (await cluster.summarise(store, T))["asked"] == 0                                       # no provider ready in tests
        bad = FakeRouter('{"summary": "Investors should buy Aether Industries shares after the BASF joint venture.", "entities": []}')
        bad.store = store
        assert (await cluster.summarise(store, T, router=bad)) == {"asked": 1, "written": 0}
        async with store.pool.acquire() as conn:      # the refused answer's facts-only card is kept for an hour; a new provider answer is asked here
            await conn.execute("DELETE FROM ai_cards WHERE story_id = (SELECT 'story:' || story_id FROM news_items WHERE id = $1)", ids[EVENT[0][4]])
        good = FakeRouter('{"summary": "BASF and Aether Industries agreed a joint venture for specialty chemicals in India, several outlets reported.", '
                          '"entities": ["co:T587AETHER"]}')
        good.store = store
        out = await cluster.summarise(store, T, router=good)
        assert out == {"asked": 1, "written": 1} and good.calls[0][0] == "card"
        s = await _story(store, ids[EVENT[0][4]])
        assert s["summary"].startswith("BASF and Aether") and s["summary_label"] == "AI-assisted · not reviewed" and s["summary_version"] == s["version"]
        assert not wording.problems(s["summary"])
        assert (await cluster.summarise(store, T, router=good))["asked"] == 0                         # one summary a version
        prompt = good.calls[0][1]
        assert "Aether Industries Limited: joint venture agreement" in prompt.user and "never advise" in prompt.system
    finally:
        await _clean(store)


# ------------------------------------------------------------------------------------------------ what the route shows
@pytest.mark.asyncio
async def test_the_stories_view_shows_headline_link_outlet_and_never_a_tip(store):  # noqa: F811
    await _clean(store)
    try:
        ids = await _seed(store, EVENT + OTHERS)
        await cluster.run(store, now=T, embedder=None, summaries=False)
        v = await stories_view.latest(store, now=T, limit=50)
        # task #646 (D111): importance v2 ranks the RBI's rate decision (a market event reaching many sectors, from its official source) above
        # the seven-outlet joint venture of one company; both are on the desk
        assert v["stories"][0]["title"] == "RBI keeps repo rate unchanged at 5.25 per cent"
        top = next(s for s in v["stories"] if s["title"] == EVENT[0][4])
        assert top["title"] == EVENT[0][4] and top["official"] and top["officialSource"] == {x["id"]: x for x in register.seed()}["bse-notices"]["name"]
        assert top["lead"]["kind"] == "official" and top["lead"]["url"].startswith("https://") and top["summary"] is None
        assert top["facts"].startswith(f"Reported by {len(EVENT)} outlets since 05:30 IST. Official release from ") and "Aether Industries" in top["facts"]
        assert top["outletsText"] == f"{len(EVENT)} outlets · First reported 05:30 IST" and top["hiddenTips"] == 1
        assert top["hiddenText"] == "1 tip or brokerage-call headline held back under FinLit's no-advice rule"
        titles = [s["title"] for s in v["stories"]]
        assert not any(t.startswith("Buy Aether") or t.startswith("Stocks to buy") for t in titles)
        assert all(not wording.problems(s["facts"]) for s in v["stories"])
        one = (await stories_view.latest(store, now=T, story_id=top["id"], limit=1, members=30))["stories"][0]
        reports = one["reports"]
        assert reports[0]["kind"] == "official" and len(reports) == len(EVENT) and not any(r["title"].startswith("Buy ") for r in reports)
        reuters = next(r for r in reports if r["outlet"] == "Reuters")
        assert reuters["credit"] == "Source: Reuters, found via Google News."                        # the register's [outlet] filled in
        hindi = next(r for r in reports if r["language"] == "hi")
        assert hindi["translation"] == "In Hindi, found through GDELT's machine translation"
        two = await stories_view.latest(store, now=T, min_outlets=2, limit=50)
        assert all(s["outlets"] >= 2 for s in two["stories"]) and len(two["stories"]) == 2
    finally:
        await _clean(store)


@pytest.mark.asyncio
async def test_the_stories_route_behind_the_desk_switch(app, anon):  # noqa: F811
    store = app.state.store
    await _clean(store)
    try:
        await _seed(store, EVENT)
        await cluster.run(store, now=T, embedder=None, summaries=False)
        async with store.pool.acquire() as conn:
            sid = await conn.fetchval("SELECT id FROM news_stories WHERE first_seen BETWEEN '2031-04-01' AND '2031-05-31' ORDER BY id LIMIT 1")
            await conn.execute("UPDATE feature_flags SET enabled = false WHERE name = 'world_desk'")
        wapi._flag["at"] = 0.0
        assert (await anon.get("/api/world/stories")).json()["detail"]["status"] == "desk_closed"      # Part 6 (D71): like Part 9
        assert (await anon.get(f"/api/world/stories/{sid}")).status_code == 403
        admin = await make_admin(app, "stories-admin@example.com")
        r = await admin.get(f"/api/world/stories/{sid}")
        assert r.status_code == 200 and r.headers["cache-control"] == "private, no-store"
        b = r.json()["stories"][0]
        assert b["id"] == sid and len(b["reports"]) == len(EVENT)
        assert (await admin.get("/api/world/stories/999999999")).status_code == 404
        lst = await admin.get("/api/world/stories?region=bad&hours=500&limit=500&min_outlets=0")
        assert lst.status_code == 200 and lst.json()["filters"] == {"region": None, "hours": 72, "minOutlets": 1, "limit": 50}
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE feature_flags SET enabled = true WHERE name = 'world_desk'")
        wapi._flag["at"] = 0.0
        r = await anon.get(f"/api/world/stories/{sid}")
        assert r.status_code == 200 and r.headers["cache-control"] == "public, max-age=60"          # Part 6 (D71): one answer for everyone
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE feature_flags SET enabled = false WHERE name = 'world_desk'")
        wapi._flag["at"] = 0.0
        await _clean(store)


def test_the_page_wording_describes_and_never_advises():
    for line in (stories_view.NOTE, stories_view.facts_line(1, T, [], None), stories_view.outlets_text(3, T), cluster.SUMMARY_SYSTEM.split(".")[0]):
        assert not wording.problems(line), line
    assert stories_view.credit("Source: [outlet], via Currents API, with a link to the original article.", "Mint") == \
        "Source: Mint, via Currents API, with a link to the original article."


def test_the_image_builds_the_model_and_ships_without_it_when_the_export_fails():
    from pathlib import Path
    text = (Path(__file__).resolve().parents[2] / "Dockerfile").read_text().replace("--chown=finlit:root ", "")     # each COPY sets its owner (2 Jan 2027)
    assert "python /tmp/export_embed_model.py /models/embed || (echo" in text and "COPY --from=sentiment /models/embed ./models/embed" in text
    assert '"/app/models/embed"' in Path(embed.__file__).read_text()                                  # where the image puts it (WORKDIR /app)


@pytest.mark.skipif(not (embed.MODEL_DIR / "model.onnx").exists(), reason="the exported embedding model is not here (scripts/export_embed_model.py)")
def test_the_real_model_puts_one_event_above_unrelated_headlines():
    embed.model.cache_clear()
    m = embed.model()
    v = m.embed([EVENT[1][4], EVENT[2][4], EVENT[5][4], "Fed cuts interest rates by a quarter point", "Hamas military chief killed in overnight Gaza strike", ""])
    assert len(v[0]) == embed.DIMS and v[-1] == [] and abs(embed.cosine(v[0], v[0]) - 1) < 1e-3
    same = min(embed.cosine(v[0], v[1]), embed.cosine(v[0], v[2]))
    other = max(embed.cosine(v[0], v[3]), embed.cosine(v[0], v[4]))
    assert same >= cluster.ENT2_COS and other < cluster.ENT1_COS and same - other > 0.1


def test_a_dated_daily_column_is_a_new_story_each_day_and_broad_names_count_half():
    assert cluster.days("Today's Gold Rate in India December 4: Gold prices up") == frozenset({("dec", 4)})
    assert cluster.days("Stock market outlook today, 7 Dec:Sensex") == frozenset({("dec", 7)}) and cluster.days("May 2026 auto sales") == frozenset()
    d4 = _it(1, "Today's Gold Rate in India December 4: Gold prices up in Delhi, Mumbai")
    plain = _it(2, "Today's Gold Rate: Gold prices up in Delhi, Mumbai", at=T + timedelta(hours=1))
    d6 = _it(3, "Today's Gold Rate in India December 6: Gold prices up in Delhi, Mumbai", at=T + timedelta(hours=30))
    st = cluster.Story(id=1, first=T, last=T)
    st.add(d4)
    assert cluster.match(plain, st)[0] == "near-duplicate"
    st.add(plain)
    assert cluster.match(d6, st) is None                                                              # an undated copy never bridges two days
    gold = "cmd:t587-gold"
    a = _it(4, "Gold gains as traders weigh the jobs data", {gold}, vec=[1.0, 0.0])
    b = _it(5, "Gold slips after a strong dollar run", {gold}, at=T + timedelta(hours=1), vec=[0.83, 0.5578])
    b.broad = frozenset({gold})
    s2 = cluster.Story(id=2, first=T, last=T)
    s2.add(a)
    assert cluster.match(b, s2) is None                                                               # gold alone is half a name: cosine 0.83 is not enough
    b.broad = frozenset()
    assert cluster.match(b, s2) == ("entities", 0.83)


# ------------------------------------------------------------------------------------------------ memory (10 Dec 2026: three runs killed in a row)
def test_stored_vectors_are_kept_as_4_byte_floats_and_compare_the_same():
    from array import array
    a, b = [0.6, 0.8, 0.0], [0.8, 0.6, 0.0]
    ca, cb = cluster.compact(a), cluster.compact(b)
    assert isinstance(ca, array) and ca.typecode == "f" and len(ca) == 3
    assert abs(embed.cosine(ca, cb) - embed.cosine(a, b)) < 1e-6 and abs(embed.cosine(ca, b) - 0.96) < 1e-6
    assert cluster.compact(None) == () and cluster.compact([]) == () and embed.cosine(cluster.compact(None), cb) == 0.0


def test_an_open_storys_member_takes_a_few_kb_not_a_list_of_python_floats():
    import random
    import tracemalloc
    rnd = random.Random(7)
    rows = [{"id": i, "kind": "media", "tip_flag": False, "published_at": T, "title": f"Aether and BASF form specialty chemicals venture {i}",
             "title_simhash": rnd.getrandbits(63), "language": "en", "story_id": i // 5, "ents": [f"{i % 50}|company"],
             "vec": [round(rnd.uniform(-0.1, 0.1), 5) for _ in range(embed.DIMS)]} for i in range(1000)]
    tracemalloc.start()
    try:
        before = tracemalloc.get_traced_memory()[0]
        its = [cluster._it(r) for r in rows]
        per_item = (tracemalloc.get_traced_memory()[0] - before) / len(its)
    finally:
        tracemalloc.stop()
    assert per_item < 5000, per_item          # a list of 384 Python floats alone is about 12 KB
    assert all(len(it.vec) == embed.DIMS for it in its)


@pytest.mark.asyncio
async def test_open_stories_read_in_small_chunks_place_a_late_report_the_same_way(monkeypatch, store):  # noqa: F811
    await _clean(store)

    def fake(texts):
        return [[1.0, 0.0] if "BASF" in t or "Aether" in t else [0.0, 1.0] for t in texts]
    fake.version = "fake-v1"
    try:
        ids = await _seed(store, EVENT + OTHERS)
        await cluster.run(store, now=T, embedder=fake, summaries=False)
        s = await _story(store, ids[EVENT[0][4]])
        monkeypatch.setattr(cluster, "OLD_CHUNK", 1)          # every member read on its own: the chunks must add up to the whole
        late = await _seed(store, [(301, "scmp", "South China Morning Post", "scmp.com", "BASF picks India's Aether for specialty chemicals joint venture", "media", (AETHER, BASF), "en")])
        out = await cluster.run(store, now=T, embedder=fake, summaries=False)
        assert out["status"] == "ok" and out["items"] == 1
        s2 = await _story(store, next(iter(late.values())))
        assert s2["id"] == s["id"] and s2["outlets"] == s["outlets"] + 1
    finally:
        await _clean(store)
