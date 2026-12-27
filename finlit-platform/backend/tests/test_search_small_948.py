"""Task #948, part A: a rights entitlement is no company (no market value anywhere, out of search, said in words with its company), /pricing moved to /plans for
good, and two issues of one name are told apart by their year (and board)."""
import json
import re
from datetime import date

import pytest

from finlit import entitlements, ipoapi, seo, seofacts, settled_shares
from finlit.store import _search_body
from test_auth import app, new_client  # noqa: F401
from test_integration import ingested, store  # noqa: F401
from test_seo import BASE

D = date
RE_ = "NATCO-RE"


# ---------------------------------------------------------------- rights entitlements
@pytest.mark.parametrize("name, companies, found", [
    ("Natco Pharma Ltd-re", [("NATCOPHARM", "Natco Pharma Ltd"), ("NATCO-RE", "Natco Pharma Ltd-re")], "NATCOPHARM"),
    ("Ola Electric Mobility Ltd-RE", [("OLAELEC", "Ola Electric Mobility Ltd")], "OLAELEC"),
    ("Shanti Gold International Ltd-re", [("SHANTI", "Shanti Overseas (India) Ltd"), ("SHANTIGOLD", "Shanti Gold International Ltd")], "SHANTIGOLD"),   # never by the symbol
    ("Ducon Infratech Ltd-RE", [("DUCON", "Ducon Infratechnologies Ltd")], "DUCON"),                                                                    # the exchange cuts names
    ("Urban Enviro Waste Ltd-RE", [("URBAN", "Urban Enviro Waste Management Ltd"), ("X", "Urban Enviro Waste Tools Ltd")], None),                       # two could be it
    ("Unknown Ltd-RE", [("TCS", "Tata Consultancy Services Ltd")], None),
])
def test_an_entitlements_company_is_found_by_its_name(name, companies, found):
    assert (entitlements.company_of(name, companies) or (None,))[0] == found


def test_no_market_value_for_an_entitlement_wherever_it_is_read():
    assert settled_shares.value(RE_, 25.95) == (None, "entitlement", settled_shares.NO_COMPANY) and settled_shares.value("RELIANCE", 25.95) is None
    summary = {"profile": {"symbol": RE_, "marketCapCr": 16490.85, "marketCapSource": "quote"}, "quote": {"price": 25.95, "marketCapCr": 16490.85},
               "keyMetrics": [{"key": "market_cap", "value": 16490.85, "period": "Today"}, {"key": "pe", "value": 31.0}, {"key": "dividend_yield", "value": 0.0}]}
    raw = json.dumps(summary).encode()
    body, etag = settled_shares.guard_body("summary", raw, "e", RE_)
    d = json.loads(body)
    assert d["profile"]["marketCapCr"] is None and d["quote"]["marketCapCr"] is None and d["profile"]["marketCapNote"] == settled_shares.NO_COMPANY and etag != "e"
    assert [m["value"] for m in d["keyMetrics"]] == [None, None, 0.0] and d["quote"]["price"] == 25.95
    assert settled_shares.guard_body("summary", raw, "e", "NATCOPHARM") == (raw, "e"), "a company is untouched"
    ratios = json.dumps({"latest": {"market_cap": {"value": 16490.85}, "pb": {"value": 3.0}, "roe": {"value": 9.0}}}).encode()
    r = json.loads(settled_shares.guard_body("ratios", ratios, "e", RE_, raw)[0])
    assert set(r["latest"]) == {"roe"} and r["blanks"]["market_cap"] == settled_shares.NO_COMPANY


def test_the_search_list_ranks_an_entitlement_last_and_without_a_value():
    def row(sym, cap):
        return {"symbol": sym, "name": sym, "nse_code": sym, "bse_code": "", "ready": True, "sector": None, "cls_macro": None, "cls_industry": None, "mcap": cap, "isin": None, "bse_id": None}
    d = json.loads(_search_body([row(RE_, 16490.85), row("TCS", 900.5), row("BAJAJ-AUTO", 800.0)])[0])
    assert [r[0] for r in d["rows"]] == ["TCS", "BAJAJ-AUTO", RE_] and d["mc"] == [901, 800, 0]


def test_the_page_says_what_an_entitlement_is_and_stays_out_of_search():
    about = {"symbol": "NATCOPHARM", "company": "Natco Pharma", "firstTraded": "2026-10-12", "lastTraded": "2026-10-16", "exDate": "2026-10-01"}
    r = seo.render_company(BASE, "natco-re", "Natco Pharma Ltd-re", None, {"entitlement": about})
    own = r.body.split('<nav aria-label="Main pages">')[0]
    text = re.sub(r"<[^>]+>", " ", own)
    assert r.status == 200 and r.robots == "noindex" and "noindex" in r.head and r.title == "Natco Pharma Rights Entitlement (NATCO-RE) | FinLit"
    for want in ("a temporary right to buy new shares of the company in its rights issue, not a company", "from 12 Oct 2026 to 16 Oct 2026", "ex-date was 1 Oct 2026", "no market value of its own"):
        assert want in text, want
    assert '<a href="/stocks/NATCOPHARM">Natco Pharma</a>' in own and "crore" not in text and "₹" not in text
    bare = seo.render_company(BASE, "ZZ-RE", "Unknown Ltd-RE", None, None)
    assert bare.robots == "noindex" and "Unknown Rights Entitlement (ZZ-RE)" in bare.title and "ex-date" not in bare.body and "/stocks/None" not in bare.body
    assert seo.render_company(BASE, "BAJAJ-AUTO", "Bajaj Auto Ltd", None).robots == "index"


