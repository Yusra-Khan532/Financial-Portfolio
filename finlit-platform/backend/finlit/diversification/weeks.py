"""ISO week keys for the diversification card and the portfolio pages, without numpy, pandas, scipy or sklearn (21 Dec 2026, memory headroom).

They lived in diversification/calc.py, which imports all four at its top. The cache key of the diversification card, the equity portfolio page and
My Investments is built from the current week BEFORE Redis is asked (diversification/api.unfinished_week), so every one of those requests, a cache
hit included, loaded the four libraries into the website process for a two-line date helper, and they stayed for the life of the process.
calc.py re-exports these, so `calc.iso_week_key is weeks.iso_week_key`."""
from __future__ import annotations

from datetime import date, datetime
from typing import Iterable, List


def iso_week_key(d: date) -> str:
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def iso_week(dates: Iterable[str]) -> List[str]:
    return [iso_week_key(datetime.strptime(str(d)[:10], "%Y-%m-%d").date()) for d in dates]
