"""Company profile, live quote and daily price history."""

from __future__ import annotations

import re
from statistics import median
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from .common import DATE_MAX_YEAR, DATE_MIN_YEAR, _bad, iso, parse_date, rnd, to_number


# ---------------------------------------------------------------- profile

def _name(given: Optional[str], listed: Optional[str]) -> Optional[str]:
    """Task #657: the provider's profile cuts a name at 35 characters, as its symbol list does; the company list's name, completed from the
    depository's list (finlit/company_names.py), is used when the profile's is exactly 35 characters and the list's is longer."""
    if given and listed and len(given) == 35 and len(listed) > 35:
        return listed
    return given or listed


def profile(payload: Any, symbol_row: Optional[dict] = None) -> dict:
    p = payload if isinstance(payload, dict) else {}
    s = symbol_row or {}
    description = (p.get("description") or "").strip()
    own_code = bool(s.get("symbol")) and s.get("nse_code") == s["symbol"]      # task #936: GATECHDVR, which the provider calls GATECH
    employees = None
    match = re.search(r"employs\s+([\d,]+)", description)
    if match:
        employees = int(match[1].replace(",", ""))
    return {
        "symbol": p.get("symbol") or s.get("symbol"),
        "name": _name(p.get("name"), s.get("name")),
        "nse": s["symbol"] if own_code else p.get("nse_code") or s.get("nse_code"),
        "bse": (s.get("bse_code") if s.get("provider_codes") else None) or p.get("bse_code") or s.get("bse_code"),
        "sector": p.get("sector"),
        "industry": p.get("industry"),
        "subIndustry": p.get("sub_industry"),
        "macroSector": p.get("macro_sector"),
        "website": p.get("website"),
        "description": description or None,
        "employees": employees,
        "marketCapCr": rnd(p.get("market_cap")),
        "hasConsolidated": bool(s.get("consolidated_ind", True)),
    }


# ---------------------------------------------------------------- quote

def ist_timestamp(value: Any) -> Optional[str]:
    """FinEdge sends Indian local time with a misleading 'Z' (e.g. '2026-09-29T15:59:02Z' for a trade at
    15:59 IST, just after the NSE close; read as UTC it would be 21:29 IST, when the market is shut).
    Re-label it with the real +05:30 offset so every client shows the right time."""
    if not value:
        return None
    text = str(value).strip().replace(" ", "T")
    match = re.match(r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?)(?:\.\d+)?(Z|[+-]\d{2}:?\d{2})?$", text)
    if not match:
        return None
    stamp, zone = match.groups()
    if not DATE_MIN_YEAR <= int(stamp[:4]) <= DATE_MAX_YEAR:   # 23 Dec 2026 (for #899): a placeholder time (0001-01-01T00:00:00) is no time
        return _bad(value)
    if zone and zone != "Z":
        return stamp + zone  # an explicit offset is trusted as sent
    return stamp + "+05:30"


def quote(payload: Any, symbol: str) -> dict:
    data = payload.get(symbol) if isinstance(payload, dict) else None
    if not isinstance(data, dict):
        return {}
    price = to_number(data.get("current_price"))
    change_pct = to_number(data.get("change")) if price else None      # task #942: no price, no day's change (the provider sends -100 for a share that did not trade)
    previous = round(price / (1 + change_pct / 100), 2) if price and change_pct is not None else None
    from ..settled_shares import on_quote       # task #935: the few companies whose share count was settled from a filing
    return on_quote({
        "price": rnd(price),
        "changePct": rnd(change_pct),
        "change": rnd(price - previous) if price and previous else None,
        "previousClose": previous,
        "open": rnd(data.get("open_price")),
        "high": rnd(data.get("high_price")),
        "low": rnd(data.get("low_price")),
        "high52": rnd(data.get("high52")),
        "low52": rnd(data.get("low52")),
        "volume": int(to_number(data.get("volume")) or 0) or None,
        "marketCapCr": rnd(data.get("market_cap")),
        "asOf": ist_timestamp(data.get("tradetime")),
    }, symbol)


