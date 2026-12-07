"""The world data store (Global Desk Part 1, docs/WORLD.md): one store for world prices, rates and FX that every screen reads.

Table world_quotes_daily (migration 183): one row per symbol (FinLit's own key), day and source (a register id), with the day's close, the source's
previous published value and the source's display class (world_sources.display: public, lab or internal) when the row was written.

What fills it, the `world-markets` job (worker refresh-world-markets --max-minutes 2; MORNING and AFTER_CLOSE, SLA 30 h, jobs/registry.py):
  1. the official series (world/series.py: Federal Reserve Board H.15 and H.10, the US Treasury, the New York Fed, EIA; FRED only as their
     fallback), asking only for the series that neither this job nor the Lab's global-cues job fetched in the last FRESH_H hours, so the two
     jobs never download the same file twice in a morning. They are saved in macro_points under their "glob.*" keys, as always;
  2. those series and the FBIL rupee (macro_points usdinr_d, stored by the macro job) copied into world_quotes_daily, each day under the
     register id of the publisher that gave it (macro_meta "glob.sources"); the cache of GET /api/global-markets is then cleared.
A source that does not answer leaves the run "partial" with its reason; the rows already stored stay and keep serving.

What reads it, GET /api/global-markets (global_markets.py): `load` (public rows only) and `pick`, which chooses for one tracker row the first
source of its chain (register ids, in order) that the register shows on public pages, that is switched on and that has stored closes; a row with
none says why (no public source, the source's key not set on the server, paused, or nothing stored yet), and the page shows a dash with that reason.
Describes; never advises. Information only, not investment advice.
"""
from __future__ import annotations

import logging
import os
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

from . import series
from .register import display_of, seed

log = logging.getLogger("finlit.world.markets")

FRESH_H = 3.0                 # a series either job fetched this recently is not asked again
DEADLINE_MIN = 2.0            # the fetch's own deadline (the job's limit is 5 minutes)
KEEP_D = 430                  # how far back the store is filled from macro_points (about 14 months, as the official series keep)
RUPEE = ("usdinr", "usdinr_d", "fbil-ref-rate")      # store symbol, macro_points series, register id: the macro job's daily FBIL rate
SYMBOLS = (*series.FRED, RUPEE[0])

# What a register delay means on a tracker row: "Delayed 15 min" or "End of day" (plus the few sources with a rhythm of their own).
DELAY = {"realtime": "Live", "intraday": "Delayed 15 min", "delayed-15m": "Delayed 15 min", "eod": "End of day", "daily": "End of day",
         "weekly": "End of day, published weekly", "monthly": "Monthly average"}
DELAY_OF = {"fbil-ref-rate": "Daily reference rate, 13:30 IST"}
# The short name a row shows for its source (the register's full name and credit line travel with it).
SHORT = {"fed-h15": "Federal Reserve (H.15)", "fed-h10": "Federal Reserve (H.10)", "treasury-yield-curve": "US Treasury", "nyfed-effr": "New York Fed",
         "eia-spot-hist": "U.S. EIA", "fbil-ref-rate": "FBIL", "fred-csv": "FRED", "dhan-quotes": "NSE via Dhan"}
NO_DATA = "No close stored yet; the world-markets job loads the figures each morning (after the US close) and again each evening (IST)."


def no_key(name: str) -> str:
    return f"Not connected yet: {name} needs a key on the server, which is not set."


def paused(name: str) -> str:
    return f"FinLit has paused {name} for now."


# ------------------------------------------------------------------------------------------------------------------ filling the store
def _recent(m: Optional[Dict[str, Any]], now: datetime) -> bool:
    try:
        return now - datetime.fromisoformat(m["fetchedAt"]) < timedelta(hours=FRESH_H)
    except (KeyError, TypeError, ValueError):
        return False


