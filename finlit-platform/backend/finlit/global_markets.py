"""Global markets (task #294, 21 Nov 2026: "we need to make this on dashboard"; the team's pictures: a Global Markets Tracker with a world view and the
overnight context Indian markets open against). Since Global Desk Part 1 (7 Dec 2026, docs/WORLD.md) it reads FinLit's world data store.

What it shows: US, Europe and Asia indices, gold, Brent and WTI crude, the rupee, the broad dollar index, the euro and the US 10-year and 2-year
yields, each with its latest value, the 1-day, 1-week and 1-month moves and a 1-month line, plus where each market is in its trading day (open or
closed now) for the world view on the dashboard. Every row says its source, its delay ("End of day", "Delayed 15 min") and the date of its latest
figure (`source`, `delay`, `as_of`).

Where the figures come from: the world data store (world/markets.py, table world_quotes_daily), filled every hour by the `world-markets` job:
  * S&P 500, Nasdaq Composite, Dow Jones and Nikkei 225: FRED's daily closes;
  * FTSE 100: the index level World markets stores (world/screen.py), else Twelve Data;
  * DAX, CAC 40, Hang Seng, Shanghai Composite and gold: Twelve Data when its key is set, else EODHD, daily closes (world/quotes.py);
  * Brent and WTI: EIA, then FRED's copy; the dollar index and the euro: the Federal Reserve's H.10, then FRED's copy; the US 10-year and 2-year
    yields: the Federal Reserve's H.15, the US Treasury, then FRED's copy (world/series.py);
  * the rupee: FBIL's daily reference rate (the macro job), with FRED's copy of the Federal Reserve's rate for the days before it.
Nothing is fetched when a page asks. A row shows a dash with the reason only when its data is missing: FinLit paused the source, the server has no
key for it, its last fetch failed, or its newest close is older than its limit. Describes; never advises. Information only, not investment advice.
"""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from . import jsonx
from fastapi import APIRouter, Request, Response

from .world import markets as store_
from .world.series import FRED as OFFICIAL, H10

log = logging.getLogger("finlit.global_markets")
router = APIRouter()

CACHE_KEY = "global-markets:v4"   # v4: read from the world data store (Part 1), every row with its source, delay and as-of date
CACHE_SECONDS = 300               # the job runs hourly and clears the shared Redis copy, so every API process answers from new figures within 5 minutes
DISCLAIMER = ("Information only, not investment advice. Each figure is its source's latest daily close, so it can be a day or more old; "
              "the date beside it says how old.")

# The tracker's rows: key, label, group, unit, chain ((register id, store symbol), first choice first), and for an index its place and session.
# `live`: where an index's prices show live (the Live strip on Markets today, Part 25), linked when its row has no figure.
FRED_IX = "fred-csv"
MARKET = ("twelvedata-free", "eodhd-free")
RATES = ("fed-h15", "treasury-yield-curve", "fred-csv")
FX = ("fed-h10", "fred-csv")
CRUDE = ("eia-spot-hist", "fred-csv")
# Task 748, D-03 (seen 15 Dec 2026): EIA's daily spot history is published once a week, so Brent and WTI stood at 8 Dec on the dashboard
# while Global markets (/world/markets) showed the day's figure from the front-month futures. The card now reads the same futures first, as
# that page does (world/screen.py), with the EIA spot price and FRED's copy behind it; futures and spot are separate symbols, so the two never
# mix in one row (world/markets.pick). `instrument` names what the figure is.
FUTURES = {"brent_f": "ICE Brent futures, front month", "wti_f": "NYMEX WTI futures, front month"}


def _chain(sources: Tuple[str, ...], symbol: str) -> Tuple[Tuple[str, str], ...]:
    return tuple((sid, symbol) for sid in sources)


def _ix(key: str, label: str, group: str, chain, city: str, lat: float, lon: float, tz: str, session: Tuple[str, str]) -> Dict[str, Any]:
    return {"key": key, "label": label, "group": group, "unit": "pts", "chain": chain, "live": "/markets",
            "city": city, "lat": lat, "lon": lon, "tz": tz, "session": session}


