"""Daily candles from the exchange (Dhan, NSE first), stored in `daily_candles`.

Why: the main provider's /daily-quotes names no exchange and its volumes are BSE-sized, so relative volume, value traded and every
chart pattern were reading a fifteenth of the real turnover. This module
  * loads candles nightly (`refresh`), a little more each run until a company has `days` of history, then only the new sessions;
  * puts them into a report's bundle in the provider's own shape (`apply`), so snapshot.build and every reader stay unchanged;
  * hands whole lists of companies to the pattern job in one query (`bulk`).

A company with no Dhan row, or with too few candles, keeps the provider's series exactly as before.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import date, timedelta
from statistics import median
from typing import Any, Dict, Iterable, List, Optional

from . import finedge_end

log = logging.getLogger(__name__)

MIN_ROWS = 60          # fewer candles than this and the provider's series is left alone (a listing of last month is the exception: see apply)
DEFAULT_DAYS = 1150    # a little over three years, for the weekly bars of the chart patterns
CALL_GAP = 0.25        # seconds between history calls


def payload(rows: Iterable[dict]) -> Dict[str, List[dict]]:
    """Candles in the main provider's /daily-quotes shape, so normalize.market.price_history reads them unchanged."""
    out = []
    for r in rows:
        if r.get("close") is None or r["close"] <= 0:
            continue
        day = r["day"].isoformat() if hasattr(r["day"], "isoformat") else str(r["day"])
        out.append({"quote_date": day, "open_price": r.get("open"), "high_price": r.get("high"), "low_price": r.get("low"),
                    "close_price": r["close"], "volume": r.get("volume")})
    return {"price": out}


def merge(provider: Any, candles: List[dict]) -> Dict[str, List[dict]]:
    """The exchange's candles for every day they cover, the provider's rows only for the days before the first candle.

    The older provider rows are scaled to meet the candles where the two overlap (the provider adjusts for splits and bonuses on its own
    schedule), unless they already agree within half a percent."""
    new = payload(candles)["price"]
    if not new:
        return provider if isinstance(provider, dict) else {"price": list(provider or [])}
    old = [r for r in ((provider.get("price") if isinstance(provider, dict) else provider) or []) if isinstance(r, dict)]
    day_of = lambda r: str(r.get("quote_date") or r.get("date") or "")[:10]
    close_of = lambda r: r.get("close_price") if r.get("close_price") is not None else r.get("close")
    first = new[0]["quote_date"]
    by_day = {r["quote_date"]: r["close_price"] for r in new}
    ratios = [by_day[day_of(r)] / float(close_of(r)) for r in old if day_of(r) in by_day and close_of(r) not in (None, 0, "")]
    k = median(ratios) if len(ratios) >= 5 else 1.0
    if not (0.02 < k < 50) or abs(k - 1) <= 0.005:
        k = 1.0
    older = []
    for r in old:
        if not day_of(r) or day_of(r) >= first:
            continue
        if k != 1.0:
            r = dict(r)
            for f in ("open_price", "high_price", "low_price", "close_price", "close"):
                if isinstance(r.get(f), (int, float)):
                    r[f] = round(r[f] * k, 2)
        older.append(r)
    return {"price": older + new}


# Task #659, fault 6 (the team's check of 17 Dec 2026): the charts of TECHM and SPAL showed a crash that did not happen. The nightly load fetches only the
# sessions since a company's last stored day, so the days before a bonus or split stay at the old price. Each action here is confirmed from the exchange
# announcement as reported in the press, never guessed from the prices: (ex-date near, price ratio, what it was). A stored series is put on today's footing
# only where it really falls by about that ratio within ACTION_DAYS of the date.
ACTIONS: Dict[str, List[tuple]] = {
    "TECHM": [("2026-11-30", 2.0, "1:1 bonus, record date 30 Nov 2026")],
    "SPAL": [("2026-12-10", 5.0, "1:5 split, record date 10 Dec 2026")],
    # 28 Dec 2026 (task #942): both read in the company's own filing to NSE. The page showed 56.03 -> 21.61 and 602.55 -> 134.16 as one day's fall
    "VGL": [("2026-11-27", 2.5, "split Rs 5 to Rs 2, record date 27 Nov 2026")],
    "KAPSTON": [("2026-12-10", 5.0, "split Rs 5 to Re 1, record date 10 Dec 2026")],
}


