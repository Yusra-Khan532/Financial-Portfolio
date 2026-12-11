"""Task #460: every MCX commodity Dhan serves, stored daily history, and the history endpoint.

The instrument rows are the real MCX futures rows of Dhan's public instrument file of 28 Nov 2026 (tests/fixtures/dhan/instruments_mcx_all.csv,
168 rows, every FUTCOM row of exchange MCX). Dhan's history answers are fakes in the shape DhanClient.daily returns. No account or live call is used.
"""
import json
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal as D
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from finlit import commodities as cm, commodity_history as ch, commodity_specs as specs, dhan
from finlit.jobs import probes
from finlit.jobs.registry import by_name, limit_policy
from test_commodities import CFG, NOW, TS, item, reading, settings
from test_integration import store  # noqa: F401  (fixture)

ALL = Path(__file__).parent / "fixtures" / "dhan" / "instruments_mcx_all.csv"
IST = cm.IST


@pytest.fixture
async def db(store):  # noqa: F811
    """The shared test database keeps tables between tests: this task's three start empty."""
    async with store.pool.acquire() as conn:
        await conn.execute("TRUNCATE commodity_daily, commodity_contracts_seen, commodity_history_state")
    return store


def file_rows():
    out = []
    dhan.parse_instruments(ALL.read_text(encoding="utf-8").splitlines(), commodities=out)
    return out


# ================================================================================================================ the list, from the instrument file
def test_the_list_is_every_commodity_the_real_file_holds_and_nothing_it_does_not():
    rows = file_rows()
    syms = {r["symbol"] for r in rows}
    assert len(rows) == 168 and len(syms) == 29
    assert specs.unmapped(syms) == []                                       # every symbol is a card or a smaller variant of one
    assert {s for s in syms if s not in specs.BY_SYMBOL} == set(specs.VARIANTS)
    cards = specs.listed_cards(syms)
    assert [c["code"] for c in cards] == ["gold", "silver", "platinum", "crude", "natgas", "electricity", "copper", "aluminium", "zinc", "lead", "nickel",
                                         "steelrebar", "cottoncandy", "kapas", "cottonoil", "sunoil", "menthaoil", "cardamom"]
    by_group = {g["key"]: [c["code"] for c in cards if c["group"] == g["key"]] for g in specs.GROUPS}
    assert by_group["base"] == ["copper", "aluminium", "zinc", "lead", "nickel", "steelrebar"]
    assert by_group["agri"] == ["cottoncandy", "kapas", "cottonoil", "sunoil", "menthaoil", "cardamom"]
    assert set(specs.MCX_SYMBOLS) <= syms                                   # no card for a symbol the file does not have
    for c in specs.CARDS:
        assert c["group"] in {g["key"] for g in specs.GROUPS} and c["name"] and c["code"] == c["code"].lower()


def test_a_symbol_missing_from_the_file_has_no_card_and_a_new_one_is_reported_not_guessed():
    syms = {r["symbol"] for r in file_rows()} - {"SUNOIL"}
    assert "sunoil" not in [c["code"] for c in specs.listed_cards(syms)]
    assert "platinum" in [c["code"] for c in specs.listed_cards(set())]    # international-only card: not tied to the file
    assert specs.unmapped(syms | {"PEPPER", "GOLDM"}) == ["PEPPER"]
    assert len(specs.listed_cards(None)) == len(specs.CARDS)


def test_decimals_follow_each_contracts_tick_in_the_file():
    """No traded digit is dropped: the displayed decimals cover the tick (TICK_SIZE is in paise), for gold and silver after the exact division."""
    for r in file_rows():
        card = specs.BY_SYMBOL.get(r["symbol"])
        if not card:
            continue
        tick = specs.tick_decimals(r["tick_paise"])
        extra = {D(1): 0, D(10): 1, D(1000): 3}[card["div"]]
        assert tick is not None and card["dp"] + extra >= tick, (r["symbol"], r["tick_paise"], card["dp"])
    assert (specs.tick_decimals(5), specs.tick_decimals(1000), specs.tick_decimals(50), specs.tick_decimals(None)) == (2, 0, 1, None)


