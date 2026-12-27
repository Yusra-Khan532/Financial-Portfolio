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
        if "BhavCopy_BSE_CM_0_0_0_20261216" in str(req.url):
            return httpx.Response(200, text=HEAD + "2026-12-16,545064,INE1NXX01015,SOBO,SOBO Films Holding Limited,79.00,79.00,75.05,75.05\n"
                                  "2026-12-16,545999,INE000000001,OTHER,Same Name Limited,50,50,50,50\n"
                                  "2026-12-16,545998,INE000000002,NOOPEN,No Open Limited,0,50,50,50\n", headers={"content-type": "text/csv"})
        return httpx.Response(404, text="<!DOCTYPE html>", headers={"content-type": "text/html"})

    rows = [(1976, "Sobo Films Holdings", "545064", "2026-12-16", False), (2, "Same Name", None, "2026-12-16", False), (3, "No Open", "545998", "2026-12-16", False),
            (4, "Withdrawn", "545999", "2026-12-16", True), (5, "File Not Out", "545997", "2026-12-24", False), (6, "Lists Today", "545064", "2026-12-27", False),
            (7, "Not In File", "545996", "2026-12-16", False)]
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ipo_gmp")
        for i, n, b, d, w in rows:
            await conn.execute("INSERT INTO ipo_gmp (ig_id, url, name, bse, board, issue_price, listed, open_date, close_date, detail) VALUES ($1, 'u', $2, $3, 'sme', 100, false, "
                               "'2026-12-09', '2026-12-11', $4::jsonb)", i, n, b, json.dumps({"timetable": {"listing": d}, "issue": {"withdrawn": w}}))
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        out = await ipobhav.refresh(app.state.store, pause_s=0, http=http, today=TODAY, ca_limit=0)
        assert out["listedByExchange"] == 1
        async with app.state.store.pool.acquire() as conn:
            got = {r["ig_id"]: r for r in await conn.fetch("SELECT * FROM ipo_gmp")}
        assert [i for i, r in got.items() if r["listed"]] == [1976]
        s = got[1976]
        assert (s["listing_date"], float(s["listing_price"]), float(s["listing_pct"]), float(s["day1_close"]), s["day1_src"]) == (date(2026, 12, 16), 79.0, -21.0, 75.05, "BSE")
        assert got[7]["day1_checked_at"] and not got[5]["day1_checked_at"]           # read and absent: asked tomorrow; no file yet: asked next run
        asked.clear()
        assert (await ipobhav.refresh(app.state.store, pause_s=0, http=http, today=TODAY, ca_limit=0))["listedByExchange"] == 0
        assert not any("BSE_CM_0_0_0_20261216" in u for u in asked[:1])
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = (await c.get("/api/ipos/record/1976")).json()
        assert (r["status"], r["listingDate"], r["listingPrice"], r["listingPct"], r["day1"]["source"]) == ("listed", "2026-12-16", 79.0, -21.0, "BSE")
