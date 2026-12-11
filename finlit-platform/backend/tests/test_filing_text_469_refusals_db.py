"""Task #469 (29 Nov 2026), against Postgres: one refused PDF never stops the filing-text job.

Live on 29 Nov 2026 (run:read-filings): "read 0, tried 0, stopReason: host refused: nsearchives.nseindia.com refused the request (403)", status ok,
"up to date", every run. The newest pending filing's PDF was refused (NSE's archive refuses some single files even through the relay), the job stopped
at once without recording it, so the next run asked the same file first and stopped again: no filing ever got its PDF lead, the v1.1 gate left the
order wins and ratings Not scored, and the few filings scored from the exchange's one-line description read 0.00 (the news-sentiment job's
"100% neutral" warning). Now a refused file is kept as failed (asked again after 3, 9, 27 days), the run goes on to the next file, a host is left for
the run only after HOST_REFUSALS refusals in a row (robots.txt at once), other hosts keep being read, and the run says so (status partial)."""
from datetime import date, timedelta

import httpx
import pytest

from finlit import filing_text as F
from finlit.earnings import transcripts as T
from tests.test_filing_text_365 import LETTER, make_pdf
from tests.test_filing_text_365_db import clean, item
from tests.test_integration import make_settings, store  # noqa: F401  (the fixture)

pytestmark = pytest.mark.integration
TODAY = date.today()
NSE = "https://nsearchives.nseindia.com/corporate/"
BSE = "https://www.bseindia.com/xml-data/corpfiling/AttachLive/"
ORDER = "Larsen & Toubro Limited has informed the Exchange about Bagging/Receiving of orders/contracts"


class RefusingFetcher:
    """As the shared fetcher: a 403 marks the host blocked for the run (Fetcher.blocked), and a blocked host is refused before it is asked."""

    def __init__(self, files, refuse=(), robots_refused=()):
        self.files, self.refuse, self.robots_refused, self.asked, self.blocked = files, set(refuse), set(robots_refused), [], {}

    async def pdf(self, url, cap=None):
        host = url.split("/")[2]
        if host in self.blocked:
            raise T.Blocked(self.blocked[host])
        if host in self.robots_refused:
            self.blocked[host] = "robots.txt refused (403)"
            raise T.Blocked(self.blocked[host])
        self.asked.append(url)
        if url in self.refuse:
            self.blocked[host] = f"{host} refused the request (403)"
            # since #1136 the real fetcher asks an NSE file at nsearchives.nseindia.in before it gives up, and says so (Fetcher.pdf)
            raise T.Blocked(self.blocked[host] + ("; nsearchives.nseindia.in refused it too" if host in T.ARCHIVE_MIRROR else ""))
        if url not in self.files:
            raise T.FetchFailed("HTTP 404")
        return self.files[url]

    async def aclose(self):
        pass


