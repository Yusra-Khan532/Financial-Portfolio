"""Factor statistics (Global Desk Part 14a, docs/WORLD.md D65-D68): how the 35 FinLit sectors and the 500 largest companies have moved with world
series, over the last 250 and 750 Indian sessions. Standard library only, so the GitHub Actions runner and the server's reduced fallback run
exactly the same arithmetic (Part 24's contract; it builds on betas.py, whose session alignment it reuses).

For each entity (a sector or a stock), each factor and each window, from the pairs (x, y) of the window's sessions where both moved:
    y      the entity's move over one Indian session, 100 x log(close / previous close), in per cent
    x      the factor's move over the same step (kinds below)
    beta   cov(x, y) / var(x), the ordinary least-squares slope of y on x (with an intercept)
    nw_se  the Newey-West (Bartlett kernel) standard error of beta, lag L = floor(4 (N / 100) ^ (2/9)), with the small-sample factor N / (N - 2)
    t      beta / nw_se
    r2     the share of y's variance that moves with x (the squared correlation)
    sign stability   the window's pairs cut into SUB_WINDOWS consecutive blocks of equal size; each block with at least SUB_MIN pairs gets its own
                     beta; the share of those blocks whose beta has the sign of the whole window's beta (none with fewer than 3 such blocks)
    n, sample start and end   the pairs used and the first and last session they come from
"N too small": fewer than MIN_N[window] pairs (half the window). The row is still written, with its N and sample, and no figure.

Factor kinds: "logret" 100 x log(v_t / v_t-1) (prices, indices, currencies); "diff" v_t - v_t-1 (yields and gauges in points or per cent);
"move" a series that is already a move in per cent (the overnight India signal): the moves inside one Indian step are added up.
Session alignment (D66): an Indian session is paired with the factor observations known by its close. A series that closes after India (New York,
London, the Federal Reserve's and EIA's daily figures) is taken from the day BEFORE the session (lag 1); one that closes before India's 15:30 IST
(Tokyo, Hong Kong, the FBIL rupee rate at 13:30 IST) from the same day (lag 0). A step in which the factor had no new observation (a holiday
there) is left out, never counted as no change; a step spanning an Indian holiday spans the factor's moves over the same days.
Look-ahead (D67): `known` keeps only the observations published by the as-of date: an observation dated d counts only when d + its publication
lag (days) <= as of.

Every figure describes how two series moved together in the past. None is a forecast, and none says that one series moves the other.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .betas import factor_steps, stock_steps

TASK = "factor-betas"
VERSION = 1
WINDOWS = (250, 750)
DAYS_NEEDED = max(WINDOWS) + 1
MIN_N = {250: 125, 750: 375}          # "N too small" below half the window
SUB_WINDOWS = 5
SUB_MIN = 20
SUB_USED_MIN = 3
CA_GUARD = 35.0                       # a one-session move beyond 35 log-points (about +42% or -30%) is a corporate action (split, bonus), left out
SECTOR_MIN_STOCKS = 6                 # a sector's day needs at least this many members' moves (Sector Pulse's rule)
STOCKS_FULL = 500                     # the stocks in a full run, largest by market value
SECTOR_POOL = 1000                    # a sector's members are its companies among the 1,000 largest by market value
NOTE = ("Computed by FinLit from FinLit's own daily closes and the stored world series: how each sector and company moved with each series in "
        "the past, with the sample period and the number of sessions. Past co-movement, not a forecast.")


@dataclass(frozen=True)
class Factor:
    label: str
    store: str            # macro (macro_points series) | quotes (world_quotes_daily symbol) | gauge (world_gauges id)
    ref: str
    kind: str             # logret | diff | move
    lag: int              # 1: the day before the Indian session; 0: the same day
    pub_lag: int          # days after its date that an observation is first published where FinLit reads it
    unit: str             # what one unit of the factor's move is, for "beta: % per <unit>"
    rhythm: str           # how the source publishes (D67)


FACTORS: Dict[str, Factor] = {
    "brent": Factor("Brent crude (spot)", "macro", "glob.dcoilbrenteu", "logret", 1, 12, "1% move in Brent", "EIA posts its daily spot prices once a week"),
    "gold": Factor("Gold (US$ an ounce)", "quotes", "gold", "logret", 1, 1, "1% move in gold", "end of day, the next morning"),
    "us10y": Factor("US 10-year Treasury yield", "macro", "glob.dgs10", "diff", 1, 4, "1 percentage point change in the yield",
                    "the Federal Reserve Board's H.15, each business day with a day's lag"),
    "us2y": Factor("US 2-year Treasury yield", "macro", "glob.dgs2", "diff", 1, 4, "1 percentage point change in the yield",
                   "the Federal Reserve Board's H.15, each business day with a day's lag"),
    "dxy": Factor("US dollar index (broad)", "macro", "glob.dtwexbgs", "logret", 1, 8, "1% move in the dollar index",
                  "the Federal Reserve Board's H.10, weekly on Mondays"),
    "usdinr": Factor("Rupees per US dollar (FBIL)", "macro", "usdinr_d", "logret", 0, 0, "1% move in rupees per dollar", "FBIL, each day at 13:30 IST"),
    "sp500": Factor("S&P 500", "quotes", "sp500", "logret", 1, 4, "1% move in the S&P 500", "FRED, the next US business day"),
    "nasdaq": Factor("Nasdaq Composite", "quotes", "nasdaq", "logret", 1, 4, "1% move in the Nasdaq Composite", "FRED, the next US business day"),
    "nikkei": Factor("Nikkei 225", "quotes", "nikkei", "logret", 0, 4, "1% move in the Nikkei 225", "FRED, the next US business day"),
    "hangseng": Factor("Hang Seng", "quotes", "hangseng", "logret", 0, 1, "1% move in the Hang Seng", "end of day, the next morning"),
    "ftse": Factor("FTSE 100", "quotes", "ftse", "logret", 1, 1, "1% move in the FTSE 100", "end of day, the next morning"),
    "dax": Factor("DAX", "quotes", "dax", "logret", 1, 1, "1% move in the DAX", "end of day, the next morning"),
    "overnight_india": Factor("Overnight India signal (FinLit gauge)", "gauge", "overnight_india", "move", 1, 1,
                              "1% overnight move of the India funds and ADRs", "worked out by FinLit while New York trades"),
    "dollar_lead": Factor("US rate lead (FinLit dollar gauge)", "gauge", "dollar", "diff", 1, 8, "1 percentage point change in the lead",
                          "worked out by FinLit from daily rates and H.10"),
    "shipping_stress": Factor("Shipping-lane stress (FinLit gauge)", "gauge", "shipping_stress", "diff", 1, 10,
                              "1 percentage point change in the shortfall", "worked out by FinLit from IMF PortWatch, updated weekly"),
}
COLUMNS = ("entity_type", "entity", "factor", "window", "status", "beta", "nw_se", "t", "r2", "sign_stability", "sub_windows", "nw_lag", "n",
           "sample_start", "sample_end")


# ------------------------------------------------------------------------------------------------ look-ahead
def known(points: Sequence[Sequence[Any]], as_of: date, pub_lag: int) -> List[List[Any]]:
    """The observations of one series as they were known on `as_of`: an observation dated d is kept only when d + pub_lag days <= as_of (and it
    is a finite number). Oldest first; one value per date (the last given)."""
    cut = as_of - timedelta(days=max(0, int(pub_lag)))
    best: Dict[str, float] = {}
    for d, v in points:
        ds = d.isoformat() if isinstance(d, date) else str(d)[:10]
        if v is None or ds > cut.isoformat():
            continue
        fv = float(v)
        if math.isfinite(fv):
            best[ds] = fv
    return [[d, best[d]] for d in sorted(best)]


# ------------------------------------------------------------------------------------------------ the arithmetic
def nw_lag(n: int) -> int:
    return int(math.floor(4.0 * (n / 100.0) ** (2.0 / 9.0))) if n > 0 else 0


def _slope(xs: Sequence[float], ys: Sequence[float]) -> Optional[float]:
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx


def ols_nw(xs: Sequence[float], ys: Sequence[float]) -> Optional[Dict[str, float]]:
    """Slope, its Newey-West standard error, t and R² of y on x (with an intercept); None when x or y does not move."""
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    dx = [x - mx for x in xs]
    dy = [y - my for y in ys]
    sxx = sum(a * a for a in dx)
    syy = sum(b * b for b in dy)
    if sxx <= 0 or syy <= 0:
        return None
    sxy = sum(a * b for a, b in zip(dx, dy))
    beta = sxy / sxx
    u = [a * (b - beta * a) for a, b in zip(dx, dy)]          # (x - mean x) x residual
    lag = min(nw_lag(n), n - 1)
    s = sum(v * v for v in u)
    for k in range(1, lag + 1):
        w = 1.0 - k / (lag + 1.0)
        s += 2.0 * w * sum(u[i] * u[i - k] for i in range(k, n))
    var = max(s, 0.0) / (sxx * sxx) * n / (n - 2)
    se = math.sqrt(var)
    return {"beta": beta, "se": se, "t": beta / se if se > 0 else 0.0, "r2": min(1.0, sxy * sxy / (sxx * syy)), "lag": lag, "n": n}


def sign_stability(xs: Sequence[float], ys: Sequence[float], beta: float) -> Tuple[Optional[float], int]:
    n = len(xs)
    size = n // SUB_WINDOWS
    if size < SUB_MIN or beta == 0:
        return None, 0
    same = used = 0
    for k in range(SUB_WINDOWS):
        lo, hi = k * size, (k + 1) * size if k < SUB_WINDOWS - 1 else n
        b = _slope(xs[lo:hi], ys[lo:hi])
        if b is None:
            continue
        used += 1
        same += 1 if (b > 0) == (beta > 0) and b != 0 else 0
    return (same / used if used >= SUB_USED_MIN else None), used


def factor_moves(days: Sequence[str], spec: Dict[str, Any]) -> List[Optional[float]]:
    """The factor's move for each Indian step days[i-1] -> days[i] (entry 0 is None), in the factor's unit (per cent or points)."""
    pts = [[d, float(v)] for d, v in spec["points"]]
    kind = spec["kind"]
    if kind == "move":                       # already a move: add the moves up, then take differences of the running total
        total, cum = 0.0, []
        for d, v in sorted(pts):
            total += v
            cum.append([d, total])
        pts, kind = cum, "diff"
    out = factor_steps(days, pts, "diff" if kind == "diff" else "logret", int(spec["lag"]))
    scale = 100.0 if kind == "logret" else 1.0
    return [None if v is None else v * scale for v in out]


def stock_moves(closes: Sequence[Optional[float]]) -> List[Optional[float]]:
    return [None if r is None or abs(r * 100.0) > CA_GUARD else r * 100.0 for r in stock_steps(closes)]


def sector_moves(rets: Sequence[Optional[float]]) -> List[Optional[float]]:
    """The sector's equal-weighted daily return (a fraction, entry i for the step into days[i]) as a log move in per cent."""
    return [None if r is None or r <= -1 else 100.0 * math.log1p(r) for r in rets]


