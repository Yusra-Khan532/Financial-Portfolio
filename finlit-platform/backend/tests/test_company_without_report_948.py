"""Task #948, part B: a company without a report (RBL Bank, whose figures the accuracy check holds back) is a real company: its page says what FinLit does hold of it
and why no figure is shown, and goes back to its figures by itself once a report is stored."""
import html
import re

import pytest

from finlit import seo, seofacts
from test_auth import app  # noqa: F401
from test_integration import ingested, store  # noqa: F401
from test_seo import BASE


def own(r):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r.body.split('<nav aria-label="Main pages">')[0]))


HELD = {"missing": "its last load, on 23 Dec 2026, did not pass FinLit's accuracy checks, so its figures are held back.",
        "known": {"nse": "RBLBANK", "bse": "540065", "macro": "Financial Services", "sector": "Financial Services", "industry": "Banks", "basic": "Private Sector Bank", "isin": "INE976G01028",
                  "listing": {"id": 77, "name": "RBL Bank", "day": "2016-08-31"}, "peers": [("AXISBANK", "Axis Bank Ltd"), ("HDFCBANK", "HDFC Bank Ltd")],
                  "filings": [("2026-12-23", "RBL Bank Limited has informed <the> Exchange", "https://nsearchives.nseindia.com/x.pdf"), ("2026-12-20", "Older", "javascript:alert(1)")]}}


def test_a_company_without_a_report_says_what_is_held_and_why_there_are_no_figures():
    r = seo.render_company(BASE, "RBLBANK", "RBL Bank Ltd", None, HELD)
    t = html.unescape(own(r))
    assert r.title == "RBL Bank: Listing, Filings and Similar Companies | FinLit" and "from its filings and prices" not in t
    assert r.robots == "index" and "<h1>RBL Bank Ltd (RBLBANK): what FinLit holds</h1>" in r.body
    for want in ("(NSE: RBLBANK, BSE: 540065) is a listed Indian company in the Private Sector Bank industry.", "did not pass FinLit's accuracy checks", "Financial Services > Banks > Private Sector Bank",
                 "INE976G01028", "listed on 31 Aug 2016", "23 Dec 2026: ", "Axis Bank (AXISBANK)"):
        assert want in t, want
    assert 'href="/ipo/77"' in r.body and 'href="/stocks/HDFCBANK"' in r.body and "javascript:" not in r.body and "<the>" not in r.body
    assert "₹" not in t and "crore" not in t and not re.search(r"\bP/E\b|market cap", t, re.I), "never a figure that is held back"
    bare = seo.render_company(BASE, "ZZNONE", "Zed Ltd", None, {"missing": "its statements have not been loaded yet.", "known": {}})
    assert "No figures are shown for Zed yet" in bare.body and "share analysis</h1>" in bare.body


def test_the_page_goes_back_to_its_figures_with_its_report():
    r = seo.render_company(BASE, "RBLBANK", "RBL Bank Ltd", None, {"metrics": {"roe": {"v": 9.0, "p": "FY26"}}, "ratiosAsOf": "2026-12-24", "statement": "standalone"})
    assert "Share Price" in r.title and "Listing, Filings" not in r.title and "what FinLit holds" not in r.body and "No figures are shown" not in r.body


@pytest.mark.integration
async def test_what_is_held_is_read_from_the_tables(app):  # noqa: F811
    seo._cache.clear()
    pool = app.state.store.pool
    async with pool.acquire() as c:
        for sym, name in (("ZZBANK", "Zed Bank Ltd"), ("ZZPEER", "Peer Bank Ltd"), ("ZZP-RE", "Peer Bank Ltd-re")):
            await c.execute("INSERT INTO companies (symbol, name, nse_code, bse_code) VALUES ($1, $2, $1, '999001')", sym, name)
            await c.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, rule_version) VALUES ($1, 'Fin', 'Fin', 'Banks', 'Zed Banks', 1)", sym)
        for sym in ("ZZPEER", "ZZP-RE"):
            await c.execute("INSERT INTO scores (symbol, statement, model, market_cap, updated_at) SELECT $1, 'standalone', 'v1', 10, now()", sym)
        for i, src in ((1, "Exchange filing"), (2, "A newspaper")):
            await c.execute("INSERT INTO feed_items (kind, title, symbol, source, link, item_date) VALUES ('news', $1, 'ZZBANK', $2, 'https://x.example/a.pdf', current_date - 1)", f"Item {i}", src)
    try:
        async with pool.acquire() as c:
            k = await seofacts.known(c, "ZZBANK")
        assert (k["nse"], k["bse"], k["basic"], k["peers"]) == ("ZZBANK", "999001", "Zed Banks", [("ZZPEER", "Peer Bank Ltd")]) and [f[1] for f in k["filings"]] == ["Item 1"] and "listing" not in k
        name, _, facts, _ = await seofacts.page(app, "ZZBANK")
        assert facts["missing"] and "Peer Bank" in seo.render_company(BASE, "ZZBANK", name, None, facts).body
    finally:
        async with pool.acquire() as c:
            await c.execute("DELETE FROM feed_items WHERE symbol = 'ZZBANK'")
            for t in ("scores", "company_classification", "companies"):
                await c.execute(f"DELETE FROM {t} WHERE symbol IN ('ZZBANK', 'ZZPEER', 'ZZP-RE')")
        seo._cache.clear()
