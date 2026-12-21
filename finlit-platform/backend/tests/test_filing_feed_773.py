"""Task #773 (FinLit AI plan C0, URGENT before FinEdge ends on 20 Dec 2026): the day's announcements counted from FinEdge, the FinLit Data
platform and FinLit's own store, filing by filing, so the switch of the Announcements dataset is decided on measured numbers; the count on the
scorecard. No network: FinEdge and the platform are faked."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import httpx
import pytest

from finlit import filingfeed as FF
from finlit.ask import scorecard as SC
from finlit.jobs import registry as R
from finlit.jobs.registry import build_jobs

IST = timezone(timedelta(hours=5, minutes=30))


def _item(sym: str, when: str, link: str, desc: str = "has informed the Exchange about Investor Presentation") -> dict:
    return {"stock_symbol": sym, "nse_code": sym, "category": "Investor Presentation", "description": f"{sym} {desc}", "announcement_date": when,
            "pdf_file_link": link}


# ------------------------------------------------------------------------------------------------ 1. pure parts
def test_one_announcement_has_one_key_across_sources():
    a = FF.akey("https://nsearchives.nseindia.in/corporate/X_17122026131221_A.pdf?x=1", "X", "2026-12-17", "t")
    assert a == FF.akey("https://NSEARCHIVES.nseindia.com/corporate/X_17122026131221_A.pdf", "x", "2026-12-17", "other words")
    assert FF.akey("", "abc", date(2026, 12, 17), "Board  meeting outcome") == "ABC|2026-12-17|board meeting outcome"


def test_the_exchange_time_comes_from_the_source_else_the_nse_file_name():
    t = FF.exchange_time({"announcement_date": "2026-12-17 18:22:10"})
    assert t == datetime(2026, 12, 17, 18, 22, 10, tzinfo=IST).astimezone(timezone.utc)
    t2 = FF.exchange_time({"announcement_date": "2026-12-17", "pdf_file_link": "https://nsearchives.nseindia.com/corporate/X_17122026131221_A.pdf"})
    assert t2 == datetime(2026, 12, 17, 13, 12, 21, tzinfo=IST).astimezone(timezone.utc)
    assert FF.exchange_time({"announcement_date": "2026-12-17", "pdf_file_link": "https://www.bseindia.com/a.pdf"}) is None


def test_only_the_asked_days_announcements_are_counted():
    day = date(2026, 12, 17)
    rows = FF.rows_of({"data": [_item("A", "2026-12-17 18:00:00", "https://nsearchives.nseindia.com/corporate/A_1.pdf"),
                                _item("B", "2026-12-16 23:59:00", "https://nsearchives.nseindia.com/corporate/B_1.pdf"),
                                _item("C", "2026-12-17 09:00:00", "")]}, day)
    assert [r["symbol"] for r in rows] == ["A", "C"] and [r["link"] for r in rows] == [True, False]


def _day(d, fe, pl, both, fe_delay=20.0, pl_delay=25.0, fe_status="ok", pl_status="ok"):
    return {"day": d, "finedge": {"status": fe_status, "announcements": fe, "delayMedianMin": fe_delay},
            "platform": {"status": pl_status, "announcements": pl, "delayMedianMin": pl_delay}, "stored": {"status": "ok", "announcements": 0},
            "platformHasOfFinedge": both, "finedgeOnly": fe - both, "platformOnly": pl - both, "finedgeOnlyCompanies": []}


def test_the_verdict_needs_both_sources_and_the_platform_complete_and_not_slower():
    assert FF.verdict([])["state"] == "not_measured"
    assert FF.verdict([_day("2026-12-18", 100, 0, 0, pl_status="no answer")])["state"] == "not_measured"
    ok = FF.verdict([_day("2026-12-18", 1000, 1010, 995), _day("2026-12-17", 2000, 2000, 1995)])
    assert ok["state"] == "complete" and ok["sharePct"] == 99.7 and "Console > Data source" in ok["text"]
    short = FF.verdict([_day("2026-12-18", 1000, 900, 900)])
    assert short["state"] == "short" and "90.0%" in short["text"]
    slow = FF.verdict([_day("2026-12-18", 1000, 1000, 1000, fe_delay=10, pl_delay=95)])
    assert slow["state"] == "short" and "85 min slower" in slow["text"]


def test_the_scorecard_shows_the_daily_count_and_the_verdict():
    assert SC.feed_row({"days": []})["status"] == "not_measured"
    d = _day("2026-12-18", 1234, 1240, 1230)
    d["stored"] = {"status": "ok", "announcements": 1100, "companies": 700, "delayMedianMin": 12.0}
    r = SC.feed_row({"days": [d], "verdict": FF.verdict([d])})
    assert r["key"] == "feed" and r["status"] == "met" and r["value"] == "1,240 announcements on 2026-12-18"
    assert "FinEdge 1,234" in r["lines"][0] and "FinLit stored 1,100 (700 companies, half within 12 min)" in r["lines"][0]
    d2 = _day("2026-12-19", 0, 1300, 0, fe_status="refused: FinEdgeError 401")
    r2 = SC.feed_row({"days": [d2], "verdict": FF.verdict([d2])})
    assert "FinEdge: refused: FinEdgeError 401" in r2["lines"][0] and r2["status"] == "partial"


def test_the_check_runs_in_the_evening_and_night_never_in_market_or_sector_hours():
    ok = R.FEED_CHECK_HOURS.ok
    wed = datetime(2026, 12, 16, tzinfo=IST)
    assert ok(wed.replace(hour=16)) and ok(wed.replace(hour=23, minute=30)) and ok(wed.replace(hour=1, minute=55)) and ok(wed.replace(hour=8, minute=10))
    assert not ok(wed.replace(hour=11)) and not ok(wed.replace(hour=15, minute=59)) and not ok(wed.replace(hour=4)) and not ok(wed.replace(hour=2, minute=30))
    assert not ok(datetime(2026, 12, 20, 0, 30, tzinfo=IST))          # Saturday night: the sector job's
    assert R.FEED_CHECK_HOURS.next_start(wed.replace(hour=10, minute=3)) == wed.replace(hour=16)
    j = next(x for x in build_jobs({}) if x.name == "filing-feed-check")
    assert j.cls == "light" and j.probe == "filing-feed" and j.time_rule is R.FEED_CHECK_HOURS
    from finlit.jobs.probes import build
    assert "filing-feed" in build(None)


def test_nses_own_list_gives_the_days_filings_with_what_the_feed_stores():
    day = date(2026, 12, 18)
    rows = FF.nse_rows([{"symbol": "ZZA", "sm_name": "Zz A Ltd", "desc": "Investor Presentation", "attchmntText": "Zz A has informed  the Exchange about Investor Presentation",
                         "attchmntFile": "https://nsearchives.nseindia.com/corporate/ZZA_18122026170211_IP.pdf", "an_dt": "18-Dec-2026 17:02:11"},
                        {"symbol": "ZZB", "desc": "Updates", "attchmntText": "", "attchmntFile": "-", "an_dt": "17-Dec-2026 23:00:00"},
                        {"symbol": "", "an_dt": "18-Dec-2026 10:00:00"}], day)
    assert len(rows) == 1 and rows[0]["symbol"] == "ZZA" and rows[0]["company"] == "Zz A Ltd"
    assert rows[0]["exchange_at"] == datetime(2026, 12, 18, 17, 2, 11, tzinfo=IST).astimezone(timezone.utc)
    assert rows[0]["feed"] == {"date": "2026-12-18", "category": "Investor Presentation", "link": "https://nsearchives.nseindia.com/corporate/ZZA_18122026170211_IP.pdf",
                               "description": "Zz A has informed the Exchange about Investor Presentation"}


def test_the_verdict_says_plainly_when_it_rests_on_fewer_than_three_days():
    v = FF.verdict([_day("2026-12-19", 1000, 1000, 995), _day("2026-12-18", 1200, 1200, 1200)])
    assert v["state"] == "complete" and v["basisDays"] == 2 and "on 2 day(s) measured (fewer than 3: FinEdge ends on 20 Dec 2026" in v["text"]


# ------------------------------------------------------------------------------------------------ 2. with the real database
from test_ask import pg  # noqa: E402
from test_integration import store  # noqa: E402,F401


@pg
async def test_a_check_counts_each_source_filing_by_filing_and_says_what_the_platform_misses(store):  # noqa: F811
    from finlit.feed import save_announcements
    now = datetime.now(IST)
    t1 = max(now - timedelta(minutes=50), now.replace(hour=0, minute=0, second=1))     # earlier today, so a delay can be measured
    today = t1.date()
    t2, t3 = t1 + timedelta(seconds=20), t1 + timedelta(seconds=40)
    link = "https://nsearchives.nseindia.com/corporate/ZZFF{}_{:%d%m%Y%H%M%S}_X.pdf"
    a, b, c = link.format(1, t1), link.format(2, t2), link.format(3, t3)
    fe = [_item("ZZFF1", f"{t1:%Y-%m-%d %H:%M:%S}", a), _item("ZZFF2", f"{t2:%Y-%m-%d %H:%M:%S}", b), _item("ZZFF3", f"{t3:%Y-%m-%d %H:%M:%S}", c)]
    pl = [_item("ZZFF1", f"{t1:%Y-%m-%d %H:%M:%S}", a.replace(".com/", ".in/")), _item("ZZFF3", f"{t3:%Y-%m-%d %H:%M:%S}", c)]
    asked = []

    async def finedge(settings, day):
        asked.append(day)
        return ("ok", {"data": fe if day == today else []})

    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.path.endswith("/corp-announcements") and req.url.params["from_date"] == req.url.params["to_date"]
        return httpx.Response(200, json={"data": pl if req.url.params["from_date"] == today.isoformat() else []})

    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM filing_feed_seen; DELETE FROM filing_feed_daily")
        await save_announcements(conn, "ZZFF1", "Zz One", [{"date": today.isoformat(), "category": "Investor Presentation",
                                                          "description": "Zz One has informed the Exchange about Investor Presentation", "link": a}])
    client = httpx.AsyncClient(base_url="https://platform.test/api/v1", transport=httpx.MockTransport(handler))
    try:
        rep = await FF.run(store, None, today=today, platform_client=client, finedge=finedge)
        assert asked == [today, today - timedelta(days=1)]
        top = rep["summary"]["days"][0]
        assert top["day"] == today.isoformat()
        assert top["finedge"]["announcements"] == 3 and top["platform"]["announcements"] == 2 and top["stored"]["announcements"] >= 1
        assert top["platformHasOfFinedge"] == 2 and top["finedgeOnly"] == 1 and top["finedgeOnlyCompanies"] == ["ZZFF2"]
        assert top["stored"]["delayMedianMin"] is not None and top["finedge"]["delayMedianMin"] is not None
        assert rep["summary"]["platformVsFinedge"]["state"] == "short" and "66.7%" in rep["summary"]["platformVsFinedge"]["text"]
        assert rep["summary"]["verdict"]["state"] == "not_measured"           # for #899: the store against the platform, full days only
        # a second check keeps the first time each was seen; the platform catching up later counts with its own (later) time
        pl.append(_item("ZZFF2", f"{t2:%Y-%m-%d %H:%M:%S}", b))
        rep2 = await FF.run(store, None, today=today, platform_client=client, finedge=finedge)
        top2 = rep2["summary"]["days"][0]
        assert top2["finedge"]["announcements"] == 3 and top2["platformHasOfFinedge"] == 3 and top2["finedgeOnly"] == 0
        # FinEdge refusing (after 20 Dec) is recorded as refused, never as zero filings
        async def gone(settings, day):
            return ("refused: FinEdgeError 401", None)
        rep3 = await FF.run(store, None, today=today, platform_client=client, finedge=gone)
        assert rep3["days"][today.isoformat()]["finedge"].startswith("refused") and rep3["summary"]["days"][0]["finedge"]["announcements"] == 3
        FF._cache.clear()
        st = await FF.status(store)
        assert st["days"][0]["platform"]["announcements"] == 3 and "Console > Data source" in st["rules"]["switch"]
        assert "description" not in str(st)
        assert await FF.has_work(store) is False
    finally:
        await client.aclose()
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM filing_feed_seen; DELETE FROM filing_feed_daily")
            await conn.execute("DELETE FROM feed_items WHERE symbol LIKE 'ZZFF%'")


class NseList:
    """NSE's announcement list, faked (the server reads it through its exchange relay)."""
    def __init__(self, items, refuse=None):
        self.items, self.refuse, self.asked = items, refuse, []

    async def nse_announcements(self, symbol, since, until):
        self.asked.append((symbol, since))
        if self.refuse:
            from finlit.earnings.transcripts import Blocked
            raise Blocked(self.refuse)
        return [a for a in self.items if a["an_dt"].startswith(since.strftime("%d-%b-%Y"))]

    async def aclose(self):
        pass


