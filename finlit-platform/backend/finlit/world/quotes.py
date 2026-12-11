"""The market-data feeds of the world tracker (Global Desk Part 1, docs/WORLD.md): the index levels and gold the Dashboard's Global markets card and
Markets today have shown since task #294, moved here from global_markets.py on 7 Dec 2026 so the `world-markets` job stores them in the world data
store (world_quotes_daily) and the public pages read them from there.

Which feed gives which row (each a register row, world/register_data.py):
  * FRED (fred-csv), no key: S&P 500 (SP500), Nasdaq Composite (NASDAQCOM), Dow Jones (DJIA), Nikkei 225 (NIKKEI225), and the rupee per US dollar
    (DEXINUS, the Federal Reserve's H.10 rate) for the days before the site's own FBIL series. Daily closes.
  * Twelve Data (twelvedata-free), with TWELVEDATA_API_KEY: FTSE 100, DAX, CAC 40, Hang Seng, Shanghai Composite and spot gold. Daily closes.
  * EODHD (eodhd-free), with EODHD_API_KEY, when Twelve Data has no key or gives nothing: DAX, CAC 40, Hang Seng, Shanghai Composite and gold;
    the FTSE 100 index has no closes on EODHD's free plan, so a fund that tracks it stands in (iShares ISF, else Vanguard VUKE), labelled so
    on the page, its moves following the index and its price the fund's (the founder, 22 Nov 2026). Each EODHD answer is kept in Redis for
    12 hours: the free plan gives 20 calls a day.
Without a key a feed is not asked and its rows say so. A feed that does not answer leaves its reason; what the store already holds keeps showing.
Facts only; nothing is filled in or guessed. Describes; never advises.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

import httpx
from .. import jsonx
from . import series

log = logging.getLogger("finlit.world.quotes")

TWELVE_URL = "https://api.twelvedata.com/time_series"
EODHD_URL = "https://eodhd.com/api/eod/{sym}"
EODHD_KEEP = 12 * 3600
KEYS = {"twelvedata-free": "TWELVEDATA_API_KEY", "eodhd-free": "EODHD_API_KEY"}
NAMES = {"twelvedata-free": "Twelve Data", "eodhd-free": "EODHD", "fred-csv": "FRED"}

# key (the store's symbol), its class, and where it comes from: a FRED id, or a Twelve Data symbol, EODHD codes and funds that track it.
MARKET: List[Dict[str, Any]] = [
    {"key": "sp500", "class": "index", "fred": "SP500"},
    {"key": "nasdaq", "class": "index", "fred": "NASDAQCOM"},
    {"key": "dow", "class": "index", "fred": "DJIA"},
    {"key": "nikkei", "class": "index", "fred": "NIKKEI225"},
    {"key": "usdinr", "class": "fx", "fred": "DEXINUS"},
    {"key": "ftse", "class": "index", "twelve": "FTSE", "trackers": ("ISF.LSE", "VUKE.LSE")},
    {"key": "dax", "class": "index", "twelve": "DAX", "eod": "GDAXI.INDX"},
    {"key": "cac", "class": "index", "twelve": "CAC", "eod": "FCHI.INDX"},
    {"key": "hangseng", "class": "index", "twelve": "HSI", "eod": "HSI.INDX"},
    {"key": "shanghai", "class": "index", "twelve": "SSEC", "eod": "SSEC.INDX"},
    {"key": "gold", "class": "commodity", "twelve": "XAU/USD", "eod": "XAUUSD.FOREX"},
]
# A fund that tracks an index, stored under its own symbol (class "fund"): its name and the unit of its price.
TRACKERS: Dict[str, Dict[str, str]] = {
    "ftse_isf": {"code": "ISF.LSE", "name": "iShares Core FTSE 100 UCITS ETF (ISF)", "unit": "GBX"},
    "ftse_vuke": {"code": "VUKE.LSE", "name": "Vanguard FTSE 100 UCITS ETF (VUKE)", "unit": "GBP"},
}
TRACKER_OF_CODE = {v["code"]: k for k, v in TRACKERS.items()}


def no_key(sources: List[str]) -> str:
    return "Not connected yet: this series needs a market-data key on the server (" + " or ".join(sorted(NAMES.get(s, s) for s in sources)) + ")."


# ------------------------------------------------------------------------------------------------------------------ parsing
def parse_twelve(body: Any) -> Tuple[Dict[date, float], Optional[str]]:
    """Twelve Data's time_series ({values: [{datetime, close}], status}). A refusal comes back as its message."""
    if not isinstance(body, dict) or body.get("status") == "error":
        msg = body.get("message") if isinstance(body, dict) else None
        return {}, "Twelve Data did not return this series" + (f": {msg}" if msg else ".")
    out: Dict[date, float] = {}
    for v in body.get("values") or []:
        try:
            out[date.fromisoformat(str(v["datetime"])[:10])] = round(float(v["close"]), 4)
        except (KeyError, TypeError, ValueError):
            continue
    return out, None if out else "Twelve Data returned no closes for this series."


