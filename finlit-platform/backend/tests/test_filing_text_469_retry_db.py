"""Task #469 (30 Nov 2026), against Postgres: a file refused at nsearchives.nseindia.com before the job asked NSE's other address is asked again now, once.

Live on 30 Nov 2026: 68 of the 76 newest news filings of 16 large companies were still Not scored. Their PDFs were refused at .com on 29 Nov, before
#1136 made the job ask nsearchives.nseindia.in (which serves them: all 75 were read there offline), and were kept as failed with a 3-day wait, so
L&T's order wins and the other newest filings would get no PDF lead until about 2 Dec. A refusal recorded since #1136 names what .in did ("...; nsearchives.
nseindia.in refused it too"), so the old ones are told apart by their reason alone. They are asked again now, once; any other failure keeps its wait.
Also: a lead taken with lead-2 is read again under lead-3."""
from datetime import timedelta

import pytest

from finlit import filing_text as F
from tests.test_filing_text_365 import make_pdf
from tests.test_filing_text_365_db import FakeFetcher, clean, item
from tests.test_filing_text_469_lead3 import AXIS
from tests.test_integration import make_settings, store  # noqa: F401  (the fixture)

pytestmark = pytest.mark.integration
NSE = "https://nsearchives.nseindia.com/corporate/"
ORDER = "Larsen & Toubro Limited has informed the Exchange about Bagging/Receiving of orders/contracts"
LETTER = ["Dear Sirs,", "Sub: Larsen & Toubro wins a significant order",
          "Larsen & Toubro has won a significant order worth Rs. 2,500 crore from the National Highways Authority of India for an expressway.",
          "Yours faithfully,"]
BEFORE = "refused: nsearchives.nseindia.com refused the request (403)"
BOTH = "refused: nsearchives.nseindia.com refused the request (403); nsearchives.nseindia.in refused it too"


async def failed(conn, feed_id, reason, days_left=2):
    await conn.execute("INSERT INTO filing_reads (feed_id, status, tries, reason, read_at, retry_after) VALUES ($1, 'failed', 1, $2, now(), now() + $3::interval)",
                       feed_id, reason, timedelta(days=days_left))


async def test_a_file_refused_only_at_com_before_the_other_address_existed_is_asked_again_now_once(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await clean(conn)
        old = await item(conn, "news", "Bagging/Receiving of orders/contracts", ORDER, NSE + "old.pdf", 5)
        await failed(conn, old, BEFORE)
        both = await item(conn, "news", "Bagging/Receiving of orders/contracts", ORDER, NSE + "both.pdf", 4)
        await failed(conn, both, BOTH)
        gone = await item(conn, "news", "Bagging/Receiving of orders/contracts", ORDER, NSE + "gone.pdf", 3)
        await failed(conn, gone, "HTTP 404")
    fetch = FakeFetcher({NSE + "old.pdf": make_pdf(LETTER)})
    res = await F.read_pending(store, limit=10, max_minutes=5, fetcher=fetch)
    assert fetch.asked == [NSE + "old.pdf"]                 # the refusals since #1136 and every other failure keep their wait
    assert res["read"] == 1
    async with store.pool.acquire() as conn:
        lead, src = await conn.fetchrow("SELECT lead, lead_src FROM feed_items WHERE id = $1", old)
        r = await conn.fetchrow("SELECT status, tries, rules FROM filing_reads WHERE feed_id = $1", old)
    assert src == "pdf" and "Rs. 2,500 crore" in lead and r["status"] == "ok" and r["tries"] == 2 and r["rules"] == F.LEAD_RULES
    again = FakeFetcher({})
    await F.read_pending(store, limit=10, max_minutes=5, fetcher=again)
    assert again.asked == []


async def test_the_early_retry_happens_once_a_second_failure_waits_as_before(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await clean(conn)
        old = await item(conn, "news", "Bagging/Receiving of orders/contracts", ORDER, NSE + "old.pdf", 5)
        await failed(conn, old, BEFORE)
    res = await F.read_pending(store, limit=10, max_minutes=5, fetcher=FakeFetcher({}))      # this time the file is gone (404)
    assert res["failed"] == 1
    async with store.pool.acquire() as conn:
        r = await conn.fetchrow("SELECT status, tries, reason, retry_after > now() + interval '8 days' AS waits FROM filing_reads WHERE feed_id = $1", old)
    assert r["status"] == "failed" and r["tries"] == 2 and r["reason"] == "HTTP 404" and r["waits"]       # the second wait: 9 days
    again = FakeFetcher({})
    await F.read_pending(store, limit=10, max_minutes=5, fetcher=again)
    assert again.asked == []


async def test_a_lead_taken_with_lead_2_is_read_again_under_lead_3(store):  # noqa: F811
    rating = "Axis Bank Limited has informed the Exchange about Appointment"
    async with store.pool.acquire() as conn:
        await clean(conn)
        fid = await item(conn, "news", "Appointment", rating, NSE + "axis.pdf", 1)
        await conn.execute("UPDATE feed_items SET lead = $2, lead_src = 'pdf' WHERE id = $1", fid,
                           "REQUIREMENTS) REGULATIONS, 2015 (“SEBI LISTING REGULATIONS”) APPOINTMENT OF SENIOR MANAGEMENT PERSONNEL.")
        await conn.execute("INSERT INTO filing_reads (feed_id, status, tries, read_at, rules) VALUES ($1, 'ok', 1, now(), 'lead-2')", fid)
    res = await F.read_pending(store, limit=10, max_minutes=5, fetcher=FakeFetcher({NSE + "axis.pdf": make_pdf(AXIS.replace("–", "-").replace("“", '"').replace("”", '"').splitlines())}))
    assert res["reread"] == 1 and res["leadChanged"] == 1
    async with store.pool.acquire() as conn:
        lead = await conn.fetchval("SELECT lead FROM feed_items WHERE id = $1", fid)
    assert lead.startswith("APPOINTMENT OF SENIOR MANAGEMENT PERSONNEL. Based on the recommendations") and "REGULATIONS, 2015" not in lead
