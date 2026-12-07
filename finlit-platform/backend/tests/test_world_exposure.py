"""Global Desk Part 13a (docs/WORLD.md D61-D64, task #589): the company exposure data layer.

The proof the task asks for: the table holds the eight types with source, page, quoted text, who extracted and who verified; every change is kept
(who, when, before and after) and can never be changed; the Stress Lab's industry table is seeded as defaults labelled "industry default", which
resolve to exactly the values the Stress Lab itself uses; a figure becomes a fact only when its quote is on the stored page and an administrator
accepts it, and a figure without a quote stays pending and is never shown; the Console queue (administrators only) accepts, corrects and rejects
with a reason; the Stress Lab takes a company's verified figure before its industry's; the read route serves verified facts and labelled defaults
only, to members once the desk is open and to administrators always.
"""
import itertools
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from finlit.auth import crypto
from finlit.stress import engine, page as P, service as SV
from finlit.wording import problems as wording
from finlit.world import api as wapi
from finlit.world import exposure as X
from finlit.world import exposure_api as XA
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

S = engine()
NOW = datetime(2026, 12, 7, 6, 0, tzinfo=timezone.utc)
FIX = Path(__file__).parent.parent / "finlit_technicals" / "tests" / "fixtures"
SYM, SYM2 = "ZZEX13A", "ZZEX13B"
URL = "https://nsearchives.nseindia.com/annual_reports/ZZEX13A_AR_2026.pdf"
URL2 = "https://nsearchives.nseindia.com/annual_reports/ZZEX13B_AR_2026.pdf"
# A sample annual-report page as the PDF reader keeps it: lines broken where the page broke them.
PAGE_212 = ("Notes to the consolidated financial statements\n42. Segment information\n(b) Entity-wide disclosures\n"
            "Revenue from external customers attributed to\nNorth America is 58% of total revenue for FY26 (FY25: 55%).\n"
            "Revenue from outside India Rs 3,456.78 crore (FY25: Rs 3,000.00 crore).\n")
PAGE_98 = "Raw materials consumed: imported 32% (FY25: 30%), indigenous 68% (FY25: 70%) of total raw materials consumed."


# ------------------------------------------------------------------------------------------------ the catalogue and the checks (no database)
def test_the_eight_types_and_their_words():
    assert list(X.TYPES) == ["revenue_geo", "export_share", "customer_concentration", "input_import_share", "fx_hedge", "usfda_sites", "debt_fx",
                             "pricing_regime"]
    sql = (Path(X.__file__).parents[1] / "migrations" / "195_company_exposure.sql").read_text()
    for t in X.TYPES:
        assert f"'{t}'" in sql
    for col in ("symbol", "fy", "type", "metric", "value", "unit", "basis", "source_doc_url", "page", "cited_text", "extracted_by", "extracted_at",
                "verified_by", "verified_at", "confidence", "status", "reason"):
        assert f"\n    {col} " in sql, col
    lines = [X.DEFAULT_LINE, X.FACT_LINE, X.DISCLAIMER, X.EXCLUDED_LINE, *X.STATUS_LABEL.values(), *X.QUOTE_LABEL.values()]
    for t in X.TYPES.values():
        lines += [t["label"], t["line"]] + [m[0] for m in t["metrics"].values()]
    lines += [r["note"] for r in X.default_rows() if r["note"]]
    assert [(s, wording(s)) for s in lines if wording(s)] == []
    for t in X.TYPES.values():
        for _, units in t["metrics"].values():
            assert units and set(units) <= set(X.UNITS)


