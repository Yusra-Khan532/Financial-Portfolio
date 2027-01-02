"""Global Desk Part 18 (docs/WORLD.md D113-D116, task #647): Global links on stocks, sectors and funds.

The assembly on planted inputs: direct, filing and rule links each labelled with how they reach the company (the plan's proof of done: "Tests
for direct and indirect link labelling"), the honest empty state, the cuts per plan (Free and Mutual Fund + ETF the sector part; Equity
Portfolio and Combined the company part; Gold the heat and the sector statistics; Platinum the company statistics, behind the
world_company_stats switch), a fund rolled up through its holdings with the share of its weight covered, a Sector Pulse group, Part 15's card
lines; then the routes (desk_closed while the desk is closed, administrators always, each plan gate, unknown names, the cache and its
retirement), the page register (FinLit AI), and the wording of every line FinLit writes here."""
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from finlit.ask import site_pages as SP
from finlit.world import api as wapi
from finlit.world import channels as C
from finlit.world import channels_api as CA
from finlit.world import exposure_api as XA
from finlit.world import flags
from finlit.world import links as L
from finlit.world import links_api as LA
from finlit.world import register, wire
from finlit.world import sector_heat as H
from finlit.world import sector_heat_api as HA
from finlit.world import wording as W
from finlit.world.betas_api import HELD
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, store  # noqa: F401  (fixtures)

NOW = datetime(2026, 12, 10, 6, 0, tzinfo=timezone.utc)
PAINTS = C.find("basic_industry", "Paints")["code"]                 # IN020201015, Consumer Durables (IN0202)
IT_SOFTWARE = C.find("industry", "IT - Software")["code"]           # IN080101, Information Technology (IN0801)
ASIAN = {"sector": "Consumer Durables", "industry": "Consumer Durables", "basic_industry": "Paints"}


def rule(code, name, strength, level, line):
    return {"code": code, "levelLabel": level, "name": name, "strength": strength, "strengthLabel": C.STRENGTH_LABEL[strength], "effect": "headwind",
            "effectLabel": "Headwind", "line": line, "why": "Crude-linked solvents and monomers are a large part of raw materials.", "pulse": None}


def library():
    crude = {"code": "crude-oil", "name": "Crude oil", "familyLabel": "Energy", "moveLine": "When crude oil prices rise",
             "channels": [{"name": "Input cost", "mechanismLabel": "Input cost", "line": "What a business pays for raw materials, fuel and power.",
                           "rules": [rule(PAINTS, "Paints", "strong", "Basic industry", "When crude oil prices rise, companies in Paints tend to pay more for raw materials."),
                                     rule("IN0301", "Oil, Gas & Consumable Fuels", "moderate", "Sector",
                                          "When crude oil prices rise, companies in Oil, Gas & Consumable Fuels tend to earn more per barrel.")],
                           "companies": [{"symbol": "ASIANPAINT", "line": "When crude oil prices rise, Asian Paints tends to report higher input costs.",
                                          "why": "Its annual report names crude derivatives among its main raw materials.", "basisLabel": "Importer",
                                          "effectLabel": "Headwind", "strengthLabel": "Direct link", "caveat": "", "sources": []}]}]}
    rupee = {"code": "rupee", "name": "Rupee", "familyLabel": "Currency and flows", "moveLine": "When the rupee weakens against the dollar",
             "channels": [{"name": "Export earnings", "mechanismLabel": "Revenue", "line": "What a business earns abroad, counted in rupees.",
                           "rules": [rule(IT_SOFTWARE, "IT - Software", "strong", "Industry",
                                          "When the rupee weakens against the dollar, companies in IT - Software tend to earn more rupees per dollar billed.")]}]}
    gold = {"code": "gold", "name": "Gold", "familyLabel": "Metals", "moveLine": "When the gold price rises",
            "channels": [{"name": "Collateral value", "mechanismLabel": "Balance sheet", "line": "What a lender's gold collateral is worth.",
                          "rules": [rule("IN0501", "Financial Services", "weak", "Sector", "When the gold price rises, gold lenders tend to lend more per gram.")]}]}
    return {"drivers": [crude, rupee, gold], "reverseNote": C.REVERSE_NOTE, "asOf": NOW.isoformat()}


def story(i, hours_ago, tags, sectors=(), title=None):
    return {"id": i, "title": title or f"Story {i}", "lead": {"outlet": "Example Times"}, "outlets": 3,
            "lastSeen": (NOW - timedelta(hours=hours_ago)).isoformat(), "lastSeenText": f"{hours_ago} h ago", "href": f"/world/story/{i}",
            "importance": {"score": 50.0, "level": "medium", "label": "Medium"}, "sectors": [{"code": c} for c in sectors],
            "tagged": [{"code": d, "score": s} for d, s in tags]}


