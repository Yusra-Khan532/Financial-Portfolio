"""Task #942, part A: once the exchange has published a day's official close, it takes the place of the last trade or midday price of that day, on the page,
in search, the lists and the screener. The rows are the exchanges' own of 23 and 24 Dec 2026, the prices the ones FinLit showed on 27 Dec."""
import json
from datetime import date, datetime, timedelta, timezone

import pytest

from finlit import capmove, datachecks, eod_bhav, livequote, search, worker
from finlit import officialclose as OC
from finlit import settled_shares as SS
from finlit.normalize import market
from finlit.screener import jobs, listing
from test_cap_ex_day_935 import Store as OneReport
from test_integration import store  # noqa: F401  (fixture)

IST = timezone(timedelta(hours=5, minutes=30))
NONE = {"t": [], "c": []}


def candle(day, close, exch="NSE", **more):
    return {"day": date.fromisoformat(day), "open": close, "high": close, "low": close, "close": close, "volume": 1000, "exch": exch, **more}


def close(sym):
    return OC.quote({"MOLDTECH": [candle("2026-12-24", 73.31), candle("2026-12-23", 74.73)], "ARFIN": [candle("2026-12-24", 116.65), candle("2026-12-23", 124.35)],
                     "544669": [candle("2026-12-24", 676.5, "BSE"), candle("2026-12-23", 700.0, "BSE")], "DHARAN": [candle("2026-12-24", 0.06), candle("2026-12-23", 0.06)],
                     "SBCL": [candle("2026-12-24", 385.4), candle("2026-12-23", 1165.4)]}[sym])


def at(price, when, **more):
    return {"price": price, "asOf": when + "+05:30", **more}


# ------------------------------------------------------------------ the rule

def test_a_quote_made_of_two_closes_of_one_exchange():
    assert close("MOLDTECH") == {"price": 73.31, "previousClose": 74.73, "change": -1.42, "changePct": -1.9, "open": 73.31, "high": 73.31, "low": 73.31, "volume": 1000,
                                 "asOf": "2026-12-24T15:30:00+05:30", "official": "NSE"}
    two = OC.quote([candle("2026-12-24", 73.31), candle("2026-12-23", 74.66, "BSE")])
    assert two["price"] == 73.31 and two["changePct"] is two["previousClose"] is two["change"] is None          # never a change between two exchanges
    assert OC.quote([]) is None and OC.quote([candle("2026-12-24", 73.31)])["changePct"] is None


@pytest.mark.parametrize("held,taken", [
    (at(74.66, "2026-12-24T15:30:00"), True), (at(74.66, "2026-12-24T15:59:58"), True), (at(75.2, "2026-12-24T14:02:00"), True),      # last trade, after-hours trade, midday
    (at(73.31, "2026-12-24T15:40:00"), True), (at(73.4, "2026-12-24T15:50:00"), True),                        # the closing auction's price (quotes_live, 15:38 to 15:50)
    (at(74.73, "2026-12-23T15:30:00"), True), ({"price": 74.0}, True), ({}, True), (None, True),
    (at(72.0, "2026-12-28T09:15:01"), False), (at(72.0, "2026-12-28T09:16:00"), False)])                      # the next trading day: never touched
def test_the_close_of_a_day_beats_every_price_up_to_that_day(held, taken):
    assert OC.takes(close("MOLDTECH"), held) is taken and livequote.newer(close("MOLDTECH"), held) is taken
    if held and held.get("asOf"):
        assert livequote.newer(held, close("MOLDTECH")) is not taken                                             # and the other way round


def test_a_price_far_away_on_the_same_day_is_left_for_a_person():
    c = close("DHARAN")
    assert OC.far(c, at(0.19, "2026-12-24T15:30:00")) and not OC.takes(c, at(0.19, "2026-12-24T15:30:00"))
    assert OC.takes(c, at(0.19, "2026-12-23T15:30:00")) and OC.takes(None, at(1, "2026-12-24T15:30:00")) is False
    assert OC.takes({"price": 1.0, "asOf": "2026-12-24T15:30:00+05:30"}, {}) is False                             # no exchange named: not an official close


# ------------------------------------------------------------------ the page

