"""The nightly accuracy job forecast-calibrate (finlit/forecast/accuracy.py, job.py): the rows it writes per kind, frequency, horizon and size, the
percentile pair chosen by the held-out check, pooling under 50 rows, one transaction (a failed run keeps the previous rows), and its registry entry."""

import asyncio
import dataclasses
import math

import numpy as np
import pytest

from finlit import worker
from finlit.forecast import accuracy as A
from finlit.forecast import backtest as BT
from finlit.forecast import job as J
from finlit.jobs.registry import LIMIT_POLICY, by_name, limit_policy
from test_forecast_backtest import payload


def company(i: int, size: str) -> BT.CompanyData:
    """A company with 9 years and 12 quarters whose growth wobbles by company and year (so the misses differ)."""
    rng = np.random.default_rng(i)
    g = 0.08 + 0.06 * rng.standard_normal(9)
    rev = list(100 * np.cumprod(1 + g))
    prof = [r * (0.1 + 0.02 * rng.standard_normal()) for r in rev]
    q = list(25 * np.cumprod(1 + 0.02 + 0.05 * rng.standard_normal(12)))
    return BT.from_financials(f"C{i}", payload(rev, prof, fy0=18, qrev=q, qprof=[v * 0.1 for v in q]), size)


SIZES = ["Large"] * 8 + ["Mid"] * 30 + ["Small"] * 80 + ["Unknown"] * 2     # Large has 8 companies: under 50 rows at every horizon
COMPANIES = [company(i, s) for i, s in enumerate(SIZES)]
ROWS = A.scored_rows(COMPANIES)
CAL = A.calibrate(ROWS)
TABLE = {(r.kind, r.freq, r.h, r.size): r for r in CAL}


def test_only_the_shown_models_are_scored_and_every_row_carries_naive():
    assert {(r.kind, r.freq, r.model) for r in ROWS} == {("revenue", "annual", "combination"), ("revenue", "quarterly", "combination"),
                                                         ("profit", "annual", "rev_margin"), ("profit", "quarterly", "theta_nsa")}
    assert all(r.naive != r.estimate for r in ROWS if r.model == "rev_margin")   # scored against the latest year held flat, at the same origin
    assert all(r.model == A.SHOWN[(r.kind, r.freq)] for r in CAL)               # every stored row names the model it measures (migration 248)


def test_a_row_per_kind_frequency_horizon_and_size_with_the_measured_quantiles():
    keys = set(TABLE)
    for (kind, freq) in A.SHOWN:
        for h in range(1, BT.MAX_H[freq] + 1):
            assert {(kind, freq, h, s) for s in ("Large", "Mid", "Small", "All")} <= keys, (kind, freq, h)
    assert not any(k[3] == "Unknown" for k in keys)            # companies without a size count in All only
    r = TABLE[("revenue", "annual", 1, "All")]
    assert (r.window_from, r.window_to) == ("FY24", "FY26")                       # outcomes FY22..FY26: the latest three only
    group = [x for x in ROWS if (x.kind, x.freq, x.h) == ("revenue", "annual", 1) and x.outcome in ("FY24", "FY25", "FY26")]
    lr = [math.log(x.actual / x.estimate) for x in group if x.actual > 0 and x.estimate > 0]
    lo, hi = A.QUANTILES[r.level]
    assert r.n == len(lr) == len(group) == 3 * len(COMPANIES) and r.companies == len(COMPANIES)
    assert TABLE[("revenue", "quarterly", 1, "All")].window_to == "FY27"           # Jun and Sep 2026 quarters fall in FY27
    assert (r.q_lo, r.q_hi) == pytest.approx(tuple(np.quantile(lr, [lo, hi])))
    assert r.mdape == pytest.approx(round(float(np.median([abs(x.estimate - x.actual) / x.actual * 100 for x in group])), 2), abs=0.01)
    assert 0 <= r.beats_naive_pct <= 100
    assert 0 <= TABLE[("profit", "annual", 1, "All")].beats_naive_pct <= 100   # revenue x margin, compared with holding profit flat
    for (kind, freq) in A.SHOWN:                                              # the pair never narrows as the horizon grows
        levels = [TABLE[(kind, freq, h, "All")].level for h in range(1, BT.MAX_H[freq] + 1)]
        assert levels == sorted(levels) and set(levels) <= set(A.LEVELS)