# Task #660 (M2, 28 Dec 2026): FRED posts these a working day late, so Markets showed the S&P 500 of 23 Dec while World markets had the 24th. The daily
# closes World markets stores come first, as for the FTSE 100, and FRED's copy stands behind them.
def LATEST_IX(symbol: str) -> Tuple[Tuple[str, str], ...]:
    return (("yahoo-chart", symbol), (FRED_IX, symbol))


NY = ("New York", 40.71, -74.01, "America/New_York", ("09:30", "16:00"))
SERIES: List[Dict[str, Any]] = [
    _ix("sp500", "S&P 500", "US", LATEST_IX("sp500"), *NY),
    _ix("nasdaq", "Nasdaq Composite", "US", LATEST_IX("nasdaq"), *NY),
    _ix("dow", "Dow Jones", "US", LATEST_IX("dow"), *NY),
    # Task #660 (O2, 28 Dec 2026): the index level itself, from the daily closes World markets stores (world/screen.py, Yahoo's ^FTSE), else Twelve
    # Data. Before, a fund that tracks it stood in (22 Nov 2026, when no index level was stored) and its price, 1,063 pence, read as the index
    # (10,938). The fund is no longer in the chain: with no index level the row is a dash with its reason.
    _ix("ftse", "FTSE 100", "Europe", (("yahoo-chart", "ftse"), ("twelvedata-free", "ftse")),
        "London", 51.51, -0.13, "Europe/London", ("08:00", "16:30")),
    _ix("dax", "DAX", "Europe", _chain(MARKET, "dax"), "Frankfurt", 50.11, 8.68, "Europe/Berlin", ("09:00", "17:30")),
    _ix("cac", "CAC 40", "Europe", _chain(MARKET, "cac"), "Paris", 48.86, 2.35, "Europe/Paris", ("09:00", "17:30")),
    _ix("nikkei", "Nikkei 225", "Asia", LATEST_IX("nikkei"), "Tokyo", 35.68, 139.69, "Asia/Tokyo", ("09:00", "15:30")),
    _ix("hangseng", "Hang Seng", "Asia", _chain(MARKET, "hangseng"), "Hong Kong", 22.32, 114.17, "Asia/Hong_Kong", ("09:30", "16:00")),
    _ix("shanghai", "Shanghai Composite", "Asia", _chain(MARKET, "shanghai"), "Shanghai", 31.23, 121.47, "Asia/Shanghai", ("09:30", "15:00")),
    {"key": "gold", "label": "Gold", "group": "Commodities", "unit": "US$/oz", "chain": _chain(MARKET, "gold")},
    {"key": "brent", "label": "Brent crude", "group": "Commodities", "unit": "US$/bbl", "chain": (("yahoo-chart", "brent_f"),) + _chain(CRUDE, "brent")},
    {"key": "wti", "label": "WTI crude", "group": "Commodities", "unit": "US$/bbl", "chain": (("yahoo-chart", "wti_f"),) + _chain(CRUDE, "wti")},
    {"key": "usdinr", "label": "Rupee per US dollar", "group": "Currency and yields", "unit": "₹", "chain": (("fbil-ref-rate", "usdinr"), ("fred-csv", "usdinr"))},
    {"key": "dxy", "label": "US dollar index (broad)", "group": "Currency and yields", "unit": "index", "chain": _chain(FX, "dxy")},
    {"key": "eurusd", "label": "Euro (US$ per €)", "group": "Currency and yields", "unit": "US$", "chain": _chain(FX, "eurusd")},
    {"key": "us10y", "label": "US 10-year yield", "group": "Currency and yields", "unit": "%", "chain": _chain(RATES, "us10y")},
    {"key": "us2y", "label": "US 2-year yield", "group": "Currency and yields", "unit": "%", "chain": _chain(RATES, "us2y")},
]
# The original publisher of a FRED copy, named with it ("FRED (copy of Federal Reserve (H.15))"); FRED's index series are FRED's own.
FRED_OF = {**{k: v[5] for k, v in OFFICIAL.items()}, "usdinr": H10}
HOME = {"city": "Mumbai", "lat": 19.08, "lon": 72.88, "tz": "Asia/Kolkata", "session": ("09:15", "15:30")}



# ------------------------------------------------------------------------------------------------------------------ pure parts
def _on_or_before(points: List[Tuple[date, float]], day: date) -> Optional[Tuple[date, float]]:
    best = None
    for d, v in points:
        if d <= day:
            best = (d, v)
        else:
            break
    return best


