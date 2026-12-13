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
from finlit.learn import access, checks, chunker, content, loader, templates, tree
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
    assert len(docs) == 377
    assert not [s for s, n in Counter(d["slug"] for d in docs).items() if n > 1]
    for d in docs:      # the slug rule, and no reserved name directly under /learn or /learn/sectors
        parts = d["slug"].split("/")
        assert re.fullmatch(r"/learn(/[a-z0-9]+(-[a-z0-9]+)*)+", d["slug"]), d["slug"]
        assert parts[2] not in tree.RESERVED or parts[2] in ("sectors", "economy", "indices", "tools"), d["slug"]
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


def test_phase_1_is_the_15_economy_docs_and_the_10_sub_industry_pilot_with_everything_above_it():
    p1 = tree.phase1()
    econ = sorted(d["doc_id"] for d in p1 if d["family"] == "B")
    assert econ == sorted(["B01", "B02", "B03", "B05", "B07", "B08", "B10", "B11", "B12", "B14", "B24", "B29", "B18", "B33", "B35"])
    names = {tree.by_id()[x]["doc_id"]: tree.by_id()[x]["name"] for x in econ}
    assert {"Economic calendar", "RBI monetary policy", "PMI", "GST collections", "Union Budget", "Trade policy and tariffs", "Market state"} <= set(names.values())
    subs = [d for d in p1 if d["level"] == "sub"]
    assert len(subs) == 10 and PSB in {d["doc_id"] for d in subs}
    assert any(d["industry"] == "Aerospace & Defense" for d in subs)
    for s in subs:                         # its industry, sector and macro map are published with it
        assert all(x.get("phase") == 1 for x in tree.chain(s["doc_id"]))
    assert not [d for d in p1 if d["family"] in ("C", "D")]          # indices and tool guides are Phase 3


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
    # 1. a title that starts with the word (Banks, then the company Bank X: docs before companies); 2. the other docs, sub-industries before sectors
    assert [r["title"] for r in res[:2]] == ["Banks", "Bank X"]
    rest = [r["level"] for r in res[2:]]
    assert rest == sorted(rest, key=lambda lv: learn_api.GROUP_RANK[lv])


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
    assert got["docs"] == 377 and got["held"] >= 4 and got["changes"] >= 0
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
        assert await conn.fetchval("SELECT count(*) FROM check_result WHERE doc_id = $1 AND level = 'error'", PSB) >= 4
        n = await conn.fetchval("SELECT count(*) FROM doc_change")
    again = await loader.sync(store.pool)
    assert again == {"skipped": True}
    await loader.sync(store.pool, force=True)
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM doc_change") == n          # a reload never adds a line twice
        assert await conn.fetchval("SELECT max(version) FROM doc_section") == 1     # unchanged text keeps its version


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
        assert (await c.get("/api/learn/doc", params={"path": "/learn/economy/wpi-inflation"})).status_code == 404
        assert (await c.get("/api/learn/doc", params={"path": "/learn/nowhere"})).status_code == 404


@pg
async def test_new_marks_since_the_last_visit_in_the_doc_and_the_hub(app):  # noqa: F811
    await _seed(app.state.store)
    c = await signed_in(app, "visit640@example.com", plan="gold")
    try:
        path = "/learn/sectors/capital-goods/aerospace-defense"
        first = (await c.get("/api/learn/doc", params={"path": path})).json()
        ch = next(s for s in first["sections"] if s["key"] == "changed")
        assert ch["data"]["rows"] and not any(r["new"] for r in ch["data"]["rows"])     # a first visit: nothing is "new"
        async with app.state.store.pool.acquire() as conn:
            await conn.execute("""UPDATE doc_visit SET last_seen = '2026-12-01T00:00:00Z'
                                  WHERE member_id = (SELECT id FROM users WHERE lower(email) = 'visit640@example.com')""")
        hub = (await c.get("/api/learn/hub")).json()
        feed_new = [r for r in hub["changes"] if r["doc_id"] == AD and r["new"]]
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
    assert hub["families"] == {"industries": 290, "economy": 35, "indices": 7, "tools": 45}
    assert sum(len(g["docs"]) for g in hub["economy"]) == 35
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


@pg
async def test_the_ai_read_names_doc_section_and_date_and_reads_only_what_the_plan_opens(app):  # noqa: F811
    await _seed(app.state.store)
    q = "Explain 'How it makes money' in plain words"
    c = await signed_in(app, "ai640@example.com", plan="free")
    try:
        r = (await c.get("/api/learn/ai", params={"id": "/learn/sectors/capital-goods/aerospace-defense", "q": q})).json()
    finally:
        await c.aclose()
    assert r["found"] and r["doc"] == "Aerospace & Defence"
    money = next(s for s in r["sections"] if s["key"] == "money")
    assert money["not_read"] == "locked for this plan" and "text" not in money
    g = await signed_in(app, "ai640g@example.com", plan="gold")
    try:
        r = (await g.get("/api/learn/ai", params={"id": "/learn/sectors/capital-goods/aerospace-defense", "q": q})).json()
    finally:
        await g.aclose()
    money = next(s for s in r["sections"] if s["key"] == "money")
    assert r["sections_picked"] == ["money"] and money["text"] and money["cite"].startswith("From Aerospace & Defence › How it makes money")
    assert money["link"] == "/learn/sectors/capital-goods/aerospace-defense#money"
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT asked_from FROM doc_question_log ORDER BY id DESC LIMIT 1") == f"section:{AD}#money"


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
        assert (await m.put("/api/learn/follow/B06")).status_code == 404            # not published yet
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
        await app.state.store.redis.delete(seo.SITEMAP_KEY)
        sm = (await every_sitemap(c))
        assert "/learn/sectors/financial-services/banks/private-sector-bank</loc>" in sm and "/learn/economy/cpi-inflation</loc>" in sm
        assert "/learn/economy/wpi-inflation<" not in sm and "/learn</loc>" in sm
    shutil.rmtree(tmp, ignore_errors=True)


def test_the_bare_family_addresses_open_the_hub_and_never_a_soft_404():
    """/learn/sectors and /learn/economy have no page of their own: a 301 to the hub (seo.REDIRECTS) and a client redirect in App.tsx."""
    for p in ("learn/sectors", "learn/economy"):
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
    t0 = time.monotonic()
    assert tree.slug("(" * 50000 + "x") == "x"
    assert time.monotonic() - t0 < 1.0
