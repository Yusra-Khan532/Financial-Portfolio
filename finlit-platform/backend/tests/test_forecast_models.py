"""Forecast models (finlit/forecast/models.py, prophet_model.py): small hand-made series whose answers can be checked by hand."""

import math
import sys
from datetime import date

import numpy as np
import pytest

from finlit.forecast import models as M
from finlit.forecast.prophet_model import prophet_forecast, quarter_ends_after

STEADY = [100 * 1.1 ** k for k in range(6)]              # 100, 110, 121, 133.1, 146.41, 161.051
SEASONAL = [100, 120, 90, 130, 110, 132, 99, 143, 121, 145.2, 108.9, 157.3]   # each quarter 10% above the same quarter a year earlier
LOSS = [10.0, -5.0, 3.0, -8.0, 6.0]


def test_naive_holds_the_last_value():
    f = M.naive([5, 7, 9], 3)
    assert f.ok and f.values == (9.0, 9.0, 9.0) and f.reason is None


def test_drift_is_the_card_arithmetic_on_a_steady_10_percent_series():
    f = M.drift(STEADY, 2)
    assert f.values == pytest.approx((177.1561, 194.87171))
    # the card: span N uses the CAGR of the last N years, carried on N years
    card = M.drift([50, 100, 110, 121], 3, span=2)
    assert card.values[-1] == pytest.approx(121 * 1.1 ** 3)
    assert "+10.00%" in card.method


def test_drift_with_a_loss_falls_back_to_the_average_change_and_says_so():
    f = M.drift([-10, 5, 4], 2)              # (4 - (-10)) / 2 = +7 a year
    assert f.values == pytest.approx((11.0, 18.0))
    assert "loss" in f.method and "average change" in f.method
    strict = M.drift([10, -5, -4], 1, strict=True)
    assert not strict.ok and "a loss" in strict.reason and "above zero at both ends" in strict.reason


def test_constant_series_gives_a_flat_estimate_from_every_model():
    y = [50.0] * 6
    for name in ("naive", "drift", "damped_trend", "theta", "combination"):
        f = M.run_model(name, y, 3)
        assert f.ok and f.values == pytest.approx((50.0, 50.0, 50.0)), name


def test_theta_pins_a_known_number():
    # alpha = 1 on an exact growth series, so the level is the last value; half the slope (ln 1.1 / 2) is added once for k = 1
    f = M.theta(STEADY, 2)
    assert f.values[0] == pytest.approx(161.051 * 1.1 ** 0.5, rel=1e-9)            # 168.9117...
    assert f.values[1] == pytest.approx(161.051 * 1.1 ** 1.0, rel=1e-9)
    assert "logarithm" in f.method and "1.00" in f.method


def test_damped_trend_follows_a_steady_series_closely_and_never_faster():
    f = M.damped_trend(STEADY, 3)
    exact = [161.051 * 1.1 ** k for k in (1, 2, 3)]
    for v, e in zip(f.values, exact):
        assert 0.98 * e < v <= e
    assert "phi" in f.method


def test_damped_fit_grid_respects_beta_not_above_alpha():
    a, b, phi, lev, tr = M.damped_fit(np.log(np.array([100, 103, 111, 112, 120, 125.0])))
    assert 0 < a <= 1 and 0 <= b <= a and phi in M.DAMPED_PHI


def test_seasonal_naive_scales_the_same_quarter_by_trailing_growth():
    f = M.seasonal_naive(SEASONAL, 4)
    assert f.values == pytest.approx((133.1, 159.72, 119.79, 173.03))
    assert "+10.00%" in f.method
    plain = M.seasonal_naive(SEASONAL, 2, scaled=False)
    assert plain.values == pytest.approx((121.0, 145.2))


def test_seasonal_naive_with_a_loss_quarter_adds_the_average_change():
    y = [10, -2, 5, 8, 12, 0, 6, 10]      # totals 21 then 28: +7 a year, +1.75 a quarter
    f = M.seasonal_naive(y, 2)
    assert f.values == pytest.approx((13.75, 1.75))
    assert "loss" in f.method


def test_quarterly_pattern_is_removed_and_added_back():
    for name in ("damped_trend", "theta"):
        f = M.run_model(name, SEASONAL, 4, m=4)
        v = f.values
        assert v[1] > v[0] > v[2] and v[3] == max(v), name        # Mar > Dec > Jun, Sep highest, as in the history
        assert "quarterly pattern was removed" in f.method
    flat = M.theta(SEASONAL, 4, m=4, deseasonalise=False)
    assert "No quarterly pattern" in flat.method


def test_seasonal_index_sums_to_zero_and_needs_two_years():
    s = M.seasonal_index(np.log(np.array(SEASONAL, dtype=float)), 4)
    assert s is not None and abs(s.sum()) < 1e-12 and s[3] == max(s)
    assert M.seasonal_index(np.log(np.array(SEASONAL[:7], dtype=float)), 4) is None


def test_loss_series_uses_the_documented_fallback():
    for name in ("damped_trend", "theta", "combination"):
        f = M.run_model(name, LOSS, 2)
        assert f.ok and all(math.isfinite(v) for v in f.values), name
    assert "loss" in M.theta(LOSS, 2).method and "crore" in M.damped_trend(LOSS, 2).method


def test_short_missing_and_bad_inputs_are_refused_with_a_reason():
    t = M.theta([1, 2, 3], 2)
    assert not t.ok and t.values is None and t.reason == "Needs at least 4 reported values for the theta model; 3 given."
    assert "4 reported values" in M.damped_trend([1, 2, 3], 1).reason
    assert "2 full years" in M.seasonal_naive(SEASONAL[:7], 1).reason
    assert "missing" in M.naive([1, None, 3], 1).reason
    assert "missing" in M.drift([1, float("nan"), 3], 1).reason
    assert "at least 1" in M.naive([1, 2], 0).reason
    assert "Unknown model" in M.run_model("magic", [1, 2], 1).reason
    assert not M.naive([], 1).ok


def test_combination_is_the_median_of_the_members():
    f = M.combination(STEADY, 3)
    members = [M.run_model(k, STEADY, 3).values for k in M.ANNUAL_MEMBERS]
    assert f.values == pytest.approx(tuple(np.median(np.array(members), axis=0)))
    assert "Median of 3 models" in f.method


def test_combination_needs_two_members():
    f = M.combination([1, 2, 3], 1)          # only drift can work with three values
    assert not f.ok and "at least two" in f.reason and "theta" in f.reason


def test_quarter_ends_after():
    assert quarter_ends_after(date(2025, 12, 31), 3) == [date(2026, 3, 31), date(2026, 6, 30), date(2026, 9, 30)]
    assert quarter_ends_after(date(2024, 9, 30), 2) == [date(2024, 12, 31), date(2025, 3, 31)]


def test_prophet_adapter_refuses_without_the_package(monkeypatch):
    monkeypatch.setitem(sys.modules, "prophet", None)       # import prophet now raises ImportError
    ends = [e.isoformat() for e in quarter_ends_after(date(2023, 9, 30), len(SEASONAL))]
    f = prophet_forecast(SEASONAL, ends, 4)
    assert not f.ok and "not installed" in f.reason


def test_prophet_adapter_checks_its_inputs_before_importing():
    assert "8 reported values" in prophet_forecast(SEASONAL[:5], ["2024-03-31"] * 5, 1).reason
    assert "period-end date" in prophet_forecast(SEASONAL, ["2024-03-31"], 1).reason
    assert "could not be read" in prophet_forecast(SEASONAL, ["soon"] * len(SEASONAL), 1).reason
