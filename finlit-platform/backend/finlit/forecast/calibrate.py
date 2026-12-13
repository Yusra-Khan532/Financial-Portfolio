"""Ranges from measured errors, in the style of split conformal prediction. Pure functions.

For each kind (revenue, profit), frequency, model and horizon, and by company size bucket where the bucket has enough rows, take the walk-forward
rows where both the estimate and the reported figure are above zero, and the log-ratio r = ln(actual / estimate). The 80% range for a new estimate F
is F x exp(q10) .. F x exp(q90), where q10 and q90 are the 10th and 90th percentiles of r. A size bucket with fewer than MIN_ROWS rows uses the
pooled figures of all sizes instead (and says so).

No range is given for an estimate of zero or below (a log-ratio is not defined). A reported loss (actual <= 0) cannot fall inside a range above zero:
in the coverage check it counts as outside the range, so the coverage is not flattered by leaving losses out.

Coverage check (held out by time, not at random): for each kind, frequency, model and horizon, the rows are ordered by the date of their origin; the
ranges are fitted on the earlier origins (about CALIB_SHARE of the rows) and checked on the later origins only. A check with fewer than MIN_FIT
earlier rows or MIN_TEST later rows is reported as not testable.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from .backtest import Row

LOW_Q, HIGH_Q = 0.10, 0.90
MIN_ROWS = 50          # fewest log-ratios for a size bucket's own range
CALIB_SHARE = 0.6      # share of rows (earliest origins) used to fit the ranges in the coverage check
MIN_TEST = 30          # fewest later rows for a coverage figure
MIN_FIT = 100          # fewest earlier rows to fit the ranges on in the coverage check


@dataclass(frozen=True)
class Band:
    q_low: float
    q_high: float
    n: int
    pooled: bool = False

    def range(self, estimate: float) -> Optional[Tuple[float, float]]:
        if not (estimate > 0 and math.isfinite(estimate)):
            return None
        return estimate * math.exp(self.q_low), estimate * math.exp(self.q_high)


def log_ratio(r: Row) -> Optional[float]:
    return math.log(r.actual / r.estimate) if r.actual > 0 and r.estimate > 0 else None


def quantile_band(rows: Sequence[Row], pooled: bool = False, low: float = LOW_Q, high: float = HIGH_Q) -> Optional[Band]:
    xs = [v for v in (log_ratio(r) for r in rows) if v is not None]
    if not xs:
        return None
    lo, hi = np.quantile(np.asarray(xs), [low, high])
    return Band(float(lo), float(hi), len(xs), pooled)


def fit(rows: Sequence[Row], by_size: bool = True, min_rows: int = MIN_ROWS, low: float = LOW_Q, high: float = HIGH_Q) -> Dict[tuple, Band]:
    """{(kind, freq, model, h, size): Band}, plus (kind, freq, model, h, "All") for every group. A size bucket with fewer than `min_rows`
    log-ratios gets the pooled band (pooled=True)."""
    groups: Dict[tuple, List[Row]] = defaultdict(list)
    for r in rows:
        groups[(r.kind, r.freq, r.model, r.h)].append(r)
    out: Dict[tuple, Band] = {}
    for g, rs in groups.items():
        allb = quantile_band(rs, low=low, high=high)
        if allb is None:
            continue
        out[g + ("All",)] = allb
        if not by_size:
            continue
        sizes: Dict[str, List[Row]] = defaultdict(list)
        for r in rs:
            sizes[r.size].append(r)
        for sz, srs in sizes.items():
            b = quantile_band(srs, low=low, high=high)
            out[g + (sz,)] = b if b is not None and b.n >= min_rows else Band(allb.q_low, allb.q_high, allb.n, True)
    return out


def band_for(bands: Dict[tuple, Band], r: Row, by_size: bool = True) -> Optional[Band]:
    g = (r.kind, r.freq, r.model, r.h)
    return (bands.get(g + (r.size,)) if by_size else None) or bands.get(g + ("All",))


def coverage(rows: Sequence[Row], bands: Dict[tuple, Band], by_size: bool = True) -> dict:
    """Share of rows whose reported figure fell inside the 80% range. Rows with no range (estimate <= 0, or no band) are counted apart."""
    inside = outside = no_range = loss_outside = 0
    for r in rows:
        b = band_for(bands, r, by_size)
        rg = b.range(r.estimate) if b else None
        if rg is None:
            no_range += 1
            continue
        if r.actual > 0 and rg[0] <= r.actual <= rg[1]:
            inside += 1
        else:
            outside += 1
            loss_outside += r.actual <= 0
    n = inside + outside
    return {"n": n, "inside": inside, "coverage": (inside / n * 100) if n else None, "no_range": no_range, "loss_outside": loss_outside}


def time_split(rows: Sequence[Row], share: float = CALIB_SHARE) -> Optional[Tuple[List[Row], List[Row], str]]:
    """(earlier rows, later rows, cutoff date). The cutoff is the origin date that puts the share of rows on the earlier side closest to `share`,
    preferring cutoffs that leave at least MIN_FIT rows to fit and MIN_TEST rows to check. None when every row has the same origin date."""
    if not rows:
        return None
    counts: Dict[str, int] = defaultdict(int)
    for r in rows:
        counts[r.origin_end] += 1
    dates = sorted(counts)
    if len(dates) < 2:
        return None
    total, run, options = len(rows), 0, []
    for d in dates[:-1]:
        run += counts[d]
        enough = run >= MIN_FIT and total - run >= MIN_TEST
        options.append((not enough, abs(run / total - share), d))
    cut = min(options)[2]
    early = [r for r in rows if r.origin_end <= cut]
    late = [r for r in rows if r.origin_end > cut]
    return early, late, cut


def held_out(rows: Sequence[Row], by_size: bool = True, low: float = LOW_Q, high: float = HIGH_Q) -> Dict[tuple, dict]:
    """{(kind, freq, model, h): {cutoff, n_fit, coverage on later origins, ...}} (see the module note). `low` and `high` set the percentiles
    (0.10 and 0.90 for an 80% range; a wider pair shows how much margin the later origins needed)."""
    groups: Dict[tuple, List[Row]] = defaultdict(list)
    for r in rows:
        groups[(r.kind, r.freq, r.model, r.h)].append(r)
    out: Dict[tuple, dict] = {}
    for g, rs in sorted(groups.items()):
        sp = time_split(rs)
        if sp is None:
            out[g] = {"testable": False, "why": "All origins share one date, so there is no later origin to test on."}
            continue
        early, late, cut = sp
        bands = fit(early, by_size, low=low, high=high)
        cov = coverage(late, bands, by_size)
        ok = cov["n"] >= MIN_TEST and len(early) >= MIN_FIT
        why = None if ok else (f"Only {len(early)} earlier rows to fit on (at least {MIN_FIT} needed)." if len(early) < MIN_FIT
                               else f"Only {cov['n']} later rows (at least {MIN_TEST} needed).")
        out[g] = {"testable": ok, "why": why, "cutoff": cut,
                  "n_fit": len(early), **cov}
    return out