def heat(stories=None):
    return H.compute("7d", NOW, H.nse_sectors(), library(), stories if stories is not None else [story(1, 5, [("crude-oil", 0.9)]), story(2, 40, [("rupee", 0.8)])],
                     {}, {}, {}, {"rows": {}, "tooFew": {}, "date": None, "why": "Not loaded in this test."})


FACT = {"type": "input_import_share", "typeLabel": "Imported inputs", "metric": "crude_linked_materials",
        "label": "Raw materials priced off crude oil, share of raw materials", "value": 38.0, "valueText": None, "unit": "pct", "shown": "38%",
        "fy": 2026, "fyLabel": "FY26", "line": "Raw materials priced off crude oil, share of raw materials: 38% (FY26)", "basis": "disclosed",
        "basisLabel": "Disclosed by the company",
        "source": {"url": "https://example.org/ar.pdf", "title": "Annual Report 2025-26", "page": 112, "quote": "Crude-linked materials were 38%"},
        "reviewedAt": "2026-11-01T00:00:00+00:00", "reviewedBy": "FinLit team"}
DIRECT = [story(9, 3, [], title="Asian Paints opens a new plant in Gujarat")]


def asian(stories=None, direct=DIRECT, facts=(FACT,), cls=ASIAN):
    return L.assemble_stock("ASIANPAINT", "Asian Paints", cls, library(), heat(stories), list(direct), list(facts), [], NOW)


# ------------------------------------------------------------------------------------------------ direct and indirect link labelling
def test_a_story_the_market_gate_left_out_is_not_listed():
    """Task #646 (D109): the company's own stories come by id, which carries the gate's decision kept or not; only the kept ones are listed
    (a story read before the gate existed has no decision and counts as kept)."""
    left_out = {**story(10, 2, [], title="Asian Paints gets an award for its annual report"), "market": {"kept": False, "reason": "No market event."}}
    kept = {**story(11, 4, [], title="Asian Paints raises prices by 3%"), "market": {"kept": True, "reason": "A company's prices."}}
    v = asian(direct=[left_out, kept, *DIRECT])
    ids = [s["id"] for s in v["stories"]]
    assert 10 not in ids and 11 in ids and 9 in ids
    assert L.desk_kept({"market": None}) and L.desk_kept({}) and not L.desk_kept({"market": {"kept": False}})


def test_direct_filing_and_rule_links_are_each_labelled_with_how_they_reach_the_company():
    v = asian()
    by = {s["id"]: s for s in v["stories"]}
    assert by[9]["how"] == "direct" and by[9]["links"] == [{"kind": "direct", "kindLabel": "Names the company",
                                                            "line": "The story's reports name Asian Paints.", "driver": None}]
    one = by[1]
    assert one["how"] == "filing" and [x["kind"] for x in one["links"]] == ["filing", "rule"]
    assert one["links"][0]["kindLabel"] == "Linked through a filing"
    assert one["links"][0]["line"] == ("Crude oil: linked through raw materials priced off crude oil, share of raw materials: 38% "
                                       "(Annual Report 2025-26, FY26, p. 112)")
    assert one["links"][1] == {"kind": "rule", "kindLabel": "Linked through a channel rule", "driver": "crude-oil",
                               "line": "Crude oil reaches Paints (basic industry) through the input cost channel (direct link)"}
    assert 2 not in by                                        # the rupee reaches IT - Software, not paints, and no disclosed figure links it
    assert [s["id"] for s in v["stories"]] == [9, 1]           # newest first, never by a figure
    crude = next(d for d in v["drivers"] if d["code"] == "crude-oil")
    assert crude["via"] == ["rule", "filing", "note"] and crude["active"] and crude["stories"] == 1
    assert crude["routes"][0]["target"] == "Paints" and crude["routes"][0]["level"] == "Basic industry"
    assert crude["facts"][0]["via"].startswith("Linked through raw materials priced off crude oil") and crude["notes"][0]["basisLabel"] == "Importer"
    assert crude["heat"] and crude["heat"][0]["sectorCode"] == "IN0202" and crude["heat"][0]["label"] == "Exposure map, not a forecast"
    assert crude["deskHref"] == "/world?tagged=crude-oil&reach=IN0202&hours=72"
    assert [d["code"] for d in v["drivers"]] == ["crude-oil"]   # rupee and gold reach neither the company's places nor its figures
    assert v["label"] == "Exposure, not a forecast" and v["facts"][0]["source"]["page"] == 112 and v["storiesEmpty"] is None


