"""The nightly accuracy job forecast-calibrate (finlit/forecast/accuracy.py, job.py): the rows it writes per kind, frequency, horizon and size, the
percentile pair chosen by the held-out check, pooling under 50 rows, one transaction (a failed run keeps the previous rows), and its registry entry."""

import asyncio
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
                                                         ("profit", "annual", "naive"), ("profit", "quarterly", "theta_nsa")}
    assert all(r.naive == r.estimate for r in ROWS if r.model == "naive")


def test_a_row_per_kind_frequency_horizon_and_size_with_the_measured_quantiles():
    keys = set(TABLE)
    for (kind, freq) in A.SHOWN:
        for h in range(1, BT.MAX_H[freq] + 1):
            assert {(kind, freq, h, s) for s in ("Large", "Mid", "Small", "All")} <= keys, (kind, freq, h)
    assert not any(k[3] == "Unknown" for k in keys)            # companies without a size count in All only
    r = TABLE[("revenue", "annual", 1, "All")]
    group = [x for x in ROWS if (x.kind, x.freq, x.h) == ("revenue", "annual", 1)]
    lr = [math.log(x.actual / x.estimate) for x in group if x.actual > 0 and x.estimate > 0]
    lo, hi = A.QUANTILES[r.level]
    assert r.n == len(lr) == len(group) and r.companies == len(COMPANIES)
    assert (r.q_lo, r.q_hi) == pytest.approx(tuple(np.quantile(lr, [lo, hi])))
    assert r.mdape == pytest.approx(round(float(np.median([abs(x.estimate - x.actual) / x.actual * 100 for x in group])), 2), abs=0.01)
    assert 0 <= r.beats_naive_pct <= 100
    assert TABLE[("profit", "annual", 1, "All")].beats_naive_pct is None     # the flat estimate is not compared with itself
    for (kind, freq) in A.SHOWN:                                              # the pair never narrows as the horizon grows
        levels = [TABLE[(kind, freq, h, "All")].level for h in range(1, BT.MAX_H[freq] + 1)]
        assert levels == sorted(levels) and set(levels) <= set(A.LEVELS)


def test_a_bucket_under_50_rows_is_written_with_its_count_and_the_page_pools_it():
    large = TABLE[("revenue", "annual", 1, "Large")]
    assert large.n < A.MIN_ROWS == 50 and large.companies == 8
    assert A.pick(TABLE, "revenue", "annual", 1, "Large") is TABLE[("revenue", "annual", 1, "All")]
    small = TABLE[("revenue", "annual", 1, "Small")]
    assert small.n >= 50 and A.pick(TABLE, "revenue", "annual", 1, "Small") is small


def _rows(ratios, origin_end):
    return [BT.Row("S", "Small", "revenue", "annual", "combination", 1, origin_end[:4], origin_end, "x", 5, 100.0, 100.0 * math.exp(u), 100.0, 1.0)
            for u in ratios]


def test_the_pair_widens_until_later_results_hold_78_percent():
    calm = _rows(np.linspace(-0.1, 0.1, 200), "2022-03-31")
    # later misses a little wider: the 10th-90th range holds 76% of them, the 7.5th-92.5th 81%
    level, held = A.choose_level(calm + _rows(np.linspace(-0.105, 0.105, 100), "2023-03-31"))
    assert level == 85 and held["All"] >= A.MIN_COVERAGE
    level, held = A.choose_level(calm + _rows(np.linspace(-0.1, 0.1, 100), "2023-03-31"))
    assert level == 80 and held["All"] >= 78
    level, held = A.choose_level(calm)                       # one origin date: nothing later to check on
    assert level == 80 and held is None
    assert A.choose_level(calm, floor=85) == (85, None)      # a horizon that cannot be checked keeps the pair the one before needed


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
