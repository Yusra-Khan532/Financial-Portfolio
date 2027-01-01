"""Stress Lab, "What happened in real shocks", on daily closes (26 Dec 2026). The company's falls were measured on weekly closes beside a daily Nifty 50 (Asian Paints
2020: 7.2% shown, 20.9% real), a company that had changed its symbol showed none, and a demerger read as a loss. The closes now come from the market panel the sector
job keeps from NSE's files. Asian Paints below: NSE, 14 Jan to 3 Apr 2020, to one decimal."""
import json
from datetime import date, timedelta

import pandas as pd
import pytest

from finlit.stress import nse_daily, page as P, service
from test_integration import store  # noqa: F401  (fixture)

ASIAN_2020 = """01-14 1819.2,01-15 1842.3,01-16 1835.2,01-17 1830.1,01-20 1848.8,01-21 1810.8,01-22 1779.3,01-23 1776.1,01-24 1786.8,01-27 1788.3,01-28 1779.1,01-29 1796.9,
01-30 1805.0,01-31 1795.7,02-03 1867.7,02-04 1891.3,02-05 1873.5,02-06 1856.8,02-07 1858.7,02-10 1869.5,02-11 1878.1,02-12 1893.7,02-13 1874.1,02-14 1877.1,02-17 1881.4,
02-18 1863.7,02-19 1884.9,02-20 1842.3,02-24 1818.9,02-25 1826.1,02-26 1826.7,02-27 1843.8,02-28 1797.9,03-02 1786.8,03-03 1800.6,03-04 1847.9,03-05 1874.4,03-06 1877.4,
03-09 1867.2,03-11 1882.8,03-12 1843.3,03-13 1797.7,03-16 1683.4,03-17 1731.6,03-18 1618.2,03-19 1601.2,03-20 1742.9,03-23 1498.4,03-24 1524.8,03-25 1593.2,03-26 1616.9,
03-27 1604.2,03-30 1594.9,03-31 1666.5,04-01 1603.2,04-03 1520.9"""
ROWS = [(date.fromisoformat("2020-" + x.split()[0]), float(x.split()[1])) for x in ASIAN_2020.replace("\n", "").split(",")]
SYMS = ["ZZDAILY", "ZZNEW", "ZZDEMERGE", "ZZBSE"]
SYM = SYMS[0]


@pytest.fixture
async def clean(store):  # noqa: F811
    async def wipe():
        async with store.pool.acquire() as conn:
            for t in ("price_history_daily", "price_history_long", "price_daily", "snapshots", "companies"):
                await conn.execute(f"DELETE FROM {t} WHERE symbol = ANY($1::text[])", SYMS)
    await wipe()
    yield store
    await wipe()


@pytest.fixture
def nse_folder(tmp_path, monkeypatch):
    """A small NSE folder and its panel, built by the sector job's own code: one plain stock, one that changed its symbol in February 2020, one that demerged on 4 March."""
    from finlit_technicals.nse import NseHistory
    rows = []
    for d, c in ROWS:
        half = c * (0.45 if d >= date(2020, 3, 4) else 1.0)
        for s, v in (("ZZDAILY", c), ("ZZOLD" if d < date(2020, 2, 10) else "ZZNEW", c), ("ZZDEMERGE", half)):
            rows.append({"date": d, "symbol": s, "series": "EQ", "isin": "", "open": v, "high": v, "low": v, "close": v, "last": v, "prev_close": v, "volume": 1000 + len(rows), "value": 1e6, "trades": 10})
    pd.DataFrame(rows).to_csv(tmp_path / "bhav_2020.csv.gz", index=False)
    (tmp_path / "ref").mkdir()
    (tmp_path / "ref" / "symbolchange.csv").write_text("NAME,OLD,NEW,FROM\nZZ Ltd,ZZOLD,ZZNEW,10-FEB-2020\n")
    (tmp_path / "ref" / "corporate_actions.txt").write_text("ZZDEMERGE 20200304 D\n")
    monkeypatch.setenv("SECTOR_NSE_DIR", str(tmp_path))
    return tmp_path, lambda: NseHistory(tmp_path).panel


async def weekly_row(store):  # noqa: F811
    from finlit import history as hist
    dates, closes = hist.weekly_closes({"price": [{"quote_date": d.isoformat(), "close_price": c} for d, c in ROWS]})
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO price_history_long (symbol, dates, closes, first_date) VALUES ($1, $2, $3, $4)", SYM, dates, closes, dates[0])


async def put(store, table, rows):  # noqa: F811
    async with store.pool.acquire() as conn:
        if table == "price_history_daily":
            await conn.execute("INSERT INTO price_history_daily (symbol, dates, closes) VALUES ($1, $2, $3)", SYM, [d for d, _ in rows], [c for _, c in rows])
        else:
            await conn.executemany("INSERT INTO price_daily (symbol, day, close) VALUES ($1, $2, $3)", [(SYM, d, c) for d, c in rows])


def fall(closes, episode=1):
    return P.history({SYM: closes}, {})[episode][SYM]


