"""The accuracy test behind the ranges on the forecast page (nightly job `forecast-calibrate`). Pure functions: companies in, table rows out.

What is tested. Only the models the page shows (docs/forecast/TEST.md, RECOMMENDATION), each from every past origin of every company (backtest.walk_forward):
  revenue, annual and quarterly   the combination (median of the members in models.py)
  profit, annual                  each year's revenue estimate x the company's median net margin of its latest 3 years (rev_margin; the owner's
                                  decision of 15 Dec 2026: holding the latest year flat, shown until then, gave every company 0% profit and EPS growth)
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

Company-scaled ranges (lead review, 13 Dec 2026). The pooled rule gives a steady company and a volatile one the same relative width. The scaled rule
divides each miss by the company's own spread: sd = the standard deviation of its yearly log changes (year on year; quarters: the same quarter a year
earlier) from the values up to the origin only (backtest.yearly_sd, at least 3 changes), raised to the floor (the 25th percentile of the spreads in the
window), or the median spread where the company has too few changes. Score = ln(actual / estimate) / (sd x sqrt(h)); the range is
estimate x exp(q x sd x sqrt(h)), with the same window, percentile pairs, sizes and check. Both rules are checked on the newest year; per horizon the
scaled rule is used only where it holds MIN_COVERAGE overall and MIN_TERCILE in each third of companies by spread, and its median width (top / bottom)
is smaller. A horizon that cannot be checked keeps the rule of the horizon before (pooled at the first). The page shows no range whose top is more
than MAX_WIDTH times its bottom.
"""

from __future__ import annotations

import calendar
import math
from collections import defaultdict
from datetime import date
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np

from . import backtest as BT
from . import calibrate as CAL
from . import models as M

SHOWN: Dict[Tuple[str, str], str] = {("revenue", "annual"): "combination", ("revenue", "quarterly"): "combination",
                                     ("profit", "annual"): "rev_margin", ("profit", "quarterly"): "theta_nsa"}
# The models shown before the table recorded its model (migration 248): a stored row without a model is of these. A row whose model is not the one
# shown now is not used (the API then says the range appears after tonight's test), so a changed model never borrows another model's ranges.
LEGACY_SHOWN: Dict[Tuple[str, str], str] = {("revenue", "annual"): "combination", ("revenue", "quarterly"): "combination",
                                            ("profit", "annual"): "naive", ("profit", "quarterly"): "theta_nsa"}
LABEL = {"combination": "Combination of tested models", "naive": "Latest year held flat", "theta_nsa": "Theta method, no quarterly pattern",
         "rev_margin": "Revenue estimate x recent net margin"}
LEVELS = (80, 85, 90)                                       # the nominal width of each percentile pair, in percent
QUANTILES = {80: (0.10, 0.90), 85: (0.075, 0.925), 90: (0.05, 0.95)}
TARGET_LEVEL = 80                                           # the share of later results the range aims to hold
MIN_COVERAGE = 78.0                                         # a held-out coverage below this moves to the next wider pair
MIN_ROWS = CAL.MIN_ROWS                                     # fewest log-ratios for a size bucket's own row (the API pools below it)
SIZES = ("Large", "Mid", "Small")
ALL = "All"
WINDOW_YEARS = 3                                            # outcome years the ranges and accuracy figures describe
MONTHS = {m: i for i, m in enumerate(calendar.month_abbr) if m}
POOLED, SCALED = "pooled", "scaled"
SPREAD_FLOOR_Q = 0.25                                       # the floor of a company's spread: this percentile of all companies' spreads
MIN_TERCILE = 75.0                                          # scaled ranges need this coverage in each spread tercile, too
MAX_WIDTH = 3.0                                             # a range whose top is more than this many times its bottom is not shown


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
    method: str = "pooled"                  # 'pooled': q_lo, q_hi are of ln(actual / estimate); 'scaled': of that / (spread x sqrt(h))
    spread_floor: Optional[float] = None    # the lowest spread a scaled range uses (25th percentile of the companies' own, in the window)
    spread_typical: Optional[float] = None  # the spread used for a company whose own is not known (the median)
    model: Optional[str] = None             # the model the row measures (SHOWN); None on rows stored before migration 248 (LEGACY_SHOWN)