def test_a_rule_on_a_sector_reaches_every_company_in_it_and_a_quiet_driver_says_so():
    oil = L.assemble_stock("ONGC", "ONGC", {"sector": "Oil, Gas & Consumable Fuels", "industry": "Oil", "basic_industry": "Oil Exploration & Production"},
                           library(), heat([]), [], [], [], NOW)
    crude = oil["drivers"][0]
    assert crude["code"] == "crude-oil" and crude["routes"][0]["level"] == "Sector" and not crude["active"]
    assert crude["activeText"] == L.QUIET and crude["deskHref"] is None and crude["heat"] == []
    assert oil["stories"] == [] and oil["storiesEmpty"] == "No world story linked in the last 7 days" and oil["factsWhy"] == L.NO_FACT


def test_the_honest_empty_state_and_an_unplaced_company():
    v = asian(stories=[], direct=[], facts=())
    assert v["stories"] == [] and v["storiesEmpty"] == L.NO_STORY == "No world story linked in the last 7 days"
    none = asian(direct=[], facts=(), cls={"sector": "", "industry": "", "basic_industry": ""})
    assert none["place"] is None and none["placeWhy"] == L.NO_CLASS and none["driversWhy"] == L.NO_CLASS
    assert [(d["code"], d["via"]) for d in none["drivers"]] == [("crude-oil", ["note"])]     # Part 9's note on the company still links it
    named = asian(stories=[], facts=(), cls={"sector": "", "industry": "", "basic_industry": ""})
    assert [s["how"] for s in named["stories"]] == ["direct"]     # a story that names the company is listed even without its NSE place


# ------------------------------------------------------------------------------------------------ the cuts per plan (D114)
def _full():
    v = asian()
    v["stats"] = {"caption": L.STATS_CAPTION, "sector": {"code": "paints", "name": "Paints", "rows": [{"line": "x"}], "analogs": [], "why": None},
                  "company": {"rows": [{"line": "company beta"}], "events": [], "why": None}}
    v["stories"][1]["cards"] = [{"label": W.LABEL_AI_REVIEWED, "sectors": [{"text": "s"}], "companies": [{"text": "c"}]}]
    return v


def test_free_and_mutual_fund_plans_see_the_sector_part_only_and_are_told_what_opens_the_rest():
    t = L.trim(_full(), "free", False, HELD)
    assert [s["id"] for s in t["stories"]] == [1] and [x["kind"] for x in t["stories"][0]["links"]] == ["rule"] and t["stories"][0]["how"] == "rule"
    assert t["stories"][0]["cards"][0]["companies"] == [] and t["stories"][0]["cards"][0]["sectors"]
    assert t["facts"] == [] and t["defaults"] == [] and all(d["facts"] == [] and d["notes"] == [] and d["heat"] == [] for d in t["drivers"])
    assert t["locked"]["company"]["stories"] == 1 and t["locked"]["company"]["facts"] == 1 and "the Gold and Platinum plans" in t["locked"]["company"]["detail"]
    assert t["stats"] is None and t["locked"]["gold"]["plans"] == "gold" and t["locked"]["platinum"]["plans"] == "platinum"


def test_equity_adds_the_company_part_gold_the_heat_and_sector_figures_platinum_the_company_figures_behind_the_switch():
    eq = L.trim(_full(), "equity", False, HELD)
    assert {s["how"] for s in eq["stories"]} == {"direct", "filing"} and eq["facts"] and eq["drivers"][0]["notes"]
    assert eq["drivers"][0]["heat"] == [] and eq["stats"] is None and "company" not in eq["locked"]
    gold = L.trim(_full(), "gold", True, HELD)
    assert gold["drivers"][0]["heat"] and gold["stats"]["sector"]["rows"] and "company" not in gold["stats"] and "gold" not in gold["locked"]
    held = L.trim(_full(), "platinum", False, HELD)
    assert held["stats"]["company"] == {"rows": [], "events": [], "why": HELD, "held": True} and "platinum" not in held["locked"]
    shown = L.trim(_full(), "platinum", True, HELD)
    assert shown["stats"]["company"]["rows"] == [{"line": "company beta"}]
    admin = L.trim(_full(), "admin", True, HELD)
    assert admin["locked"] == {} and admin["level"] == "admin"


def test_link_level_reads_each_plan_as_the_plan_checks_do():
    def ctx(key, role="member"):
        return SimpleNamespace(user_id=1, authed=True, role=role, plan_key=key, plan={"free": "basic", "mfetf": "silver", "equity": "silver",
                                                                                      "combined": "silver", "gold": "gold", "platinum": "gold"}[key], extra={})
    assert L.link_level(None) == "free" and L.link_level(SimpleNamespace(user_id=None)) == "free"
    assert [L.link_level(ctx(k)) for k in ("free", "mfetf", "equity", "combined", "gold", "platinum")] == ["free", "free", "equity", "equity", "gold", "platinum"]
    assert L.link_level(ctx("free", "admin")) == "admin"
    assert [L.fund_open(ctx(k)) for k in ("free", "mfetf", "equity", "combined", "gold", "platinum")] == [False, True, False, True, True, True]
    assert [L.sector_open(ctx(k)) for k in ("free", "mfetf", "equity", "combined", "gold", "platinum")] == [False, False, False, False, True, True]
    assert not L.fund_open(None) and not L.sector_open(None)


