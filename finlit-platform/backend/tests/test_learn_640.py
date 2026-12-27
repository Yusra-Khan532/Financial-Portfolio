"""Task #640: FinLit Learn, Phase 1 (the team's developer pack v2, 11 Dec 2026). The doc list and loader (spec 3, 13.1), the templates (spec 4), the
access rules and the leak test (spec 9, 13.2; the pack's reference/tests ported), the checks (spec 11, 13.3), FinLit AI chunks and routing (spec 10),
search (spec 7, 13.4), "New" marks (13.6), the endpoints, Moving now (13.10), E1/E2/E5/E6 (13.8), the crawler HTML and the sitemap (spec 3)."""

import re
import shutil
import tempfile
from collections import Counter
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI

from finlit import p2a_flags, seo
from finlit.learn import access, checks, chunker, content, knowledge, loader, pack, templates, tree
from finlit.learn import api as learn_api
from finlit.web import mount_frontend
from test_auth import ORIGIN, app, new_client, signed_in  # noqa: F401  (fixtures + helpers)
from test_news_journal_535 import INDEX
from test_integration import ingested, store  # noqa: F401
from test_seo import every_sitemap  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PSB = content.PSB
AD = content.AD
ALLOW = checks.ALLOW
pg = pytest.mark.integration


@pytest.fixture(autouse=True)
def _fresh_switch():
    p2a_flags.reset()
    learn_api.CITES.clear()
    yield
    p2a_flags.reset()


def checked(doc_id, view="quick"):
    return loader.checked(content.stored(doc_id, view))[0]


# ------------------------------------------------------------------------------------------------ the doc list (spec 3, 13.1)
def test_the_tree_is_12_22_59_197_from_the_nse_file_with_no_duplicate_address():
    docs = tree.doc_list()
    assert tree.counts(list(docs)) == {"macro": 12, "sector": 22, "industry": 59, "sub": 197}
    assert len(docs) == 635          # the pack's 383 pages, the repo's 53 concept docs (B42-B94) and the 199 Knowledge Centre rows (K001-K199)
    assert not [s for s, n in Counter(d["slug"] for d in docs).items() if n > 1]
    for d in docs:      # the slug rule, and no reserved name directly under /learn or /learn/sectors
        parts = d["slug"].split("/")
        assert re.fullmatch(r"/learn(/[a-z0-9]+(-[a-z0-9]+)*)+", d["slug"]), d["slug"]
        assert parts[2] not in tree.RESERVED or parts[2] in ("sectors", "economy", "indices", "tools", "knowledge"), d["slug"]
        if parts[2] == "sectors" and len(parts) > 3:
            assert parts[3] not in tree.RESERVED - {"map"}, d["slug"]
        assert not re.search(r"(19|20)\d\d|/(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\b", d["slug"]), d["slug"]   # no month or year in an address


def test_doc_ids_come_from_the_address_and_codes_from_the_nse_file():
    d = tree.by_slug()["/learn/sectors/financial-services/banks/private-sector-bank"]
    assert d["doc_id"] == PSB and d["code"] == "IN050102002"
    assert tree.by_slug()["/learn/sectors/map/financial-services"]["doc_id"] == "A-M-financial-services"


def test_a_single_child_sub_industry_opens_its_industry():
    singles = [d for d in tree.doc_list() if d.get("canonical")]
    assert singles and all(d["level"] == "sub" for d in singles)
    ad_sub = next(d for d in singles if d["parent_id"] == AD)
    assert ad_sub["canonical"] == tree.by_id()[AD]["slug"] == "/learn/sectors/capital-goods/aerospace-defense"


