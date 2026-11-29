"""IPO subscription by category when NSE does not answer (28 Nov 2026: NSE's Akamai refuses the AWS server and FinLit's relay for its API; Crystal Crop
Protection and Mahanadi Coalfields listed without a book). InvestorGain's subscription page publishes the times subscribed by category as structured
data; it is read in NSE's book shape and named as the source. Fixture: the structured-data blocks of InvestorGain's Mahanadi Coalfields page as
published (final day, 23 Nov 2026 17:56)."""
from pathlib import Path

import httpx
import pytest

from finlit import ipogmp, iponse

FIX = (Path(__file__).parent / "fixtures" / "investorgain_subscription_mahanadi.html").read_text(encoding="utf-8")


def test_the_subscription_page_reads_in_the_books_shape():
    b = iponse.parse_ig_subscription(FIX)
    assert b["source"] == "InvestorGain" and b["total"] == 1.52 and b["demand"] == []
    assert {c["key"]: c["times"] for c in b["categories"]} == {"qib": 4.95, "nii": 0.66, "bnii": 0.62, "snii": 0.75, "retail": 0.48}
    assert all(c["offered"] is None and c["bid"] is None for c in b["categories"])       # InvestorGain publishes no bids: never made up
    assert "23rd Nov 2026" in b["asOf"]


def test_no_figures_no_book():
    assert iponse.parse_ig_subscription("") is None and iponse.parse_ig_subscription("<html>no data</html>") is None
    na = FIX.replace('"value":"4.95"', '"value":"NA"')
    assert "qib" not in {c["key"] for c in iponse.parse_ig_subscription(na)["categories"]}   # 'NA' is left out, never read as zero


def test_the_subscription_address():
    assert iponse.ig_subscription_url("https://www.investorgain.com/gmp/mahanadi-coalfields-ipo/2401/") == "https://www.investorgain.com/subscription/mahanadi-coalfields-ipo/2401/"
    assert iponse.ig_subscription_url("https://example.com/gmp/x/1/") is None and iponse.ig_subscription_url(None) is None


# ------------------------------------------------------------------------------------------------ the job, against Postgres
from test_auth import app  # noqa: F401,E402
from test_integration import ingested, make_settings, store  # noqa: F401,E402
from test_ipogmp import page as gmp_page  # noqa: E402
from test_iporecord import page as record_page  # noqa: E402


class RefusingNse:
    def __init__(self):
        self.asked = 0

    async def ipo(self, symbol):
        self.asked += 1
        raise RuntimeError(f"NSE did not answer for {symbol}")                 # what the Akamai refusal looks like to the job

    async def aclose(self):
        pass


@pytest.mark.integration
async def test_nse_refuses_and_the_book_comes_from_investorgain(app):  # noqa: F811
    full = gmp_page().replace("</body>", record_page()[record_page().index("<script>"):])
    asked = []

    def handler(req: httpx.Request) -> httpx.Response:
        u = str(req.url)
        asked.append(u)
        if "sitemap" in u:
            return httpx.Response(200, text="<loc>https://www.investorgain.com/gmp/bls-polymers-ipo/1849/</loc>")
        if "/subscription/" in u:
            return httpx.Response(200, text=FIX)
        return httpx.Response(200, text=full)

    st = app.state.store
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM ipo_gmp")
    nse = RefusingNse()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        out = await ipogmp.refresh(st, pause_s=0, http=http, nse=nse)
    assert (out["nseErrors"], out["igAsked"], out["igBooks"]) == (1, 1, 1)
    assert "https://www.investorgain.com/subscription/bls-polymers-ipo/1849/" in asked
    async with st.pool.acquire() as conn:
        book = await conn.fetchval("SELECT nse_book FROM ipo_gmp WHERE ig_id = 1849")
    import json
    book = json.loads(book) if isinstance(book, str) else book
    assert book["source"] == "InvestorGain" and book["total"] == 1.52
    from finlit import ipoapi
    ipoapi._history.update(t=0.0, body=None)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        row = (await c.get("/api/ipos/history")).json()["items"][0]
        assert (row["subQib"], row["subNii"], row["subRetail"]) == (4.95, 0.66, 0.48)
        rec = (await c.get("/api/ipos/record/1849")).json()
        assert rec["nseBook"]["source"] == "InvestorGain" and rec["bookAskedAt"]                  # when the book was last asked, for the page's note