def source_of(meta_row: Optional[Dict[str, Any]]) -> str:
    """The register id of a stored official series' latest download (macro_meta glob.sources); FRED's for a series stored before the publishers."""
    m = meta_row or {}
    return m.get("sourceId") or series.REGISTER.get(m.get("via") or "fred", "fred-csv")


def rows_for(symbol: str, pts: Mapping[date, float], source: str, display: Mapping[str, str], since: date) -> List[Tuple]:
    """The store rows of one series: (symbol, date, close, prev, source, class), prev being the series' previous published value."""
    out: List[Tuple] = []
    prev: Optional[float] = None
    for d in sorted(pts):
        v = float(pts[d])
        if d >= since:
            out.append((symbol, d, v, prev, source, display.get(source, "internal")))
        prev = v
    return out


_UPSERT = """
INSERT INTO world_quotes_daily (symbol, date, close, prev, source, class, fetched_at) VALUES ($1, $2, $3, $4, $5, $6, now())
ON CONFLICT (symbol, date, source) DO UPDATE SET close = EXCLUDED.close, prev = EXCLUDED.prev, class = EXCLUDED.class, fetched_at = now()
WHERE (world_quotes_daily.close, world_quotes_daily.prev, world_quotes_daily.class) IS DISTINCT FROM (EXCLUDED.close, EXCLUDED.prev, EXCLUDED.class)
"""


async def refresh(store, client=None, now: Optional[datetime] = None, max_minutes: float = DEADLINE_MIN, request_s: float = series.REQUEST_S) -> Dict[str, Any]:
    """The world-markets job. ok: every symbol is in the store; partial: a publisher did not answer (its reason is listed) or a symbol has no
    close yet, the rest are stored; failed: nothing at all could be stored."""
    from ..macro import get_meta, load_points
    t0 = time.monotonic()
    now = now or datetime.now(timezone.utc)
    today = now.date()
    async with store.pool.acquire() as conn:
        meta = (await get_meta(conn, series.SOURCES_META)) or {}
    due = [k for k in series.FRED if not _recent(meta.get(k), now)]
    out: Dict[str, Any] = {"asked": due, "skipped": [k for k in series.FRED if k not in due], "failed": {}, "stored": {}, "latest": {}}
    if due:
        got = await series.refresh(store, client=client, today=today, max_minutes=max_minutes, request_s=request_s, keys=due)
        out["from"], out["failed"] = got.get("from", {}), dict(got.get("failed") or {})
    display = {s["id"]: display_of(s) for s in seed()}
    since = today - timedelta(days=KEEP_D)
    rows: List[Tuple] = []
    async with store.pool.acquire() as conn:
        meta = (await get_meta(conn, series.SOURCES_META)) or {}
        glob = await load_points(conn, "glob.")
        rupee = (await load_points(conn, RUPEE[1])).get(RUPEE[1], {})
        for key in series.FRED:
            rows += rows_for(key, glob.get(series.SERIES[key], {}), source_of(meta.get(key)), display, since)
        rows += rows_for(RUPEE[0], rupee, RUPEE[2], display, since)
        if rows:
            await conn.executemany(_UPSERT, rows)
    for r in rows:
        out["stored"][r[0]] = out["stored"].get(r[0], 0) + 1
        out["latest"][r[0]] = max(out["latest"].get(r[0], ""), r[1].isoformat())
    missing = [s for s in SYMBOLS if s not in out["stored"]]
    if missing:
        out["missing"] = missing
    try:   # the public answer is rebuilt from the store at once
        from ..global_markets import CACHE_KEY, forget
        forget()
        await store.redis.delete(CACHE_KEY)
    except Exception:   # the cache is a convenience: it expires by itself within minutes
        log.warning("world markets: the global-markets cache could not be cleared", exc_info=True)
    out["seconds"] = round(time.monotonic() - t0, 1)
    out["status"] = "failed" if not rows else "partial" if (out["failed"] or missing) else "ok"
    if out["status"] == "failed":
        out["error"] = "nothing could be stored: " + ("; ".join(out["failed"].values()) or "no series held yet")
    return out