def moves(points: List[Tuple[date, float]], unit: str) -> Dict[str, Any]:
    """Latest close, its date, the 1-day / 1-week / 1-month moves and the last month's closes. A yield moves in percentage points, the rest in %."""
    if not points:
        return {"last": None, "asOf": None, "d1": None, "w1": None, "m1": None, "line": []}
    last_d, last = points[-1]

    def change(ref: Optional[Tuple[date, float]]) -> Optional[float]:
        if not ref or ref[0] >= last_d or not ref[1]:
            return None
        return round(last - ref[1], 2) if unit == "%" else round((last / ref[1] - 1) * 100, 2)
    prev = points[-2] if len(points) > 1 else None
    month = [(d.isoformat(), round(v, 4)) for d, v in points if d >= last_d - timedelta(days=31)]
    return {"last": round(last, 4), "asOf": last_d.isoformat(), "d1": change(prev), "w1": change(_on_or_before(points, last_d - timedelta(days=7))),
            "m1": change(_on_or_before(points, last_d - timedelta(days=30))), "line": month}


def session_now(s: Dict[str, Any], now: datetime) -> Optional[Dict[str, Any]]:
    """Whether the market is in its regular session now (weekdays, local hours; exchange holidays are not known here) and its local time."""
    if not s.get("tz"):
        return None
    local = now.astimezone(ZoneInfo(s["tz"]))
    o, c = s["session"]
    oh, om = map(int, o.split(":"))
    ch, cm = map(int, c.split(":"))
    mins = local.hour * 60 + local.minute
    is_open = local.weekday() < 5 and oh * 60 + om <= mins < ch * 60 + cm
    return {"open": is_open, "local": local.strftime("%H:%M"), "hours": f"{o}-{c} local"}


def row(s: Dict[str, Any], got: Dict[str, Any], now: datetime) -> Dict[str, Any]:
    """One tracker row from what world/markets.pick chose for it: its figures with source, delay and as-of date, or a dash and the reason."""
    trk = got.get("tracker")
    unit = trk["unit"] if trk else s["unit"]
    m = moves(got.get("points") or [], unit)
    shown = m["last"] is not None
    return {"key": s["key"], "label": s["label"], "group": s["group"], "unit": unit,
            "source": got.get("source") if shown else None, "sourceId": got.get("sourceId") if shown else None,
            "sourceName": got.get("sourceName") if shown else None, "sourceUrl": got.get("sourceUrl") if shown else None,
            "attribution": got.get("attribution") if shown else None, "delay": got.get("delay") if shown else None,
            "as_of": m["asOf"], "class": got.get("class") if shown else None, **m,
            "instrument": next((FUTURES[sym] for sid, sym in s["chain"] if sid == got.get("sourceId") and sym in FUTURES), None) if shown else None,
            "why": None if shown else (got.get("why") or store_.NO_DATA), "live": s.get("live"),
            # the FTSE 100 shown through a fund that tracks it (the founder, 22 Nov 2026): its name, code and unit, and the note under the rows
            "tracker": {**trk, "note": f"Shown through {trk['name']}, a fund that tracks the {s['label']}: the moves follow the index; the price "
                                       f"is the fund's ({'pence' if unit == 'GBX' else 'pounds'}), not the index level."} if trk and shown else None,
            "place": {"city": s["city"], "lat": s["lat"], "lon": s["lon"], **(session_now(s, now) or {})} if s.get("city") else None}


def build(picked: Dict[str, Dict[str, Any]], now: datetime) -> Dict[str, Any]:
    """picked: {key: world/markets.pick(...)}. The answer the dashboard and Markets today read."""
    rows = [row(s, picked.get(s["key"]) or {}, now) for s in SERIES]
    overseas = [r for r in rows if r["place"] and r["group"] in ("US", "Europe", "Asia")]
    valued = [r for r in overseas if r["d1"] is not None]
    return {"rows": rows, "home": {**HOME, **(session_now(HOME, now) or {})}, "asOfIst": now.astimezone(ZoneInfo("Asia/Kolkata")).strftime("%H:%M"),
            "summary": {"open": sum(1 for r in overseas if r["place"].get("open")), "markets": len({r["place"]["city"] for r in overseas}),
                        "indices": len(valued), "down": sum(1 for r in valued if r["d1"] < 0), "up": sum(1 for r in valued if r["d1"] > 0)},
            "disclaimer": DISCLAIMER, "sources": sources_line(rows), "builtAt": now.isoformat(timespec="seconds")}