_IST = timezone(timedelta(hours=5, minutes=30))


def _moment(value: Any) -> Optional[datetime]:
    """A quote's time as an aware datetime: an offset as sent; no offset is Indian time; a date alone is that day's close (15:30 IST)."""
    text = str(value or "").strip()
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if not DATE_MIN_YEAR <= dt.year <= DATE_MAX_YEAR:
        # 23 Dec 2026 (for #899; the owner's traceback: MIDHANI and GPPL failed whole at newest_quote's astimezone, "date value out of range"): a
        # placeholder time, here or in a report stored before ist_timestamp refused it, is no time
        return _bad(value)
    if len(text) == 10:
        dt = dt.replace(hour=15, minute=30)
    return dt if dt.tzinfo else dt.replace(tzinfo=_IST)


def not_older(new_as_of: Any, held_as_of: Any) -> bool:
    """May a quote with time `new_as_of` replace one held with time `held_as_of`? Only when its time is known and not older (a held quote with no
    time gives way; a new one with no time, or one that cannot be read, never does). Shared by the quote job (worker.fallback_not_older, #899) and
    every report build (newest_quote, task #923). Pure."""
    new = _moment(new_as_of)
    if new is None:
        return False
    held = _moment(held_as_of)
    return True if held is None else new >= held


def shares_day(q: Optional[dict]) -> Optional[str]:
    """The day the share count behind a PROVIDER's quote belongs to: the quote's own day (India), when it has a price and a market value. Pure."""
    at = _moment((q or {}).get("asOf"))
    return at.astimezone(_IST).date().isoformat() if at and q.get("price") and q.get("marketCapCr") else None    # type: ignore[union-attr]


def newest_count(out: dict, live: Optional[dict], held: Optional[dict]) -> dict:
    """Task #935, step C1 (26 Dec 2026): the price and the share count each keep their own day, and the newest count wins whatever the newer price is.
    Before, the newer price came with its own older market value: a provider's file with new shares (a QIP, a bonus) dated the day before, or the same
    day at 15:30 against a price held from 15:59, was dropped, and the page kept the old count for good.

    `live` is the provider's quote (its count is of its own day), `held` the stored report's (`sharesDay`, kept through every price move; one stored
    before this field has no day and gives way to a dated one). On the same day the provider's count is taken. Neither has one: nothing changes.
    On the day of a bonus or split the value is held back until the new count is in (capmove, step C3). Pure."""
    from .. import capmove
    counts = []
    for q, day in ((live, shares_day(live)), (held, (held or {}).get("sharesDay"))):
        if q and q.get("price") and q.get("marketCapCr"):
            counts.append((str(day or ""), q))
    hold = capmove.begin(held, out.get("price"), out.get("asOf"))
    if hold:
        day_ = shares_day(live)
        if day_ and capmove.ends(hold, live["marketCapCr"] / live["price"], day_, out["price"]):        # type: ignore[index]
            counts = [c for c in counts if c[1] is live]          # the new count is in: from now on only that one
        else:
            return capmove.lay(dict(out), {**{k: held[k] for k in ("sharesDay", "actionDays") if held.get(k)}, "capHold": hold})      # type: ignore[index]
    if not counts or not out.get("price"):
        return out
    day, src = max(counts, key=lambda c: c[0])                   # the provider's is first in the list, so it wins a tie
    res = {k: v for k, v in out.items() if k not in ("sharesDay", "capHold")}
    if out.get("marketCapCr") is None or out["price"] != src["price"] or out["marketCapCr"] != src["marketCapCr"]:
        res["marketCapCr"] = round(src["marketCapCr"] * out["price"] / src["price"], 2)
    return {**res, **({"sharesDay": day} if day else {})}


