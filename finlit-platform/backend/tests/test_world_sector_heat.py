"""Global Desk Part 17 (docs/WORLD.md D93-D96, task #642): sector heat from world events and the analog explorer.

The heat computation on planted inputs (a snapshot of the grid for one driver, both windows, empty data, the factor part, Part 14a's weight,
the crosswalk, Sector Pulse's breadth with its reasons, the taxonomy's order never moved by a figure); the route (empty data, one driver, the
7-day window, the world_desk switch's desk_closed, the Gold and Platinum gate, the cache and its retirement by the tag job); the desk's new
tagged and reach filters, which open exactly a cell's stories; the analog explorer's additions to /api/world/analogs; the page register (SEO
and FinLit AI); and the wording of every line FinLit writes on the page, through Part 0's checker, with no ranking or causal words."""
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from finlit import seo, wording
from finlit.ask import site_pages as SP
from finlit.world import analogs_api as AA
from finlit.world import api as wapi
from finlit.world import channel_data as CD
from finlit.world import channels as C
from finlit.world import channels_api as CA
from finlit.world import desk
from finlit.world import impact as I
from finlit.world import register, wire
from finlit.world import sector_heat as H
from finlit.world import sector_heat_api as HA
from finlit.world.offload import factors as F
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, store  # noqa: F401  (fixtures)

ROOT = Path(__file__).resolve().parents[2]
SNAP = Path(__file__).parent / "fixtures" / "world" / "sector_heat_642.json"
NOW = datetime(2026, 12, 10, 6, 0, tzinfo=timezone.utc)
PAINTS = C.find("basic_industry", "Paints")["code"]           # IN020201015, in NSE's Consumer Durables sector (IN0202)
CAUSAL = ("because", "caused", "causes", "due to", "drives", "driven", "driver of", "impact", "effect", "leads to", "results in", "sensitiv",
          "responds", "response", "reacts", "explains", "will move", "forecast of", "predict")
RANKING = ("most impacted", "most affected", "best placed", "best-placed", "worst placed", "winners", "losers", "top sectors", "biggest gain",
           "expected gain", "expected return", "outperform", "underperform", "rank", "favour", "favor")


def rule(code, name, strength, level="Industry", line=None):
    return {"code": code, "levelLabel": level, "name": name, "strength": strength, "strengthLabel": C.STRENGTH_LABEL[strength],
            "line": line or f"When crude oil prices rise, companies in {name} tend to pay more for raw materials.", "pulse": None}


def library(*extra):
    crude = {"code": "crude-oil", "name": "Crude oil", "familyLabel": "Energy", "moveLine": "When crude oil prices rise",
             "channels": [{"name": "Input cost", "mechanismLabel": "Input cost", "line": "What a business pays for raw materials, fuel and power.",
                           "rules": [rule(PAINTS, "Paints", "strong", "Basic industry"), rule("IN0301", "Oil, Gas & Consumable Fuels", "moderate", "Sector")]}]}
    gold = {"code": "gold", "name": "Gold", "familyLabel": "Commodities", "moveLine": "When the gold price rises",
            "channels": [{"name": "Collateral value", "mechanismLabel": "Balance sheet", "line": "What a lender's gold collateral is worth.",
                          "rules": [rule("IN0501", "Financial Services", "weak", "Sector", "When the gold price rises, gold lenders tend to lend more per gram.")]}]}
    return {"drivers": [crude, gold, *extra], "reverseNote": C.REVERSE_NOTE, "asOf": NOW.isoformat()}


def story(i, imp, hours_ago, tags, sectors=()):
    return {"id": i, "title": f"Story {i}", "lead": {"outlet": "Example Times"}, "outlets": 3, "lastSeen": (NOW - timedelta(hours=hours_ago)).isoformat(),
            "lastSeenText": "", "importance": {"score": imp, "level": "medium", "label": "Medium"}, "sectors": [{"code": c} for c in sectors],
            "tagged": [{"code": d, "score": s} for d, s in tags]}


