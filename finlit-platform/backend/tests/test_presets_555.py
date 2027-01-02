"""Task #555 (developer pack advanced-screener v6): the new Sectors screen "Strong stocks in healthy sectors" and its readings (presets/modellists.py, a port of
the pack's reference/app/model_lists.py and its tests), the broad market line, and two fields on every row of every list: Prism change (with the one
"big change" rule) and the other lists the company is on ("Also on")."""
import json
import random
from datetime import date, timedelta

import pytest

from test_integration import store  # noqa: F401  (fixture)
from finlit.presets import api, engine, modellists as M, service
from finlit.presets.registry import BANNED_WORDS, BY_ID, SHARP_FALL, SHARP_RISE, STD_SECTOR
from finlit.screener.data import Table

DAY = date(2026, 12, 4)
SH = "sector-strong-healthy"
# the reference test's three groups (Steel rising, Pharma flat, Banks falling), each with its Sector Rotation rank; Banks stands 27 of 37, in the bottom 30%,
# as Consumer Durables did on 4 Dec 2026 (SPEC B4.3)
GROUPS = (("Steel", "steel", 0.003, 3), ("Pharma", "pharma", 0.0, 20), ("Banks", "banks", -0.002, 27))


def sessions(n, end=DAY):
    out, d = [], end
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d -= timedelta(days=1)
    return out[::-1]


def universe(n_days=330, per=10, seed=7):
    """{symbol: series} and {symbol: sector fields}: the reference test's universe (a random walk per stock, 1% above for the high, 5 lakh shares a day)."""
    rng, t = random.Random(seed), sessions(n_days)
    series, sector = {}, {}
    for name, slug, drift, rank in GROUPS:
        for i in range(per):
            sym, c, x = f"{name[:2].upper()}{i}", [], 100.0
            for _ in t:
                x *= 2.718281828459045 ** rng.gauss(drift, 0.015)
                c.append(x)
            series[sym] = {"t": list(t), "h": [v * 1.01 for v in c], "c": c, "v": [500000.0] * n_days, "exch": "NSE"}
            sector[sym] = {"sr_industry": name, "sr_slug": slug, "sr_rank": float(rank), "sr_ranked": 37.0}
    return series, sector


NIFTY500_6M = 4.0
# task #659 (RULE-CHANGES 6): Steel rising together on Sector Pulse, Pharma pulling ahead on Rotation (Ahead and gaining), Banks neither
HEALTHY = {"Steel": {"sr_up": 1.0, "sr_ag": 0.0}, "Pharma": {"sr_up": 0.0, "sr_ag": 1.0}, "Banks": {"sr_up": 0.0, "sr_ag": 0.0}}
GROUP_OF = {"ST": "Steel", "PH": "Pharma", "BA": "Banks"}


def healthy(sym):
    """The sector reading a company of the reference universe gets, with its technical views (every one in an uptrend here)."""
    return {"prism_st": "Uptrend", "prism_lt": "Strong uptrend", "sr_industry": GROUP_OF[sym[:2]], **HEALTHY[GROUP_OF[sym[:2]]]}


def passes(f, sym):
    """The task #659 rule: counted, an uptrend on both views (every company here has), ahead of the Nifty 500 over 6 months, within 15% of the high, a healthy industry."""
    return (f["sh_counted"] == 1 and f["r126"] is not None and f["r126"] > NIFTY500_6M and f["sh_from_high"] is not None and f["sh_from_high"] <= 15
            and GROUP_OF[sym[:2]] in ("Steel", "Pharma"))


def frame(by, mcap=500.0, index=NIFTY500_6M):
    """A frame whose companies carry the readings (as build_frame puts them on), every one below the Rs 1,000 Cr floor of the other lists."""
    rows = [{"symbol": s, "name": s.title(), "sector": "S", "industry": "I", "band": "mixed", "metrics": json.dumps({"market_cap": mcap})} for s in by]
    pz = {s: {**healthy(s), **f} for s, f in by.items()}
    fr = engine.Frame(Table(rows, {}, {}, None), pz, DAY)
    fr.sector_dates = {"sectors": DAY.isoformat(), "rotation": DAY.isoformat()}
    fr.nifty500_6m, fr.nifty500_day = index, DAY.isoformat()
    return fr