async def test_the_2020_fall_is_measured_on_daily_closes(clean, nse_folder):
    await weekly_row(clean)
    closes, basis = await service.shock_closes(clean, SYM)
    assert basis == "weekly" and fall(closes)["fall_pct"] == -7.2 and fall(closes)["trough"] == "2020-03-20"            # as the live page read on 26 Dec 2026
    nse_folder[1]()
    assert (await nse_daily.refresh(clean, SYMS))["written"] == 3
    closes, basis = await service.shock_closes(clean, SYM)
    got = fall(closes)
    assert basis == "daily" and (got["fall_pct"], got["peak"], got["trough"]) == (-20.9, "2020-02-12", "2020-03-23")
    assert await nse_daily.refresh(clean, SYMS) == {"written": 0, "kept": 3, "not_on_nse": 1}                            # nothing new: nothing rewritten


async def test_a_company_that_changed_its_symbol_keeps_its_older_falls(clean, nse_folder):
    nse_folder[1]()
    await nse_daily.refresh(clean, SYMS)
    got = fall(await service.daily_closes(clean, "ZZNEW"))
    assert (got["fall_pct"], got["peak"], got["trough"]) == (-20.9, "2020-02-12", "2020-03-23")


async def test_a_demerger_inside_a_shock_is_not_a_fall(clean, nse_folder):
    nse_folder[1]()
    await nse_daily.refresh(clean, SYMS)
    assert -30 < fall(await service.daily_closes(clean, "ZZDEMERGE"))["fall_pct"] < -15                                 # unadjusted it would read -64%


async def test_no_market_panel_leaves_the_weekly_closes_and_never_builds_one(clean, nse_folder):
    await weekly_row(clean)
    assert await nse_daily.refresh(clean, SYMS) == {"written": 0, "kept": 0, "not_on_nse": 0}
    assert not (nse_folder[0] / ".finlit_cache").exists()
    closes, basis = await service.shock_closes(clean, SYM)
    assert basis == "weekly" and fall(closes)["fall_pct"] == -7.2


async def test_a_bonus_the_server_has_no_record_of_yet_is_not_a_fall(clean):
    """Tech Mahindra, 1:1 bonus of December 2026: NSE's list of actions on the server ended before it, price_daily already allowed for it."""
    days = [date(2026, 1, 1) + timedelta(days=i) for i in range(20)]
    await put(clean, "price_history_daily", [(d, 1000.0 if i < 15 else 500.0) for i, d in enumerate(days)])
    await put(clean, "price_daily", [(d, 500.0) for d in days[5:]])
    closes = await service.daily_closes(clean, SYM)
    assert closes["2026-01-01"] == pytest.approx(500.0) and fall(closes, 3)["fall_pct"] == 0 and len(closes) == 20


async def test_stored_closes_that_do_not_meet_the_newer_ones_are_not_used(clean):
    await put(clean, "price_history_daily", [(date(2020, 1, 1) + timedelta(days=i), 100.0) for i in range(5)])
    await put(clean, "price_daily", [(date(2026, 1, 1), 50.0), (date(2026, 1, 2), 51.0)])
    assert await service.daily_closes(clean, SYM) == {}


async def test_daily_closes_that_start_later_than_the_weekly_ones_do_not_blank_an_older_shock(clean):
    await weekly_row(clean)
    await put(clean, "price_history_daily", [(date(2022, 1, 17), 100.0), (date(2022, 6, 17), 80.0)])
    closes, basis = await service.shock_closes(clean, SYM)
    assert basis == "weekly" and fall(closes) is not None


def test_the_payload_says_which_closes_were_used():
    assert '"history_closes": history_closes' in __import__("inspect").getsource(P.page_payload)
    assert json.dumps(P.history({"A": {"2020-01-14": 10.0, "2020-03-23": 5.0}}, {})[1]["A"]["fall_pct"]) == "-50.0"


async def test_a_page_from_before_the_daily_closes_is_built_once_more(clean, monkeypatch):
    """A page already built on the latest close is skipped by the nightly run; one that does not say which closes it used is not."""
    built = []

    async def nothing(*a, **k):
        return {}

    async def build(app, sym, **kw):
        built.append(sym)
        return {"as_of": "2026-12-24", "model": service.S.MODEL_VERSION, "today_inputs": {"usdinr_source": service.FINLIT_FX}, "history": [], "history_closes": "daily"}, {}

    async def value(x):
        return x
    table = type("T", (), {"cap": {0: "Large"}, "pos": {SYM: 0}})()
    monkeypatch.setattr(nse_daily, "refresh", nothing)
    monkeypatch.setattr(service, "get_table", lambda s: value(table))
    monkeypatch.setattr(service, "covered_symbols", lambda s: value([(SYM, 90000.0)]))
    monkeypatch.setattr(service, "covered_quarters", lambda t, s: {})
    monkeypatch.setattr(service, "current_close", lambda s: value(date(2026, 12, 24)))
    monkeypatch.setattr(service, "build_payload_and_pack", build)
    old = {"as_of": "2026-12-24", "model": service.S.MODEL_VERSION, "today_inputs": {"usdinr_source": service.FINLIT_FX}, "history": []}
    try:
        await service.save_page(clean, SYM, old, {})
        await service.refresh_stress(clean, object(), max_minutes=1)
        await service.refresh_stress(clean, object(), max_minutes=1)
        assert built == [SYM]
    finally:
        async with clean.pool.acquire() as conn:
            await conn.execute("DELETE FROM stress_pages WHERE symbol = $1", SYM)