def sources_line(rows: List[Dict[str, Any]]) -> str:
    """The sources in use, in the order of the rows, each with its credit line once."""
    seen: Dict[str, str] = {}
    for r in rows:
        if r.get("sourceId") and r["sourceId"] not in seen:
            seen[r["sourceId"]] = (r.get("sourceName") or r["source"]) + (f" ({r['attribution']})" if r.get("attribution") and r["sourceId"] == "fred-csv" else "")
    return "; ".join(seen.values()) or "none stored yet"


# ------------------------------------------------------------------------------------------------------------------ reading the store
async def collect(app, now: Optional[datetime] = None) -> Dict[str, Any]:
    """Every row from the world data store and the register, as the register says now (the Console's switch applies at once)."""
    now = now or datetime.now(timezone.utc)
    since = now.date() - timedelta(days=45)
    async with app.state.store.pool.acquire() as conn:
        stored = await store_.load(conn, {sym for s in SERIES for _, sym in s["chain"]}, since)
        reg = await store_.register(conn)
        why = await store_.reasons(conn)
    picked = {s["key"]: store_.pick(s["chain"], stored, reg, fred_of=FRED_OF.get(s["key"]), reason=why.get(s["key"]), now=now) for s in SERIES}
    return build(picked, now)


_mem: Tuple[float, Optional[dict]] = (0.0, None)
_lock = asyncio.Lock()


def forget() -> None:
    """Drop this process's copy (the world-markets job has just written the store)."""
    global _mem
    _mem = (0.0, None)


def built_at(out: dict) -> float:
    """When the answer was built (its builtAt), so a copy read back from Redis after a restart keeps its age and is not kept another full period
    (seen live, 21 Nov: a 21:11 answer was still served at 22:18). Now when the time is missing."""
    try:
        return min(time.time(), datetime.fromisoformat(out["builtAt"]).timestamp())
    except (KeyError, TypeError, ValueError):
        return time.time()


async def data(app) -> dict:
    global _mem
    if _mem[1] is not None and time.time() - _mem[0] < CACHE_SECONDS:
        return _mem[1]
    async with _lock:
        if _mem[1] is not None and time.time() - _mem[0] < CACHE_SECONDS:
            return _mem[1]
        redis = getattr(app.state.store, "redis", None)
        raw = None
        try:
            raw = await redis.get(CACHE_KEY) if redis is not None else None
        except Exception:   # the cache is a convenience
            raw = None
        out = jsonx.loads(raw) if raw else await collect(app)
        if not raw:
            try:
                if redis is not None:
                    await redis.set(CACHE_KEY, jsonx.dumps(out), ex=CACHE_SECONDS)
            except Exception:
                log.warning("global markets: cache write failed", exc_info=True)
        _mem = (built_at(out), out)
        return out


@router.get("/api/global-markets")
async def global_markets(request: Request) -> Response:
    """Every plan, signed in or not: FinLit's world figures from its own store, each with its source, delay and as-of date. The open/closed state
    is worked out again on each answer."""
    out = dict(await data(request.app))
    now = datetime.now(timezone.utc)
    by_key = {s["key"]: s for s in SERIES}
    rows = []
    for r in out["rows"]:
        s = by_key.get(r["key"])
        rows.append({**r, "place": {**r["place"], **(session_now(s, now) or {})}} if r.get("place") and s else r)
    out = {**out, "rows": rows, "home": {**HOME, **(session_now(HOME, now) or {})}, "asOfIst": now.astimezone(ZoneInfo("Asia/Kolkata")).strftime("%H:%M")}
    overseas = [r for r in rows if r.get("place") and r["group"] in ("US", "Europe", "Asia")]
    out["summary"] = {**out["summary"], "open": sum(1 for r in overseas if r["place"].get("open"))}
    return Response(content=jsonx.dumps(out), media_type="application/json", headers={"Cache-Control": "public, max-age=300"})
