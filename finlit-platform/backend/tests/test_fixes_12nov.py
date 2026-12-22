"""Task 64, the fixes of 12 Nov 2026: the lender cut-off, the plain order notes, the themes on NSE industries, the candle-coverage rule of the pattern job."""
import asyncio
import json
from datetime import date

from finlit.presets import engine, patterns, themes
from finlit.presets.registry import BY_ID


def test_lender_on_the_cut_off_passes_and_the_rule_matches_the_equivalent_value():
    others = sorted(list(range(20, 80)) * 1)           # 60 other companies, Quality 20 to 79
    lend = sorted([30, 35, 38, 40, 42, 45, 50, 52, 55, 58, 60, 62])
    for minimum in (20, 33.5, 50, 58, 71, 79, 80):
        cut = engine.lender_cut(others, lend, minimum)
        for v in lend:
            assert (engine.lender_equivalent(others, lend, v) >= minimum) == (v >= cut), (minimum, v, cut)
    cut = engine.lender_cut(others, lend, 50)
    assert cut in lend and engine.lender_equivalent(others, lend, cut) >= 50       # at or above: a lender exactly on the cut-off is in


def test_order_notes_are_plain_and_name_no_model_detail():
    assert "basic-top-large" not in BY_ID                     # task #283: the Basic tab's lists, ordered by the retired FinLit IQ, are gone
    assert engine.rank_order_note(BY_ID["highest-rated-large"]).startswith("Ordered by rank score, FinLit's screen score")   # task #659 fault 54
    assert engine.rank_order_note(BY_ID["setup-pre-breakout"]) is None and engine.rank_order_note(BY_ID["emerging-tech"]) is None


def test_chip_texts_carry_no_cut_offs_or_counts():
    chips = {c.id: c.description for p in BY_ID.values() for c in p.chips}
    assert chips["fast-growers"] == "Asks for stronger growth and profitability."
    assert chips["turning-up"].startswith("Keeps only names where the short-term technical view is no longer negative")
    assert "5 to 7" not in chips["small-groups"] and chips["small-groups"].startswith("Also lists smaller groups")


def test_themes_group_by_the_nse_industry_and_keep_their_own_history_key():
    class T:
        symbols = ["A", "B", "C"]
    f = themes.by_nse_industry(T(), {"A": "Banks", "B": "Banks"})
    assert [f(0), f(1), f(2)] == ["Banks", "Banks", None]           # a company with no NSE industry stays out of theme status
    assert themes.KEY_PREFIX == "nse:"


class _Store:
    def __init__(self, ends):
        self.ends = ends

    async def get_section(self, sym, basis, section):
        t = [f"2026-09-{d:02d}" for d in range(1, 26)] + [self.ends[sym]]
        return json.dumps({"series": {"t": t}}), None


class _Table:
    def __init__(self, syms):
        self.symbols = syms
        self.cols = {"market_cap": [5000.0] * len(syms)}
        self.full = [True] * len(syms)


def test_candle_coverage_counts_fresh_companies_and_drops_suspended_ones():
    day = date(2026, 11, 11)
    ends = {f"S{i}": "2026-11-11" for i in range(98)}
    ends.update({"OLD1": "2026-11-09", "OLD2": "2026-11-09", "GONE": "2026-05-12"})        # two are behind, one is suspended since May
    cov = asyncio.run(patterns.candle_coverage(_Store(ends), _Table(list(ends)), day))
    assert cov["fresh"] == 98 and cov["universe"] == 100 and cov["suspended"] == 1 and cov["ratio"] == 0.98


def test_the_pattern_job_waits_for_candles_then_gives_up_with_the_last_coverage():
    day = date(2026, 11, 11)
    ends = {f"S{i}": "2026-11-09" for i in range(50)}
    slept = []

    async def nap(s):
        slept.append(s)

    got = asyncio.run(patterns.wait_for_candles(_Store(ends), _Table(list(ends)), day, max_wait_s=360, step_s=120, sleep=nap))
    assert got["ratio"] == 0.0 and slept == [120, 120, 120] and got["waited"] == 360
    ends = {f"S{i}": "2026-11-11" for i in range(50)}
    ok = asyncio.run(patterns.wait_for_candles(_Store(ends), _Table(list(ends)), day, sleep=nap))
    assert ok["ratio"] == 1.0 and ok["waited"] == 0