def test_the_report_takes_the_close_of_the_same_day():
    held = at(74.66, "2026-12-24T15:30:00", marketCapCr=746.6, sharesDay="2026-12-24")
    got, why = market.newest_quote(dict(held), held, NONE, close("MOLDTECH"))
    assert why == "close" and (got["price"], got["changePct"], got["marketCapCr"], got["official"]) == (73.31, -1.9, 733.1, "NSE")
    again, why = market.newest_quote(dict(held), got, NONE, close("MOLDTECH"))                                 # a rebuild the next day changes nothing
    assert again["price"] == 73.31 and again["marketCapCr"] == 733.1
    live = at(72.0, "2026-12-28T10:00:00", marketCapCr=720.0)
    assert market.newest_quote(live, got, NONE, close("MOLDTECH"))[0]["price"] == 72.0


def test_the_ex_day_takes_the_close_without_a_change_and_without_a_moved_value():
    held = {"price": 1165.4, "marketCapCr": 6712.7, "asOf": "2026-12-23T15:30:00+05:30", "actionDays": ["2026-12-24"]}
    got, _ = market.newest_quote({}, held, NONE, close("SBCL"))
    assert got["price"] == 385.4 and got["marketCapCr"] is None and got["capHold"]["why"] == "action"
    assert capmove.day_change({**got, "actionDays": ["2026-12-24"]})["changePct"] is None


def test_a_settled_count_stands_on_the_close():
    q = SS.on_quote(market.newest_quote({}, at(2900.0, "2026-12-24T14:00:00", marketCapCr=8500.0), NONE, OC.quote([candle("2026-12-24", 2910.0)]))[0], "BOSCHLTD", date(2026, 12, 27))
    assert q["price"] == 2910.0 and q["marketCapCr"] == 171667.3


def test_no_price_has_no_change():
    q = market.quote({"512004": {"current_price": 0, "change": -100, "tradetime": "2026-12-24T15:30:00Z"}}, "512004")
    assert q["changePct"] is None


# ------------------------------------------------------------------ the shared latest price and the lists

class Redis:
    def __init__(self):
        self.h, self.k = {}, {}

    async def hmget(self, _k, syms):
        return [self.h.get(s) for s in syms]

    async def hset(self, _k, mapping):
        self.h.update(mapping)

    async def expire(self, *a):
        pass

    async def get(self, k):
        return self.k.get(k)


@pytest.mark.asyncio
@pytest.mark.parametrize("clock,price,shown", [
    ("2026-12-24T09:16:00", 75.0, 75.0), ("2026-12-24T15:29:00", 74.0, 74.0),                       # market hours: the live price, and no close is there yet
    ("2026-12-24T15:31:00", 74.66, 74.66), ("2026-12-24T16:31:00", None, 73.31)])                   # after the close the last trade, until the file is in
async def test_through_a_trading_day(clock, price, shown):
    r = Redis()
    before = OC.quote([candle("2026-12-23", 74.73), candle("2026-12-22", 73.72)])
    await livequote.save(r, {"MOLDTECH": before})
    if price:
        await livequote.save(r, {"MOLDTECH": {"price": price, "previousClose": 74.73, "changePct": round((price / 74.73 - 1) * 100, 2), "asOf": clock + "+05:30"}})
    else:
        await livequote.save(r, {"MOLDTECH": {"price": 74.66, "previousClose": 74.73, "asOf": "2026-12-24T15:59:58+05:30"}})
        await livequote.save(r, {"MOLDTECH": close("MOLDTECH")})
        await livequote.save(r, {"MOLDTECH": {"price": 74.66, "previousClose": 74.73, "asOf": "2026-12-24T15:59:59+05:30"}})      # a late run brings the last trade back: refused
    got = (await livequote.read(r, ["MOLDTECH"]))["MOLDTECH"]
    assert got["price"] == shown and got.get("official") == (None if price else "NSE")
    assert search.with_latest([["MOLDTECH", 74.73, 1.37, "2026-12-23"]], {"MOLDTECH": got})[0][1:4] == [shown, got["changePct"], "2026-12-24"]
    page = livequote.overlay({**before, "marketCapCr": 747.3}, got)
    assert page["price"] == shown and page["marketCapCr"] == round(747.3 * shown / 74.73, 2) and page.get("official") == got.get("official")
    morning = livequote.overlay(page, {"price": 70.0, "previousClose": 73.31, "changePct": -4.51, "asOf": "2026-12-28T09:16:00+05:30"})
    assert morning["price"] == 70.0 and "official" not in morning                                       # the next morning's price takes its place