@pg
async def test_the_gap_fill_is_off_by_default_and_when_on_adds_only_what_the_store_lacks(store):  # noqa: F811
    from finlit.feed import save_announcements
    now = datetime.now(IST) - timedelta(minutes=30)
    today = now.date()
    stamp = now.strftime("%d%m%Y%H%M%S")
    have = f"https://nsearchives.nseindia.com/corporate/ZZFG1_{stamp}_A.pdf"
    lack = f"https://nsearchives.nseindia.com/corporate/ZZFG2_{stamp}_B.pdf"
    an = now.strftime("%d-%b-%Y %H:%M:%S")
    nse = NseList([{"symbol": "ZZFG1", "sm_name": "Zz Fill One", "desc": "Investor Presentation", "attchmntText": "Zz Fill One presentation", "attchmntFile": have.replace(".com/", ".in/"), "an_dt": an},
                   {"symbol": "ZZFG2", "sm_name": "Zz Fill Two", "desc": "Outcome of Board Meeting", "attchmntText": "Zz Fill Two board meeting outcome", "attchmntFile": lack, "an_dt": an},
                   {"symbol": "ZZNOTLISTED", "desc": "Updates", "attchmntText": "a company FinLit does not list", "attchmntFile": "", "an_dt": an}])
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM feed_items WHERE symbol LIKE 'ZZFG%'")
        await conn.execute("INSERT INTO companies (symbol, name) VALUES ('ZZFG1', 'Zz Fill One'), ('ZZFG2', 'Zz Fill Two') ON CONFLICT (symbol) DO NOTHING")
        await save_announcements(conn, "ZZFG1", "Zz Fill One", [{"date": today.isoformat(), "category": "Investor Presentation", "description": "x", "link": have}])
        assert await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", FF.FILL_FLAG) is False       # migration 272: off
    try:
        off = await FF.fill(store, [today], nse)
        assert off["state"] == "off" and nse.asked == []                                 # off: NSE is not even asked
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE feature_flags SET enabled = true WHERE name = $1", FF.FILL_FLAG)
        rep = await FF.fill(store, [today], nse)
        assert nse.asked == [(None, today)]
        assert rep["days"][today.isoformat()] == {"status": "ok", "listed": 3, "missingFromStore": 1, "added": 1, "notListedHere": 1}
        again = await FF.fill(store, [today], nse)                                         # de-duplicated: nothing added twice
        assert again["days"][today.isoformat()]["added"] == 0
        async with store.pool.acquire() as conn:
            assert await conn.fetchval("SELECT count(*) FROM feed_items WHERE symbol LIKE 'ZZFG%'") == 2
            assert await conn.fetchval("SELECT link FROM feed_items WHERE symbol = 'ZZFG2'") == lack
            assert await conn.fetchval("SELECT count(*) FROM filing_feed_seen WHERE source = 'exchange' AND symbol LIKE 'ZZ%'") == 3
        refused = await FF.fill(store, [today], NseList([], refuse="www.nseindia.com refused the request (403)"))
        assert refused["days"][today.isoformat()]["status"].startswith("refused: www.nseindia.com refused")
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE feature_flags SET enabled = false WHERE name = $1", FF.FILL_FLAG)
            await conn.execute("DELETE FROM feed_items WHERE symbol LIKE 'ZZFG%'")
            await conn.execute("DELETE FROM filing_feed_seen WHERE symbol LIKE 'ZZ%'")
            await conn.execute("DELETE FROM filing_feed_daily")