# ================================================================================================================ units
@pytest.mark.parametrize("code,quote,shown,unit", [
    ("gold", "127485", "12748.50", "₹ per gram"),            # Rs per 10 g -> per gram: / 10 (the live answer of 28 Nov 2026)
    ("silver", "156478", "156.48", "₹ per gram"),            # Rs per kg -> per gram: / 1000
    ("crude", "5981", "5981", "₹ per barrel"),
    ("kapas", "1560.5", "1560.5", "₹ per 20 kg"),           # every other commodity: the exchange's own quote unit, no conversion
    ("cottoncandy", "54320", "54320", "₹ per candy (356 kg)"),
    ("zinc", "283.45", "283.45", "₹ per kg"),
    ("nickel", "1491.3", "1491.3", "₹ per kg"),
    ("electricity", "4120", "4120", "₹ per MWh"),
    ("steelrebar", "48210", "48210", "₹ per tonne"),
    ("cottonoil", "1164.3", "1164.3", "₹ per 10 kg"),
    ("menthaoil", "942.7", "942.7", "₹ per kg"),
])
def test_unit_conversions_are_exact_and_only_for_gold_and_silver(code, quote, shown, unit):
    card = specs.BY_CODE[code]
    assert cm.q(specs.display(card, D(quote)), card["dp"]) == shown and f"₹ per {card['per']}" == unit
    if code not in ("gold", "silver"):
        assert card["div"] == 1 and card["per"] == card["mcx_unit"].removeprefix("per ")


def test_the_answer_lists_every_listed_commodity_grouped_with_its_unit_and_day_change():
    items = {**{s: reading(price="100", prev="99", name=f"{s} DEC FUT", sid=s) for s in specs.MCX_SYMBOLS},
             "GOLD": reading(), "KAPAS": reading(price="1560.5", prev="1550", name="KAPAS NOV FUT", sid="487669")}
    syms = sorted({r["symbol"] for r in file_rows()})
    blob = {"t": TS - 3, "err": None, "items": items, "listed": [s for s in syms if s in specs.BY_SYMBOL], "unmapped": []}
    b = cm.build(settings(metals_dev_api_key="", metalprice_api_key=""), NOW, blob, None, CFG, TS - 2)
    codes = [i["code"] for i in b["items"]]
    assert codes == [c["code"] for c in specs.listed_cards(syms)]
    assert [(g["key"], g["label"], len(g["codes"])) for g in b["groups"]] == [("precious", "Precious metals", 3), ("energy", "Energy", 3), ("base", "Base metals", 6), ("agri", "Agri", 6)]
    k = item(b, "kapas")["mcx"]
    assert k["price"] == {"value": "1560.5", "unit": "₹ per 20 kg"} and k["unit"] == "₹ per 20 kg" and k["change"] == {"pct": "0.68", "abs": "10.5", "absUnit": "₹ per 20 kg"}
    assert k["label"] == "Updating" and b["sources"]["mcx"]["label"] == "MCX futures price (via Dhan)"     # never "Live" until cleared
    assert item(b, "gold")["mcx"]["price"]["value"] == "14250.00" and item(b, "zinc")["group"] == "base" and item(b, "zinc")["intl"] == []
    assert b["sources"]["mcx"]["unmapped"] == []
    # a symbol the file stops listing drops out; one with no card is reported
    blob2 = {**blob, "listed": [s for s in blob["listed"] if s != "ELECDMBL"], "unmapped": ["PEPPER"]}
    b2 = cm.build(settings(), NOW, blob2, None, CFG, TS - 2)
    assert "electricity" not in [i["code"] for i in b2["items"]] and b2["sources"]["mcx"]["unmapped"] == ["PEPPER"]
    assert item(b2, "crude") and any(i["code"] == "brent" for i in cm.build(settings(), NOW, blob2, None, CFG, TS - 2, {"brent": [], "usdinr": None})["items"])


async def test_worker_polls_every_listed_symbol_in_one_quote_call_and_saves_the_list(db):
    store = db
    rows = file_rows()
    await dhan.save_commodity_contracts(store, rows)

    class One:
        asked = []

        async def quotes(self, ids):
            self.asked.append(list(ids))
            return {}
    fake = One()
    async with httpx.AsyncClient() as http:
        w = cm.Worker(settings(metals_dev_api_key="", metalprice_api_key=""), store, fake, http)
        await w.poll_mcx(NOW)
    assert len(fake.asked) == 1                                                  # one batched call (1,000 ids allowed per call)
    asked = fake.asked[0]
    syms = {r["security_id"]: r["symbol"] for r in rows}
    assert {syms[s] for _, s in asked} == set(specs.MCX_SYMBOLS) and len(asked) == 2 * len(specs.MCX_SYMBOLS)
    saved = json.loads(await store.redis.get(cm.K_MCX))
    assert saved["listed"] == sorted(specs.MCX_SYMBOLS) and saved["unmapped"] == []