def test_the_defaults_are_exactly_what_the_stress_lab_uses():
    t = X.load_table()
    rows = X.default_rows(t)
    assert rows and all(r["value"] is not None and 0 <= r["value"] <= 100 for r in rows)
    assert {(r["type"], r["metric"]) for r in rows} == set(X.DEFAULT_FROM_STRESS.values())
    tbl = S.ExposureTable(t)
    ex = X.excluded_names(t)
    names = {lvl: list(t[key]) + [""] for key, lvl in (("sectors", "sector"), ("industries", "industry"), ("basic_industries", "basic_industry"))}
    checked = 0
    for s, i, b in itertools.product(names["sector"], names["industry"], names["basic_industry"]):
        got, excluded = X.resolve_defaults(rows, sector=s, industry=i, basic=b, excluded=ex)
        e = tbl.lookup(sector=s, industry=i, basic=b)
        assert excluded == bool(e.excluded)
        if excluded:
            assert got == {}
            continue
        for setting, key in X.DEFAULT_FROM_STRESS.items():
            assert abs(got[key]["value"] / 100 - getattr(e, setting)) < 1e-9, (s, i, b, setting)
        checked += 1
    assert checked > 9000
    # names compare as the Stress Lab compares them (NSE's "Oil, Gas & Consumable Fuels" is the file's "Oil Gas & Consumable Fuels")
    got, _ = X.resolve_defaults(rows, sector="Oil, Gas & Consumable Fuels", basic="Refineries & Marketing", excluded=ex)
    assert got[("pricing_regime", "crude_linked_revenue")]["value"] == 90.0 and got[("pricing_regime", "crude_linked_revenue")]["level"] == "basic_industry"
    # Paints sets crude and imported shares, so a share of that mix it does not name is 0 there, as in the Stress Lab
    assert X.resolve_defaults(rows, basic="Cement & Cement Products", excluded=ex)[0][("input_import_share", "imported_materials")]["value"] == 0.0


def test_the_quote_check_is_exact_except_for_line_breaks():
    pages = ["cover", PAGE_212]
    state, ctx = X.find_quote(pages, 2, "North America is 58% of total revenue for FY26")
    assert state == "found" and ctx["quote"] == "North America is 58% of total revenue for FY26" and "attributed to" in ctx["before"]
    assert X.find_quote(pages, 2, "attributed to North America is 58%")[0] == "found"            # a line break counts as one space
    assert X.find_quote(pages, 2, "attributed to  North   America is 58%")[0] == "found"
    assert X.find_quote(pages, 2, "north america is 58%")[0] == "not_found"                       # case matters
    assert X.find_quote(pages, 2, "North America is 59% of total revenue")[0] == "not_found"      # a changed figure is not the quote
    assert X.find_quote(pages, 2, "North America is 58%, of total revenue")[0] == "not_found"
    assert X.find_quote(pages, 1, "North America is 58%")[0] == "not_found"                       # on another page it does not count
    assert X.find_quote(pages, 3, "North America")[0] == "no_page" and X.find_quote(pages, 0, "x")[0] == "no_page"
    assert X.find_quote(pages, 2, "  ")[0] == "no_quote" and X.find_quote(pages, 2, None)[0] == "no_quote"
    assert X.figure_in_quote(58, "pct", "North America is 58% of total revenue") is True
    assert X.figure_in_quote(3456.78, "inr_cr", "outside India Rs 3,456.78 crore") is True
    assert X.figure_in_quote(10.9, "pct", "outside India Rs 3,456.78 crore") is False
    assert X.figure_in_quote(None, "text", "x") is None


def test_the_figure_checks_and_lines():
    good = {"symbol": SYM, "fy": 2026, "type": "revenue_geo", "metric": "north_america", "value": 58.0, "unit": "pct", "source_doc_url": URL,
            "page": 212, "cited_text": "North America is 58%"}
    assert X.problems(good, now=NOW) == []
    assert any("NSE symbol" in p for p in X.problems({**good, "symbol": "bad sym"}, now=NOW))
    assert any("eight" in p for p in X.problems({**good, "type": "nope"}, now=NOW))
    assert any("metrics of" in p for p in X.problems({**good, "type": "fx_hedge", "metric": "made_up"}, now=NOW))
    assert any("given in" in p for p in X.problems({**good, "type": "usfda_sites", "metric": "approved_sites"}, now=NOW))
    assert any("between 0% and 100%" in p for p in X.problems({**good, "value": 140}, now=NOW))
    assert any("whole number" in p for p in X.problems({**good, "type": "usfda_sites", "metric": "approved_sites", "unit": "count", "value": 2.5}, now=NOW))
    assert any("financial year" in p for p in X.problems({**good, "fy": 2030}, now=NOW))
    assert any("https" in p for p in X.problems({**good, "source_doc_url": "http://example.com/a.pdf"}, now=NOW))
    assert any("advice" in p for p in X.problems({**good, "note": "Investors should buy before the next quarter."}, now=NOW))
    assert any("advice" in p for p in X.problems({**good, "type": "pricing_regime", "metric": "regime", "unit": "text", "value": None,
                                                  "value_text": "a strong buy at these prices"}, now=NOW))
    assert X.fact_line({**good, "status": "verified"}) == "Revenue from North America: 58% (FY26)"
    assert X.value_text(3456.78, "inr_cr") == "₹3,456.78 crore" and X.value_text(120, "usd_mn") == "US$120 million" and X.value_text(4, "count") == "4"
    assert X.fact_line({"type": "export_share", "metric": "export_revenue", "value": 5, "unit": "pct", "status": "default", "level": "basic_industry",
                        "level_name": "Paints"}) == "Revenue from exports: 5% (industry default for Paints)"
    assert X.cite_label({"source_title": "annual report", "fy": 2026, "page": 212}) == "This company (annual report, FY26, page 212)"
    assert X.metric_label("revenue_geo", "us") == "Revenue from US"


