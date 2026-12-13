"""The accuracy test behind the ranges on the forecast page (nightly job `forecast-calibrate`). Pure functions: companies in, table rows out.

What is tested. Only the models the page shows (docs/forecast/TEST.md, RECOMMENDATION), each from every past origin of every company (backtest.walk_forward):
  revenue, annual and quarterly   the combination (median of the members in models.py)
  profit, annual                  the latest year held flat (naive)
  profit, quarterly               Theta without the quarterly pattern
Naive's estimate at the same origin is kept on every row, so "closer than holding the latest figure flat" is measured on the same forecasts.

The range rule. For each kind, frequency, horizon h and size bucket (SEBI style: Large = the 100 largest companies by market value, Mid = the next 150,
Small = the rest; 'All' = every company), the percentiles of ln(actual / estimate) over the rows where both are above zero. The page's range for a new
estimate F is F x exp(q_lo) .. F x exp(q_hi). The target is that about 80% of later results land inside. The percentile pair is chosen per kind,
frequency and horizon by the held-out check (fitted on the earlier origins, checked on the later ones, calibrate.time_split): 10th-90th first; when
fewer than 78% of the later results fell inside, 7.5th-92.5th; when still fewer, 5th-95th. The pair never narrows as the horizon grows: each horizon
starts from the pair the horizon before it needed (estimates further ahead miss by more). A horizon whose check cannot be made (too few later
origins: in practice 5 years and 4 quarters ahead) keeps that pair and is marked not checked. The API pools a size bucket with fewer than MIN_ROWS
rows ('All').
"""

from __future__ import annotations

import math
from collections import defaultdict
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


def _check(rows: Sequence[BT.Row], level: int) -> Optional[dict]:
    """Held-out coverage at one percentile pair: {'all': %, size: %} (None where fewer than MIN_TEST later rows), or None when not checkable."""
    sp = CAL.time_split(rows)
    if sp is None:
        return None
    early, late, _cut = sp
    lo, hi = QUANTILES[level]
    bands = CAL.fit(early, True, low=lo, high=hi)
    cov = CAL.coverage(late, bands)
    if len(early) < CAL.MIN_FIT or cov["n"] < CAL.MIN_TEST:
        return None
    out = {ALL: cov["coverage"]}
    for sz in SIZES:
        c = CAL.coverage([r for r in late if r.size == sz], bands)
        out[sz] = c["coverage"] if c["n"] >= CAL.MIN_TEST else None
    return out


def choose_level(rows: Sequence[BT.Row], floor: int = LEVELS[0]) -> Tuple[int, Optional[dict]]:
    """(level, held-out coverage by size at that level, or None when not checkable). Starts at `floor` (the level the horizon before needed)."""
    result: Optional[dict] = None
    level = floor
    for level in [lv for lv in LEVELS if lv >= floor]:
        result = _check(rows, level)
        if result is None:
            return floor, None
        if result[ALL] is not None and result[ALL] >= MIN_COVERAGE:
            return level, result
    return level, result


def calibrate(rows: Sequence[BT.Row]) -> List[CalRow]:
    """Table rows for every kind, frequency, horizon and size bucket with at least one log-ratio (see the module note)."""
    groups: Dict[Tuple[str, str, int], List[BT.Row]] = defaultdict(list)
    for r in rows:
        if SHOWN.get((r.kind, r.freq)) == r.model:
            groups[(r.kind, r.freq, r.h)].append(r)
    out: List[CalRow] = []
    floor: Dict[Tuple[str, str], int] = {}
    for (kind, freq, h) in sorted(groups):
        rs = groups[(kind, freq, h)]
        level, held = choose_level(rs, floor.get((kind, freq), LEVELS[0]))
        floor[(kind, freq)] = level
        lo, hi = QUANTILES[level]
        naive_model = SHOWN[(kind, freq)] == "naive"
        for size in (*SIZES, ALL):
            srs = rs if size == ALL else [r for r in rs if r.size == size]
            band = CAL.quantile_band(srs, low=lo, high=hi)
            if band is None:
                continue
            m = BT.metrics(srs)
            out.append(CalRow(kind, freq, h, size, band.q_low, band.q_high, level, band.n,
                              _pct(held.get(size)) if held else None, _pct(m.get("mdape")),
                              None if naive_model else _pct(m.get("beat_naive")), held is not None, len({r.symbol for r in srs})))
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
