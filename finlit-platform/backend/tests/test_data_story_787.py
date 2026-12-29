"""Task #787: FinLit's monthly data story 1, debt-free listed companies in India by sector (finlit/datastory.py, seo.render_data_story).

Every company here is made up (ZZ... symbols, round figures) and exists only in the test database. The tests check that:
  * the figures match the query: one row per company (consolidated first), lenders and companies without a balance sheet left out and counted,
    FinLit's classification ahead of the sector stored with the score, sector and size tables, the shares;
  * the figures are read once and kept for the month (a later change in the data does not move them), with the day they were read;
  * the API (JSON, CSV, list), the crawler page (its own head, Article data with the organisation as author, the tables, method, sources, CSV link),
    the Markdown copy and the sitemap entry;
  * the words describe and never advise.
"""
import csv
import io
import json
import re
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI

from finlit import datastory as D
from finlit import seo
from finlit.api import create_app
from finlit.swot.words import advice_words
from finlit.web import mount_frontend
from test_integration import make_settings, store  # noqa: F401  (fixture)
from test_seo import every_sitemap

BASE = "https://finlitventures.com"
INDEX = (Path(__file__).resolve().parents[2] / "frontend" / "index.html").read_text()
STORY = D.STORIES[0]
SLUG = STORY.slug


def made_up():
    """(symbol, statement, scores.macro_sector, classification macro sector or None, metrics) rows, and the figures they must give."""
    rows = []
    # Information Technology: 25 companies, 15 debt-free; 3 of them large (all 3 debt-free), the rest micro
    for i in range(25):
        rows.append((f"ZZIT{i:02d}", "consolidated", "Information Technology", None,
                     {"borrowings": 0.0 if i < 15 else 120.0, "equity": 900.0, "market_cap": 90000.0 if i < 3 else 400.0, "is_bank": 0.0, "ax_fy": "FY2026"}))
    # Industrials: 22 companies, 4 debt-free; one of them is stored as Industrials but classified by FinLit as Information Technology (below)
    for i in range(22):
        rows.append((f"ZZIN{i:02d}", "consolidated", "Industrials", None,
                     {"borrowings": 0.0 if i < 4 else 50.0, "equity": 300.0, "market_cap": 12000.0, "is_bank": 0.0, "ax_fy": "FY2026" if i else "FY2025"}))
    rows.append(("ZZMOVE", "consolidated", "Industrials", "Information Technology",
                 {"borrowings": 0.0, "equity": 50.0, "market_cap": 30000.0, "is_bank": 0.0, "ax_fy": "FY2026"}))
    # Utilities: 3 companies, all debt-free (a small group: shown, never named as the highest)
    for i in range(3):
        rows.append((f"ZZUT{i}", "consolidated", "Utilities", None, {"borrowings": 0.0, "equity": 10.0, "market_cap": 2000.0, "is_bank": 0.0}))
    # no sector anywhere: 2 companies, 1 debt-free (no market value: "Not known" size)
    rows.append(("ZZNOS1", "consolidated", None, None, {"borrowings": 0.0, "equity": 5.0, "is_bank": 0.0}))
    rows.append(("ZZNOS2", "standalone", "", None, {"borrowings": 3.0, "equity": 5.0, "is_bank": 0.0}))
    # lenders: left out and counted
    for i in range(4):
        rows.append((f"ZZBK{i}", "consolidated", "Financial Services", None, {"borrowings": 0.0, "equity": 500.0, "market_cap": 50000.0, "is_bank": 1.0}))
    # no balance sheet stored: left out and counted
    for i in range(3):
        rows.append((f"ZZNB{i}", "consolidated", "Industrials", None, {"market_cap": 100.0, "is_bank": 0.0}))
    # both statements stored: the consolidated row (debt-free) is the one counted, as in the screener
    rows.append(("ZZBOTH", "consolidated", "Utilities", None, {"borrowings": 0.0, "equity": 10.0, "market_cap": 2000.0, "is_bank": 0.0}))
    rows.append(("ZZBOTH", "standalone", "Utilities", None, {"borrowings": 99.0, "equity": 10.0, "market_cap": 2000.0, "is_bank": 0.0}))
    return rows


