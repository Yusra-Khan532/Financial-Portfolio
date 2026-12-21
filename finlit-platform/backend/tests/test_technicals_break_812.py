"""Task #812 follow-up (21 Dec 2026): no technical figure across a one-day break in the price series that nothing explains.

Found at the 21 Dec live check: JSW Dulux's chart said the price (Rs 256.45) was 68.71% below its 200-day average. #812 had taken returns
across FinEdge's unexplained 10-to-1 fall of 16 Apr 2026 off the page, but the 200-day average still carried the old prices. The rule is now
the returns' rule for every technical figure: worked out on the closes after the last unexplained break only (an explained split or bonus is
taken out of the earlier prices), blank with the reason while its window is not filled yet. These tests fail if a figure crosses such a break."""
from datetime import date, timedelta

from finlit import price_sections
from finlit.analytics import indicators


def _days(n, start=date(2025, 10, 1)):
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def _jsw(after=170, before=130):
    """The JSW Dulux shape: about Rs 2,600 for `before` sessions, then a tenfold fall to about Rs 260 for `after` sessions."""
    closes = [2600 + (i % 7) * 5 for i in range(before)] + [262 - (i % 9) * 0.6 for i in range(after)]
    return _days(len(closes)), closes


def test_the_old_way_reads_the_price_far_below_its_200_day_average():
    t, c = _jsw()
    assert indicators.technical_snapshot(c)["vsEma200Pct"] < -50          # the fault: the average still carries the pre-break prices


def test_no_average_crosses_an_unexplained_break_and_the_page_says_why():
    t, c = _jsw()
    tech = indicators.technical_snapshot(c, t, [])
    assert tech["ema200"] is None and tech["vsEma200Pct"] is None           # 170 sessions since the break: a 200-day average is not filled
    assert tech["ema50"] is not None and abs(tech["vsEma50Pct"]) < 5       # the 50-day average, on the post-break prices only
    assert tech["rsi14"] is not None
    ns = tech["notShown"]
    assert set(ns["keys"]) == {"ema200", "vsEma200Pct"} and ns["since"] == t[130]
    assert "no split or bonus on record matches it" in ns["why"] and "170 so far" in ns["why"] and "200-day average" in ns["why"]


def test_a_break_long_enough_ago_gives_every_figure_again_on_the_clean_prices():
    t, c = _jsw(after=230)
    tech = indicators.technical_snapshot(c, t, [])
    assert tech["ema200"] is not None and abs(tech["vsEma200Pct"]) < 5 and "notShown" not in tech


def test_an_explained_split_is_taken_out_of_the_earlier_prices():
    t, c = _jsw()
    split = [{"type": "split", "date": t[130], "ratio": "1:10"}]
    tech = indicators.technical_snapshot(c, t, split)
    assert tech["ema200"] is not None and abs(tech["vsEma200Pct"]) < 5 and "notShown" not in tech


def test_a_series_without_a_break_is_unchanged():
    t = _days(260)
    c = [100 + i * 0.2 for i in range(260)]
    assert indicators.technical_snapshot(c, t, []) == indicators.technical_snapshot(c)


def test_the_chart_average_line_restarts_after_a_break():
    t, c = _jsw()
    line = indicators.ema_segments(c, 50, t)
    assert line[129] is not None and line[130] is None and line[130 + 48] is None and line[130 + 49] is not None
    assert abs(line[-1] - c[-1]) / c[-1] < 0.05                             # the post-break line sits beside the post-break prices
    assert indicators.ema_segments(c, 50) == indicators.ema(c, 50)          # without dates: as before


def test_the_nightly_chart_job_never_fills_the_warm_up_after_a_break_with_the_old_line():
    t, c = _jsw()
    fresh = {"series": {"t": t, "c": c, "ema200": indicators.ema_segments(c, 200, t), "ema50": indicators.ema_segments(c, 50, t),
                        "ema20": indicators.ema_segments(c, 20, t)}}
    old = {"t": t, "ema200": [1000.0] * len(t), "ema50": [1000.0] * len(t), "ema20": [1000.0] * len(t)}
    out = price_sections._fill_warmup(fresh, old, "daily")["series"]
    assert all(v is None for v in out["ema200"][130:])                      # never the stored line across the break
    assert out["ema200"][100] == 1000.0                                     # before the break, the warm-up is still filled as before


def test_the_52_week_range_fallback_and_the_segment_see_the_break():
    t, c = _jsw()
    start, adj, cut = indicators.segment(t, c, [])
    assert start == 130 and cut["date"].isoformat() == t[130] and adj == c
    start, adj, cut = indicators.segment(t, c, [{"type": "split", "date": t[130], "ratio": "1:10"}])
    assert start == 0 and cut is None and abs(adj[0] - c[0] / 10) < 1e-9