def test_the_stress_lab_takes_a_company_figure_before_its_industry():
    tbl = S.exposures()
    base = tbl.lookup(basic="Paints", industry="Consumer Durables", sector="Consumer Durables")
    assert (base.crude_rm, base.import_rm, base.export_rev) == (0.45, 0.25, 0.05) and base.cited == {}
    co = {"values": {"import_rm": 0.32, "export_rev": 0.2}, "labels": {"import_rm": "This company (annual report, FY26, page 98)"}}
    e = tbl.lookup(basic="Paints", industry="Consumer Durables", sector="Consumer Durables", company=co)
    assert e.import_rm == 0.32 and e.export_rev == 0.2 and e.crude_rm == 0.45 and e.crude_rev == 0.0        # the rest of the mix keeps the industry's value
    assert e.cited["import_rm"] == "This company (annual report, FY26, page 98)" and e.cited["export_rev"].startswith("This company")
    # a figure that leaves less room than the industry's other shares take: they are scaled down together, the company's figure stands
    e = tbl.lookup(basic="Paints", company={"values": {"import_rm": 0.8}})
    assert e.import_rm == 0.8 and abs(e.crude_rm + e.metal_rm + e.agri_rm - 0.2) < 1e-9 and e.notes[-1].startswith("The other shares")
    # figures of one mix that add up to more than 1 are not used
    e = tbl.lookup(basic="Paints", company={"values": {"import_rm": 0.7, "crude_rm": 0.6}})
    assert (e.import_rm, e.crude_rm) == (0.25, 0.45) and "add up to more than 1" in e.notes[-1] and e.cited == {}
    # the whole page: the setting's source line names the report and page; a company with no figure reads as before
    pack = json.loads((FIX / "ASIANPAINT.json").read_text(encoding="utf-8"))
    plain = S.company_from_pack(pack, calibrate_history=False)
    own = S.company_from_pack(pack, calibrate_history=False, company=co)
    assert own.exposure.import_rm == 0.32 and plain.exposure.import_rm != 0.32
    src = P.field_sources(own, symbol=own.symbol, basic="Paints", industry="Consumer Durables", sector="Consumer Durables")
    assert src["import_rm"] == "This company (annual report, FY26, page 98)" and src["crude_rm"] == "Paints industry"
    assert P.field_sources(plain, basic="Paints")["import_rm"] == "Paints industry"
    cal = S.company_from_pack(pack, company=co)                             # calibration keeps the company's figures and their labels
    assert cal.exposure.import_rm == 0.32 and cal.exposure.cited["import_rm"].endswith("page 98)")


def test_the_routes_are_named_in_the_module_docstring():
    paths = {r.path for r in XA.router.routes}
    assert {"/api/world/exposure/{symbol}", "/api/world/admin/exposure", "/api/world/admin/exposure/{rid}/accept"} <= paths
    for p in paths:
        assert p.replace("/api/world", "").split("{")[0].rstrip("/") in XA.__doc__


# ------------------------------------------------------------------------------------------------ the database
async def _clean(pool):
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM company_exposure WHERE symbol LIKE 'ZZEX13%'")
        await conn.execute("DELETE FROM document_pages WHERE symbol LIKE 'ZZEX13%'")
        await conn.execute("DELETE FROM companies WHERE symbol LIKE 'ZZEX13%'")
        await conn.execute("DELETE FROM company_classification WHERE symbol LIKE 'ZZEX13%'")
        await conn.execute("DELETE FROM stress_pages WHERE symbol LIKE 'ZZEX13%'")


