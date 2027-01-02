"""Task #555 (developer pack advanced-screener v6, part B): the readings behind "Strong stocks in healthy sectors" and the broad market line.

Port of the pack's reference (reference/app/model_lists.py, list `strong-healthy-industries`), on the site's own data: each company's daily candles from the
exchange (`daily_candles`, the series the charts and the chart patterns read) and the site's own Sector Pulse groups and Sector Rotation ranks (the sr_* fields
presets/sectorread.py puts on each company), so the screen never contradicts those pages. Every reading is on the list's close; nothing comes from outside.

Counted stocks   NSE equity; a 20-session average traded value (close x volume) of Rs 1.5 Cr or more; a close of Rs 30 or more; 260 sessions of prices or more
Per stock        sma50, sma200 (averages of the close), hi252 (the highest HIGH of the last 252 sessions), r126 (close / close 126 sessions before - 1, in %),
                 r63 (the same over 63 sessions), trend (close > sma200 and sma50 > sma200)
Industry         rp = the group's Rotation rank / groups ranked (a group without a rank: no rp); q6 = the stock's quarter by r126 among its group's counted stocks
                 with an r126 that day (1 = top quarter), only when the group has at least Q6_MIN of them
Passes when      counted, trend, rp <= RP_MAX, q6 <= Q6_MAX and close >= NEAR_HIGH x hi252; ordered by r126, highest first (registry.py)
Market line      the median r63 of the counted stocks; above MARKET_LINE the broad market reads strong
Task #659        also sh_adr20 (the 20-session average of (high - low) / close x 100), sh_from_high (% below hi252) and sh_place6 (the stock's place in its
                 group by r126 among the counted stocks, 1 = the highest); the All-rounders screens read these and the counts above (registry.py)

Pure Python and the standard library (the website process never imports numpy or pandas). A figure that needs more history than there is stays None, and a
company with a None fails the rule that reads it: it is never guessed."""
from __future__ import annotations

import logging
import math
from datetime import date
from typing import Any, Dict, Iterable, Optional, Sequence

log = logging.getLogger("finlit.presets.modellists")

MIN_TURNOVER_CR = 1.5       # 20-session average of close x volume, Rs crore
MIN_PRICE = 30.0
MIN_SESSIONS = 260
RP_MAX = 0.7                # the industry is not in the bottom 30% on Sector Rotation
Q6_MAX = 2                  # the top half of its industry over 6 months
Q6_MIN = 8                  # counted stocks with a 6-month return a group needs for a quarter
NEAR_HIGH = 0.75            # within 25% of the 52-week high
MARKET_LINE = 5.0           # the broad market reads strong when the median 3-month return is above +5%
READ_DAYS = 430             # calendar days of candles read: about 290 sessions, enough to tell 260 sessions and the 252-session high
CHUNK = 400                 # companies per candles query, so the night never holds every company's year of candles at once

# the fields put on each company (fr.pz): read by the screen's rules (registry.py) and its "6 months" column (r126)
FIELDS = ("sh_counted", "sh_trend", "sh_rp", "sh_q6", "sh_near_high", "r126", "r63", "sh_sma50", "sh_sma200", "sh_hi252", "sh_sessions", "sh_tv20_cr", "sh_close",
          "sh_adr20", "sh_from_high", "sh_place6")
VERSION = 2                 # task #659: the kept readings (preset_meta 'model_fields') of an older version are worked out again, never read
ADR_SESSIONS = 20


def _mean(xs: Sequence[float]) -> float:
    return sum(xs) / len(xs)


def _r(x: Optional[float], d: int = 4) -> Optional[float]:
    return None if x is None or math.isnan(x) or math.isinf(x) else round(float(x), d)


