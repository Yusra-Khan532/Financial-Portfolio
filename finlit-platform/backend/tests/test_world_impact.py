"""Global Desk Part 10 (docs/WORLD.md, task #592; D73 to D76): story impact cards v1, rule-based.

What must hold: the driver tags are right on the hand-labelled set (tests/fixtures/world/impact_gold_592.txt, 188 headlines; precision at
least 0.85, recall measured and reported); "crude palm oil" is never crude oil; GDELT's article themes, the publisher's own topic and the
names in the reports each count, and say so; the world-tag job reads only new or changed stories (or all again when the rules change), is bounded
and declared (registry, LIMIT_POLICY, freshness, JOBS.md); the route is behind the world_desk switch like the driver library, shows "No India
link found" when nothing matches, lists the companies classified in a sector only to signed-in members, never shows a company-level direction,
and every line it writes passes finlit.wording.problems. Every story here is dated in March 2033, far from every other test's rows; no test
reaches the network or the clock."""
import gzip
import json
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from finlit.auth import crypto
from finlit.jobs import registry
from finlit.wording import problems as wording
from finlit.world import api as wapi
from finlit.world import channels as C
from finlit.world import channels_api as CA
from finlit.world import entities as E
from finlit.world import gdelt, media, register, wire
from finlit.world import impact as I
from finlit.world import impact_api as IA
from finlit.world import matcher as M
from finlit.world import tag_data as T
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

FIX = Path(__file__).parent / "fixtures"
NOW = datetime(2033, 3, 10, 6, 0, tzinfo=timezone.utc)


# ------------------------------------------------------------------------------------------------ the rules (no database)
@pytest.fixture(scope="module")
def offline():
    b = E.build(json.loads(gzip.open(FIX / "finedge" / "stock_symbols.json.gz").read()))
    return M.Dictionary(b.aliases, b.entities), I.tagger_from(b.entities)


