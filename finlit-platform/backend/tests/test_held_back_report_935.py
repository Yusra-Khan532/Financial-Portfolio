"""Task #935 (the search coordinator, 27 Dec 2026): a market value held back over a bonus or split ends only with a provider's count of that day or later. A
company listed only on BSE gets none after the provider ends, so it would say "being checked" for ever; the check read only rows WITH a value and told
nobody. The same for a settled row past its last day. Made-up companies."""
import json
from datetime import date, datetime, timedelta, timezone

import pytest

from finlit import settled_shares as SS
from finlit import sharecheck as SC
from test_integration import store  # noqa: F401  (fixture)

TODAY = date(2027, 3, 20)
HOLD = {"since": "2027-03-02", "cap": 100000.0, "shares": 100.0, "why": "jump"}


def held(sym="ZZA", place="lists", **more):
    return {"symbol": sym, "price": 500.0, "place": place, "hold": {**HOLD, **more}}


@pytest.fixture(autouse=True)
def no_settled_rows(monkeypatch):
    monkeypatch.setattr(SS, "ROWS", {})


def test_only_a_hold_longer_than_the_longest_wait_is_listed():
    assert SC.stuck([held(since="2027-03-10")], {}, TODAY, {}) == []                       # ten days: a count may still come
    (f,) = SC.stuck([held(since="2027-03-09")], {}, TODAY, {})
    assert f["level"] == "amber" and f["symbol"] == "ZZA" and f["size"] == 100000
    for words in ("no market value in the lists since 2027-03-09 (11 days)", "moved by 30% or more in a day", "The last count was 100.000 crore shares (₹100,000 Cr)", "settled_shares.ROWS"):
        assert words in f["message"], words
    assert SC.stuck([held(since=None), {"symbol": "ZZB", "price": 1.0, "place": "page", "hold": None}], {}, TODAY, {}) == []


def test_the_page_and_the_lists_of_one_company_are_one_finding():
    (f,) = SC.stuck([held(place="page", since="2027-03-03", why="action"), {**held(), "hold": json.dumps(HOLD)}], {}, TODAY, {})
    assert "on its page and in the lists since 2027-03-02 (18 days)" in f["message"]
    again = SC.stuck([held()], {}, TODAY + timedelta(days=5), {"ZZA": f})[0]
    assert again["since"] == f["since"] == "2027-03-20"                                     # the same finding stays one row with its first day


def test_a_settled_row_that_ended_is_listed_with_its_filing(monkeypatch):
    row = SS.Settled(full=10_00_00_000, day=date(2026, 12, 4), until=date(2027, 3, 31), price=200.0, link="https://example.com/f.pdf")
    monkeypatch.setattr(SS, "ROWS", {"ZZS": row, "ZZN": SS.Settled(full=None, day=date(2026, 12, 4), until=date(2999, 1, 1), link="https://example.com/n.pdf")})
    got = {f["symbol"]: f for f in SC.stuck([held("ZZS")], {"ZZS": 210.0, "ZZN": 5.0}, TODAY, {})}
    assert list(got) == ["ZZN"] and "no count was settled" in got["ZZN"]["message"]          # ZZS still gives its value, and its hold is not the provider's to end
    for price, day, why in ((210.0, date(2027, 4, 1), "its last day was 2027-03-31"), (100.0, TODAY, "far from the one it was settled at"), (None, TODAY, "its price is missing")):
        f = next(x for x in SC.stuck([], {"ZZS": price, "ZZN": 5.0}, day, {}) if x["symbol"] == "ZZS")
        assert why in f["message"] and SC.stuck([], {}, day, {}) == [] and f["links"] == [{"label": "filing", "url": "https://example.com/f.pdf"}]


@pytest.mark.integration
async def test_the_nightly_check_lists_them_first(store, monkeypatch):  # noqa: F811
    monkeypatch.setattr(SC, "LIST_SQL", SC.LIST_SQL.replace("WHERE price > 0", "WHERE symbol LIKE 'ZZ%' AND price > 0"))
    old = (datetime.now(timezone.utc).date() - timedelta(days=20)).isoformat()
    today = datetime.now(timezone.utc).date()

    async def wipe(conn):
        for t in ("snapshots", "listing_quotes", "companies"):
            await conn.execute(f"DELETE FROM {t} WHERE symbol LIKE 'ZZ%'")  # nosec B608 - fixed table names
    async with store.pool.acquire() as conn:
        await wipe(conn)
        try:
            await conn.executemany("INSERT INTO companies(symbol, name) VALUES ($1, $1)", [(s,) for s in ("ZZLIST", "ZZPAGE", "ZZDIFF")])
            await conn.execute("INSERT INTO listing_quotes(symbol, price, market_cap, cap_hold) VALUES ('ZZLIST', 500, NULL, $1), ('ZZPAGE', 100, 900000, NULL), ('ZZDIFF', 100, 2000000, NULL)",
                               json.dumps({**HOLD, "since": old, "cap": 50.0}))
            fin = {"quarterly": {"pl": {"periodEnds": ["2026-12-31"], "rows": {"diluted_shares_cr": [100.0]}}}}
            for sym, sec, body in (("ZZPAGE", "summary", {"quote": {"price": 100.0, "marketCapCr": None, "capHold": {**HOLD, "since": old}}}), ("ZZPAGE", "financials", fin),
                                   ("ZZDIFF", "summary", {"quote": {"price": 100.0, "marketCapCr": 2000000.0}}), ("ZZDIFF", "financials", fin)):
                await conn.execute("INSERT INTO snapshots(symbol, statement, section, body, etag, generated_at) VALUES ($1, 'consolidated', $2, $3, 'x', now())", sym, sec, json.dumps(body))
            res = await SC.run(conn, today, pause_s=0)
            assert [f["symbol"] for f in res["findings"]] == ["ZZPAGE", "ZZLIST", "ZZDIFF"]        # first the ones that wait for a person; each company once
            assert res["bad"] == 3 and "1 more than 10% apart, 2 without a market value for too long" in res["message"]
            again = await SC.run(conn, today + timedelta(days=1), json.loads(json.dumps(res)), pause_s=0)
            assert {f["since"] for f in again["findings"]} == {today.isoformat()} and len(again["findings"]) == 3
            none = await SC.run(conn, today + timedelta(days=2), json.loads(json.dumps(again)), budget_s=-1, pause_s=0)
            assert [f["symbol"] for f in none["findings"]] == ["ZZPAGE", "ZZLIST", "ZZDIFF"]       # listed also on a night without time for the comparison
            await conn.execute("UPDATE listing_quotes SET market_cap = 60, cap_hold = NULL WHERE symbol = 'ZZLIST'")
            await conn.execute("UPDATE snapshots SET body = $1 WHERE symbol = 'ZZPAGE' AND section = 'summary'", json.dumps({"quote": {"price": 100.0, "marketCapCr": 10000.0}}))
            done = await SC.run(conn, today + timedelta(days=3), json.loads(json.dumps(none)), pause_s=0)
            assert "without a market value" not in done["message"] and not any(f.get("first") for f in done["findings"])
        finally:
            await wipe(conn)