@pytest.mark.integration
async def test_neither_answers_the_issue_is_asked_again_next_run(app):  # noqa: F811
    full = gmp_page().replace("</body>", record_page()[record_page().index("<script>"):])

    def handler(req: httpx.Request) -> httpx.Response:
        u = str(req.url)
        if "sitemap" in u:
            return httpx.Response(200, text="<loc>https://www.investorgain.com/gmp/bls-polymers-ipo/1849/</loc>")
        if "/subscription/" in u:
            return httpx.Response(503, text="busy")
        return httpx.Response(200, text=full)

    st = app.state.store
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM ipo_gmp")
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        out = await ipogmp.refresh(st, pause_s=0, http=http, nse=RefusingNse())
    assert out["igBooks"] == 0
    async with st.pool.acquire() as conn:
        assert await conn.fetchval("SELECT nse_checked_at FROM ipo_gmp WHERE ig_id = 1849") is None   # not marked checked: asked again next run


@pytest.mark.integration
async def test_investorgain_has_no_figures_the_issue_is_marked_checked(app):  # noqa: F811
    # InvestorGain answered (no subscription figures, or no page): marked as asked, so it cannot sit at the head of every run's list while NSE refuses
    full = gmp_page().replace("</body>", record_page()[record_page().index("<script>"):])

    def handler(req: httpx.Request) -> httpx.Response:
        u = str(req.url)
        if "sitemap" in u:
            return httpx.Response(200, text="<loc>https://www.investorgain.com/gmp/bls-polymers-ipo/1849/</loc>")
        if "/subscription/" in u:
            return httpx.Response(404, text="not found")
        return httpx.Response(200, text=full)

    st = app.state.store
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM ipo_gmp")
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        out = await ipogmp.refresh(st, pause_s=0, http=http, nse=RefusingNse())
    assert (out["igAsked"], out["igBooks"]) == (1, 0)
    async with st.pool.acquire() as conn:
        row = await conn.fetchrow("SELECT nse_book, nse_checked_at FROM ipo_gmp WHERE ig_id = 1849")
    assert row["nse_book"] is None and row["nse_checked_at"] is not None


@pytest.mark.integration
async def test_a_missing_book_is_asked_again_the_next_day(app):  # noqa: F811
    # an issue marked as asked with no book (as the code before the InvestorGain fallback did when NSE refused) is asked again a day later, and
    # migration 157 clears that mark on every listed issue that still has no book
    import pathlib
    st = app.state.store
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM ipo_gmp")
        await conn.execute("""INSERT INTO ipo_gmp (ig_id, url, name, issue_price, listed, board, nse, listing_date, nse_checked_at)
            VALUES (1, 'u1', 'Recent', 100, true, 'mainboard', 'RECENT', current_date - 20, now() - interval '2 days'),
                   (2, 'u2', 'Old', 100, true, 'mainboard', 'OLD', current_date - 200, now() - interval '2 days'),
                   (3, 'u3', 'Today', 100, true, 'mainboard', 'TODAY', current_date - 20, now())""")
        assert [r["nse"] for r in await conn.fetch(ipogmp.NSE_TODO_SQL, 10)] == ["RECENT"]
        sql = (pathlib.Path(ipogmp.__file__).parent / "migrations" / "157_ipo_book_reask.sql").read_text()
        await conn.execute(sql)
        assert sorted(r["nse"] for r in await conn.fetch(ipogmp.NSE_TODO_SQL, 10)) == ["OLD", "RECENT", "TODAY"]
