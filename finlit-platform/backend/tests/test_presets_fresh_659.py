"""Task #659, faults 1 and 2 (the team's check of 17 Dec 2026): the lists read price figures of the list's day, worked out from the candles."""
from datetime import date, timedelta

from finlit.presets import freshfields as ff
from finlit.screener.price_fields import price_fields


def _series(n=400, end=date(2026, 12, 17), last_closes=None, start=1000.0, step=1.0):
    days, d = [], end
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d)
        d -= timedelta(days=1)
    days.reverse()
    c = [start + step * i for i in range(n)]
    if last_closes:
        c[-len(last_closes):] = last_closes
    return {"t": [x.isoformat() for x in days], "h": [x * 1.01 for x in c], "l": [x * 0.99 for x in c], "c": c, "v": [100000.0] * n}


def test_figures_are_worked_out_on_the_list_day_with_the_report_functions():
    s = _series()
    f = ff.fields_for(s, date(2026, 12, 17))
    want = price_fields(s["h"], s["l"], s["c"], s["v"])
    assert f["vs_ema9"] == want["vs_ema9"] and f["range_4d"] == want["range_4d"] and f["ema9_above4"] == want["ema9_above4"]
    assert f["fresh_day"] == 20261217.0
    assert f["rsi14"] is not None and f["vs_ema50"] > 0 and f["ret_1m"] > 0
    assert f["high_52w"] == round(max(s["h"][-252:]), 2) and f["pct_from_high"] is not None


def test_hcltech_falls_off_the_9_ema_list_on_its_17_dec_close():
    """17 Dec: the report said 1.03% above the 9-day average; the real close was 3.7% below it. The fresh figure is below, so `vs_ema9 <= 3 and
    ema9_above4 = 1` cannot pass on old figures any more."""
    base = _series(last_closes=[1500.0, 1505.0, 1510.0, 1498.0, 1433.5])
    f = ff.fields_for(base, date(2026, 12, 17))
    assert f["vs_ema9"] < 0 and f["ema9_above4"] == 0.0


def test_a_company_whose_candles_stop_before_the_list_day_gets_blank_figures():
    s = _series(end=date(2026, 12, 15))
    f = ff.fields_for(s, date(2026, 12, 17))
    assert all(f[k] is None for k in ff.FIELDS) and f["why"] == "no candle of the list's day"


def test_candles_after_the_list_day_are_not_read():
    s = _series(end=date(2026, 12, 18))
    f = ff.fields_for(s, date(2026, 12, 17))
    assert f["fresh_day"] == 20261217.0
    assert f["vs_ema9"] == price_fields(s["h"][:-1], s["l"][:-1], s["c"][:-1], s["v"][:-1])["vs_ema9"]


def test_a_one_day_fall_over_40_percent_is_checked_not_read():
    s = _series(last_closes=[964.7, 199.24, 200.0, 201.0])           # SPAL, 4 to 7 Dec: a split the candles do not show as one
    f = ff.fields_for(s, date(2026, 12, 17))
    assert f["unadjusted"] is True and f["vs_ema9"] is None and "one-day fall" in f["why"]
    assert ff.summary({"SPAL": f, "X": ff.fields_for(_series(), date(2026, 12, 17))}) == {"freshOnDay": 1, "freshBlank": 1, "unadjusted": 1, "unadjustedNames": ["SPAL"]}


class _T:
    def __init__(self):
        self.symbols = ["A", "B"]
        self.cols = {"vs_ema9": [1.03, 2.0], "pe": [10.0, 12.0]}


def test_overlay_puts_the_fresh_figures_over_a_copy_and_leaves_the_stored_table_alone():
    t = _T()
    out = ff.overlay(t, {"A": {"vs_ema9": -3.7}, "B": {**ff.blank()}})
    assert out.cols["vs_ema9"][0] == -3.7 and out.cols["vs_ema9"][1] != out.cols["vs_ema9"][1]     # B: NaN, never its old 2.0
    assert out.cols["pe"] is t.cols["pe"] and t.cols["vs_ema9"] == [1.03, 2.0]
    assert ff.overlay(t, None) is t          # candles not read: the table as it is, and the job says so


# ---- faults 7 and 8: the trend scores' day, and the Nifty 500 of the session before when its close of the list day is not out yet
from finlit.presets import service as svc


def test_trend_day_is_the_day_nine_in_ten_scored_companies_have_reached():
    pz = [{"prism_status": "RATED", "prism_tech_at": "2026-12-16"}] * 269 + [{"prism_status": "RATED", "prism_tech_at": "2026-12-17"}] * 2
    assert svc.trend_day(pz) == "2026-12-16"           # 17 Dec 2026: 269 of 271 were of 16 Dec, so the lists must not read as 17 Dec trend views
    pz = [{"prism_status": "RATED", "prism_tech_at": "2026-12-17"}] * 95 + [{"prism_status": "PROVISIONAL", "prism_tech_at": "2026-12-16"}] * 5
    assert svc.trend_day(pz) == "2026-12-17"
    assert svc.trend_day([{"prism_status": "NOT RATED", "prism_tech_at": "2026-12-17"}]) is None


class _Frame:
    def __init__(self):
        from finlit.presets import listday
        self.as_of = date(2026, 12, 17)
        self.market = listday.Market(day=self.as_of, sessions=["2026-12-17", "2026-12-16", "2026-12-15"])


def _closes(last):
    out, d, v = {}, date(2026, 6, 1), 20000.0
    while d.isoformat() <= last:
        if d.weekday() < 5:
            out[d.isoformat()] = v
            v += 20
        d += timedelta(days=1)
    return out


def test_the_index_close_of_the_day_before_is_used_and_said_when_the_list_day_close_is_not_out(monkeypatch):
    async def closes(store):
        return _closes("2026-12-16")
    monkeypatch.setattr(svc, "nifty500_closes", closes)
    fr = _Frame()
    import asyncio
    asyncio.run(svc.set_index_return(None, fr))
    assert fr.nifty500_late is True and fr.nifty500_day == "2026-12-16" and fr.nifty500_6m is not None


def test_the_list_day_close_is_used_when_it_is_in(monkeypatch):
    async def closes(store):
        return _closes("2026-12-17")
    monkeypatch.setattr(svc, "nifty500_closes", closes)
    fr = _Frame()
    import asyncio
    asyncio.run(svc.set_index_return(None, fr))
    assert fr.nifty500_late is False and fr.nifty500_day == "2026-12-17"