def stock_fields(h: Sequence[Optional[float]], c: Sequence[Optional[float]], v: Sequence[Optional[float]], exch: Optional[str] = "NSE",
                 lo: Optional[Sequence[Optional[float]]] = None) -> Dict[str, Any]:
    """One company's readings on its last session (series oldest first, cut at the list's day). Every key of FIELDS but the industry ones is present."""
    lo = lo if lo is not None else [None] * len(c)
    rows = [(hh, cc, vv, ll) for hh, cc, vv, ll in zip(h, c, v, lo) if cc is not None and cc > 0]
    n = len(rows)
    out: Dict[str, Any] = {"sh_sessions": float(n), "sh_close": None, "sh_tv20_cr": None, "sh_sma50": None, "sh_sma200": None, "sh_hi252": None,
                           "r126": None, "r63": None, "sh_trend": None, "sh_near_high": None, "sh_counted": 0.0, "sh_adr20": None, "sh_from_high": None}
    if not n:
        return out
    cl = [float(x[1]) for x in rows]
    hi = [float(x[0]) if x[0] is not None and x[0] > 0 else float(x[1]) for x in rows]     # a bar without a high: its close
    last = cl[-1]
    out["sh_close"] = last
    tv = [cl[i] * float(rows[i][2]) for i in range(max(0, n - 20), n) if rows[i][2] is not None]   # a blank volume is not a zero day: left out of the average
    out["sh_tv20_cr"] = _r(_mean(tv) / 1e7) if tv else None
    if n >= 50:
        out["sh_sma50"] = _r(_mean(cl[-50:]))
    if n >= 200:
        out["sh_sma200"] = _r(_mean(cl[-200:]))
    out["sh_hi252"] = _r(max(hi[-252:])) if n >= 252 else None
    if n > 126:
        out["r126"] = _r((last / cl[-127] - 1.0) * 100.0)
    if n > 63:
        out["r63"] = _r((last / cl[-64] - 1.0) * 100.0)
    if out["sh_sma50"] is not None and out["sh_sma200"] is not None:
        out["sh_trend"] = 1.0 if last > out["sh_sma200"] and out["sh_sma50"] > out["sh_sma200"] else 0.0
    if out["sh_hi252"]:
        out["sh_near_high"] = 1.0 if last >= NEAR_HIGH * out["sh_hi252"] else 0.0
        out["sh_from_high"] = _r(max(0.0, (1.0 - last / out["sh_hi252"]) * 100.0))
    out["sh_adr20"] = adr(rows[-ADR_SESSIONS:]) if n >= ADR_SESSIONS else None
    counted = exch == "NSE" and n >= MIN_SESSIONS and last >= MIN_PRICE and out["sh_tv20_cr"] is not None and out["sh_tv20_cr"] >= MIN_TURNOVER_CR
    out["sh_counted"] = 1.0 if counted else 0.0
    return out


def adr(rows: Sequence[tuple]) -> Optional[float]:
    """Task #659: the average of (high - low) / close x 100 over the given sessions ((high, close, volume, low) rows); None when any of them has no high
    or low (a gap is never filled)."""
    xs = []
    for hh, cc, _, ll in rows:
        if hh is None or ll is None or hh <= 0 or ll <= 0 or hh < ll:
            return None
        xs.append((float(hh) - float(ll)) / float(cc) * 100.0)
    return _r(_mean(xs)) if xs else None


def places(values: Dict[str, float]) -> Dict[str, float]:
    """Task #659: symbol -> its place by value in one group, 1 = the highest; equal values share the better place."""
    return {s: float(1 + sum(1 for x in values.values() if x > v)) for s, v in values.items()}


def quarters(values: Dict[str, float]) -> Dict[str, float]:
    """symbol -> its quarter (1 = top) by value inside one group: ceil(rank / count x 4), the rank counted from the highest with ties sharing their average rank
    (the reference's rank(ascending=False, pct=True)). Empty when the group has fewer than Q6_MIN values."""
    if len(values) < Q6_MIN:
        return {}
    order = sorted(values, key=lambda s: -values[s])
    n, out, pos = len(order), {}, 0
    while pos < n:
        end = pos
        while end + 1 < n and values[order[end + 1]] == values[order[pos]]:
            end += 1
        avg = (pos + end) / 2.0 + 1.0            # 1-based average rank of the tied block
        for j in range(pos, end + 1):
            out[order[j]] = float(math.ceil(round(avg / n * 4, 9)))
        pos = end + 1
    return out


