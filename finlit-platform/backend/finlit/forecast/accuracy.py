"""The accuracy test behind the ranges on the forecast page (nightly job `forecast-calibrate`). Pure functions: companies in, table rows out.

What is tested. Only the models the page shows (docs/forecast/TEST.md, RECOMMENDATION), each from every past origin of every company (backtest.walk_forward):
  revenue, annual and quarterly   the combination (median of the members in models.py)
  profit, annual                  the latest year held flat (naive)
  profit, quarterly               Theta without the quarterly pattern
Naive's estimate at the same origin is kept on every row, so "closer than holding the latest figure flat" is measured on the same forecasts.

The range rule. For each kind, frequency, horizon h and size bucket (SEBI style: Large = the 100 largest companies by market value, Mid = the next 150,
Small = the rest; 'All' = every company), the percentiles of ln(actual / estimate) over the rows where both are above zero. The page's range for a new
estimate F is F x exp(q_lo) .. F x exp(q_hi). The target is that about 80% of later results land inside.

Rolling window (lead review, 13 Dec 2026). Only the latest WINDOW_YEARS financial years of OUTCOMES count: the newest outcome year N (per kind and
frequency: the latest financial year, April to March, with at least MIN_ROWS one-period-ahead results) and the two before it. Annual rows go by their
outcome year's label, quarterly rows by the financial year their quarter ends in. Older outcomes (FY22 and FY23 on the data of Dec 2026: the rebound
after the pandemic, misses far larger and skewed upward) are left out of the ranges and of the accuracy figures, which describe the same window.

The percentile pair. Checked on later results: fitted on the three outcome years ending one year earlier (N-3 .. N-1) and checked on the newest year N.
10th-90th first; when fewer than 78% of year N's results fell inside, 7.5th-92.5th; when still fewer, 5th-95th. The pair never narrows as the horizon
grows (each horizon starts from the pair the one before needed). A horizon whose check cannot be made keeps that pair and is marked not checked.

Too few results. A horizon whose window holds fewer than MIN_ROWS results in all (long horizons: 5 years, 4 quarters ahead) does not fall back to older
years: it takes the last horizon with its own range and widens it by the square root of h / that horizon in log space (scaled_from), marked not checked.
The API pools a size bucket with fewer than MIN_ROWS rows ('All').
"""

from __future__ import annotations

import calendar
import math
from collections import defaultdict
from datetime import date
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from . import backtest as BT
from . import calibrate as CAL
from . import models as M

SHOWN: Dict[Tuple[str, str], str] = {("revenue", "annual"): "combination", ("revenue", "quarterly"): "combination",
                                     ("profit", "annual"): "naive", ("profit", "quarterly"): "theta_nsa"}
LABEL = {"combination": "Combination of tested models", "naive": "Latest year held flat", "theta_nsa": "Theta method, no quarterly pattern"}
LEVELS = (80, 85, 90)                                       # the nominal width of each percentile pair, in percent
QUANTILES = {80: (0.10, 0.90), 85: (0.075, 0.925), 90: (0.05, 0.95)}
TARGET_LEVEL = 80                                           # the share of later results the range aims to hold
MIN_COVERAGE = 78.0                                         # a held-out coverage below this moves to the next wider pair
MIN_ROWS = CAL.MIN_ROWS                                     # fewest log-ratios for a size bucket's own row (the API pools below it)
SIZES = ("Large", "Mid", "Small")
ALL = "All"
WINDOW_YEARS = 3                                            # outcome years the ranges and accuracy figures describe
MONTHS = {m: i for i, m in enumerate(calendar.month_abbr) if m}


@dataclass(frozen=True)
class CalRow:
    """One row of forecast_calibration."""
    kind: str
    freq: str
    h: int
    size: str
    q_lo: float
    q_hi: float
    level: int
    n: int                                  # log-ratios behind q_lo and q_hi (estimate and reported figure both above zero)
    coverage: Optional[float]               # % of later results inside the range fitted on earlier ones; None when not checkable
    mdape: Optional[float]                  # median absolute % error, reported figures above zero
    beats_naive_pct: Optional[float]        # % of estimates closer than the latest figure held flat; None for the flat estimate itself
    range_checked: bool
    companies: int = 0
    window_from: Optional[str] = None       # the outcome years the row describes, e.g. FY24 .. FY26
    window_to: Optional[str] = None
    scaled_from: Optional[int] = None       # set when the range is that horizon's range widened by sqrt(h / scaled_from)