def test_a_bucket_under_50_rows_is_written_with_its_count_and_the_page_pools_it():
    large = TABLE[("revenue", "annual", 1, "Large")]
    assert large.n < A.MIN_ROWS == 50 and large.companies == 8
    assert A.pick(TABLE, "revenue", "annual", 1, "Large") is TABLE[("revenue", "annual", 1, "All")]
    small = TABLE[("revenue", "annual", 1, "Small")]
    assert small.n >= 50 and A.pick(TABLE, "revenue", "annual", 1, "Small") is small


def mk(fy, u, h=1, size="Small", kind="revenue", freq="annual", model="combination", sym="S", vol=None):
    """A walk-forward row whose outcome is in financial year 20{fy} and whose reported figure is the estimate x exp(u); `vol` the company's spread."""
    return BT.Row(sym, size, kind, freq, model, h, f"FY{fy - h:02d}", f"20{fy - h:02d}-03-31", f"FY{fy:02d}", 5, 100.0, 100.0 * math.exp(u), 100.0, 1.0,
                  f"20{fy:02d}-03-31", vol)


def test_the_pair_widens_until_the_newest_year_holds_78_percent():
    calm = [mk(25, u) for u in np.linspace(-0.1, 0.1, 200)]
    # the newest year's misses a little wider: the 10th-90th range holds 76% of them, the 7.5th-92.5th 81%
    level, held = A.choose_level(calm, [mk(26, u) for u in np.linspace(-0.105, 0.105, 100)])
    assert level == 85 and held["All"] >= A.MIN_COVERAGE
    level, held = A.choose_level(calm, [mk(26, u) for u in np.linspace(-0.1, 0.1, 100)])
    assert level == 80 and held["All"] >= 78
    assert A.choose_level(calm, [mk(26, 0.0)] * 10) == (80, None)          # too few results in the newest year to check on
    assert A.choose_level(calm, [], floor=85) == (85, None)                # a horizon that cannot be checked keeps the pair the one before needed


def test_wild_old_outcomes_are_left_out_and_the_tight_recent_ones_give_the_band():
    rows = [mk(fy, u, sym=f"S{k}") for fy in (22, 23) for k, u in enumerate(np.linspace(-1.0, 1.5, 80))]           # the rebound years
    rows += [mk(fy, u, sym=f"S{k}") for fy in (24, 25, 26) for k, u in enumerate(np.linspace(-0.05, 0.05, 80))]     # tight
    r = {(x.h, x.size): x for x in A.calibrate(rows)}[(1, "All")]
    assert (r.window_from, r.window_to) == ("FY24", "FY26") and r.n == 240
    assert -0.05 <= r.q_lo < 0 < r.q_hi <= 0.05 and r.range_checked and r.coverage >= 78
    assert r.mdape < 5.2                                                    # the accuracy figures describe the same window


def test_window_boundaries():
    assert A.outcome_fy(mk(26, 0.0)) == 2026
    q = lambda end, label="x": BT.Row("S", "Small", "revenue", "quarterly", "combination", 1, "o", "o", label, 8, 1.0, 1.0, 1.0, 1.0, end)  # noqa: E731
    assert A.outcome_fy(q("2026-03-31")) == 2026 and A.outcome_fy(q("2026-04-30")) == 2027 and A.outcome_fy(q("2026-09-30")) == 2027
    assert A.outcome_fy(q("", "Dec 2025")) == 2026 and A.outcome_fy(q("", "Q7")) is None
    # a year only a few companies have reached (their year ends early) does not move the window
    rows = [mk(fy, 0.01 * k, sym=f"S{k}") for fy in (23, 24, 25, 26) for k in range(60)] + [mk(27, 0.0, sym=f"S{k}") for k in range(10)]
    cal = {(x.h, x.size): x for x in A.calibrate(rows)}
    assert (cal[(1, "All")].window_from, cal[(1, "All")].window_to) == ("FY24", "FY26") and cal[(1, "All")].n == 180   # FY23 and FY27 left out
    assert A.newest_year([(r, A.outcome_fy(r)) for r in rows]) == 2026


