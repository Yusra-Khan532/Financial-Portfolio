"""World betas of Indian companies: the first offloaded task (docs/WORLD.md, Part 24, decision D20). Standard library only, so the runner (GitHub
Actions, Kaggle, Oracle) and the server's own reduced fallback run exactly the same arithmetic.

For each company and each world factor, over the last 60 and the last 250 sessions of FinLit's own daily closes:
    beta = cov(r, f) / var(f)        corr = cov(r, f) / (sd(r) * sd(f))        n = the sessions used
where r is the company's log return from one session to the next and f is the factor's move over the same step:
    us10y   US 10-year Treasury yield (Federal Reserve Board H.15), the change in percentage points
    dxy     the broad US dollar index (Federal Reserve Board H.10), the log change
    brent   Brent crude spot (U.S. EIA), the log change
    usdinr  rupees per US dollar (FBIL reference rate), the log change
The US series close after the Indian market, so an Indian session is paired with the US moves dated BEFORE it (lag 1); the FBIL rate is set at
about 13:30 IST, so a session is paired with the rate of the same day (lag 0). A step whose factor date did not move (a US or Indian holiday) is
left out rather than counted as no change. Nothing here is a forecast: it describes how a price moved with a world series in the past.
"""
from __future__ import annotations

import math
from bisect import bisect_left, bisect_right
from typing import Any, Dict, List, Optional, Sequence, Tuple

TASK = "world-betas"
VERSION = 1
WINDOWS = (60, 250)
DAYS_NEEDED = max(WINDOWS) + 1
# key -> (stored series in macro_points, label, kind, lag)
FACTORS: Dict[str, Tuple[str, str, str, int]] = {
    "us10y": ("glob.dgs10", "US 10-year Treasury yield", "diff", 1),
    "dxy": ("glob.dtwexbgs", "US dollar index (broad)", "logret", 1),
    "brent": ("glob.dcoilbrenteu", "Brent crude", "logret", 1),
    "usdinr": ("usdinr_d", "Rupees per US dollar (FBIL)", "logret", 0),
}
COLUMNS = ("symbol", "factor", "window", "beta", "corr", "n")


def min_n(window: int) -> int:
    """Fewer usable steps than this and the pair is not reported (a beta from a handful of sessions says nothing)."""
    return max(20, window // 2)


def _step(kind: str, a: float, b: float) -> Optional[float]:
    if kind == "diff":
        return b - a
    return math.log(b / a) if a > 0 and b > 0 else None


def factor_steps(days: Sequence[str], points: Sequence[Sequence[Any]], kind: str, lag: int) -> List[Optional[float]]:
    """For each step days[i-1] -> days[i] (i >= 1): the factor's move between the observations it is paired with, or None (no new observation,
    or none at all). The result has len(days) entries; entry 0 is always None."""
    pts = sorted((str(d), float(v)) for d, v in points if v is not None)
    dates = [d for d, _ in pts]

    def obs(day: str) -> Optional[int]:
        i = (bisect_left(dates, day) if lag else bisect_right(dates, day)) - 1   # lag 1: strictly before the session; lag 0: on or before
        return i if i >= 0 else None

    out: List[Optional[float]] = [None] * len(days)
    prev = obs(days[0]) if days else None
    for i in range(1, len(days)):
        cur = obs(days[i])
        if cur is not None and prev is not None and cur > prev:
            out[i] = _step(kind, pts[prev][1], pts[cur][1])
        prev = cur
    return out


def stock_steps(closes: Sequence[Optional[float]]) -> List[Optional[float]]:
    out: List[Optional[float]] = [None] * len(closes)
    for i in range(1, len(closes)):
        a, b = closes[i - 1], closes[i]
        if a and b and a > 0 and b > 0:
            out[i] = math.log(b / a)
    return out


def pair_stats(r: Sequence[Optional[float]], f: Sequence[Optional[float]]) -> Optional[Tuple[float, float, int]]:
    xs = [(x, y) for x, y in zip(f, r) if x is not None and y is not None]
    n = len(xs)
    if n < 3:
        return None
    mx = sum(x for x, _ in xs) / n
    my = sum(y for _, y in xs) / n
    sxx = sum((x - mx) ** 2 for x, _ in xs)
    syy = sum((y - my) ** 2 for _, y in xs)
    sxy = sum((x - mx) * (y - my) for x, y in xs)
    if sxx <= 0 or syy <= 0:
        return None
    return sxy / sxx, max(-1.0, min(1.0, sxy / math.sqrt(sxx * syy))), n


def compute(export: Dict[str, Any]) -> Dict[str, Any]:
    """The export (tasks.py, export_betas) in, the results payload out (without run id and runner, which the caller adds)."""
    days: List[str] = list(export["days"])
    windows = tuple(int(w) for w in export.get("windows") or WINDOWS)
    fsteps = {k: factor_steps(days, f["points"], f["kind"], int(f["lag"])) for k, f in export["factors"].items()}
    rows: List[list] = []
    for sym, closes in export["closes"].items():
        r = stock_steps(closes)
        for w in windows:
            lo = max(1, len(days) - w)
            for k, fs in fsteps.items():
                got = pair_stats(r[lo:], fs[lo:])
                if got and got[2] >= min_n(w):
                    beta, corr, n = got
                    rows.append([sym, k, w, round(beta, 6), round(corr, 6), n])
    return {"task": TASK, "version": VERSION, "scope": export.get("scope", "full"), "asOf": days[-1] if days else None,
            "windows": list(windows), "columns": list(COLUMNS), "rows": rows,
            "inputs": {"symbols": len(export["closes"]), "days": len(days), "factors": len(fsteps)}}
