"""Walk-forward test and calibrated ranges (finlit/forecast/backtest.py, calibrate.py): hand-made companies whose answers can be checked by hand."""

import math

import numpy as np
import pytest

from finlit.forecast import backtest as BT
from finlit.forecast import calibrate as CAL
from finlit.outlook import model as OM


def payload(rev, prof, fy0=19, qrev=None, qprof=None, q0=(2023, 12), total_income=None):
    """A /financials-shaped payload: yearly FY{fy0}.., quarterly from the quarter ending q0 (year, month)."""
    n = len(rev)
    ypl = {"periods": [f"FY{fy0 + k}" for k in range(n)], "periodEnds": [f"20{fy0 + k}-03-31" for k in range(n)],
           "rows": {"revenue": list(rev), "net_profit": list(prof)}}
    if total_income is not None:
        ypl["rows"]["total_income"] = list(total_income)
    out = {"yearly": {"pl": ypl}, "quarterly": {"pl": {"periods": [], "periodEnds": [], "rows": {}}}}
    if qrev is not None:
        ends, y, m = [], q0[0], q0[1]
        for _ in qrev:
            ends.append(f"{y}-{m:02d}-{[31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]}")
            m += 3
            if m > 12:
                y, m = y + 1, m - 12
        out["quarterly"]["pl"] = {"periods": [f"Q{k}" for k in range(len(qrev))], "periodEnds": ends,
                                  "rows": {"revenue": list(qrev), "net_profit": list(qprof or qrev)}}
    return out


STEADY = [100 * 1.1 ** k for k in range(6)]


def test_series_are_read_from_the_financials_payload():
    c = BT.from_financials("ABC", payload(STEADY, [10, 11, 12, 13, 14, 15]), size="Small")
    assert c.annual["revenue"].values == pytest.approx(STEADY) and c.annual["revenue"].labels[0] == "FY19"
    assert c.annual["profit"].values == [10, 11, 12, 13, 14, 15] and c.size == "Small" and c.hist.fy[-1] == "FY24"


def test_lenders_use_total_income_where_revenue_is_missing():
    c = BT.from_financials("BANK", payload([None] * 4, [1, 2, 3, 4], total_income=[50, 60, 70, 80]))
    assert c.annual["revenue"].values == [50, 60, 70, 80] and c.annual["revenue"].source.startswith("total income")


def test_runs_break_at_a_missing_value_and_at_a_skipped_year():
    s = BT.Series(["FY19", "FY20", "FY21", "FY22", "FY24", "FY25"], [None] * 6, [1, 2, None, 4, 5, 6])
    assert BT.run_starts("annual", s) == [0, 0, None, 3, 4, 4]


def test_walk_forward_on_a_steady_series_scores_drift_exactly():
    c = BT.from_financials("ABC", payload(STEADY, [10] * 6))
    rows = BT.walk_forward(c, "annual", "revenue", BT.core_models("annual"))
    drift = [r for r in rows if r.model == "drift"]
    # 6 years, at least 4 to train: origin FY22 (outcomes FY23, FY24) and origin FY23 (outcome FY24)
    assert [(r.origin, r.outcome, r.h, r.n_train) for r in drift] == [("FY22", "FY23", 1, 4), ("FY22", "FY24", 2, 4), ("FY23", "FY24", 1, 5)]
    assert all(r.estimate == pytest.approx(r.actual) for r in drift)
    naive = [r for r in rows if r.model == "naive"]
    m = BT.metrics(naive)
    # naive APE at h = 1 is 1 - 1/1.1 = 9.0909%, at h = 2 it is 1 - 1/1.21 = 17.355%
    assert m["n"] == 3 and m["mdape"] == pytest.approx((1 - 1 / 1.1) * 100) and m["bias"] < 0
    assert {r.model for r in rows} >= {"naive", "drift", "damped_trend", "theta", "combination"}


