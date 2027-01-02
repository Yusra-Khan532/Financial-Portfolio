"""Task #931, after the live check of 27 Dec 2026: the calendar kept an early times-subscribed figure over the final one (Carlsberg India, Atomberg), an issue
trading on BSE still said "closed" (Sobo Films Holdings), and a source's 0 read as "0 times subscribed" (NDR InvIT Trust). Figures as they stood that day."""
import json
from datetime import date

import pytest

from finlit import ipoapi, ipobhav, ipogmp

TODAY = date(2026, 12, 27)


def cal(name, overall, close="2026-12-21", note=True, **split):
    return {"id": 1, "name": name, "status": "closed", "openDate": "2026-12-17", "closeDate": close, "note": f"Live · Subscribed {overall}x" if note else "Live",
            "details": {"subscription": {"overall": overall, **split}} if overall is not None else {}}


def rec(sub, *cats):
    return {"ig_id": 7, "subscription": sub, "detail": None, "listed": False, "nse_book": json.dumps({"categories": [{"key": k, "times": t} for k, t in cats]}) if cats else None}


def test_the_final_figure_wins_once_bidding_has_closed():
    out = ipoapi.complete(cal("Carlsberg India Limited", 1.68), rec(64.75, ("qib", 178.0), ("nii", 46.58), ("retail", 7.84)), TODAY)
    assert out["details"]["subscription"] == {"overall": 64.75, "qib": 178.0, "nii": 46.58, "retail": 7.84} and out["note"] is None
    out = ipoapi.complete(cal("Atomberg Technologies Limited", 11.19, close="2026-12-15", qib=2.0), rec(132.64), TODAY)
    assert out["details"]["subscription"] == {"overall": 132.64}                     # the early split does not stand beside the final total
    same = ipoapi.complete(cal("Example Limited", 64.7, qib=178.0), rec(64.75), TODAY)
    assert same["details"]["subscription"] == {"overall": 64.75, "qib": 178.0} and same["note"] == "Live · Subscribed 64.7x"


def test_while_bidding_is_open_the_newer_reading_stays_and_a_zero_is_a_zero():
    at = date(2026, 12, 21)                                                         # the last day of bidding
    get = lambda c, r: ipoapi.complete(c, r, at)["details"].get("subscription")  # noqa: E731
    assert get(cal("X", 5.0), rec(3.0)) == {"overall": 5.0} and get(cal("X", 1.68), rec(3.0)) == {"overall": 3.0}
    assert get(cal("X", 0), rec(None)) == {"overall": 0} and get(cal("X", None), rec(0.0)) == {"overall": 0.0}


def test_no_figure_is_not_nought_times_after_the_close():
    assert "subscription" not in ipoapi.complete(cal("NDR InvIT Trust", 0), rec(None), TODAY)["details"]
    assert "subscription" not in ipoapi.complete(cal("NDR InvIT Trust", None), rec(0.0), TODAY)["details"]
    assert ipoapi.complete(cal("X", 1.2), rec(0.0), TODAY)["details"]["subscription"] == {"overall": 1.2}      # nothing real in the record: the feed's stays
    r = {"subscription": 0.0, "detail": {"timetable": {"close": "2026-12-22"}}}
    assert ipogmp.no_zero_after_close(r, TODAY)["subscription"] is None and ipogmp.no_zero_after_close(r, date(2026, 12, 22))["subscription"] == 0.0
    assert ipogmp.no_zero_after_close({**r, "subscription": 0.4}, TODAY)["subscription"] == 0.4


def test_a_listing_from_the_exchange_is_not_undone_by_the_next_read():
    old = {"listed": True, "listing_date": date(2026, 12, 16), "listing_price": 79.0}
    new = {**{k: None for k in ipogmp.KEPT}, "listed": False, "listing_date": date(2026, 12, 17), "issue_price": 100.0, "history": [], "detail": None}
    r = ipogmp.keep(new, old)
    assert (r["listed"], r["listing_date"], r["listing_price"], r["listing_pct"]) == (True, date(2026, 12, 16), 79.0, -21.0)


