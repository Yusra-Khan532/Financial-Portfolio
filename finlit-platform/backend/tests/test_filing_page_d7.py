"""Task #840 (docs/finlit-ai/PLAN.md D7, "proof you can open"): a figure found in a kept filing opens that filing's page.

  1. B4's figure check splits a filing read into its pages, so a found figure carries its document, date and page and links to /filing/<id>/<page>
     with the figure to mark; a figure from any other read keeps its page as before.
  2. GET /api/filings/{id}/{page} serves that page's text as FinLit read it, with the exchange's own file at that page; public, the same for all.
"""
from __future__ import annotations

import json
from datetime import date

from finlit.ask import figcheck as F
from test_ask import pg
from test_auth import anon, app  # noqa: F401,F811
from test_integration import ingested, store  # noqa: F401,F811

LINK = "https://nsearchives.nseindia.in/corporate/D7TEST_results.pdf"
READ = json.dumps({"tool": "read_company_document", "data": {"symbol": "D7TEST", "document": "Results filing", "filed": "2026-10-17", "link": LINK,
                   "text": [{"page": 3, "text": "Revenue from operations was 23,295.40 crore."}, {"page": 7, "text": "Net profit 1,494 crore for the quarter."}]}})


def test_a_filing_read_is_split_into_its_pages():
    pages = F.doc_pages(READ)
    assert [(p["page"], p["document"], p["filed"], p["link"]) for p in pages] == [(3, "Results filing", "2026-10-17", LINK), (7, "Results filing", "2026-10-17", LINK)]
    assert F.doc_pages("not json") == [] and F.filing_id(LINK) == F.filing_id(LINK) and len(F.filing_id(LINK)) == 16


def test_a_figure_found_in_a_filing_links_to_its_page_with_the_figure():
    res = F.check("Net profit was ₹1,494 Cr in Jul–Sep 2026.", [("read_company_document", {"symbol": "D7TEST"}, READ)],
                  link_of=lambda n, a: {"label": "Annual reports & presentations", "to": "/documents"})
    src = next(i for i in res["items"] if i["found"])["source"]
    assert src["label"] == "Results filing, 17 Oct 2026, p.7"
    assert src["to"] == f"/filing/{F.filing_id(LINK)}/7?f=%E2%82%B91%2C494%20Cr" and len(src["to"]) <= 199
    other = F.check("ROE was 43.37%.", [("get_ratios", {"symbol": "TCS"}, '{"roe": 43.37}')], link_of=lambda n, a: {"label": "TCS company report", "to": "/stocks/TCS"})
    assert other["items"][0]["source"] == {"label": "TCS company report", "to": "/stocks/TCS"}


@pg
async def test_the_page_route_serves_the_stored_page(app, anon):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM document_pages WHERE symbol = 'D7TEST'")
        await conn.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, 'D7TEST', 'Results filing', 'Q2 results', $2, $3::jsonb)",
                           LINK, date(2026, 10, 17), json.dumps(["Page one.", "Page two.", "Revenue from operations was 23,295.40 crore."]))
    try:
        r = await anon.get(f"/api/filings/{F.filing_id(LINK)}/3")
        b = r.json()
        assert r.status_code == 200 and r.headers["cache-control"] == "public, max-age=3600"
        assert (b["symbol"], b["document"], b["filed"], b["page"], b["pages"]) == ("D7TEST", "Results filing", "2026-10-17", 3, 3)
        assert b["text"] == "Revenue from operations was 23,295.40 crore." and b["source"] == LINK + "#page=3"
        assert (await anon.get(f"/api/filings/{F.filing_id(LINK)}/9")).status_code == 404
        assert (await anon.get("/api/filings/0000000000000000/1")).status_code == 404
        assert (await anon.get("/api/filings/not-an-id/1")).status_code == 400
    finally:
        async with app.state.store.pool.acquire() as conn:
            await conn.execute("DELETE FROM document_pages WHERE symbol = 'D7TEST'")