# ================================================================================================================ the history job
def contract(sid, name, expiry):
    return {"security_id": sid, "symbol": "GOLD", "display_name": name, "expiry": expiry, "tick_paise": 100, "upper": None, "lower": None}


A = contract("A1", "GOLD DEC FUT", "2026-12-04")
B = contract("B1", "GOLD FEB FUT", "2027-02-05")
C = contract("C1", "GOLD APR FUT", "2027-04-05")


def weekdays(start: date, end: date):
    d = start
    while d <= end:
        if d.weekday() < 5:
            yield d
        d += timedelta(days=1)


class FakeHistory:
    """Dhan's /charts/historical as DhanClient.daily gives it: one candle a weekday from start to end (exclusive), price by contract and day."""

    def __init__(self, fail=()):
        self.asked, self.fail = [], set(fail)

    async def daily(self, sid, seg, start, end, instrument="EQUITY", oi=False):
        self.asked.append((sid, seg, start, end, instrument, oi))
        if sid in self.fail:
            raise dhan.DhanError("/charts/historical: HTTP 503")
        base = {"A1": 120000, "B1": 125000, "C1": 130000}.get(sid, 1000)
        return [{"day": d, "open": base, "high": base + 500, "low": base - 500, "close": base + d.toordinal() % 7, "volume": 1000, "oi": 5000}
                for d in weekdays(start, end - timedelta(days=1))]


async def load_contracts(store, rows):
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM dhan_commodity_contracts")
    await dhan.save_commodity_contracts(store, rows, minimum=1)


def at(y, m, d, h=6):
    return datetime(y, m, d, h, 0, tzinfo=IST)


async def stored(store):
    async with store.pool.acquire() as conn:
        return [dict(r) for r in await conn.fetch("SELECT day, contract, security_id, close, source, roll, volume, oi FROM commodity_daily WHERE code = 'gold' ORDER BY day")]


async def test_backfill_resume_and_contract_roll(db):
    store = db
    # ---- night 1 (28 Nov 2026): three years on first sight, all from Dhan's near-month series, none tied to a contract yet
    await load_contracts(store, [A, B])
    fake = FakeHistory()
    assert await ch.has_work(store, at(2026, 11, 28)) is True
    r1 = await ch.refresh(store, fake, codes=["gold"], now=at(2026, 11, 28), gap=0)
    sid, seg, start, end, inst, oi = fake.asked[0]
    assert (sid, seg, inst, oi) == ("A1", "MCX_COMM", "FUTCOM", True) and start == date(2026, 11, 28) - timedelta(days=ch.HISTORY_DAYS) and end == date(2026, 11, 29)
    rows = await stored(store)
    assert rows[-1]["day"] == date(2026, 11, 27)                          # today's unfinished session is never stored
    assert len(rows) > 750 and r1["written"] == len(rows) and r1["codes"]["gold"]["continuous"] == len(rows)
    assert all(r["source"] == "dhan:continuous" and r["contract"] is None and not r["roll"] for r in rows)
    assert rows[0]["volume"] == 1000 and rows[0]["oi"] == 5000
    # ---- resume: the same job day asks nothing again; the probe says there is no work
    assert await ch.has_work(store, at(2026, 11, 28, 22)) is False
    r1b = await ch.refresh(store, fake, now=at(2026, 11, 28, 22), gap=0)
    assert len(fake.asked) == 1 and r1b["current"] >= 1 and r1b["asked"] == 0
    # ---- night 2 (8 Dec): DEC expired (still remembered as seen), FEB is the near month: only the days since the last stored one, five days of overlap
    await load_contracts(store, [B, C])
    assert await ch.has_work(store, at(2026, 12, 8)) is True
    await ch.refresh(store, fake, codes=["gold"], now=at(2026, 12, 8), gap=0)
    assert fake.asked[-1][0] == "B1" and fake.asked[-1][2] == date(2026, 11, 22)
    rows = {r["day"]: r for r in await stored(store)}
    assert rows[date(2026, 11, 27)]["security_id"] == "A1"                 # a stored day is not rewritten from another contract's series
    assert rows[date(2026, 12, 3)]["source"] == "dhan:continuous" and rows[date(2026, 12, 3)]["contract"] is None   # before DEC's expiry: not certain
    assert rows[date(2026, 12, 4)]["contract"] == "GOLD FEB FUT" and rows[date(2026, 12, 4)]["source"] == "dhan:near-month"   # DEC's expiry day: FEB is near
    assert rows[date(2026, 12, 7)]["contract"] == "GOLD FEB FUT" and max(rows) == date(2026, 12, 7)
    # ---- night 3 (8 Feb 2027): FEB expired on 5 Feb, APR is near: from 5 Feb the days are APR's and the first one is marked as a roll
    await load_contracts(store, [C])
    await ch.refresh(store, fake, codes=["gold"], now=at(2027, 2, 8), gap=0)
    rows = {r["day"]: r for r in await stored(store)}
    assert rows[date(2027, 2, 5)]["contract"] == "GOLD APR FUT" and rows[date(2027, 2, 5)]["roll"] is True
    assert not rows[date(2027, 2, 4)]["roll"] and rows[date(2027, 2, 4)]["contract"] is None    # FEB's own day asked from APR's series: not spliced silently
    assert rows[date(2027, 2, 4)]["source"] == "dhan:continuous" and rows[date(2026, 12, 7)]["contract"] == "GOLD FEB FUT"
    assert sum(1 for r in rows.values() if r["roll"]) == 1