async def _seed(pool):
    await _clean(pool)
    async with pool.acquire() as conn:
        await conn.executemany("INSERT INTO companies (symbol, name) VALUES ($1, $2)", [(SYM, "Zed Paints Ltd"), (SYM2, "Zed Steel Ltd")])
        await conn.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                           "VALUES ($1, 'Consumer Discretionary', 'Consumer Durables', 'Consumer Durables', 'Paints', 'test', 1)", SYM)
        pages = ["Annual report 2025-26"] + [f"page {n}" for n in range(2, 212)] + [PAGE_212]
        pages[97] = PAGE_98
        await conn.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, $2, 'Annual report', 'Annual Report 2025-26', "
                           "'2026-07-30', $3::jsonb)", URL, SYM, json.dumps(pages))
        await conn.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, $2, 'Annual report', 'Annual Report 2025-26', "
                           "'2026-07-30', $3::jsonb)", URL2, SYM2, json.dumps(["cover", "Exports were 41% of revenue in FY26."]))
    await X.sync_seed(pool)


def _fig(**kw):
    return {"symbol": SYM, "fy": 2026, "type": "revenue_geo", "metric": "north_america", "value": 58.0, "unit": "pct", "source_doc_url": URL,
            "page": 212, "cited_text": "North America is 58% of total revenue for FY26", **kw}


@pytest.mark.asyncio
async def test_the_seed_writes_the_defaults_once_and_follows_the_file(store):  # noqa: F811
    pool = store.pool
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM world_meta WHERE key = $1", X.SEED_META)
    await X.sync_seed(pool)
    assert await X.sync_seed(pool) == 0                                       # nothing changed: the start writes nothing
    n = len(X.default_rows())
    async with pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM company_exposure WHERE status = 'default'") == n
        assert await conn.fetchval("SELECT count(*) FROM company_exposure WHERE status = 'default' AND (basis <> 'industry default' OR symbol IS NOT NULL "
                                   "OR source_doc_url IS NOT NULL OR cited_text IS NOT NULL)") == 0
        before = await conn.fetchval("SELECT version FROM company_exposure WHERE status = 'default' AND level = 'basic_industry' AND level_name = 'Paints' "
                                     "AND metric = 'export_revenue'")
    t = X.load_table()
    t["basic_industries"]["Paints"]["export_rev"] = 0.07                      # the file changes: one default updated, one removed
    del t["basic_industries"]["Footwear"]
    try:
        assert await X.sync_seed(pool, table=t) >= 2
        async with pool.acquire() as conn:
            row = await conn.fetchrow("SELECT * FROM company_exposure WHERE status = 'default' AND level = 'basic_industry' AND level_name = 'Paints' "
                                      "AND metric = 'export_revenue'")
            assert float(row["value"]) == 7.0 and row["version"] == before + 1
            ch = await conn.fetchrow("SELECT * FROM company_exposure_changes WHERE exposure_id = $1 ORDER BY id DESC LIMIT 1", row["id"])
            assert ch["action"] == "seed_update" and json.loads(ch["old"])["value"] == 5.0 and json.loads(ch["new"])["value"] == 7.0
            assert await conn.fetchval("SELECT count(*) FROM company_exposure WHERE status = 'default' AND level_name = 'Footwear'") == 0
    finally:
        async with pool.acquire() as conn:
            await conn.execute("DELETE FROM world_meta WHERE key = $1", X.SEED_META)
        await X.sync_seed(pool)
    async with pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM company_exposure WHERE status = 'default'") == n


