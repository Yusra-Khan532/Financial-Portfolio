"""Task #935, steps C2 and C4: the listing row remembers the day of its share count (migration 346), a company the provider's list gives no market value
for keeps its last count with its day in words, a bonus or split holds the row's value back, and shares allotted since an old count are reported.
Made-up companies: 100 crore shares at Rs 1,000."""
import json
from datetime import date, datetime, timedelta, timezone

import pytest

from finlit import capmove, worker
from finlit import settled_shares as SS
from finlit import sharecheck as SC
from finlit.screener import listing
from test_integration import store  # noqa: F401  (fixture)

IST = timezone(timedelta(hours=5, minutes=30))


def at(d, hh=15, mm=30):
    return datetime(2027, 3, d, hh, mm, tzinfo=IST)


def row(price, cap, when, **more):
    return {"symbol": "ZZC", "price": price, "change_pct": 0.5, "market_cap": cap, "high52": None, "low52": None, "volume": 1, "traded_at": when, **more}


def settle(final, came, held=None, notices=None):
    r = row(*final)
    counts = listing.settle_counts([r], {"ZZC": row(*came)}, {"ZZC": held} if held else {}, {"ZZC": notices} if notices is not None else {})
    return r, counts


HELD = row(1000.0, 100000.0, at(1), shares_day=date(2027, 3, 1), cap_hold=None)


def test_the_newest_count_gives_the_rows_value():
    r, _ = settle((1010.0, None, at(2)), (1000.0, 120000.0, at(2)), HELD)                                   # new shares in today's list
    assert (r["market_cap"], r["shares_day"]) == (121200.0, date(2027, 3, 2))
    r, _ = settle((1010.0, None, at(2)), (800.0, 64000.0, datetime(2027, 1, 22, 15, 30, tzinfo=IST)), HELD)     # a stored list of January: 80 crore
    assert (r["market_cap"], r["shares_day"]) == (101000.0, date(2027, 3, 1))
    r, n = settle((1010.0, None, at(2)), (1010.0, None, at(2)), HELD)                                      # BSE only: the list has no market value
    assert (r["market_cap"], r["shares_day"], n) == (101000.0, date(2027, 3, 1), {"heldCount": 1, "heldBack": 0})
    r, _ = settle((1010.0, None, at(2)), (1010.0, None, at(2)))                                            # and never had one: nothing is made up
    assert r["market_cap"] is None and r["shares_day"] is None
    r, _ = settle((1010.0, None, at(2)), (1010.0, None, at(2)), {**HELD, "shares_day": None})              # a row of before the column: no day is claimed
    assert r["market_cap"] == 101000.0 and r["shares_day"] is None
    r, _ = settle((None, None, None), (None, None, None), HELD)
    assert r["market_cap"] is None


def test_a_bonus_holds_the_rows_value_back_until_the_new_count():
    r, n = settle((500.0, None, at(2)), (500.0, 50000.0, at(2)), HELD)
    assert r["market_cap"] is None and r["cap_hold"]["since"] == "2027-03-02" and n["heldBack"] == 1
    kept = {**r, "cap_hold": json.dumps(r["cap_hold"])}                                                    # as the database gives it back
    r, _ = settle((505.0, None, at(3)), (505.0, 50500.0, at(3)), kept)
    assert r["market_cap"] is None and r["cap_hold"]["cap"] == 100000.0
    r, _ = settle((510.0, None, at(4)), (510.0, 102000.0, at(4)), {**kept, "price": 505.0, "traded_at": at(3)})
    assert r["market_cap"] == 102000.0 and r["cap_hold"] is None


def test_a_real_fall_is_shown_after_three_sessions_when_the_filings_name_no_action():
    r, _ = settle((500.0, None, at(2)), (500.0, 50000.0, at(2)), HELD)
    five = {**r, "price": 505.0, "traded_at": at(4)}
    none, some = [{"date": "2027-03-02", "description": "Investors call"}], [{"date": "2027-02-20", "description": "Board approved bonus at the ratio of 1 : 1"}]
    assert settle((505.0, None, at(5)), (505.0, 50500.0, at(5)), five, none)[0]["market_cap"] == 50500.0      # Tuesday the 2nd: Wednesday, Thursday, Friday
    assert settle((505.0, None, at(5)), (505.0, 50500.0, at(5)), five, some)[0]["market_cap"] is None
    assert settle((505.0, None, at(5)), (505.0, 50500.0, at(5)), five)[0]["market_cap"] is None               # no filing kept: nothing is known


def test_a_settled_company_follows_its_own_rule(monkeypatch):
    monkeypatch.setattr(SS, "ROWS", {"ZZC": SS.Settled(full=10_00_00_000, day=date(2026, 12, 4), until=date(2999, 1, 1), link="x")})
    r, _ = settle((210.0, None, at(2)), (200.0, 9999.0, at(2)), HELD)
    assert r["market_cap"] == 2100.0 and r["shares_day"] is None


