"""Phase 2 pack 04 (switch p2_compare): eight new Query builder fields, worked out when the screener figures are built.

    sales_fy, sales_fy1, sales_fy2      revenue from operations in the latest full financial year and the two before (₹ crore)
    profit_fy, profit_fy1, profit_fy2   net profit in the same three years (₹ crore)
    avg50, avg200                       the simple 50- and 200-day average: the plain average of the last 50 or 200 daily closes (₹)
    p2_fy                               which year "FY" is, as a number (2026 for FY26), so the results can say "FY26" under a company

The yearly figures come from the same yearly statements the company report shows (the stored report is consolidated where the company has one).
FY is the latest full year in the yearly P&L; FY-1 and FY-2 are the two years before it by label, so a gap in the statements leaves a field empty
instead of shifting it. A missing figure stays missing (never 0). The averages use only finished sessions: a bar dated today counts after 15:30 IST.
The three accounting scores the Query builder also offers are pack 05's (finlit/acc_checks.py).
"""

from __future__ import annotations

import math
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence

IST = timezone(timedelta(hours=5, minutes=30))
FY_LABEL = re.compile(r"^FY(\d{2})$")
YEARLY_KEYS = ("sales_fy", "sales_fy1", "sales_fy2", "profit_fy", "profit_fy1", "profit_fy2")  # gitleaks:allow
AVERAGE_KEYS = ("avg50", "avg200")  # gitleaks:allow

Num = Optional[float]


def _n(v: Any) -> Num:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _by_year(tab: Dict[str, Any], key: str) -> Dict[int, Num]:
    """{2026: value, ...} for one row of a yearly table; only full-year labels (FY26) are read."""
    periods = list((tab or {}).get("periods") or [])
    vals = ((tab or {}).get("rows") or {}).get(key) or []
    out: Dict[int, Num] = {}
    for p, v in zip(periods, vals):
        m = FY_LABEL.match(str(p))
        if m:
            out[2000 + int(m.group(1))] = _n(v)
    return out


def yearly_fields(fin: Dict[str, Any]) -> Dict[str, Num]:
    """sales_fy/fy1/fy2, profit_fy/fy1/fy2 and p2_fy from the yearly P&L."""
    pl = ((fin or {}).get("yearly") or {}).get("pl") or {}
    sales, profit = _by_year(pl, "revenue"), _by_year(pl, "net_profit")
    years = [y for y in sorted(sales) if sales[y] is not None or profit.get(y) is not None]
    if not years:
        return {k: None for k in YEARLY_KEYS + ("p2_fy",)}
    fy = years[-1]
    out: Dict[str, Num] = {"p2_fy": float(fy)}
    for back, suffix in ((0, ""), (1, "1"), (2, "2")):
        out["sales_fy" + suffix] = sales.get(fy - back)
        out["profit_fy" + suffix] = profit.get(fy - back)
    return out


def finished_closes(t: Sequence[Any], c: Sequence[Any], now: Optional[datetime] = None) -> List[float]:
    """The daily closes of finished sessions, oldest first: a bar dated today is left out before 15:30 IST."""
    now = (now or datetime.now(IST)).astimezone(IST)
    today, done = now.date().isoformat(), (now.hour, now.minute) >= (15, 30)
    out: List[float] = []
    for i, v in enumerate(c or []):
        x = _n(v)
        if x is None or x <= 0:
            continue
        day = str(t[i])[:10] if t and i < len(t) else ""
        if day == today and not done:
            continue
        out.append(x)
    return out


def simple_average(closes: Sequence[float], n: int) -> Num:
    """The plain average of the last n closes; None when there are fewer than n."""
    if len(closes) < n:
        return None
    last = closes[-n:]
    return sum(last) / n


def average_fields(sections: Dict[str, Any], now: Optional[datetime] = None) -> Dict[str, Num]:
    price = (sections or {}).get("price") or (sections or {}).get("price-1Y") or {}
    daily = price.get("daily") or price.get("series") or {}
    closes = finished_closes(daily.get("t") or [], daily.get("c") or [], now)
    return {"avg50": simple_average(closes, 50), "avg200": simple_average(closes, 200)}


def screener_fields(sections: Dict[str, Any], now: Optional[datetime] = None) -> Dict[str, Num]:
    out = yearly_fields((sections or {}).get("financials") or {})
    out.update(average_fields(sections, now))
    return out