class _Redis:
    def __init__(self):
        self.kv = {}

    async def set(self, k, v, ex=None):
        self.kv[k] = v

    async def get(self, k):
        return self.kv.get(k)


class _StoreDhan(_Store):
    def __init__(self, ends):
        super().__init__(ends)
        self.redis = _Redis()


def _rows(last_day: str, n: int = 40):
    from datetime import timedelta
    end = date.fromisoformat(last_day)
    days = sorted((end - timedelta(days=i)).isoformat() for i in range(n))
    return [[d, 100.0 + i, 101.0 + i, 99.0 + i, 100.5 + i, 1000 + i] for i, d in enumerate(days)]


def test_the_technicals_candles_are_kept_whole_and_only_when_usable():
    from finlit.presets import candles
    raw = candles.pack(_rows("2026-11-11", 400))
    back = candles.unpack(raw)
    assert len(back["t"]) == candles.KEEP_SESSIONS and back["t"][-1] == "2026-11-11" and set(back) == {"t", "o", "h", "l", "c", "v"}
    assert candles.pack(_rows("2026-11-11", 10)) is None                                        # too short to scan
    assert candles.pack(list(reversed(_rows("2026-11-11", 40)))) is None                       # out of order: never stored
    st = _StoreDhan({"AAA": "2026-11-09"})
    assert asyncio.run(candles.save(st.redis, "AAA", _rows("2026-11-11"))) is True


def test_the_scans_use_the_fresher_dhan_candles_so_a_lagging_report_is_not_left_out():
    """Task #64, C6: on the live site three in four scanned companies had stored prices two sessions behind, the 98% gate held every night and the screens kept an
    old run with 976 companies left out. The technicals job's fresh candles now count."""
    from finlit.presets import candles
    day = date(2026, 11, 11)
    ends = {f"S{i}": "2026-11-09" for i in range(10)}
    st = _StoreDhan(ends)
    assert asyncio.run(patterns.candle_coverage(st, _Table(list(ends)), day))["ratio"] == 0.0      # the stored prices alone: all behind
    for s in ends:
        asyncio.run(candles.save(st.redis, s, _rows("2026-11-11")))
    assert asyncio.run(patterns.candle_coverage(st, _Table(list(ends)), day))["ratio"] == 1.0      # the Dhan candles reach the close
    asyncio.run(candles.save(st.redis, "S0", _rows("2026-11-05")))                              # an older Dhan copy never replaces a newer stored series
    assert asyncio.run(candles.series(st, "S0"))["t"][-1] == "2026-11-09"
    assert asyncio.run(candles.series(_Store({"X": "2026-11-11"}), "X"))["t"][-1] == "2026-11-11"   # no Redis at all: the stored prices


class _TargetRedis:
    def __init__(self, data=None):
        self.data = dict(data or {})

    async def get(self, key):
        return self.data.get(key)


class _StoreTarget(_Store):
    def __init__(self, ends, redis):
        super().__init__(ends)
        self.redis = redis


