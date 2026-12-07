"""Global Desk Part 9 (docs/WORLD.md, task #580): the driver library and the channel rule base.

The proof the task asks for: every driver has at least one channel; every sector, industry and basic industry a rule names exists in NSE's lists
(the ones company_classification and Sector Pulse use); every line FinLit writes passes finlit.wording.problems; every driver card carries at least
two dated https sources. Then the seed sync (an editor's rule stands), the library (company counts, Sector Pulse links, the latest reading from
world_quotes_daily, the reverse index by sector), the public routes behind the world_desk switch and their cache, the Console editor (publish
check, versions, audit), the immutable version log and the review reminder.
"""
import json
import time
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlparse

import pytest

from finlit import taxonomy as tx
from finlit.auth import crypto
from finlit.wording import problems as wording
from finlit.world import api as wapi
from finlit.world import channel_data as D
from finlit.world import channels as C
from finlit.world import channels_api as CA
from finlit.world import entities as E
from finlit.world.entity_data import DRIVERS
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

NOW = datetime(2026, 12, 7, 6, 0, tzinfo=timezone.utc)


# ------------------------------------------------------------------------------------------------ the seed (no database)
def test_the_seed_is_sound():
    assert C.validate() == []


def test_every_driver_has_at_least_one_channel():
    drivers = {d["code"] for d in DRIVERS}
    assert len(drivers) == 27
    channels_of = {}
    for r in D.RULES:
        channels_of.setdefault(r["driver"], set()).add(r["channel"])
    missing = sorted(drivers - set(channels_of))
    assert missing == [], f"drivers with no channel: {missing}"
    assert all(len(v) >= 1 for v in channels_of.values())
    assert set(D.DRIVER_NOTES) == drivers                      # and every driver has a library card


def test_every_sector_a_rule_names_exists_in_nse_lists():
    by = tx.tree()["by"]
    for r in C.seed_rules():
        assert r["level"] in C.LEVELS
        entry = by[r["level"]].get(tx.key(r["name"]))
        assert entry is not None, f"{r['name']!r} is not an NSE {r['level']}"
        node = C.ns_get(r["nse_code"])
        assert node and node["level"] == r["level"] and tx.key(node["name"]) == tx.key(r["name"])
    levels = {r["level"] for r in D.RULES}
    assert levels == {"sector", "industry", "basic_industry"}


def test_every_company_note_names_a_listed_company_and_its_own_source():
    from finlit.sector_api import _nse_classes
    known = _nse_classes()
    assert len(D.COMPANY_RULES) >= 6
    for c in D.COMPANY_RULES:
        assert c["symbol"] in known, c["symbol"]
        assert c["basis"] in C.BASES and c["sources"]
    assert {c["basis"] for c in D.COMPANY_RULES} >= {"exporter", "overseas", "business"}


def test_every_line_passes_the_wording_check():
    channels = {c["code"] for c in D.CHANNELS}
    lines = []
    for r in C.seed_rules():
        move = D.DRIVER_NOTES[r["driver"]]["move"]
        lines += [C.rule_line(move, C.ns_get(r["nse_code"])["name"], r["tends"]), r["why"], r["caveat"]]
        assert C.problems(r, move, channels) == []
    for c in D.COMPANY_RULES:
        lines += [C.company_line(D.DRIVER_NOTES[c["driver"]]["move"], c["symbol"], c["tends"]), c["why"], c["caveat"]]
    for n in D.DRIVER_NOTES.values():
        lines += [n["move"], n["note"]]
    lines += [c["line"] for c in D.CHANNELS] + [C.DISCLAIMER, C.REVERSE_NOTE] + list(C.EFFECT_LINE.values())
    bad = [(t, wording(t)) for t in lines if t and wording(t)]
    assert bad == []
    assert len(lines) > 300