STORIES = [story(1, 60.0, 2, [("crude-oil", 0.9)], ["IN0202"]), story(2, 40.0, 30, [("crude-oil", 0.8)])]
MOVE = {"label": "Brent crude (spot)", "unit": "per cent", "source": "test", "move": 6.0, "usual": 2.0, "size": 3.0, "from": "2026-12-08",
        "to": "2026-12-09", "fresh": True, "why": None}
BETAS = {("paints", "brent"): {"status": "ok", "beta": -0.3, "t": -3.1, "n": 240}, ("oil_marketing", "brent"): {"status": "ok", "beta": 0.1, "t": 1.2, "n": 240}}
CROSS = {"IN0202": {"code": "paints", "name": "Paints", "share": 0.4}, "IN0301": {"code": "oil_marketing", "name": "Oil marketing", "share": 0.6}}
PULSE = {"rows": {"consumerdurables": {"name": "Consumer Durables", "slug": "consumer-durables", "state": "Confirmed", "date": "2026-12-09",
                                       "stocks_counted": 40, "breadth": {"above_20": 61.3}}},
         "tooFew": {"telecommunication": 5}, "date": "2026-12-09", "why": None}


def grid(window, stories=STORIES, moves=None, lib=None, betas=BETAS, cross=CROSS, pulse=PULSE):
    return H.compute(window, NOW, H.nse_sectors(), lib or library(), stories, {"brent": MOVE} if moves is None else moves,
                     betas, cross, pulse)


def cell(out, sector, driver):
    row = next(r for r in out["rows"] if r["code"] == sector)
    return row["cells"][[c["code"] for c in out["columns"]].index(driver)]


def projection(out):
    """What the snapshot keeps: every column and every linked cell's figures (the lines are checked separately)."""
    return {"window": out["window"], "columns": [{k: c[k] for k in ("code", "stories", "sectorsReached", "active")} for c in out["columns"]],
            "rows": [r["code"] for r in out["rows"]],
            "cells": {f"{r['code']}|{c['driver']}": {"intensity": c["intensity"], "step": c["step"], "coverage": c["coverage"]["part"],
                                                     "stories": c["coverage"]["stories"], "named": c["coverage"]["named"], "factor": c["factor"]["part"],
                                                     "weight": c["factor"]["weight"], "desk": c["deskHref"], "storyIds": c["storyIds"]}
                      for r in out["rows"] for c in r["cells"] if c["linked"]},
            "counts": out["counts"]}


# ------------------------------------------------------------------------------------------------ the computation
def test_one_driver_in_both_windows_matches_the_snapshot_and_the_arithmetic():
    d, w = grid("24h"), grid("7d")
    snap = json.loads(SNAP.read_text())
    assert projection(d) == snap["24h"] and projection(w) == snap["7d"]
    c = cell(d, "IN0202", "crude-oil")             # story 1 only: 0.60 x 0.9 x 1 (direct) x 1.5 (names the sector) = 0.81
    assert c["coverage"]["weight"] == 0.81 and c["coverage"]["part"] == round(70 * (1 - 2.718281828459045 ** -0.81), 1)
    assert c["factor"]["part"] == 30.0 and c["factor"]["weight"] == 1.0 and c["intensity"] == 69 and c["step"] == 4
    o = cell(d, "IN0301", "crude-oil")             # clear link 0.75, no name; Part 14a's t of 1.2 counts at half
    assert o["coverage"]["weight"] == 0.405 and o["factor"]["part"] == 15.0 and o["intensity"] == 38 and o["step"] == 2
    assert c["deskHref"] == "/world?tagged=crude-oil&reach=IN0202&hours=24" and c["storyIds"] == [1]
    c7 = cell(w, "IN0202", "crude-oil")             # story 2 joins in 7 days; K is 3 there
    assert c7["coverage"]["stories"] == 2 and c7["coverage"]["weight"] == round(0.81 + 0.32, 3) and c7["deskHref"].endswith("&hours=72")
    assert c7["storyIds"] == [1, 2]                 # the desk's order: importance first
    assert [x["code"] for x in d["columns"]] == ["crude-oil"]          # gold has no story and no move: not active
    assert not cell(d, "IN0101", "crude-oil")["linked"] and cell(d, "IN0101", "crude-oil")["why"] == H.NO_RULE


