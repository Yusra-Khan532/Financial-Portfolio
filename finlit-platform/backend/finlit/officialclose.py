"""The official close, once the exchange has published it (task #942, 27 Dec 2026).

Why: after the close every page kept the day's LAST TRADE, or a midday price. On 24 Dec 2026, of 3,089 companies with an NSE row, 379 showed NSE's official
close; 2,354 showed exactly BSE's last trade, because the provider sends BSE's figures and Dhan's quotes were failing. FinLit already holds the official
closes the same evening (`daily_candles`, eod_bhav.py), from the exchanges' own files, with no provider.

THE RULE (`beats`). The official close of day D takes the place of any price of day D or earlier, whatever its clock time; any price of a later day takes
the place of the close. So a price of market hours is never touched. The closing auction's price (15:38 to 15:40, task of 29 Dec) is a price of day D like any other. The close is one only
  - when its candle was stored after 16:00 IST of its own day (a part-day candle is no close), and
  - with the figures of ONE exchange: close, previous close, open, high, low and volume all come from the company's own rows (NSE where it has a code there,
    else BSE); two rows of different exchanges give the close without a day's change.
A held price of the SAME day more than 25% away is left alone (`far`): the two exchanges really differ (DHARAN 0.19 at BSE, 0.06 at NSE), or it is not the
same share. Such companies are listed in the nightly data checks, for a person.

A quote made here carries `official`: the exchange. The market value moves with the price by capmove's rules, and no day's change is shown over a bonus or
split (capmove.day_change): both exchanges give the previous close unadjusted.
"""
from __future__ import annotations

import asyncio
import logging
import os
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable, Dict, Iterable, List, Optional

IST = timezone(timedelta(hours=5, minutes=30))
log = logging.getLogger("finlit.officialclose")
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
    try:
        return await load(store, symbols)
    except Exception:
        log.warning("the official closes could not be read; the prices stay as they are", exc_info=True)
        return {}


async def share(store: Any, now: Optional[datetime] = None) -> Dict[str, int]:
    """Right after an exchange's file is stored (worker refresh-eod): the closes go where every page reads the latest price (livequote: company page, search,
    portfolio) and into the lists' and the screener's row (listing_quotes). Database and Redis only; the stored reports follow with the quote job."""
    from . import livequote
    from .screener import listing
    closes = await load(store, today=(now or datetime.now(IST)).astimezone(IST).date())
    return {"closes": len(closes), "shared": await livequote.save(store.redis, closes), "rows": await listing.at_close(store, closes)}


REPORTS_S, REPORTS_AT_ONCE, REPORTS_PAUSE_S = 240.0, 400, 1.0
REPORTS_SWITCH = "OFFICIAL_CLOSE_REPORTS"          # "0" switches the step below off (docs/JOBS.md)
REPORTS_AT_KEY = "close:reports:at"                # the first company of the part not reached; no key: from the start


async def unfinished(store) -> bool:
    """Did the last run of lay_on_reports stop before the end? A read that fails says no."""
    try:
        return bool(await store.redis.get(REPORTS_AT_KEY))
    except Exception:
        return False


async def lay_on_reports(store, budget_s: float = REPORTS_S, free_mb: Optional[Callable[[], int]] = None) -> dict:
    """The stored reports and the screener's scored companies follow the closes the same evening: the quotes job runs once after the session (15:47 IST)
    and the closing auction's rounds end at 15:50 (quotes_live.py), both before the files are out. No provider and no Dhan call (refresh_quotes, closes_only: a company whose close is already there, or whose price is of a
    later session, is not written). REPORTS_AT_ONCE companies at a time, each part finished with its screener rows and followed by a short pause.

    It stops early, and says so, after `budget_s` or when the jobs' own measure finds no memory free above what is kept for the website
    (jobs/resources.free_memory_mb). The next run goes on where this one stopped. Never raises: the files are loaded, whatever happens here."""
    from . import worker
    if os.getenv(REPORTS_SWITCH, "1").strip() == "0":
        return {"off": True}
    if free_mb is None:
        from .jobs.resources import free_memory_mb
        free_mb = lambda: free_memory_mb()[0]      # noqa: E731
    t0, done, updated, why = time.monotonic(), 0, 0, None
    items: List[Any] = []
    try:
        items = sorted(await store.quote_symbols())
        raw = await store.redis.get(REPORTS_AT_KEY)
        first = (raw.decode() if isinstance(raw, bytes) else raw) or ""
        at = next((i for i, x in enumerate(items) if x[0] >= first), 0)
        items = items[at:] + items[:at]
        while done < len(items):
            why = "the time limit" if time.monotonic() - t0 > budget_s else "no memory free" if free_mb() <= 0 else None
            if why:
                break
            part = items[done:done + REPORTS_AT_ONCE]
            updated += await worker.refresh_quotes(None, store, part, closes_only=True)      # type: ignore[arg-type]
            done += len(part)
            if done < len(items):
                await store.redis.set(REPORTS_AT_KEY, items[done][0], ex=2 * 86400)
                await asyncio.sleep(REPORTS_PAUSE_S)
        if items and done >= len(items):
            await store.redis.delete(REPORTS_AT_KEY)
    except Exception as exc:
        log.exception("the official closes were stored; laying them on the reports stopped")
        why = type(exc).__name__
    out = {"looked": done, "updated": updated, "left": len(items) - done, "seconds": round(time.monotonic() - t0, 1), **({"stopped": why} if why else {})}
    if why:
        log.warning("official closes: %d of %d stored reports not reached this run (%s); the next run goes on there", out["left"], len(items), why)
    return out