EXPECT_SECTORS = {   # sector -> (companies, debt-free)
    "Information Technology": (26, 16),   # 25 + ZZMOVE (FinLit's classification wins)
    "Industrials": (22, 4),
    "Utilities": (4, 4),                  # 3 + ZZBOTH's consolidated row
    D.NOT_CLASSIFIED: (2, 1),
}


async def _load(app_store, rows):
    async with app_store.pool.acquire() as conn:
        await conn.execute("DELETE FROM data_stories")
        await conn.execute("DELETE FROM scores")
        await conn.execute("DELETE FROM company_classification WHERE symbol LIKE 'ZZ%'")
        for sym, stmt, macro, cls, metrics in rows:
            await conn.execute("INSERT INTO scores(symbol, statement, model, macro_sector, metrics) VALUES ($1, $2, 'v1', $3, $4::jsonb)",
                               sym, stmt, macro, json.dumps(metrics))
            if cls:
                await conn.execute("INSERT INTO company_classification(symbol, macro_sector, rule_version) VALUES ($1, $2, 1) "
                                   "ON CONFLICT (symbol) DO UPDATE SET macro_sector = EXCLUDED.macro_sector", sym, cls)


async def _wipe(app_store):
    async with app_store.pool.acquire() as conn:
        await conn.execute("DELETE FROM data_stories")
        await conn.execute("DELETE FROM scores WHERE symbol LIKE 'ZZ%'")
        await conn.execute("DELETE FROM company_classification WHERE symbol LIKE 'ZZ%'")


# ------------------------------------------------------------------ pure: the tables from rows

def test_tabulate_counts_lenders_and_missing_balance_sheets_apart():
    rows = [{"sector": "A", "borrowings": "0", "equity": "1", "market_cap": "100", "is_bank": "0"},
            {"sector": "A", "borrowings": "2", "equity": "1", "market_cap": "100", "is_bank": "0"},
            {"sector": "B", "borrowings": "0", "equity": "-3", "market_cap": "80000", "is_bank": "0"},   # negative equity, no borrowings: debt-free
            {"sector": "B", "borrowings": "0", "equity": "1", "is_bank": "1"},                          # a lender
            {"sector": "B", "borrowings": None, "equity": None, "is_bank": "0"},                        # no balance sheet
            {"sector": None, "borrowings": "0.0", "equity": "1", "is_bank": None}]
    f = D.tabulate(rows)
    assert (f["counted"], f["debtFree"], f["share"], f["lenders"], f["noBalanceSheet"]) == (4, 3, 75.0, 1, 1)
    by = {s["sector"]: (s["companies"], s["debtFree"], s["share"]) for s in f["sectors"]}
    assert by == {"A": (2, 1, 50.0), "B": (1, 1, 100.0), D.NOT_CLASSIFIED: (1, 1, 100.0)}
    assert f["sectors"][-1]["sector"] == D.NOT_CLASSIFIED                         # always last
    assert [s["size"] for s in f["sizes"]] == ["Large cap", "Micro cap", "Not known"]
    assert D.tabulate([]) == {"counted": 0, "debtFree": 0, "share": None, "lenders": 0, "noBalanceSheet": 0, "sectors": [], "sizes": [], "years": []}


def test_small_sectors_are_never_named_highest_or_lowest():
    rows = [{"sector": "Big", "borrowings": "0" if i < 10 else "1", "equity": "1"} for i in range(30)]
    rows += [{"sector": "Other", "borrowings": "0" if i < 2 else "1", "equity": "1"} for i in range(25)]
    rows += [{"sector": "Tiny", "borrowings": "0", "equity": "1"} for _ in range(3)]
    hi, lo = D.extremes(D.tabulate(rows))
    assert hi["sector"] == "Big" and lo["sector"] == "Other"
    assert D.extremes(D.tabulate(rows[:30])) == (None, None)     # one sector big enough: nothing to compare