# ------------------------------------------------------------------------------------------------ a fund, through its holdings (D115)
PORT = {"asOf": "2026-11-30", "source": "AMC monthly portfolio", "sourceUrl": "https://example.org/port.xlsx",
        "summary": {"assetSplit": {"equity": 38.0, "debt": 50.0, "cash": 12.0, "other": 0.0}},
        "holdings": [
            {"name": "Infosys Ltd", "stockSymbol": "INFY", "assetClass": "equity", "pct": 20.0, "sector": "Information Technology", "industry": "IT - Software"},
            {"name": "Asian Paints Ltd", "stockSymbol": "ASIANPAINT", "assetClass": "equity", "pct": 10.0, "sector": "Consumer Durables", "industry": "Consumer Durables"},
            {"name": "Alphabet Inc", "stockSymbol": None, "assetClass": "equity", "pct": 5.0, "sector": "Listed abroad", "industry": None},
            {"name": "New Listing Ltd", "stockSymbol": None, "assetClass": "equity", "pct": 3.0, "sector": "Not classified", "industry": None},
            {"name": "7.1% GOI 2034", "stockSymbol": None, "assetClass": "debt", "pct": 50.0, "sector": None, "industry": None},
            {"name": "TREPS", "stockSymbol": None, "assetClass": "cash", "pct": 12.0, "sector": None, "industry": None}]}


def test_a_fund_rolls_up_through_its_holdings_and_says_what_share_of_its_weight_is_covered():
    v = L.assemble_fund("fund", "119551", "Example Flexi Cap Fund", PORT, {"ASIANPAINT": "Paints", "INFY": "Computers - Software & Consulting"},
                        {"ASIANPAINT": {"input_import_share"}, "INFY": {"revenue_geo"}}, library(), heat(), NOW)
    cov = v["coverage"]
    assert (cov["equity"], cov["placed"], cov["abroad"], cov["unplaced"], cov["other"]) == (38.0, 30.0, 5.0, 3.0, 62.0)
    assert cov["line"].startswith("30.0% of the fund's weight is in Indian shares FinLit can place") and "5.0% is in shares listed abroad" in cov["line"]
    assert [d["code"] for d in v["drivers"]] == ["crude-oil", "rupee"]     # the library's order: the rupee reaches twice the weight, yet comes second
    crude, rupee = v["drivers"]
    assert crude["share"] == 10.0 and crude["holdingsCount"] == 1 and crude["holdings"][0]["via"] == "Paints (basic industry), input cost"
    assert crude["shareLine"] == "10.0% of the fund's weight is in 1 holding that Crude oil reaches through FinLit's channel rules."
    assert crude["disclosed"] == 10.0 and rupee["share"] == 20.0 and rupee["disclosed"] == 20.0
    assert rupee["sectors"] == [{"name": "Information Technology", "share": 20.0}] and rupee["holdings"][0]["href"] == "/stocks/INFY"
    assert {s["id"] for s in v["stories"]} == {1, 2} and all(x["kindLabel"] == "Linked through the fund's holdings" for s in v["stories"] for x in s["links"])
    assert v["portfolio"]["asOf"] == "2026-11-30"


def test_a_fund_without_a_portfolio_or_without_placed_shares_says_why():
    v = L.assemble_fund("etf", "GOLDBEES", "Gold ETF", None, {}, {}, library(), heat(), NOW)
    assert v["coverage"] is None and v["drivers"] == [] and v["driversWhy"] == L.NO_PORTFOLIO and v["storiesEmpty"] == L.NO_STORY
    debt = {**PORT, "holdings": [h for h in PORT["holdings"] if h["assetClass"] != "equity" or h["sector"] == "Listed abroad"]}
    d = L.assemble_fund("fund", "1", "Debt fund", debt, {}, {}, library(), heat(), NOW)
    assert d["drivers"] == [] and d["driversWhy"] == L.NO_EQUITY and d["coverage"]["placed"] == 0.0


def test_a_holding_too_small_for_one_decimal_reads_under_a_tenth_never_zero():
    assert [L._pct(x) for x in (0.0, 0.03, 0.05, 8.594)] == ["0.0", "under 0.1", "0.1", "8.6"]


