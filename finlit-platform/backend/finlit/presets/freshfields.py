"""Task #659, faults 1 and 2 (the team's check of 17 Dec 2026): the price-based figures every list reads, worked out from the exchange candles of the list's day.

Why: the screener table's price figures (the 9- and 20-day averages and the Setups fields, the 4-day range, RSI, the 50- and 200-day gaps, the returns and
the 52-week high and low) are worked out by screener/compute.py when a company's whole report is rebuilt. A report is rebuilt for a few hundred
companies a night, so on 17 Dec only 12 of 316 dated companies were on the 17 Dec close and some were 11 sessions old. HCLTECH stood on Consolidating
above the 9 EMA with its 15 Dec figures (1.03% above, range 6.00%) while its 17 Dec close was 3.7% below the average (1,433.50 against 1,489.0) with a
9.0% range. 114 entries on 12 lists were wrong this way.

Now the presets job works these figures out again every night from `daily_candles` (the series the charts and the chart patterns read), cut at the list's
day, with the same functions the report uses (screener/price_fields.py, analytics/indicators.technical_snapshot, analytics/returns.trailing_returns), and
puts them over the table's in the frame only (the stored table is not changed). A company is shown only on figures of the list's day: one whose candles
do not reach that day (not traded, suspended, or no candles at all) gets blank price figures, so every rule that reads one fails and it is left off
those lists, never shown on older figures. A series with a one-day fall of more than 40% (a split or bonus the candles have not absorbed, fault 6, or a
real crash) gets blank figures too and is counted (`unadjusted`), so a false crash never puts a company on, or takes it off, a list.

Pure Python (the website process never imports numpy or pandas); the candles are read CHUNK companies a query and each chunk is worked out and dropped
before the next is read, so the night never holds every company's three years of candles at once."""
from __future__ import annotations

import asyncio
import logging
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Sequence

from ..analytics.indicators import technical_snapshot
from ..analytics.returns import trailing_returns
from ..screener.price_fields import FIELDS as SETUP_FIELDS, price_fields

log = logging.getLogger("finlit.presets.freshfields")

READ_DAYS = 1100        # about three years: the 200-day average is worked out over the same span the report's chart holds, so it agrees with it
CHUNK = 200             # companies per candles query
HIGH_WINDOW = 252       # 52 weeks of sessions
CRASH = -40.0           # a one-day fall of more than 40%: a split or bonus not absorbed, or a real crash: checked, never read as a price move
RETURNS = (("ret_1m", "1M"), ("ret_3m", "3M"), ("ret_6m", "6M"), ("ret_1y", "1Y"))
# every field this module owns; each is either worked out from the list day's candles or blank, never the report's older figure
FIELDS = tuple(SETUP_FIELDS) + ("rsi14", "vs_ema50", "vs_ema200", "ret_1m", "ret_3m", "ret_6m", "ret_1y", "high_52w", "low_52w", "pct_from_high",
                                "pct_from_low", "range_pos", "near_high", "near_low", "fresh_day")


def _r(x: Optional[float], d: int = 4) -> Optional[float]:
    return None if x is None or x != x else round(float(x), d)


def biggest_fall(c: Sequence[Optional[float]]) -> Optional[float]:
    """The largest one-day fall in the series, in % (negative), or None with fewer than two closes."""
    xs = [float(x) for x in c if x is not None and x > 0]
    falls = [(b / a - 1.0) * 100.0 for a, b in zip(xs, xs[1:])]
    return min(falls) if falls else None


def blank() -> Dict[str, Any]:
    return {k: None for k in FIELDS}