def industry_fields(by: Dict[str, Dict[str, Any]], sector: Dict[str, Dict[str, Any]]) -> None:
    """Adds sh_rp and sh_q6 to `by` (symbol -> stock_fields) from the sector reading (symbol -> sr_* fields), in place. The group is the company's Sector
    Pulse group (sr_slug); a company outside every counted group (a group with too few stocks is not on the board) gets neither."""
    groups: Dict[str, Dict[str, float]] = {}
    for sym, f in by.items():
        s = sector.get(sym) or {}
        rank, ranked = s.get("sr_rank"), s.get("sr_ranked")
        f["sh_rp"] = _r(float(rank) / float(ranked)) if isinstance(rank, (int, float)) and isinstance(ranked, (int, float)) and ranked > 0 else None
        f["sh_q6"] = None
        f["sh_place6"] = None
        slug = s.get("sr_slug")
        if slug and f.get("sh_counted") == 1.0 and f.get("r126") is not None:
            groups.setdefault(slug, {})[sym] = f["r126"]
    for members in groups.values():
        for sym, q in quarters(members).items():
            by[sym]["sh_q6"] = q
        for sym, k in places(members).items():
            by[sym]["sh_place6"] = k


def market_line(by: Dict[str, Dict[str, Any]], as_of: Optional[str]) -> Optional[Dict[str, Any]]:
    """The broad market line: the median 3-month return (r63, %) of the counted stocks. None when no counted stock has one."""
    xs = sorted(f["r63"] for f in by.values() if f.get("sh_counted") == 1.0 and f.get("r63") is not None)
    if not xs:
        return None
    m = len(xs) // 2
    med = xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2.0
    return {"median63": round(med, 2), "line": MARKET_LINE, "strong": med > MARKET_LINE, "asOf": as_of, "counted": sum(1 for f in by.values() if f.get("sh_counted") == 1.0)}


def build(series: Dict[str, Dict[str, list]], sector: Dict[str, Dict[str, Any]], as_of: date) -> Dict[str, Dict[str, Any]]:
    """symbol -> readings, from {symbol: {"t", "h", "c", "v", "exch"}} (oldest first), never using a bar after the list's day."""
    day = as_of.isoformat()
    by: Dict[str, Dict[str, Any]] = {}
    for sym, s in series.items():
        t = s.get("t") or []
        k = len(t)
        while k and str(t[k - 1])[:10] > day:
            k -= 1
        if not k:
            continue
        c = (s.get("c") or [])[:k]
        by[sym] = stock_fields((s.get("h") or c)[:k], c, (s.get("v") or [None] * k)[:k], s.get("exch"), (s.get("l") or [None] * k)[:k])
    industry_fields(by, sector)
    return by


async def read_candles(store, symbols: Sequence[str], days: int) -> Dict[str, Dict[str, list]]:
    """One candles query for the lists. In a job it is tried again after a pause when the database was slow or the connection dropped; the website asks
    once (a visitor is waiting). The last error is raised."""
    from .. import candles as exch
    from ..store import is_job_process, retry_transient
    return await retry_transient(lambda: exch.bulk(store, list(symbols), days), "daily prices for the ready-made lists", tries=3 if is_job_process() else 1)


async def load(store, symbols: Iterable[str], as_of: date, sector: Dict[str, Dict[str, Any]], why: Optional[list] = None) -> Dict[str, Dict[str, Any]]:
    """The readings of every company in `symbols` from the exchange candles, CHUNK companies a query. {} when the candles cannot be read, with the reason
    added to `why`: the caller must not publish a list that reads them (28 Dec 2026: five lists were saved with 0 companies that way)."""
    from ..store import describe_error
    syms = sorted(set(symbols))
    series: Dict[str, Dict[str, list]] = {}
    try:
        for i in range(0, len(syms), CHUNK):
            got = await read_candles(store, syms[i:i + CHUNK], READ_DAYS + max(0, (date.today() - as_of).days))
            for sym, s in got.items():        # the series as the reading needs it: the candles' open is not used (the low gives the daily range, task #659)
                series[sym] = {"t": s["t"], "h": s["h"], "l": s.get("l"), "c": s["c"], "v": s["v"], "exch": s.get("exch")}
    except Exception as exc:
        log.error("the candles were not read (%s): the lists that read a year of daily prices are not built", describe_error(exc), exc_info=True)
        if why is not None:
            why.append(f"a year of daily prices: {describe_error(exc)}")
        return {}
    import asyncio
    return await asyncio.to_thread(build, series, sector, as_of)   # 11 Dec 2026: every company's year of candles is counted in a worker thread, not on the event loop


def stale(sectors_day: Optional[str], as_of: date) -> bool:
    """SPEC B3: the industry readings are older than the list's prices (or missing), so the screen keeps its last list and date."""
    return not sectors_day or str(sectors_day)[:10] < as_of.isoformat()