def models_for(kind: str, freq: str) -> Tuple[Dict[str, BT.ModelFn], bool]:
    """The models walk_forward runs for one kind and frequency, and whether it adds the combination of them."""
    m = BT.PERIODS[freq]
    naive: BT.ModelFn = lambda y, h, ctx: M.naive(y, h)   # noqa: E731
    if kind == "revenue":
        members = M.QUARTERLY_MEMBERS if freq == "quarterly" else M.ANNUAL_MEMBERS
        fns = {k: (lambda name: (lambda y, h, ctx: M.run_model(name, y, h, m)))(k) for k in members}
        return {"naive": naive, **fns}, True
    if freq == "annual":
        return {"naive": naive, "rev_margin": BT.rev_margin_model}, False
    return {"naive": naive, "theta_nsa": lambda y, h, ctx: M.theta(y, h, m, deseasonalise=False)}, False


def estimate(kind: str, freq: str, y: Sequence[float], h: int, rev: Optional[BT.RevenueWindow] = None,
             labels: Optional[Sequence[str]] = None) -> M.Forecast:
    """The shown model's estimate for the next h periods (the same arithmetic the test scores). Yearly profit needs `rev`, the company's revenue up
    to the same year (backtest.revenue_window); `labels` only name the margin years in the method note."""
    m = BT.PERIODS[freq]
    if kind == "revenue":
        return M.combination(y, h, m)
    if freq == "annual":
        return BT.profit_from_revenue(y, h, rev, labels)
    return M.theta(y, h, m, deseasonalise=False)


def current(table: Dict[Tuple[str, str, int, str], "CalRow"]) -> Dict[Tuple[str, str, int, str], "CalRow"]:
    """Only the rows of the models shown now (a row stored before migration 248 has no model: LEGACY_SHOWN says which it measured)."""
    return {k: r for k, r in table.items() if (r.model or LEGACY_SHOWN.get((r.kind, r.freq))) == SHOWN.get((r.kind, r.freq))}


def _n_companies(rows: Sequence[BT.Row]) -> int:
    """Companies behind the estimates counted in `n`: only rows with a usable log-ratio (a loss year has none), so the count can never
    exceed the number of estimates (lead review, 13 Dec 2026: "238 estimates from 286 companies")."""
    return len({r.symbol for r in rows if CAL.log_ratio(r) is not None})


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
        # #899: a year is now labelled by the year it ends in (a Sep 2026 year is "FY26"), so the April-March bucket is read from its end date
        # when stored, as for a quarter; the label (the same for March years) only when it is not
        try:
            e = date.fromisoformat(str(r.outcome_end)[:10])
            return e.year + 1 if e.month >= 4 else e.year
        except ValueError:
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


def spread_stats(rows: Sequence[BT.Row]) -> Tuple[Optional[float], Optional[float]]:
    """(floor, typical): the 25th percentile and the median of the companies' own spreads (Row.vol), one per company and origin."""
    seen = {(r.symbol, r.origin_end): r.vol for r in rows if r.vol is not None and r.vol > 0}
    if not seen:
        return None, None
    xs = np.asarray(list(seen.values()), dtype=float)
    return float(np.quantile(xs, SPREAD_FLOOR_Q)), float(np.median(xs))


def spread(vol: Optional[float], floor: Optional[float], typical: Optional[float]) -> Optional[float]:
    """The spread a range is scaled by: the company's own, raised to the floor; the typical company's when its own is not known."""
    if vol is None or not (isinstance(vol, (int, float)) and math.isfinite(vol) and vol > 0):
        return typical
    return max(float(vol), floor) if floor is not None else float(vol)


def _unit(method: str, h: int, sd: Optional[float]) -> Optional[float]:
    """What a percentile of the score is multiplied by to give a log-ratio: 1 for pooled ranges, spread x sqrt(h) for scaled ones."""
    if method == POOLED:
        return 1.0
    return sd * math.sqrt(h) if sd is not None and sd > 0 else None


def _score(r: BT.Row, method: str, stats: Tuple[Optional[float], Optional[float]]) -> Optional[float]:
    lr = CAL.log_ratio(r)
    k = _unit(method, r.h, spread(r.vol, *stats)) if lr is not None else None
    return None if k is None else lr / k   # type: ignore[operator]


def _fit(rows: Sequence[BT.Row], method: str, stats, lo: float, hi: float) -> Dict[str, Tuple[float, float, int]]:
    """{size: (q_lo, q_hi, n)} of the score, plus 'All'; a size with fewer than MIN_ROWS scores has none (the check then uses All), as CAL.fit."""
    by: Dict[str, List[float]] = defaultdict(list)
    for r in rows:
        v = _score(r, method, stats)
        if v is not None:
            by[r.size].append(v)
            by[ALL].append(v)
    out = {}
    for size, xs in by.items():
        if size == ALL or len(xs) >= MIN_ROWS:
            a, b = np.quantile(np.asarray(xs), [lo, hi])
            out[size] = (float(a), float(b), len(xs))
    return out