def test_story_registry_heads_and_the_advice_guard():
    assert len({s.slug for s in D.STORIES}) == len(D.STORIES)
    for s in D.STORIES:
        assert seo.SLUG_VALUE.match(s.slug) and re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", s.month)
        assert s.month_text.split()[1] == s.month[:4] and datetime.strptime(s.month_text, "%B %Y").month == int(s.month[5:])
        assert len(f"{s.seo_title} | {seo.BRAND}") <= 70 and len(s.description) <= 160 and s.month_text in s.title
    rows = [{"sector": f"S{k}", "borrowings": "0" if i < k * 3 else "1", "equity": "1", "market_cap": str(1000 * (i + 1))} for k in range(1, 5) for i in range(25)]
    fig = D.tabulate(rows)
    t = D.texts(STORY, fig, date(2026, 12, 18))
    words = [STORY.title, STORY.dek, STORY.description, STORY.seo_title, *t["lead"], *t["method"], t["disclaimer"].replace("not a recommendation", ""),
             D.csv_text(STORY, fig, date(2026, 12, 18)).replace("not a recommendation", "")]
    for w in words:
        assert advice_words(w) == [], (advice_words(w), w[:80])
    assert "not investment advice" in t["disclaimer"] and "not registered with SEBI or AMFI" in t["disclaimer"]
    assert "18 December 2026" in t["lead"][0] and "18 December 2026" in " ".join(t["method"])


def test_llms_txt_lists_the_data_stories_page():
    # the list page, not one month's story, so the line stays true when the next story comes
    llms = (Path(__file__).resolve().parents[2] / "frontend" / "public" / "llms.txt").read_text(encoding="utf-8")
    assert "(https://finlitventures.com/research/data)" in llms
    assert "/research/data/" not in llms


def test_addresses_are_known_only_for_real_stories():
    assert seo.is_known("research/data") is None and seo.is_known(f"research/data/{SLUG}") is None
    for bad in ("research/data/no-such-story", "research/data/Bad_Slug", "research/data/a/b"):
        assert seo.is_known(bad) is False, bad
    assert not seo.is_private("research/data") and not seo.is_private(f"research/data/{SLUG}")
    xml = seo.sitemap_xml(BASE, [], date(2026, 12, 20), stories={SLUG: date(2026, 12, 18)})
    assert f"<url><loc>{BASE}/research/data/{SLUG}</loc><lastmod>2026-12-18</lastmod>" in xml
    assert f"<url><loc>{BASE}/research/data</loc><lastmod>2026-12-18</lastmod>" in xml
    assert "research/data" not in seo.sitemap_xml(BASE, [], date(2026, 12, 20))   # no story table: left out


# ------------------------------------------------------------------ the database: one query, read once, kept

integration = pytest.mark.integration


@integration
async def test_figures_match_the_query_and_are_kept_for_the_month(store):  # noqa: F811
    await _load(store, made_up())
    try:
        got = await D.figures(store, STORY)
        assert got is not None
        fig, read_on = got
        assert read_on == datetime.now(timezone.utc).date()
        assert (fig["counted"], fig["debtFree"], fig["lenders"], fig["noBalanceSheet"]) == (54, 25, 4, 3)
        assert fig["share"] == round(25 * 100 / 54, 1) == 46.3
        assert {s["sector"]: (s["companies"], s["debtFree"]) for s in fig["sectors"]} == EXPECT_SECTORS
        assert [s["sector"] for s in fig["sectors"]] == ["Utilities", "Information Technology", "Industrials", D.NOT_CLASSIFIED]
        assert [s["small"] for s in fig["sectors"]] == [True, False, False, True]
        assert {s["size"]: (s["companies"], s["debtFree"]) for s in fig["sizes"]} == {
            "Large cap": (3, 3), "Mid cap": (1, 1), "Small cap": (22, 4), "Micro cap": (26, 16), "Not known": (2, 1)}
        assert fig["years"][0] == {"year": "FY2026", "companies": 47}
        hi, lo = D.extremes(fig)
        assert (hi["sector"], lo["sector"]) == ("Information Technology", "Industrials")

        # kept: the data changes, the story does not (until a new month's story, at a new address)
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE scores SET metrics = jsonb_set(metrics, '{borrowings}', '0') WHERE symbol LIKE 'ZZIN%'")
            assert await conn.fetchval("SELECT count(*) FROM data_stories WHERE slug = $1", SLUG) == 1
        again = await D.figures(store, STORY)
        assert again == (fig, read_on)
        assert await D.read_days(store) == {SLUG: read_on}
    finally:
        await _wipe(store)


@integration
async def test_an_empty_database_stores_nothing(store):  # noqa: F811
    await _wipe(store)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM scores")
    assert await D.figures(store, STORY) is None
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM data_stories") == 0


# ------------------------------------------------------------------ the API, the crawler page, the Markdown copy, the sitemap