def test_the_close_never_borrows_the_other_exchanges_change():
    q = livequote.overlay({"price": 74.66, "previousClose": 74.0, "changePct": 0.89, "asOf": "2026-12-24T15:30:00+05:30"}, {"price": 73.31, "asOf": "2026-12-24T15:30:00+05:30", "official": "NSE"})
    assert q["price"] == 73.31 and q.get("changePct") is None and q.get("previousClose") is None


def test_the_lists_rows():
    when = datetime(2026, 12, 24, 15, 30, tzinfo=IST)
    mk = lambda s, p, t=when: {"symbol": s, "price": p, "change_pct": 1.0, "market_cap": p * 10, "volume": 1, "traded_at": t}      # noqa: E731
    rows = [mk("MOLDTECH", 74.66), mk("544669", 699.0), mk("DHARAN", 0.19), mk("ARFIN", 118.0, datetime(2026, 12, 28, 9, 16, tzinfo=IST)), {**mk("NEW", 1.0), "price": None, "traded_at": None}]
    assert listing.lay_closes(rows, {s: close(s) for s in ("MOLDTECH", "544669", "DHARAN", "ARFIN")}) == 2
    assert [(r["price"], r["change_pct"]) for r in rows] == [(73.31, -1.9), (676.5, -3.36), (0.19, 1.0), (118.0, 1.0), (None, 1.0)]
    assert rows[0]["market_cap"] == 733.1


# ------------------------------------------------------------------ the quote job

@pytest.fixture
def quiet(monkeypatch):
    async def nothing(*a, **k):
        return None
    monkeypatch.setattr("finlit.scorelive.apply_live_price", nothing)
    monkeypatch.setattr(jobs, "refresh_metrics_for", nothing)

    def closes(got):
        async def load(_store, symbols=None):
            return got
        monkeypatch.setattr(OC, "load_safe", load)
    return closes


class Provider:
    row, asked = None, 0

    async def get(self, *a, **k):
        self.asked += 1
        return {"MOLDTECH": self.row}


def report(**quote):
    return OneReport({"quote": quote, "profile": {"symbol": "MOLDTECH"}, "keyMetrics": []})


@pytest.mark.asyncio
async def test_the_quote_job_after_the_file_and_the_next_morning(quiet):
    quiet({"MOLDTECH": close("MOLDTECH")})
    st, p = report(price=74.66, changePct=-0.09, previousClose=74.73, marketCapCr=746.6, asOf="2026-12-24T14:02:00+05:30", upperCircuit=80.0), Provider()
    assert await worker.refresh_quotes(None, st, [("MOLDTECH", "consolidated")], closes_only=True) == 1            # no provider at all
    q = st.s["quote"]
    assert (q["price"], q["changePct"], q["marketCapCr"], q["official"]) == (73.31, -1.9, 733.1, "NSE") and "upperCircuit" not in q
    assert await worker.refresh_quotes(None, st, [("MOLDTECH", "consolidated")], closes_only=True) == 0            # once
    p.row = {"current_price": 74.66, "change": -0.09, "market_cap": 746.6, "tradetime": "2026-12-24T15:59:00Z"}
    await worker.refresh_quotes(p, st, [("MOLDTECH", "consolidated")])
    assert st.s["quote"]["price"] == 73.31 and p.asked == 1                                                       # the provider's last trade of that day does not come back
    p.row = {"current_price": 70.0, "change": -4.51, "market_cap": 700.0, "tradetime": "2026-12-28T09:16:00Z"}
    await worker.refresh_quotes(p, st, [("MOLDTECH", "consolidated")])
    assert st.s["quote"]["price"] == 70.0 and st.s["quote"]["changePct"] == -4.51 and "official" not in st.s["quote"]


@pytest.mark.asyncio
async def test_the_quote_job_leaves_market_hours_alone(quiet):
    quiet({"MOLDTECH": OC.quote([candle("2026-12-23", 74.73), candle("2026-12-22", 73.72)])})                       # the newest close is yesterday's
    st, p = report(price=74.73, marketCapCr=747.3, asOf="2026-12-23T15:30:00+05:30", official="NSE"), Provider()
    for clock, price in (("09:16", 75.0), ("15:29", 74.0), ("15:31", 74.66)):
        p.row = {"current_price": price, "change": 0.1, "market_cap": price * 10, "tradetime": f"2026-12-24T{clock}:00Z"}
        await worker.refresh_quotes(p, st, [("MOLDTECH", "consolidated")])
        assert st.s["quote"]["price"] == price and "official" not in st.s["quote"], clock