def syms(body):
    return [r["symbol"] for r in body.get("exportRows") or body["rows"]]


# ---------------------------------------------------------------------------------------------------------------- the readings (reference tests, ported)
def test_counted_stocks_and_the_readings_of_one_stock():
    series, sector = universe()
    by = M.build(series, sector, DAY)
    assert sum(f["sh_counted"] for f in by.values()) == 30                     # the reference's "liquid == 30"
    f = by["ST0"]
    c, h = series["ST0"]["c"], series["ST0"]["h"]
    assert f["sh_sessions"] == 330 and abs(f["sh_sma50"] - sum(c[-50:]) / 50) < 1e-3 and abs(f["sh_sma200"] - sum(c[-200:]) / 200) < 1e-3
    assert abs(f["sh_hi252"] - max(h[-252:])) < 1e-3 and abs(f["r126"] - (c[-1] / c[-127] - 1) * 100) < 1e-3 and abs(f["r63"] - (c[-1] / c[-64] - 1) * 100) < 1e-3
    assert abs(f["sh_tv20_cr"] - sum(c[i] * 500000 for i in range(-20, 0)) / 20 / 1e7) < 1e-3


def test_thin_cheap_short_and_bse_stocks_are_not_counted():
    series, sector = universe()
    series["ST0"]["v"] = [10.0] * 330                                           # tiny value traded
    series["ST1"]["c"] = [29.5] * 330                                            # priced under Rs 30 (and trading Rs 1.5 Cr a day)
    series["ST1"]["v"] = [600000.0] * 330
    for k in ("t", "h", "c", "v"):
        series["ST2"][k] = series["ST2"][k][-200:]                              # 200 sessions of prices
    series["ST3"]["exch"] = "BSE"                                               # not NSE
    by = M.build(series, sector, DAY)
    assert [s for s in ("ST0", "ST1", "ST2", "ST3") if by[s]["sh_counted"] == 1] == [] and sum(f["sh_counted"] for f in by.values()) == 26
    assert by["ST2"]["sh_hi252"] is None and by["ST2"]["sh_sma200"] is not None


def test_no_bar_after_the_list_day_is_read():
    series, sector = universe()
    later = {s: {**x, "t": x["t"] + ["2026-12-07"], "h": x["h"] + [1e9], "c": x["c"] + [1e9], "v": x["v"] + [1.0]} for s, x in series.items()}
    assert M.build(later, sector, DAY) == M.build(series, sector, DAY)


def test_quarters_inside_a_group_need_eight_stocks():
    assert M.quarters({f"S{i}": float(i) for i in range(7)}) == {}
    q = M.quarters({f"S{i}": float(i) for i in range(8)})
    assert [q[f"S{i}"] for i in range(7, -1, -1)] == [1, 1, 2, 2, 3, 3, 4, 4]
    q = M.quarters({**{f"S{i}": float(i) for i in range(8)}, "T": 7.0})          # a tie shares its average rank
    assert q["T"] == q["S7"] == 1


def test_market_line_is_the_median_3_month_return_of_the_counted_stocks():
    by = {f"S{i}": {"sh_counted": 1.0, "r63": float(v)} for i, v in enumerate((-10, -2, 4, 9))} | {"X": {"sh_counted": 0.0, "r63": 50.0}}
    assert M.market_line(by, "2026-12-04") == {"median63": 1.0, "line": 5.0, "strong": False, "asOf": "2026-12-04", "counted": 4}
    assert M.market_line({"A": {"sh_counted": 1.0, "r63": 5.0}}, None)["strong"] is False                 # at +5.0: weak
    assert M.market_line({"A": {"sh_counted": 1.0, "r63": 5.01}}, None)["strong"] is True
    assert M.market_line({"A": {"sh_counted": 0.0, "r63": 9.0}}, None) is None