@integration
async def test_api_csv_crawler_page_markdown_and_sitemap(store):  # noqa: F811
    await _load(store, made_up())
    app = create_app(make_settings(), store=store)
    try:
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
                r = await c.get(f"/api/data-stories/{SLUG}")
                assert r.status_code == 200 and r.headers["cache-control"].startswith("public")
                j = r.json()
                today = datetime.now(timezone.utc).date()
                assert j["readOn"] == today.isoformat() and j["author"] == "FinLit Ventures" and j["monthText"] == "December 2026"
                assert j["figures"]["counted"] == 54 and j["csv"] == f"/api/data-stories/{SLUG}.csv" and j["markdown"] == f"/research/data/{SLUG}.md"
                assert j["lead"][0].startswith("Of the 54 listed Indian companies") and "25 (46.3%) reported no borrowings" in j["lead"][0]

                cv = await c.get(f"/api/data-stories/{SLUG}.csv")
                assert cv.status_code == 200 and cv.headers["content-type"].startswith("text/csv")
                assert f'filename="finlit-{SLUG}.csv"' in cv.headers["content-disposition"]
                table = list(csv.reader(io.StringIO(cv.text)))
                assert table[0] == ["sector", "companies_counted", "debt_free", "debt_free_share_pct"]
                assert table[1] == ["Utilities", "4", "4", "100.0"] and ["All sectors", "54", "25", "46.3"] in table
                assert ["figures_read_on", today.isoformat()] in table and ["lenders_left_out", "4"] in table

                assert (await c.get("/api/data-stories/no-such-story")).status_code == 404
                assert (await c.get("/api/data-stories/no-such-story.csv")).status_code == 404
                lst = (await c.get("/api/data-stories")).json()["stories"]
                assert lst[0]["slug"] == SLUG and lst[0]["readOn"] == today.isoformat()

        site = FastAPI()
        site.state.settings, site.state.store = app.state.settings, app.state.store
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "index.html").write_text(INDEX)
            assert mount_frontend(site, Path(tmp))
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=site), base_url="http://test") as c:
                r = await c.get(f"/research/data/{SLUG}")
                assert r.status_code == 200 and r.headers.get("x-robots-tag") is None
                t = r.text
                assert t.count("<title>") == 1 and "<title>Debt-Free Listed Companies in India by Sector, Dec 2026 | FinLit</title>" in t
                assert f'<link rel="canonical" href="http://localhost:5173/research/data/{SLUG}">' in t      # the test settings' site address
                blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S)]
                art = next(b for b in blocks if b["@type"] == "Article")
                assert art["author"]["@type"] == "Organization" and art["author"]["name"] == "FinLit Ventures"
                assert art["datePublished"] == today.isoformat() == art["dateModified"]
                assert art["associatedMedia"]["contentUrl"].endswith(f"/api/data-stories/{SLUG}.csv")
                assert next(b for b in blocks if b["@type"] == "BreadcrumbList")["itemListElement"][2]["name"] == "Data stories"
                assert "<h1>Debt-free listed companies in India by sector, December 2026</h1>" in t
                assert "<td>Utilities (fewer than 20 companies)</td>" in t and "<td>Information Technology</td><td>26</td><td>16</td><td>61.5%</td>" in t
                assert "Banks and other lenders (4 companies) are left out" in t and "Download the table as CSV" in t
                assert f'<a href="{D.CLASSIFICATION[1]}" rel="noopener" target="_blank">{D.CLASSIFICATION[0]}</a>' in t and "not investment advice" in t and "not registered with SEBI or AMFI" in t

                md = await c.get(f"/research/data/{SLUG}.md")
                assert md.status_code == 200 and md.headers["content-type"].startswith("text/markdown")
                assert "Debt-free listed companies in India by sector, December 2026" in md.text and "Utilities" in md.text

                ix = await c.get("/research/data")
                assert ix.status_code == 200 and "<h1>FinLit data stories</h1>" in ix.text and f'href="/research/data/{SLUG}"' in ix.text
                assert (await c.get("/research/data/no-such-story")).status_code == 404

                await store.redis.delete(seo.SITEMAP_KEY, seo.SITEMAP_LAST_KEY)
                sm = await every_sitemap(c)
                assert f"/research/data/{SLUG}</loc><lastmod>{today.isoformat()}</lastmod>" in sm
    finally:
        await _wipe(store)