def test_a_horizon_with_too_few_recent_results_is_the_shorter_range_widened_by_root_h():
    rows = [mk(fy, u, sym=f"S{k}") for fy in (24, 25, 26) for k, u in enumerate(np.linspace(-0.2, 0.3, 70))]
    rows += [mk(fy, 2.0, h=2, sym=f"S{k}") for fy in (21, 22, 23) for k in range(70)]                 # plenty of h=2 rows, but only old ones
    rows += [mk(26, 0.1, h=2, sym=f"S{k}") for k in range(20)]                                         # 20 recent: under 50
    cal = {(x.h, x.size): x for x in A.calibrate(rows)}
    one, two = cal[(1, "All")], cal[(2, "All")]
    assert two.scaled_from == 1 and not two.range_checked and two.coverage is None and two.n == 20 and two.level == one.level
    assert (two.q_lo, two.q_hi) == pytest.approx((one.q_lo * math.sqrt(2), one.q_hi * math.sqrt(2)))
    assert (2, "Small") not in cal and two.mdape == pytest.approx(math.expm1(0.1) / math.exp(0.1) * 100, abs=0.01)
    assert A.pick({("revenue", "annual", k[0], k[1]): v for k, v in cal.items()}, "revenue", "annual", 2, "Small") == two    # the page uses it


# ------------------------------------------------------------------------------------------------ company-scaled ranges
def test_the_spread_uses_only_values_up_to_the_origin():
    assert BT.yearly_sd([100, 110, 121], 1) is None                                   # 2 changes: under 3
    assert BT.yearly_sd([100, 100, 100, 100], 1) is None                                # 3 changes of zero: no spread
    assert BT.yearly_sd([100, 110, 99, 120], 1) == pytest.approx(np.std(np.diff(np.log([100, 110, 99, 120])), ddof=1))
    assert BT.yearly_sd([100, -5, 99, 120, 130, 140], 1) == pytest.approx(np.std(np.diff(np.log([99, 120, 130, 140])), ddof=1))  # pairs above zero
    q = [10, 20, 30, 40, 11, 22, 33, 44, 12.1, 24.2, 33, 48.4]                           # quarters: the same quarter a year earlier
    assert BT.yearly_sd(q, 4) == pytest.approx(np.std(np.log(np.array(q[4:]) / np.array(q[:-4])), ddof=1))
    c = COMPANIES[5]
    rows = [r for r in A.scored_rows([c]) if (r.kind, r.freq) == ("revenue", "annual")]
    s = c.annual["revenue"]
    for r in rows:                                                                      # each row's spread: the values up to its origin only
        oi = s.labels.index(r.origin)
        assert r.vol == BT.yearly_sd(s.values[:oi + 1], 1)
    late = BT.CompanyData(c.symbol, c.size, annual={"revenue": BT.Series(s.labels, s.ends, s.values[:-1] + [s.values[-1] * 50], s.source)})
    fns, comb = A.models_for("revenue", "annual")
    changed = {(r.origin, r.h): r.vol for r in BT.walk_forward(late, "annual", "revenue", fns, combine=comb) if r.model == "combination"}
    assert all(changed[(r.origin, r.h)] == r.vol for r in rows)                        # a wild last year changes no earlier spread


def test_the_floor_and_the_typical_spread():
    rows = [mk(25, 0.0, sym=f"S{k}", vol=v) for k, v in enumerate([0.02, 0.1, 0.2, 0.3, 0.4])] + [mk(25, 0.0, sym="N")]
    floor, typical = A.spread_stats(rows)
    assert floor == pytest.approx(0.1) and typical == pytest.approx(0.2)
    assert A.spread(0.02, floor, typical) == pytest.approx(0.1) and A.spread(0.3, floor, typical) == 0.3     # raised to the floor
    assert A.spread(None, floor, typical) == A.spread(0.0, floor, typical) == A.spread(float("nan"), floor, typical) == pytest.approx(0.2)
    r = A.CalRow("revenue", "annual", 4, "All", -0.5, 0.8, 80, 500, 80.0, 10.0, 50.0, True, 300, "FY24", "FY26", None, "scaled", floor, typical)
    lo, hi = A.band(r, 100.0, 0.25)
    assert (lo, hi) == pytest.approx((100 * math.exp(-0.5 * 0.25 * 2), 100 * math.exp(0.8 * 0.25 * 2)))
    assert A.band(r, 100.0, None) is None