def test_every_page_of_the_pack_is_published_with_its_path_from_the_sheet():
    """Task #723 (the Learn pack v44): 383 pages, every one written and published: 290 tree pages, 41 economy docs (B01-B41), 7 index docs (C01-C07)
    and 45 tool guides (D01-D45), at the paths the pack's sheet and doc_list_non_tree.csv give."""
    from finlit.learn import pack
    p1 = tree.phase1()
    # 21 Dec 2026 (the owner): D45, Connect AI assistants, is written but kept unpublished while /mcp is for administrators only (tree.UNPUBLISHED)
    assert set(tree.UNPUBLISHED) == {"D45"}
    # 383 pack pages + 53 concept docs, plus the Knowledge Centre documents written so far (a K row without its file is a draft, phase 2)
    from finlit.learn import knowledge
    k_written = len(knowledge.files())
    assert len(tree.doc_list()) == 635 and len(p1) == 436 - len(tree.UNPUBLISHED) + k_written
    fam = Counter(d["family"] for d in tree.doc_list())
    assert dict(fam) == tree.EXPECTED_FAMILIES == {"A": 290, "B": 94, "C": 7, "D": 45, "K": 199}
    assert {d["doc_id"] for d in p1 if d["family"] == "K"} == set(knowledge.files())
    assert Counter(d["family"] for d in p1)["D"] == 44
    assert sorted(d["doc_id"] for d in p1 if d["family"] == "B") == [f"B{i:02d}" for i in range(1, 95)]
    assert sorted(d["doc_id"] for d in p1 if d["family"] == "C") == [f"C{i:02d}" for i in range(1, 8)]
    assert sorted(d["doc_id"] for d in p1 if d["family"] == "D") == [f"D{i:02d}" for i in range(1, 45)]
    k_paths = {r["doc_id"]: r["path"] for r in knowledge.registry()}
    for d in p1:
        if d["family"] == "K":                                        # the Knowledge Centre: the address from its list (knowledge_docs.csv)
            assert d["slug"] == k_paths[d["doc_id"]], d["slug"]
            continue
        want = {"B": "/learn/economy/", "C": "/learn/indices/", "D": "/learn/tools/"}.get(d["family"], "/learn/sectors/")
        assert d["slug"] == want + d["code"] if d["family"] != "A" else d["slug"].startswith(want), d["slug"]
    sheet = pack.manifest()["page"]                                   # every page's address and page key, from the pack
    assert pack.manifest()["pack"] == "v44" and pack.manifest()["files"] == 610 and len(sheet) == 383
    concepts = set(pack.concept_files())                              # the repo's concept docs are not in the pack's sheet
    assert concepts == {f"B{i}" for i in range(42, 95)} and not concepts & {v["doc_id"] for v in sheet.values()}       # never an id the pack uses
    assert set(sheet) == {d["slug"] for d in tree.doc_list() if d["doc_id"] not in concepts and d["family"] != "K"}
    assert {d["slug"] for d in tree.doc_list() if d["family"] == "K"} == set(k_paths.values())      # family K: exactly its list
    assert all(sheet[d["slug"]]["doc_id"] == d["doc_id"] and sheet[d["slug"]]["key"] for d in p1 if d["doc_id"] not in concepts and d["family"] != "K")
    assert tree.by_slug()["/learn/indices/nifty-50"]["doc_id"] == "C01" and tree.by_slug()["/learn/tools/stock-screener"]["doc_id"] == "D01"
    assert tree.by_id()["B41"]["slug"] == "/learn/economy/mutual-fund-categories" and tree.by_id()["B36"]["name"] == "Income tax and capital gains tax"
    team_full = {k[0] for k in pack._index() if k[1] == "full"}       # the team pack's Full reports (a session's hand-written A3-extra deep report is not one)
    assert sum(1 for d in p1 if d["doc_id"] in team_full) == 227 and tree.by_id()["A-M-energy"]["full_report"]
    groups = Counter(d["group"] for d in p1 if d["family"] == "D")
    assert groups == {"Discover": 8, "Company 360": 7, "Quant Lab": 8, "Track & manage": 6, "Follow the market": 10, "Learn & connect": 5}   # 21 Dec 2026: Connect AI assistants unpublished


def test_the_doc_list_csv_is_the_packs_and_its_search_words_reach_search():
    import csv
    rows = list(csv.DictReader(open(ROOT / "backend" / "finlit" / "learn" / "data" / "doc_list_non_tree.csv", encoding="utf-8")))
    assert Counter(r["family"] for r in rows) == {"B": 41, "C": 7, "D": 45}
    syn = learn_api._syn()
    for r in rows:
        for w in [x.strip() for x in r["synonyms"].split(";") if x.strip()]:
            if r["doc_id"] in tree.UNPUBLISHED:     # 21 Dec 2026: not published, so not in search
                assert r["slug"] not in syn
                continue
            assert w in syn[r["slug"]], (r["doc_id"], w)
            assert r["slug"] in [h["to"] for h in learn_api.rank_docs(w, [])] or len(learn_api.rank_docs(w, [])) == 12, (r["doc_id"], w)
    # the six new economy docs of v44, found by their own words
    for q, want in (("capital gains", "/learn/economy/income-tax-and-capital-gains"), ("gst council", "/learn/economy/gst-rates-and-council"),
                    ("production linked incentive", "/learn/economy/pli-and-infrastructure"), ("china gdp", "/learn/economy/global-growth-and-china"),
                    ("hormuz", "/learn/economy/west-asia-hormuz-and-shipping"), ("flexi cap", "/learn/economy/mutual-fund-categories"),
                    ("nifty 50", "/learn/indices/nifty-50"), ("sensex", "/learn/indices/sensex"), ("sip calculator", "/learn/tools/sip-calculator"),
                    ("stress lab", "/learn/tools/stress-lab")):
        assert learn_api.rank_docs(q, [])[0]["to"] == want, q
    tools = [h for h in learn_api.rank_docs("quant lab", [])]
    assert tools and all(h["level"] == "tool" for h in tools)