def test_empty_data_says_so_and_keeps_every_sector_with_its_breadth():
    out = grid("24h", stories=[], moves={})
    assert out["columns"] == [] and out["empty"] == H.NO_DRIVERS["24h"] and out["counts"]["cells"] == 0
    assert [r["code"] for r in out["rows"]] == [s["code"] for s in H.nse_sectors()] and len(out["rows"]) == 22
    assert all(r["cells"] == [] for r in out["rows"])
    assert grid("7d", stories=[], moves={})["empty"] == H.NO_DRIVERS["7d"]
    assert projection(out) == json.loads(SNAP.read_text())["empty"]


def test_rows_follow_nse_and_columns_the_library_never_a_figure():
    many = [story(10 + i, 90.0, 1, [("gold", 0.95)], ["IN0501"]) for i in range(6)]
    out = grid("24h", stories=STORIES + many)
    assert [c["code"] for c in out["columns"]] == ["crude-oil", "gold"]   # gold's cells are far hotter, yet crude oil stays first (library order)
    assert cell(out, "IN0501", "gold")["coverage"]["part"] > cell(out, "IN0202", "crude-oil")["coverage"]["part"] + 20
    codes = [r["code"] for r in out["rows"]]
    assert codes == sorted(codes) and codes[0] == "IN0101" and codes[-1] == "IN1201"
    assert out["rows"][0]["macro"] == "Commodities"


def test_a_driver_with_only_a_large_fresh_move_is_active_and_its_cells_carry_only_the_factor_part():
    out = grid("24h", stories=[], moves={"brent": MOVE})
    assert [c["code"] for c in out["columns"]] == ["crude-oil"] and out["columns"][0]["active"] == "move"
    c = cell(out, "IN0202", "crude-oil")
    assert c["coverage"]["part"] == 0 and c["factor"]["part"] == 30.0 and c["intensity"] == 30
    small = grid("24h", stories=[], moves={"brent": {**MOVE, "size": 1.2}})
    assert small["columns"] == []                    # below 1.5 times the usual move, with no story, the driver is not active


def test_the_factor_part_needs_a_fresh_move_a_figure_and_a_crosswalk():
    stale = grid("24h", moves={"brent": {**MOVE, "fresh": False, "why": "The newest figure is from 1 Dec 2026, older than the window."}})
    assert cell(stale, "IN0202", "crude-oil")["factor"]["part"] == 0 and "older than the window" in cell(stale, "IN0202", "crude-oil")["factor"]["why"]
    nob = grid("24h", betas={})
    assert cell(nob, "IN0202", "crude-oil")["factor"]["part"] == 0 and "No 250-session figure" in cell(nob, "IN0202", "crude-oil")["factor"]["why"]
    small = grid("24h", betas={("paints", "brent"): {"status": "n_too_small", "t": None, "n": 80}})
    assert cell(small, "IN0202", "crude-oil")["factor"]["why"].startswith("N too small")
    nocw = grid("24h", cross={})
    assert cell(nocw, "IN0202", "crude-oil")["factor"]["part"] == 0 and "No FinLit sector" in cell(nocw, "IN0202", "crude-oil")["factor"]["why"]
    nofactor = grid("24h", stories=[story(3, 50.0, 1, [("gold", 0.9)])])
    g = cell(nofactor, "IN0501", "gold")
    assert g["factor"]["part"] == 0 and g["factor"]["why"].startswith("FinLit holds no figures of this driver's market series")


