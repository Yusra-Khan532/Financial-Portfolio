"""The world data store (Global Desk Part 1, docs/WORLD.md): one store for world prices, rates and FX that every screen reads.

Table world_quotes_daily (migration 183): one row per symbol (FinLit's own key), day and source (a register id), with the day's close, the source's
previous published value and the symbol's class (index, fund, commodity, fx, rate).

What fills it, the `world-markets` job (worker refresh-world-markets --max-minutes 2; every hour, SLA 3 h, jobs/registry.py):
  1. the official series (world/series.py: Federal Reserve Board H.15 and H.10, the US Treasury, the New York Fed, EIA; FRED as their fallback),
     asking only for the series that neither this job nor the Lab's global-cues job fetched in the last FRESH_H hours, so the two jobs never
     download the same file twice in a morning. They are saved in macro_points under their "glob.*" keys, as always;
  2. at the same time, the market-data feeds (world/quotes.py: FRED's index series, Twelve Data, EODHD and the FTSE 100 tracker fund), each
     series asked at most once in MARKET_FRESH_H hours, the reason kept for a series that did not come (macro_meta "world.quotes");
  3. everything copied into world_quotes_daily, each day under the register id of the source that gave it, with the FBIL rupee (macro_points
     usdinr_d, stored by the macro job); the cache of GET /api/global-markets is then cleared.
A source that does not answer leaves the run "partial" with its reason; the rows already stored stay and keep showing.

What reads it, GET /api/global-markets (global_markets.py): `load` and `pick`, which takes for one tracker row the first source of its chain
(register id and symbol, in order) that is switched on and has stored closes, each day from the first source that has it; a row with none says why
(FinLit has paused the source, the server has no key for it, its last fetch failed, its newest close is older than its limit, or nothing is stored
yet), and the page shows a dash with that reason. Describes; never advises. Information only, not investment advice.
"""
from __future__ import annotations

import asyncio
import logging
import os
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

import httpx

from . import quotes, series
from .register import seed

log = logging.getLogger("finlit.world.markets")

FRESH_H = 3.0                 # an official series either job fetched this recently is not asked again
MARKET_FRESH_H = 0.75         # a market series is asked at most once an hour (the job runs hourly)
DEADLINE_MIN = 2.0            # the fetch's own deadline (the job's limit is 5 minutes)
KEEP_D = 430                  # how far back the store is filled from macro_points (about 14 months, as the official series keep)
QUOTES_META = "world.quotes"  # macro_meta: when each market series was last asked, and why it did not come
RUPEE = ("usdinr", "usdinr_d", "fbil-ref-rate")      # store symbol, macro_points series, register id: the macro job's daily FBIL rate
CLASS_OF = {"us10y": "rate", "us2y": "rate", "fedfunds": "rate", "dxy": "fx", "eurusd": "fx", "usdjpy": "fx", "usdcny": "fx",
            "wti": "commodity", "brent": "commodity", RUPEE[0]: "fx"}
SYMBOLS = (*series.FRED, RUPEE[0], *(s["key"] for s in quotes.MARKET if s.get("fred")))   # every run should hold these
KEYED = tuple(s["key"] for s in quotes.MARKET if not s.get("fred"))                         # these too when a market-data key is set
ALIASES = {"ftse": ("ftse", *quotes.TRACKERS)}                                              # the FTSE 100 row is held by the index or a fund

# What a register delay means on a tracker row: "Delayed 15 min" or "End of day" (plus the few sources with a rhythm of their own).
DELAY = {"realtime": "Live", "intraday": "Delayed 15 min", "delayed-15m": "Delayed 15 min", "eod": "End of day", "daily": "End of day",
         "weekly": "End of day, published weekly", "monthly": "Monthly average"}