# ------------------------------------------------------------------------------------------------ a Sector Pulse group (D116) and Part 15's lines
def test_a_group_is_reached_by_rules_on_its_sector_industries_and_basic_industries():
    row = {"slug": "consumer-durables", "kind": "industry", "name": "Consumer Durables", "industries": ["Consumer Durables"]}
    facts = [{**FACT, "symbol": "ASIANPAINT", "company": "Asian Paints", "href": "/stocks/ASIANPAINT"}]
    v = L.assemble_sector("consumer-durables", row, library(), heat(), facts, NOW)
    assert [d["code"] for d in v["drivers"]] == ["crude-oil"] and v["drivers"][0]["routes"][0]["target"] == "Paints"
    assert v["drivers"][0]["facts"][0]["via"].startswith("Asian Paints: linked through raw materials")
    assert v["drivers"][0]["heat"][0]["sectorCode"] == "IN0202" and [s["id"] for s in v["stories"]] == [1]
    fin = L.assemble_sector("financial-services", {"slug": "financial-services", "kind": "sector", "name": "Financial Services"},
                            library(), heat(), [], NOW)
    assert [d["code"] for d in fin["drivers"]] == ["gold"] and fin["storiesEmpty"] == L.NO_STORY and fin["factsWhy"] == L.NO_FACT_GROUP
    none = L.assemble_sector("x", {"slug": "x", "kind": "industry", "name": "X", "industries": ["No such industry"]}, library(), heat(), [], NOW)
    assert none["drivers"] == [] and none["placeWhy"] and none["driversWhy"] == L.NO_RULE_GROUP


def test_card_lines_keep_only_what_reaches_the_page_and_the_company_lines_follow_the_plan():
    card = {"state": "card", "storyId": 1, "label": W.LABEL_AI_REVIEWED, "reviewed": True, "tierLabel": "Medium confidence",
            "sectors": [{"level": "basic_industry", "levelLabel": "Basic industry", "target": "Paints", "text": "Paint makers use crude-linked inputs.",
                         "driverName": "Crude oil", "effectLabel": "Headwind", "tierLabel": "Medium confidence"},
                        {"level": "industry", "levelLabel": "Industry", "target": "IT - Software", "text": "Software exporters bill in dollars."}],
            "companies": [{"symbol": "ASIANPAINT", "text": "Asian Paints reports 38% crude-linked materials.", "fact": "f1"},
                          {"symbol": "BERGEPAINT", "text": "Berger Paints reports its own share.", "fact": "f2"}]}
    v = asian()
    L.attach_cards(v, {1: card}, L.node_names(L.view_codes(v)), "ASIANPAINT")
    got = next(s for s in v["stories"] if s["id"] == 1)["cards"][0]
    assert [x["target"] for x in got["sectors"]] == ["Paints"] and [x["text"] for x in got["companies"]] == ["Asian Paints reports 38% crude-linked materials."]
    assert got["href"] == "/world/story/1" and got["label"] == W.LABEL_AI_REVIEWED
    assert next(s for s in v["stories"] if s["id"] == 9)["cards"] == []
    assert L.card_lines({"state": "insufficient"}, set(), None) is None


# ------------------------------------------------------------------------------------------------ wording
def _views():
    full = _full()
    yield full
    for lv in L.LEVELS:
        yield L.trim(full, lv, False, HELD)
    yield L.assemble_fund("fund", "119551", "Example Flexi Cap Fund", PORT, {"ASIANPAINT": "Paints"}, {"ASIANPAINT": {"input_import_share"}}, library(), heat(), NOW)
    yield L.assemble_fund("etf", "X", "X", None, {}, {}, library(), heat(), NOW)
    yield L.assemble_sector("consumer-durables", {"slug": "c", "kind": "industry", "name": "Consumer Durables", "industries": ["Consumer Durables"]},
                            library(), heat(), [], NOW)


def test_every_line_finlit_writes_here_describes_and_never_ranks_advises_or_claims_a_cause():
    consts = [L.TITLE, L.LABEL, L.NO_STORY, L.NO_CLASS, L.NO_RULE, L.NO_RULE_GROUP, L.NO_FACT, L.NO_FACT_GROUP, L.QUIET, L.LINE_STOCK, L.LINE_SECTOR,
              L.LINE_FUND, *L.METHOD, *L.KIND_LABEL.values(), *L.FUND_KIND_LABEL.values(), L.HEAT_LINE, L.STATS_CAPTION, L.LOCK_COMPANY, L.LOCK_GOLD,
              L.LOCK_PLATINUM, L.FUND_PLAN, L.SECTOR_PLAN, L.COVER_LINE, L.NO_PORTFOLIO, L.NO_EQUITY]
    texts = consts + [t for v in _views() for t in L.lines(v)]
    assert len(texts) > 60
    for t in texts:
        assert W.check(t, "sector_heat") == [] and W.check(t, "strict") == [], t
        assert "beneficiar" not in t.lower() and "forecast" not in t.lower().replace("not a forecast", ""), t
    assert W.check(L.DISCLAIMER, "desk") == [] and L.DISCLAIMER.endswith(W.DISCLAIMER)
    assert L.LABEL == "Exposure, not a forecast" and L.NO_STORY == "No world story linked in the last 7 days"