def test_no_issue_price_gives_no_listing_and_no_crash():
    day = {"545064": (79.0, 79.0, 75.0, 75.05)}
    row = {"nse": None, "bse": "545064", "isin": None}
    assert ipobhav.first_day({**row, "issue_price": 100}, None, day) == (79.0, -21.0, 79.0, 75.0, 75.05, "BSE")
    for price in (None, 0):
        assert ipobhav.first_day({**row, "issue_price": price}, None, day) is None
    assert ipobhav.first_day({**row, "issue_price": 100}, None, {"545064": (None, 79.0, 75.0, 75.05)}) is None


# ------------------------------------------------------------------------------------------------ the job, against Postgres
from test_auth import app  # noqa: F401,E402
from test_integration import ingested, make_settings, store  # noqa: F401,E402

HEAD = "TradDt,FinInstrmId,ISIN,TckrSymb,FinInstrmNm,OpnPric,HghPric,LwPric,ClsPric\n"


@pytest.mark.integration
async def test_an_issue_in_the_exchange_file_is_listed_by_its_code_only(app):  # noqa: F811
    import httpx
    from httpx import ASGITransport, AsyncClient
    asked = []

    def handler(req: httpx.Request) -> httpx.Response:
        asked.append(str(req.url))
        day = next((x for x in ("20261216", "20261215", "20261211", "20261210") if f"BSE_CM_0_0_0_{x}" in str(req.url)), None)      # 14 Dec: a holiday, no file
        if day and day != "20261216":
            old = "2026-12-10,545995,INE000000005,OLDCO,Trades Already Limited,300,300,300,300\n" if day == "20261210" else ""     # quiet: traded on one earlier day only
            return httpx.Response(200, text=HEAD + f"{day[:4]}-{day[4:6]}-{day[6:]},500001,INE000000009,ANY,Any Limited,1,1,1,1\n" + old, headers={"content-type": "text/csv"})
        if day:
            return httpx.Response(200, text=HEAD + "2026-12-16,545995,INE000000005,OLDCO,Trades Already Limited,310,310,310,310\n"
                                  "2026-12-16,545064,INE1NXX01015,SOBO,SOBO Films Holding Limited,79.00,79.00,75.05,75.05\n"
                                  "2026-12-16,545999,INE000000001,OTHER,Same Name Limited,50,50,50,50\n"
                                  "2026-12-16,545998,INE000000002,NOOPEN,No Open Limited,0,50,50,50\n", headers={"content-type": "text/csv"})
        return httpx.Response(404, text="<!DOCTYPE html>", headers={"content-type": "text/html"})

    rows = [(1976, "Sobo Films Holdings", "545064", "2026-12-16", False), (2, "Same Name", None, "2026-12-16", False), (3, "No Open", "545998", "2026-12-16", False),
            (4, "Withdrawn", "545999", "2026-12-16", True), (5, "File Not Out", "545997", "2026-12-24", False), (6, "Lists Today", "545064", "2026-12-27", False),
            (7, "Not In File", "545996", "2026-12-16", False), (8, "No Price", "545064", "2026-12-16", False),
            (9, "Trades Already", "545995", "2026-12-16", False), (10, "Follow On", "545064", "2026-12-16", False), (11, "Some Trust InvIT", "545064", "2026-12-16", False),
            (12, "Held Already", "545064", "2026-12-16", False)]
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ipo_gmp")
        for i, n, b, d, w in rows:
            await conn.execute("INSERT INTO ipo_gmp (ig_id, url, name, bse, board, issue_price, listed, open_date, close_date, detail) VALUES ($1, $5, $2, $3, 'sme', $6, false, "
                               "'2026-12-09', '2026-12-11', $4::jsonb)", i, n, b, json.dumps({"timetable": {"listing": d}, "issue": {"withdrawn": w}}),
                               f"https://www.investorgain.com/ipo/x-{'fpo' if i == 10 else 'ipo'}/{i}/", 0 if i == 8 else 100)
        await conn.execute("UPDATE ipo_gmp SET nse = 'HELDCO' WHERE ig_id = 12")
        await conn.execute("DELETE FROM price_daily WHERE symbol = 'HELDCO'")
        await conn.execute("INSERT INTO price_daily (symbol, day, close) VALUES ('HELDCO', '2026-11-02', 50)")
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        out = await ipobhav.refresh(app.state.store, pause_s=0, http=http, today=TODAY, ca_limit=0)
        assert out["listedByExchange"] == 1
        async with app.state.store.pool.acquire() as conn:
            got = {r["ig_id"]: r for r in await conn.fetch("SELECT * FROM ipo_gmp")}
        assert [i for i, r in got.items() if r["listed"]] == [1976]
        s = got[1976]
        assert (s["listing_date"], float(s["listing_price"]), float(s["listing_pct"]), float(s["day1_close"]), s["day1_src"]) == (date(2026, 12, 16), 79.0, -21.0, 75.05, "BSE")
        assert got[8]["day1_checked_at"] and got[9]["day1_checked_at"]
        assert not any(got[i]["day1_checked_at"] for i in (10, 11, 12))              # never looked for: not a first listing
        assert got[7]["day1_checked_at"] and not got[5]["day1_checked_at"]           # read and absent: asked tomorrow; no file yet: asked next run
        asked.clear()
        assert (await ipobhav.refresh(app.state.store, pause_s=0, http=http, today=TODAY, ca_limit=0))["listedByExchange"] == 0
        assert not any("BSE_CM_0_0_0_20261216" in u for u in asked[:1])
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = (await c.get("/api/ipos/record/1976")).json()
        assert (r["status"], r["listingDate"], r["listingPrice"], r["listingPct"], r["day1"]["source"]) == ("listed", "2026-12-16", 79.0, -21.0, "BSE")