@pytest.mark.asyncio
async def test_a_mixed_share_takes_its_own_close(quiet, monkeypatch):
    """Task #936: the provider's quote may be the company's other share's; the official close is stored under the share's own code."""
    async def mixed(_store):
        return {"MOLDTECH"}
    monkeypatch.setattr("finlit.store.mixed_shares", mixed)
    quiet({"MOLDTECH": close("MOLDTECH")})
    st, p = report(price=300.0, marketCapCr=3000.0, asOf="2026-12-23T15:30:00+05:30"), Provider()                   # the other share's price, without the mark
    p.row = {"current_price": 305.0, "change": 1.0, "market_cap": 3050.0, "tradetime": "2026-12-24T15:30:00Z"}
    await worker.refresh_quotes(p, st, [("MOLDTECH", "consolidated")])
    q = st.s["quote"]
    assert p.asked == 0 and q["price"] == 73.31 and q["ownShare"] is True and q["marketCapCr"] == 733.1 and "capHold" not in q


class _Redis:
    def __init__(self):
        self.d = {}

    async def get(self, k):
        return self.d.get(k)

    async def set(self, k, v, ex=None):
        self.d[k] = v.encode()

    async def delete(self, k):
        self.d.pop(k, None)


@pytest.fixture
def parts(monkeypatch):
    """1,000 stored reports, each part taking 100 seconds by a made-up clock."""
    seen, clock = [], [0.0]

    class St:
        redis = _Redis()

        async def quote_symbols(self):
            return [(f"S{i:04d}", "consolidated") for i in reversed(range(1000))]

    async def part(client, store, symbols, dhan_client=None, budget_s=None, closes_only=False):
        assert client is None and dhan_client is None and closes_only
        seen.append((symbols[0][0], len(symbols))); clock[0] += 100.0
        return 7
    monkeypatch.setattr(worker, "refresh_quotes", part)
    monkeypatch.setattr(OC.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(OC, "REPORTS_PAUSE_S", 0)
    return St(), seen


@pytest.mark.asyncio
async def test_the_reports_follow_in_parts_and_a_stopped_run_goes_on_where_it_stopped(parts):
    st, seen = parts
    free = lambda: 100      # noqa: E731
    assert await OC.lay_on_reports(st, free_mb=free) == {"looked": 1000, "updated": 21, "left": 0, "seconds": 300.0}
    assert seen == [("S0000", 400), ("S0400", 400), ("S0800", 200)] and not await OC.unfinished(st)
    seen.clear()
    got = await OC.lay_on_reports(st, budget_s=150, free_mb=free)
    assert (got["left"], got["stopped"]) == (200, "the time limit") and await OC.unfinished(st)
    seen.clear()
    assert (await OC.lay_on_reports(st, free_mb=free))["left"] == 0 and seen[0] == ("S0800", 400) and not await OC.unfinished(st)


@pytest.mark.asyncio
async def test_no_memory_an_error_and_the_switch(parts, monkeypatch):
    st, seen = parts
    room = iter([50, 0])
    got = await OC.lay_on_reports(st, free_mb=lambda: next(room))
    assert (got["looked"], got["left"], got["stopped"]) == (400, 600, "no memory free") and len(seen) == 1

    async def broken(*a, **k):
        raise RuntimeError("x")
    monkeypatch.setattr(worker, "refresh_quotes", broken)
    assert (await OC.lay_on_reports(st, free_mb=lambda: 50))["stopped"] == "RuntimeError"                      # never raised into the job
    st.redis.get = broken
    assert (await OC.lay_on_reports(st, free_mb=lambda: 50))["stopped"] == "RuntimeError" and await OC.unfinished(st) is False
    monkeypatch.setenv("OFFICIAL_CLOSE_REPORTS", "0")
    assert await OC.lay_on_reports(st, free_mb=lambda: 50) == {"off": True}


# ------------------------------------------------------------------ the database, the job, the nightly list

@pytest.mark.integration
async def test_from_the_exchange_files_to_the_rows(store):  # noqa: F811
    day = datetime.now(IST).date() - timedelta(days=1)
    prev = day - timedelta(days=1)
    evening = datetime(day.year, day.month, day.day, 18, 0, tzinfo=IST)
    async with store.pool.acquire() as conn:
        rows = [tuple(r) for r in await conn.fetch("SELECT * FROM listing_quotes")]
        await conn.execute("DELETE FROM listing_quotes")
        await conn.executemany("INSERT INTO daily_candles(symbol, day, close, exch, loaded_at) VALUES ($1, $2, $3, $4, $5)", [
            ("ZZA", day, 73.31, "NSE", evening), ("ZZA", prev, 74.73, "NSE", evening), ("ZZB", day, 50.0, "BSE", evening),
            ("ZZPART", day, 9.0, "NSE", evening.replace(hour=11)), ("ZZPART", prev, 10.0, "NSE", evening)])                      # a candle stored at 11:00 is a part of a day
        await conn.executemany("INSERT INTO companies(symbol, name) VALUES ($1, $1) ON CONFLICT DO NOTHING", [("ZZA",), ("ZZB",), ("ZZPART",)])
        await conn.executemany("INSERT INTO listing_quotes(symbol, price, change_pct, market_cap, traded_at, shares_day) VALUES ($1, $2, 1.0, $3, $4, $5)", [
            ("ZZA", 74.66, 746.6, evening.replace(hour=15, minute=30), day), ("ZZPART", 9.1, 91.0, evening.replace(hour=11), day)])
    try:
        got = await OC.load(store, ["ZZA", "ZZB", "ZZPART", "ZZNONE"])
        assert (got["ZZA"]["price"], got["ZZA"]["changePct"], got["ZZB"]["official"]) == (73.31, -1.9, "BSE") and got["ZZPART"]["price"] == 10.0 and "ZZNONE" not in got
        res = await OC.share(store)
        assert res["rows"] == 1 and (await livequote.read(store.redis, ["ZZA"]))["ZZA"]["official"] == "NSE"
        async with store.pool.acquire() as conn:
            r = {x["symbol"]: x for x in await conn.fetch("SELECT symbol, price::float8 AS p, change_pct::float8 AS c, market_cap::float8 AS m, traded_at FROM listing_quotes")}
        assert (r["ZZA"]["p"], r["ZZA"]["c"], r["ZZA"]["m"]) == (73.31, -1.9, 733.1) and r["ZZPART"]["p"] == 9.1
        assert (await OC.share(store))["rows"] == 0
    finally:
        await store.redis.hdel(livequote.KEY, "ZZA", "ZZB", "ZZPART")
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM listing_quotes")
            if rows:
                await conn.copy_records_to_table("listing_quotes", records=rows)
            for t in ("daily_candles", "companies"):
                await conn.execute(f"DELETE FROM {t} WHERE symbol LIKE 'ZZ%'")


@pytest.mark.asyncio
async def test_closes_that_differ_between_the_exchanges_are_listed_for_a_person():
    kept = {}

    class S:
        class redis:
            @staticmethod
            async def set(k, v, ex=None):
                kept[k] = v
    comps = [{"symbol": s, "nse_code": s, "bse_code": b} for s, b in (("DHARAN", "1"), ("MOLDTECH", "2"), ("KANCO", "3"), ("ONLYNSE", ""))]
    mk = lambda c: {"close": c, "volume": 10}      # noqa: E731
    files = {"NSE": {"DHARAN": mk(0.06), "MOLDTECH": mk(73.31), "KANCO": mk(53.64), "ONLYNSE": mk(1.0)}, "BSE": {"1": mk(0.19), "2": mk(73.26), "3": mk(57.0)}}
    assert await eod_bhav._note_apart(S, date(2026, 12, 24), comps, files) == 2
    got = datachecks.closes_apart(json.loads(kept[eod_bhav.APART_KEY]))
    assert got["bad"] == 1 and got["level"] == "amber" and [f["symbol"] for f in got["findings"]] == ["DHARAN", "KANCO"]
    assert "DHARAN close on 2026-12-24: NSE ₹0.06 (10 shares traded), BSE ₹0.19" in got["findings"][0]["message"]
    assert datachecks.closes_apart(None)["level"] == "amber"