def gold():
    out = []
    for line in (FIX / "world" / "impact_gold_592.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        h, _, exp = line.partition("|||")
        h, india, src = h.strip(), False, ""
        while h.startswith("["):
            tag, _, h = h[1:].partition("]")
            h = h.strip()
            if tag == "in":
                india = True
            elif tag.startswith("src:"):
                src = tag[4:]
        out.append((h, india, src, set(exp.split())))
    return out


def test_the_gold_set_is_labelled_with_known_drivers():
    rows = gold()
    codes = {r["driver"] for r in T.RULES}
    assert len(rows) >= 60 and len(rows) == 188
    assert all(exp <= codes for _, _, _, exp in rows)
    assert sum(1 for *_, exp in rows if not exp) >= 40          # headlines with no driver: the misfires are measured too
    assert len({d for *_, exp in rows for d in exp}) >= 20


def test_precision_and_recall_on_the_gold_set(offline):
    d, tg = offline
    tp = fp = fn = 0
    for h, india, src, exp in gold():
        got = {x[0] for x in tg.tags([I.Report(title=h, india=india, source_id=src, entities=tuple(d.match(h).entity_ids))])}
        tp += len(got & exp)
        fp += len(got - exp)
        fn += len(exp - got)
    precision, recall = tp / (tp + fp), tp / (tp + fn)
    print(f"gold set: tp {tp} fp {fp} fn {fn} precision {precision:.3f} recall {recall:.3f}")
    assert precision >= 0.85
    assert recall >= 0.85


def _tags(tg, d, title, **kw):
    return {x[0]: x for x in tg.tags([I.Report(title=title, entities=tuple(d.match(title).entity_ids), **kw)])}


def test_crude_palm_oil_is_not_crude_oil(offline):
    d, tg = offline
    palm = _tags(tg, d, "Malaysian crude palm oil futures rise on strong export demand")
    assert "palm-oil" in palm and "crude-oil" not in palm and "opec" not in palm
    edible = _tags(tg, d, "Edible oil prices ease as palm oil imports climb", india=True)
    assert "crude-oil" not in edible
    crude = _tags(tg, d, "Brent crude jumps 4% as OPEC+ extends output cuts")
    assert {"crude-oil", "opec"} <= set(crude)


def test_the_other_misfires_the_plan_names(offline):
    d, tg = offline
    assert "gold" not in _tags(tg, d, "Indian shooter wins gold at the Asian Games", india=True)
    assert "union-budget" not in _tags(tg, d, "Parliament's monsoon session to begin on July 21", india=True)
    assert "monsoon" not in _tags(tg, d, "Parliament's monsoon session to begin on July 21", india=True)
    assert "rupee" not in _tags(tg, d, "Pakistan rupee slides to record low against the dollar")
    assert "us-tariffs" not in _tags(tg, d, "EU confirms tariffs on Chinese electric vehicles")
    assert "india-cpi" not in _tags(tg, d, "US consumer prices rise 0.3% in November")


def test_each_kind_of_evidence_is_kept_with_what_matched():
    tg = I.tagger_from({"cmd:crude": {"kind": "commodity", "drivers": ["crude-oil", "opec"]}, "fac:dxy": {"kind": "factor", "drivers": ["broad-dollar"]}})
    # the headline's words: a sure phrase
    h = tg.report(I.Report(title="Oil prices climb as supply worries mount"))["crude-oil"]
    assert h.weights == {"keyword": T.SURE} and h.terms == ["oil prices"] and h.sure
    # a cue word alone is weak; with its context it counts
    assert tg.report(I.Report(title="Brent at the open"))["crude-oil"].best() == T.CUE_BARE
    # a name alone: a market factor matches by itself
    h = tg.report(I.Report(title="A quiet session", entities=("fac:dxy",)))["broad-dollar"]
    assert h.method() == "entity" and h.entities == ["fac:dxy"] and h.best() >= T.SHOW_MIN
    # GDELT's article themes, in a headline the rules cannot read (another language), at the places the driver needs
    rep = I.Report(title="तेल की कीमतें बढ़ीं", language="hi", themes={"ECON_OILPRICE": 4, "TAX_FNCACT": 9})
    h = tg.report(rep)["crude-oil"]
    assert h.weights == {"gdelt-theme": T.THEME} and h.themes == ["ECON_OILPRICE"]
    assert "crude-oil" not in tg.report(I.Report(title="x", language="hi", themes={"ECON_OILPRICE": I.THEME_MIN - 1}))
    rbi = I.Report(title="x", language="hi", themes={"ECON_CENTRALBANK": 3, "ECON_INTEREST_RATES": 2}, where=("US",))
    assert "rbi-policy" not in tg.report(rbi) and "us-fed" in tg.report(rbi)                  # rbi-policy needs a place in India
    # the publisher's own topic, with its words
    h = tg.report(I.Report(title="U.S. Trade Representative announces Section 301 action", source_id="ustr-press"))["us-tariffs"]
    assert "provider" in h.weights and h.providers == ["ustr-press"]
    assert "rbi-policy" not in tg.report(I.Report(title="RBI imposes penalty on a co-operative bank", source_id="rbi-press"))
    # two kinds and two reports add up, capped below 1
    story = tg.story([I.Report(title="Oil prices climb as supply worries mount", themes={"ECON_OILPRICE": 5}),
                      I.Report(title="Crude oil prices rise for a third day")])
    s = story["crude-oil"]
    assert s.items == 2 and sorted(s.weights) == ["gdelt-theme", "keyword"]
    assert s.score() == round(T.SURE + T.EXTRA_METHOD + T.EXTRA_ITEM, 3) < 1


def test_a_driver_that_defers_keeps_only_its_sure_words():
    tg = I.tagger_from({})
    tags = {x[0] for x in tg.tags([I.Report(title="RBI hikes repo rate by 50 bps; Fed decision next week", india=True)])}
    assert "rbi-policy" in tags
    tags = {x[0] for x in tg.tags([I.Report(title="RBI raises repo rate as rate hike cycle continues", india=True)])}
    assert "rbi-policy" in tags and "us-fed" not in tags          # "rate hike" beside a sure RBI match is the RBI's, not the Fed's


def test_the_rules_version_moves_with_any_rule():
    v = I.rules_version()
    assert v.startswith(T.VERSION + ":") and len(v.split(":")[1]) == 10
    old = T.SHOW_MIN
    try:
        T.SHOW_MIN = 0.61
        assert I.rules_version() != v
    finally:
        T.SHOW_MIN = old
    assert I.rules_version() == v


def test_every_line_of_the_rules_and_the_card_passes_the_wording_check():
    lines = list(T.METHOD_LABEL.values()) + [IA.TITLE, IA.NO_LINK, IA.NO_LINK_WHY, IA.PENDING_WHY, IA.SIGN_IN_NOTE, IA.COMPANIES_NOTE,
                                              *IA.CAVEATS, *IA.STRENGTH.values()]
    assert [s for s in lines if wording(s)] == []
    for w in ("buy", "sell", "hold", "target", "accumulate", "avoid"):
        assert all(f" {w} " not in f" {s.lower()} " for s in lines), w


def test_gkg_tags_keep_only_the_drivers_themes():
    r = gdelt.Row(at=NOW, domain="example.org", url="https://example.org/a", title="t", lang="en", tone=None,
                  themes=Counter({"ECON_OILPRICE": 3, "TAX_FNCACT_PRESIDENT": 7, "ECON_INFLATION": 0}), where=frozenset({"IN", "US", "CH"}))
    assert media.gkg_tags(r) == {"themes": {"ECON_OILPRICE": 3}, "where": ["CH", "IN", "US"]}
    assert media.gkg_tags(gdelt.Row(at=NOW, domain="d", url="https://d/x", title="t", lang="en", tone=None)) == {}


def test_the_report_of_a_stored_item():
    r = I.report_of({"title": "Oil prices climb", "language": "en", "source_id": "et-markets", "country": "IN", "ents": ["cmd:crude"],
                     "extra": '{"via": "gdelt", "themes": {"ECON_OILPRICE": 3, "bad": "x"}, "where": ["IN", 4]}'})
    assert r.india and r.entities == ("cmd:crude",) and r.themes == {"ECON_OILPRICE": 3} and r.where == ("IN",)
    assert I.report_of({"title": "x", "extra": "not json"}).themes == {}


def test_the_job_is_declared_bounded_and_light():
    job = registry.by_name({})["world-tag"]
    assert job.args[0] == "refresh-world-tag" and job.interval_min == 10 and job.weight_mb == 170 and job.cls == "light"   # #899: declared at the gate's measured figure (tests/fixtures/jobs_weights_899.json)
    minutes = float(job.args[job.args.index("--max-minutes") + 1])
    assert job.max_runtime_min - minutes >= 3
    assert registry.LIMIT_POLICY["world-tag"].startswith("deadline:")
    assert "world_tags" in job.owns
    doc = (Path(__file__).parents[2] / "docs" / "JOBS.md").read_text(encoding="utf-8")
    assert sum(1 for line in doc.splitlines() if line.startswith("| world-tag (")) == 1
    from finlit.jobs import freshness
    assert '"world_tags"' in Path(freshness.__file__).read_text(encoding="utf-8")


def test_the_route_is_named_in_the_module_docstring():
    paths = [r.path for r in IA.router.routes]
    assert paths == ["/api/world/stories/{story_id}/impact"]
    assert "/api/world/stories/{id}/impact" in IA.__doc__


def test_the_card_without_a_database():
    lib = {"drivers": [{"code": "crude-oil", "name": "Crude oil", "familyLabel": "Commodities", "move": "crude oil prices rise",
                        "moveLine": "When crude oil prices rise", "channels": [
                            {"code": "input-cost", "name": "Input costs", "line": "Raw materials", "mechanismLabel": "Costs", "rules": [
                                {"level": "basic_industry", "levelLabel": "Basic industry", "name": "Paints", "sector": "Consumer Durables",
                                 "effect": "headwind", "effectLabel": "Headwind", "strength": "strong", "strengthLabel": "Direct link",
                                 "line": "When crude oil prices rise, companies in Paints tend to face higher raw-material costs.", "why": "w",
                                 "caveat": "c", "pulse": None, "companies": 4}]}],
                        "companies": [{"symbol": "X", "line": "a company note"}]}],
           "reverseNote": C.REVERSE_NOTE, "disclaimer": C.DISCLAIMER, "labels": {}, "asOf": NOW.isoformat()}
    rows = [{"driver": "crude-oil", "method": "keyword", "methods": ["keyword", "entity"], "terms": ["oil prices"], "entities": ["cmd:crude"],
             "themes": [], "providers": [], "score": 0.85, "items": 2},
            {"driver": "gold", "method": "keyword", "methods": ["keyword"], "terms": ["gold"], "entities": [], "themes": [], "providers": [],
             "score": 0.65, "items": 1},                       # not in this library: left out
            {"driver": "crude-oil-weak", "method": "keyword", "methods": [], "terms": [], "entities": [], "themes": [], "providers": [],
             "score": 0.4, "items": 1}]
    story = {"id": 7, "tagged_at": NOW, "tagged_rules": "r1"}
    out = IA.build(story, rows, lib, {"cmd:crude": "Crude oil"}, {}, {}, signed_in=False)
    assert out["state"] == "linked" and out["noLink"] is None and len(out["drivers"]) == 1
    d = out["drivers"][0]
    assert d["href"] == "/world/drivers/crude-oil" and d["match"] == "strong" and d["sectors"] == ["Consumer Durables"]
    assert [b["line"] for b in d["because"]] == ["Words in the headlines: “oil prices”", "Names in the reports: Crude oil"]
    rule = d["channels"][0]["rules"][0]
    assert rule["companies"] == 4 and "companyList" not in rule and out["companiesNote"] == IA.SIGN_IN_NOTE
    assert "companies" not in d and "a company note" not in json.dumps(out)              # never a company-level direction
    assert out["asOf"] == {"taggedAt": NOW.isoformat(), "rules": "r1", "library": NOW.isoformat()}
    signed = IA.build(story, rows, lib, {}, {}, {"basic_industry|Paints": [{"symbol": "ZZ", "name": "Z", "href": "/stocks/ZZ"}]}, signed_in=True)
    assert signed["drivers"][0]["channels"][0]["rules"][0]["companyList"][0]["symbol"] == "ZZ" and signed["companiesNote"] == IA.COMPANIES_NOTE
    none = IA.build(story, [], lib, {}, {}, {}, signed_in=False)
    assert none["state"] == "none" and none["noLink"]["title"] == "No India link found" and none["drivers"] == []
    pending = IA.build({"id": 8, "tagged_at": None}, [], lib, {}, {}, {}, signed_in=False)
    assert pending["state"] == "pending" and pending["noLink"]["why"] == IA.PENDING_WHY
    assert [s for s in IA.lines(out) + IA.lines(none) if wording(s)] == []


# ------------------------------------------------------------------------------------------------ the database: the job
ENTS = [("cmd:crude", "commodity", "Crude oil"), ("cmd:palm-oil", "commodity", "Palm oil"), ("cty:IN", "country", "India")]

# key: (minutes before NOW, source, outlet, title, kind, names, language, tip, country, extra)
STORIES = {
    "crude": [(60, "et-markets", "The Economic Times", "Brent crude jumps 4% as OPEC+ extends output cuts", "media", ("cmd:crude",), "en", False, "IN", {}),
              (50, "eia-today-in-energy", None, "U.S. crude oil inventories fell last week", "official", (), "en", False, "US", {})],
    "palm": [(55, "mint-markets", "Mint", "Malaysian crude palm oil futures rise on strong export demand", "media", ("cmd:palm-oil",), "en", False, "IN", {})],
    "theme": [(45, "gdelt-gkg-translingual", "Dainik Bhaskar", "तेल की कीमतें बढ़ीं", "media", (), "hi", False, None,
               {"via": "gdelt", "themes": {"ECON_OILPRICE": 4}, "where": ["IN"]})],
    "none": [(40, "bbc-world", "BBC News", "Local cricket club elects a new captain", "media", (), "en", False, None, {})],
    "tip": [(35, "mint-markets", "Mint", "Buy ONGC as crude oil prices rise; target Rs 300", "media", ("cmd:crude",), "en", True, "IN", {})],
}


async def _clean(store):
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM news_items WHERE published_at BETWEEN '2033-03-01' AND '2033-03-31'")
        await conn.execute("DELETE FROM news_stories WHERE first_seen BETWEEN '2033-03-01' AND '2033-03-31'")
        await conn.execute("DELETE FROM company_classification WHERE symbol LIKE 'ZZ592%'")
        await conn.execute("DELETE FROM listing_quotes WHERE symbol LIKE 'ZZ592%'")


async def _seed(store, keys=tuple(STORIES), tag=""):
    await register.sync(store.pool)
    await E.sync_seed(store.pool)                     # Part 2's drivers (world_drivers), which the tagger reads
    out = {}
    async with store.pool.acquire() as conn:
        await conn.executemany("INSERT INTO entities (id, kind, name, source) VALUES ($1, $2, $3, 'test') ON CONFLICT (id) DO NOTHING", ENTS)
        for key in keys:
            items = []
            for mins, sid, outlet, title, kind, names, lang, tip, country, extra in STORIES[key]:
                at = NOW - timedelta(minutes=mins)
                url = f"https://example.org/t592-{key}{tag}-{mins}"
                iid = await conn.fetchval(
                    "INSERT INTO news_items (source_id, dedup_hash, dedup_key, url, title, title_simhash, published_at, fetched_at, language, kind, "
                    "tip_flag, outlet, country, extra) VALUES ($1, $2, $3, $3, $4, $5, $6, $6, $7, $8, $9, $10, $11, $12::jsonb) RETURNING id",
                    sid, wire.digest(url), url, title, wire.simhash(title), at, lang, kind, tip, outlet, country, json.dumps(extra))
                await conn.executemany("INSERT INTO news_item_entities (item_id, entity_id, method, confidence) VALUES ($1, $2, 'exact', 1)",
                                       [(iid, e) for e in names])
                items.append((iid, at))
            first = min(a for _, a in items)
            sid_ = await conn.fetchval("INSERT INTO news_stories (title, first_seen, last_seen, lead_item, outlets, status) VALUES ($1, $2, $3, $4, $5, "
                                       "'open') RETURNING id", STORIES[key][0][3], first, max(a for _, a in items), items[0][0], len(items))
            await conn.execute("UPDATE news_items SET story_id = $1 WHERE id = ANY($2::bigint[])", sid_, [i for i, _ in items])
            out[key] = sid_
    return out


async def _rows(store, sid):
    async with store.pool.acquire() as conn:
        return {r["driver"]: dict(r) for r in await conn.fetch("SELECT * FROM story_drivers WHERE story_id = $1", sid)}


@pytest.mark.asyncio
async def test_the_job_reads_new_and_changed_stories_only(store):  # noqa: F811
    await _clean(store)
    ids = await _seed(store)
    try:
        r = await I.run(store, now=NOW)
        assert r["status"] == "ok" and r["stories"] == 5 and r["left"] == 0 and not r["stopped"] and r["ruleVersion"] == I.rules_version()
        crude = await _rows(store, ids["crude"])
        assert {"crude-oil", "opec"} <= set(crude)
        c = crude["crude-oil"]
        assert c["score"] >= T.SHOW_MIN and set(c["methods"]) >= {"keyword", "provider"} and c["items"] == 2
        assert "crude" in " ".join(c["terms"]) and c["providers"] == ["eia-today-in-energy"] and c["story_version"] == 1
        palm = await _rows(store, ids["palm"])
        assert "palm-oil" in palm and "crude-oil" not in palm                       # crude palm oil is not crude oil
        theme = await _rows(store, ids["theme"])
        assert theme["crude-oil"]["method"] == "gdelt-theme" and theme["crude-oil"]["themes"] == ["ECON_OILPRICE"]
        assert theme["crude-oil"]["score"] < T.SHOW_MIN                             # themes alone are stored, not shown
        assert await _rows(store, ids["none"]) == {}
        assert await _rows(store, ids["tip"]) == {}                                 # a tip is never read
        async with store.pool.acquire() as conn:
            assert await conn.fetchval("SELECT count(*) FROM news_stories WHERE id = ANY($1::bigint[]) AND tagged_at = $2", list(ids.values()), NOW) == 5
            assert await conn.fetchval("SELECT value FROM world_meta WHERE key = $1", I.RUN_META) == NOW.isoformat()
        # nothing changed: nothing is read again
        assert (await I.run(store, now=NOW))["stories"] == 0
        # a story that grew is read again; so is one read by older rules
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE news_stories SET version = version + 1 WHERE id = $1", ids["none"])
            await conn.execute("UPDATE news_stories SET tagged_rules = 'old' WHERE id = $1", ids["palm"])
        assert (await I.run(store, now=NOW))["stories"] == 2
        # outside the window: never read
        assert (await I.run(store, now=NOW + timedelta(days=I.WINDOW_D + 1)))["stories"] == 0
    finally:
        await _clean(store)


@pytest.mark.asyncio
async def test_the_job_is_bounded(store):  # noqa: F811
    await _clean(store)
    await _seed(store)
    try:
        r = await I.run(store, now=NOW, limit=2)
        assert r["stories"] == 2 and r["left"] == 3                                  # at most `limit` a run; the rest next run
        r = await I.run(store, now=NOW, max_minutes=0)
        assert r["stopped"] and r["stories"] == 0 and r["left"] == 3                 # no batch is started after the deadline
        assert (await I.run(store, now=NOW))["stories"] == 3
    finally:
        await _clean(store)


# ------------------------------------------------------------------------------------------------ the database: the route
async def _mfa_admin(app, email):  # noqa: F811
    c = await make_admin(app, email)
    secret = (await c.post("/api/me/mfa/setup")).json()["secret"]
    assert (await c.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    return c


async def _desk(app, on: bool):
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ('world_desk', $1) ON CONFLICT (name) DO UPDATE SET enabled = $1", on)
    wapi._flag["at"] = 0.0


def _all_lines(card):
    return IA.lines(card) + [b["line"] for d in card["drivers"] for b in d["because"]]


@pytest.mark.asyncio
async def test_the_route(app, anon):  # noqa: F811
    store = app.state.store
    await _clean(store)
    await C.sync_seed(store.pool)
    await CA.forget(store)
    ids = await _seed(store)
    async with store.pool.acquire() as conn:
        rows = [(f"ZZ592P{i}", "Consumer Discretionary", "Consumer Durables", "Consumer Durables", "Paints") for i in range(3)]
        await conn.executemany("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                               "VALUES ($1, $2, $3, $4, $5, 'test', 1)", rows)
        await conn.executemany("INSERT INTO listing_quotes (symbol, market_cap) VALUES ($1, $2)", [("ZZ592P0", 10.0), ("ZZ592P2", 900000000.0)])
    await I.run(store, now=NOW)
    await _desk(app, False)
    member = await signed_in(app, "world-impact-member@example.com")
    try:
        path = f"/api/world/stories/{ids['crude']}/impact"
        for c in (anon, member):                                                       # closed to members until the desk opens
            r = await c.get(path)
            assert r.status_code == 403 and r.json()["detail"]["status"] == "desk_closed"
        admin = await _mfa_admin(app, "world-impact-admin@example.com")
        r = await admin.get(path)
        assert r.status_code == 200 and r.headers["cache-control"] == "private, no-store" and "Cookie" in r.headers["vary"]
        card = r.json()
        assert card["title"] == "How this reaches India" and card["state"] == "linked" and card["signedIn"]
        codes = [d["code"] for d in card["drivers"]]
        assert codes[0] == "crude-oil" and len(codes) <= IA.MAX_DRIVERS
        crude = card["drivers"][0]
        assert crude["href"] == "/world/drivers/crude-oil" and crude["moveLine"].startswith("When ")
        labels = {b["method"] for b in crude["because"]}
        assert {"keyword", "provider"} <= labels
        prov = next(b for b in crude["because"] if b["method"] == "provider")
        assert prov["items"] and "eia" not in prov["items"][0]                       # the publisher's name, not its register id
        paints = next(x for c in crude["channels"] for x in c["rules"] if x["name"] == "Paints")
        assert paints["line"].startswith(crude["moveLine"]) and paints["effect"] in ("tailwind", "headwind", "mixed")   # an editor may reword the move
        zz = [x["symbol"] for x in paints["companyList"] if x["symbol"].startswith("ZZ592")]
        assert zz[0] == "ZZ592P2" and paints["companyList"][0]["href"].startswith("/stocks/")   # the largest by market value first
        assert card["caveats"] and card["disclaimer"].endswith("not investment advice.") and card["asOf"]["taggedAt"] == NOW.isoformat()
        assert [s for s in _all_lines(card) if wording(s)] == []
        body = r.text
        assert "tailwind for" not in body.lower() and '"companies":[{' not in body   # never a company note
        # the desk opens: visitors see the card with counts, members with the names
        await _desk(app, True)
        r = await anon.get(path)
        assert r.status_code == 200 and r.headers["cache-control"] == "private, max-age=60"
        v = r.json()
        assert not v["signedIn"] and v["companiesNote"] == IA.SIGN_IN_NOTE
        assert all("companyList" not in x for d in v["drivers"] for c in d["channels"] for x in c["rules"])
        m = (await member.get(path)).json()
        assert m["signedIn"] and any(x.get("companyList") for d in m["drivers"] for c in d["channels"] for x in c["rules"])
        # nothing matched: said plainly, with the reason
        n = (await anon.get(f"/api/world/stories/{ids['none']}/impact")).json()
        assert n["state"] == "none" and n["drivers"] == [] and n["noLink"]["title"] == "No India link found" and n["noLink"]["why"]
        t = (await anon.get(f"/api/world/stories/{ids['theme']}/impact")).json()
        assert t["state"] == "none"                                                    # a theme alone is below the card's bar
        # a held-back tip, an unknown story, a bad id
        assert (await anon.get(f"/api/world/stories/{ids['tip']}/impact")).status_code == 404
        assert (await anon.get("/api/world/stories/999999999/impact")).status_code == 404
        assert (await anon.get("/api/world/stories/0/impact")).status_code == 404
        # a story not read yet says so; the next run of the job moves the cache on
        more = await _seed(store, ("palm",), tag="-again")
        p = (await anon.get(f"/api/world/stories/{more['palm']}/impact")).json()
        assert p["state"] == "pending" and p["noLink"]["why"] == IA.PENDING_WHY
        await I.run(store, now=NOW)
        p = (await anon.get(f"/api/world/stories/{more['palm']}/impact")).json()
        assert p["state"] == "linked" and [d["code"] for d in p["drivers"]][0] == "palm-oil"
    finally:
        await _desk(app, False)
        await _clean(store)