def actions_of(symbol: str) -> List[tuple]:
    """The confirmed actions of a company: the list above, and the bonus or split a person settled from the company's filing (settled_shares: its record
    date and the new shares for each old one), so that one row there puts the market value and the chart right. The list above goes first."""
    from .settled_shares import NEW_PER_OLD, ROWS
    sym = str(symbol or "").upper()
    known = list(ACTIONS.get(sym) or [])
    row, ratio = ROWS.get(sym), NEW_PER_OLD.get(sym)
    if row and row.ex and ratio and not any(abs((date.fromisoformat(ex) - row.ex).days) <= ACTION_DAYS for ex, *_ in known):
        known.append((row.ex.isoformat(), float(ratio), f"{row.what}, record date {row.ex.day} {row.ex.strftime('%b %Y')}"))
    return known


ACTION_DAYS = 15        # the stored fall may sit a few sessions from the record date (the ex-date, a late load)
ACTION_FIT = 0.15       # the fall must be within 15% of the action's ratio
FALL_FLAG = 0.6         # a one-day close below 60% of the one before (a fall of more than 40%) is flagged for a check


def adjust(symbol: str, s: Dict[str, list]) -> Dict[str, list]:
    """Task #659, fault 6: the series {"t", "o", "h", "l", "c", "v", ...} with the days before a recorded bonus or split divided by its ratio (volumes
    multiplied), when the series still holds the unadjusted fall. Unchanged otherwise (a series already adjusted has no such fall)."""
    acts = actions_of(symbol)
    t, c = (s or {}).get("t") or [], (s or {}).get("c") or []
    if not acts or len(t) < 2 or len(c) != len(t):
        return s
    out = s
    for ex, ratio, _ in acts:
        ex_d = date.fromisoformat(ex)
        for i in range(1, len(t)):
            a, b = out["c"][i - 1], out["c"][i]
            if not a or not b or abs(date.fromisoformat(str(t[i])[:10]) - ex_d).days > ACTION_DAYS:
                continue
            if abs((a / b) / ratio - 1) <= ACTION_FIT:
                out = {k: (list(v) if isinstance(v, list) else v) for k, v in out.items()}
                for k in ("o", "h", "l", "c"):
                    col = out.get(k)
                    if isinstance(col, list):
                        for j in range(i):
                            if isinstance(col[j], (int, float)):
                                col[j] = round(col[j] / ratio, 2)
                vol = out.get("v")
                if isinstance(vol, list):
                    for j in range(i):
                        if isinstance(vol[j], (int, float)):
                            vol[j] = int(round(vol[j] * ratio))
                break
    return out


def adjust_rows(symbol: str, rows: List[dict]) -> List[dict]:
    """adjust() for rows of {day, open, high, low, close, volume, ...}."""
    if len(rows) < 2 or not actions_of(symbol):
        return rows
    s = {"t": [r["day"].isoformat() if hasattr(r["day"], "isoformat") else str(r["day"]) for r in rows],
         "o": [r.get("open") for r in rows], "h": [r.get("high") for r in rows], "l": [r.get("low") for r in rows],
         "c": [r.get("close") for r in rows], "v": [r.get("volume") for r in rows]}
    a = adjust(symbol, s)
    if a is s:
        return rows
    return [{**r, "open": a["o"][k], "high": a["h"][k], "low": a["l"][k], "close": a["c"][k], "volume": a["v"][k]} for k, r in enumerate(rows)]


def falls(t: List[str], c: List[Any], limit: float = FALL_FLAG) -> List[tuple]:
    """The one-day falls of more than 40% in a series: [(day before, close, day, close)]."""
    return [(t[i - 1], c[i - 1], t[i], c[i]) for i in range(1, len(t)) if c[i - 1] and c[i] and c[i] / c[i - 1] < limit]