def test_the_pages_that_show_global_links_are_registered_for_finlit_ai():
    reads = {p.key: [r.route for r in p.reads] for p in SP.PAGES}
    assert "/api/world/links/stock/{symbol}" in reads["company_brief"] and "/api/world/links/sector/{id}" in reads["sector"]
    assert "/api/world/links/fund/{id}" in reads["funds"] and "/api/world/links/etf/{symbol}" in reads["etfs"]


# ------------------------------------------------------------------------------------------------ the routes
RT = datetime(2034, 6, 10, 6, 0, tzinfo=timezone.utc)      # the route tests' clock: far from every other test's stories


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
        await conn.execute("DELETE FROM news_items WHERE published_at BETWEEN '2034-06-01' AND '2034-06-30'")
        await conn.execute("DELETE FROM news_stories WHERE first_seen BETWEEN '2034-06-01' AND '2034-06-30'")
        await conn.execute("DELETE FROM company_exposure WHERE symbol = 'RELIANCE' AND extracted_by = 'test-647'")


async def _seed(store):  # noqa: F811
    """RELIANCE (its NSE place is in the test database: Refineries & Marketing): a story naming it 3 hours before the clock, a crude-oil story
    2 days before, and one accepted figure from its report."""
    await register.sync(store.pool)
    await C.sync_seed(store.pool)
    await CA.forget(store)
    out = {}
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO entities (id, name, kind, source) VALUES ('co:RELIANCE', 'Reliance Industries', 'company', 'test') ON CONFLICT (id) DO NOTHING")
        for key, hours, title, ents, driver in (("named", 3, "Reliance Industries signs a new crude supply deal", ["co:RELIANCE"], None),
                                                 ("crude", 48, "Brent crude climbs on supply worries", [], "crude-oil")):
            at = RT - timedelta(hours=hours)
            url = f"https://example.org/t647-{key}"
            iid = await conn.fetchval(
                "INSERT INTO news_items (source_id, dedup_hash, dedup_key, url, title, title_simhash, published_at, fetched_at, language, kind, tip_flag, "
                "outlet, country) VALUES ('et-markets', $1, $2, $2, $3, $4, $5, $5, 'en', 'media', false, 'The Economic Times', 'IN') RETURNING id",
                wire.digest(url), url, title, wire.simhash(title), at)
            sid = await conn.fetchval("INSERT INTO news_stories (title, first_seen, last_seen, lead_item, outlets, status, entities) "
                                      "VALUES ($1, $2, $2, $3, 1, 'open', $4::text[]) RETURNING id", title, at, iid, ents)
            await conn.execute("UPDATE news_items SET story_id = $1 WHERE id = $2", sid, iid)
            if driver:
                await conn.execute("INSERT INTO story_drivers (story_id, driver, method, methods, terms, score, items, rule_version, story_version) "
                                   "VALUES ($1, $2, 'keyword', '{keyword}', '{brent crude}', 0.9, 1, 'test', 1)", sid, driver)
            out[key] = sid
        await conn.execute(
            "INSERT INTO company_exposure (symbol, level, fy, type, metric, value, unit, basis, source_doc_url, source_title, page, cited_text, quote_check, extracted_by, "
            "status, verified_by, verified_at) VALUES ('RELIANCE', 'company', 2026, 'input_import_share', 'imported_materials', 72, 'pct', 'disclosed', "
            "'https://example.org/ril-ar.pdf', 'Integrated Annual Report 2025-26', 205, 'Imported raw materials were 72%', 'found', 'test-647', 'verified', "
            "'test-647', now())")
    return out