def test_every_driver_card_has_two_dated_https_sources():
    for code, n in D.DRIVER_NOTES.items():
        assert len(n["sources"]) >= 2, code
        for s in n["sources"]:
            assert urlparse(s["url"]).scheme == "https" and urlparse(s["url"]).hostname, s
            date.fromisoformat(s["date"])
        assert C.card_problems(n) == []


def test_the_sentence_and_the_publish_check():
    move = D.DRIVER_NOTES["crude-oil"]["move"]
    assert C.rule_line(move, "Paints", "face higher raw-material costs.") == \
        "When crude oil prices rise, companies in Paints tend to face higher raw-material costs."
    assert C.company_line(move, "Reliance Industries", "see margins move") == "When crude oil prices rise, Reliance Industries tends to see margins move."
    ch = [c["code"] for c in D.CHANNELS]
    good = {"driver": "crude-oil", "channel": "input-cost", "level": "basic_industry", "nse_code": C.find("basic_industry", "Paints")["code"],
            "effect": "headwind", "tends": "face higher raw-material costs", "why": "Monomers and solvents are made from crude oil.", "strength": "strong",
            "caveat": "", "sources": []}
    assert C.problems(good, move, ch) == []
    advice = C.problems({**good, "tends": "be worth buying now", "why": "Investors should buy before costs fall."}, move, ch)
    assert any("reads as advice" in p for p in advice)
    assert any("NSE sector" in p for p in C.problems({**good, "nse_code": "IN999999"}, move, ch))
    assert any("NSE sector" in p for p in C.problems({**good, "level": "sector"}, move, ch))     # a basic industry's code is not a sector
    assert any("drivers" in p for p in C.problems(good, None, ch))
    assert any("channels" in p for p in C.problems({**good, "channel": "nope"}, move, ch))
    bad_src = C.problems({**good, "sources": [{"title": "x", "url": "http://example.com/a", "date": "7 Dec"}]}, move, ch)
    assert any("https" in p for p in bad_src) and any("YYYY-MM-DD" in p for p in bad_src)
    co = {**{k: v for k, v in good.items() if k not in ("level", "nse_code")}, "symbol": "NOPE", "basis": "exporter"}
    assert any("symbol" in p for p in C.problems(co, move, ch))
    assert any("own source" in p for p in C.problems(co, move, ch, company="Nope Ltd", need_sources=True))
    assert C.find("basic_industry", "LPG/CNG/PNG/LNG Supplier")      # NSE's own spelling has a stray space; the key ignores it
    assert C.find("sector", "Oil Gas & Consumable Fuels")["name"] == "Oil, Gas & Consumable Fuels"


def test_the_routes_are_named_in_the_module_docstring():
    paths = {r.path for r in CA.router.routes}
    assert {"/api/world/drivers", "/api/world/drivers/{code}", "/api/world/channels", "/api/world/sectors", "/api/world/admin/rules"} <= paths
    for p in paths:
        assert p.replace("/api/world", "").split("{")[0].rstrip("/") in CA.__doc__


# ------------------------------------------------------------------------------------------------ the database
async def _reset(pool):
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM driver_company_rules")
        await conn.execute("DELETE FROM driver_sector_rules")
        await conn.execute("DELETE FROM driver_library")
        await conn.execute("DELETE FROM world_meta WHERE key IN ('channels_seed', 'seed_version')")
    await E.sync_seed(pool)                 # Part 2's drivers and event types (another test file may have emptied world_meta)
    return await C.sync_seed(pool)