async def test_a_refused_call_is_counted_retried_first_and_the_time_box_leaves_work_for_the_next_run(db):
    store = db
    await load_contracts(store, [A, B])
    out = await ch.refresh(store, FakeHistory(fail={"A1"}), codes=["gold"], now=at(2026, 11, 28), gap=0)
    assert out["failed"] == ["gold"] and out["written"] == 0
    assert await ch.has_work(store, at(2026, 11, 28, 9)) is True            # not done: the probe asks for another run
    async with store.pool.acquire() as conn:
        st = await conn.fetchrow("SELECT last_try, last_ok, note FROM commodity_history_state WHERE code = 'gold'")
    assert st["last_try"] and st["last_ok"] is None and "503" in st["note"]
    left = await ch.refresh(store, FakeHistory(), now=at(2026, 11, 28), max_minutes=0, gap=0)
    assert left["left"] >= 1 and left["asked"] == 0
    ok = await ch.refresh(store, FakeHistory(), codes=["gold"], now=at(2026, 11, 28), gap=0)
    assert ok["failed"] == [] and ok["written"] > 0


async def test_a_commodity_with_no_contract_in_the_file_is_not_a_failure(db):
    store = db
    await load_contracts(store, [A, B])
    out = await ch.refresh(store, FakeHistory(), codes=["gold", "zinc"], now=at(2026, 11, 28), gap=0)
    assert out["noContract"] == ["zinc"] and out["failed"] == []


def test_attribution_and_roll_rules():
    seen = [{"security_id": "A1", "expiry": date(2026, 12, 4)}, {"security_id": "B1", "expiry": date(2027, 2, 5)}]
    assert ch.attribute(date(2026, 12, 3), seen) is None                    # no earlier expiry seen: an unseen contract could have been nearer
    assert ch.attribute(date(2026, 12, 4), seen)["security_id"] == "B1"
    assert ch.attribute(date(2027, 2, 6), seen) is None                     # nothing listed after the last seen expiry
    flags = ch.rolls([(date(2026, 1, 1), None), (date(2026, 1, 2), "X"), (date(2026, 1, 5), None), (date(2026, 1, 6), "Y"), (date(2026, 1, 7), "Y")])
    assert [flags[d] for d in sorted(flags)] == [False, False, False, True, False]
    assert ch.job_day(datetime(2026, 11, 29, 3, 0, tzinfo=IST)) == date(2026, 11, 28) and ch.job_day(datetime(2026, 11, 29, 5, 0, tzinfo=IST)) == date(2026, 11, 29)


def test_the_job_is_registered_bulk_resumable_with_a_probe_and_a_time_limit():
    j = by_name({"DHAN_CLIENT_ID": "x"})["commodity-history"]
    assert j.cls == "bulk" and j.resumable and limit_policy(j) == "resume" and j.probe == "commodity-history"
    assert j.max_runtime_min == 20 and float(j.args[j.args.index("--max-minutes") + 1]) < j.max_runtime_min and j.max_attempts == 5
    assert j.sla.kind == "hours" and j.windows and j.gate and j.gate.var == "DHAN_CLIENT_ID"
    assert "commodity-history" in probes.build(SimpleNamespace())
    doc = (Path(__file__).parents[2] / "docs" / "JOBS.md").read_text(encoding="utf-8")
    assert "**commodity-history** (`refresh-commodity-history --max-minutes 12`" in doc