def _check(fit: Sequence[BT.Row], test: Sequence[BT.Row], level: int, method: str = POOLED) -> Optional[dict]:
    """Coverage of the newest year's results by the range fitted on the three years before it: {'All': %, size: % (None where fewer than MIN_TEST
    results), 'terciles': [low, mid, high spread] %, 'width': median hi / lo, 'n'}, or None when not checkable (fewer than MIN_FIT rows to fit on or
    MIN_TEST to check). A reported loss counts as outside; an estimate of zero or below has no range and is not counted. The spread terciles use the
    same spreads for both methods (floor and typical from the rows fitted on)."""
    lo, hi = QUANTILES[level]
    stats = spread_stats(fit)
    bands = _fit(fit, method, stats, lo, hi)
    checked = []                                            # (size, spread, inside, hi / lo)
    for r in test:
        b = bands.get(r.size) or bands.get(ALL)
        sd = spread(r.vol, *stats)
        k = _unit(method, r.h, sd)
        if b is None or k is None or not (r.estimate > 0 and math.isfinite(r.estimate)):
            continue
        a, z = r.estimate * math.exp(b[0] * k), r.estimate * math.exp(b[1] * k)
        checked.append((r.size, sd, r.actual > 0 and a <= r.actual <= z, z / a))
    if len(fit) < CAL.MIN_FIT or len(checked) < CAL.MIN_TEST:
        return None

    def cov(items) -> Optional[float]:
        return sum(1 for x in items if x[2]) / len(items) * 100 if items else None
    out: dict = {ALL: cov(checked), "n": len(checked), "width": float(np.median([x[3] for x in checked]))}
    for sz in SIZES:
        its = [x for x in checked if x[0] == sz]
        out[sz] = cov(its) if len(its) >= CAL.MIN_TEST else None
    sds = [x[1] for x in checked if x[1] is not None]
    if len(sds) >= 3:
        c1, c2 = np.quantile(np.asarray(sds), [1 / 3, 2 / 3])
        parts = ([x for x in checked if x[1] is not None and x[1] <= c1], [x for x in checked if x[1] is not None and c1 < x[1] <= c2],
                 [x for x in checked if x[1] is not None and x[1] > c2])
        out["terciles"] = [cov(p) for p in parts]
    else:
        out["terciles"] = [None, None, None]
    return out


def choose_level(fit: Sequence[BT.Row], test: Sequence[BT.Row], floor: int = LEVELS[0], method: str = POOLED) -> Tuple[int, Optional[dict]]:
    """(level, coverage by size at that level, or None when not checkable). Starts at `floor` (the level the horizon before needed)."""
    result: Optional[dict] = None
    level = floor
    for level in [lv for lv in LEVELS if lv >= floor]:
        result = _check(fit, test, level, method)
        if result is None:
            return floor, None
        if result[ALL] is not None and result[ALL] >= MIN_COVERAGE:
            return level, result
    return level, result


def scaled_wins(pooled: Optional[dict], scaled: Optional[dict]) -> Tuple[bool, str]:
    """The adoption rule (lead review, 13 Dec 2026): scaled ranges only where the newest year's check holds MIN_COVERAGE overall and
    MIN_TERCILE in each spread tercile, and their median width (hi / lo) is smaller than the pooled ranges'. (adopt, why)."""
    if scaled is None or pooled is None:
        return False, "not checkable"
    if scaled[ALL] is None or scaled[ALL] < MIN_COVERAGE:
        return False, f"coverage {scaled[ALL]:.1f}% under {MIN_COVERAGE:.0f}%" if scaled[ALL] is not None else "no coverage"
    low = [t for t in scaled["terciles"] if t is None or t < MIN_TERCILE]
    if low:
        return False, f"a spread tercile under {MIN_TERCILE:.0f}%"
    if not scaled["width"] < pooled["width"]:
        return False, "not narrower"
    return True, "holds coverage and narrower"


def _n_ratios(rows: Sequence[BT.Row]) -> int:
    return sum(1 for r in rows if r.actual > 0 and r.estimate > 0)