async def reads(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        return {r["feed_id"]: dict(r) for r in await conn.fetch("SELECT feed_id, status, tries, reason, retry_after FROM filing_reads")}


async def test_one_refused_file_is_recorded_and_the_run_goes_on_to_the_next(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await clean(conn)
        newest = await item(conn, "news", "Bagging/Receiving of orders/contracts", ORDER, NSE + "refused.pdf", 1)
        nxt = await item(conn, "news", "Credit Rating", "Larsen & Toubro Limited has informed the Exchange about Credit Rating", NSE + "rating.pdf", 2)
    fetch = RefusingFetcher({NSE + "rating.pdf": make_pdf(LETTER)}, refuse=[NSE + "refused.pdf"])
    res = await F.read_pending(store, limit=10, max_minutes=5, fetcher=fetch)
    assert fetch.asked == [NSE + "refused.pdf", NSE + "rating.pdf"]          # the refusal did not stop the run (before: tried 0, read 0)
    assert res["read"] == 1 and res["refused"] == 1 and res["tried"] == 2 and res["status"] == "ok" and "stopReason" not in res
    r = await reads(store)
    assert r[newest]["status"] == "failed" and r[newest]["reason"].startswith("refused: ") and r[newest]["retry_after"] is not None
    assert r[nxt]["status"] == "ok"
    async with store.pool.acquire() as conn:
        assert (await conn.fetchval("SELECT lead_src FROM feed_items WHERE id = $1", nxt)) == "pdf"
    fetch2 = RefusingFetcher({}, refuse=[NSE + "refused.pdf"])
    again = await F.read_pending(store, limit=10, max_minutes=5, fetcher=fetch2)
    assert fetch2.asked == [] and again["tried"] == 0                        # the refused file waits its 3 days: it never again takes the first place


async def test_a_host_is_left_after_three_refusals_in_a_row_and_other_hosts_are_still_read(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await clean(conn)
        refused = [await item(conn, "news", "Bagging/Receiving of orders/contracts", ORDER, NSE + f"r{i}.pdf", 1 + i) for i in range(3)]
        later = await item(conn, "news", "Bagging/Receiving of orders/contracts", ORDER, NSE + "later.pdf", 5)
        bse = await item(conn, "news", "Credit Rating", "Credit Rating", BSE + "rating.pdf", 6)
    fetch = RefusingFetcher({BSE + "rating.pdf": make_pdf(LETTER), NSE + "later.pdf": make_pdf(LETTER)}, refuse=[NSE + f"r{i}.pdf" for i in range(3)])
    res = await F.read_pending(store, limit=10, max_minutes=5, fetcher=fetch)
    assert fetch.asked == [NSE + "r0.pdf", NSE + "r1.pdf", NSE + "r2.pdf", BSE + "rating.pdf"]   # NSE left after 3 in a row; BSE still read
    assert res["refused"] == 3 and res["read"] == 1 and res["hostLeft"] == 1
    assert res["status"] == "partial" and "nsearchives.nseindia.com refused 3 files in a row" in res["why"]
    assert "the next run continues" in res["stopReason"]
    r = await reads(store)
    assert all(r[i]["status"] == "failed" for i in refused) and r[bse]["status"] == "ok"
    assert later not in r                                                    # not asked, not recorded: it keeps its place
    fetch2 = RefusingFetcher({NSE + "later.pdf": make_pdf(LETTER)})
    again = await F.read_pending(store, limit=10, max_minutes=5, fetcher=fetch2)
    assert fetch2.asked == [NSE + "later.pdf"] and again["read"] == 1 and again["status"] == "ok"


async def test_a_refusal_between_two_reads_does_not_count_towards_leaving_the_host(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await clean(conn)
        for i in range(5):
            await item(conn, "news", "Bagging/Receiving of orders/contracts", ORDER, NSE + f"f{i}.pdf", 1 + i)
    refuse = [NSE + "f0.pdf", NSE + "f1.pdf", NSE + "f3.pdf", NSE + "f4.pdf"]
    fetch = RefusingFetcher({NSE + "f2.pdf": make_pdf(LETTER)}, refuse=refuse)
    res = await F.read_pending(store, limit=10, max_minutes=5, fetcher=fetch)
    assert len(fetch.asked) == 5 and res["refused"] == 4 and res["read"] == 1 and res["hostLeft"] == 0 and res["status"] == "ok"


async def test_robots_refusal_leaves_the_host_at_once_without_blaming_the_file(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await clean(conn)
        a = await item(conn, "news", "Bagging/Receiving of orders/contracts", ORDER, NSE + "a.pdf", 1)
        b = await item(conn, "news", "Bagging/Receiving of orders/contracts", ORDER, NSE + "b.pdf", 2)
    fetch = RefusingFetcher({}, robots_refused=["nsearchives.nseindia.com"])
    res = await F.read_pending(store, limit=10, max_minutes=5, fetcher=fetch)
    assert res["status"] == "partial" and res["hostLeft"] == 2 and res["tried"] == 0 and "robots.txt" in res["why"]
    r = await reads(store)
    assert a not in r and b not in r


async def test_the_real_fetcher_asks_the_next_file_after_a_403(store):  # noqa: F811
    """The shared fetcher marks a host blocked after a 403 on a file; the job clears that mark so the next file of the host is asked."""
    async with store.pool.acquire() as conn:
        await clean(conn)
        await item(conn, "news", "Bagging/Receiving of orders/contracts", ORDER, NSE + "x.pdf", 1)
        ok = await item(conn, "news", "Credit Rating", "Credit Rating", NSE + "y.pdf", 2)
    pdf = make_pdf(LETTER)
    asked = []

    def handler(req: httpx.Request):
        asked.append(req.url.path)
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        if req.url.path.endswith("x.pdf"):
            return httpx.Response(403, content=b"Access Denied")
        return httpx.Response(200, content=pdf)

    async def nosleep(_):
        return None

    f = T.Fetcher(budget=50, transport=httpx.MockTransport(handler), sleep=nosleep, pause=0, relay=("https://relay.invalid", ""))
    f.relay = None                                       # no relay in this test: the host's own 403 stands
    try:
        res = await F.read_pending(store, limit=10, max_minutes=5, fetcher=f)
    finally:
        await f.aclose()
    assert "/corporate/y.pdf" in asked and res["read"] == 1 and res["refused"] == 1
    r = await reads(store)
    assert r[ok]["status"] == "ok"