DELAY_OF = {"fbil-ref-rate": "Daily reference rate, 13:30 IST"}
# How old the newest close may be before the row shows a dash with the reason instead (days; holidays and a weekly release's lag fit inside).
STALE_D = {"weekly": 21, "monthly": 50}
STALE_DEFAULT_D = 10
STALE_OF = {"eia-spot-hist": 16}    # EIA posts its daily spot prices once a week: the newest can be about 12 days old
# The short name a row shows for its source (the register's full name and credit line travel with it).
SHORT = {"fed-h15": "Federal Reserve (H.15)", "fed-h10": "Federal Reserve (H.10)", "treasury-yield-curve": "US Treasury", "nyfed-effr": "New York Fed",
         "eia-spot-hist": "U.S. EIA", "fbil-ref-rate": "FBIL", "fred-csv": "FRED", "twelvedata-free": "Twelve Data", "eodhd-free": "EODHD",
         "yahoo-chart": "Yahoo Finance", "dhan-quotes": "NSE via Dhan"}
NO_DATA = "No close stored yet; the world-markets job loads the figures every hour."


def no_key(names: List[str]) -> str:
    return "Not connected yet: this series needs a market-data key on the server (" + " or ".join(sorted(names)) + ")."


def paused(name: str) -> str:
    return f"FinLit has paused {name} for now."


def stale(short: str, newest: date, days: int) -> str:
    return (f"The newest close from {short} is from {newest.day} {newest:%b %Y}, more than {days} days old; the row shows figures again when "
            f"a newer one arrives.")


# ------------------------------------------------------------------------------------------------------------------ filling the store
def _recent(m: Optional[Dict[str, Any]], now: datetime, hours: float) -> bool:
    try:
        return now - datetime.fromisoformat(m["fetchedAt"]) < timedelta(hours=hours)
    except (KeyError, TypeError, ValueError):
        return False


def source_of(meta_row: Optional[Dict[str, Any]]) -> str:
    """The register id of a stored official series' latest download (macro_meta glob.sources); FRED's for a series stored before the publishers."""
    m = meta_row or {}
    return m.get("sourceId") or series.REGISTER.get(m.get("via") or "fred", "fred-csv")


def class_of(symbol: str) -> str:
    if symbol in quotes.TRACKERS:
        return "fund"
    return CLASS_OF.get(symbol) or next((s["class"] for s in quotes.MARKET if s["key"] == symbol), "index")


def rows_for(symbol: str, pts: Mapping[date, float], source: str, since: date) -> List[Tuple]:
    """The store rows of one series: (symbol, date, close, prev, source, class), prev being the series' previous published value."""
    out: List[Tuple] = []
    prev: Optional[float] = None
    cls = class_of(symbol)
    for d in sorted(pts):
        v = float(pts[d])
        if d >= since:
            out.append((symbol, d, v, prev, source, cls))
        prev = v
    return out


_UPSERT = """
INSERT INTO world_quotes_daily (symbol, date, close, prev, source, class, fetched_at) VALUES ($1, $2, $3, $4, $5, $6, now())
ON CONFLICT (symbol, date, source) DO UPDATE SET close = EXCLUDED.close, prev = EXCLUDED.prev, class = EXCLUDED.class, fetched_at = now()
WHERE (world_quotes_daily.close, world_quotes_daily.prev, world_quotes_daily.class) IS DISTINCT FROM (EXCLUDED.close, EXCLUDED.prev, EXCLUDED.class)
"""


def market_keys(env: Optional[Mapping[str, str]] = None) -> Dict[str, str]:
    """The market-data keys the server holds, by register id (empty when not set)."""
    env = os.environ if env is None else env
    return {sid: (env.get(var) or "").strip() for sid, var in quotes.KEYS.items()}