def test_factor_move_measures_the_window_against_the_usual_move():
    start = date(2025, 11, 1)
    pts = [[start + timedelta(days=i), 4.0 + (0.1 if i % 2 else 0.0)] for i in range(400)]
    last = pts[-1][0]
    pts.append([last + timedelta(days=1), pts[-1][1] + 0.3])            # one jump of 0.30 points after daily moves of 0.10
    m = H.factor_move(pts, "diff", "24h", last + timedelta(days=1))
    assert m["usual"] == 0.1 and m["move"] == 0.3 and m["size"] == 3.0 and m["fresh"] and m["why"] is None and m["unit"] == "percentage points"
    w = H.factor_move(pts, "diff", "7d", last + timedelta(days=1))
    assert w["from"] == (last + timedelta(days=1) - timedelta(days=7)).isoformat() and w["size"] is not None
    old = H.factor_move(pts, "diff", "24h", last + timedelta(days=12))
    assert not old["fresh"] and "older than the window" in old["why"] and old["size"] == 3.0
    few = H.factor_move(pts[:5], "diff", "24h", pts[4][0])
    assert few["size"] is None and few["why"].startswith("Fewer than")
    assert H.factor_move([], "logret", "24h", last)["why"].startswith("FinLit holds too few")
    lg = H.factor_move([[last, 100.0], [last + timedelta(days=1), 101.0]], "logret", "24h", last + timedelta(days=1))
    assert abs(lg["move"] - 0.995) < 0.001 and lg["unit"] == "per cent"


def test_beta_weight_and_the_crosswalk():
    assert H.beta_weight({"status": "ok", "t": 2.5, "n": 240})[0] == 1.0
    assert H.beta_weight({"status": "ok", "t": -1.0, "n": 240})[0] == 0.5
    assert H.beta_weight({"status": "n_too_small", "t": None, "n": 90})[0] == 0.0 and H.beta_weight(None)[0] == 0.0
    cw = H.crosswalk_of([{"nse": "Consumer Durables", "code": "consumer_durables", "name": "Consumer durables", "n": 30},
                         {"nse": "Consumer Durables", "code": "paints", "name": "Paints", "n": 8},
                         {"nse": "Not an NSE sector", "code": "x", "name": "X", "n": 99}])
    assert cw == {"IN0202": {"code": "consumer_durables", "name": "Consumer durables", "n": 30, "total": 38, "share": 0.79}}


def test_sector_pulse_breadth_beside_each_row_or_a_dash_with_the_reason():
    out = grid("24h")
    by = {r["code"]: r["breadth"] for r in out["rows"]}
    assert by["IN0202"]["value"] == 61.3 and by["IN0202"]["href"] == "/sectors/consumer-durables?show=sectors" and by["IN0202"]["counted"] == 40
    assert by["IN1001"]["value"] is None and "only 5 stocks" in by["IN1001"]["why"] and by["IN1001"]["note"] == "Only 5 stocks"
    assert by["IN0101"]["value"] is None and by["IN0101"]["why"].startswith("Sector Pulse has no group") and by["IN0101"]["note"] == "No Pulse group"
    assert all(b["value"] is not None or (b["why"] and b["note"]) for b in by.values())     # every blank has its reason and a few words of it
    gone = grid("24h", pulse={"why": "Sector data is not loaded yet: the nightly run has not finished."})
    assert all(r["breadth"] == {"value": None, "why": "Sector data is not loaded yet: the nightly run has not finished.", "note": "Not loaded yet"} for r in gone["rows"])


def test_the_driver_factor_map_follows_the_driver_cards():
    for code, card in CD.DRIVER_NOTES.items():
        if card.get("series"):
            assert H.DRIVER_FACTOR.get(code) == card["series"], code
    assert all(f in F.FACTORS for f in H.DRIVER_FACTOR.values())
    assert set(AA.TRIGGER_DRIVER) == {t.factor for t in AA.A.TRIGGERS.values()}
    assert all(d in CD.DRIVER_NOTES for d in AA.TRIGGER_DRIVER.values())


