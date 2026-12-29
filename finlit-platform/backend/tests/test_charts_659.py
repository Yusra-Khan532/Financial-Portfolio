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


def test_the_two_splits_that_read_as_a_crash_on_28_dec_2026():
    """Task #942: the stored days before the nightly overlap kept the old price. Exchange closes: VGL 52.81 on 26 Nov (21.12 on today's shares), Kapston 691.90 on 9 Dec (138.38)."""
    for sym, t, c, first in (("VGL", ["2026-11-18", "2026-11-19", "2026-11-25", "2026-11-26", "2026-11-27"], [55.0, 56.03, 21.61, 21.12, 21.07], [22.0, 22.41]),
                             ("KAPSTON", ["2026-12-02", "2026-12-03", "2026-12-08", "2026-12-09", "2026-12-10"], [600.0, 602.55, 134.16, 138.38, 152.15], [120.0, 120.51])):
        s = {"t": t, "o": list(c), "h": list(c), "l": list(c), "c": list(c), "v": [100] * 5}
        assert candles.falls(t, c)
        a = candles.adjust(sym, s)
        assert a["c"] == first + c[2:] and not candles.falls(a["t"], a["c"]) and candles.adjust(sym, a) == a
        assert a["v"] == [int(100 * candles.ACTIONS[sym][0][1])] * 2 + [100] * 3 and s["c"] == c


def test_a_split_settled_from_a_filing_puts_the_chart_right_too(monkeypatch):
    """Task #942: one row in settled_shares (its day, its factor) serves the market value and the chart; a row without a bonus or split changes nothing."""
    from finlit import settled_shares as S
    for sym in S.NEW_PER_OLD:
        assert [a[1] for a in candles.actions_of(sym)] == [float(S.NEW_PER_OLD[sym])], sym       # once, also for the two that stand on both lists
    assert candles.actions_of("EVONILE") == candles.actions_of("MITSU") == candles.actions_of("RELIANCE") == []
    monkeypatch.setitem(S.ROWS, "ZZNEW", S.Settled(full=30_000_000, ex=date(2026, 12, 18), what="bonus", day=date(2026, 12, 21), until=date(2099, 1, 1), link="https://example.com/x.pdf"))
    monkeypatch.setitem(S.NEW_PER_OLD, "ZZNEW", 1.5)
    s = {"t": ["2026-12-16", "2026-12-17", "2026-12-18"], "o": [150.0, 153.0, 101.0], "h": [150.0, 153.0, 101.0], "l": [150.0, 153.0, 101.0], "c": [150.0, 153.0, 101.0], "v": [10, 10, 15]}
    assert candles.adjust("ZZNEW", s)["c"] == [100.0, 102.0, 101.0]                               # a 1:2 bonus, a fall of a third: too small for the 40% check
    assert candles.unadjusted_after("ZZNEW", s["t"], s["c"], date(2026, 1, 1)) == []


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