def newest_quote(live: dict, held: Optional[dict], history: dict, at_close: Optional[dict] = None) -> Tuple[dict, Optional[str]]:
    """Task #923, B2 (22 Dec 2026): the quote a report build uses, and why it is not the bundle's own (None when it is).

    1. The quote the stored report already holds (`held`, its summary's quote: the quote job keeps it current from Dhan) wins when the bundle's
       quote is older or has no time. After FinEdge ends the bundle's quote is the stored copy's or the platform's, the last day's price, and a rebuild
       must never put it back over a newer one.
    2. A quote whose day is before the last official daily candle gives way to that candle's close (its previous close the candle before; the
       market cap moves with the price), dated with the candle's day.
       `at_close` (officialclose.quote, task #942): the exchange's close of that day also takes the place of a last trade or midday price of the SAME day.
    3. The market value is that price x the newest share count of the two quotes (newest_count, task #935).
    Pure."""
    out, why = dict(live or {}), None
    if held and held.get("price") and (not out.get("price") or not not_older(out.get("asOf"), held.get("asOf"))):
        out, why = {k: v for k, v in held.items() if k not in ("refPrice",)}, "held"
    days, closes = history.get("t") or [], history.get("c") or []
    at = _moment(out.get("asOf"))
    if days and closes and closes[-1]:
        last = parse_date(days[-1])
        if last and (at is None or not out.get("price") or at.astimezone(_IST).date() < last):
            close, prev = closes[-1], (closes[-2] if len(closes) > 1 else None)
            cap = out.get("marketCapCr")
            out = {**{k: out.get(k) for k in ("high52", "low52")}, "price": close, "previousClose": prev,
                   "change": round(close - prev, 2) if prev else None, "changePct": round((close / prev - 1) * 100, 2) if prev else None,
                   "marketCapCr": round(cap * close / out["price"], 2) if cap and out.get("price") else None, "asOf": last.isoformat()}
            why = "candle"
    from .. import officialclose
    if officialclose.takes(at_close, out):
        cap, was = out.get("marketCapCr"), out.get("price")
        out = {**{k: out.get(k) for k in ("high52", "low52")}, **at_close, "marketCapCr": round(cap * at_close["price"] / was, 2) if cap and was else None}       # type: ignore[dict-item,index]
        why = "close"
    return newest_count(out, live, held), why


def first_own(held: dict) -> dict:
    """Task #936: a held quote that may be the company's other share's (it has no `ownShare` mark), ready to be followed by the share's first own price:
    without its time, so the step between the two prices is not taken for a bonus or split (capmove), and with the market value a hold that began on
    such a step had put aside. Its share count (value / price) is the share's own: the provider sends each share its own value. Pure."""
    out, hold = {k: v for k, v in held.items() if k != "capHold"}, held.get("capHold") or {}
    if hold.get("cap") and hold.get("shares"):
        out.update(marketCapCr=hold["cap"], price=round(hold["cap"] / hold["shares"], 4))
    return {**out, "asOf": None}


def own_share_quote(held: Optional[dict], history: dict) -> Tuple[dict, Optional[dict]]:
    """Task #936: (the bundle's quote, the held quote) for a share the provider calls by another share's code. Its quote is not used. A held price marked
    `ownShare` (from Dhan's quote for the share's own symbol, or an exchange candle) is judged by its day like any other; one without the mark may be the
    other share's and gives way to the exchange's own candle (newest_quote takes it for a quote with no time, and moves the market value with it). With
    no candle at all the held one stays as it is. The held 52-week high and low go in every case: they came from the provider, perhaps for the other
    share, and nothing would ever end them; the range is then the year of the share's own candles (snapshot.py range52). Pure."""
    if held:
        held = {k: v for k, v in held.items() if k not in ("high52", "low52")}
        if history.get("t") and not held.get("ownShare"):
            held = first_own(held)
    return {}, held


# ---------------------------------------------------------------- price history