@pytest.mark.asyncio
async def test_a_figure_is_a_fact_only_with_its_quote_on_the_stored_page_and_a_reviewer(store):  # noqa: F811
    pool = store.pool
    await _seed(pool)
    # no quote: kept pending, cannot be accepted, never shown
    bare = await X.propose(pool, _fig(cited_text=None, page=None), "extract: test", now=NOW)
    assert bare["status"] == "pending" and bare["quote_check"] == "no_quote"
    with pytest.raises(X.ReviewError) as e:
        await X.review(pool, bare["id"], "accept", "reviewer@example.com", now=NOW)
    assert e.value.code == "quote_not_found"
    # a quote that is not on that page
    wrong = await X.propose(pool, _fig(cited_text="North America is 60% of total revenue"), "extract: test", now=NOW)
    assert wrong["quote_check"] == "not_found"
    with pytest.raises(X.ReviewError):
        await X.review(pool, wrong["id"], "accept", "reviewer@example.com", now=NOW)
    # a report FinLit does not store
    nodoc = await X.propose(pool, _fig(source_doc_url="https://example.com/other.pdf"), "extract: test", now=NOW)
    assert nodoc["quote_check"] == "no_document"
    # a report of another company is refused outright
    with pytest.raises(ValueError):
        await X.propose(pool, _fig(source_doc_url=URL2, page=2, cited_text="Exports were 41% of revenue in FY26."), "extract: test", now=NOW)
    with pytest.raises(ValueError):
        await X.propose(pool, _fig(symbol="ZZEX13Q"), "extract: test", now=NOW)        # not a listed company
    # the reviewer corrects the wrong one (the quote and the figure) with a reason, which makes it a fact
    with pytest.raises(X.ReviewError) as e:
        await X.review(pool, wrong["id"], "correct", "reviewer@example.com", changes={"cited_text": "North America is 58%"}, now=NOW)
    assert e.value.code == "reason_needed"
    row, prior = await X.review(pool, wrong["id"], "correct", "reviewer@example.com", reason="quote and figure read again from page 212",
                                changes={"cited_text": "attributed to\nNorth America is 58% of total revenue", "value": 58.0}, now=NOW)
    assert row["status"] == "verified" and row["verified_by"] == "reviewer@example.com" and row["quote_check"] == "found" and prior is None
    assert float(row["value"]) == 58.0 and row["source_title"] == "annual report" and row["cited_text"] == "attributed to North America is 58% of total revenue"
    # a second figure for the same company, year and metric replaces the first, which is kept as superseded
    again = await X.propose(pool, _fig(), "extract: test", now=NOW)
    row2, prior = await X.review(pool, again["id"], "accept", "second@example.com", now=NOW)
    assert row2["status"] == "verified" and prior["id"] == wrong["id"]
    async with pool.acquire() as conn:
        assert await conn.fetchval("SELECT status FROM company_exposure WHERE id = $1", wrong["id"]) == "superseded"
    # reject needs a reason; an accepted figure can be rejected later too
    with pytest.raises(X.ReviewError):
        await X.review(pool, bare["id"], "reject", "reviewer@example.com", reason="", now=NOW)
    rej, _ = await X.review(pool, bare["id"], "reject", "reviewer@example.com", reason="no quote on any page", now=NOW)
    assert rej["status"] == "rejected" and rej["reason"] == "no quote on any page"
    with pytest.raises(X.ReviewError) as e:
        await X.review(pool, bare["id"], "accept", "reviewer@example.com", now=NOW)
    assert e.value.code == "not_open"
    # every change is kept, before and after, and the log can never be changed
    async with pool.acquire() as conn:
        acts = [r["action"] for r in await conn.fetch("SELECT action FROM company_exposure_changes WHERE exposure_id = $1 ORDER BY id", wrong["id"])]
        assert acts == ["propose", "correct", "supersede"]
        ch = await conn.fetchrow("SELECT * FROM company_exposure_changes WHERE exposure_id = $1 AND action = 'correct'", wrong["id"])
        assert json.loads(ch["old"])["status"] == "pending" and json.loads(ch["new"])["status"] == "verified" and ch["actor"] == "reviewer@example.com"
        with pytest.raises(Exception, match="never changed"):
            await conn.execute("UPDATE company_exposure_changes SET actor = 'x' WHERE id = $1", ch["id"])
        with pytest.raises(Exception, match="never changed"):
            await conn.execute("DELETE FROM company_exposure_changes WHERE id = $1", ch["id"])
        # the table itself refuses a fact without its quote, page and reviewer
        with pytest.raises(Exception):
            await conn.execute("UPDATE company_exposure SET status = 'verified', verified_by = 'x', verified_at = now() WHERE id = $1", nodoc["id"])
    # what readers and the Stress Lab get: only the fact, and the labelled defaults
    view = await X.company_view(pool, SYM)
    assert [f["line"] for f in view["facts"]] == ["Revenue from North America: 58% (FY26)"]
    f = view["facts"][0]
    assert f["source"] == {"url": URL, "title": "annual report", "page": 212, "quote": "North America is 58% of total revenue for FY26"}
    assert f["basisLabel"] == "Disclosed by the company" and f["reviewedBy"] == "FinLit team"
    d = {(x["type"], x["metric"]): x for x in view["defaults"]}
    assert d[("input_import_share", "imported_materials")]["value"] == 25.0 and d[("input_import_share", "imported_materials")]["levelName"] == "Paints"
    assert all(x["basis"] == "industry default" and x["basisLabel"] == "Industry default" for x in view["defaults"])
    assert view["labels"]["default"].startswith("An industry default is the FinLit team's judgement") and not view["excluded"]
    assert await X.stress_company(pool, SYM) is None                          # a region other than India gives the Stress Lab nothing
    imp = await X.propose(pool, _fig(type="input_import_share", metric="imported_materials", value=32.0, page=98, cited_text="imported 32% (FY25: 30%)"),
                          "editor: reviewer@example.com", now=NOW)
    await X.review(pool, imp["id"], "accept", "reviewer@example.com", now=NOW)
    out = await X.stress_company(pool, SYM)
    assert out == {"values": {"import_rm": 0.32}, "labels": {"import_rm": "This company (annual report, FY26, page 98)"}}
    d = {(x["type"], x["metric"]): x for x in (await X.company_view(pool, SYM))["defaults"]}
    assert d[("input_import_share", "imported_materials")]["companyFigure"] is True
    assert await X.company_view(pool, "ZZEX13Q") is None
    await _clean(pool)