async def refresh(store, client=None, now: Optional[datetime] = None, max_minutes: float = DEADLINE_MIN, request_s: float = series.REQUEST_S,
                  env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]:
    """The world-markets job. ok: every symbol is in the store and every feed asked answered; partial: a source did not answer (its reason is
    listed) or a symbol has no close yet, the rest are stored; failed: nothing at all could be stored."""
    from ..macro import get_meta, load_points, set_meta
    t0 = time.monotonic()
    now = now or datetime.now(timezone.utc)
    today = now.date()
    keys = market_keys(env)
    async with store.pool.acquire() as conn:
        meta = (await get_meta(conn, series.SOURCES_META)) or {}
        qmeta = (await get_meta(conn, QUOTES_META)) or {}
    due = [k for k in series.FRED if not _recent(meta.get(k), now, FRESH_H)]
    mdue = [s["key"] for s in quotes.MARKET if not _recent(qmeta.get(s["key"]), now, MARKET_FRESH_H)]
    out: Dict[str, Any] = {"asked": due, "skipped": [k for k in series.FRED if k not in due], "askedMarket": mdue, "failed": {}, "stored": {}, "latest": {}}
    own = client is None and bool(due or mdue)
    client = client or httpx.AsyncClient(timeout=httpx.Timeout(request_s), follow_redirects=True, headers={"User-Agent": series.UA})
    try:
        jobs = [series.refresh(store, client=client, today=today, max_minutes=max_minutes, request_s=request_s, keys=due) if due else asyncio.sleep(0, {}),
                quotes.collect(client, keys, today - timedelta(days=45), only=mdue, redis=getattr(store, "redis", None), max_minutes=max_minutes,
                               request_s=request_s) if mdue else asyncio.sleep(0, {"got": {}, "why": {}})]
        got, market = await asyncio.gather(*jobs)
    finally:
        if own:
            await client.aclose()
    out["from"], out["failed"] = got.get("from", {}), dict(got.get("failed") or {})
    nokey = quotes.no_key(["eodhd-free", "twelvedata-free"])
    out["marketWhy"] = {k: w for k, w in market["why"].items()}
    out["failed"].update({k: w for k, w in market["why"].items() if w != nokey})
    since = today - timedelta(days=KEEP_D)
    rows: List[Tuple] = []
    async with store.pool.acquire() as conn:
        meta = (await get_meta(conn, series.SOURCES_META)) or {}
        glob = await load_points(conn, "glob.")
        rupee = (await load_points(conn, RUPEE[1])).get(RUPEE[1], {})
        for key in series.FRED:
            rows += rows_for(key, glob.get(series.SERIES[key], {}), source_of(meta.get(key)), since)
        rows += rows_for(RUPEE[0], rupee, RUPEE[2], since)
        for (symbol, sid), pts in market["got"].items():
            rows += rows_for(symbol, pts, sid, since)
        if rows:
            await conn.executemany(_UPSERT, rows)
        if mdue:
            fetched = now.isoformat(timespec="seconds")
            qmeta.update({k: {"fetchedAt": fetched, "why": market["why"].get(k)} for k in mdue})
            await set_meta(conn, QUOTES_META, qmeta)
        held = {r["symbol"] for r in await conn.fetch("SELECT DISTINCT symbol FROM world_quotes_daily")}
    for r in rows:
        out["stored"][r[0]] = out["stored"].get(r[0], 0) + 1
        out["latest"][r[0]] = max(out["latest"].get(r[0], ""), r[1].isoformat())
    want = list(SYMBOLS) + (list(KEYED) if any(keys.values()) else [])
    missing = [s for s in want if not set(ALIASES.get(s, (s,))) & held]
    if missing:
        out["missing"] = missing
    try:   # the public answer is rebuilt from the store at once
        from ..global_markets import CACHE_KEY, forget
        forget()
        await store.redis.delete(CACHE_KEY)
    except Exception:   # the cache is a convenience: it expires by itself within minutes
        log.warning("world markets: the global-markets cache could not be cleared", exc_info=True)
    out["seconds"] = round(time.monotonic() - t0, 1)
    out["status"] = "failed" if not rows and not held else "partial" if (out["failed"] or missing) else "ok"
    if out["status"] == "failed":
        out["error"] = "nothing could be stored: " + ("; ".join(out["failed"].values()) or "no series held yet")
    return out


# ------------------------------------------------------------------------------------------------------------------ reading the store
Points = List[Tuple[date, float]]


async def load(conn, symbols: Iterable[str], since: date) -> Dict[str, Dict[str, Points]]:
    """The store's rows: {symbol: {source: [(date, close), ...] oldest first}}."""
    rows = await conn.fetch("SELECT symbol, date, close, source FROM world_quotes_daily WHERE symbol = ANY($1::text[]) AND date >= $2 ORDER BY date",
                            list(symbols), since)
    out: Dict[str, Dict[str, Points]] = {}
    for r in rows:
        out.setdefault(r["symbol"], {}).setdefault(r["source"], []).append((r["date"], float(r["close"])))
    return out