def test_no_value_after_the_origin_is_used():
    seen = []

    def spy(y, h, ctx):
        seen.append((len(y), h, ctx["origin_index"]))
        return BT.M.naive(y, h)
    c = BT.from_financials("ABC", payload(STEADY, [10] * 6))
    BT.walk_forward(c, "annual", "revenue", {"naive": spy}, combine=False)
    assert seen == [(4, 2, 3), (5, 1, 4)]


def test_metrics_pin_known_numbers_and_count_loss_outcomes():
    rows = [BT.Row("A", "Small", "profit", "annual", "m", 1, "FY22", "2022-03-31", "FY23", 4, 110.0, 100.0, 100.0, 10.0),
            BT.Row("A", "Small", "profit", "annual", "m", 1, "FY23", "2023-03-31", "FY24", 5, 90.0, 100.0, 120.0, 10.0),
            BT.Row("B", "Small", "profit", "annual", "m", 1, "FY22", "2022-03-31", "FY23", 4, 5.0, -5.0, 2.0, 5.0)]
    m = BT.metrics(rows)
    assert m["n"] == 3 and m["n_pos"] == 2 and m["n_loss"] == 1
    assert m["mape"] == pytest.approx(10.0) and m["mdape"] == pytest.approx(10.0)
    assert m["smape"] == pytest.approx((200 * 10 / 210 + 200 * 10 / 190 + 200 * 10 / 10) / 3)
    assert m["mase"] == pytest.approx((1 + 1 + 2) / 3)
    assert m["bias"] == pytest.approx(0.0)                      # +10% and -10%
    assert m["beat_naive"] == pytest.approx(100 / 3)            # only the second beats its naive estimate (10 < 20)
    assert m["sign_hit_loss"] == 0.0                            # the loss year was estimated as a profit


def test_common_keeps_only_forecasts_every_model_made():
    a = BT.Row("A", "S", "revenue", "annual", "x", 1, "FY22", "d", "FY23", 4, 1, 1, 1, 1)
    b = BT.Row("A", "S", "revenue", "annual", "y", 1, "FY22", "d", "FY23", 4, 1, 1, 1, 1)
    c = BT.Row("A", "S", "revenue", "annual", "x", 1, "FY23", "d", "FY24", 5, 1, 1, 1, 1)
    assert BT.common([a, b, c], ["x", "y"]) == [a, b]


def test_quarterly_walk_forward_needs_eight_quarters_and_scores_four_ahead():
    q = [100, 120, 90, 130, 110, 132, 99, 143, 121, 145.2, 108.9, 157.3]
    c = BT.from_financials("Q", payload(STEADY, [10] * 6, qrev=q))
    rows = [r for r in BT.walk_forward(c, "quarterly", "revenue", BT.core_models("quarterly")) if r.model == "seasonal_naive"]
    assert len(rows) == 4 + 3 + 2 + 1 and max(r.h for r in rows) == 4 and min(r.n_train for r in rows) == 8
    assert all(r.estimate == pytest.approx(r.actual) for r in rows)      # each quarter 10% above a year earlier: exact


def test_card_model_only_gives_its_own_spans():
    f = BT.card_model([100, 110, 121, 133.1, 146.41, 161.051], 5, {})
    assert f.values[0] == pytest.approx(177.1561) and f.values[2] == pytest.approx(161.051 * 1.331)
    assert math.isnan(f.values[1]) and math.isnan(f.values[3]) and f.values[4] == pytest.approx(161.051 * 1.1 ** 5)
    short = BT.card_model([110, 121, 133.1, 146.41, 161.051], 5, {})       # a 5-year span needs 6 reported years
    assert math.isnan(short.values[4]) and short.values[2] == pytest.approx(161.051 * 1.331)


