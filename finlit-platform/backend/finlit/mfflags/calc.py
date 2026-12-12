"""Task #655: the pure arithmetic of the red flags (no database, no I/O). Month keys and the month-end NAV ruler are mfscreen.calc's, so a figure here
matches the screener's for the same month.

  ret(by, a, n)        point-to-point return over n months to month-end `a`, in percent; CAGR when n > 12 (the rulebook: 1 year or less absolute)
  monthly(by, a, n)    the n monthly returns to month-end `a` (fractions), or None when a month-end is missing
  vol(rs)              sample standard deviation x sqrt(12), percent a year
  sharpe / sortino     (mean monthly return x 12 - risk-free) / volatility, or / downside deviation (months below 0), annual percent
  percentile(x, xs)    0 = worst, 100 = best, within xs (which holds x); ties share the middle rank
  net_flow(a0, a1, r)  (AUM_t - AUM_t-n x (1 + r)) / AUM_t-n, percent: the change that market moves (the fund's own NAV return r) do not explain
  overlap(wa, wb)      sum of min(weights) over the holdings both portfolios share, percent
"""

from __future__ import annotations

import math
import statistics
from datetime import date
from typing import Dict, Iterable, List, Optional, Sequence

from ..mfscreen.calc import month_key, month_last  # noqa: F401  (re-exported: the same month ruler as the screener)

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def mk_label(mk: int) -> str:
    y, m = divmod(mk, 12)
    return f"{MONTHS[m]} {y}"


def day_label(d: date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def ret(by: Dict[int, float], a: int, n: int) -> Optional[float]:
    v1, v0 = by.get(a), by.get(a - n)
    if not v1 or not v0 or v0 <= 0 or v1 <= 0:
        return None
    g = v1 / v0
    return ((g ** (12.0 / n)) - 1) * 100 if n > 12 else (g - 1) * 100


def monthly(by: Dict[int, float], a: int, n: int) -> Optional[List[float]]:
    out = []
    for mk in range(a - n + 1, a + 1):
        v1, v0 = by.get(mk), by.get(mk - 1)
        if not v1 or not v0 or v0 <= 0:
            return None
        out.append(v1 / v0 - 1)
    return out


def vol(rs: Optional[Sequence[float]]) -> Optional[float]:
    if not rs or len(rs) < 2:
        return None
    return statistics.stdev(rs) * math.sqrt(12) * 100


def sharpe(rs: Optional[Sequence[float]], rf: float) -> Optional[float]:
    v = vol(rs)
    if not rs or not v:
        return None
    return (statistics.fmean(rs) * 12 * 100 - rf) / v


def sortino(rs: Optional[Sequence[float]], rf: float) -> Optional[float]:
    if not rs:
        return None
    dd = math.sqrt(statistics.fmean([min(r, 0.0) ** 2 for r in rs])) * math.sqrt(12) * 100
    if not dd:
        return None
    return (statistics.fmean(rs) * 12 * 100 - rf) / dd


def percentile(x: float, xs: Sequence[float]) -> Optional[float]:
    n = len(xs)
    if n < 2:
        return None
    below = sum(1 for v in xs if v < x)
    same = sum(1 for v in xs if v == x)
    return 100.0 * (below + (same - 1) / 2.0) / (n - 1)


def median(xs: Iterable[Optional[float]]) -> Optional[float]:
    v = [x for x in xs if x is not None]
    return statistics.median(v) if v else None


def net_flow(aum0: Optional[float], aum1: Optional[float], r_pct: Optional[float]) -> Optional[float]:
    if not aum0 or aum0 <= 0 or aum1 is None or r_pct is None:
        return None
    return (aum1 - aum0 * (1 + r_pct / 100.0)) / aum0 * 100


def overlap(wa: Dict[str, float], wb: Dict[str, float]) -> float:
    return sum(min(w, wb[k]) for k, w in wa.items() if k in wb)


def churn(wa: Dict[str, float], wb: Dict[str, float]) -> float:
    keys = set(wa) | set(wb)
    return sum(abs(wa.get(k, 0.0) - wb.get(k, 0.0)) for k in keys) / 2.0


def inr_crore(x: float) -> str:
    """₹ crore with Indian grouping: 45210.4 -> '₹45,210 crore'."""
    n = int(round(x))
    s = str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return f"{'-' if n < 0 else ''}₹{s} crore"


def inr_day(rupees: float) -> str:
    if rupees >= 1e7:
        return f"₹{rupees / 1e7:.1f} crore"
    return f"₹{rupees / 1e5:.1f} lakh"


def pp(x: float) -> str:
    return f"{abs(x):.2f} percentage points"