def test_the_page_says_of_which_day_an_old_count_is():
    q = {"price": 1010.0, "marketCapCr": 101000.0, "asOf": "2027-03-02T15:59:00+05:30", "sharesDay": "2027-01-22"}
    assert capmove.count_note(q) == "On the share count of 22 Jan 2027; shares issued since are not in it."
    assert capmove.count_note({**q, "sharesDay": "2027-02-20"}) is None and capmove.count_note({**q, "marketCapCr": None}) is None
    s = {"quote": q, "profile": {"symbol": "ZZC"}, "keyMetrics": []}
    worker.one_market_cap(s)
    assert s["profile"]["marketCapNote"].startswith("On the share count of 22 Jan 2027") and s["profile"]["marketCapSource"] == "quote"
    s["quote"] = {**q, "sharesDay": "2027-03-02"}
    worker.one_market_cap(s)
    assert "marketCapNote" not in s["profile"]


def test_only_a_material_allotment_missing_from_an_old_count_is_a_finding():
    r = {"symbol": "ZZC", "price": 1000.0, "market_cap": 100000.0, "shares_day": date(2027, 1, 22)}
    a = {"item_date": date(2027, 2, 10), "text": "Allotment of 20,00,00,000 Equity Shares on a Preferential basis", "link": "https://example.com/a.pdf"}
    f = SC.missing_issue(r, [a, a], date(2027, 3, 2))                                                      # filed at both exchanges: once
    assert f["level"] == "amber" and f["diffPercent"] == -16.67 and f["links"] == [{"label": "announcement", "url": "https://example.com/a.pdf"}]
    assert "rests on the share count of 2027-01-22 (100.000 crore); 200,000,000 shares were allotted since, the last on 2027-02-10" in f["message"]
    assert SC.missing_issue(r, [{**a, "text": "allotment of 101200 securities pursuant to ESOP"}], date(2027, 3, 2)) is None
    assert SC.missing_issue(r, [{**a, "text": "Allotment of equity shares"}], date(2027, 3, 2)) is None


@pytest.mark.integration
async def test_the_job_writes_the_days_and_the_check_reads_the_filings(store, monkeypatch):  # noqa: F811
    now = datetime.now(IST).replace(microsecond=0)
    old, today = now - timedelta(days=40), now - timedelta(hours=1)
    quotes = {"ZZNSE": (100.0, 1000.0), "ZZBSE": (50.0, None), "ZZBON": (500.0, 50000.0)}

    class Provider:
        async def get(self, *a, **k):
            return {s: {"current_price": p, "change": 0.5, "market_cap": c, "tradetime": today.isoformat()} for s, (p, c) in quotes.items()}

    async def no_universe(*a, **k):
        return None
    monkeypatch.setattr(worker, "refresh_universe", no_universe)
    monkeypatch.setattr(listing, "MIN_QUOTES", 1)
    monkeypatch.setattr(listing, "MIN_SHARE", 0.0)
    monkeypatch.setattr(SC, "LIST_SQL", SC.LIST_SQL.replace("WHERE price > 0", "WHERE symbol LIKE 'ZZ%' AND price > 0"))
    async with store.pool.acquire() as conn:
        rows = [tuple(r) for r in await conn.fetch("SELECT * FROM listing_quotes")]
        await conn.executemany("INSERT INTO companies(symbol, name) VALUES ($1, $1) ON CONFLICT DO NOTHING", [(s,) for s in quotes])
        await conn.execute("INSERT INTO listing_quotes(symbol, price, market_cap, traded_at, shares_day) VALUES ('ZZBSE', 40, 400, $1, $2), ('ZZBON', 1000, 100000, $3, $4)",
                           now - timedelta(days=1), old.date(), now - timedelta(days=1), (now - timedelta(days=1)).date())
        await conn.execute("INSERT INTO feed_items(kind, title, symbol, item_date, link, dedupe) VALUES ('document', 'Allotment of 2,00,00,000 Equity Shares', 'ZZBSE', $1, 'https://example.com/a.pdf', 'zz935')",
                           (now - timedelta(days=10)).date())
    try:
        res = await listing.refresh_listing(Provider(), store, force=True)
        assert (res["heldCount"], res["heldBack"]) == (1, 1)
        async with store.pool.acquire() as conn:
            got = {r["symbol"]: r for r in await conn.fetch("SELECT symbol, market_cap::float8 AS m, shares_day, cap_hold FROM listing_quotes")}
            assert (got["ZZNSE"]["m"], got["ZZNSE"]["shares_day"]) == (1000.0, today.date())
            assert (got["ZZBSE"]["m"], got["ZZBSE"]["shares_day"]) == (500.0, old.date())
            assert got["ZZBON"]["m"] is None and json.loads(got["ZZBON"]["cap_hold"])["shares"] == 100.0
            found = await SC.run(conn, now.date(), pause_s=0)
            assert [(f["symbol"], f["level"]) for f in found["findings"]] == [("ZZBSE", "amber")] and "20,000,000 shares were allotted" in found["findings"][0]["message"]
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM listing_quotes")
            if rows:
                await conn.copy_records_to_table("listing_quotes", records=rows)
            await conn.execute("DELETE FROM feed_items WHERE dedupe = 'zz935'")
            await conn.execute("DELETE FROM companies WHERE symbol LIKE 'ZZ%'")
