"""The official close, once the exchange has published it (task #942, 27 Dec 2026).

Why: after the close every page kept the day's LAST TRADE, or a midday price. On 24 Dec 2026, of 3,089 companies with an NSE row, 379 showed NSE's official
close; 2,354 showed exactly BSE's last trade, because the provider sends BSE's figures and Dhan's quotes were failing. FinLit already holds the official
closes the same evening (`daily_candles`, eod_bhav.py), from the exchanges' own files, with no provider.

THE RULE (`beats`). The official close of day D takes the place of any price of day D or earlier, whatever its clock time; any price of a later day takes
the place of the close. So a price of market hours is never touched. The close is one only
  - when its candle was stored after 16:00 IST of its own day (a part-day candle is no close), and
  - with the figures of ONE exchange: close, previous close, open, high, low and volume all come from the company's own rows (NSE where it has a code there,
    else BSE); two rows of different exchanges give the close without a day's change.
A held price of the SAME day more than 25% away is left alone (`far`): the two exchanges really differ (DHARAN 0.19 at BSE, 0.06 at NSE), or it is not the
same share. Such companies are listed in the nightly data checks, for a person.

A quote made here carries `official`: the exchange. The market value moves with the price by capmove's rules, and no day's change is shown over a bonus or
split (capmove.day_change): both exchanges give the previous close unadjusted.
"""
from __future__ import annotations

import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional

IST = timezone(timedelta(hours=5, minutes=30))
FAR = 0.25
LOOK_BACK = 12            # days: the last two sessions of a share that trades, over the longest exchange holiday
SQL = ("SELECT symbol, day, open, high, low, close, volume, exch FROM (SELECT c.*, row_number() OVER (PARTITION BY symbol ORDER BY day DESC) AS n FROM daily_candles c "
       "WHERE day >= $1 AND ($2::text[] IS NULL OR symbol = ANY($2::text[])) AND close > 0 AND loaded_at >= (day + time '16:00') AT TIME ZONE 'Asia/Kolkata') x "
       "WHERE n <= 2 ORDER BY symbol, day DESC")


def day_of(at: Any) -> Optional[date]:
    """The day of a quote's time, India time; None without one."""
    try:
        t = datetime.fromisoformat(str(at or ""))
    except ValueError:
        return None
    return (t.astimezone(IST) if t.tzinfo else t).date()


def quote(rows: List[Any]) -> Optional[Dict[str, Any]]:
    """The newest of a company's official candles (newest first) as a quote, or None. Pure."""
    if not rows:
        return None
    r, before = rows[0], rows[1] if len(rows) > 1 and rows[1]["exch"] == rows[0]["exch"] else None
    r2 = lambda v: round(float(v), 2) if v else None      # noqa: E731
    price, prev = r2(r["close"]), r2(before["close"]) if before else None
    return {"price": price, "previousClose": prev, "change": round(price - prev, 2) if prev else None,       # type: ignore[operator]
            "changePct": round((price / prev - 1) * 100, 2) if prev else None,       # type: ignore[operator]
            "open": r2(r["open"]), "high": r2(r["high"]), "low": r2(r["low"]), "volume": int(r["volume"]) if r["volume"] else None,
            "asOf": f"{r['day'].isoformat()}T15:30:00+05:30", "official": r["exch"]}


def beats(close: Optional[Dict[str, Any]], held: Optional[Dict[str, Any]]) -> bool:
    """Does the official close take the place of the price held? Pure."""
    if not close or not close.get("price") or not close.get("official"):
        return False
    if not held or not held.get("price"):
        return True
    a, b = day_of(close.get("asOf")), day_of(held.get("asOf"))
    return b is None or (a is not None and a >= b)


def far(close: Dict[str, Any], held: Optional[Dict[str, Any]]) -> bool:
    """The price held is of the same day and more than 25% away. Pure."""
    p = (held or {}).get("price")
    return bool(p and day_of(close.get("asOf")) == day_of((held or {}).get("asOf")) and abs(close["price"] / p - 1) > FAR)


def takes(close: Optional[Dict[str, Any]], held: Optional[Dict[str, Any]]) -> bool:
    return beats(close, held) and not far(close, held)       # type: ignore[arg-type]


async def load(store: Any, symbols: Optional[Iterable[str]] = None, today: Optional[date] = None) -> Dict[str, Dict[str, Any]]:
    """{symbol: its newest official close as a quote}, for the given companies or all. Reads two rows a company."""
    today = today or datetime.now(IST).date()
    syms = sorted(set(symbols)) if symbols is not None else None
    if syms == []:
        return {}
    rows: Dict[str, List[Any]] = {}
    async with store.pool.acquire() as conn:
        for r in await conn.fetch(SQL, today - timedelta(days=LOOK_BACK), syms):
            rows.setdefault(r["symbol"], []).append(r)
    return {s: q for s, rr in rows.items() if (q := quote(rr))}


async def load_safe(store: Any, symbols: Optional[Iterable[str]] = None) -> Dict[str, Dict[str, Any]]:
    """load(), or {} when it cannot be read: a price job goes on with the prices it has."""
    import logging
    try:
        return await load(store, symbols)
    except Exception:
        logging.getLogger("finlit.officialclose").warning("the official closes could not be read; the prices stay as they are", exc_info=True)
        return {}


async def share(store: Any, now: Optional[datetime] = None) -> Dict[str, int]:
    """Right after an exchange's file is stored (worker refresh-eod): the closes go where every page reads the latest price (livequote: company page, search,
    portfolio) and into the lists' and the screener's row (listing_quotes). Database and Redis only; the stored reports follow with the quote job."""
    from . import livequote
    from .screener import listing
    closes = await load(store, today=(now or datetime.now(IST)).astimezone(IST).date())
    return {"closes": len(closes), "shared": await livequote.save(store.redis, closes), "rows": await listing.at_close(store, closes)}


REPORTS_S, REPORTS_AT_ONCE = 240.0, 400


async def lay_on_reports(store, budget_s: float = REPORTS_S) -> dict:
    """The stored reports and the screener's scored companies follow the closes the same evening: the quotes job runs once after the session (15:47 IST),
    before the files are out. No provider and no Dhan call (refresh_quotes, closes_only). In parts of REPORTS_AT_ONCE, each finished with its screener
    rows; no new part after `budget_s`, so the job stays inside its time limit. What is left follows with the next quotes run, which reads the closes too."""
    from . import worker
    items = await store.quote_symbols()
    t0, done, updated = time.monotonic(), 0, 0
    for i in range(0, len(items), REPORTS_AT_ONCE):
        if time.monotonic() - t0 > budget_s:
            break
        part = items[i:i + REPORTS_AT_ONCE]
        updated += await worker.refresh_quotes(None, store, part, closes_only=True)      # type: ignore[arg-type]
        done += len(part)
    return {"looked": done, "updated": updated, "left": len(items) - done, "seconds": round(time.monotonic() - t0, 1)}