@pytest.mark.asyncio
async def test_sync_writes_the_seed_once_and_keeps_an_editors_rule(store):  # noqa: F811
    n = await _reset(store.pool)
    assert n >= len(D.RULES) + len(D.COMPANY_RULES) + len(D.DRIVER_NOTES)
    assert await C.sync_seed(store.pool) == 0                     # nothing changed: the start writes nothing
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM driver_sector_rules WHERE status = 'active'") == len(D.RULES)
        assert await conn.fetchval("SELECT count(*) FROM driver_company_rules WHERE status = 'active'") == len(D.COMPANY_RULES)
        assert await conn.fetchval("SELECT count(*) FROM world_channels WHERE status = 'active'") == len(D.CHANNELS)
        assert await conn.fetchval("SELECT count(*) FROM driver_library") == 27
        rid = await conn.fetchval("SELECT id FROM driver_sector_rules WHERE seed_key LIKE 'crude-oil|input-cost|basic_industry|%' ORDER BY id LIMIT 1")
        assert await conn.fetchval("SELECT count(*) FROM driver_rule_versions WHERE kind = 'sector' AND ref = $1 AND action = 'seed'", str(rid)) == 1
        # an editor changes one seeded rule; another (unedited) one drifts from the seed
        await conn.execute("UPDATE driver_sector_rules SET tends = 'face dearer inputs', edited = true WHERE id = $1", rid)
        other = await conn.fetchval("SELECT id FROM driver_sector_rules WHERE seed_key LIKE 'rupee|%' ORDER BY id LIMIT 1")
        await conn.execute("UPDATE driver_sector_rules SET tends = 'something else' WHERE id = $1", other)
        await conn.execute("UPDATE world_meta SET value = 'old' WHERE key = 'channels_seed'")
    assert await C.sync_seed(store.pool) == 1                     # only the unedited rule is put back
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT tends FROM driver_sector_rules WHERE id = $1", rid) == "face dearer inputs"
        assert await conn.fetchval("SELECT tends FROM driver_sector_rules WHERE id = $1", other) != "something else"
        assert await conn.fetchval("SELECT version FROM driver_sector_rules WHERE id = $1", other) == 2


@pytest.mark.asyncio
async def test_versions_are_never_changed_or_deleted(store):  # noqa: F811
    await _reset(store.pool)
    async with store.pool.acquire() as conn:
        vid = await conn.fetchval("SELECT max(id) FROM driver_rule_versions")
        with pytest.raises(Exception, match="never changed"):
            await conn.execute("UPDATE driver_rule_versions SET actor = 'x' WHERE id = $1", vid)
        with pytest.raises(Exception, match="never changed"):
            await conn.execute("DELETE FROM driver_rule_versions WHERE id = $1", vid)


async def _seed_market(conn):
    await conn.execute("DELETE FROM world_quotes_daily WHERE symbol = 'brent'")
    rows = [("brent", date(2026, 11, 2) + timedelta(days=i), 70.0 + i * 0.25, "eia-spot-hist", "commodity") for i in range(31)]
    await conn.executemany("INSERT INTO world_quotes_daily (symbol, date, close, source, class) VALUES ($1, $2, $3, $4, $5)", rows)