# ------------------------------------------------------------------------------------------------------------------ reading the store
Points = List[Tuple[date, float]]


async def load(conn, symbols: Iterable[str], since: date) -> Dict[str, Dict[str, Points]]:
    """The public rows of the store: {symbol: {source: [(date, close), ...] oldest first}}."""
    rows = await conn.fetch("SELECT symbol, date, close, source FROM world_quotes_daily WHERE symbol = ANY($1::text[]) AND date >= $2 AND class = 'public' "
                            "ORDER BY date", list(symbols), since)
    out: Dict[str, Dict[str, Points]] = {}
    for r in rows:
        out.setdefault(r["symbol"], {}).setdefault(r["source"], []).append((r["date"], float(r["close"])))
    return out


def seed_register() -> Dict[str, Dict[str, Any]]:
    """The register as the seed says (used when the table cannot be read): every source switched on, display resolved."""
    return {s["id"]: {**s, "enabled": True, "display": display_of(s)} for s in seed()}


async def register(conn) -> Dict[str, Dict[str, Any]]:
    """The register's rows as the table holds them (the Console's switch and the display class), the seed's where the table lacks one."""
    reg = seed_register()
    try:
        for r in await conn.fetch("SELECT id, name, status, enabled, display, delay, key_env, attribution, homepage FROM world_sources"):
            reg[r["id"]] = {**reg.get(r["id"], {}), **dict(r)}
    except Exception:   # the register's table is a convenience here: the seed says the same
        log.warning("world markets: world_sources unreadable; the seed stands in", exc_info=True)
    return reg


def pick(chain: Iterable[str], stored: Mapping[str, Points], reg: Mapping[str, Mapping[str, Any]], why_none: Optional[str] = None,
         env: Optional[Mapping[str, str]] = None, fred_of: Optional[str] = None) -> Dict[str, Any]:
    """One tracker row's figures: the closes of the first usable source of its chain (in register order), each day from the first source of the
    chain that has it, and the source of the newest close; or no figures and the reason. A source is usable when the register shows it on public
    pages, it is not retired, FinLit has not switched it off, and it has stored closes. `why_none`: the row's own reason when no source of its
    chain is public. `fred_of`: the original publisher of a FRED copy, named with it."""
    env = os.environ if env is None else env
    usable: List[str] = []
    reasons: List[str] = []
    public = False
    for sid in chain:
        r = reg.get(sid)
        if not r or r.get("status") == "retired" or r.get("display") != "public":
            continue
        public = True
        name = r.get("name") or sid
        if not r.get("enabled", True):
            reasons.append(paused(name))
        elif stored.get(sid):
            usable.append(sid)
        elif r.get("key_env") and not (env.get(r["key_env"]) or "").strip():
            reasons.append(no_key(name))
    if not usable:
        return {"points": [], "source": None, "sourceId": None, "why": (why_none or NO_DATA) if not public else (reasons[0] if reasons else NO_DATA)}
    merged: Dict[date, Tuple[float, str]] = {}
    for sid in usable:                       # chain order: the first source of a day wins it
        for d, v in stored[sid]:
            merged.setdefault(d, (v, sid))
    days = sorted(merged)
    sid = merged[days[-1]][1]
    r = reg[sid]
    short = SHORT.get(sid, r.get("name") or sid)
    if sid == "fred-csv" and fred_of:
        short = f"FRED (copy of {fred_of})"
    return {"points": [(d, merged[d][0]) for d in days], "source": short, "sourceId": sid, "sourceName": r.get("name"),
            "sourceUrl": r.get("homepage"), "attribution": r.get("attribution"), "delay": DELAY_OF.get(sid) or DELAY.get(r.get("delay") or "", "End of day"),
            "class": "public", "why": None}