def proportional(fy, vol_of_miss):
    """90 companies in thirds by spread (0.05, 0.2, 0.6), each third's misses spread evenly; vol_of_miss(spread) sets how wide the misses are."""
    z = np.linspace(-1.6, 1.6, 30)
    return [mk(fy, vol_of_miss(v) * zz, sym=f"S{g}{k}", vol=v) for g, v in enumerate((0.05, 0.2, 0.6)) for k, zz in enumerate(z)]


def test_scaled_ranges_are_used_where_misses_follow_the_spread_and_pooled_where_they_do_not():
    follows = [r for fy in (23, 24, 25, 26) for r in proportional(fy, lambda v: v)]
    rep = []
    cal = {(x.h, x.size): x for x in A.calibrate(follows, rep)}
    r = cal[(1, "All")]
    assert r.method == "scaled" and rep[0]["chosen"] == "scaled" and rep[0]["why"] == "holds coverage and narrower"
    assert (r.spread_floor, r.spread_typical) == pytest.approx((0.05, 0.2))
    assert all(t >= 75 for t in rep[0]["scaled"]["terciles"]) and rep[0]["scaled"]["width"] < rep[0]["pooled"]["width"]
    assert rep[0]["pooled"]["terciles"][2] < 75                                          # pooled: the volatile third misses its range
    steady, wild = A.band(r, 100.0, 0.05), A.band(r, 100.0, 0.6)
    assert steady[1] / steady[0] < wild[1] / wild[0]
    flat = [r for fy in (23, 24, 25, 26) for r in proportional(fy, lambda v: 0.2)]         # misses the same size whatever the spread
    rep = []
    r = {(x.h, x.size): x for x in A.calibrate(flat, rep)}[(1, "All")]
    assert r.method == "pooled" and rep[0]["why"] == "a spread tercile under 75%" and rep[0]["scaled"]["terciles"][0] < 75


def test_the_adoption_rule():
    pooled = {"All": 81.0, "terciles": [95.0, 80.0, 68.0], "width": 3.0}
    ok = {"All": 80.0, "terciles": [79.0, 80.0, 81.0], "width": 2.5}
    assert A.scaled_wins(pooled, ok) == (True, "holds coverage and narrower")
    assert A.scaled_wins(pooled, {**ok, "All": 77.9})[0] is False
    assert A.scaled_wins(pooled, {**ok, "terciles": [74.9, 80.0, 85.0]}) == (False, "a spread tercile under 75%")
    assert A.scaled_wins(pooled, {**ok, "width": 3.0}) == (False, "not narrower")
    assert A.scaled_wins(None, ok) == (False, "not checkable") and A.scaled_wins(pooled, None) == (False, "not checkable")
    # a horizon that cannot be checked keeps the rule of the one before
    rows = [r for fy in (23, 24, 25, 26) for r in proportional(fy, lambda v: v)]
    rows += [mk(fy, v * zz, h=2, sym=f"T{g}{k}", vol=v) for fy in (24, 25) for g, v in enumerate((0.05, 0.2, 0.6))
             for k, zz in enumerate(np.linspace(-1.6, 1.6, 30))]                          # h = 2: no FY26 results to check on
    cal = {(x.h, x.size): x for x in A.calibrate(rows)}
    assert cal[(2, "All")].method == "scaled" and not cal[(2, "All")].range_checked


# ------------------------------------------------------------------------------------------------ the job: one transaction, nothing on failure
class FakeConn:
    def __init__(self, log, fail=False):
        self.log, self.fail = log, fail

    def transaction(self):
        log = self.log

        class Tx:
            async def __aenter__(self):
                log.append("begin")

            async def __aexit__(self, et, e, tb):
                log.append("rollback" if et else "commit")
                return False
        return Tx()

    async def fetchval(self, sql, *a):
        return "NOW"

    async def execute(self, sql, *a):
        self.log.append(sql.split()[0])

    async def executemany(self, sql, rows):
        if self.fail:
            raise RuntimeError("disk full")
        self.log.append(("insert", len(rows), rows[0][-1]))


class FakePool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        conn = self.conn

        class Ctx:
            async def __aenter__(self):
                return conn

            async def __aexit__(self, *a):
                return False
        return Ctx()