def test_economy_groups_hold_all_41_docs_once_in_the_previews_order():
    ids = [i for _, g in content.ECON_GROUPS for i in g]          # the pack's 41 and the repo's concept docs B42-B52
    assert sorted(ids) == [f"B{i:02d}" for i in range(1, 95)] and len(ids) == len(set(ids)) == 94
    assert content.GROUP_OF["B42"] == content.GROUP_OF["B43"] == "RBI and rates"
    assert {content.GROUP_OF[f"B{i}"] for i in (44, 45, 46, 47, 52)} == {"Rules for investors"}
    assert [content.GROUP_OF[f"B{i}"] for i in range(48, 52)] == ["Inflation", "Banks and jobs", "World", "Trade and the rupee"]
    assert content.GROUP_OF["B53"] == content.GROUP_OF["B54"] == content.GROUP_OF["B55"] == content.GROUP_OF["B56"] == content.GROUP_OF["B57"] == "World"
    assert content.GROUP_OF["B58"] == "Rules for investors" and content.GROUP_OF["B59"] == "Whole market" and content.GROUP_OF["B60"] == "Rules for investors" and content.GROUP_OF["B61"] == "Whole market" and content.GROUP_OF["B62"] == "Rules for investors" and content.GROUP_OF["B63"] == "Inflation" and content.GROUP_OF["B64"] == "Spending and demand" and content.GROUP_OF["B65"] == "Trade and the rupee" and content.GROUP_OF["B66"] == "Trade and the rupee" and content.GROUP_OF["B67"] == "Whole market" and content.GROUP_OF["B68"] == "Whole market" and content.GROUP_OF["B69"] == "Inflation" and content.GROUP_OF["B70"] == "Whole market" and content.GROUP_OF["B71"] == "Rules for investors" and content.GROUP_OF["B72"] == "Whole market" and content.GROUP_OF["B73"] == "World" and content.GROUP_OF["B74"] == "World" and content.GROUP_OF["B75"] == "World" and content.GROUP_OF["B76"] == "Whole market" and content.GROUP_OF["B77"] == "Whole market" and content.GROUP_OF["B78"] == "Whole market" and content.GROUP_OF["B79"] == "Whole market" and content.GROUP_OF["B80"] == "World" and content.GROUP_OF["B81"] == "Government" and content.GROUP_OF["B82"] == "Rules for investors" and content.GROUP_OF["B83"] == "World" and content.GROUP_OF["B84"] == "Rules for investors" and content.GROUP_OF["B85"] == "Whole market" and content.GROUP_OF["B86"] == "Rules for investors" and content.GROUP_OF["B87"] == "Trade and the rupee" and content.GROUP_OF["B88"] == "Whole market" and content.GROUP_OF["B89"] == "Whole market" and content.GROUP_OF["B90"] == "Whole market" and content.GROUP_OF["B91"] == "Rules for investors" and content.GROUP_OF["B92"] == "Whole market" and content.GROUP_OF["B93"] == "Rules for investors" and content.GROUP_OF["B94"] == "Rules for investors"
    assert content.GROUP_OF["B36"] == content.GROUP_OF["B37"] == content.GROUP_OF["B38"] == "Government"
    assert content.GROUP_OF["B39"] == content.GROUP_OF["B40"] == "World" and content.GROUP_OF["B41"] == "Money flows"


def test_every_section_keeps_the_templates_access_and_the_pack_never_disagrees():
    from finlit.learn import pack
    for doc_id, view in content.every_view():
        raw = pack.doc(doc_id, view)
        built = content.stored(doc_id, view)
        assert [s["key"] for s in built["sections"]] == [s["key"] for s in raw["sections"]], (doc_id, view)
        for a, b in zip(raw["sections"], built["sections"]):
            assert a["access"] == b["access"], (doc_id, view, a["key"])
    # indices: what is in it and how to read it free, the numbers on Gold; tool guides: free for everyone
    c01 = {s["key"]: s["access"] for s in content.stored("C01")["sections"]}
    assert c01 == {"glance": "free", "what": "free", "top": "paid", "mix": "paid", "val": "paid", "ret": "paid", "faq": "free", "src": "free"}
    for d in tree.phase1():
        if d["family"] == "D":
            assert [(s["key"], s["access"]) for s in content.stored(d["doc_id"])["sections"]] == [("shows", "free"), ("read", "free"), ("plan", "free"), ("faq", "free")]


def test_the_tool_guides_carry_the_packs_owner_decision_notes_as_written():
    """Checklist point 10 (decide, don't ask): the guides publish with the pack's one-line notes where a tool page or the FAQ differs from the plan
    table, exactly as the pack has them."""
    from finlit.learn import pack
    noted = []
    for d in tree.phase1():
        if d["family"] != "D":
            continue
        raw = next(s for s in pack.doc(d["doc_id"])["sections"] if s["key"] == "plan")["body_html"]
        built = next(s for s in content.stored(d["doc_id"])["sections"] if s["key"] == "plan")["body_html"]
        notes = [n for n in re.findall(r"[^.<>]*(?:reconciling|the plan table lists)[^<]*", raw)]
        if notes:
            noted.append(d["doc_id"])
            assert all(n in built for n in notes), d["name"]
    # query builder baskets, reverse valuation, forecasting, alerts and the browser extension (Connect AI assistants, D45, unpublished since 21 Dec 2026)
    assert noted == ["D03", "D17", "D18", "D29", "D44"], noted


# ------------------------------------------------------------------------------------------------ templates (spec 4)
def test_t1_quick_view_has_16_sections_and_rule_o_for_order_driven_industries():
    t1 = [s["key"] for s in templates.sections("T1")]
    assert len(t1) == 16 and t1[10] == "buy" and "pol" in t1
    od = [s["key"] for s in templates.sections("T1", order_driven=True)]
    assert len(od) == 16 and od[10] == "ob" and od[11] == "buy" and "pol" not in od
    assert tree.by_id()[AD]["order_driven"] and not tree.by_id()["A-I-financial-services--banks"]["order_driven"]


def test_full_report_core_and_industry_extras():
    banks = [s["key"] for s in templates.sections("T1-D", extras="banks")]
    assert banks[0] == "key" and banks[1] == "num" and len(banks) == 15
    od = [s["key"] for s in templates.sections("T1-D", order_driven=True, extras="order_driven")]
    assert od[1] == "seg" and len(od) == 18