# 22 Dec 2026 (for #899, docs/finlit-ai/FINEDGE-AFTER-26-DEC.md): after FinEdge's access ends no source gives FinLit a new split or bonus, so a
# fall it would have explained is named on the report instead (snapshot: events.unadjustedFalls and a data-quality note); nothing is adjusted
# from the prices alone
ACTIONS_SOURCE_ENDS = finedge_end.LAST_DAY
ACTIONS_NOTE = (f"Splits and bonuses after {finedge_end.LAST_DAY_TEXT} are not in this data (FinLit's corporate-actions source ended then): per-share history, "
                "dividends per share and yields are not adjusted for one after that date unless it is marked here.")


def unadjusted_after(symbol: str, t: List[str], c: List[Any], since: date = ACTIONS_SOURCE_ENDS) -> List[dict]:
    """The one-day falls of more than 40% in a company's closes after `since` that no recorded action (ACTIONS) explains: a split or bonus FinLit
    has no record of, or a real crash. [{"from", "fromClose", "day", "close", "fall"}]. Pure: tested."""
    acts = actions_of(symbol)
    out = []
    for prev_day, prev, day, close in falls(t, c):
        d = date.fromisoformat(str(day)[:10])
        if d <= since:
            continue
        if any(abs((d - date.fromisoformat(ex)).days) <= ACTION_DAYS and abs((prev / close) / ratio - 1) <= ACTION_FIT for ex, ratio, _ in acts):
            continue
        out.append({"from": str(prev_day)[:10], "fromClose": float(prev), "day": str(day)[:10], "close": float(close),
                    "fall": round(100 * (1 - float(close) / float(prev)), 1)})
    return out


async def big_falls(store, days: int = 400) -> List[dict]:
    """Task #659, fault 6: every company whose stored candles hold a one-day fall of more than 40% in the last `days` that no recorded action explains,
    for a check (a bonus or split not adjusted, or a real crash). Read-only."""
    async with store.pool.acquire() as conn:
        recs = await conn.fetch(
            "SELECT symbol, day, close, prev_day, prev FROM (SELECT symbol, day, close, lag(close) OVER w AS prev, lag(day) OVER w AS prev_day FROM daily_candles "
            "WHERE day >= $1 AND close > 0 WINDOW w AS (PARTITION BY symbol ORDER BY day)) x WHERE prev > 0 AND close < prev * $2 ORDER BY symbol, day",
            date.today() - timedelta(days=days), FALL_FLAG)
    out = []
    for r in recs:
        acts = actions_of(r["symbol"])
        if any(abs((r["day"] - date.fromisoformat(ex)).days) <= ACTION_DAYS and abs((r["prev"] / r["close"]) / ratio - 1) <= ACTION_FIT for ex, ratio, _ in acts):
            continue
        out.append({"symbol": r["symbol"], "from": r["prev_day"].isoformat(), "fromClose": float(r["prev"]), "day": r["day"].isoformat(), "close": float(r["close"]),
                    "fall": round(100 * (1 - float(r["close"]) / float(r["prev"])), 1)})
    return out


def overlap_moved(stored: Dict[date, float], rows: List[dict], tol: float = 0.02) -> bool:
    """Task #659, fault 6: the provider's candles for days already stored disagree with them by more than `tol` on the median (it has put its history
    on a new footing after a bonus or split), so the whole history is loaded again instead of only the new days."""
    ratios = [float(r["close"]) / stored[r["day"]] for r in rows if r.get("day") in stored and stored[r["day"]] and r.get("close")]
    return len(ratios) >= 2 and abs(median(ratios) - 1) > tol


async def rows_for(store, symbol: str, days: int = DEFAULT_DAYS) -> List[dict]:
    async with store.pool.acquire() as conn:
        recs = await conn.fetch("SELECT day, open, high, low, close, volume, exch FROM daily_candles WHERE symbol = $1 AND day >= $2 ORDER BY day",
                                symbol.upper(), date.today() - timedelta(days=days))
    return adjust_rows(symbol, [dict(r) for r in recs])


