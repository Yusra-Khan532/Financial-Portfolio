"""Task #659, faults 9, 10, 11: Shakeout tests the trend on the latest close; Turnarounds needs a rise of 1 point; the band follows the shown score."""
from datetime import date, timedelta

import numpy as np

from finlit import pattern_engine as PE
from finlit.presets import registry, service


def _series(closes):
    d0 = date(2026, 1, 1)
    dates = [(d0 + timedelta(days=k)).isoformat() for k in range(len(closes))]
    c = np.array(closes, dtype=float)
    return PE.S("T", dates, c, c * 1.005, c * 0.995, c, np.full(len(c), 1e5))


def _shake(tail, fall=0.96):
    up = [100 * 1.003 ** k for k in range(260)]           # a steady uptrend
    pre = up[-1]
    return up + [pre * fall, pre * 1.002] + tail           # a fall taken straight back


def test_shakeout_found_while_the_trend_holds():
    s = _series(_shake([]))
    assert PE.shakeout(s, 80) is not None


def test_shakeout_dropped_when_the_latest_close_is_under_the_50_day_average():
    base = _shake([], fall=0.90)                           # the low went under the 50-day average (that is the shakeout)
    pre = base[-3]
    held = _series(base + [pre * 1.0] * 2)
    assert PE.shakeout(held, 80) is not None               # still above the average: kept
    s = _series(base + [pre * 0.92] * 2)                   # MPHASIS: 2,415 against a 50-day average of 2,461, the low not broken
    assert base[-2] * 0.995 < s.last < s.s50[-1]
    assert PE.shakeout(s, 80) is None


def test_band_follows_the_shown_score():
    assert service.band_of(79.96) == 4 and service.band_of(79.6) == 3 and service.band_of(79.94) == 3
    f = service.move_fields("prism", 70.0, 79.96, date(2026, 11, 17), service.band_of, service.BAND_NAMES)
    assert f["prism_before"] == 80.0 and f["prism_before_rating"] == service.BAND_NAMES[4] and f["prism_band_down"] == 1.0


def test_change_is_of_the_shown_scores():
    f = service.move_fields("prism", 52.44, 52.36, date(2026, 11, 17), service.band_of, service.BAND_NAMES)
    assert f["prism_change"] == 0.0


def test_turnarounds_needs_a_rise_of_one_point():
    p = next(p for p in registry.NEW_ADV if p.id == "turnarounds")
    exprs = [e for e, _ in p.derived]
    assert "prism_month_rise >= 1" in exprs and "prism_final > prism_month_ago" not in exprs
    assert "1 point or more" in " ".join(p.how_it_works)