def models_for(kind: str, freq: str) -> Tuple[Dict[str, BT.ModelFn], bool]:
    """The models walk_forward runs for one kind and frequency, and whether it adds the combination of them."""
    m = BT.PERIODS[freq]
    naive: BT.ModelFn = lambda y, h, ctx: M.naive(y, h)   # noqa: E731
    if kind == "revenue":
        members = M.QUARTERLY_MEMBERS if freq == "quarterly" else M.ANNUAL_MEMBERS
        fns = {k: (lambda name: (lambda y, h, ctx: M.run_model(name, y, h, m)))(k) for k in members}
        return {"naive": naive, **fns}, True
    if freq == "annual":
        return {"naive": naive}, False
    return {"naive": naive, "theta_nsa": lambda y, h, ctx: M.theta(y, h, m, deseasonalise=False)}, False


def estimate(kind: str, freq: str, y: Sequence[float], h: int) -> M.Forecast:
    """The shown model's estimate for the next h periods (the same arithmetic the test scores)."""
    m = BT.PERIODS[freq]
    if kind == "revenue":
        return M.combination(y, h, m)
    if freq == "annual":
        return M.naive(y, h)
    return M.theta(y, h, m, deseasonalise=False)


def scored_rows(companies: Iterable[BT.CompanyData]) -> List[BT.Row]:
    """Walk-forward rows of the shown models only (each carries naive's estimate at the same origin)."""
    out: List[BT.Row] = []
    for c in companies:
        for (kind, freq), shown in SHOWN.items():
            fns, combine = models_for(kind, freq)
            out += [r for r in BT.walk_forward(c, freq, kind, fns, combine=combine) if r.model == shown]
    return out


def _pct(v: Optional[float]) -> Optional[float]:
    return None if v is None or not math.isfinite(v) else round(float(v), 2)


def fy_label(fy: int) -> str:
    return f"FY{fy % 100:02d}"


def outcome_fy(r: BT.Row) -> Optional[int]:
    """The financial year (April to March; 2026 for FY26) of the row's outcome: annual rows by their label, quarterly rows by the quarter's end date
    (or its 'Sep 2026' label)."""
    if r.freq == "annual":
        n = BT._fy(r.outcome)
        return None if n is None else 2000 + n
    d: Optional[date] = None
    try:
        d = date.fromisoformat(str(r.outcome_end)[:10])
    except ValueError:
        parts = str(r.outcome).split()
        if len(parts) == 2 and parts[0] in MONTHS and parts[1].isdigit():
            d = date(int(parts[1]), MONTHS[parts[0]], 1)
    if d is None:
        return None
    return d.year + 1 if d.month >= 4 else d.year


def newest_year(rows: Sequence[Tuple[BT.Row, Optional[int]]]) -> Optional[int]:
    """The latest outcome year with at least MIN_ROWS one-period-ahead results (a few companies whose year ends early can reach a year the others have
    not reported yet); the latest year of all when none has that many."""
    counts: Dict[int, int] = defaultdict(int)
    for r, fy in rows:
        if fy is not None and r.h == 1:
            counts[fy] += 1
    full = [fy for fy, n in counts.items() if n >= MIN_ROWS]
    return max(full) if full else (max(counts) if counts else None)


def _check(fit: Sequence[BT.Row], test: Sequence[BT.Row], level: int) -> Optional[dict]:
    """Coverage of the newest year's results by the range fitted on the three years before it: {'All': %, size: %} (None where fewer than MIN_TEST
    results), or None when not checkable (fewer than MIN_FIT rows to fit on or MIN_TEST to check)."""
    lo, hi = QUANTILES[level]
    bands = CAL.fit(fit, True, low=lo, high=hi)
    cov = CAL.coverage(test, bands)
    if len(fit) < CAL.MIN_FIT or cov["n"] < CAL.MIN_TEST:
        return None
    out = {ALL: cov["coverage"]}
    for sz in SIZES:
        c = CAL.coverage([r for r in test if r.size == sz], bands)
        out[sz] = c["coverage"] if c["n"] >= CAL.MIN_TEST else None
    return out


def choose_level(fit: Sequence[BT.Row], test: Sequence[BT.Row], floor: int = LEVELS[0]) -> Tuple[int, Optional[dict]]:
    """(level, coverage by size at that level, or None when not checkable). Starts at `floor` (the level the horizon before needed)."""
    result: Optional[dict] = None
    level = floor
    for level in [lv for lv in LEVELS if lv >= floor]:
        result = _check(fit, test, level)
        if result is None:
            return floor, None
        if result[ALL] is not None and result[ALL] >= MIN_COVERAGE:
            return level, result
    return level, result