def test_stale_sector_reading():
    assert M.stale(None, DAY) and M.stale("2026-12-03", DAY) and not M.stale("2026-12-04", DAY) and not M.stale("2026-12-05", DAY)


# ---------------------------------------------------------------------------------------------------------------- the screen
def test_the_screen_passes_by_the_rules_and_orders_by_6_month_return():
    series, sector = universe(per=20, seed=11)
    by = M.build(series, sector, DAY)
    want = sorted([s for s, f in by.items() if passes(f, s)], key=lambda s: -by[s]["r126"])
    body = engine.run(frame(by), BY_ID[SH])
    got = syms(body)
    assert got == want and len(got) >= 10 and body["count"] == len(want)          # no Rs 1,000 Cr floor: every company here is Rs 500 Cr
    assert not [s for s in got if s.startswith("BA")]                              # Banks is neither rising together nor pulling ahead
    assert body["nifty500_6m"] == NIFTY500_6M and body["dataDates"]["nifty500"] == DAY.isoformat()
    # the views: a company with one view not in an uptrend leaves the list; without the Nifty 500 6-month return nobody passes and the page says why
    fr = frame(by)
    fr.pz[fr.symbols.index(want[0])]["prism_st"] = "Sideways"
    assert syms(engine.run(fr, BY_ID[SH])) == want[1:]
    empty = engine.run(frame(by, index=None), BY_ID[SH])
    assert empty["count"] == 0 and empty["waiting"]
    r6 = [r["r126"] for r in body["rows"]]
    assert r6 == sorted(r6, reverse=True)
    top = engine.run(frame(by), BY_ID[SH], ["top-10"])
    assert syms(top) == want[:10] and top["count"] == 10 and "Only the 10 companies with the highest 6-month return." in top["howItWorks"]


def test_a_company_without_a_sector_reading_cannot_pass_and_quarters_need_eight_stocks():
    series, sector = universe(per=20, seed=11)
    by = M.build(series, sector, DAY)
    fr = frame(by)
    for i, s in enumerate(fr.symbols):
        if s.startswith("ST"):
            fr.pz[i].pop("sr_up")                       # no Sector Pulse reading for Steel: it is not guessed, so its companies cannot pass
    got = syms(engine.run(fr, BY_ID[SH]))
    assert got and not [s for s in got if s.startswith("ST")]
    series, sector = universe(per=7, seed=11)                                       # 7 counted stocks a group: no quarter
    assert all(f["sh_q6"] is None for f in M.build(series, sector, DAY).values())


def test_the_screen_columns_words_and_card():
    p = BY_ID[SH]
    assert p.group == "sectors" and p.added == "2026-12-07" and p.fresh_sectors and not p.floor and [c.id for c in p.chips] == ["top-10"] and not p.chips[0].default
    assert p.name == "Strong stocks in healthy sectors" and p.card_text.startswith('"Strong" here means price strength, not the Prism Fundamental score.') and len(p.how_it_works) >= 4
    assert p.about[0].startswith("Stocks in an uptrend on both views") and len(p.about[1]) == 3
    text = " ".join([p.name, p.card_text, p.about[0], *p.about[1], *p.how_it_works]).lower()
    for w in BANNED_WORDS + ("target", "recommended", "buy", "sell"):
        assert f" {w} " not in f" {text} ", w
    series, sector = universe(per=20, seed=11)
    body = engine.run(frame(M.build(series, sector, DAY)), p)
    cols = {c["key"]: c for c in body["columns"]}
    assert cols["r126"]["label"] == "6 months" and cols["r126"]["format"] == "pct" and cols["sr_rank"]["label"] == "Industry rank"    # task #659: own columns
    assert body["ownSector"] == ["sr_pulse"] and {k for k, *_ in STD_SECTOR} <= set(cols) and p.meta["keyCol"] == "r126"
    assert "ownSector" not in engine.run(frame(M.build(series, sector, DAY)), BY_ID["sector-leaders-leading"])
    assert api._is_new(p, date(2026, 12, 7)) and api._is_new(p, date(2026, 12, 21)) and not api._is_new(p, date(2026, 12, 22))