def price_history(payload: Any, outlier_threshold: float = 0.35, window: int = 5) -> dict:
    """Daily OHLCV, oldest first, as compact parallel arrays. Removes bad ticks:
    closes <= 0, and isolated closes more than `outlier_threshold` away from the median
    of their neighbours (the live site showed BPCL dropping to ₹0 in Aug 2026)."""
    rows = payload.get("price") if isinstance(payload, dict) else payload
    clean = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        day = parse_date(row.get("quote_date") or row.get("date"))
        close = to_number(row.get("close_price") if row.get("close_price") is not None else row.get("close"))
        if day is None or close is None:
            continue
        clean.append({
            "d": day, "o": to_number(row.get("open_price")), "h": to_number(row.get("high_price")),
            "l": to_number(row.get("low_price")), "c": close, "v": to_number(row.get("volume")),
        })
    by_day = {r["d"]: r for r in clean}  # de-duplicate dates, keep last
    ordered = [by_day[d] for d in sorted(by_day)]

    removed = []
    kept = []
    for i, row in enumerate(ordered):
        if row["c"] <= 0:
            removed.append(row["d"].isoformat())
            continue
        neighbours = [r["c"] for r in ordered[max(0, i - window):i] + ordered[i + 1:i + 1 + window] if r["c"] > 0]
        if len(neighbours) >= 4:
            mid = median(neighbours)
            if mid > 0 and abs(row["c"] - mid) / mid > outlier_threshold:
                removed.append(row["d"].isoformat())
                continue
        kept.append(row)

    return {
        "t": [r["d"].isoformat() for r in kept],
        "o": [rnd(r["o"]) for r in kept],
        "h": [rnd(r["h"]) for r in kept],
        "l": [rnd(r["l"]) for r in kept],
        "c": [rnd(r["c"]) for r in kept],
        "v": [int(r["v"]) if r["v"] is not None else None for r in kept],
        "removedBadTicks": removed,
    }


def weekly(history: dict) -> dict:
    """Downsample daily arrays to weekly candles (for 3Y/5Y/MAX charts), each dated on the last trading day of its ISO week: open is the first
    day's open, high the highest high, low the lowest low, close the last close and volume the week's total. Open, high and low are sent only when
    the daily history has them (a close-only history stays close-only, so the chart draws a line, not dots)."""
    t, c, v = history.get("t", []), history.get("c", []), history.get("v", [])
    o, h, lo = history.get("o"), history.get("h"), history.get("l")
    ohlc = bool(o and h and lo and len(o) == len(h) == len(lo) == len(t))
    out_t, out_c, out_v, out_o, out_h, out_l = [], [], [], [], [], []
    current_key, volume = None, 0
    for i, day in enumerate(t):
        key = parse_date(day).isocalendar()[:2]
        if key != current_key and current_key is not None:
            out_v.append(volume)
            volume = 0
        if key != current_key:
            out_t.append(day)
            out_c.append(c[i])
            if ohlc:
                out_o.append(o[i] if o[i] is not None else c[i])
                out_h.append(h[i] if h[i] is not None else c[i])
                out_l.append(lo[i] if lo[i] is not None else c[i])
            current_key = key
        else:
            out_t[-1], out_c[-1] = day, c[i]
            if ohlc:
                if out_o[-1] is None:
                    out_o[-1] = o[i]
                if h[i] is not None and (out_h[-1] is None or h[i] > out_h[-1]):
                    out_h[-1] = h[i]
                if lo[i] is not None and (out_l[-1] is None or lo[i] < out_l[-1]):
                    out_l[-1] = lo[i]
        volume += v[i] or 0
    if current_key is not None:
        out_v.append(volume)
    out = {"t": out_t, "c": out_c, "v": out_v}
    if ohlc:
        out.update({"o": out_o, "h": out_h, "l": out_l})
    return out


def slice_since(history: dict, start_iso: str) -> dict:
    t = history.get("t", [])
    index = next((i for i, day in enumerate(t) if day >= start_iso), len(t))
    return {k: (v[index:] if isinstance(v, list) and len(v) == len(t) else v) for k, v in history.items()}


def latest_close(history: dict) -> Optional[float]:
    closes = history.get("c") or []
    return closes[-1] if closes else None