def test_the_desk_reads_the_cells_link_and_drops_anything_else():
    f = desk.parse(tagged="crude-oil,Bad Code!,gold", reach="in0202,IN0301,nope")
    assert f.tagged == ("crude-oil", "gold") and f.reach == ("IN0202", "IN0301")
    s = {"tabs": ["world"], "lastSeen": NOW.isoformat(), "outlets": 2, "markets": [], "corporate": [], "countries": [], "outletNames": [],
         "drivers": [], "sectors": [], "importance": {"level": "medium"}, "official": False, "languages": ["en"],
         "tagged": [{"code": "crude-oil"}], "reach": [{"code": "IN0202"}]}
    assert desk.matches(s, desk.parse(tagged="crude-oil", reach="IN0202"), NOW, {})
    assert not desk.matches(s, desk.parse(tagged="gold"), NOW, {}) and not desk.matches(s, desk.parse(reach="IN0501"), NOW, {})
    assert desk.matches(s, desk.parse(tagged="gold"), NOW, {}, skip="tagged")
    assert desk.BASE_KEY.endswith(":v3:")                                      # v3 (task #646): each story carries the market gate's decision
    assert not desk.matches({**s, "market": {"kept": False}}, desk.parse(tagged="crude-oil"), NOW, {})   # a story the gate drops never shows


# ------------------------------------------------------------------------------------------------ the words
def _ts_strings(path):
    """The words a page file writes: string literals and template text on one line (the ${...} parts left out), and JSX text between tags."""
    src = re.sub(r"^\s*//.*$", "", path.read_text(), flags=re.M)
    out = re.findall(r'"((?:[^"\\\n]|\\.){12,})"', src)
    out += [re.sub(r"\$\{[^}]*\}", " ", t) for t in re.findall(r"`((?:[^`\\\n]|\\.){12,})`", src)]
    out += [t.strip() for t in re.findall(r">([^<>{}\n]{12,})<", src)]
    return [s for s in out if " " in s and not s.startswith(("/", "wsh-", "http", "./", "../"))]


def test_every_line_finlit_writes_describes_never_advises_and_never_ranks():
    out = grid("24h")
    texts = H.lines(out) + list(H.WINDOWS[w]["label"] for w in H.WINDOWS) + [HA.PLAN_DETAIL, H.NO_RULE] + list(H.NO_DRIVERS.values())
    texts += [AA.coverage_beside.__doc__ or ""]
    for f in ("frontend/src/lib/worldSectors.ts", "frontend/src/pages/WorldSectors.tsx"):
        texts += _ts_strings(ROOT / f)
    assert len(texts) > 40
    for t in texts:
        assert not wording.problems(t), (wording.problems(t), t)
        low = t.lower()
        assert not [w for w in RANKING if re.search(rf"\b{re.escape(w)}", low)], t
        assert not [w for w in CAUSAL if w in low], t
    assert out["label"] == "Exposure map, not a forecast" and out["disclaimer"].endswith("Information only, not investment advice.")
    assert any("not which way" in x or "no direction" in x for x in out["legend"] + [out["line"]])


def test_the_page_is_private_until_the_desk_opens_and_finlit_ai_reads_it():
    assert seo.is_private("world/sectors")
    page = next(p for p in SP.PAGES if p.key == "world_sectors")
    assert page.link == "/world/sectors" and {r.route for r in page.reads} >= {"/api/world/sector-heat", "/api/world/analogs"}
    assert SP.page_for_path("/world/sectors")[0].key == "world_sectors"
    assert SP.page_for_path("/world")[0].key == "world_desk"


# ------------------------------------------------------------------------------------------------ the route
async def _desk(app, on):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ('world_desk', $1) ON CONFLICT (name) DO UPDATE SET enabled = $1", on)
    wapi._flag["at"] = 0.0


