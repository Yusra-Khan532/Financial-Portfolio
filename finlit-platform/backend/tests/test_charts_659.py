"""Task #659, faults 5 and 6: the chart wall falls back to the exchange candles; recorded bonuses and splits are put on today's footing; one-day falls
of more than 40% are flagged; the provider moving its history reloads it."""
import asyncio
from datetime import date

from finlit import candles
from finlit.presets import patterns


def _series(closes, start=1):
    t = [f"2026-11-{d:02d}" for d in range(start, start + len(closes))]
    return {"t": t, "o": list(closes), "h": [c * 1.01 for c in closes], "l": [c * 0.99 for c in closes], "c": list(closes), "v": [100] * len(closes)}


def test_techm_bonus_adjusted():
    t = ["2026-11-26", "2026-11-27", "2026-11-30", "2026-12-01"]
    s = {"t": t, "o": [1750.0, 1746.2, 888.75, 890.0], "h": [1760.0, 1750.0, 895.0, 895.0], "l": [1740.0, 1740.0, 880.0, 885.0],
         "c": [1750.0, 1746.2, 888.75, 890.0], "v": [10, 10, 20, 20]}
    a = candles.adjust("TECHM", s)
    assert a["c"] == [875.0, 873.1, 888.75, 890.0] and a["v"] == [20, 20, 20, 20]
    assert s["c"][0] == 1750.0                      # the input is not changed
    assert not candles.falls(a["t"], a["c"])


def test_spal_split_adjusted_and_already_adjusted_left_alone():
    t = ["2026-12-04", "2026-12-07", "2026-12-08"]
    s = {"t": t, "o": [964.7, 199.24, 200.0], "h": [970.0, 201.0, 202.0], "l": [960.0, 198.0, 199.0], "c": [964.7, 199.24, 200.0], "v": [1, 5, 5]}
    a = candles.adjust("SPAL", s)
    assert a["c"][0] == 192.94 and a["c"][1:] == [199.24, 200.0]
    assert candles.adjust("SPAL", a) == a           # a second pass finds no fall: nothing moves twice
    assert candles.adjust("INFY", s) is s           # no recorded action: never guessed


def test_fall_far_from_the_date_or_wrong_ratio_not_adjusted():
    t = ["2026-06-01", "2026-06-02"]
    s = {"t": t, "o": [100.0, 50.0], "h": [100.0, 50.0], "l": [100.0, 50.0], "c": [100.0, 50.0], "v": [1, 1]}
    assert candles.adjust("TECHM", s)["c"] == [100.0, 50.0]
    t = ["2026-11-27", "2026-11-30"]
    s = {"t": t, "o": [100.0, 30.0], "h": [100.0, 30.0], "l": [100.0, 30.0], "c": [100.0, 30.0], "v": [1, 1]}
    assert candles.adjust("TECHM", s)["c"] == [100.0, 30.0]
    assert candles.falls(t, s["c"]) == [("2026-11-27", 100.0, "2026-11-30", 30.0)]


def test_adjust_rows_shape():
    rows = [{"day": date(2026, 11, 27), "open": 1746.2, "high": 1750.0, "low": 1740.0, "close": 1746.2, "volume": 10, "exch": "NSE"},
            {"day": date(2026, 11, 30), "open": 888.75, "high": 890.0, "low": 880.0, "close": 888.75, "volume": 20, "exch": "NSE"}]
    out = candles.adjust_rows("TECHM", rows)
    assert out[0]["close"] == 873.1 and out[0]["exch"] == "NSE" and out[1] is rows[1] or out[1] == rows[1]


def test_overlap_moved():
    had = {date(2026, 11, 26): 1750.0, date(2026, 11, 27): 1746.2}
    moved = [{"day": date(2026, 11, 26), "close": 875.0}, {"day": date(2026, 11, 27), "close": 873.1}]
    same = [{"day": date(2026, 11, 26), "close": 1750.5}, {"day": date(2026, 11, 27), "close": 1746.2}]
    assert candles.overlap_moved(had, moved) and not candles.overlap_moved(had, same)
    assert not candles.overlap_moved(had, moved[:1])          # one day is not enough to reload a history


def test_fill_charts_fetches_only_chartless(monkeypatch):
    async def bulk(store, syms, days):
        return {"HAS": {"t": ["2026-12-16", "2026-12-17"]}}

    async def series(store, sym):
        return {"t": ["a", "b"]} if sym == "KEPT" else {}

    saved = []

    async def save(redis, sym, rows):
        saved.append(sym)
        return True

    monkeypatch.setattr(candles, "bulk", bulk)
    monkeypatch.setattr(patterns.candles_mod, "series", series)
    monkeypatch.setattr(patterns.candles_mod, "save", save)

    async def fetch(sym):
        return {"stock": {"candles": [["2026-12-17", 1, 1, 1, 1, 1]]}}

    store = type("S", (), {"redis": object()})()
    out = asyncio.run(patterns.fill_charts(store, None, ["HAS", "KEPT", "NONE", "NONE"], fetch=fetch))
    assert out == {"chartsMissing": 1, "chartsFilled": 1, "chartsNotFilled": 0} and saved == ["NONE"]