async def reasons(conn) -> Dict[str, str]:
    """Why each market series did not come on its last fetch (macro_meta world.quotes); empty for the ones that came."""
    from ..macro import get_meta
    try:
        return {k: v["why"] for k, v in ((await get_meta(conn, QUOTES_META)) or {}).items() if isinstance(v, dict) and v.get("why")}
    except Exception:   # a convenience: the row then says nothing is stored yet
        return {}


def seed_register() -> Dict[str, Dict[str, Any]]:
    """The register as the seed says (used when the table cannot be read): every source switched on."""
    return {s["id"]: {**s, "enabled": True} for s in seed()}


async def register(conn) -> Dict[str, Dict[str, Any]]:
    """The register's rows as the table holds them (the Console's switch), the seed's where the table lacks one."""
    reg = seed_register()
    try:
        for r in await conn.fetch("SELECT id, name, status, enabled, delay, key_env, attribution, homepage FROM world_sources"):
            reg[r["id"]] = {**reg.get(r["id"], {}), **dict(r)}
    except Exception:   # the register's table is a convenience here: the seed says the same
        log.warning("world markets: world_sources unreadable; the seed stands in", exc_info=True)
    return reg


Step = Tuple[str, str]     # (register id, store symbol)


def pick(chain: Iterable[Step], stored: Mapping[str, Mapping[str, Points]], reg: Mapping[str, Mapping[str, Any]],
         env: Optional[Mapping[str, str]] = None, fred_of: Optional[str] = None, reason: Optional[str] = None,
         now: Optional[datetime] = None) -> Dict[str, Any]:
    """One tracker row's figures: the closes of the first source of its chain (in order) that FinLit has not switched off and that has stored
    closes, each day from the first source of the chain with that symbol that has it, and the source of the newest close; or no figures and the
    reason. `fred_of`: the original publisher of a FRED copy, named with it; `reason`: why the row's last fetch gave nothing (world.quotes);
    `now`: when given, a newest close older than its limit (STALE_D) shows as a dash with the reason."""
    env = os.environ if env is None else env
    chain = list(chain)
    usable: List[Step] = []
    paused_: List[str] = []
    missing_keys: List[str] = []
    for sid, sym in chain:
        r = reg.get(sid)
        if not r or r.get("status") == "retired":
            continue
        if not r.get("enabled", True):
            paused_.append(r.get("name") or sid)
        elif stored.get(sym, {}).get(sid):
            usable.append((sid, sym))
        elif r.get("key_env") and not (env.get(r["key_env"]) or "").strip():
            name = quotes.NAMES.get(sid, r.get("name") or sid)
            if name not in missing_keys:
                missing_keys.append(name)
    if not usable:
        why = paused(paused_[0]) if paused_ else reason or (no_key(missing_keys) if missing_keys else NO_DATA)
        return {"points": [], "source": None, "sourceId": None, "why": why}
    sym = usable[0][1]
    merged: Dict[date, Tuple[float, str]] = {}
    for sid, s in usable:                    # chain order: the first source of a day wins it (one symbol: an index and its fund never mix)
        if s != sym:
            continue
        for d, v in stored[s][sid]:
            merged.setdefault(d, (v, sid))
    days = sorted(merged)
    sid = merged[days[-1]][1]
    r = reg[sid]
    short = SHORT.get(sid, r.get("name") or sid)
    if sid == "fred-csv" and fred_of:
        short = f"FRED (copy of {fred_of})"
    limit = STALE_OF.get(sid) or STALE_D.get(r.get("delay") or "", STALE_DEFAULT_D)
    if now is not None and (now.date() - days[-1]).days > limit:
        return {"points": [], "source": None, "sourceId": None, "why": stale(short, days[-1], limit)}
    trk = quotes.TRACKERS.get(sym)
    return {"points": [(d, merged[d][0]) for d in days], "source": short, "sourceId": sid, "sourceName": r.get("name"),
            "sourceUrl": r.get("homepage"), "attribution": r.get("attribution"), "delay": DELAY_OF.get(sid) or DELAY.get(r.get("delay") or "", "End of day"),
            "class": class_of(sym), "tracker": {"name": trk["name"], "code": trk["code"].split(".")[0], "unit": trk["unit"]} if trk else None, "why": None}