def _n_ratios(rows: Sequence[BT.Row]) -> int:
    return sum(1 for r in rows if r.actual > 0 and r.estimate > 0)


def calibrate(rows: Sequence[BT.Row]) -> List[CalRow]:
    """Table rows for every kind, frequency, horizon and size bucket (see the module note)."""
    by_kf: Dict[Tuple[str, str], List[Tuple[BT.Row, Optional[int]]]] = defaultdict(list)
    for r in rows:
        if SHOWN.get((r.kind, r.freq)) == r.model:
            by_kf[(r.kind, r.freq)].append((r, outcome_fy(r)))
    out: List[CalRow] = []
    for (kind, freq), tagged in sorted(by_kf.items()):
        newest = newest_year(tagged)
        if newest is None:
            continue
        first = newest - WINDOW_YEARS + 1
        wf, wt = fy_label(first), fy_label(newest)
        naive_model = SHOWN[(kind, freq)] == "naive"
        floor = LEVELS[0]
        base: Optional[CalRow] = None
        for h in range(1, BT.MAX_H[freq] + 1):
            hr = [(r, fy) for r, fy in tagged if r.h == h and fy is not None]
            win = [r for r, fy in hr if first <= fy <= newest]
            m_all = BT.metrics(win) if win else {}
            mdape_all = _pct(m_all.get("mdape")) if win else None
            beats_all = None if naive_model or not win else _pct(m_all.get("beat_naive"))
            if _n_ratios(win) < MIN_ROWS:
                if base is not None:
                    f = math.sqrt(h / base.h)
                    out.append(CalRow(kind, freq, h, ALL, base.q_lo * f, base.q_hi * f, base.level, _n_ratios(win), None, mdape_all, beats_all,
                                      False, len({r.symbol for r in win}), wf, wt, base.h))
                continue
            fit = [r for r, fy in hr if first - 1 <= fy <= newest - 1]
            test = [r for r, fy in hr if fy == newest]
            level, held = choose_level(fit, test, floor)
            floor = level
            lo, hi = QUANTILES[level]
            for size in (*SIZES, ALL):
                srs = win if size == ALL else [r for r in win if r.size == size]
                band = CAL.quantile_band(srs, low=lo, high=hi)
                if band is None:
                    continue
                m = BT.metrics(srs)
                row = CalRow(kind, freq, h, size, band.q_low, band.q_high, level, band.n, _pct(held.get(size)) if held else None,
                             _pct(m.get("mdape")), None if naive_model else _pct(m.get("beat_naive")), held is not None,
                             len({r.symbol for r in srs}), wf, wt)
                out.append(row)
                if size == ALL:
                    base = row
    return out


def pick(table: Dict[Tuple[str, str, int, str], CalRow], kind: str, freq: str, h: int, size: Optional[str]) -> Optional[CalRow]:
    """The row a company's range uses: its own size bucket when that has at least MIN_ROWS rows, else all companies pooled."""
    own = table.get((kind, freq, h, size)) if size in SIZES else None
    if own is not None and own.n >= MIN_ROWS:
        return own
    return table.get((kind, freq, h, ALL))


def band(row: Optional[CalRow], estimate: float) -> Optional[Tuple[float, float]]:
    """estimate x exp(q_lo) .. estimate x exp(q_hi); None for an estimate of zero or below, or without a row."""
    if row is None or not (isinstance(estimate, (int, float)) and math.isfinite(estimate) and estimate > 0):
        return None
    return estimate * math.exp(row.q_lo), estimate * math.exp(row.q_hi)


def sebi_sizes(symbols: Sequence[str], market_caps: Sequence[Optional[float]]) -> Dict[str, str]:
    """Large (the 100 largest by market value), Mid (101 to 250), Small (the rest), as in Part 1's test. Companies without a market value get none."""
    have = [(float(mc), s) for s, mc in zip(symbols, market_caps)
            if isinstance(mc, (int, float)) and not isinstance(mc, bool) and math.isfinite(mc) and mc > 0]
    have.sort(key=lambda t: (-t[0], t[1]))
    return {s: ("Large" if i < 100 else "Mid" if i < 250 else "Small") for i, (_mc, s) in enumerate(have)}