def test_the_pattern_scans_wait_for_the_session_dhan_has_not_the_calendar_day():
    """13 Nov 2026, the founder's log: at 23:16 IST Dhan's newest session was still 12 Nov (the technicals job worked to 12 Nov), but the pattern scans demanded the
    13 Nov candle, found it for 232 of 1275 companies (18%), held every run back and the presets job failed four times in a row."""
    from datetime import timedelta
    from finlit.presets import service
    from finlit.prism_candles import expected_session
    from finlit.prism_technical import IST, TARGET_KEY
    from datetime import datetime as _dt
    expected = expected_session(_dt.now(IST))
    behind = expected - timedelta(days=1)
    ends = {f"S{i}": behind.isoformat() for i in range(18)} | {f"N{i}": expected.isoformat() for i in range(4)}   # most end on the session before
    found = _TargetRedis({TARGET_KEY: json.dumps({"expected": expected.isoformat(), "target": behind.isoformat(), "at": 0})})
    day = asyncio.run(service.candle_day(_StoreTarget(ends, found), expected))
    assert day == behind
    assert asyncio.run(patterns.candle_coverage(_Store(ends), _Table(list(ends)), day))["ratio"] == 1.0          # every company reaches that close: the scans run
    assert asyncio.run(patterns.candle_coverage(_Store(ends), _Table(list(ends)), expected))["ratio"] < 0.98     # the old rule: held back
    assert asyncio.run(service.candle_day(_StoreTarget(ends, _TargetRedis()), expected)) == expected                  # no run found yet today: the calendar day, as before
    class _Broken:
        async def get(self, key):
            raise ConnectionError
    assert asyncio.run(service.candle_day(_StoreTarget(ends, _Broken()), expected)) == expected                # Redis not readable: never stops the job


class _DailyPool:
    """A pool whose price_daily holds the given sessions for every symbol."""
    def __init__(self, days):
        self.days = days

    def acquire(self):
        days = self.days

        class _C:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            async def fetch(self, sql, sym, after, limit):
                from decimal import Decimal
                return [{"day": d, "open": Decimal("10.5"), "high": Decimal("11"), "low": Decimal("10"), "close": Decimal(str(c)), "volume": 1000}
                        for d, c in days if d > after][:limit]
        return _C()


def test_the_scans_add_the_nightly_closes_after_the_last_stored_bar():
    """14 Nov 2026 (the founder's job_runs table): 818 of 1301, then 1274 of 1390, companies had the 13 Nov close, so the pattern scans were held back.
    Companies without a Prism report have no Dhan candles; their stored prices only move when the report is rebuilt. The nightly closes now count."""
    from finlit.presets import candles
    day = date(2026, 11, 13)

    class St(_Store):
        def __init__(self, ends):
            super().__init__(ends)
            self.redis = None
            self.pool = _DailyPool([(date(2026, 11, 12), 101.0), (date(2026, 11, 13), 102.5)])
    ends = {f"S{i}": "2026-11-11" for i in range(50)}
    st = St(ends)
    got = asyncio.run(candles.series(st, "S0"))
    assert got["t"][-2:] == ["2026-11-12", "2026-11-13"]
    full = asyncio.run(candles.with_daily_closes(st, "S0", {"t": ["2026-11-11"], "o": [1.0], "h": [1.0], "l": [1.0], "c": [100.0], "v": [5]}))
    assert full["c"] == [100.0, 101.0, 102.5] and full["t"][-1] == "2026-11-13" and full["o"][-1] == 10.5 and full["v"][-1] == 1000.0
    assert asyncio.run(patterns.candle_coverage(st, _Table(list(ends)), day))["ratio"] == 1.0          # every company reaches the 13 Nov close
    assert asyncio.run(patterns.candle_coverage(_Store(ends), _Table(list(ends)), day))["ratio"] == 0.0  # without the nightly closes: none (the old result)
    assert asyncio.run(candles.with_daily_closes(st, "S0", {})) == {}                                    # nothing to extend: unchanged