@pytest.mark.asyncio
async def test_the_stress_lab_reads_the_company_figures(store):  # noqa: F811
    pool = store.pool
    await _seed(pool)
    imp = await X.propose(pool, _fig(type="input_import_share", metric="imported_materials", value=32.0, page=98, cited_text="imported 32%"),
                          "extract: test", now=NOW)
    seen = {}

    def fake(pack, **kw):
        seen.update(kw)
        raise ValueError("cost split missing")

    app_ = SimpleNamespace(state=SimpleNamespace(store=store))
    orig = SV.S.company_from_pack
    SV.S.company_from_pack = fake
    try:
        with pytest.raises(SV.NotCovered):
            await SV.company_and_today(app_, SYM, pack={"symbol": SYM})
        assert seen["company"] is None                                         # pending: the industry's values
        await X.review(pool, imp["id"], "accept", "reviewer@example.com", now=NOW)
        with pytest.raises(SV.NotCovered):
            await SV.company_and_today(app_, SYM, pack={"symbol": SYM})
        assert seen["company"]["values"] == {"import_rm": 0.32}
    finally:
        SV.S.company_from_pack = orig
    await _clean(pool)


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
async def test_the_read_route_follows_the_desk_rules(app, anon):  # noqa: F811
    store = app.state.store
    await _seed(store.pool)
    await _desk(app, False)
    member = await signed_in(app, "exposure-member-589@example.com")
    try:
        for c in (anon, member):
            r = await c.get(f"/api/world/exposure/{SYM}")
            assert r.status_code == 403 and r.json()["detail"]["status"] == "desk_closed"
        admin = await _mfa_admin(app, "exposure-read-589@example.com")
        r = await admin.get(f"/api/world/exposure/{SYM.lower()}")
        assert r.status_code == 200 and "private" in r.headers["cache-control"]
        body = r.json()
        assert body["facts"] == [] and body["defaults"] and body["disclaimer"].endswith("not investment advice.")
        await _desk(app, True)
        r = await anon.get(f"/api/world/exposure/{SYM}")
        assert r.status_code == 401
        r = await member.get(f"/api/world/exposure/{SYM}")
        assert r.status_code == 200 and r.json()["name"] == "Zed Paints Ltd"
        assert (await member.get("/api/world/exposure/ZZEX13Q")).status_code == 404
    finally:
        await _desk(app, False)
        await _clean(store.pool)