# ================================================================================================================ the history endpoint
def app_for(store):
    app = FastAPI()
    app.include_router(cm.router)
    app.state.store = store
    app.state.settings = settings()
    return app


async def test_history_endpoint_reads_the_table_converts_units_and_is_cached(db):
    store = db
    async with store.pool.acquire() as conn:
        today = datetime.now(IST).date()
        await conn.executemany(ch.UPSERT, [("gold", today - timedelta(days=k), "GOLD FEB FUT" if k < 3 else None, "B1", D(127000 + k), D(127900), D(126500), D(127485 + k),
                                            1000, 5000, "dhan:near-month" if k < 3 else "dhan:continuous", False) for k in range(1, 50)])
        await conn.execute("UPDATE commodity_daily SET roll = true WHERE code = 'gold' AND day = $1", today - timedelta(days=2))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app_for(store)), base_url="http://test") as c:
        r = await c.get("/api/commodity-prices/history", params={"code": "gold", "range": "1M"})
        assert r.status_code == 200 and r.headers["cache-control"] == "public, max-age=300"
        j = r.json()
        assert j["unit"] == "₹ per gram" and j["quoteUnit"] == "₹ per 10 g" and j["source"] == "MCX futures price (via Dhan)"
        assert len(j["candles"]) == 31 and j["candles"][-1] == {"day": (today - timedelta(days=1)).isoformat(), "open": "12700.10", "high": "12790.00", "low": "12650.00",
                                                                 "close": "12748.60", "volume": 1000, "oi": 5000, "contract": "GOLD FEB FUT", "source": "dhan:near-month", "roll": False}
        assert j["continuousDays"] == 29 and j["notes"] and j["rolls"] == [{"day": (today - timedelta(days=2)).isoformat(), "from": None, "to": "GOLD FEB FUT"}]
        assert len((await c.get("/api/commodity-prices/history", params={"code": "gold", "range": "3Y"})).json()["candles"]) == 49
        # the saved copy serves until the job writes again (its stamp moves)
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM commodity_daily WHERE code = 'gold'")
        assert len((await c.get("/api/commodity-prices/history", params={"code": "gold", "range": "1M"})).json()["candles"]) == 31
        await store.redis.incr(ch.VER_KEY)
        assert (await c.get("/api/commodity-prices/history", params={"code": "gold", "range": "1M"})).json()["candles"] == []
        assert (await c.get("/api/commodity-prices/history", params={"code": "kapas"})).json()["unit"] == "₹ per 20 kg"   # default range 1Y
        assert (await c.get("/api/commodity-prices/history", params={"code": "nope"})).status_code == 404
        assert (await c.get("/api/commodity-prices/history", params={"code": "platinum"})).status_code == 404
        assert (await c.get("/api/commodity-prices/history", params={"code": "gold", "range": "5Y"})).status_code == 400
        assert (await c.get("/api/commodity-prices/history", params={"code": "gold' OR 1=1--"})).status_code == 404   # unknown code: refused before any query
        assert (await c.get("/api/commodity-prices/history")).status_code == 422


async def test_history_endpoint_works_without_redis():
    class NoRedis:
        async def get(self, k):
            raise ConnectionError("down")

        async def set(self, *a, **k):
            raise ConnectionError("down")

    class Pool:
        def acquire(self):
            outer = self

            class Ctx:
                async def __aenter__(self):
                    return outer

                async def __aexit__(self, *e):
                    return False
            return Ctx()

        async def fetch(self, sql, *args):
            assert "$1" in sql and "$2" in sql and args[0] == "silver"     # bound parameters, never text in the query
            return [{"day": date(2026, 11, 27), "contract": "SILVER MAR FUT", "open": D(156000), "high": D(157000), "low": D(155000), "close": D(156478),
                     "volume": 10, "oi": 20, "source": "dhan:near-month", "roll": False}]
    body = await ch.read(SimpleNamespace(redis=NoRedis(), pool=Pool()), "silver", "6M", today=date(2026, 11, 28))
    assert body["candles"][0]["close"] == "156.48" and body["unit"] == "₹ per gram" and body["notes"] == []