@pytest.mark.asyncio
async def test_the_stock_route_gate_plans_switch_cache_and_unknown_names(app, anon, monkeypatch):  # noqa: F811
    store = app.state.store
    await _clean(store)
    ids = await _seed(store)
    monkeypatch.setattr(LA, "clock", lambda: RT)
    monkeypatch.setattr(HA, "clock", lambda: RT)
    await _desk(app, False)
    await _switch(app, "world_company_stats", False)
    free = await signed_in(app, "links-free@example.com")
    eq = await signed_in(app, "links-eq@example.com", plan="equity")
    gold = await signed_in(app, "links-gold@example.com", plan="gold")
    plat = await signed_in(app, "links-plat@example.com", plan="platinum")
    try:
        for c in (anon, free, gold):                                  # closed: desk_closed for every member, whatever the plan
            r = await c.get("/api/world/links/stock/RELIANCE")
            assert r.status_code == 403 and r.json()["detail"]["status"] == "desk_closed"
        admin = await _admin(app, "links-admin@example.com")
        r = await admin.get("/api/world/links/stock/reliance")
        assert r.status_code == 200 and r.headers["cache-control"] == "private, no-store" and "Cookie" in r.headers["vary"]
        body = r.json()
        assert body["level"] == "admin" and body["locked"] == {} and body["label"] == "Exposure, not a forecast"
        assert body["place"]["basicIndustry"] == "Refineries & Marketing"
        by = {s["id"]: s for s in body["stories"]}
        assert by[ids["named"]]["how"] == "direct" and by[ids["named"]]["href"] == f"/world/story/{ids['named']}"
        crude = by[ids["crude"]]
        assert [x["kind"] for x in crude["links"]] == ["filing", "rule"]
        assert crude["links"][0]["line"] == ("Crude oil: linked through imported raw materials, share of raw materials: 72% "
                                             "(Integrated Annual Report 2025-26, FY26, p. 205)")
        assert crude["links"][1]["line"].startswith("Crude oil reaches Refineries & Marketing (basic industry) through the")
        d = next(x for x in body["drivers"] if x["code"] == "crude-oil")
        assert d["active"] and d["heat"] and d["heat"][0]["sectorCode"] == "IN0301" and body["facts"][0]["source"]["page"] == 205
        assert body["stats"]["company"]["why"] and "held" not in body["stats"]["company"]      # an administrator always sees company statistics
        assert (await admin.get("/api/world/links/stock/NOSUCHCO")).status_code == 404
        assert (await admin.get("/api/world/links/stock/bad%20sym")).status_code == 404
        # the desk opens: visitors and the Free plan get the sector part; Equity the company part; Gold the heat; Platinum the held reason
        await _desk(app, True)
        for c in (anon, free):
            r = await c.get("/api/world/links/stock/RELIANCE")
            b = r.json()
            assert r.status_code == 200 and r.headers["cache-control"] == "private, max-age=60"
            assert [s["id"] for s in b["stories"]] == [ids["crude"]] and [x["kind"] for x in b["stories"][0]["links"]] == ["rule"]
            assert b["facts"] == [] and b["locked"]["company"]["stories"] == 1 and b["locked"]["company"]["facts"] == 1 and b["stats"] is None
        e = (await eq.get("/api/world/links/stock/RELIANCE")).json()
        assert {s["how"] for s in e["stories"]} == {"direct", "filing"} and e["facts"] and e["stats"] is None and "gold" in e["locked"]
        assert all(x["heat"] == [] for x in e["drivers"])
        g = (await gold.get("/api/world/links/stock/RELIANCE")).json()
        assert next(x for x in g["drivers"] if x["code"] == "crude-oil")["heat"] and g["stats"]["sector"] and "company" not in g["stats"]
        p = (await plat.get("/api/world/links/stock/RELIANCE")).json()
        assert p["stats"]["company"] == {"rows": [], "events": [], "why": HELD, "held": True}
        await _switch(app, "world_company_stats", True)
        p = (await plat.get("/api/world/links/stock/RELIANCE")).json()
        assert "held" not in p["stats"]["company"] and p["stats"]["company"]["why"]
        # one cached copy for every reader, retired by the exposure review's next generation
        keys = [k async for k in store.redis.scan_iter(match=f"{LA.KEY}:*:stock:RELIANCE:{RT:%Y%m%d%H}")]
        assert len(keys) == 1
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM company_exposure WHERE symbol = 'RELIANCE' AND extracted_by = 'test-647'")
        assert (await eq.get("/api/world/links/stock/RELIANCE")).json()["facts"]          # still the cached copy
        await store.redis.incr(XA.GEN_KEY)
        assert (await eq.get("/api/world/links/stock/RELIANCE")).json()["facts"] == []
    finally:
        await _desk(app, False)
        await _switch(app, "world_company_stats", False)
        await _clean(store)