async def _admin(app, email):  # noqa: F811
    from finlit.auth import crypto
    import time
    c = await make_admin(app, email)
    secret = (await c.post("/api/me/mfa/setup")).json()["secret"]
    assert (await c.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    return c


RT = datetime(2033, 4, 20, 6, 0, tzinfo=timezone.utc)      # the route tests' clock: far from every other test's stories


async def _clean(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM news_items WHERE published_at BETWEEN '2033-04-01' AND '2033-04-30'")
        await conn.execute("DELETE FROM news_stories WHERE first_seen BETWEEN '2033-04-01' AND '2033-04-30'")


async def _seed(store):  # noqa: F811
    """Two stories: crude oil 2 hours before the clock (Economic Times, naming an Indian paint company's sector), crude oil 3 days before."""
    await register.sync(store.pool)
    await C.sync_seed(store.pool)
    await CA.forget(store)
    out = {}
    async with store.pool.acquire() as conn:
        for key, hours, title in (("new", 2, "Brent crude jumps 4% as OPEC+ extends output cuts"), ("old", 72, "Oil prices climb on supply worries")):
            at = RT - timedelta(hours=hours)
            url = f"https://example.org/t642-{key}"
            iid = await conn.fetchval(
                "INSERT INTO news_items (source_id, dedup_hash, dedup_key, url, title, title_simhash, published_at, fetched_at, language, kind, tip_flag, "
                "outlet, country) VALUES ('et-markets', $1, $2, $2, $3, $4, $5, $5, 'en', 'media', false, 'The Economic Times', 'IN') RETURNING id",
                wire.digest(url), url, title, wire.simhash(title), at)
            sid = await conn.fetchval("INSERT INTO news_stories (title, first_seen, last_seen, lead_item, outlets, status) VALUES ($1, $2, $2, $3, 1, 'open') "
                                      "RETURNING id", title, at, iid)
            await conn.execute("UPDATE news_items SET story_id = $1 WHERE id = $2", sid, iid)
            await conn.execute("INSERT INTO story_drivers (story_id, driver, method, methods, terms, score, items, rule_version, story_version) "
                               "VALUES ($1, 'crude-oil', 'keyword', '{keyword}', '{brent crude}', 0.9, 1, 'test', 1)", sid)
            await conn.execute("UPDATE news_stories SET tagged_at = $2, tagged_version = version, tagged_rules = 'test' WHERE id = $1", sid, at)
            out[key] = sid
    return out


@pytest.mark.asyncio
async def test_the_route_gate_plan_windows_cache_and_the_desk_link(app, anon, monkeypatch):  # noqa: F811
    store = app.state.store
    await _clean(store)
    ids = await _seed(store)
    monkeypatch.setattr(HA, "clock", lambda: RT)
    monkeypatch.setattr(wapi, "clock", lambda: RT)
    await _desk(app, False)
    free = await signed_in(app, "heat-free@example.com")
    gold = await signed_in(app, "heat-gold@example.com", plan="gold")
    plat = await signed_in(app, "heat-plat@example.com", plan="platinum")
    try:
        for c in (anon, free, gold):                                               # closed: desk_closed for every member, whatever the plan
            r = await c.get("/api/world/sector-heat")
            assert r.status_code == 403 and r.json()["detail"]["status"] == "desk_closed"
        admin = await _admin(app, "heat-admin@example.com")
        r = await admin.get("/api/world/sector-heat?window=24h")
        assert r.status_code == 200 and r.headers["cache-control"] == "private, no-store" and "Cookie" in r.headers["vary"]
        body = r.json()
        assert body["label"] == "Exposure map, not a forecast" and len(body["rows"]) == 22
        crude = next(c for c in body["columns"] if c["code"] == "crude-oil")
        assert crude["stories"] == 1 and crude["topStories"][0]["id"] == ids["new"] and crude["topStories"][0]["href"] == f"/world/story/{ids['new']}"
        oil = next(r for r in body["rows"] if r["code"] == "IN0301")
        oc = oil["cells"][[c["code"] for c in body["columns"]].index("crude-oil")]
        assert oc["linked"] and oc["intensity"] > 0 and oc["storyIds"] == [ids["new"]] and oc["rules"] and oc["rules"][0]["channelLine"]
        assert oc["deskHref"] == "/world?tagged=crude-oil&reach=IN0301&hours=24"
        assert all(not wording.problems(t) for t in H.lines(body))
        assert (await admin.get("/api/world/sector-heat?window=1y")).status_code == 400
        week = (await admin.get("/api/world/sector-heat?window=7d")).json()
        crude7 = next(c for c in week["columns"] if c["code"] == "crude-oil")
        assert crude7["stories"] == 2 and week["window"] == "7d"
        # the desk link opens exactly the cell's stories
        d = (await admin.get("/api/world/stories?tagged=crude-oil&reach=IN0301&hours=24")).json()
        assert [s["id"] for s in d["stories"]] == [ids["new"]] and d["desk"]["tagged"] == ["crude-oil"] and d["desk"]["reach"] == ["IN0301"]
        d72 = (await admin.get("/api/world/stories?tagged=crude-oil&reach=IN0301&hours=72")).json()
        assert {s["id"] for s in d72["stories"]} == {ids["new"], ids["old"]}
        assert (await admin.get("/api/world/stories?tagged=crude-oil&reach=IN0801&hours=72")).json()["stories"] == []
        cnt = (await admin.get("/api/world/counts?tagged=crude-oil&hours=72")).json()
        assert any(x["code"] == "crude-oil" and x["n"] == 2 for x in cnt["tagged"]) and any(x["code"] == "IN0301" for x in cnt["reach"])
        # the desk opens: Gold and Platinum read it, the Free plan and visitors get the plan lock
        await _desk(app, True)
        for c in (anon, free):
            r = await c.get("/api/world/sector-heat")
            assert r.status_code == 403 and r.json()["detail"]["status"] == "plan_required" and r.json()["detail"]["plan"] == "gold"
        for c in (gold, plat):
            r = await c.get("/api/world/sector-heat?window=7d")
            assert r.status_code == 200 and r.headers["cache-control"] == "private, max-age=60"
        # one cached copy, retired by the tag job's next generation
        gen = int(await store.redis.get(I.GEN_KEY) or 0)
        keys = [k async for k in store.redis.scan_iter(match=f"{HA.KEY}:{gen}.*")]
        assert keys
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM story_drivers WHERE story_id = $1", ids["new"])
        assert next(c for c in (await gold.get("/api/world/sector-heat?window=7d")).json()["columns"] if c["code"] == "crude-oil")["stories"] == 2
        await store.redis.incr(I.GEN_KEY)
        after = (await gold.get("/api/world/sector-heat?window=7d")).json()
        assert next(c for c in after["columns"] if c["code"] == "crude-oil")["stories"] == 1
    finally:
        await _desk(app, False)
        await _clean(store)


@pytest.mark.asyncio
async def test_empty_data_through_the_route(app, monkeypatch):  # noqa: F811
    monkeypatch.setattr(HA, "clock", lambda: datetime(2034, 1, 5, 6, 0, tzinfo=timezone.utc))
    await _desk(app, False)
    admin = await _admin(app, "heat-empty@example.com")
    body = (await admin.get("/api/world/sector-heat?window=7d")).json()
    assert body["columns"] == [] and body["empty"] == H.NO_DRIVERS["7d"] and len(body["rows"]) == 22
    assert all(r["breadth"]["value"] is not None or r["breadth"]["why"] for r in body["rows"])     # a figure, or a dash with its reason


@pytest.mark.asyncio
async def test_the_analog_route_adds_the_taxonomy_order_and_the_coverage_beside_the_episodes(app):  # noqa: F811
    await _desk(app, False)
    admin = await _admin(app, "heat-analogs@example.com")
    r = (await admin.get("/api/world/analogs?trigger=brent_up_5pct_week")).json()
    if r.get("snapshot") is None:          # no snapshot in this database: the route says why, and no coverage is asked for
        assert r["why"] and "coverage" not in r
        return
    cov = r["coverage"]
    assert cov["driver"] == "crude-oil" and all("days" in e for e in cov["episodes"])
    assert all("order" in x for x in r["rows"])
