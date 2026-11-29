"""Task #469 (29 Nov 2026), against Postgres: a PDF lead taken with the older rules is read again with the new ones (filing_reads.rules,
migration 158), and a file nsearchives.nseindia.com refuses is read at nsearchives.nseindia.in by the filing-text job before it counts as refused."""
import httpx
import pytest

from finlit import filing_text as F
from finlit.earnings import transcripts as T
from tests.test_filing_text_365 import make_pdf
from tests.test_filing_text_365_db import FakeFetcher, clean, item
from tests.test_filing_text_469_leads import DOWNGRADE
from tests.test_integration import make_settings, store  # noqa: F401  (the fixture)

pytestmark = pytest.mark.integration
NSE = "https://nsearchives.nseindia.com/corporate/"
RATING = "Acme Limited has informed the Exchange about Credit Rating"
OLD_LEAD = ("Credit Rating Pursuant to , we would like to inform that ICRA Limited, vide its letter dated November 26, 2026, has downgraded the long-term "
            "rating. Axis Bank Limited, 'Axis House', C-2, Wadia International Centre, Pandurang Budhkar Marg, Worli, Mumbai – 400 025.")


async def old_read(conn, feed_id, lead):
    """A filing read before this change: its PDF lead stored, its read 'ok' with no rules version."""
    await conn.execute("UPDATE feed_items SET lead = $2, lead_src = 'pdf' WHERE id = $1", feed_id, lead)
    await conn.execute("INSERT INTO filing_reads (feed_id, status, tries, reason, read_at, retry_after) VALUES ($1, 'ok', 1, NULL, now(), NULL)", feed_id)


async def test_a_lead_taken_with_the_older_rules_is_read_again_and_replaced(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await clean(conn)
        down = await item(conn, "news", "Credit Rating", RATING, NSE + "down.pdf", 1)
        await old_read(conn, down, OLD_LEAD)
        own = await item(conn, "news", "Credit Rating", RATING, NSE + "own.pdf", 2, lead="The exchange's own description of the rating, kept as it is.")
        await conn.execute("UPDATE feed_items SET lead_src = 'exchange' WHERE id = $1", own)
    fetch = FakeFetcher({NSE + "down.pdf": make_pdf(DOWNGRADE.replace("–", "-").splitlines())})
    res = await F.read_pending(store, limit=10, max_minutes=5, fetcher=fetch)
    assert fetch.asked == [NSE + "down.pdf"]                           # the exchange's own description is never replaced by a PDF lead
    assert res["read"] == 1 and res["reread"] == 1 and res["leadChanged"] == 1
    async with store.pool.acquire() as conn:
        lead, src = await conn.fetchrow("SELECT lead, lead_src FROM feed_items WHERE id = $1", down)
        rules = await conn.fetchval("SELECT rules FROM filing_reads WHERE feed_id = $1", down)
    assert src == "pdf" and lead.startswith("ICRA Limited, vide its letter dated November 26, 2026, has downgraded") and "Pursuant" not in lead
    assert rules == F.LEAD_RULES
    fetch2 = FakeFetcher({NSE + "down.pdf": make_pdf(DOWNGRADE.replace("–", "-").splitlines())})
    again = await F.read_pending(store, limit=10, max_minutes=5, fetcher=fetch2)
    assert fetch2.asked == [] and again["tried"] == 0                  # read once with these rules: not asked again


async def test_a_lead_that_was_only_the_letters_furniture_is_removed_so_the_filing_is_not_scored_rather_than_zero(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await clean(conn)
        cover = await item(conn, "news", "Credit Rating", RATING, NSE + "cover.pdf", 1)
        await old_read(conn, cover, "Pursuant to , please find enclosed herewith the intimation of credit rating received by the Company today.")
    letter = ["Dear Sir/Madam,", "Sub: Intimation of Credit Rating",
              "Pursuant to Regulation 30 of the SEBI (Listing Obligations and Disclosure Requirements) Regulations, 2015, please find enclosed herewith",
              "the intimation of credit rating received by the Company today.", "Kindly take the same on record.", "Yours faithfully,"]
    res = await F.read_pending(store, limit=10, max_minutes=5, fetcher=FakeFetcher({NSE + "cover.pdf": make_pdf(letter)}))
    assert res["noText"] == 1 and res["reread"] == 1
    async with store.pool.acquire() as conn:
        assert await conn.fetchrow("SELECT lead, lead_src FROM feed_items WHERE id = $1", cover) == (None, None)
        assert await conn.fetchval("SELECT status FROM filing_reads WHERE feed_id = $1", cover) == "no_text"


async def test_a_failed_re_read_keeps_the_old_lead_and_is_asked_again_later(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await clean(conn)
        gone = await item(conn, "news", "Credit Rating", RATING, NSE + "gone.pdf", 1)
        await old_read(conn, gone, OLD_LEAD)
    res = await F.read_pending(store, limit=10, max_minutes=5, fetcher=FakeFetcher({}))
    assert res["failed"] == 1 and res["reread"] == 0
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT lead FROM feed_items WHERE id = $1", gone) == OLD_LEAD
        r = await conn.fetchrow("SELECT status, rules, retry_after FROM filing_reads WHERE feed_id = $1", gone)
    assert r["status"] == "failed" and r["rules"] is None and r["retry_after"] is not None   # its turn comes again after 3 days, as any failed read


async def test_the_job_reads_a_file_the_com_archive_refuses_at_the_in_archive(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await clean(conn)
        a = await item(conn, "news", "Credit Rating", RATING, NSE + "a.pdf", 1)
        b = await item(conn, "news", "Credit Rating", RATING, NSE.replace(".com/", ".in/") + "b.pdf", 2)
    pdf = make_pdf(DOWNGRADE.replace("–", "-").splitlines())
    asked = []

    def handler(req: httpx.Request):
        asked.append((req.url.host, req.url.path))
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(403, content=b"Access Denied") if req.url.host == "nsearchives.nseindia.com" else httpx.Response(200, content=pdf)

    async def nosleep(_):
        return None

    f = T.Fetcher(budget=50, transport=httpx.MockTransport(handler), sleep=nosleep, pause=0, relay=("https://relay.invalid", ""))
    f.relay = None
    try:
        res = await F.read_pending(store, limit=10, max_minutes=5, fetcher=f)
    finally:
        await f.aclose()
    assert res["read"] == 2 and res["refused"] == 0 and res["fromOtherHost"] == 2 and res["status"] == "ok"
    assert ("nsearchives.nseindia.com", "/corporate/a.pdf") in asked and ("nsearchives.nseindia.in", "/corporate/a.pdf") in asked
    # Polite: once .com refused a file that .in gave, .com is left alone for the run and the next NSE file goes straight to .in (one request,
    # not two); a refusal at .in clears both marks again (filing_text), so .com is asked for the file after that.
    assert ("nsearchives.nseindia.com", "/corporate/b.pdf") not in asked and ("nsearchives.nseindia.in", "/corporate/b.pdf") in asked
    assert sum(1 for h, p in asked if p == "/robots.txt") == 2                                          # each address's robots.txt once
    assert len(asked) == 5
    async with store.pool.acquire() as conn:
        for fid in (a, b):
            assert (await conn.fetchval("SELECT lead_src FROM feed_items WHERE id = $1", fid)) == "pdf"