def test_every_section_opens_with_a_free_or_paid_access_and_free_sections_are_the_specs():
    t = {s["key"]: s["access"] for s in templates.sections("T1")}
    assert {k for k, a in t.items() if a == "free"} == {"glance", "changed", "what", "faq", "src"}


# ------------------------------------------------------------------------------------------------ FinLit AI (spec 10)
def test_routing_maps_plain_words_and_question_words():
    syn = learn_api._syn()
    assert chunker.route("what is retail inflation now", None, syn)[0][0] == "/learn/economy/cpi-inflation"
    assert chunker.route("factory output last month", None, syn)[0][0] == "/learn/economy/iip"
    assert "/learn/economy/trade-policy-and-tariffs" in chunker.route("US tariffs on India", None, syn)[0]
    assert "ind" in chunker.route("which indicators matter")[1]


def test_chunks_skip_held_and_unwritten_sections():
    d = checked(PSB)
    ch = chunker.chunks(d, "2026-12-09")
    keys = {c["section_key"] for c in ch}
    assert not keys & {s["key"] for s in d["sections"] if s.get("held") or s.get("writing")}
    assert all(c["doc_id"] == PSB and c["as_of"] == "2026-12-09" and c["chunk_id"].startswith(PSB + "#") for c in ch)


def test_citation_chips_open_the_exact_section():
    from finlit.ask.pages import page_links
    from finlit.ask.site_pages import page_for_path, page_note
    pg_, args = page_for_path("/learn/economy/cpi-inflation")
    assert pg_.key == "learn_docs" and args == {"id": "/learn/economy/cpi-inflation"}
    _, first = page_note("/learn/economy/cpi-inflation", "Explain 'At a glance' in plain words")
    assert first == ("learn_docs", {"id": "/learn/economy/cpi-inflation", "query": "Explain 'At a glance' in plain words"})
    learn_api.CITES["/learn/economy/cpi-inflation#glance"] = "2026-10-31"
    links = page_links([("read_finlit_page", {"page": "learn_docs", **first[1]})])
    assert links == [{"to": "/learn/economy/cpi-inflation#glance", "label": "From CPI inflation (retail) › At a glance · 31 Oct 2026"}]


# ------------------------------------------------------------------------------------------------ search (spec 7)
def test_search_ranks_docs_by_spec_and_finds_plain_words():
    assert learn_api.rank_docs("retail inflation", [])[0]["to"] == "/learn/economy/cpi-inflation"
    assert learn_api.rank_docs("factory output", [])[0]["to"] == "/learn/economy/iip"
    assert learn_api.rank_docs("tariffs", [])[0]["to"] == "/learn/economy/trade-policy-and-tariffs"
    comp = {"kind": "company", "symbol": "BANKX", "name": "Bank X", "title": "Bank X", "to": "/learn/sectors/financial-services/banks/private-sector-bank",
            "sub": "Opens its doc: Private Sector Bank"}
    res = learn_api.rank_docs("bank", [comp])
    # a title that starts with the word: the docs first (Banks, and since v44 Bank credit and deposits), then the company Bank X; the docs whose
    # search words hold the word follow, by kind
    titles = [r["title"] for r in res]
    assert set(titles[:2]) == {"Banks", "Bank credit and deposits"} and titles[2] == "Bank X"
    assert all(r["kind"] == "doc" for r in res[:titles.index("Bank X")])


def test_a_synonym_matches_as_whole_words_and_a_query_from_a_words_start():
    """The coordinator's ruling, 26 Dec 2026: B91's short synonyms answered "navratna" and "interest rates" through a substring test."""
    hit = learn_api._syn_hit
    assert hit("what is nav", "nav") and hit("nav", "nav") and hit("stock splits", "stock split")
    assert not hit("navratna", "nav") and not hit("interest rates", "ter") and not hit("inside trading", "sid")
    assert hit("divid", "dividend") and hit("split", "stock split") and not hit("ivid", "dividend")
    assert [r["to"] for r in learn_api.rank_docs("navratna", [])] == []


def test_reading_time_is_230_words_a_minute_plus_2_seconds_a_table_row():
    secs = [{"lead": "one two", "body_html": "<p>" + "w " * 460 + "</p><table><tr><td>a</td></tr>" + "<tr><td>b</td></tr>" * 29 + "</table>"}]
    r = learn_api.reading(secs)
    assert r["table_rows"] == 30 and r["minutes"] == 3 and r["answers_minutes"] == 1   # 462 words = 2.01 min, + 60 s of rows, rounded (the preview's readMins)


