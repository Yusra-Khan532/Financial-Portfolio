"""One latest price per company, shared by every page (task #338, 23 Nov 2026).

The team saw Bank of Maharashtra at 98.07 on one computer and 97.7 on another, while Google showed 97.87, all with the same previous close (99.45):
each was a real quote, from a different moment. The site kept a stock's price in two copies refreshed separately (the report summary, patched a few
hundred companies at a time by the quotes job, and the listing table behind watchlists and search, refreshed every 30 minutes), and an open company
page never asked again. Now:

- The quotes job already fetches every matched company's live quote from Dhan in a few batch calls at the start of each run (about every minute in
  market hours). That whole batch is saved here at once, in one Redis hash, before the slow per-company work: every company's latest price is at
  most one run old.
- The company header (through GET /api/search/live), the watchlist and search list (GET /api/search/quotes) and the portfolio overview read it, so
  they all show the same price for the same moment, with its trade time.
- A quote is used only when it is newer than the price it replaces and passes the same check as the job (`dhan.plausible`: previous close within
  25% of the price held), so a wrong company match never shows.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, Optional

from . import jsonx

IST = timezone(timedelta(hours=5, minutes=30))
log = logging.getLogger(__name__)

KEY = "live:quote"
KEEP_S = 5 * 86400            # task #942: the official closes stay over a weekend with a holiday; an older price never replaces a newer one, so nothing old comes back
FIELDS = ("price", "change", "changePct", "previousClose", "open", "high", "low", "volume", "upperCircuit", "lowerCircuit", "asOf", "official")
NEWEST_KEY = "live:quote:newest"   # 28 Dec 2026: the newest trade time any shared quote holds (freshness judges the live price by it in market hours)
AHEAD_S = 60                  # a trade time more than this ahead of now is a bad stamp: never noted, and a held one reads as none (the coordinator)


def _ahead(t: datetime, now: Optional[datetime] = None) -> bool:
    """True for a time more than AHEAD_S after now (a time with no zone is read as UTC, as freshness.judge_quotes does)."""
    t = t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    return (t - (now or datetime.now(timezone.utc))).total_seconds() > AHEAD_S


def _when(q: Optional[dict]) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(q["asOf"]) if q and q.get("asOf") else None
    except (TypeError, ValueError):
        return None


def newer(new: Optional[dict], old: Optional[dict]) -> bool:
    """True when `new` should replace `old`: it has a price, and it is not older by its trade time (a quote without a time never replaces one with)."""
    if not new or not new.get("price"):
        return False
    if not old or not old.get("price"):
        return True
    from . import officialclose
    if new.get("official"):                 # task #942: the exchange's close of a day takes the place of any price of that day, whatever its clock time ...
        return officialclose.takes(new, old)
    if old.get("official"):                 # ... and gives way to a later day's price only
        a_, b_ = officialclose.day_of(new.get("asOf")), officialclose.day_of(old.get("asOf"))
        return bool(a_ and b_ and a_ > b_)
    a, b = _when(new), _when(old)
    if b is None:
        return True
    return a is not None and a >= b


async def save(redis: Any, quotes: Dict[str, dict]) -> int:
    """Store the latest quote of each company; an older quote never replaces a newer one. Returns how many were written."""
    if not quotes:
        return 0
    syms = sorted(quotes)
    held = await redis.hmget(KEY, syms)
    out: Dict[str, bytes] = {}
    for sym, raw in zip(syms, held):
        q = {k: quotes[sym].get(k) for k in FIELDS if quotes[sym].get(k) is not None}
        try:
            old = jsonx.loads(raw) if raw else None
        except jsonx.JSONDecodeError:
            old = None
        if old and q.get("changePct") is None and newer(q, old):   # after the close: the day's change against the same previous close (keep_change)
            keep_change(q, old, q)
        if newer(q, old) and q != old:
            out[sym] = jsonx.dumps(q)
    if out:
        await redis.hset(KEY, mapping=out)
        await redis.expire(KEY, KEEP_S)
        await _note_newest(redis, [quotes[s] for s in out])
    return len(out)


async def _note_newest(redis: Any, written: Iterable[dict], now: Optional[datetime] = None) -> None:
    """Keep NEWEST_KEY at the newest trade time written (never moved back). A time more than AHEAD_S ahead of now is never noted, and a held one is
    replaced by the next good time: one bad stamp from the provider would otherwise make frozen prices read fresh for up to KEEP_S. Never raises:
    freshness then reads the older figure, as before."""
    try:
        times = [t for t in (_when(q) for q in written) if t is not None and not _ahead(t, now)]
        if not times:
            return
        new = max(times)
        raw = await redis.get(NEWEST_KEY)
        held = _when({"asOf": raw.decode() if isinstance(raw, bytes) else raw}) if raw else None
        if held is not None and _ahead(held, now):
            held = None
        if held is None or (new.tzinfo is not None) == (held.tzinfo is not None) and new > held:
            await redis.set(NEWEST_KEY, new.isoformat(), ex=KEEP_S)
    except Exception:   # nosec B110 - a status figure only
        log.warning("the newest shared quote time was not noted", exc_info=True)


async def newest(redis: Any, now: Optional[datetime] = None) -> Optional[datetime]:
    """The newest trade time a shared quote holds, or None (also for a held time more than AHEAD_S ahead of now: a bad stamp is never "fresh")."""
    try:
        raw = await redis.get(NEWEST_KEY)
    except Exception:
        return None
    t = _when({"asOf": raw.decode() if isinstance(raw, bytes) else raw}) if raw else None
    return None if t is None or _ahead(t, now) else t


async def read(redis: Any, symbols: Optional[Iterable[str]] = None) -> Dict[str, dict]:
    """{symbol: latest quote} for the given symbols (all when None). An unreadable store gives {} and the caller keeps its own price."""
    try:
        if symbols is None:
            got = await redis.hgetall(KEY)
            pairs = [((k.decode() if isinstance(k, bytes) else k), v) for k, v in got.items()]
        else:
            syms = list(dict.fromkeys(symbols))
            if not syms:
                return {}
            pairs = list(zip(syms, await redis.hmget(KEY, syms)))
    except Exception:
        log.exception("latest quotes could not be read")
        return {}
    out: Dict[str, dict] = {}
    for sym, raw in pairs:
        if raw:
            try:
                out[sym] = jsonx.loads(raw)
            except jsonx.JSONDecodeError:
                continue
    if out:       # task #935: over a bonus or split the change is left out here, once for every page that reads the latest prices
        from .capmove import day_change
        days = await action_days(redis)
        for sym, q in out.items():
            prev = q.get("previousClose")
            if day_change(q, days.get(sym) or []).get("changeNote") and prev:
                q["previousClose"] = prev      # kept here: it is how a reader knows that a price at a third of the old one is the same company (dhan.plausible)
    return out


ACTIONS_KEY = "live:actions"       # {symbol: [record dates]} of the bonuses and splits announced (screener/listing.py writes it at each run)


async def action_days(redis: Any) -> Dict[str, list]:
    try:
        return jsonx.loads(await redis.get(ACTIONS_KEY) or b"{}")
    except Exception:
        log.warning("the record dates of bonuses and splits could not be read", exc_info=True)
        return {}


def overlay(base: Optional[dict], live: Optional[dict]) -> Optional[dict]:
    """`base` (a quote the caller holds) with the latest quote laid over it, or None when the latest one is not newer or not plausible.
    Market cap moves with the price (shares do not change intraday); the 52-week range widens to the day's high and low; a price band from an
    older quote is dropped rather than shown beside a newer price."""
    from .dhan import plausible
    base = base or {}
    if not live or not newer(live, base) or not plausible(live, base):
        return None
    q = {**base, **{k: v for k, v in live.items() if v is not None}}
    if not live.get("official"):
        q.pop("official", None)
    if live.get("changePct") is None:   # task #616 rework: a latest price with no day's change (Dhan after the close) keeps a consistent change
        keep_change(q, base, live)
    from . import capmove
    capmove.lay(q, capmove.moved(base, live["price"], live.get("asOf")))      # task #935: held back across a bonus or split, never moved with the price
    if base.get("high52") and live.get("high") and live["high"] > base["high52"]:
        q["high52"] = live["high"]
    if base.get("low52") and live.get("low") and live["low"] < base["low52"]:
        q["low52"] = live["low"]
    for k in ("upperCircuit", "lowerCircuit"):
        if live.get(k) is None:
            q.pop(k, None)
    q.pop("changeNote", None)
    capmove.day_change(q)
    if live.get("changeNote") and (q.get("capHold") or {}).get("notice") is not False:       # left out by `read`, which knows record dates this report may not
        q.update(change=None, changePct=None, previousClose=None, changeNote=q.get("changeNote") or live["changeNote"])
    return q


def _ist_day(at: Any) -> Optional[str]:
    try:
        return datetime.fromisoformat(str(at)).astimezone(IST).date().isoformat()
    except (TypeError, ValueError):
        return None


def keep_change(q: dict, base: dict, live: dict) -> None:
    """The latest quote came without a day's change (Dhan after the close sends the day's close as its previous close). With the held quote from the
    same trading day, its previous close still holds, so the change is worked out from it against the latest price. Otherwise the held change
    belongs to another day, so no change, previous close or change in rupees is shown beside the newer price: a dash, never another day's move."""
    prev = None if live.get("official") else base.get("previousClose")       # task #942: the held one may be the other exchange's
    if prev and float(prev) > 0 and base.get("asOf") and _ist_day(base.get("asOf")) == _ist_day(live.get("asOf")):
        q["previousClose"] = prev
        q["change"] = round(float(live["price"]) - float(prev), 2)
        q["changePct"] = round((float(live["price"]) / float(prev) - 1) * 100, 2)
    else:
        for k in ("change", "changePct", "previousClose"):
            q.pop(k, None)