@pytest.mark.integration
async def test_unproven_first_day_waits_and_one_failure_never_stops_the_prices(app, monkeypatch):  # noqa: F811
    import httpx

    def handler(req: httpx.Request) -> httpx.Response:                              # the listing day's file only: the days before cannot be read
        if "BSE_CM_0_0_0_20261216" in str(req.url):
            return httpx.Response(200, text=HEAD + "2026-12-16,545064,INE1NXX01015,SOBO,SOBO Films Holding Limited,79,79,79,79\n", headers={"content-type": "text/csv"})
        return httpx.Response(404, text="<!DOCTYPE html>", headers={"content-type": "text/html"})

    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ipo_gmp")
        await conn.execute("INSERT INTO ipo_gmp (ig_id, url, name, bse, board, issue_price, listed, detail) VALUES (1976, 'u', 'Sobo', '545064', 'sme', 100, false, "
                           "'{\"timetable\": {\"listing\": \"2026-12-16\"}}')")
        await conn.execute("INSERT INTO ipo_gmp (ig_id, url, name, bse, board, issue_price, listed, listing_date) VALUES (3, 'u', 'Listed', '545064', 'sme', 100, true, '2026-12-16')")
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        out = await ipobhav.refresh(app.state.store, pause_s=0, http=http, today=TODAY, ca_limit=0)
        async with app.state.store.pool.acquire() as conn:
            r = await conn.fetchrow("SELECT listed, day1_checked_at FROM ipo_gmp WHERE ig_id = 1976")
            await conn.execute("UPDATE ipo_gmp SET day1_close = NULL, day1_checked_at = NULL WHERE ig_id = 3")
        assert out["listedByExchange"] == 0 and not r["listed"] and r["day1_checked_at"] is None and out["day1"] == 1

        async def broken(*a, **k):
            raise RuntimeError("bad row")
        monkeypatch.setattr(ipobhav, "list_due", broken)
        assert (await ipobhav.refresh(app.state.store, pause_s=0, http=http, today=TODAY, ca_limit=0))["day1"] == 1