# ------------------------------------------------------------------------------------------------ the database and the endpoints
async def _seed(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM doc_visit")
        await conn.execute("DELETE FROM doc_follow")
        await conn.execute("DELETE FROM doc_question_log")
        for sym, name, row in (("HDFCBANK", "HDFC Bank Ltd", ("Financial Services", "Financial Services", "Banks", "Private Sector Bank")),
                               ("BEL", "Bharat Electronics Ltd", ("Capital Goods", "Capital Goods", "Aerospace & Defense", "Aerospace & Defense"))):
            await conn.execute("INSERT INTO companies (symbol, name) VALUES ($1, $2) ON CONFLICT (symbol) DO UPDATE SET name = EXCLUDED.name", sym, name)
            await conn.execute("""INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version)
                                  VALUES ($1, $2, $3, $4, $5, 'test', 1) ON CONFLICT (symbol) DO UPDATE SET macro_sector = EXCLUDED.macro_sector,
                                  sector = EXCLUDED.sector, industry = EXCLUDED.industry, basic_industry = EXCLUDED.basic_industry""", sym, *row)
    return await loader.sync(store.pool, force=True)


@pg
async def test_the_loader_writes_every_doc_and_phase_1_sections(store):  # noqa: F811
    got = await _seed(store)
    assert got["docs"] == 635 and got["held"] == 0 and got["changes"] > 0
    async with store.pool.acquire() as conn:
        lv = dict(await conn.fetch("SELECT level, count(*) FROM doc GROUP BY level"))
        assert (lv["macro"], lv["sector"], lv["industry"], lv["sub"]) == (12, 22, 59, 197)
        assert await conn.fetchval("SELECT count(*) FROM doc WHERE status = 'live'") == len(tree.phase1())
        assert await conn.fetchval("SELECT count(DISTINCT doc_id) FROM doc_section WHERE is_current") == len({d for d, _ in content.every_view()})
        # the AI index has the page's version (spec 10.1) and only what the page shows
        bad = await conn.fetchval("""SELECT count(*) FROM ai_chunk c WHERE page_version <> (SELECT max(version) FROM doc_section s WHERE s.doc_id = c.doc_id
                                     AND s.view = c.view AND s.is_current)""")
        assert bad == 0
        assert not await conn.fetchval("""SELECT count(*) FROM ai_chunk c JOIN doc_section s ON s.doc_id = c.doc_id AND s.view = c.view
                                          AND s.section_key = c.section_key AND s.is_current WHERE s.held OR s.writing""")
        assert await conn.fetchval("SELECT count(*) FROM check_result WHERE level = 'error'") == 0          # the v44 text passes every check
        # 589 views in the team's pack (590 before D45, Connect AI assistants, was unpublished on 21 Dec 2026), plus one Full view for each
        # A3-extra doc whose first Full report is a session's hand-written deep report (A3-even-2, ranks 228-245), plus the Quick view of
        # each repo concept doc (learn/data/concepts/, B42 onwards)
        from finlit.learn import pack
        extra_full = [d for d in pack.deep_ids() if (d, "full") not in pack._index()]
        assert await conn.fetchval("SELECT count(DISTINCT (doc_id, view)) FROM doc_section WHERE is_current") == len(content.every_view()) == 589 + len(extra_full) + len(pack.concept_files()) + len(pack.knowledge_files())
        fam = dict(await conn.fetch("SELECT family, count(*) FROM doc WHERE status = 'live' GROUP BY family"))
        assert fam == {"A": 290, "B": 94, "C": 7, "D": 44, **({"K": len(pack.knowledge_files())} if pack.knowledge_files() else {})}   # B42-B57: concept docs; 21 Dec 2026: D45 written but unpublished (tree.UNPUBLISHED)
        n = await conn.fetchval("SELECT count(*) FROM doc_change")
        ver = await conn.fetch("SELECT doc_id, view, section_key, version FROM doc_section WHERE is_current ORDER BY 1, 2, 3")
    again = await loader.sync(store.pool)
    assert again == {"skipped": True}
    await loader.sync(store.pool, force=True)
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM doc_change") == n          # a reload never adds a line twice
        # unchanged text keeps its version (compared with the first load: a test database kept between runs may already be past version 1)
        assert await conn.fetch("SELECT doc_id, view, section_key, version FROM doc_section WHERE is_current ORDER BY 1, 2, 3") == ver


@pg
async def test_the_switch_hides_the_routes_from_everyone_but_administrators(app):  # noqa: F811
    await _seed(app.state.store)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE feature_flags SET enabled = false WHERE name = 'learn_docs'")
    p2a_flags.reset()
    async with new_client(app) as c:
        assert (await c.get("/api/learn/hub")).status_code == 404
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE feature_flags SET enabled = true WHERE name = 'learn_docs'")
    p2a_flags.reset()
    async with new_client(app) as c:
        assert (await c.get("/api/learn/hub")).status_code == 200


@pg
async def test_migration_seeds_the_switch_on(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = 'learn_docs'") is True


@pg
async def test_a_doc_for_each_plan_never_carries_what_the_plan_cannot_open(app):  # noqa: F811
    await _seed(app.state.store)
    path = "/learn/sectors/financial-services/banks/private-sector-bank"
    d = checked(PSB)
    async with new_client(app) as c:
        out = (await c.get("/api/learn/doc", params={"path": path})).json()
    assert out["plan"] == "out" and access.leaked(d, out) == [] and not out["ai_on"]
    you = next(s for s in out["sections"] if s["key"] == "you")
    assert you["lead"].startswith("Sign in to see your holdings") and "data" not in you
    assert out["disclaimer"] == "Information only, not investment advice."
    assert out["breadcrumb"][0] == {"name": "Learn", "to": "/learn"} and [c["name"] for c in out["breadcrumb"][1:]] == ["Financial Services (map)", "Financial Services", "Banks"]
    for plan, want in (("free", "free"), ("gold", "gold"), ("platinum", "plat"), ("combined", "free")):
        c = await signed_in(app, f"{plan}640@example.com", plan=plan)
        try:
            got = (await c.get("/api/learn/doc", params={"path": path})).json()
            assert got["plan"] == want and access.leaked(d, got) == [], plan
            assert got["ai_on"] == (plan in ("gold", "platinum", "combined"))
            full = (await c.get("/api/learn/doc", params={"path": path, "view": "full"})).json()
            assert full["view"] == "full" and access.leaked(checked(PSB, "full"), full) == []
        finally:
            await c.aclose()


@pg
async def test_a_single_child_sub_industry_redirects_and_an_unpublished_doc_is_404(app):  # noqa: F811
    await _seed(app.state.store)
    async with new_client(app) as c:
        r = await c.get("/api/learn/doc", params={"path": "/learn/sectors/capital-goods/aerospace-defense/aerospace-defense"})
        assert r.json() == {"redirect": "/learn/sectors/capital-goods/aerospace-defense"}
        assert (await c.get("/api/learn/doc", params={"path": "/learn/economy/wpi-inflation"})).status_code == 404       # no such address
        for path, fam in (("/learn/economy/mutual-fund-categories", "B"), ("/learn/indices/nifty-bank", "C"), ("/learn/tools/alerts", "D")):
            out = (await c.get("/api/learn/doc", params={"path": path})).json()
            assert out["family"] == fam and out["sections"] and out["to"] == path, path
        assert (await c.get("/api/learn/doc", params={"path": "/learn/nowhere"})).status_code == 404


@pg
async def test_new_marks_since_the_last_visit_in_the_doc_and_the_hub(app):  # noqa: F811
    await _seed(app.state.store)
    c = await signed_in(app, "visit640@example.com", plan="gold")
    try:
        # pack v44: the defence doc's lines end on 12 Nov; bank credit has lines on both sides of 1 Dec (30 Nov, 11 Dec)
        path = "/learn/economy/bank-credit-and-deposits"
        first = (await c.get("/api/learn/doc", params={"path": path})).json()
        ch = next(s for s in first["sections"] if s["key"] == "changed")
        assert ch["data"]["rows"] and not any(r["new"] for r in ch["data"]["rows"])     # a first visit: nothing is "new"
        async with app.state.store.pool.acquire() as conn:
            await conn.execute("""UPDATE doc_visit SET last_seen = '2026-12-01T00:00:00Z'
                                  WHERE member_id = (SELECT id FROM users WHERE lower(email) = 'visit640@example.com')""")
        hub = (await c.get("/api/learn/hub")).json()
        feed_new = [r for r in hub["changes"] if r["doc_id"] == "B15" and r["new"]]
        assert feed_new and all(r["date"] > "2026-12-01" for r in feed_new)
        again = (await c.get("/api/learn/doc", params={"path": path})).json()
        rows = next(s for s in again["sections"] if s["key"] == "changed")["data"]
        assert rows["last_visit"] == "2026-12-01" and rows["new"] == sum(1 for r in rows["rows"] if r["date"] > "2026-12-01") > 0
        third = (await c.get("/api/learn/doc", params={"path": path})).json()
        assert next(s for s in third["sections"] if s["key"] == "changed")["data"]["new"] == 0          # the visit was recorded
    finally:
        await c.aclose()
    async with new_client(app) as anon:
        out = (await anon.get("/api/learn/doc", params={"path": path})).json()
        assert not any(r["new"] for r in next(s for s in out["sections"] if s["key"] == "changed")["data"]["rows"])   # signed out: no marks


@pg
async def test_moving_now_is_platinum_only(app):  # noqa: F811
    await _seed(app.state.store)
    async with new_client(app) as c:
        hub = (await c.get("/api/learn/hub")).json()
    assert hub["moving_now"] == {"locked": True, "opens_on": "Platinum", "line": "Every industry grouped by its Sector Pulse state."}
    assert len(hub["macros"]) == 12 and sum(len(s["industries"]) for m in hub["macros"] for s in m["sectors"]) == 59
    assert hub["families"] == {"industries": 290, "economy": 94, "indices": 7, "tools": 45}
    assert hub["published"] == {"industries": 290, "economy": 94, "indices": 7, "tools": 44, "coming": 0}   # 21 Dec 2026: D45 unpublished (tree.UNPUBLISHED)
    assert sum(len(g["docs"]) for g in hub["economy"]) == 94 and all(x["to"] for g in hub["economy"] for x in g["docs"])
    assert [x["to"] for x in hub["indices"]][:2] == ["/learn/indices/nifty-50", "/learn/indices/sensex"] and len(hub["indices"]) == 7
    assert len(hub["tools"]) == 44 and all(t["doc_id"] != "D45" for t in hub["tools"]) and all(t["to"] == "/learn/tools/" + tree.by_id()[t["doc_id"]]["code"] and t["group"] for t in hub["tools"])
    assert hub["for_you"]["signed_in"] is False
    for plan, locked in (("free", True), ("gold", True), ("platinum", False)):
        c = await signed_in(app, f"mn{plan}640@example.com", plan=plan)
        try:
            h = (await c.get("/api/learn/hub")).json()
            assert h["moving_now"]["locked"] is locked, plan
            assert ("groups" in h["moving_now"]) is (not locked)
        finally:
            await c.aclose()


@pg
async def test_hub_and_entity_open_the_right_doc_for_hdfc_bank_and_bharat_electronics(app):  # noqa: F811
    await _seed(app.state.store)
    async with new_client(app) as c:
        e = (await c.get("/api/learn/entity", params={"symbol": "HDFCBANK"})).json()
        assert e["doc"]["to"] == "/learn/sectors/financial-services/banks/private-sector-bank" and e["doc"]["name"] == "Private Sector Bank"
        assert e["companies"] >= 1 and e["line"]
        e2 = (await c.get("/api/learn/entity", params={"symbol": "BEL"})).json()
        assert e2["doc"]["to"] == "/learn/sectors/capital-goods/aerospace-defense"
        e3 = (await c.get("/api/learn/entity", params={"name": "Private Sector Bank"})).json()
        assert e3["doc"]["to"] == e["doc"]["to"]
        assert (await c.get("/api/learn/entity", params={"symbol": "NOSUCH"})).json() == {"doc": None}
        s = (await c.get("/api/learn/search", params={"q": "HDFC Bank"})).json()["results"]
        hit = next(r for r in s if r["kind"] == "company")
        assert hit["to"] == e["doc"]["to"] and hit["sub"] == "Opens its doc: Private Sector Bank"
        s2 = (await c.get("/api/learn/search", params={"q": "Bharat Electronics"})).json()["results"]
        assert next(r for r in s2 if r["kind"] == "company")["sub"] == "Opens its doc: Aerospace & Defense"
        assert (await c.get("/api/learn/search", params={"q": "retail inflation"})).json()["results"][0]["to"] == "/learn/economy/cpi-inflation"
        # E2: the screeners read one list of the published industry and sub-industry docs by name, not one request a row
        ix = await c.get("/api/learn/index")
        assert ix.headers["cache-control"].startswith("private")
        names = {(d["level"], d["name"]): d["to"] for d in ix.json()["docs"]}
        assert names[("industry", "Banks")] == "/learn/sectors/financial-services/banks"
        assert names[("sub", "Aerospace & Defense")] == "/learn/sectors/capital-goods/aerospace-defense"   # a single child opens its industry
        assert all(d["to"] for d in ix.json()["docs"]) and not any(lv in ("macro", "sector") for lv, _ in names)
        assert e["change"] is None or (e["change"]["text"] and "<" not in e["change"]["text"])



def test_e1_shows_the_first_sentence_of_the_latest_change_as_plain_text():
    f = learn_api.first_sentence
    assert f('The RBI raised the <span class="kd-term">repo rate</span> by 0.50 point to <b>6.00%</b>, by a 5–1 vote. Loans reprice.') == \
        "The RBI raised the repo rate by 0.50 point to 6.00%, by a 5–1 vote."
    assert f("Banks stayed <b>Ahead and gaining</b> on Sector Rotation") == "Banks stayed Ahead and gaining on Sector Rotation"
    assert f("A &amp; B rose.") == "A & B rose." and f("") == ""


def team_written_doc(keys=("money",), allow_deep=False):
    """The first doc (sector, then industry, then sub-industry, in the tree's order) whose Quick view the team wrote (no deep report in
    data/deep: a deep report's Quick view is composed from its Full report, #1923) and has every section in `keys`: (doc_id, path). Chosen by
    this rule, not by name, because the A3 batches keep turning named docs into deep reports (21 Dec 2026: #1888 named Forest Materials, which
    #2049 had made a deep report an hour before, and main went red). Fails plainly when no such doc is left. Also used by test_learn_640_rework."""
    deep = set(pack.deep_ids())
    for level in ("sector", "industry", "sub"):
        for d in tree.phase1():
            if d.get("level") == level and d["doc_id"] not in deep and not d.get("canonical"):
                if set(keys) <= {s.get("key") for s in (pack.doc(d["doc_id"], "quick") or {}).get("sections") or []}:
                    return d["doc_id"], d["slug"]
    if allow_deep:                          # every such doc is now a deep report (A3 batch 10, 22 Dec 2026): the pack still holds the team's
        for level in ("sector", "industry", "sub"):   # Quick view for it, and the caller serves that text by leaving the doc out of deep_ids()
            for d in tree.phase1():
                if d.get("level") == level and d["doc_id"] in deep and not d.get("canonical"):
                    if set(keys) <= {s.get("key") for s in (pack.doc(d["doc_id"], "quick") or {}).get("sections") or []}:
                        return d["doc_id"], d["slug"]
    raise AssertionError(f"no doc with a team-written Quick view holding {keys} is left; this test needs a new subject")


@pg
async def test_the_ai_read_names_doc_section_and_date_and_reads_only_what_the_plan_opens(app):  # noqa: F811
    await _seed(app.state.store)
    q = "Explain 'How it makes money' in plain words"
    # a team-written Quick view: a deep report's Quick view is composed from its Full report (#1923). A doc named here kept becoming a deep report
    # (Aerospace & Defense in A3 batch 5, Metals & Mining in A3 even batch 4, then Forest Materials in A3 even batch 9 (#2049) while #1888 moved this
    # test onto it, which turned main red on 21 Dec 2026), so the doc is the first one that still has a team-written Quick view with "How it makes
    # money" (a paid section), by a rule (team_written_doc)
    mm, path = team_written_doc(("money",))
    c = await signed_in(app, "ai640@example.com", plan="free")
    try:
        r = (await c.get("/api/learn/ai", params={"id": path, "q": q})).json()
    finally:
        await c.aclose()
    assert r["found"] and r["doc"] == tree.by_id()[mm]["name"]
    money = next(s for s in r["sections"] if s["key"] == "money")
    assert money["not_read"] == "locked for this plan" and "text" not in money
    g = await signed_in(app, "ai640g@example.com", plan="gold")
    try:
        r = (await g.get("/api/learn/ai", params={"id": path, "q": q})).json()
    finally:
        await g.aclose()
    money = next(s for s in r["sections"] if s["key"] == "money")
    assert r["sections_picked"] == ["money"] and money["text"] and money["cite"].startswith(f"From {r['doc']} › How it makes money")
    assert money["link"] == path + "#money"
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT asked_from FROM doc_question_log ORDER BY id DESC LIMIT 1") == f"section:{mm}#money"


@pg
async def test_follow_needs_a_signed_in_member_and_the_csrf_token(app):  # noqa: F811
    await _seed(app.state.store)
    async with new_client(app) as c:
        assert (await c.put(f"/api/learn/follow/{PSB}", headers=ORIGIN)).status_code == 401
    m = await signed_in(app, "follow640@example.com", plan="gold")
    try:
        assert (await m.put(f"/api/learn/follow/{PSB}")).json() == {"following": True}
        out = (await m.get("/api/learn/doc", params={"path": "/learn/sectors/financial-services/banks/private-sector-bank"})).json()
        assert out["following"] is True
        assert (await m.delete(f"/api/learn/follow/{PSB}")).json() == {"following": False}
        assert (await m.put("/api/learn/follow/B06")).json() == {"following": True}          # WPI is published in v44
        assert (await m.put("/api/learn/follow/B99")).status_code == 404            # no such doc
    finally:
        await m.aclose()


@pg
async def test_crawlers_get_the_free_sections_with_faq_data_and_the_sitemap_lists_the_docs(app):  # noqa: F811
    await _seed(app.state.store)
    d = checked(PSB)
    paid = [s for s in d["sections"] if s["access"] == "paid" and not s.get("held") and re.sub(r"<[^>]+>", "", s.get("body_html") or "").strip()]
    site = FastAPI()
    site.state.settings, site.state.store = app.state.settings, app.state.store
    tmp = tempfile.mkdtemp()
    (Path(tmp) / "index.html").write_text(INDEX)
    assert mount_frontend(site, Path(tmp))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=site), base_url="http://test") as c:
        r = await c.get("/learn/sectors/financial-services/banks/private-sector-bank")
        assert r.status_code == 200
        html = r.text
        assert "FAQPage" in html and "Information only, not investment advice." in html
        for s in paid:
            frag = " ".join(re.sub(r"<[^>]+>", " ", s["body_html"]).split())[:60]
            assert frag not in html, s["key"]
        r = await c.get("/learn/sectors/capital-goods/aerospace-defense/aerospace-defense", follow_redirects=False)
        assert r.status_code == 301 and r.headers["location"].startswith("/learn/sectors/capital-goods/aerospace-defense")
        assert (await c.get("/learn/economy/wpi-inflation")).status_code == 404
        for path in ("/learn/indices/nifty-50", "/learn/tools/stock-screener", "/learn/economy/west-asia-hormuz-and-shipping"):
            r = await c.get(path)
            assert r.status_code == 200 and "Information only, not investment advice." in r.text, path
        await app.state.store.redis.delete(seo.SITEMAP_KEY, seo.SITEMAP_LAST_KEY)
        sm = (await every_sitemap(c))
        assert "/learn/sectors/financial-services/banks/private-sector-bank</loc>" in sm and "/learn/economy/cpi-inflation</loc>" in sm
        assert "/learn/economy/wpi-inflation<" not in sm and "/learn</loc>" in sm
        assert "/learn/indices/nifty-50</loc>" in sm and "/learn/tools/stock-screener</loc>" in sm
    shutil.rmtree(tmp, ignore_errors=True)