def _r(x: Optional[float], nd: int) -> Optional[float]:
    return None if x is None else round(x, nd)


def stats_rows(etype: str, entity: str, moves: Sequence[Optional[float]], fmoves: Dict[str, List[Optional[float]]], days: Sequence[str],
               windows: Sequence[int]) -> List[list]:
    rows: List[list] = []
    for k in sorted(fmoves):
        fm = fmoves[k]
        for w in windows:
            lo = max(1, len(days) - w)
            xs, ys, used = [], [], []
            for i in range(lo, len(days)):
                x, y = fm[i], moves[i]
                if x is not None and y is not None:
                    xs.append(x)
                    ys.append(y)
                    used.append(i)
            start, end = (days[used[0]], days[used[-1]]) if used else (None, None)
            got = ols_nw(xs, ys) if len(xs) >= MIN_N[w] else None
            if got is None:
                rows.append([etype, entity, k, w, "n_too_small", None, None, None, None, None, None, None, len(xs), start, end])
                continue
            stab, sub = sign_stability(xs, ys, got["beta"])
            rows.append([etype, entity, k, w, "ok", _r(got["beta"], 6), _r(got["se"], 6), _r(got["t"], 3), _r(got["r2"], 4), _r(stab, 3), sub,
                         got["lag"], got["n"], start, end])
    return rows