def fields_for(s: Dict[str, list], as_of: date) -> Dict[str, Any]:
    """One company's fields on `as_of` from its candles {t, h, l, c, v} (oldest first). Blank when its candles do not reach that day or show a fall
    of more than 40% in a day; `why` says which."""
    day = as_of.isoformat()
    t = [str(x)[:10] for x in s.get("t") or []]
    cut = len(t)
    while cut and t[cut - 1] > day:
        cut -= 1
    out = blank()
    if not cut or t[cut - 1] != day:
        out["why"] = "no candle of the list's day"
        return out
    h, l, c, v = (list(s.get(k) or [])[:cut] for k in ("h", "l", "c", "v"))
    fall = biggest_fall(c[-HIGH_WINDOW - 1:])
    if fall is not None and fall < CRASH:
        out["why"] = f"a one-day fall of {fall:.1f}% in the last year: checked before it is read"
        out["unadjusted"] = True
        return out
    out.update({k: val for k, val in price_fields(h, l, c, v).items() if k in SETUP_FIELDS})
    closes = [float(x) for x in c if x is not None and x > 0]
    pairs = [(tt, float(cc)) for tt, cc in zip(t[:cut], c) if cc is not None and cc > 0]
    # task #812 follow-up: with the dates, no average or RSI across a one-day break (candles carry no corporate actions: every break counts)
    tech = technical_snapshot([p[1] for p in pairs], [p[0] for p in pairs]) if pairs else {}
    out["rsi14"], out["vs_ema50"], out["vs_ema200"] = tech.get("rsi14"), tech.get("vsEma50Pct"), tech.get("vsEma200Pct")
    rets = {r["period"]: r.get("price") for r in trailing_returns({"t": [p[0] for p in pairs], "c": [p[1] for p in pairs]}, [])}
    for key, per in RETURNS:
        out[key] = rets.get(per)
    last = closes[-1] if closes else None
    his = [float(x) for x in h[-HIGH_WINDOW:] if x is not None and x > 0]
    los = [float(x) for x in l[-HIGH_WINDOW:] if x is not None and x > 0]
    if last is not None and len(his) >= HIGH_WINDOW * 0.9:      # a year of highs and lows (a few blank bars allowed); younger listings stay blank
        hi, lo = max(his + [last]), min(los + [last]) if los else None
        out["high_52w"], out["low_52w"] = _r(hi, 2), _r(lo, 2)
        out["pct_from_high"] = _r((hi - last) / hi * 100.0) if hi else None
        out["pct_from_low"] = _r((last - lo) / lo * 100.0) if lo else None
        out["range_pos"] = _r((last - lo) / (hi - lo) * 100.0) if lo is not None and hi > lo else None
        out["near_high"] = None if out["pct_from_high"] is None else (1.0 if out["pct_from_high"] <= 3 else 0.0)
        out["near_low"] = None if out["pct_from_low"] is None else (1.0 if out["pct_from_low"] <= 3 else 0.0)
    out["fresh_day"] = float(day.replace("-", ""))
    return out


def build(series: Dict[str, Dict[str, list]], as_of: date) -> Dict[str, Dict[str, Any]]:
    return {sym: fields_for(s, as_of) for sym, s in series.items()}


async def load(store, symbols: Sequence[str], as_of: date, why: Optional[list] = None) -> Optional[Dict[str, Dict[str, Any]]]:
    """{symbol: fields} for every company in `symbols` (a company with no candles at all gets blank fields). None when the candles cannot be read at
    all, with the reason added to `why`: no list is then published (the table's figures are older than the list's day)."""
    from ..store import describe_error
    from .modellists import read_candles
    syms = sorted(set(symbols))
    days = READ_DAYS + max(0, (date.today() - as_of).days)
    out: Dict[str, Dict[str, Any]] = {}
    try:
        for i in range(0, len(syms), CHUNK):
            part = syms[i:i + CHUNK]
            got = await read_candles(store, part, days)
            out.update(await asyncio.to_thread(build, got, as_of))
            for sym in part:
                if sym.upper() not in got and sym not in out:
                    out[sym] = {**blank(), "why": "no candles"}
            got = None
    except Exception as exc:
        log.error("the candles were not read (%s): no list is built on the table's older price figures", describe_error(exc), exc_info=True)
        if why is not None:
            why.append(f"the price figures of the list's day: {describe_error(exc)}")
        return None
    return out


def summary(fresh: Optional[Dict[str, Dict[str, Any]]]) -> Dict[str, Any]:
    """Counts for the job's result: how many companies have figures of the list's day, how many were left blank and why."""
    if fresh is None:
        return {"freshFields": "not read"}
    on = sum(1 for f in fresh.values() if f.get("fresh_day") is not None)
    unadj = sorted(s for s, f in fresh.items() if f.get("unadjusted"))
    return {"freshOnDay": on, "freshBlank": len(fresh) - on, "unadjusted": len(unadj), "unadjustedNames": unadj[:40]}


def overlay(table, fresh: Optional[Dict[str, Dict[str, Any]]]):
    """A copy of `table` whose price columns are the fresh ones (NaN where blank). The stored table is not changed. The same table back when `fresh` is None."""
    if fresh is None:
        return table
    import copy
    nan = float("nan")
    t = copy.copy(table)
    t.cols = dict(table.cols)
    for k in FIELDS:
        if k not in table.cols:
            continue
        col: List[float] = []
        for s in table.symbols:
            v = (fresh.get(s) or {}).get(k)
            col.append(nan if v is None else float(v))
        t.cols[k] = col
    return t
