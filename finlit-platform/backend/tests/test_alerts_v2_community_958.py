"""Task #958, step 7: the texts for the WhatsApp Community. Test case 54 of the pack, a figure that is missing, and a text that is right when it is posted."""
import json
from datetime import date, datetime, timedelta

import pytest

from finlit import indices
from finlit.alerts2 import admin, community, jobs
from finlit.learn.checks import check_words
from test_alerts_v2_runs_958 import World, at
from test_integration import store  # noqa: F401  (fixture)

pytestmark = pytest.mark.integration
D = date(2026, 12, 23)


@pytest.fixture
async def c(store):  # noqa: F811
    await store.redis.flushdb()
    x = World(store)
    await x.sql("UPDATE feature_flags SET enabled = true WHERE name = 'alerts_v2'")
    await x.sql("DELETE FROM ipos")
    return x


async def ipo(c, name, o, e, lists=None, kind="mainboard", lo=210, hi=221, **details):
    await c.sql("INSERT INTO ipos (name, kind, open_date, close_date, listing_date, price_low, price_high, lot_size, details) VALUES ($1, $2, $3, $4, $5, $6, $7, 67, $8::jsonb)", name, kind, o, e, lists, lo, hi, json.dumps(details))


async def levels(c, when, items, dh=None):
    await c.store.redis.set("idx:feed", indices.pack_saved({"items": [{"code": k, "name": k, "close": v, "changePct": m, "date": d or D.isoformat()} for k, v, m, d in items], "key": []}, when.timestamp()))


IDX = [("NIF50", 26142.35, 0.4, None), ("SNSXSENSEX", 85410.1, -0.02, None), ("NIFIT", 1, 1.24, None), ("NIFBAN", 1, -0.5, None), ("NIFMET", 1, 0.01, None), ("NIFAUT", 1, 3.0, "2026-12-22")]


async def prepare(c, now):
    async with c.pool.acquire() as conn:
        return await community.prepare(conn, c.store.redis, now)


async def posts(c, show="waiting", now=at(12)):
    async with c.pool.acquire() as conn:
        return (await community.listing(conn, show, now))["posts"]


async def test_ipo_texts_are_there_by_nine(c):
    await ipo(c, "Narmada Foods Limited", D, D + timedelta(days=2), D + timedelta(days=7))
    await ipo(c, "Tapti Cables Ltd.", D - timedelta(days=2), D, kind="sme", lo=80, hi=80)
    await ipo(c, "Kaveri Agro Limited", D - timedelta(days=4), D - timedelta(days=1), D + timedelta(days=3), allotmentDate=D.isoformat(), registrar="Bigshare Services Pvt. Ltd.")
    await ipo(c, "Godavari Power Limited", D - timedelta(days=9), D - timedelta(days=6), D, exchange=["NSE", "BSE"], issuePrice=145)
    assert (await jobs.hourly(c.store, at(8, 5)))["community"] == 3
    got = {p["title"]: p for p in await posts(c, now=at(9))}
    a = got["IPO opens, last day to apply"]
    assert a["body"] == ("*IPO opens today*\nNarmada Foods, price band ₹210 to ₹221, lot of 67 shares, open until 25 Dec\n\n*Last day to apply*\nTapti Cables (SME), price ₹80\n\n"
                         "Dates and documents: https://finlitventures.com/ipo\n\nInformation only, not investment advice.")
    assert datetime.fromisoformat(a["ready_at"]) == at(9) and a["state"] == "waiting"
    assert "Kaveri Agro. Status at the registrar, Bigshare Services" in got["IPO allotment"]["body"] and "registrar's site shows" in got["IPO allotment"]["note"]
    assert "Godavari Power, on NSE and BSE, issue price ₹145" in got["IPO listing day"]["body"]
    assert {p["state"] for p in await posts(c, now=at(9, 31))} == {"late", "waiting"}                       # the allotment one waits for the registrar
    for p in got.values():
        assert "Limited" not in p["body"] and "Ltd" not in p["body"] and not check_words("x", p["body"].replace("not investment advice", "")), p["body"]


async def test_the_close_waits_for_the_figures(c):
    await levels(c, at(15, 10), IDX)
    assert await prepare(c, at(17)) == 0                                      # the copy was made before the close: its level is not a close
    await levels(c, at(16), IDX)
    assert await prepare(c, at(18, 19)) == 0                                  # no FII and DII figures yet
    assert await prepare(c, at(18, 20)) == 1
    p, = await posts(c, now=at(18, 30))
    assert p["body"].startswith("*Market close, 23 Dec*\nNIFTY 50: 26,142.35, up 0.4%\nSENSEX: 85,410.10, unchanged\nFII and DII figures are not out yet.\nSectors up: IT 1.2%\nSectors down: Bank 0.5%") and p["note"]
    await c.sql("INSERT INTO flows_daily (d, fii_net, fii_source, dii_net, dii_source) VALUES ($1, -1210.4, 'nse', 2040, 'nse')", D)
    assert await prepare(c, at(18, 40)) == 0                                  # the same text, now with the figures
    p, = await posts(c, now=at(18, 40))
    assert "FIIs sold a net ₹1,210 Cr. DIIs bought a net ₹2,040 Cr (shares, the exchange's first figures)." in p["body"] and p["note"] is None
    async with c.pool.acquire() as conn:
        await community.mark(conn, p["id"], True, "team@example.com", at(18, 45))
    await c.sql("UPDATE flows_daily SET fii_net = 5")
    await prepare(c, at(18, 50))
    q, = await posts(c, "posted")
    assert q["body"] == p["body"] and (q["posted_by"], q["state"]) == ("team@example.com", "posted")         # what was posted does not change


async def test_no_close_on_a_holiday_and_early_when_figures_are_in(c):
    await levels(c, at(16), [(k, v, m, "2026-12-22") for k, v, m, _ in IDX])
    assert await prepare(c, at(19)) == 0
    await levels(c, at(16), IDX)
    await c.sql("INSERT INTO flows_daily (d, fii_net, fii_source, dii_net, dii_source) VALUES ($1, 1, 'nse', 2, 'nse')", D)
    assert await prepare(c, at(15, 50)) == 0 and await prepare(c, at(17, 10)) == 1
    assert datetime.fromisoformat((await posts(c, now=at(17, 10)))[0]["ready_at"]) == at(17, 10)


async def test_an_insight_and_what_is_missed(c):
    await c.sql("INSERT INTO news_journal_posts (slug, title, summary, status, published_at) VALUES ('oil', 'Oil  below $70', 'What it means for paint makers.', 'published', $1), ('d', 'Draft', '', 'draft', NULL)", at(10))
    assert await prepare(c, at(10, 5)) == 1 and await prepare(c, at(10, 15)) == 0
    p, = await posts(c)
    assert p["body"].startswith("*Oil below $70*\nWhat it means for paint makers.\n\nRead: https://finlitventures.com/news/journal/oil\n") and p["state"] == "late"
    later = at(11) + timedelta(days=2)
    assert not await posts(c, now=later) and [x["state"] for x in await posts(c, "missed", later)] == ["missed"]
    async with c.pool.acquire() as conn:
        with pytest.raises(LookupError):
            await community.mark(conn, 999999, True, "x", later)
        assert (await community.mark(conn, p["id"], True, "a", later))["posted_at"] and (await community.mark(conn, p["id"], False, "a", later))["posted_at"] is None


def test_only_administrators():
    from finlit.auth.routes import admin_ctx
    assert all(any(d.call is admin_ctx for d in r.dependant.dependencies) for r in admin.router.routes) and len(admin.router.routes) == 8