def parse_eodhd(body: Any) -> Tuple[Dict[date, float], Optional[str]]:
    """EODHD's end-of-day list ([{date, close, ...}]); an error comes back as a dict or text and is said, never guessed."""
    if not isinstance(body, list):
        msg = (body.get("message") or body.get("error")) if isinstance(body, dict) else None
        return {}, "EODHD did not return this series" + (f": {msg}" if msg else ".")
    out: Dict[date, float] = {}
    for v in body:
        try:
            if v.get("close") is not None:
                out[date.fromisoformat(str(v["date"])[:10])] = round(float(v["close"]), 4)
        except (AttributeError, KeyError, TypeError, ValueError):
            continue
    return out, None if out else "EODHD returned no closes for this series."


# ------------------------------------------------------------------------------------------------------------------ fetching
Got = Dict[Tuple[str, str], Dict[date, float]]     # (symbol, register id) -> closes


async def _fred(client, clock, s, start: date) -> Tuple[Got, Optional[str]]:
    try:
        r = await series._get(client, clock, series.FRED_CSV, {"id": s["fred"], "cosd": start.isoformat()})
        pts = series.parse_csv(r.text)
        return ({(s["key"], "fred-csv"): pts} if pts else {}), None if pts else "FRED returned no closes for this series."
    except series.Unanswered as e:
        return {}, f"FRED could not be reached ({e}); the next run asks again."
    except series.BadAnswer as e:
        return {}, f"FRED {e}; the next run asks again."


async def _twelve(client, clock, key: str, sym: str) -> Tuple[Dict[date, float], Optional[str]]:
    try:
        r = await series._get(client, clock, TWELVE_URL, {"symbol": sym, "interval": "1day", "outputsize": 40, "apikey": key})
        return parse_twelve(r.json())
    except (series.Unanswered, series.BadAnswer) as e:
        return {}, f"Twelve Data could not be read ({e}); the next run asks again."
    except ValueError:
        return {}, "Twelve Data answered with something other than its data; the next run asks again."


async def _eodhd(client, clock, key: str, code: str, start: date, redis=None) -> Tuple[Dict[date, float], Optional[str]]:
    ck = f"world-quotes:eod:{code}:{start.isoformat()}"
    try:
        raw = await redis.get(ck) if redis is not None else None
        if raw:
            kept = {date.fromisoformat(d): float(v) for d, v in jsonx.loads(raw)}
            return kept, None if kept else "EODHD returned no closes for this series."
    except Exception:   # the keep is a convenience
        pass
    try:
        r = await series._get(client, clock, EODHD_URL.format(sym=code), {"api_token": key, "fmt": "json", "from": start.isoformat()})
        pts, why = parse_eodhd(r.json())
    except (series.Unanswered, series.BadAnswer) as e:
        return {}, f"EODHD could not be read ({e}); the next run asks again."
    except ValueError:
        return {}, "EODHD answered with something other than its data; the next run asks again."
    if redis is not None:   # an empty answer is kept too, so a code with no closes is not asked again every run (20 calls a day)
        try:
            await redis.set(ck, jsonx.dumps([(d.isoformat(), v) for d, v in sorted(pts.items())]), ex=EODHD_KEEP)
        except Exception:
            pass
    return pts, why


async def _market(client, clock, s, keys: Dict[str, str], start: date, redis=None) -> Tuple[Got, Optional[str]]:
    """A series FRED does not carry: Twelve Data when its key is set and it answers, then EODHD's code, then a fund that tracks it; else why not."""
    why: Optional[str] = None
    if keys.get("twelvedata-free") and s.get("twelve"):
        pts, why = await _twelve(client, clock, keys["twelvedata-free"], s["twelve"])
        if pts:
            return {(s["key"], "twelvedata-free"): pts}, None
    if keys.get("eodhd-free"):
        if s.get("eod"):
            pts, w = await _eodhd(client, clock, keys["eodhd-free"], s["eod"], start, redis)
            if pts:
                return {(s["key"], "eodhd-free"): pts}, None
            why = w or why
        for code in s.get("trackers", ()):
            pts, w = await _eodhd(client, clock, keys["eodhd-free"], code, start, redis)
            if pts:
                return {(TRACKER_OF_CODE[code], "eodhd-free"): pts}, None
            why = w or why
    if not keys.get("twelvedata-free") and not keys.get("eodhd-free"):
        return {}, no_key(["eodhd-free", "twelvedata-free"])
    return {}, why or "The market-data feeds gave no closes for this series."


async def collect(client: httpx.AsyncClient, keys: Dict[str, str], start: date, only: Optional[List[str]] = None, redis=None,
                  max_minutes: float = series.DEADLINE_MIN, request_s: float = series.REQUEST_S) -> Dict[str, Any]:
    """Every market series (or `only` those keys), all at once inside the run's deadline. {"got": {(symbol, source): closes}, "why": {key: reason}}."""
    clock = series._Clock(max_minutes * 60, request_s)
    specs = [s for s in MARKET if only is None or s["key"] in only]
    results = await asyncio.gather(*[(_fred(client, clock, s, start) if s.get("fred") else _market(client, clock, s, keys, start, redis)) for s in specs])
    got: Got = {}
    why: Dict[str, str] = {}
    for s, (g, w) in zip(specs, results):
        got.update(g)
        if not g and w:
            why[s["key"]] = w
    return {"got": got, "why": why}