def test_finlit_model_matches_the_outlook_page_without_peers():
    c = BT.from_financials("ABC", payload([100 * 1.1 ** k for k in range(8)], [10 * 1.1 ** k for k in range(8)]))
    book = BT.SectorBook([c])
    fn = BT.finlit_model(book)
    f = fn([0.0] * 6, 3, {"company": c, "kind": "revenue", "freq": "annual", "origin_index": 5})
    # company growth over 1, 3 and 5 years is 10% each; no peers, so the sector inputs drop out and the rate is 10%
    assert f.values[0] == pytest.approx(100 * 1.1 ** 6, rel=1e-4) and math.isnan(f.values[1]) and f.values[2] == pytest.approx(100 * 1.1 ** 8, rel=1e-4)
    direct = OM.forecast("revenue", c.hist.upto(6), "mid", OM.default_weights("revenue", "mid"), book.inputs("revenue", c, "FY24"))
    assert direct["forecast"]["years"][-1]["valueCr"] == pytest.approx(f.values[2])


def test_loss_years_stay_in_the_test_and_are_reported():
    prof = [10, 12, -4, 8, 9, -2, 11]
    c = BT.from_financials("L", payload([100] * 7, prof))
    rows = BT.walk_forward(c, "annual", "profit", BT.core_models("annual"))
    m = BT.metrics([r for r in rows if r.model == "theta"])
    assert m["n_loss"] >= 1 and m["n_pos"] < m["n"] and m["smape"] is not None


# ------------------------------------------------------------------------------------------------- calibrate
def _rows(ratios, model="m", h=1, size="Small", origin="2022-03-31", kind="revenue"):
    return [BT.Row(f"S{i}", size, kind, "annual", model, h, "FY22", origin, "FY23", 4, 100.0, 100.0 * r, 100.0, 1.0) for i, r in enumerate(ratios)]


def test_band_is_the_10th_and_90th_percentile_of_the_log_ratio():
    ratios = [math.exp(x) for x in np.linspace(-0.5, 0.5, 101)]
    b = CAL.quantile_band(_rows(ratios))
    assert b.q_low == pytest.approx(-0.4) and b.q_high == pytest.approx(0.4) and b.n == 101
    lo, hi = b.range(200.0)
    assert lo == pytest.approx(200 * math.exp(-0.4)) and hi == pytest.approx(200 * math.exp(0.4))
    assert b.range(-5.0) is None


def test_small_size_buckets_use_the_pooled_band():
    rows = _rows([1.0] * 60, size="Small") + _rows([2.0] * 10, size="Large")
    bands = CAL.fit(rows)
    assert not bands[("revenue", "annual", "m", 1, "Small")].pooled
    assert bands[("revenue", "annual", "m", 1, "Large")].pooled and bands[("revenue", "annual", "m", 1, "Large")].n == 70


def test_coverage_counts_a_reported_loss_as_outside():
    bands = CAL.fit(_rows([0.9, 1.0, 1.1] * 20))
    later = _rows([1.0, 1.0, 1.0, -0.5])           # three inside, one loss
    cov = CAL.coverage(later, bands)
    assert cov["n"] == 4 and cov["inside"] == 3 and cov["loss_outside"] == 1 and cov["coverage"] == pytest.approx(75.0)


def test_time_split_fits_on_earlier_origins_only():
    early = _rows([1.0] * 120, origin="2021-03-31")
    late = _rows([1.0] * 80, origin="2023-03-31")
    e, l, cut = CAL.time_split(early + late)
    assert cut == "2021-03-31" and len(e) == 120 and len(l) == 80 and all(r.origin_end > cut for r in l)
    assert CAL.time_split(early) is None
    ho = CAL.held_out(early + late)
    assert ho[("revenue", "annual", "m", 1)]["testable"] and ho[("revenue", "annual", "m", 1)]["coverage"] == 100.0
    one = CAL.held_out(early)
    assert not one[("revenue", "annual", "m", 1)]["testable"] and "one date" in one[("revenue", "annual", "m", 1)]["why"]
