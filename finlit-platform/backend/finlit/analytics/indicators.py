"""Technical indicators, computed once on the server (the old page recomputed them 7+ times per render)."""

from __future__ import annotations

from datetime import date
from typing import Any, List, Optional, Tuple


def ema(values: List[float], window: int) -> List[Optional[float]]:
    """Exponential moving average; None until `window` values exist (seeded with the SMA)."""
    out: List[Optional[float]] = [None] * len(values)
    if len(values) < window:
        return out
    k = 2 / (window + 1)
    current = sum(values[:window]) / window
    out[window - 1] = current
    for i in range(window, len(values)):
        current = values[i] * k + current * (1 - k)
        out[i] = current
    return out


def rsi(values: List[float], window: int = 14) -> List[Optional[float]]:
    """Wilder's RSI."""
    out: List[Optional[float]] = [None] * len(values)
    if len(values) <= window:
        return out
    gains = losses = 0.0
    for i in range(1, window + 1):
        delta = values[i] - values[i - 1]
        gains += max(delta, 0)
        losses += max(-delta, 0)
    avg_gain, avg_loss = gains / window, losses / window
    out[window] = 100.0 if avg_loss == 0 else 100 - 100 / (1 + avg_gain / avg_loss)
    for i in range(window + 1, len(values)):
        delta = values[i] - values[i - 1]
        avg_gain = (avg_gain * (window - 1) + max(delta, 0)) / window
        avg_loss = (avg_loss * (window - 1) + max(-delta, 0)) / window
        out[i] = 100.0 if avg_loss == 0 else 100 - 100 / (1 + avg_gain / avg_loss)
    return out


def last(values: List[Optional[float]]) -> Optional[float]:
    for value in reversed(values):
        if value is not None:
            return value
    return None


WINDOWS = (("ema20", 20, "20-day average"), ("ema50", 50, "50-day average"), ("ema200", 200, "200-day average"), ("rsi14", 15, "14-day RSI"))


def _dates(dates: List[Any]) -> List[Optional[date]]:
    from ..normalize.common import parse_date
    return [d if isinstance(d, date) else parse_date(d) for d in dates]


def segment(dates: List[Any], closes: List[float], actions: Optional[List[dict]] = None) -> Tuple[int, List[float], Optional[dict]]:
    """Task #812 follow-up (21 Dec 2026, JSW Dulux: the page said the price was 68.7% below its 200-day average, worked across the unexplained
    10-to-1 fall of 16 Apr 2026): (start, closes, the last unexplained break or None). `start` is the first close after the last one-day break
    nothing explains (returns.breaks: no split or bonus on record matches it), 0 without one; the closes have every explained split or bonus
    after `start` taken out of the prices before it, as returns.py does. Without `actions` every break counts as unexplained."""
    from . import returns
    ds = _dates(dates)
    cuts = returns.breaks(ds, closes, actions or [])
    adj, start, last_cut = list(closes), 0, None
    at = {d: i for i, d in enumerate(ds)}
    for c in cuts:
        i = at.get(c["date"])
        if i is None:
            continue
        if c["explained"]:
            f = c["explained"]["factor"]
            adj[:i] = [v / f if v else v for v in adj[:i]]
        else:
            start, last_cut = i, c
    return start, adj, last_cut


def technical_snapshot(closes: List[float], dates: Optional[List[Any]] = None, actions: Optional[List[dict]] = None) -> dict:
    """Latest price position vs EMAs and RSI, as used by the Technical pillar. With `dates` (and the company's `actions`) every figure is worked
    out on the closes after the last unexplained break only (task #812 follow-up): a figure whose window those closes do not fill yet is left
    blank, and `notShown` says why (the break, and how many sessions it still needs), the rule returns.py applies to returns."""
    if not closes:
        return {}
    price = closes[-1]
    series, cut = closes, None
    if dates is not None and len(dates) == len(closes):
        start, adj, cut = segment(dates, closes, actions)
        series = adj[start:]
    e20, e50, e200 = last(ema(series, 20)), last(ema(series, 50)), last(ema(series, 200))
    r = last(rsi(series, 14))

    def gap(average):
        return round((price - average) / average * 100, 2) if average else None

    out = {
        "price": price,
        "ema20": round(e20, 2) if e20 else None,
        "ema50": round(e50, 2) if e50 else None,
        "ema200": round(e200, 2) if e200 else None,
        "vsEma20Pct": gap(e20),
        "vsEma50Pct": gap(e50),
        "vsEma200Pct": gap(e200),
        "rsi14": round(r, 2) if r is not None else None,
        "rsiZone": None if r is None else ("oversold" if r < 30 else "overbought" if r > 70 else "neutral"),
    }
    if cut:
        hidden = [(key, need, name) for key, need, name in WINDOWS if len(series) < need]
        if hidden:
            when = cut["date"].strftime("%d %b %Y").lstrip("0")
            names = ", ".join(n for _, _, n in hidden)
            out["notShown"] = {
                "keys": [k for k, _, _ in hidden] + [f"vsEma{k[3:]}Pct" for k, _, _ in hidden if k.startswith("ema")],
                "since": cut["date"].isoformat(),
                "why": (f"Not shown: the price history jumps from Rs {cut['before']:,.2f} to Rs {cut['after']:,.2f} on {when}, and no split or bonus "
                        f"on record matches it, so an average across that day would mix unadjusted prices. The {names} need"
                        f" {max(n for _, n, _ in hidden)} trading days after it; {len(series)} so far."),
            }
    return out


def ema_segments(closes: List[float], window: int, dates: Optional[List[Any]] = None) -> List[Optional[float]]:
    """The chart's average line (task #812 follow-up): restarted after every one-day break in the closes (half or less, or twice or more, of the
    day before; returns.breaks), so each part of the line is worked out on the prices plotted beside it, and blank while it warms up again."""
    if dates is None or len(dates) != len(closes):
        return ema(closes, window)
    from . import returns
    starts = [0] + [i for i in range(1, len(closes)) if closes[i - 1] and closes[i] and not (1 / returns.BREAK < closes[i] / closes[i - 1] < returns.BREAK)]
    out: List[Optional[float]] = []
    for a, b in zip(starts, starts[1:] + [len(closes)]):
        out.extend(ema(closes[a:b], window))
    return out
