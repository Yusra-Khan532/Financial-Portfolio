"""For #899 (the coordinator's decision of 21 Dec 2026): Announcements is on FinLit Data since 21 Dec 00:43 IST, but at 10:46 IST the public feed
had no filing of 21 Dec and held 87 of the platform's 218 of 19 Dec, while the check's verdict said "complete" (it measured the platform against
FinEdge). Now "complete" means what members see equals what the platform answered (the store against the platform), and a light intake writes
the platform's list of the day into the feed every 30 minutes in market hours (metadata and exchange link only), with the days before on the
day's first run and 19 and 20 Dec once. No network: the platform is faked."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import httpx

from finlit import filingfeed as FF
from finlit.jobs.registry import Sla, build_jobs
from finlit.jobs.schedule import market_hours

from test_ask import pg
from test_integration import store  # noqa: F401

IST = timezone(timedelta(hours=5, minutes=30))


def _d(day, listed, held, status="ok"):
    return {"day": day, "platform": {"status": status, "announcements": listed + 5}, "platformListed": listed, "storedHasOfPlatform": held}


def test_complete_means_the_store_holds_what_the_platform_answered_on_full_days():
    assert FF.store_verdict([])["state"] == "not_measured"
    live = [_d("2026-12-20", 25, 4), _d("2026-12-19", 218, 87)]                      # the live numbers of 21 Dec 10:46 IST (19 Dec: 87 of 218)
    v = FF.store_verdict(live, date(2026, 12, 21))
    assert v["state"] == "short" and v["missing"] == 152 and "37.4%" in v["text"] and v["days"] == ["2026-12-20", "2026-12-19"]
    ok = FF.store_verdict([_d("2026-12-21", 10, 0), _d("2026-12-20", 1000, 995), _d("2026-12-19", 1000, 1000)], date(2026, 12, 21))
    assert ok["state"] == "complete" and ok["days"] == ["2026-12-20", "2026-12-19"]                # today (still running) is not counted
    assert FF.store_verdict([_d("2026-12-20", 30, 0, status="no answer")], date(2026, 12, 21))["state"] == "not_measured"


def test_the_intake_is_light_every_30_minutes_in_market_hours_on_weekdays_below_quotes():
    jobs = {j.name: j for j in build_jobs()}
    j = jobs["filing-intake"]
    assert j.cls == "light" and j.weight_mb == 130 and j.interval_min == 30 and j.interval_market and j.sla == Sla("none")
    assert j.priority > jobs["quotes"].priority and j.module == jobs["filing-feed-check"].module
    assert j.day_rule(date(2026, 12, 21)) and not j.day_rule(date(2026, 12, 20))      # Monday yes, Sunday no
    assert market_hours(datetime(2026, 12, 21, 10, 46, tzinfo=IST))


async def test_in_market_hours_the_intake_waits_for_stale_quotes_and_never_holds_the_run_alone_turn():
    """At the live idle memory (168 MB) the intake (130 MB) fits on its own, quotes (190 MB) only alone. With quotes stale in market hours the
    intake, even when it has waited long enough to count as starved, does not start before quotes and never takes the run-alone turn; once
    quotes has run, it does."""
    from test_jobs_supervisor import make, settle
    from test_jobs_quotes_first_market import NOON, _states, quotes
    jobs = {j.name: j for j in build_jobs()}
    sup, clock = make([quotes(), jobs["filing-intake"]], free=168)
    await _states(sup, quotes_ok_min_ago=8 * 60)                           # the open: quotes last ran yesterday; the intake never ran (starved)
    plan = await sup.plan()
    assert "filing-intake" in plan.starved and plan.alone == "quotes"
    assert "quotes needs the memory to itself" in plan.blocked["filing-intake"]
    started = []
    for _ in range(40):
        await settle(sup, clock, 60)
        for h in sup.runner.handles:
            if h.job.name not in started:
                started.append(h.job.name)
            if h.rc is None and h.job.name == "quotes":
                h.finish(0)                                               # quotes ends well within the minute
            elif h.rc is None:
                h.finish(0)
        assert sup._alone_claim != "filing-intake"
        if "filing-intake" in started:
            break
    assert started[:2] == ["quotes", "filing-intake"], started


def _item(sym, when, link, desc="has informed the Exchange about Investor Presentation"):
    return {"stock_symbol": sym, "nse_code": sym, "company_name": f"{sym} Ltd", "category": "Investor Presentation", "description": f"{sym} {desc}",
            "announcement_date": when, "pdf_file_link": link}


@pg
async def test_the_intake_writes_what_the_store_lacks_once_with_its_link_and_catches_up_the_days_before(store):  # noqa: F811
    from finlit.feed import save_announcements
    today = date(2026, 12, 28)          # a Monday after the backfill days
    link = "https://nsearchives.nseindia.com/corporate/ZZIN{}_{}1030{:02d}_X.pdf"
    lists = {}
    for i in range(5):
        day = today - timedelta(days=i)
        st = day.strftime("%d%m%Y")
        lists[day] = [_item("ZZIN1", f"{day} 10:30:01", link.format(1, st, 1)),               # listed, stored already (under the .in name)
                      _item("ZZIN2", f"{day} 10:30:02", link.format(2, st, 2)),               # listed, the store lacks it
                      _item("ZZIN3", f"{day} 10:30:03", "-"),                                  # listed, no exchange link: stored without one
                      _item("ZZNOTLISTED", f"{day} 10:30:04", link.format(9, st, 4))]         # not a company FinLit lists
    for d in FF.BACKFILL_DAYS:
        st = d.strftime("%d%m%Y")
        lists[d] = [_item("ZZIN2", f"{d} 18:00:05", link.format(2, st, 5))]
    asked = []

    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.path.endswith("/corp-announcements") and req.url.params["from_date"] == req.url.params["to_date"]
        d = date.fromisoformat(req.url.params["from_date"])
        asked.append(d)
        if d == today - timedelta(days=3):
            return httpx.Response(503, json={"error": "busy"})                                  # one day not answered: asked again next run
        return httpx.Response(200, json={"data": lists.get(d, [])})

    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM filing_feed_seen; DELETE FROM filing_feed_daily; DELETE FROM feed_items WHERE symbol LIKE 'ZZIN%'")
        await conn.execute("DELETE FROM flows_meta WHERE key = $1", FF.INTAKE_META)
        await conn.execute("INSERT INTO companies (symbol, name) VALUES ('ZZIN1', 'Zz Intake One'), ('ZZIN2', 'Zz Intake Two'), ('ZZIN3', 'Zz Intake Three') "
                           "ON CONFLICT (symbol) DO NOTHING")
        await save_announcements(conn, "ZZIN1", "Zz Intake One", [{"date": today.isoformat(), "category": "Investor Presentation", "description": "x",
                                                                 "link": link.format(1, today.strftime("%d%m%Y"), 1).replace(".com/", ".in/")}])
    client = httpx.AsyncClient(base_url="https://platform.test/api/v1", transport=httpx.MockTransport(handler))
    try:
        rep = await FF.intake(store, None, today=today, platform_client=client)
        days = [today - timedelta(days=i) for i in range(4)]
        assert asked == days + list(FF.BACKFILL_DAYS)
        assert rep["days"][today.isoformat()] == {"status": "ok", "platform": 4, "added": 2, "notListedHere": 1, "noLink": 1}
        assert rep["days"][(today - timedelta(days=1)).isoformat()]["added"] == 3                 # ZZIN1, ZZIN2 and ZZIN3: none stored that day
        assert rep["days"][(today - timedelta(days=3)).isoformat()]["status"] == "no answer: HTTP 503"
        assert rep["backfilled"] == [d.isoformat() for d in FF.BACKFILL_DAYS] and rep["caughtUp"] is None
        async with store.pool.acquire() as conn:
            row = await conn.fetchrow("SELECT link, company, source, title FROM feed_items WHERE symbol = 'ZZIN2' AND item_date = $1", today)
            assert row["link"] == link.format(2, today.strftime("%d%m%Y"), 2) and row["company"] == "Zz Intake Two" and row["source"] == "Exchange filing"
            assert await conn.fetchval("SELECT count(*) FROM feed_items WHERE symbol = 'ZZIN1' AND item_date = $1", today) == 1   # not twice
            assert await conn.fetchval("SELECT count(*) FROM feed_items WHERE symbol = 'ZZNOTLISTED'") == 0
            assert await conn.fetchval("SELECT count(*) FROM feed_items WHERE symbol = 'ZZIN3' AND item_date = $1 AND link IS NULL", today) == 1
            assert await conn.fetchval("SELECT count(*) FROM feed_items WHERE symbol = 'ZZIN2' AND item_date = ANY($1::date[])", list(FF.BACKFILL_DAYS)) == len(FF.BACKFILL_DAYS)
        # the next run: today, and the day that did not answer (the catch-up is not done until every day before answered); no backfill again
        asked.clear()
        rep2 = await FF.intake(store, None, today=today, platform_client=client)
        assert asked == days and rep2["added"] == 0                                              # de-duplicated: nothing written twice
        lists[today].append(_item("ZZIN2", f"{today} 11:00:06", link.format(2, today.strftime("%d%m%Y"), 6)))   # a new filing at 11:00
        handler_ok = httpx.MockTransport(lambda req: (asked.append(date.fromisoformat(req.url.params["from_date"])),
                                                      httpx.Response(200, json={"data": lists.get(date.fromisoformat(req.url.params["from_date"]), [])}))[1])
        client2 = httpx.AsyncClient(base_url="https://platform.test/api/v1", transport=handler_ok)
        try:
            asked.clear()
            rep3 = await FF.intake(store, None, today=today, platform_client=client2)
            assert asked == days and rep3["caughtUp"] == today.isoformat() and rep3["days"][today.isoformat()]["added"] == 1
            asked.clear()
            await FF.intake(store, None, today=today, platform_client=client2)
            assert asked == [today]                                                               # caught up: only today from now on
        finally:
            await client2.aclose()
        async with store.pool.acquire() as conn:
            s = await FF.summary(conn, today)
        top = {d["day"]: d for d in s["days"]}
        y = top[(today - timedelta(days=1)).isoformat()]
        assert y["platformListed"] == 3 and y["storedHasOfPlatform"] == 3 and y["storeLacks"] == 0 and y["storeLacksCompanies"] == []
        assert s["verdict"]["state"] == "complete" and "platformVsFinedge" in s
        FF._cache.clear()
        st = await FF.status(store)
        assert "members see" in st["rules"]["complete"] and "every 30 minutes in market hours" in st["rules"]["intake"]
    finally:
        await client.aclose()
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM filing_feed_seen; DELETE FROM filing_feed_daily; DELETE FROM feed_items WHERE symbol LIKE 'ZZIN%'")
            await conn.execute("DELETE FROM flows_meta WHERE key = $1", FF.INTAKE_META)


def test_the_backfill_covers_every_day_the_store_missed():
    """24 Dec 2026: the store held 124 of 454, 141 of 536 and 49 of 627 of 21, 22 and 23 Dec; a first run after the holiday weekend would ask only
    the three days before it, so those days are named."""
    assert FF.BACKFILL_DAYS == tuple(date(2026, 12, d) for d in range(19, 25))


@pg
async def test_the_evening_check_stores_what_the_feed_lacks_and_keeps_its_counts_when_storing_fails(store, monkeypatch):  # noqa: F811
    """24 Dec 2026: the evening check asked the platform for the whole day's list and only counted it (23 Dec: 627 there, 49 stored). It now
    stores what the feed lacks from that same answer, once."""
    today = date(2026, 12, 23)
    link = "https://nsearchives.nseindia.com/corporate/ZZEV{}_231220261930{:02d}_X.pdf"
    items = [_item("ZZEV1", f"{today} 19:30:01", link.format(1, 1)), _item("ZZEV1", f"{today} 19:30:02", link.format(1, 2)),
             _item("ZZEVNOT", f"{today} 19:30:03", link.format(9, 3))]
    asked = []

    def handler(req: httpx.Request) -> httpx.Response:
        asked.append(req.url.params["from_date"])
        return httpx.Response(200, json={"data": items if req.url.params["from_date"] == today.isoformat() else []})

    async def finedge(settings, day):
        return "ok", {"data": items if day == today else []}

    clean = "DELETE FROM filing_feed_seen; DELETE FROM filing_feed_daily; DELETE FROM feed_items WHERE symbol LIKE 'ZZEV%'"
    count = "SELECT count(*) FROM feed_items WHERE symbol LIKE 'ZZEV%'"
    async with store.pool.acquire() as conn:
        await conn.execute(clean)
        await conn.execute("INSERT INTO companies (symbol, name) VALUES ('ZZEV1', 'Zz Evening One') ON CONFLICT (symbol) DO NOTHING")
    client = httpx.AsyncClient(base_url="https://platform.test/api/v1", transport=httpx.MockTransport(handler))
    try:
        real = FF._intake_day

        async def broken(*a, **k):
            raise RuntimeError("no")
        monkeypatch.setattr(FF, "_intake_day", broken)
        rep = await FF.run(store, None, today=today, platform_client=client, finedge=finedge)
        seen = rep["days"][today.isoformat()]["seen"]
        assert seen["addError"] == "RuntimeError" and seen["platform"] == 3 and seen["stored"] == 0            # the measurement is kept
        monkeypatch.setattr(FF, "_intake_day", real)
        asked.clear()
        rep = await FF.run(store, None, today=today, platform_client=client, finedge=finedge)
        assert asked == [today.isoformat(), (today - timedelta(days=1)).isoformat()]                            # no request more than before
        seen = rep["days"][today.isoformat()]["seen"]
        assert seen["added"] == 2 and seen["stored"] == 2                                                       # both filings of the listed company
        top = rep["summary"]["days"][0]
        assert top["platformListed"] == 2 and top["storedHasOfPlatform"] == 2 and top["storeLacks"] == 0
        rep = await FF.run(store, None, today=today, platform_client=client, finedge=finedge)
        assert rep["days"][today.isoformat()]["seen"]["added"] == 0                                             # never twice
        async with store.pool.acquire() as conn:
            assert await conn.fetchval(count) == 2
    finally:
        await client.aclose()
        async with store.pool.acquire() as conn:
            await conn.execute(clean)


def test_a_dash_is_no_link_and_the_date_is_the_exchanges_own():
    from finlit.normalize.events import announcement, announcements
    row = _item("ZZA", "2026-12-23 23:59:30", "-")
    assert announcement(row)["link"] is None and announcement(row)["date"] == "2026-12-23"
    assert announcement({**row, "announcement_date": ""}) is None
    two = announcements([row, {**row, "description": "Other words"}, dict(row)])
    assert len(two) == 2                                                              # no link: told apart by their words, the repeat dropped
    r = FF.rows_of({"data": [{**row, "bse_code": "543210"}]}, date(2026, 12, 23))[0]
    assert r["feed"] == announcement(row) and r["codes"] == ["ZZA", "543210"] and r["link"] is False


@pg
async def test_the_market_wide_save_and_the_company_loader_never_store_one_filing_twice(store):  # noqa: F811
    """Part 07 (24 Dec 2026): no limit of 25 a company, "-" is no link, the company found by its symbol or codes, and the per-company refresh
    after it adds nothing (the same dedupe_key), the other way round too."""
    from finlit.feed import save_announcements
    from finlit.normalize.events import announcements
    day, now = date(2026, 12, 22), datetime(2026, 12, 22, 15, 0, tzinfo=timezone.utc)
    link = "https://nsearchives.nseindia.com/corporate/ZZDK_221220261930{:02d}_X.pdf"
    long = "Zz Dedupe Ltd has informed the Exchange regarding   " + "a long disclosure under Regulation 30 " * 40
    items = [_item("ZZDKNSE", f"{day} 19:30:{i:02d}", link.format(i), f"filing number {i}") for i in range(30)]
    items += [_item("ZZDKNSE", f"{day} 20:00:00", "-", "one with no link"), {**_item("ZZDKNSE", f"{day} 20:00:01", "-"), "description": long},
              {**_item("ZZDKNSE", f"{day} 20:00:02", "-"), "description": "Short"},
              {**_item("", f"{day} 20:00:03", "https://www.bseindia.com/xml-data/corpfiling/AttachLive/zzdk.pdf"), "bse_code": "999543"}]
    clean = "DELETE FROM filing_feed_seen; DELETE FROM filing_feed_daily; DELETE FROM feed_items WHERE symbol LIKE 'ZZDK%'; DELETE FROM companies WHERE symbol LIKE 'ZZDK%'"
    count = "SELECT count(*) FROM feed_items WHERE symbol = $1"
    async with store.pool.acquire() as conn:
        await conn.execute(clean)
        await conn.execute("INSERT INTO companies (symbol, name, nse_code, bse_code) VALUES ('ZZDK', 'Zz Dedupe', 'ZZDKNSE', NULL), ('ZZDKB', 'Zz Bse', NULL, '999543')")
        try:
            rep = await FF._intake_day(conn, day, FF.rows_of({"data": items}, day), now)
            assert rep == {"status": "ok", "platform": 34, "added": 34, "notListedHere": 0, "noLink": 3}
            assert await conn.fetchval(count, "ZZDK") == 33 and await conn.fetchval(count, "ZZDKB") == 1
            await save_announcements(conn, "ZZDK", "Zz Dedupe", announcements(items[:33], limit=100))          # the per-company refresh after it
            assert await conn.fetchval(count, "ZZDK") == 33
            assert (await FF._intake_day(conn, day, FF.rows_of({"data": items}, day), now))["added"] == 0      # and the intake again
            s = (await FF.summary(conn, day))["days"][0]
            assert s["platformListed"] == 34 and s["storeLacks"] == 0 and s["stored"]["announcements"] == 34   # the ones with no link counted too
            await conn.execute("DELETE FROM feed_items WHERE symbol = 'ZZDK'")
            await save_announcements(conn, "ZZDK", "Zz Dedupe", announcements(items[:33], limit=100))          # the company loader first
            n = await conn.fetchval(count, "ZZDK")
            assert (await FF._intake_day(conn, day, FF.rows_of({"data": items}, day), now))["added"] == 33 - n
            assert await conn.fetchval(count, "ZZDK") == 33
        finally:
            await conn.execute(clean)