async def _seed_companies(conn):
    await conn.execute("DELETE FROM company_classification WHERE symbol LIKE 'ZZP9%'")
    rows = [(f"ZZP9P{i}", "Consumer Discretionary", "Consumer Durables", "Consumer Durables", "Paints") for i in range(3)]
    rows += [("ZZP9T1", "Consumer Discretionary", "Automobile and Auto Components", "Auto Components", "Tyres & Rubber Products")]
    await conn.executemany("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                           "VALUES ($1, $2, $3, $4, $5, 'test', 1)", rows)


@pytest.mark.asyncio
async def test_the_library(store):  # noqa: F811
    await _reset(store.pool)
    async with store.pool.acquire() as conn:
        await _seed_market(conn)
        await _seed_companies(conn)
        base = await conn.fetchval("SELECT count(*) FROM company_classification WHERE basic_industry = 'Paints'")
    lib = await C.library(store.pool, now=NOW)
    assert lib["counts"]["drivers"] == 27 and lib["counts"]["rules"] == len(D.RULES)
    by = {d["code"]: d for d in lib["drivers"]}
    assert all(d["counts"]["channels"] >= 1 for d in lib["drivers"])
    crude = by["crude-oil"]
    assert crude["moveLine"] == "When crude oil prices rise" and len(crude["sources"]) >= 2 and crude["reviewedAt"]
    inputs = next(c for c in crude["channels"] if c["code"] == "input-cost")
    paints = next(r for r in inputs["rules"] if r["name"] == "Paints")
    assert paints["effect"] == "headwind" and paints["levelLabel"] == "Basic industry" and paints["sector"] == "Consumer Durables"
    assert paints["line"] == "When crude oil prices rise, companies in Paints tend to face higher raw-material costs."
    assert paints["companies"] == base >= 3
    assert any(e["code"] == "sanctions" for e in crude["events"])           # Part 2's event types that move the driver
    # the latest reading from world_quotes_daily (Part 1), through the tracker's chain
    rd = crude["reading"]
    assert rd["key"] == "brent" and rd["value"] == 77.5 and rd["asOf"] == "2026-12-02" and rd["source"] == "U.S. EIA"
    assert rd["since"] == "2026-11-02" and rd["change"] == round((77.5 / 70.0 - 1) * 100, 2)
    assert by["rbi-policy"]["reading"] is None
    # company notes sit under their channel
    rupee = by["rupee"]
    notes = [c for ch in rupee["channels"] for c in ch["companies"]]
    assert {c["symbol"] for c in notes} == {"TMPV", "HINDALCO"} and all(c["basisLabel"] == "Overseas business" for c in notes)
    # the reverse index by NSE sector
    sec = {s["sector"]: s for s in lib["sectors"]}
    assert "Information Technology" in sec and sec["Information Technology"]["counts"]["drivers"] >= 4
    assert {c["code"] for c in lib["channels"]} == {c["code"] for c in D.CHANNELS}


@pytest.mark.asyncio
async def test_the_review_reminder(store):  # noqa: F811
    await _reset(store.pool)
    assert await C.alerts(store.pool, NOW) == []
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE driver_library SET reviewed_at = $1 WHERE driver IN ('gold', 'opec')", NOW - timedelta(days=C.REVIEW_DAYS + 1))
    out = await C.alerts(store.pool, NOW)
    assert len(out) == 1 and out[0][0] == "world-drivers-review" and "Gold" in out[0][2] and "OPEC+" in out[0][2]
    assert not wording(out[0][1] + " " + out[0][2])


# ------------------------------------------------------------------------------------------------ the routes
async def _mfa_admin(app, email):  # noqa: F811
    c = await make_admin(app, email)
    secret = (await c.post("/api/me/mfa/setup")).json()["secret"]
    assert (await c.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    return c


async def _desk(app, on: bool):
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ('world_desk', $1) ON CONFLICT (name) DO UPDATE SET enabled = $1", on)
    wapi._flag["at"] = 0.0


@pytest.mark.asyncio
async def test_public_routes_follow_the_desk_switch_and_the_cache(app, anon):  # noqa: F811
    store = app.state.store
    await _reset(store.pool)
    await CA.forget(store)
    await _desk(app, False)
    try:
        for path in ("/api/world/drivers", "/api/world/drivers/crude-oil", "/api/world/channels", "/api/world/sectors"):
            r = await anon.get(path)
            assert r.status_code == 403 and r.json()["detail"]["status"] == "desk_closed", path
        admin = await _mfa_admin(app, "world-drivers-admin@example.com")
        r = await admin.get("/api/world/drivers")
        assert r.status_code == 200 and "private" in r.headers["cache-control"]
        body = r.json()
        assert len(body["drivers"]) == 27 and "channels" not in body["drivers"][0] and body["drivers"][0]["channelCodes"]
        assert body["disclaimer"].endswith("not investment advice.")
        await _desk(app, True)
        r = await anon.get("/api/world/drivers/crude-oil")
        assert r.status_code == 200
        d = r.json()["driver"]
        assert d["name"] == "Crude oil" and d["channels"] and len(r.json()["drivers"]) == 27
        assert (await anon.get("/api/world/drivers/nope")).status_code == 404
        assert (await anon.get("/api/world/channels")).json()["channels"]
        assert (await anon.get("/api/world/sectors")).json()["sectors"]
        assert await store.redis.get(CA.CACHE_KEY)                          # served from Redis until an edit clears it
    finally:
        await _desk(app, False)


@pytest.mark.asyncio
async def test_the_console_editor(app, anon):  # noqa: F811
    store = app.state.store
    await _reset(store.pool)
    member = await signed_in(app, "world-rules-member@example.com")
    for c in (anon, member):
        assert (await c.get("/api/world/admin/rules")).status_code in (401, 403)
        assert (await c.post("/api/world/admin/rules", json={})).status_code in (401, 403, 422)
    admin = await _mfa_admin(app, "world-rules@example.com")
    v = (await admin.get("/api/world/admin/rules", params={"driver": "crude-oil"})).json()
    assert len(v["drivers"]) == 27 and all(not d["problems"] for d in v["drivers"])
    assert v["rules"] and all(r["driver"] == "crude-oil" and r["problems"] == [] for r in v["rules"])
    assert {"brent", "us10y"} <= {s["key"] for s in v["series"]}
    assert len(v["targets"]) == len(C.nodes()) and {t["level"] for t in v["targets"]} == {"sector", "industry", "basic_industry"}   # the editor's NSE picker

    new = {"driver": "crude-oil", "channel": "input-cost", "level": "basic_industry", "code": "Footwear", "effect": "headwind",
           "tends": "pay more for soles and synthetic uppers", "why": "PU, PVC and EVA soles are made from crude oil derivatives.", "strength": "moderate",
           "sources": [{"title": "Footwear industry", "url": "https://www.ibef.org/industry/leather-and-leather-products", "date": "2026-12-07"}],
           "status": "active", "reason": "new rule"}
    chk = (await admin.post("/api/world/admin/rules/check", json={"kind": "sector", "rule": new})).json()
    assert chk["problems"] == [] and chk["line"].startswith("When crude oil prices rise, companies in Footwear tend to pay more")
    await store.redis.set(CA.CACHE_KEY, b"{}")
    r = await admin.post("/api/world/admin/rules", json=new)
    assert r.status_code == 200, r.text
    rule = r.json()["rule"]
    assert rule["version"] == 1 and rule["code"] == C.find("basic_industry", "Footwear")["code"] and rule["status"] == "active"
    assert await store.redis.get(CA.CACHE_KEY) is None                     # the edit cleared the public copy
    assert (await admin.post("/api/world/admin/rules", json=new)).status_code == 409

    advice = {**new, "code": "Ceramics", "tends": "be worth buying when crude falls"}
    r = await admin.post("/api/world/admin/rules", json=advice)
    assert r.status_code == 422 and any("reads as advice" in p for p in r.json()["detail"]["problems"])
    r = await admin.post("/api/world/admin/rules", json={**advice, "status": "draft"})
    assert r.status_code == 200 and r.json()["rule"]["status"] == "draft" and r.json()["rule"]["problems"]
    assert (await admin.post("/api/world/admin/rules", json={**new, "code": "Not An Industry"})).status_code == 422

    r = await admin.put(f"/api/world/admin/rules/{rule['id']}", json={**new, "effect": "mixed", "status": "retired", "reason": "folded into Footwear"})
    assert r.status_code == 200 and r.json()["rule"]["version"] == 2 and r.json()["rule"]["status"] == "retired"
    assert (await admin.put("/api/world/admin/rules/999999999", json=new)).status_code == 404
    hist = (await admin.get("/api/world/admin/versions", params={"kind": "sector", "ref": str(rule["id"])})).json()["versions"]
    assert [h["action"] for h in hist] == ["retire", "add"] and hist[0]["reason"] == "folded into Footwear" and hist[0]["snapshot"]["effect"] == "mixed"

    # a seeded rule edited in the Console is the editor's from then on
    seeded = next(x for x in v["rules"] if x["origin"] == "seed")
    body = {**{k: seeded[k] for k in ("driver", "channel", "level", "effect", "tends", "why", "strength", "caveat", "sources")}, "code": seeded["code"],
            "tends": seeded["tends"] + " at once", "status": "active"}
    r = await admin.put(f"/api/world/admin/rules/{seeded['id']}", json=body)
    assert r.status_code == 200 and r.json()["rule"]["edited"] is True

    # company notes
    co = {"driver": "rupee", "channel": "import-bill", "symbol": "reliance", "effect": "headwind", "tends": "pay more rupees for imported crude",
          "why": "It imports most of the crude it refines and pays in dollars.", "basis": "importer", "strength": "moderate", "status": "active"}
    r = await admin.post("/api/world/admin/company-rules", json=co)
    assert r.status_code == 422 and any("own source" in p for p in r.json()["detail"]["problems"])
    co["sources"] = [{"title": "Reliance Industries", "url": "https://www.reliance.com/", "date": "2026-12-07"}]
    r = await admin.post("/api/world/admin/company-rules", json=co)
    assert r.status_code == 200, r.text
    assert r.json()["rule"]["symbol"] == "RELIANCE" and r.json()["rule"]["line"].startswith("When the rupee weakens against the dollar, ")
    r = await admin.post("/api/world/admin/company-rules", json={**co, "symbol": "ZZNOPE", "status": "active"})
    assert r.status_code == 422

    # the driver card and its review
    card = {"move": "Brent crude rises", "note": "", "series": "brent", "sources": [{"title": "a", "url": "https://ppac.gov.in/", "date": "2026-12-07"}]}
    assert (await admin.put("/api/world/admin/drivers/crude-oil/card", json=card)).status_code == 422       # one source is not enough
    card["sources"].append({"title": "b", "url": "https://www.eia.gov/petroleum/", "date": "2026-12-07"})
    assert (await admin.put("/api/world/admin/drivers/crude-oil/card", json={**card, "series": "nope"})).status_code == 422
    r = await admin.put("/api/world/admin/drivers/crude-oil/card", json=card)
    assert r.status_code == 200 and r.json()["version"] >= 2
    r = await admin.post("/api/world/admin/drivers/gold/reviewed", json={"note": "read again"})
    assert r.status_code == 200 and r.json()["reviewedBy"] == "world-rules@example.com"
    assert (await admin.post("/api/world/admin/drivers/nope/reviewed", json={})).status_code == 404
    await _desk(app, True)
    try:
        d = (await admin.get("/api/world/drivers/crude-oil")).json()["driver"]
        assert d["move"] == "Brent crude rises" and all(r["name"] != "Footwear" for ch in d["channels"] for r in ch["rules"])
        g = await admin.get("/api/world/drivers/gold")                     # readers see the team, never the reviewer's address
        assert g.json()["driver"]["reviewedBy"] == "FinLit team" and "world-rules@example.com" not in g.text
    finally:
        await _desk(app, False)

    async with store.pool.acquire() as conn:
        acts = {r["action"] for r in await conn.fetch("SELECT action FROM audit_events WHERE action LIKE 'world_%rule%' OR action LIKE 'world_driver%'")}
        meta = json.loads(await conn.fetchval("SELECT meta FROM audit_events WHERE action = 'world_rule_retire' ORDER BY id DESC LIMIT 1"))
    assert {"world_rule_add", "world_rule_retire", "world_rule_edit", "world_company_rule_add", "world_driver_card_edit", "world_driver_reviewed"} <= acts
    assert meta["reason"] == "folded into Footwear" and meta["version"] == 2
