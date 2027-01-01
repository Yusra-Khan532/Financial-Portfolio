"""GET /api/stocks/{symbol}/documents: the annual reports and older calls of the company report's News and filings section (25 Dec 2026)."""

from datetime import date

import pytest

from finlit.report_documents import shape
from test_auth import app, new_client  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, store  # noqa: F401  (fixture)

NSE = "https://nsearchives.nseindia.com/"


def row(kind, fy, q, name, filed=None, pages=None):
    return {"kind": kind, "fy": fy, "quarter": q, "link": NSE + name, "filed": filed, "pages": pages}


def test_one_report_a_year_and_one_row_a_call_newest_first():
    out = shape([row("Call transcript", 2027, 1, "t1.pdf", date(2026, 8, 14)), row("Investor presentation", 2027, 1, "p1.pdf", date(2026, 8, 11)),
                 row("Annual report", 2026, 0, "ar26.pdf", date(2026, 9, 3), 312), row("Annual report", 2026, 0, "notice.pdf", date(2026, 9, 3), 20),
                 row("Investor presentation", 2026, 4, "p4.pdf", date(2026, 5, 19)), row("Annual report", 2025, 0, "ar25.pdf")])
    assert [(a["fy"], a["link"][-8:], a["filed"]) for a in out["annual"]] == [(2026, "ar26.pdf", "2026-09-03"), (2025, "ar25.pdf", None)]
    assert out["calls"] == [{"fy": 2027, "quarter": 1, "date": "2026-08-11", "transcript": NSE + "t1.pdf", "ppt": NSE + "p1.pdf"},
                            {"fy": 2026, "quarter": 4, "date": "2026-05-19", "transcript": None, "ppt": NSE + "p4.pdf"}]
    assert shape([]) == {"annual": [], "calls": []}


@pytest.mark.integration
async def test_over_http_links_only_and_never_a_letter_or_a_lost_file(app):  # noqa: F811
    async with app.state.store.pool.acquire() as c:
        await c.execute("DELETE FROM doc_history WHERE symbol = 'DOCSTEST'")
        for name, kind, fy, q, state in (("a.pdf", "Annual report", 2026, 0, "kept"), ("letter.pdf", "Annual report", 2025, 0, "letter"),
                                         ("gone.pdf", "Call transcript", 2027, 1, "failed"), ("deck.pdf", "Investor presentation", 2027, 1, "pending"), ("r.pdf", "Results filing", 2027, 1, "kept")):
            await c.execute("INSERT INTO doc_history (link, symbol, kind, title, filed, fy, quarter, source, state) VALUES ($1, 'DOCSTEST', $2, 't', '2026-08-01', $3, $4, 'feed', $5)",
                            NSE + "docstest/" + name, kind, fy, q, state)
    async with new_client(app) as c:
        await over_http(c)


async def over_http(c):
    r = await c.get("/api/stocks/DOCSTEST/documents")
    assert r.status_code == 200 and "public" in r.headers["cache-control"]
    assert [a["link"][-5:] for a in r.json()["annual"]] == ["a.pdf"] and [(x["transcript"], x["ppt"][-8:]) for x in r.json()["calls"]] == [(None, "deck.pdf")]
    assert (await c.get("/api/stocks/NOSUCHCO/documents")).json() == {"annual": [], "calls": []}            # the section says so; not an error
    assert (await c.get("/api/stocks/%3Cb%3E/documents")).status_code == 400