def test_the_presets_job_fetches_the_missing_candles_itself_so_the_scans_are_not_held():
    """14 Nov 2026: 1296 of 1400 scanned companies had the 13 Nov candle (92.6%, needs 98%), so the scans were held every run. The companies without a Prism report get
    no Dhan candles from the technicals job and waited for an ingest reload. The presets job now fetches them from Dhan before it waits."""
    day = date(2026, 11, 11)
    ends = {f"S{i}": "2026-11-11" for i in range(90)}
    ends.update({f"B{i}": "2026-11-09" for i in range(10)})          # ten companies behind
    ends["GONE"] = "2026-05-12"                                        # suspended since May: never fetched
    st = _StoreDhan(ends)
    asked = []

    async def fetch(sym):
        asked.append(sym)
        if sym == "B9":
            return None                                                  # Dhan has nothing for it: counted, not guessed
        if sym == "B8":
            return {"stock": {"candles": _rows("2026-11-10")}}           # Dhan is behind too: not counted as fetched
        return {"stock": {"candles": _rows("2026-11-11")}}

    assert asyncio.run(patterns.candle_coverage(st, _Table(list(ends)), day))["ratio"] == 0.9
    got = asyncio.run(patterns.top_up_candles(st, None, _Table(list(ends)), day, fetch=fetch))
    assert sorted(asked) == sorted(f"B{i}" for i in range(10))
    assert got == {"candlesBehind": 10, "candlesFetched": 8, "candlesNotFetched": 2}
    assert asyncio.run(patterns.candle_coverage(st, _Table(list(ends)), day))["ratio"] == 0.98     # the gate passes now


def test_the_candle_top_up_stops_at_its_time_budget_and_counts_what_is_left():
    day = date(2026, 11, 11)
    ends = {f"B{i}": "2026-11-09" for i in range(5)}
    st = _StoreDhan(ends)
    ticks = iter(range(0, 1000, 100))

    async def fetch(sym):
        return {"stock": {"candles": _rows("2026-11-11")}}

    got = asyncio.run(patterns.top_up_candles(st, None, _Table(list(ends)), day, budget_s=250, fetch=fetch, clock=lambda: next(ticks)))     # started at 0; asked at 100 and 200; 300 is past the budget
    assert got["candlesBehind"] == 5 and got["candlesFetched"] == 2 and got["candlesNotFetched"] == 3
    none = asyncio.run(patterns.top_up_candles(st, None, _Table(list(ends)), day))       # no Dhan settings: nothing fetched, the job waits as before
    assert none == {"candlesBehind": 3, "candlesFetched": 0, "candlesNotFetched": 3}


def test_a_recent_listing_gives_the_scans_its_candles_though_it_has_under_a_year():
    """14 Nov 2026, the job log: 102 scanned companies lacked the close, Dhan answered for them, but 101 series (32 to 244 sessions) were refused as 'too few
    sessions', the Prism view's year-long minimum. The scans need 25 sessions; every other check stays (here: a clean 40-session series)."""
    from datetime import timedelta
    from finlit import prism_candles as pc
    end = date(2026, 11, 13)
    days, d = [], end
    while len(days) < 40:
        if d.weekday() < 5:
            days.append(d)
        d -= timedelta(days=1)
    rows = [{"day": x, "open": 100.0 + i, "high": 102.0 + i, "low": 99.0 + i, "close": 101.0 + i, "volume": 1000} for i, x in enumerate(sorted(days))]
    assert pc.clean_reason(rows, end, pc.STOCK_MIN)[0] is None                       # the Prism view needs STOCK_MIN (50) sessions (task #247)
    got, why = pc.clean_reason(rows, end, pc.PATTERN_MIN)
    assert got is not None and len(got) == 40 and got[-1][0] == "2026-11-13", why
    bad = [dict(r) for r in rows]
    bad[20]["close"] = bad[19]["close"] * 3                                          # an impossible daily move is still refused
    bad[20]["high"] = bad[20]["close"]
    assert pc.clean_reason(bad, end, pc.PATTERN_MIN)[0] is None


def test_the_presets_top_up_uses_the_scans_own_fetch(monkeypatch):
    from finlit import prism_candles as pc
    day = date(2026, 11, 11)
    ends = {"YOUNG": "2026-11-09"}
    st = _StoreDhan(ends)
    asked = []

    async def fake(state, sym, now=None):
        asked.append((sym, state.settings))
        return _rows("2026-11-11", 40)
    monkeypatch.setattr(pc, "pattern_candles", fake)
    got = asyncio.run(patterns.top_up_candles(st, "settings", _Table(list(ends)), day))
    assert asked == [("YOUNG", "settings")] and got == {"candlesBehind": 1, "candlesFetched": 1, "candlesNotFetched": 0}