async def apply(store, bundle: dict, symbol: str) -> Optional[str]:
    """Swap the bundle's daily quotes for the stored exchange candles. Returns the exchange used, or None when the bundle was left alone."""
    rows = await rows_for(store, symbol)
    if not rows:
        return None
    young = len(rows) < MIN_ROWS and not ((bundle.get("daily_quotes") or {}).get("price") if isinstance(bundle.get("daily_quotes"), dict) else None)
    if len(rows) < MIN_ROWS and not young:
        return None
    bundle["daily_quotes"] = merge(bundle.get("daily_quotes"), rows)
    bundle["price_source"] = {"exchange": rows[-1]["exch"], "via": "dhan", "days": len(rows), "from": rows[0]["day"].isoformat(), "to": rows[-1]["day"].isoformat()}
    (bundle.get("errors") or {}).pop("daily_quotes", None)
    return rows[-1]["exch"]


async def bulk(store, symbols: List[str], days: int = 400) -> Dict[str, Dict[str, list]]:
    """{symbol: {"t", "o", "h", "l", "c", "v", "exch"}} for the pattern job: one query, oldest day first."""
    out: Dict[str, Dict[str, list]] = {}
    async with store.pool.acquire() as conn:
        recs = await conn.fetch("SELECT symbol, day, open, high, low, close, volume, exch FROM daily_candles WHERE symbol = ANY($1::text[]) AND day >= $2 "
                                "ORDER BY symbol, day", [s.upper() for s in symbols], date.today() - timedelta(days=days))
    for r in recs:
        o = out.setdefault(r["symbol"], {"t": [], "o": [], "h": [], "l": [], "c": [], "v": [], "exch": r["exch"]})
        o["t"].append(r["day"].isoformat()); o["o"].append(r["open"]); o["h"].append(r["high"]); o["l"].append(r["low"]); o["c"].append(r["close"]); o["v"].append(r["volume"])
    return {sym: adjust(sym, o) for sym, o in out.items()}


async def newest_session(store, min_companies: int = 50) -> Optional[str]:
    """Task #394: the newest day the candle store holds as a real session (candles for at least `min_companies` companies, so one stray row is not a
    session), or None. The job compares it with the session it expected, so a night the exchange's candles were not out yet is not counted as done."""
    async with store.pool.acquire() as conn:
        d = await conn.fetchval("SELECT day FROM daily_candles WHERE day >= current_date - 15 GROUP BY day HAVING count(*) >= $1 ORDER BY day DESC LIMIT 1", min_companies)
    return d.isoformat() if d else None


async def has_new_session(store) -> bool:
    """Task #394, the candles job's probe: the exchange has a session the candle store does not hold yet. The session is the one the last technicals
    run confirmed from Dhan's own candles (prism:tech:target, for today's expected session), so a holiday or a morning before the candles are out
    is never work. Answers the case of 25 Nov 2026: the after-close run found no 25 Nov candles, Dhan had them by 04:50 IST, and the charts waited a
    whole day for the next evening's run."""
    import json
    from datetime import datetime, timezone
    from .prism_candles import expected_session
    from .prism_technical import TARGET_KEY
    raw = await store.redis.get(TARGET_KEY)
    got = json.loads(raw) if raw else None
    if not isinstance(got, dict) or got.get("expected") != expected_session(datetime.now(timezone.utc)).isoformat() or not got.get("target"):
        return False
    return (await newest_session(store) or "") < got["target"]