def inputs_hash(export: Dict[str, Any]) -> str:
    """SHA-256 of everything the figures depend on (method version, as of, windows, sessions, factor observations and settings, sector returns,
    company closes), in a canonical form: the same inputs always give the same hash, so the same snapshot id (D68)."""
    core = {"version": VERSION, "asOf": export.get("asOf"), "windows": list(export.get("windows") or WINDOWS), "days": list(export.get("days") or []),
            "factors": {k: {"kind": f["kind"], "lag": int(f["lag"]), "pubLag": int(f.get("pubLag", 0)), "points": f["points"]}
                        for k, f in sorted((export.get("factors") or {}).items())},
            "sectors": {k: s.get("ret") for k, s in sorted((export.get("sectors") or {}).items())},
            "closes": {k: v for k, v in sorted((export.get("closes") or {}).items())}}
    return hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def snapshot_id(as_of: Optional[str], digest: str) -> str:
    return f"fb-{(as_of or '00000000').replace('-', '')}-{digest[:12]}"


def compute(export: Dict[str, Any]) -> Dict[str, Any]:
    """The export (tasks.py, export_factor_betas) in, the results payload out (without run id and runner, which the caller adds). Deterministic:
    entities, factors and windows in sorted order, every figure rounded, so the same export always gives the same rows."""
    days: List[str] = list(export["days"])
    windows = tuple(sorted(int(w) for w in export.get("windows") or WINDOWS))
    as_of = export.get("asOf")
    cut = date.fromisoformat(as_of) if as_of else None
    fmoves: Dict[str, List[Optional[float]]] = {}
    meta: Dict[str, Any] = {}
    for k, f in sorted(export["factors"].items()):
        pts = known(f["points"], cut, int(f.get("pubLag", 0))) if cut else f["points"]
        spec = {**f, "points": pts}
        fmoves[k] = factor_moves(days, spec)
        meta[k] = {"label": f.get("label"), "source": f.get("source"), "kind": f["kind"], "lag": int(f["lag"]), "pubLag": int(f.get("pubLag", 0)),
                   "unit": f.get("unit"), "observations": len(pts), "first": pts[0][0] if pts else None, "last": pts[-1][0] if pts else None}
    rows: List[list] = []
    for code, s in sorted((export.get("sectors") or {}).items()):
        rows += stats_rows("sector", code, sector_moves(s["ret"]), fmoves, days, windows)
    for sym, closes in sorted((export.get("closes") or {}).items()):
        rows += stats_rows("stock", sym, stock_moves(closes), fmoves, days, windows)
    digest = inputs_hash(export)
    return {"task": TASK, "version": VERSION, "scope": export.get("scope", "full"), "asOf": as_of, "windows": list(windows),
            "snapshotId": snapshot_id(as_of, digest), "inputsHash": digest, "columns": list(COLUMNS), "rows": rows, "factors": meta,
            "inputs": {"sectors": len(export.get("sectors") or {}), "stocks": len(export.get("closes") or {}), "days": len(days), "factors": len(fmoves)}}