def test_the_scans_take_the_exchange_closes_first_then_the_providers():
    """27 Nov 2026: daily_candles held the 26 Nov official closes of 4,944 companies (eod-candles), but the scans extended the series only from price_daily,
    still on 25 Nov, so the 98% gate held them and the 12 chart-pattern screens stayed on 25 Nov while every other list said 26 Nov."""
    from finlit.presets import candles
    D = lambda d: date(2026, 11, d)  # noqa: E731

    class Pool:
        def acquire(self):
            class C:
                async def __aenter__(self):
                    return self

                async def __aexit__(self, *a):
                    return False

                async def fetch(self, sql, sym, after, limit):
                    table = {"daily_candles": [(D(25), 101.0, 900), (D(26), 103.0, 950)],          # the exchange's official closes
                             "price_daily": [(D(25), 999.0, 5), (D(26), 999.0, 5), (D(27), 104.0, 7)]}  # the provider: later, but only past what the exchange has
                    rows = table["daily_candles" if "daily_candles" in sql else "price_daily"]
                    return [{"day": d, "open": c, "high": c, "low": c, "close": c, "volume": v} for d, c, v in rows if d > after][:limit]
            return C()

    st = type("St", (), {"pool": Pool()})()
    out = asyncio.run(candles.with_daily_closes(st, "X", {"t": ["2026-11-24"], "o": [1.0], "h": [1.0], "l": [1.0], "c": [100.0], "v": [800]}))
    assert out["t"] == ["2026-11-24", "2026-11-25", "2026-11-26", "2026-11-27"]
    assert out["c"] == [100.0, 101.0, 103.0, 104.0] and out["v"][1:3] == [900, 950]      # 25 and 26 Nov from the exchange, never the provider's 999


def test_the_pattern_scans_take_the_day_the_official_closes_cover_not_only_dhans(monkeypatch):
    """3 Dec 2026: the official 3 Dec closes were in daily_candles at 16:42 IST and the lists were built on 3 Dec at 17:40, but Dhan's newest session (the
    technicals job's target) was still 2 Dec, so the 12 chart-pattern screens said 2 Dec beside every other list's 3 Dec (self-check C5 and C8)."""
    from finlit import prism_technical
    from finlit.presets import service
    from finlit.prism_technical import TARGET_KEY
    # the clock is the evening of 3 Dec, as in the case above: on the real clock, from 4 Dec's close the stored "expected 3 Dec" no longer counts and the test failed
    monkeypatch.setattr(prism_technical, "expected_session", lambda now=None: date(2026, 12, 3))
    d2, d3 = date(2026, 12, 2), date(2026, 12, 3)

    class Pool:
        def __init__(self, counts):
            self.counts = counts

        def acquire(self):
            counts = self.counts

            class C:
                async def __aenter__(self):
                    return self

                async def __aexit__(self, *a):
                    return False

                async def fetch(self, sql, lo, hi):
                    return [{"day": d, "n": n} for d, n in counts.items() if lo < d <= hi]
            return C()

    dhan_on_2 = _TargetRedis({TARGET_KEY: json.dumps({"expected": d3.isoformat(), "target": d2.isoformat(), "at": 0})})

    def store(counts):
        st = _StoreTarget({}, dhan_on_2)
        st.pool = Pool(counts)
        return st
    assert asyncio.run(service.candle_day(store({d2: 5000, d3: 4900}), d3)) == d3        # the official closes cover 3 Dec: the scans move with the lists
    assert asyncio.run(service.candle_day(store({d2: 5000, d3: 3000}), d3)) == d2        # 60% loaded (NSE only so far): Dhan's 2 Dec, as before, never a thin scan
    assert asyncio.run(service.candle_day(store({d2: 5000, d3: 4900}), d2)) == d2        # never later than the lists' own date
    assert asyncio.run(service.candle_day(_StoreTarget({}, dhan_on_2), d3)) == d2         # no database at hand: Dhan's session, as before