@pytest.mark.asyncio
async def test_the_fund_etf_and_sector_routes_follow_their_own_plans(app, anon, monkeypatch):  # noqa: F811
    store = app.state.store
    monkeypatch.setattr(LA, "clock", lambda: RT + timedelta(days=3))
    monkeypatch.setattr(HA, "clock", lambda: RT + timedelta(days=3))
    await _desk(app, False)
    free = await signed_in(app, "links-f-free@example.com")
    mf = await signed_in(app, "links-f-mf@example.com", plan="mfetf")
    gold = await signed_in(app, "links-f-gold@example.com", plan="gold")
    eq = await signed_in(app, "links-f-eq@example.com", plan="equity")

    async def port(pool, key):
        return PORT if str(key) == "647001" else None
    monkeypatch.setattr("finlit.portfolios.get_portfolio", port)
    monkeypatch.setattr(LA, "board", lambda show: {"rows": [{"slug": "consumer-durables", "kind": "industry", "name": "Consumer Durables",
                                                             "industries": ["Consumer Durables"]}]})
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO mf_schemes (code, name, amc, scheme_type, category, plan, option_class, family) VALUES "
                           "(647001, 'Example Flexi Cap Fund - Direct Plan - Growth', 'Example AMC', 'Open Ended', 'Equity: Flexi Cap', 'Direct', "
                           "'Growth', 'f647001') ON CONFLICT (code) DO NOTHING")
    try:
        for path in ("/api/world/links/fund/647001", "/api/world/links/etf/GOLDBEES", "/api/world/links/sector/consumer-durables"):
            r = await mf.get(path)
            assert r.status_code == 403 and r.json()["detail"]["status"] == "desk_closed", path
        await _desk(app, True)
        for c in (anon, free, eq):
            r = await c.get("/api/world/links/fund/647001")
            assert r.status_code == 403 and r.json()["detail"]["status"] == "plan_required" and r.json()["detail"]["plan"] == "mfetf"
        r = await mf.get("/api/world/links/fund/647001")
        b = r.json()
        assert r.status_code == 200 and b["coverage"]["placed"] == 30.0 and b["name"].startswith("Example Flexi Cap") and b["drivers"]
        lib_order = [d["code"] for d in (await CA.lib(SimpleNamespace(app=app)))["drivers"]]
        assert [d["code"] for d in b["drivers"]] == [c for c in lib_order if c in {d["code"] for d in b["drivers"]}]   # the library's order
        assert b["coverage"]["line"].startswith("30.0% of the fund's weight") and r.headers["cache-control"] == "private, max-age=60"
        assert (await mf.get("/api/world/links/fund/999999999")).status_code == 404
        assert (await mf.get("/api/world/links/fund/abc")).status_code == 404
        assert (await mf.get("/api/world/links/etf/NOSUCHETF")).status_code == 404
        for c in (anon, free, mf, eq):
            r = await c.get("/api/world/links/sector/consumer-durables")
            assert r.status_code == 403 and r.json()["detail"]["plan"] == "gold"
        s = (await gold.get("/api/world/links/sector/consumer-durables")).json()
        assert s["kind"] == "sector" and s["name"] == "Consumer Durables" and s["drivers"][0]["routes"][0]["target"] == "Paints"
        assert s["show"] == "industries" and s["stats"]["sector"] is not None
        assert (await gold.get("/api/world/links/sector/no-such-group")).status_code == 404
        assert (await gold.get("/api/world/links/sector/Bad_Slug!")).status_code == 404
    finally:
        await _desk(app, False)
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM mf_schemes WHERE code = 647001")


# ------------------------------------------------------------------------------------------------ the frontend's fixture is this assembly
FIXTURE = Path(__file__).resolve().parents[2] / "frontend" / "src" / "components" / "world" / "links647.fixture.json"


def fixture_views():
    full = _full()
    full["stories"][1]["cards"] = [{"label": "AI-assisted · reviewed", "reviewed": True, "tierLabel": "Medium confidence", "href": "/world/story/1",
                                    "sectors": [{"text": "Paint makers use crude-linked inputs, FinLit's rule says.", "driverName": "Crude oil",
                                                 "target": "Paints", "level": "Basic industry", "effectLabel": "Headwind", "tierLabel": "Medium confidence"}],
                                    "companies": [{"text": "Asian Paints reports 38% crude-linked materials.", "fact": "f1"}]}]
    full["stats"]["sector"]["rows"] = [{"driver": "crude-oil", "factor": "brent", "status": "ok",
                                         "line": "Over 248 sessions from 2 Dec 2025 to 9 Dec 2026, Paints moved on average -0.31% with each 1% move in Brent crude."}]
    return {
        "admin": L.trim(full, "admin", True, HELD), "free": L.trim(full, "free", False, HELD), "platinumHeld": L.trim(full, "platinum", False, HELD),
        "empty": L.trim(asian(stories=[], direct=[], facts=()), "equity", False, HELD),
        "fund": L.assemble_fund("fund", "119551", "Example Flexi Cap Fund", PORT, {"ASIANPAINT": "Paints"}, {"ASIANPAINT": {"input_import_share"}},
                                library(), heat(), NOW),
        "sector": L.assemble_sector("consumer-durables", {"slug": "consumer-durables", "kind": "industry", "name": "Consumer Durables",
                                                          "industries": ["Consumer Durables"]}, library(), heat(),
                                    [{**FACT, "symbol": "ASIANPAINT", "company": "Asian Paints", "href": "/stocks/ASIANPAINT"}], NOW),
    }


def test_the_frontend_fixture_is_this_assembly_word_for_word():
    """frontend/src/components/world/globalLinks647.test.tsx renders these answers; they must be exactly what the backend assembles (set
    WRITE_FIXTURE_647=1 to write the file again after a deliberate change)."""
    body = json.dumps(fixture_views(), ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    if os.environ.get("WRITE_FIXTURE_647"):
        FIXTURE.write_text(body)
    assert FIXTURE.read_text() == body