# ---------------------------------------------------------------------------------------------------------------- Prism change on every row
def test_prism_big_is_one_rule_with_the_rating_lists_thresholds():
    assert (SHARP_RISE, SHARP_FALL) == (8, 10)
    assert f">= {SHARP_RISE}" in BY_ID["rating-upgrades"].derived[0][0] and f"<= -{SHARP_FALL}" in BY_ID["rating-downgrades"].derived[0][0]
    big = engine.prism_big
    assert big({}) is None and big({"prism_change": None}) is None
    assert big({"prism_change": 2.0, "prism_band_up": 0.0, "prism_band_down": 0.0}) == 0.0                # "No big change"
    assert big({"prism_change": 2.0, "prism_band_up": 1.0}) == 1.0 and big({"prism_change": -1.0, "prism_band_down": 1.0}) == 1.0
    assert big({"prism_change": 8.0}) == 1.0 and big({"prism_change": 7.9}) == 0.0 and big({"prism_change": -10.0}) == 1.0 and big({"prism_change": -9.9}) == 0.0


def test_every_row_carries_the_prism_move():
    series, sector = universe(per=20, seed=11)
    by = M.build(series, sector, DAY)
    for s, f in by.items():
        f.update({"prism_final": 70.0, "prism_status": "RATED", "prism_before": 80.0, "prism_before_rating": "Strong", "prism_before_day": "2026-11-04",
                  "prism_change": -10.0, "prism_band_up": 0.0, "prism_band_down": 1.0})
    r = engine.run(frame(by), BY_ID[SH])["rows"][0]
    assert {k: r[k] for k in ("prism_before", "prism_before_rating", "prism_before_day", "prism_change", "prism_big")} == {
        "prism_before": 80.0, "prism_before_rating": "Strong", "prism_before_day": "2026-11-04", "prism_change": -10.0, "prism_big": 1.0}


# ---------------------------------------------------------------------------------------------------------------- Also on
def test_also_on_lists_today_in_registry_order_without_this_list_or_top_gainers():
    lists = [(BY_ID["rating-downgrades"], {"exportRows": [{"symbol": "A"}]}), (BY_ID["highest-rated-large"], {"exportRows": [{"symbol": "A"}, {"symbol": "B"}]}),
             (BY_ID["sector-themes"], {"rows": [{"symbol": "A"}]}), (BY_ID["gainers-day"], {"rows": [{"symbol": "A"}]}), (BY_ID[SH], {"rows": [{"symbol": "A"}]})]
    m = service.also_on_map(lists)
    assert m == {"A": ["highest-rated-large", "rating-downgrades", SH], "B": ["highest-rated-large"]}       # theme views and Top gainers are not counted
    rows = [{"symbol": "A"}, {"symbol": "B"}, {"symbol": "C"}]
    api.with_also_on(rows, "highest-rated-large", {"asOf": "2026-12-04", "by": {**m, "C": ["gainers-week"]}})
    assert [r["also_on"] for r in rows] == [["rating-downgrades", SH], [], []]
    rows = [{"symbol": "A"}]
    api.with_also_on(rows, SH, None)                                                 # no night has kept the map yet: no figure
    assert "also_on" not in rows[0]