async def refresh(store, dhan, symbols: Optional[List[str]] = None, days: int = DEFAULT_DAYS, max_minutes: float = 45.0, limit: Optional[int] = None) -> dict:
    """Bring `daily_candles` up to yesterday's close (today's, once the session is over), oldest-loaded companies first.

    A company seen for the first time gets `days` of history in one call; afterwards only the sessions since its last stored day, with five days
    of overlap so a corrected candle is picked up. Time-boxed: what does not fit tonight is first in line tomorrow."""
    from .dhan import security_map

    started = time.monotonic(); today = date.today()
    async with store.pool.acquire() as conn:
        if symbols is None:
            recs = await conn.fetch("SELECT c.symbol, max(d.day) AS last, max(d.loaded_at) AS seen FROM companies c LEFT JOIN daily_candles d ON d.symbol = c.symbol "
                                    "GROUP BY c.symbol ORDER BY max(d.loaded_at) NULLS FIRST, c.symbol")
        else:
            recs = await conn.fetch("SELECT c.symbol, max(d.day) AS last FROM companies c LEFT JOIN daily_candles d ON d.symbol = c.symbol "
                                    "WHERE c.symbol = ANY($1::text[]) GROUP BY c.symbol", [s.upper() for s in symbols])
    last = {r["symbol"]: r["last"] for r in recs}
    order = [r["symbol"] for r in recs][:limit] if limit else [r["symbol"] for r in recs]
    out = {"asked": len(order), "loaded": 0, "rows": 0, "no_match": 0, "empty": 0, "failed": 0, "nse": 0, "bse": 0, "left": 0}
    for i in range(0, len(order), 500):
        chunk = order[i:i + 500]; ids = await security_map(store, chunk)
        for n, sym in enumerate(chunk):
            if time.monotonic() - started > max_minutes * 60:
                out["left"] = len(order) - i - n
                out["newestSession"] = await newest_session(store)
                return out
            hit = ids.get(sym)
            if not hit:
                out["no_match"] += 1
                continue
            seg, sid = hit
            start = (last[sym] - timedelta(days=5)) if last.get(sym) else today - timedelta(days=days)
            try:
                rows = await dhan.daily(sid, seg, start, today + timedelta(days=1))
                if last.get(sym) and rows:      # task #659, fault 6: the provider moved its history (a bonus or split): load all of it again
                    async with store.pool.acquire() as conn:
                        had = {r["day"]: float(r["close"]) for r in await conn.fetch(
                            "SELECT day, close FROM daily_candles WHERE symbol = $1 AND day >= $2 AND close > 0", sym, start)}
                    if overlap_moved(had, rows):
                        log.warning("daily candles of %s moved on days already stored (a bonus or split): loading its whole history again", sym)
                        await asyncio.sleep(CALL_GAP)
                        rows = await dhan.daily(sid, seg, today - timedelta(days=days), today + timedelta(days=1))
                        out["reloaded"] = out.get("reloaded", 0) + 1
            except Exception:
                log.exception("daily candles failed for %s", sym); out["failed"] += 1
                await asyncio.sleep(CALL_GAP)
                continue
            rows = [r for r in rows if r.get("close") and r["close"] > 0 and (r.get("volume") or 0) >= 0]
            if not rows:
                out["empty"] += 1
            else:
                exch = "NSE" if seg == "NSE_EQ" else "BSE"
                async with store.pool.acquire() as conn:
                    await conn.executemany(
                        "INSERT INTO daily_candles (symbol, day, open, high, low, close, volume, exch) VALUES ($1, $2, $3, $4, $5, $6, $7, $8) "
                        "ON CONFLICT (symbol, day) DO UPDATE SET open = EXCLUDED.open, high = EXCLUDED.high, low = EXCLUDED.low, close = EXCLUDED.close, "
                        "volume = EXCLUDED.volume, exch = EXCLUDED.exch, loaded_at = now()",
                        [(sym, r["day"], r.get("open"), r.get("high"), r.get("low"), r["close"], int(r["volume"]) if r.get("volume") is not None else None, exch) for r in rows])
                out["loaded"] += 1; out["rows"] += len(rows); out["nse" if exch == "NSE" else "bse"] += 1
            await asyncio.sleep(CALL_GAP)
    out["newestSession"] = await newest_session(store)
    try:        # task #659, fault 6: one-day falls of more than 40% no recorded action explains, kept for a check (never stops the job)
        flagged = await big_falls(store)
        out["bigFalls"] = len(flagged)
        out["bigFallNames"] = sorted({f["symbol"] for f in flagged})[:40]
        await store.redis.set(FALLS_KEY, json.dumps({"checked": today.isoformat(), "falls": flagged}), ex=8 * 86400)
        if flagged:
            log.warning("daily candles: %d one-day falls of more than 40%% to check (bonus or split not adjusted, or a real fall): %s",
                        len(flagged), ", ".join(out["bigFallNames"]))
    except Exception:
        log.warning("daily candles: the big-fall check was not made", exc_info=True)
    return out


FALLS_KEY = "cdl:falls"
