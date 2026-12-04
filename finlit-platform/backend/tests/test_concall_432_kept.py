"""Task #432 rework (29 Nov 2026, the founder's screenshot): AI Summary on DHARARAIL's and HRHNEXT's 27 Nov calls answered "The exchange did not give
the file to FinLit just now, so no summary was written". A summary downloaded its presentation from the exchange at the moment it was asked for, so a
refusal at that moment (NSE's archive refused some files at .com until task #469) left the member with no summary. The `concalls` job now keeps the
text of each company's newest presentation of the last two weeks ahead of time, and the summary opens from FinLit's copy."""

import dataclasses
from datetime import date, timedelta

import pytest

from finlit.concall import api as A
from finlit.concall import service as S
from test_auth import app, signed_in  # noqa: E402,F401  (fixtures and helpers)
from test_integration import ingested, store  # noqa: E402,F401  (fixtures)

BASE = "https://nsearchives.nseindia.com/corporate/K432_"
DHARA, DHARA_OLD, HRH, OLD, SCAN, REFUSED, READ = (BASE + n + ".pdf" for n in ("dhara", "dhara_old", "hrh", "old", "scan", "refused", "read"))
TEXT = {DHARA: ["H1 FY27 revenue Rs 120 crore, up 18% on H1 FY26.", "Order book Rs 900 crore."], HRH: ["Revenue grew 30%."],
        SCAN: ["", "  "], READ: ["Should not be downloaded."]}
SUMMARY = "## H1 FY27 results\n- Revenue Rs 120 crore, up 18% on H1 FY26 (p. 1)\n## Orders\n- Order book Rs 900 crore (p. 2)"


async def _seed(app):
    t = date.today()
    rows = [(DHARA, "K432DHARA", t - timedelta(days=7)), (DHARA_OLD, "K432DHARA", t - timedelta(days=10)), (HRH, "K432HRH", t - timedelta(days=6)),
            (OLD, "K432OLD", t - timedelta(days=30)), (SCAN, "K432SCAN", t - timedelta(days=5)), (REFUSED, "K432REF", t - timedelta(days=4)),
            (READ, "K432READ", t - timedelta(days=3))]
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM concall_docs")
        await conn.execute("DELETE FROM concall_summaries")
        await conn.execute("DELETE FROM document_pages WHERE link LIKE $1", BASE + "%")
        await conn.executemany("INSERT INTO concall_docs (link, symbol, kind, title, filed, status) VALUES ($1, $2, 'presentation', 'Investor Presentation', $3, 'read')",
                               rows)
    from finlit.ask import docstore      # one FinLit AI or Discovery read already: kept, never downloaded again
    await docstore.put_pages(app.state.store, READ, "K432READ", "Investor presentation", "Investor Presentation", t - timedelta(days=3), ["Kept before."])


def _reader(reads):
    from finlit.ask.pages import ToolError

    async def pages_of(link):
        reads.append(link)
        if link == REFUSED:
            raise ToolError("The exchange did not give the file just now (nsearchives.nseindia.com refused the request (403)).")
        return TEXT.get(link, ["No call."])
    return pages_of


async def _row(app, link):
    async with app.state.store.pool.acquire() as conn:
        return await conn.fetchrow("SELECT status, pages, tries, why FROM concall_docs WHERE link = $1", link)


@pytest.mark.integration
async def test_the_job_keeps_each_companys_newest_presentation_once_and_tries_a_refused_one_three_times(app):
    from finlit.ask import docstore
    await _seed(app)
    reads = []
    res = await S.run(app.state.store, pages_of=_reader(reads))
    mine = [r for r in reads if r.startswith(BASE)]
    assert sorted(mine) == sorted([DHARA, HRH, SCAN, REFUSED])          # not the older DHARA one, not one of 30 days ago, not one kept already
    assert res["presentationsKept"] >= 4 and res["presentationsNotKept"] >= 1  # DHARA, HRH, the scan and the one kept before; the refused one
    assert await docstore.get_pages(app.state.store, DHARA) == TEXT[DHARA]
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT kind FROM document_pages WHERE link = $1", DHARA) == "Investor presentation"
    d, s, x, k = (await _row(app, DHARA), await _row(app, SCAN), await _row(app, REFUSED), await _row(app, READ))
    assert (d["status"], d["pages"], d["tries"], d["why"]) == ("read", 2, 0, None)
    assert (s["pages"], s["tries"]) == (2, 0) and "scan" in s["why"] and await docstore.get_pages(app.state.store, SCAN) is None
    assert (x["status"], x["pages"], x["tries"]) == ("read", None, 1) and "did not give the file" in x["why"]
    assert (k["pages"], k["tries"]) == (1, 0)
    for n in (2, 3, 3):                                                    # tried again on the next runs, three tries in all
        await S.run(app.state.store, pages_of=_reader(reads))
        assert (await _row(app, REFUSED))["tries"] == n
    assert [r for r in reads if r.startswith(BASE)].count(DHARA) == 1 and reads.count(REFUSED) == 3


@pytest.mark.integration
async def test_the_summary_opens_from_the_kept_text_when_the_exchange_refuses_the_file(app, monkeypatch):
    await _seed(app)
    await S.run(app.state.store, pages_of=_reader([]))
    from finlit.ask import pages as P

    async def refused(link):
        raise P.ToolError("The exchange did not give the file just now (nsearchives.nseindia.com refused the request (403)).")
    monkeypatch.setattr(P, "_download_pages", refused)               # the exchange refuses now, as on 29 Nov
    seen = []

    async def write(request, row, pages, name):
        seen.append(pages)
        return SUMMARY
    monkeypatch.setattr(A, "_write_summary", write)
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key=app.state.settings.anthropic_api_key or "test-key")
    gold = await signed_in(app, "cc432kept@example.com", plan="gold")
    r = await gold.post("/api/concalls/summary", json={"link": DHARA})
    assert r.status_code == 200, r.text
    assert r.json()["text"] == SUMMARY and r.json()["source"] == "presentation" and seen == [TEXT[DHARA]]
    r = await gold.post("/api/concalls/summary", json={"link": REFUSED})   # not kept (refused by the job too): the same reason as before, no summary used
    assert r.status_code == 503 and r.json()["detail"]["status"] == "not_given"