# ---------------------------------------------------------------------------------------------------------------- the nightly job (Postgres and Redis)
@pytest.mark.integration
async def test_the_night_keeps_a_list_built_on_an_old_sector_reading_and_serves_the_market_line_and_also_on(store, monkeypatch):  # noqa: F811
    from finlit.presets import sectorread
    from finlit.screener import data
    series, sector = universe(per=20, seed=11)
    by = M.build(series, sector, DAY)
    rows = [{"symbol": s, "name": s.title(), "sector": "S", "industry": "I", "band": "mixed", "metrics": json.dumps({"market_cap": 500.0})} for s in by]
    data._table = Table(rows, {}, {})

    async def fields(store, symbols, as_of, sector_by, sectors_day, persist, why=None):
        return {s: {**healthy(s), **f} for s, f in by.items()}

    async def index(store, fr):          # task #659: the Nifty 500's 6-month return of the list's day
        fr.nifty500_6m, fr.nifty500_day = NIFTY500_6M, fr.as_of.isoformat()
    monkeypatch.setattr(service, "_model_fields", fields)
    monkeypatch.setattr(service, "set_index_return", index)
    try:
        async with store.pool.acquire() as conn:
            await conn.execute("TRUNCATE preset_results, preset_usage, preset_scores, preset_meta, industry_breadth_daily, industry_clean, theme_tags")
        monkeypatch.setattr(sectorread, "load", lambda rel=None: None)              # no sector reading: older than any price date
        first = await service.refresh_presets(store)
        assert first["heldStale"] == [] and first["sectorsAsOf"] is None            # nothing kept yet: built on what there is, and said in the log
        kept = await service.read_cached(store, SH, engine.NO_CHIPS)
        assert kept is not None and syms(kept)
        assert await service.read_kept(store, "market_line") == M.market_line(by, first["asOf"])
        also = await service.read_kept(store, "also_on")
        assert also["asOf"] == first["asOf"] and all(SH in also["by"][s] for s in syms(kept))
        # the next night the reading is still old: the last list stays as it was, with its date
        await service.store_result(store, BY_ID[SH], {**kept, "asOf": "2026-12-01", "chips": []})
        second = await service.refresh_presets(store)
        assert second["heldStale"] == [SH] and (await service.read_cached(store, SH, engine.NO_CHIPS))["asOf"] == "2026-12-01"
        # a reading as new as the prices: built again
        monkeypatch.setattr(sectorread, "load", lambda rel=None: {"date": second["asOf"], "rotationDate": second["asOf"], "by": {}})
        third = await service.refresh_presets(store)
        assert third["heldStale"] == [] and (await service.read_cached(store, SH, engine.NO_CHIPS))["asOf"] == third["asOf"]
    finally:
        data.reset()


@pytest.mark.integration
async def test_readings_from_the_exchange_candles(store):  # noqa: F811
    series, sector = universe(per=2, seed=3)
    syms_ = list(series)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM daily_candles WHERE symbol = ANY($1::text[])", syms_)
        await conn.executemany("INSERT INTO daily_candles (symbol, day, open, high, low, close, volume, exch) VALUES ($1,$2,$3,$4,$5,$6,$7,'NSE')",
                               [(s, date.fromisoformat(t), x["c"][k], x["h"][k], x["c"][k], x["c"][k], int(x["v"][k]), ) for s, x in series.items() for k, t in enumerate(x["t"])])
    try:
        got = await M.load(store, syms_, DAY, sector)
        want = M.build(series, sector, DAY)                                         # READ_DAYS of candles is about 300 sessions: more than every reading needs
        assert set(got) == set(syms_)
        for s, w in want.items():
            assert 260 <= got[s]["sh_sessions"] < w["sh_sessions"]
            for k in ("r126", "r63", "sh_sma50", "sh_sma200", "sh_hi252", "sh_tv20_cr", "sh_counted", "sh_q6", "sh_rp"):
                assert (got[s][k] is None and w[k] is None) or abs(got[s][k] - w[k]) < 1e-2, (s, k)
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM daily_candles WHERE symbol = ANY($1::text[])", syms_)

