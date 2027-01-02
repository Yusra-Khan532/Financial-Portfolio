"""Task #659, points 3 and 4 of 29 Dec 2026: saved prices on today's footing.

A saved list keeps each company's close of that night. After a bonus or a split the exchange candles are put on the new footing (candles.refresh loads the whole
history again), but the saved closes stay as they were, so "Since added", Changes, the Track record and Top gainers compared an old share with a new one: Bosch
read -94.4% since 20 Nov, Sobhagya's "Highest since" +1,054.9%. A stored list is never edited; its prices are read through here instead:

  today's footing   the exchange candle of the same day, wherever it differs from the saved close by more than MOVED (the chart and the figure then agree).
  held back         a company whose candles still hold a one-day fall of more than 40% that no recorded bonus or split explains. Nothing is guessed from the
                    prices alone: a figure that would run across that day is left out, with the day it is waiting for.
"""
from __future__ import annotations

import logging
from datetime import date
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

from .. import candles

log = logging.getLogger("finlit.presets.footing")
MOVED = 0.02        # the same limit as candles.overlap_moved: below it the two closes are the same price, rounded or corrected
Key = Tuple[str, date]


async def read(conn, saved: Iterable[Tuple[str, date, Optional[float]]]) -> Tuple[Dict[Key, float], Dict[str, List[date]]]:
    """({(symbol, day): close on today's footing}, {symbol: the days a fall is waiting for a check}) for saved closes (symbol, day, close). Only what differs
    is in the first, only companies to hold back in the second. One indexed read, and a second one for the few companies whose prices fell a lot."""
    rows = sorted({(s, d, float(c)) for s, d, c in saved if c is not None and float(c) > 0})
    if not rows:
        return {}, {}
    acted = [s for s in {r[0] for r in rows} if s in candles.ACTIONS]
    fixed: Dict[Key, float] = {(r["symbol"], r["day"]): float(r["close"]) for r in await conn.fetch(
        "SELECT u.symbol, u.day, c.close FROM unnest($1::text[], $2::date[], $3::float8[]) AS u(symbol, day, saved) "
        "JOIN daily_candles c ON c.symbol = u.symbol AND c.day = u.day WHERE c.close > 0 AND abs(c.close / u.saved - 1) > $4",
        [r[0] for r in rows], [r[1] for r in rows], [r[2] for r in rows], MOVED)}
    look = sorted(set(acted) | fell({(s, d): fixed.get((s, d), c) for s, d, c in rows}))
    breaks: Dict[str, List[date]] = {}
    if look:
        first = min(r[1] for r in rows)
        by: Dict[str, List[dict]] = {}
        for r in await conn.fetch("SELECT symbol, day, close FROM daily_candles WHERE symbol = ANY($1::text[]) AND day >= $2 AND close > 0 ORDER BY symbol, day", look, first):
            by.setdefault(r["symbol"], []).append({"day": r["day"], "close": float(r["close"])})
        for sym, rs in by.items():
            now = candles.adjust_rows(sym, rs)          # a recorded bonus or split the candles still hold
            if now is not rs:
                close = {r["day"]: float(r["close"]) for r in now}
                for s, d, c in rows:
                    if s == sym and d in close and abs(close[d] / c - 1) > MOVED:
                        fixed[(s, d)] = close[d]
                    elif s == sym:
                        fixed.pop((s, d), None)
            held = [to for _, _, to, _ in candles.falls([r["day"] for r in now], [r["close"] for r in now])]
            if held:
                breaks[sym] = held
    if breaks:
        log.info("saved lists: figures across an unchecked one-day fall are held back: %s", {s: [d.isoformat() for d in ds] for s, ds in sorted(breaks.items())})
    return fixed, breaks


def fell(closes: Dict[Key, float]) -> Set[str]:
    """The companies with a saved close under 60% of an earlier one (the only ones whose candles can hold a one-day fall of more than 40%)."""
    high: Dict[str, float] = {}
    out: Set[str] = set()
    for (s, _), c in sorted(closes.items(), key=lambda x: (x[0][0], x[0][1])):
        if c < candles.FALL_FLAG * high.get(s, 0):
            out.add(s)
        high[s] = max(c, high.get(s, 0))
    return out


def crossed(breaks: Dict[str, Sequence[date]], sym: str, a: Optional[date], b: Optional[date]) -> Optional[date]:
    """The unchecked fall a figure from `a` to `b` would run across, or None."""
    return None if a is None or b is None else next((d for d in breaks.get(sym) or () if a < d <= b), None)