@pytest.mark.integration
async def test_an_entitlements_page_and_data_from_the_tables(app):  # noqa: F811
    seo._cache.clear()
    async with app.state.store.pool.acquire() as c:
        await c.execute("INSERT INTO companies (symbol, name) VALUES ('ZZCOMPANY', 'Zedzed Pharma Ltd'), ('ZZ-RE', 'Zedzed Pharma Ltd-re') ON CONFLICT DO NOTHING")
        await c.executemany("INSERT INTO daily_candles (symbol, day, open, high, low, close, exch) VALUES ('ZZ-RE', $1, 1, 1, 1, 1, 'NSE') ON CONFLICT DO NOTHING", [(D(2026, 10, 12),), (D(2026, 10, 16),)])
        body = json.dumps({"actions": [{"type": "rights", "date": "2026-10-01"}, {"type": "rights", "date": "2019-01-01"}, {"type": "bonus", "date": "2026-10-05"}]})
        await c.execute("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ('ZZCOMPANY', 'consolidated', 'events', $1, 'e', now())", body)
    try:
        want = {"symbol": "ZZCOMPANY", "company": "Zedzed Pharma", "firstTraded": "2026-10-12", "lastTraded": "2026-10-16", "exDate": "2026-10-01"}
        assert await entitlements.about(app.state.store.pool, "zz-re") == want
        name, _, facts, _ = await seofacts.page(app, "ZZ-RE")
        assert facts == {"entitlement": want} and seo.render_company(BASE, "ZZ-RE", name, None, facts).robots == "noindex"
        async with new_client(app) as c:
            assert (await c.get("/api/stocks/ZZ-RE/trading")).json()["entitlement"] == want
            assert "entitlement" not in (await c.get("/api/stocks/ZZCOMPANY/trading")).json()
    finally:
        async with app.state.store.pool.acquire() as c:
            await c.execute("DELETE FROM snapshots WHERE symbol = 'ZZCOMPANY'")
            await c.execute("DELETE FROM daily_candles WHERE symbol = 'ZZ-RE'")
            await c.execute("DELETE FROM companies WHERE symbol IN ('ZZCOMPANY', 'ZZ-RE')")
        await app.state.store.redis.delete("trading:ZZ-RE", "trading:ZZCOMPANY")
        seo._cache.clear()


# ---------------------------------------------------------------- /pricing and the IPOs of one name
@pytest.mark.integration
def test_pricing_moved_to_plans_for_good():
    assert seo.REDIRECTS["pricing"] == "/plans" and "pricing" not in seo.PUBLIC and "plans" in seo.PUBLIC
    assert 'href="/pricing"' not in seo.render_static(BASE, "about").body


def ipo(i, name, year, board="sme"):
    return {"ig_id": i, "name": name, "board": board, "open_date": D(year, 1, 3) if year else None, "listing_date": None}


def test_two_issues_of_one_name_are_told_apart():
    rows = [ipo(1480, "Fabtech Technologies", 2025, "mainboard"), ipo(1168, "Fabtech  Technologies", 2025), ipo(1320, "CFF Fluid Control", 2025), ipo(539, "CFF Fluid Control", 2023),
            ipo(7, "Alone", 2025), ipo(8, None, 2025), ipo(9, None, 2025), ipo(10, "Undated", None), ipo(11, "undated", 2024)]
    assert [ipoapi.label(r, rows) for r in rows] == ["Fabtech Technologies IPO 2025 (mainboard)", "Fabtech Technologies IPO 2025 (SME)", "CFF Fluid Control IPO 2025", "CFF Fluid Control IPO 2023",
                                                     "Alone IPO", "IPO 8", "IPO 9", "Undated IPO", "undated IPO 2024"]


def test_the_ipo_page_uses_the_label_in_title_heading_and_description():
    r = {"name": "Fabtech Technologies", "board": "sme", "status": "listed", "openDate": "2025-01-03", "label": "Fabtech Technologies IPO 2025 (SME)"}
    page = seo.render_ipo(BASE, 1168, r)
    assert page.title.startswith("Fabtech Technologies IPO 2025 (SME)") and "<h1>Fabtech Technologies IPO 2025 (SME)</h1>" in page.body
    assert 'content="Fabtech Technologies IPO 2025 (SME)' in page.head
    assert "<h1>Fabtech Technologies IPO</h1>" in seo.render_ipo(BASE, 1168, {**r, "label": None}).body
