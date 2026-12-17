"""Statistical estimates for one series of reported figures (revenue or profit), oldest first. Pure functions: no I/O.

Every model takes the series `y` and a horizon `h` (the number of periods to estimate) and returns a Forecast: either `values` (h estimates, in the
units of the series) or `reason` (why no estimate was made, in plain English). `method` says how the estimate was made, including any fallback.

Growth or change. When every value is above zero, the models work on the logarithm of the values, so a trend is a growth rate and an estimate is never
below zero. When any value is zero or negative (a loss year), a growth rate is not defined, so the models work on the values themselves: a trend is a
change in crore per period. The `method` note says which was used.

Models
  naive            the last value, held flat.
  drift            the past compound growth rate (CAGR) carried on. Same arithmetic as the company card (frontend/src/lib/forecast.ts):
                   rate = (last / first) ** (1 / periods) - 1, estimate k = last * (1 + rate) ** k. Only the two ends count, as on the card.
                   When the first or last value is zero or a loss: the average change per period carried on (last + k * (last - first) /
                   periods), unless `strict` is set, which refuses as the card does.
  damped_trend     Holt's linear trend with damping. Level and trend are updated after each period; the trend fades by a factor phi each period ahead.
                   alpha, beta and phi are chosen on a fixed grid to give the smallest sum of squared one-period-ahead errors (in log space when
                   positive).
  theta            the classic Theta method (Assimakopoulos and Nikolopoulos, 2000), in the form of Hyndman and Billah (2003): simple exponential
                   smoothing plus half the slope of a straight line fitted to the series.
  seasonal_naive   quarters only: the same quarter a year earlier, scaled by the growth of the last four quarters against the four before them
                   (trailing twelve months against the twelve months before). With a loss in the last eight quarters: the same quarter a year earlier
                   plus the average change per quarter between those two twelve-month totals. `scaled=False` gives the plain version (no scaling).
  combination      the median of the members that gave an estimate (annual: drift, damped trend, Theta; quarterly: damped trend, Theta, seasonal naive).
  rev_margin       yearly net profit only (the owner's decision of 15 Dec 2026, KNOWN-ISSUES "cz"): each year's revenue estimate (the combination) times
                   the company's own recent net margin, the median of net profit / revenue over its latest MARGIN_YEARS reported years (fewer when fewer
                   are reported). Where there is no revenue estimate, no margin can be worked out, or the median margin is zero or below, it holds the
                   latest year flat (naive) and says why. The caller passes the revenue estimate (backtest.profit_from_revenue), so the page and the
                   nightly test use one rule.

Seasonality (quarters, m = 4). Damped trend and Theta remove a quarterly pattern first when the series has at least two full years (8 quarters).
The pattern is the average gap between each quarter and a centred four-quarter moving average (log space when positive); it is added back to the
estimates. The classic Theta method removes it only when a significance test passes, but with 8 to 12 quarters that test almost never passes even on
a clearly seasonal series, so the pattern is always removed here. It rests on one to two years of quarters, so it is rough. `deseasonalise=False`
skips it.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

# Fewest values each model needs. Damped trend fits three parameters, so it needs at least three one-period errors (four values). Theta fits a line and
# a smoothing weight; four values keep it comparable with damped trend. Seasonal naive with scaling needs two full years (8 quarters).
MIN_POINTS = {"naive": 1, "drift": 2, "damped_trend": 4, "theta": 4}

# The fitting grids. A fixed grid gives the same answer on every machine and is fast enough for thousands of short series.
DAMPED_ALPHA = np.round(np.linspace(0.05, 1.0, 20), 4)
DAMPED_BETA_SHARE = np.round(np.linspace(0.0, 1.0, 11), 4)     # beta = share x alpha, so beta never exceeds alpha
DAMPED_PHI = np.array([0.80, 0.85, 0.90, 0.95, 0.98])
SES_ALPHA = np.round(np.linspace(0.02, 1.0, 50), 4)

LOG_NOTE = "Fitted on the logarithm of the values (all values are above zero), so the trend is a growth rate."
SIGNED_NOTE = ("At least one value is zero or negative (a loss), so a growth rate is not defined. Fitted on the values themselves: the trend is a "
               "change in crore per period.")


@dataclass(frozen=True)
class Forecast:
    model: str
    values: Optional[Tuple[float, ...]] = None
    reason: Optional[str] = None
    method: str = ""

    @property
    def ok(self) -> bool:
        return self.values is not None


def _refuse(model: str, reason: str) -> Forecast:
    return Forecast(model, None, reason, "")


def _done(model: str, values: Sequence[float], method: str) -> Forecast:
    vals = tuple(float(v) for v in values)
    if not all(math.isfinite(v) for v in vals):
        return _refuse(model, "The calculation did not give a finite number, so no estimate is shown.")
    return Forecast(model, vals, None, method)


def check(y: Sequence[Optional[float]], h: int, need: int, model: str) -> Tuple[Optional[np.ndarray], Optional[str]]:
    """The series as floats, or the reason it cannot be used: a missing or non-finite value, too few values, or a bad horizon."""
    if not isinstance(h, int) or isinstance(h, bool) or h < 1:
        return None, "The number of periods to estimate must be a whole number of at least 1."
    vals = list(y) if y is not None else []
    for i, v in enumerate(vals):
        if v is None or isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            return None, f"Value {i + 1} of {len(vals)} is missing; the models need an unbroken series."
    if len(vals) < need:
        return None, f"Needs at least {need} reported values for the {model.replace('_', ' ')} model; {len(vals)} given."
    return np.asarray(vals, dtype=float), None


def positive(x: np.ndarray) -> bool:
    return bool(np.all(x > 0))


# ------------------------------------------------------------------------------------------------- seasonality
def seasonal_index(x: np.ndarray, m: int) -> Optional[np.ndarray]:
    """Additive seasonal index per position (position = index % m from the first value), from the gaps to a centred moving average (2 x m for even m).
    The indices sum to zero. None when the series has fewer than two full cycles."""
    n = len(x)
    if m < 2 or n < 2 * m:
        return None
    half = m // 2
    gaps: Dict[int, List[float]] = {j: [] for j in range(m)}
    for t in range(half, n - half):
        if m % 2 == 0:
            w = x[t - half:t + half + 1].copy()
            cma = (0.5 * w[0] + w[1:-1].sum() + 0.5 * w[-1]) / m
        else:
            cma = x[t - half:t + half + 1].mean()
        gaps[t % m].append(float(x[t] - cma))
    if any(not g for g in gaps.values()):
        return None
    idx = np.array([float(np.mean(gaps[j])) for j in range(m)])
    return idx - idx.mean()


def _deseason(x: np.ndarray, m: int, on: bool = True) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    s = seasonal_index(x, m) if m > 1 and on else None
    if s is None:
        return x, None
    return x - s[np.arange(len(x)) % m], s


def _reseason(f: np.ndarray, s: Optional[np.ndarray], n: int, m: int) -> np.ndarray:
    if s is None:
        return f
    return f + s[(np.arange(1, len(f) + 1) + n - 1) % m]


def _space(y: np.ndarray) -> Tuple[np.ndarray, bool]:
    return (np.log(y), True) if positive(y) else (y.copy(), False)


def _back(f: np.ndarray, logged: bool) -> np.ndarray:
    return np.exp(f) if logged else f


def _season_note(s: Optional[np.ndarray], m: int) -> str:
    if m < 2:
        return ""
    return " A quarterly pattern was removed before fitting and added back." if s is not None else " No quarterly pattern was removed (fewer than 8 quarters, or switched off)."


# ------------------------------------------------------------------------------------------------- naive and drift
def naive(y: Sequence[float], h: int) -> Forecast:
    x, why = check(y, h, MIN_POINTS["naive"], "naive")
    if why:
        return _refuse("naive", why)
    return _done("naive", [x[-1]] * h, "The latest reported value, held flat.")


def drift(y: Sequence[float], h: int, span: Optional[int] = None, strict: bool = False) -> Forecast:
    """The past CAGR over the last `span` periods (all of them when None), carried on for h periods: last * (1 + rate) ** k."""
    if span is not None and (not isinstance(span, int) or span < 1):
        return _refuse("drift", "The growth window must be at least one period.")
    need = (span + 1) if span else MIN_POINTS["drift"]
    x, why = check(y, h, need, "drift")
    if why:
        return _refuse("drift", why.replace("drift model", f"growth over {span} periods") if span else why)
    w = x[-(span + 1):] if span else x
    periods = len(w) - 1
    a, b = float(w[0]), float(w[-1])
    if a > 0 and b > 0:
        rate = (b / a) ** (1 / periods) - 1
        return _done("drift", [b * (1 + rate) ** k for k in range(1, h + 1)],
                     f"Compound growth over the last {periods} periods ({rate * 100:+.2f}% a period), carried on.")
    if strict:
        first_or_last = "first" if a <= 0 else "last"
        return _refuse("drift", f"Not worked out: the {first_or_last} value of the window was {'a loss' if min(a, b) < 0 else 'zero'}, "
                                "and a growth rate needs values above zero at both ends.")
    step = (b - a) / periods
    return _done("drift", [b + k * step for k in range(1, h + 1)],
                 f"A value at an end of the window is zero or negative (a loss), so a growth rate is not defined. The average change over the last "
                 f"{periods} periods ({step:+.2f} a period) is carried on instead.")


# ------------------------------------------------------------------------------------------------- damped trend
def damped_fit(x: np.ndarray) -> Tuple[float, float, float, float, float]:
    """(alpha, beta, phi, level, trend) for Holt's damped trend, fitted on a grid by the smallest sum of squared one-step errors.
    Start: level = x[0], trend = x[1] - x[0]. Updates: e = x[t] - (l + phi b); l = l + phi b + alpha e; b = phi b + beta e."""
    A, Bs, P = np.meshgrid(DAMPED_ALPHA, DAMPED_BETA_SHARE, DAMPED_PHI, indexing="ij")
    a, p = A.ravel(), P.ravel()
    b_ = (Bs * A).ravel()
    lev = np.full(a.shape, x[0])
    tr = np.full(a.shape, x[1] - x[0])
    sse = np.zeros(a.shape)
    for t in range(1, len(x)):
        fc = lev + p * tr
        e = x[t] - fc
        sse += e * e
        lev = fc + a * e
        tr = p * tr + b_ * e
    i = int(np.argmin(sse))
    return float(a[i]), float(b_[i]), float(p[i]), float(lev[i]), float(tr[i])


def damped_trend(y: Sequence[float], h: int, m: int = 1, deseasonalise: bool = True) -> Forecast:
    x0, why = check(y, h, MIN_POINTS["damped_trend"], "damped_trend")
    if why:
        return _refuse("damped_trend", why)
    x, logged = _space(x0)
    xs, s = _deseason(x, m, deseasonalise)
    alpha, beta, phi, lev, tr = damped_fit(xs)
    f = np.array([lev + sum(phi ** i for i in range(1, k + 1)) * tr for k in range(1, h + 1)])
    f = _back(_reseason(f, s, len(x), m), logged)
    note = (LOG_NOTE if logged else SIGNED_NOTE) + f" Damped trend fitted: alpha {alpha:.2f}, beta {beta:.2f}, phi {phi:.2f}." + _season_note(s, m)
    return _done("damped_trend", f, note)


# ------------------------------------------------------------------------------------------------- Theta
def ses_fit(x: np.ndarray) -> Tuple[float, float]:
    """(alpha, last level) for simple exponential smoothing, level starting at x[0], alpha chosen on a grid by the smallest one-step squared error."""
    lev = np.full(SES_ALPHA.shape, x[0])
    sse = np.zeros(SES_ALPHA.shape)
    for t in range(1, len(x)):
        e = x[t] - lev
        sse += e * e
        lev = lev + SES_ALPHA * e
    i = int(np.argmin(sse))
    return float(SES_ALPHA[i]), float(lev[i])


def theta(y: Sequence[float], h: int, m: int = 1, deseasonalise: bool = True) -> Forecast:
    """Estimate k = SES level + (slope / 2) x ((k - 1) + (1 - (1 - alpha) ** n) / alpha), slope from a straight line fitted to the n values."""
    x0, why = check(y, h, MIN_POINTS["theta"], "theta")
    if why:
        return _refuse("theta", why)
    x, logged = _space(x0)
    xs, s = _deseason(x, m, deseasonalise)
    n = len(xs)
    slope = float(np.polyfit(np.arange(n, dtype=float), xs, 1)[0])
    alpha, lev = ses_fit(xs)
    f = np.array([lev + slope / 2 * ((k - 1) + (1 - (1 - alpha) ** n) / alpha) for k in range(1, h + 1)])
    f = _back(_reseason(f, s, n, m), logged)
    note = (LOG_NOTE if logged else SIGNED_NOTE) + f" Theta: smoothing weight {alpha:.2f}, half the fitted slope added." + _season_note(s, m)
    return _done("theta", f, note)


# ------------------------------------------------------------------------------------------------- seasonal naive
def seasonal_naive(y: Sequence[float], h: int, m: int = 4, scaled: bool = True) -> Forecast:
    """The same quarter a year earlier; scaled by the trailing-four-quarter growth when `scaled` (see the module note). Estimates beyond one year
    repeat the step (the growth factor is applied once per year ahead)."""
    model = "seasonal_naive" if scaled else "seasonal_naive_plain"
    need = 2 * m if scaled else m
    x, why = check(y, h, need, model)
    if why:
        return _refuse(model, why.replace(f"for the {model.replace('_', ' ')} model", f"({need // m} full years of quarters)"))
    n = len(x)
    same = [float(x[n - m + (k - 1) % m]) for k in range(1, h + 1)]
    years = [(k - 1) // m + 1 for k in range(1, h + 1)]
    if not scaled:
        return _done(model, same, "The same quarter a year earlier.")
    s1, s0 = float(x[-m:].sum()), float(x[-2 * m:-m].sum())
    if positive(x[-2 * m:]):
        g = s1 / s0
        return _done(model, [v * g ** yr for v, yr in zip(same, years)],
                     f"The same quarter a year earlier, times the growth of the last four quarters against the four before ({(g - 1) * 100:+.2f}%).")
    step = (s1 - s0) / m
    return _done(model, [v + yr * step for v, yr in zip(same, years)],
                 "A quarter in the last two years was zero or a loss, so a growth rate is not defined. The same quarter a year earlier plus the "
                 f"average change per quarter between the last two twelve-month totals ({step:+.2f}).")


# ------------------------------------------------------------------------------------------------- combination
ANNUAL_MEMBERS = ("drift", "damped_trend", "theta")
QUARTERLY_MEMBERS = ("damped_trend", "theta", "seasonal_naive")


def run_model(name: str, y: Sequence[float], h: int, m: int = 1) -> Forecast:
    """Any single model by name. m = 1 for years, 4 for quarters."""
    fns: Dict[str, Callable[[], Forecast]] = {
        "naive": lambda: naive(y, h),
        "drift": lambda: drift(y, h),
        "damped_trend": lambda: damped_trend(y, h, m),
        "theta": lambda: theta(y, h, m),
        "seasonal_naive": lambda: seasonal_naive(y, h, m if m > 1 else 4),
        "seasonal_naive_plain": lambda: seasonal_naive(y, h, m if m > 1 else 4, scaled=False),
        "combination": lambda: combination(y, h, m),
    }
    if name not in fns:
        return _refuse(name, f"Unknown model: {name}.")
    return fns[name]()


def combination(y: Sequence[float], h: int, m: int = 1, members: Optional[Sequence[str]] = None,
                given: Optional[Dict[str, Forecast]] = None) -> Forecast:
    """The median, period by period, of the members that gave an estimate. Needs at least two. `given` reuses estimates already made."""
    names = tuple(members) if members else (QUARTERLY_MEMBERS if m > 1 else ANNUAL_MEMBERS)
    got = {k: (given[k] if given and k in given else run_model(k, y, h, m)) for k in names}
    ok = {k: f for k, f in got.items() if f.ok and f.values is not None and len(f.values) >= h}
    if len(ok) < 2:
        missing = "; ".join(f"{k.replace('_', ' ')}: {f.reason}" for k, f in got.items() if not f.ok)
        return _refuse("combination", f"Needs estimates from at least two models; {len(ok)} gave one. {missing}".strip())
    arr = np.array([list(f.values[:h]) for f in ok.values()])   # type: ignore[index]
    used = ", ".join(k.replace("_", " ") for k in ok)
    return _done("combination", np.median(arr, axis=0), f"Median of {len(ok)} models ({used}), period by period.")


# ------------------------------------------------------------------------------------------------- net profit from revenue x margin
# The margin is the MEDIAN of the latest three reported years' net margins (net profit without one-off items / revenue, the page's own profit basis):
# one year alone carries that year's swings (a price cycle, a tax credit that is not marked exceptional), and older years describe an older business
# mix. Three years is the span of the company card's middle growth rate; the median ignores one unusual year among the three. A loss year stays in the
# three (it is part of the company's record); only when the median itself is zero or below does the estimate hold the latest year flat instead.
MARGIN_YEARS = 3
REV_MARGIN_FLAT = "The latest reported year's figure, held flat for every year ahead, because "
FLAT_NO_REVENUE = "there is no revenue estimate to multiply by a margin: {why}"
FLAT_NO_MARGIN = ("no net margin can be worked out: none of the latest reported years has both net profit and a revenue above zero.")
FLAT_LOSS_MARGIN = ("the median net margin of the latest {n} reported years is {m}% (zero or below), so revenue times that margin would give a loss "
                    "for every year ahead.")


def _pct2(v: float) -> str:
    return f"{v * 100:.1f}"


def net_margins(profit: Sequence[Optional[float]], revenue: Sequence[Optional[float]], years: int = MARGIN_YEARS) -> List[Tuple[int, float]]:
    """(index, net profit / revenue) for the latest `years` periods where both are reported and revenue is above zero, oldest first. `profit` and
    `revenue` are aligned period by period (the same years)."""
    out: List[Tuple[int, float]] = []
    for i in range(min(len(profit), len(revenue)) - 1, -1, -1):
        p, r = profit[i], revenue[i]
        if isinstance(p, (int, float)) and isinstance(r, (int, float)) and math.isfinite(p) and math.isfinite(r) and r > 0:
            out.append((i, float(p) / float(r)))
            if len(out) == years:
                break
    return out[::-1]


def rev_margin(profit: Sequence[float], revenue: Sequence[Optional[float]], revenue_fc: Forecast, h: int,
               labels: Optional[Sequence[str]] = None) -> Forecast:
    """Net profit k years ahead = revenue estimate k x the median net margin of the latest MARGIN_YEARS reported years (`revenue` aligned with
    `profit`; `revenue_fc` the revenue estimate for the same years ahead). The flat fallback is returned as model 'naive' with the reason in `method`.
    `labels` (the years of `profit`) only name the years in the method note."""
    flat = naive(profit, h)
    if not flat.ok:
        return _refuse("rev_margin", flat.reason or "No reported net profit.")

    def held(why: str) -> Forecast:
        return Forecast("naive", flat.values, None, REV_MARGIN_FLAT + why)
    if not revenue_fc.ok or revenue_fc.values is None or len(revenue_fc.values) < h:
        return held(FLAT_NO_REVENUE.format(why=(revenue_fc.reason or "the revenue models gave no estimate.").rstrip(".") + "."))
    ms = net_margins(list(profit), list(revenue))
    if not ms:
        return held(FLAT_NO_MARGIN)
    med = float(np.median([m for _, m in ms]))
    if not med > 0:
        return held(FLAT_LOSS_MARGIN.format(n=len(ms), m=_pct2(med)))
    vals = [float(v) * med for v in revenue_fc.values[:h]]
    years = ""
    if labels is not None and len(labels) == len(profit):
        names = [str(labels[i]) for i, _ in ms]
        years = f"{names[0]} to {names[-1]}: " if len(names) > 1 else f"{names[0]}: "
    each = ", ".join(f"{_pct2(m)}%" for _, m in ms)
    n = len(ms)
    span = f"latest {n} reported years" if n > 1 else "latest reported year"
    note = (f"Each year's revenue estimate times the company's median net margin (net profit without one-off items as a share of revenue) over its "
            f"{span} ({years}{each}; median {_pct2(med)}%).")
    if ms[-1][1] <= 0:
        note += " The latest year's margin was zero or below; the median of the years is above zero, so it is used."
    if n < MARGIN_YEARS:
        note += f" Only {n} recent {'year has' if n == 1 else 'years have'} both figures reported, so the margin is from {'that year' if n == 1 else 'those'}."
    return _done("rev_margin", vals, note)