def test_the_bare_family_addresses_open_the_hub_and_never_a_soft_404():
    """/learn/sectors and /learn/economy have no page of their own: a 301 to the hub (seo.REDIRECTS) and a client redirect in App.tsx."""
    for p in ("learn/sectors", "learn/economy", "learn/indices", "learn/tools"):
        assert seo.redirect_for(p) == "/learn" and seo.is_known(p) is True
        assert f'<Route path="{p}" element={{<Navigate to="/learn" replace />}} />' in (ROOT / "frontend" / "src" / "App.tsx").read_text()
    assert seo.is_known("learn/sectors/financial-services/banks/private-sector-bank") is None     # a doc: looked up, not redirected
    assert seo.redirect_for("learn/sectors/financial-services") is None


def test_slug_drops_brackets_and_stays_fast_on_many_open_brackets():
    # CodeQL (PR #1423): the bracket rule must not backtrack on input that is all "(" (an address is user input)
    import time
    assert tree.slug("Residential, Commercial Projects") == "residential-commercial-projects"
    assert tree.slug("Gems, Jewellery And Watches (incl. clocks)") == "gems-jewellery-and-watches"
    assert tree.slug("Aerospace & Defense") == "aerospace-defense"
    # this thread's own CPU time, not the wall clock: a busy CI runner cannot fail it, a slow (polynomial) pattern still does (CI, 21 Dec 2026)
    t0 = time.thread_time()
    assert tree.slug("(" * 50000 + "x") == "x"
    assert time.thread_time() - t0 < 1.0