def test_the_table_is_replaced_in_one_transaction_and_a_failure_rolls_back():
    log = []
    assert asyncio.run(J.write(FakePool(FakeConn(log)), CAL)) == len(CAL)
    assert log == ["begin", "DELETE", ("insert", len(CAL), "NOW"), "commit"]
    log = []
    with pytest.raises(RuntimeError):
        asyncio.run(J.write(FakePool(FakeConn(log, fail=True)), CAL))
    assert log == ["begin", "DELETE", "rollback"]           # the DELETE is undone with the transaction


def test_a_run_with_nothing_to_measure_fails_and_writes_nothing(monkeypatch):
    written = []

    async def no_sizes(store):
        return {}

    async def none(pool, sizes):
        return [], {"companies": 0}

    async def write(pool, cal):
        written.append(cal)
        return len(cal)
    monkeypatch.setattr(J, "size_map", no_sizes)
    monkeypatch.setattr(J, "load_companies", none)
    monkeypatch.setattr(J, "write", write)
    res = asyncio.run(J.run(type("S", (), {"pool": None})()))
    assert res["status"] == "failed" and res["written"] == 0 and "previous rows are kept" in res["reason"] and written == []


def test_the_default_statement_is_consolidated_where_stored():
    rows = [{"symbol": "A", "sts": ["standalone", "consolidated"]}, {"symbol": "B", "sts": ["standalone"]}, {"symbol": "C", "sts": []}]
    assert J.default_statements(rows) == {"A": "consolidated", "B": "standalone"}


def test_the_job_is_registered_light_nightly_after_the_statement_load():
    j = by_name({})["forecast-calibrate"]
    assert j.args == ("forecast-calibrate",) and j.cls == "light" and j.prerequisites == ("ingest",)
    assert {w.window for w in j.windows} == {"NIGHT", "MORNING"} and j.sla.kind == "hours" and j.sla.hours == 30
    assert j.max_runtime_min == 15 and j.stall_min == 10 and j.weight_mb >= 123 * 1.5 and not j.resumable and j.what
    assert limit_policy(j) == LIMIT_POLICY["forecast-calibrate"] and limit_policy(j).startswith("database: ")
    assert worker.build_parser().parse_args(["forecast-calibrate"]).cmd == "forecast-calibrate"


def test_the_company_count_comes_from_the_same_rows_as_the_estimate_count():
    # lead review, 13 Dec 2026: the page read "238 estimates from 286 companies"; companies whose outcome was a loss (no log-ratio) were counted
    good = [mk(fy, u, sym=f"G{k}") for fy in (24, 25, 26) for k, u in enumerate(np.linspace(-0.1, 0.1, 30))]
    losses = [dataclasses.replace(mk(26, 0.0, sym=f"L{k}"), actual=-50.0) for k in range(40)]
    r = {(x.h, x.size): x for x in A.calibrate(good + losses)}[(1, "All")]
    assert r.n == 90 and r.companies == 30 and r.companies <= r.n


def test_a_range_more_than_three_times_its_bottom_is_not_shown():
    # lead review, 13 Dec 2026: RELIANCE's three-year revenue range ran from 9.9 to 34.1 lakh crore (3.4x) and told a reader nothing
    assert A.MAX_WIDTH == 3.0
    assert A.too_wide((100.0, 301.0)) and not A.too_wide((100.0, 299.0)) and not A.too_wide(None)


def test_an_annual_outcome_is_bucketed_by_its_end_date_whatever_its_label():
    """#899: a September year is now labelled by the year it ends in (year to Sep 2026 = "FY26"), but the accuracy window still groups every
    company's outcomes by April-March year, so an annual row with a stored end date goes by that date (Sep 2026 -> 2027, as its quarter does)."""
    a = lambda end, label: BT.Row("S", "Small", "revenue", "annual", "combination", 1, "o", "o", label, 8, 1.0, 1.0, 1.0, 1.0, end)  # noqa: E731
    assert A.outcome_fy(a("2026-09-30", "FY26")) == 2027 and A.outcome_fy(a("2026-03-31", "FY26")) == 2026
    assert A.outcome_fy(a("", "FY26")) == 2026                              # no end date stored: by the label, as before