def calibrate(rows: Sequence[BT.Row], report: Optional[list] = None) -> List[CalRow]:
    """Table rows for every kind, frequency, horizon and size bucket (see the module note). `report` (optional) receives the comparison of the two
    methods per kind, frequency and horizon (docs/forecast/TEST.md)."""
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
        stats = spread_stats([r for r, fy in tagged if fy is not None and first <= fy <= newest])
        floors = {POOLED: LEVELS[0], SCALED: LEVELS[0]}
        method = POOLED
        base: Optional[CalRow] = None
        for h in range(1, BT.MAX_H[freq] + 1):
            hr = [(r, fy) for r, fy in tagged if r.h == h and fy is not None]
            win = [r for r, fy in hr if first <= fy <= newest]
            m_all = BT.metrics(win) if win else {}
            mdape_all = _pct(m_all.get("mdape")) if win else None
            beats_all = None if naive_model or not win else _pct(m_all.get("beat_naive"))
            if _n_ratios(win) < MIN_ROWS:
                if base is not None:
                    f = math.sqrt(h / base.h) if base.method == POOLED else 1.0   # a scaled score already grows with sqrt(h)
                    out.append(CalRow(kind, freq, h, ALL, base.q_lo * f, base.q_hi * f, base.level, _n_ratios(win), None, mdape_all, beats_all,
                                      False, _n_companies(win), wf, wt, base.h, base.method, base.spread_floor, base.spread_typical,
                                      SHOWN[(kind, freq)]))
                continue
            fit = [r for r, fy in hr if first - 1 <= fy <= newest - 1]
            test = [r for r, fy in hr if fy == newest]
            got = {}
            for mth in (POOLED, SCALED):
                got[mth] = choose_level(fit, test, floors[mth], mth)
                floors[mth] = got[mth][0]
            adopt, why = scaled_wins(got[POOLED][1], got[SCALED][1])
            if adopt:
                method = SCALED
            elif got[POOLED][1] is not None and got[SCALED][1] is not None:
                method = POOLED
            # not checkable: the method the horizon before used
            if method == SCALED and stats[1] is None:
                method = POOLED
            level, held = got[method]
            if report is not None:
                report.append({"kind": kind, "freq": freq, "h": h, "chosen": method, "why": why,
                               **{mth: {"level": got[mth][0], **(got[mth][1] or {})} for mth in (POOLED, SCALED)}})
            lo, hi = QUANTILES[level]
            for size in (*SIZES, ALL):
                srs = win if size == ALL else [r for r in win if r.size == size]
                scores = [v for v in (_score(r, method, stats) for r in srs) if v is not None]
                if not scores:
                    continue
                qa, qb = np.quantile(np.asarray(scores), [lo, hi])
                m = BT.metrics(srs)
                row = CalRow(kind, freq, h, size, float(qa), float(qb), level, len(scores), _pct(held.get(size)) if held else None,
                             _pct(m.get("mdape")), None if naive_model else _pct(m.get("beat_naive")), held is not None,
                             _n_companies(srs), wf, wt, None, method, stats[0], stats[1], SHOWN[(kind, freq)])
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


def band(row: Optional[CalRow], estimate: float, sd: Optional[float] = None) -> Optional[Tuple[float, float]]:
    """Pooled: estimate x exp(q_lo) .. estimate x exp(q_hi). Scaled: estimate x exp(q x sd x sqrt(h)), sd the company's spread (spread()). None for
    an estimate of zero or below, without a row, or for a scaled row without a spread."""
    if row is None or not (isinstance(estimate, (int, float)) and math.isfinite(estimate) and estimate > 0):
        return None
    k = _unit(row.method, row.h, sd)
    if k is None:
        return None
    return estimate * math.exp(row.q_lo * k), estimate * math.exp(row.q_hi * k)


def too_wide(rg: Optional[Tuple[float, float]]) -> bool:
    return rg is not None and rg[1] > MAX_WIDTH * rg[0]


def sebi_sizes(symbols: Sequence[str], market_caps: Sequence[Optional[float]]) -> Dict[str, str]:
    """Large (the 100 largest by market value), Mid (101 to 250), Small (the rest), as in Part 1's test. Companies without a market value get none."""
    have = [(float(mc), s) for s, mc in zip(symbols, market_caps)
            if isinstance(mc, (int, float)) and not isinstance(mc, bool) and math.isfinite(mc) and mc > 0]
    have.sort(key=lambda t: (-t[0], t[1]))
    return {s: ("Large" if i < 100 else "Mid" if i < 250 else "Small") for i, (_mc, s) in enumerate(have)}