@pytest.mark.asyncio
async def test_the_console_queue(app, anon):  # noqa: F811
    store = app.state.store
    await _seed(store.pool)
    member = await signed_in(app, "exposure-q-member-589@example.com")
    for c in (anon, member):
        assert (await c.get("/api/world/admin/exposure")).status_code in (401, 403)
        assert (await c.post("/api/world/admin/exposure/1/accept", json={})).status_code in (401, 403)
    admin = await _mfa_admin(app, "exposure-q-589@example.com")
    docs = (await admin.get("/api/world/admin/exposure/documents", params={"symbol": SYM})).json()
    assert docs["name"] == "Zed Paints Ltd" and docs["documents"][0]["link"] == URL and docs["documents"][0]["pages"] == 212
    chk = (await admin.post("/api/world/admin/exposure/check", json={"source_doc_url": URL, "page": 212, "cited_text": "North America is 58%",
                                                                       "value": 58, "unit": "pct"})).json()
    assert chk["quoteCheck"] == "found" and chk["figureInQuote"] is True and chk["context"]["quote"] == "North America is 58%" and chk["pages"] == 212
    r = await admin.post("/api/world/admin/exposure", json={**_fig(value=140.0), "reason": "x"})
    assert r.status_code == 422 and any("100%" in p for p in r.json()["detail"]["problems"])
    r = await admin.post("/api/world/admin/exposure", json={**_fig(cited_text="North America is 57%"), "reason": "read from the report"})
    assert r.status_code == 200, r.text
    fig = r.json()["figure"]
    assert fig["status"] == "pending" and fig["quoteCheck"] == "not_found" and fig["extractedBy"] == "editor: exposure-q-589@example.com"
    q = (await admin.get("/api/world/admin/exposure")).json()
    row = next(x for x in q["rows"] if x["id"] == fig["id"])
    assert row["source"]["quote"] == "North America is 57%" and row["source"]["page"] == 212 and row["quoteLabel"] == "Quote not found on that page"
    assert q["counts"]["pending"] >= 1 and q["counts"]["default"] == len(X.default_rows()) and q["defaults"][0]["name"] == "All companies"
    assert {t["type"] for t in q["catalogue"]["types"]} == set(X.TYPES)
    r = await admin.post(f"/api/world/admin/exposure/{fig['id']}/accept", json={})
    assert r.status_code == 422 and r.json()["detail"]["status"] == "quote_not_found"
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO stress_pages (symbol, payload, pack, as_of, built_at) VALUES ($1, '{}'::jsonb, '{}'::jsonb, '2026-12-04', now())", SYM)
    await store.redis.set(XA.GEN_KEY, 5)
    r = await admin.post(f"/api/world/admin/exposure/{fig['id']}/correct", json={"reason": "the page says 58%", "cited_text": "North America is 58%",
                                                                                  "value": 58})
    assert r.status_code == 200, r.text
    done = r.json()["figure"]
    assert done["status"] == "verified" and done["verifiedBy"] == "exposure-q-589@example.com" and done["context"]["quote"] == "North America is 58%"
    assert int(await store.redis.get(XA.GEN_KEY)) == 6                        # the members' copy is cleared
    async with store.pool.acquire() as conn:
        built = await conn.fetchval("SELECT built_at FROM stress_pages WHERE symbol = $1", SYM)
    assert (datetime.now(timezone.utc) - built).total_seconds() > SV.PAGE_MAX_AGE_H * 3600       # its Stress Lab page is rebuilt on its next visit
    assert (await admin.post(f"/api/world/admin/exposure/{fig['id']}/reject", json={"reason": ""})).status_code == 422
    r = await admin.post(f"/api/world/admin/exposure/{fig['id']}/reject", json={"reason": "the segment note counts Mexico in North America"})
    assert r.status_code == 200 and r.json()["figure"]["status"] == "rejected"
    hist = (await admin.get(f"/api/world/admin/exposure/{fig['id']}/changes")).json()["changes"]
    assert [h["action"] for h in hist] == ["reject", "correct", "propose"] and hist[1]["old"]["cited_text"] == "North America is 57%"
    assert hist[1]["new"]["cited_text"] == "North America is 58%" and hist[0]["reason"].startswith("the segment note")
    rejected = (await admin.get("/api/world/admin/exposure", params={"status": "rejected", "symbol": SYM.lower()})).json()
    assert [x["id"] for x in rejected["rows"]] == [fig["id"]]
    async with store.pool.acquire() as conn:
        acts = {r["action"] for r in await conn.fetch("SELECT action FROM audit_events WHERE target = $1", f"exposure#{fig['id']}")}
    assert {"world_exposure_propose", "world_exposure_correct", "world_exposure_reject"} <= acts
    await _clean(store.pool)
