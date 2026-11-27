"""Trading Lab > Order Flow, Global (docs/GLOBAL-MARKETS.md; founder, 26 Nov 2026: "the same things we have to build for the global market ...
a switching option of global with a single button").

The US market as the India pages show NSE's F&O stocks: the largest US-listed companies, each with its price, change and volume, and the
day's path of every one, from one public Nasdaq screener call (all US-listed shares, with sector and industry) every five minutes in the US
session (09:30 to 16:00 New York time, about 20:00 to 02:30 IST in winter; plus one closing snapshot). The answer has the same shape as
/api/lab/flow, so Market depth and the Flow board draw it unchanged; what the US data does not have (futures open interest, so no build-up;
the previous day's high and low, so no pivots) is null with a note, never made up.

The founder's decision of 26 Nov 2026 (internal, invite-only Lab) covers the data; FinLit names itself in the User-Agent.
"""
from __future__ import annotations

import logging
import re
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

import httpx
import orjson
from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response

from ..auth.service import Ctx
from ..dhan import IST
from .access import lab_ctx
from .flow import lines, money, rank, summarize

log = logging.getLogger("finlit.lab.global_flow")
router = APIRouter()

NY = ZoneInfo("America/New_York")
SCREENER = "https://api.nasdaq.com/api/screener/stocks"
LATEST_KEY = "lab:gflow:latest"
SERIES_KEY = "lab:gflow:series:"          # + US trade day: [HH:MM IST, {symbol: [change %, null, price, volume]}], as the India engine
SERIES_TTL = 4 * 86400
TOP = 500                                 # the largest US companies by market value (about the S&P 500's size)
OPEN, CLOSE = time(9, 25), time(16, 5)    # New York time; the closing snapshot is taken up to 16:05
MILLION = 1e6
NOTE = ("US data: no futures open interest for single shares, so no build-up; no previous-day high and low in this feed, so no pivots. "
        "Prices are US dollars from Nasdaq's public screener.")
SUFFIX = re.compile(r"\s+(Common Stock|Class [A-C] Common Stock|Ordinary Shares|American Depositary Shares|Common Shares)\b.*$", re.I)


def session_open(now: datetime) -> bool:
    t = now.astimezone(NY)
    return t.weekday() < 5 and OPEN <= t.time() <= CLOSE


def _num(v: Any) -> Optional[float]:
    if v in (None, "", "NA", "--"):
        return None
    try:
        return float(str(v).replace("$", "").replace(",", "").replace("%", "").strip())
    except ValueError:
        return None


def clean_name(name: str) -> str:
    return SUFFIX.sub("", (name or "").strip()).strip() or name


def rows_from_screener(body: dict, top: int = TOP) -> List[dict]:
    """The largest `top` US-listed companies with a price and a sector, as Order Flow stock rows (largest first)."""
    raw = ((body or {}).get("data") or {}).get("rows") or []
    out = []
    for r in raw:
        price, cap, chg = _num(r.get("lastsale")), _num(r.get("marketCap")), _num(r.get("netchange"))
        sym = (r.get("symbol") or "").strip().upper()
        if not sym or not price or price <= 0 or not cap or not (r.get("sector") or "").strip() or "^" in sym or "/" in sym:
            continue
        prev = round(price - chg, 4) if chg is not None else None
        pctv = _num(r.get("pctchange"))
        if pctv is None and prev:
            pctv = round(chg / prev * 100, 2)
        vol = _num(r.get("volume"))
        out.append({"symbol": sym, "name": clean_name(r.get("name") or sym), "sector": r["sector"].strip(), "industry": (r.get("industry") or "").strip() or None,
                    "lot": None, "price": round(price, 2), "previousClose": prev if prev and prev > 0 else None, "change": chg,
                    "changePct": pctv, "open": None, "high": None, "low": None, "volume": int(vol) if vol else None, "marketCap": cap,
                    "vwap": None, "vwapGapPct": None, "oi": None, "oiChange": None, "oiChangePct": None, "buildup": None,
                    "direction": 1 if (pctv or 0) > 0 else -1 if (pctv or 0) < 0 else 0, "pivots": None, "pivotsFrom": None, "zone": None,
                    "agreement": {"score": 0, "of": 0, "facts": {}}, "asOf": None, "notes": []})
    out.sort(key=lambda s: -s["marketCap"])
    return out[:top]


async def refresh(store, client: Optional[httpx.AsyncClient] = None, now: Optional[datetime] = None, force: bool = False) -> dict:
    """The `global-flow` job: one screener call when the US session is open (or `force`); the snapshot and one point of the day's series."""
    now = now or datetime.now(timezone.utc)
    if not force and not session_open(now):
        return {"status": "ok", "skipped": "the US market is closed"}
    own = client is None
    client = client or httpx.AsyncClient(timeout=60, headers={"User-Agent": "FinLit (finlitventures.com) market data", "Accept": "application/json"})
    try:
        r = await client.get(SCREENER, params={"tableonly": "true", "limit": "25", "download": "true"})
        body = r.json() if r.status_code == 200 else {}
    except (httpx.HTTPError, ValueError):
        body = {}
    finally:
        if own:
            await client.aclose()
    rows = rows_from_screener(body)
    if not rows:
        return {"status": "failed", "error": "the Nasdaq screener did not answer"}
    redis = store.redis
    if not force:
        # a US holiday (or a stalled feed): the screener repeats the last session. Nothing traded since the last snapshot = no new snapshot.
        prev_raw = await redis.get(LATEST_KEY)
        if prev_raw:
            prev = {r["symbol"]: (r["price"], r["volume"]) for r in orjson.loads(prev_raw)["stocks"]}
            if prev and all(prev.get(r["symbol"]) == (r["price"], r["volume"]) for r in rows[:50]):
                return {"status": "ok", "skipped": "no trading since the last snapshot (a US holiday or a stalled feed)"}
    rows = rank(rows)
    day = now.astimezone(NY).date()
    stamp = now.astimezone(IST).strftime("%H:%M")
    snap = {"market": "us", "currency": "USD", "tradeDay": day.isoformat(), "takenAt": now.astimezone(IST).isoformat(timespec="seconds"),
            "summary": summarize(rows), "stocks": rows, "notes": [NOTE]}
    point = [stamp, {s["symbol"]: [s["changePct"], None, s["price"], s["volume"]] for s in rows}]
    await redis.set(LATEST_KEY, orjson.dumps(snap))
    key = SERIES_KEY + day.isoformat()
    last = await redis.lrange(key, -1, -1)
    if last and orjson.loads(last[0])[0] == stamp:
        await redis.rpop(key)
    await redis.rpush(key, orjson.dumps(point))
    await redis.expire(key, SERIES_TTL)
    return {"status": "ok", "stocks": len(rows), "tradeDay": day.isoformat(), "at": stamp}


REGION_NAMES = ("all", "us", "europe", "asia", "me", "americas")


def _json(body: dict) -> Response:
    return Response(content=orjson.dumps(body), media_type="application/json", headers={"Cache-Control": "no-store"})


async def _gather(redis, region: str, now: datetime):
    """The US snapshot and its day's points, the world companies (lab/world_flow.py), combined for one region filter."""
    from . import world_flow as W
    raw = await redis.get(LATEST_KEY)
    us = orjson.loads(raw) if raw else None
    us_points = [orjson.loads(p) for p in await redis.lrange(SERIES_KEY + us["tradeDay"], 0, -1)] if us else []
    world, shares, fxs = None, {}, {}
    if region != "us":
        try:
            wraw, sraw, fraw = await redis.get(W.LATEST_KEY), await redis.get(W.SHARES_KEY), await redis.get(W.FX_KEY)
            world = orjson.loads(wraw) if wraw else None
            shares = orjson.loads(sraw) if sraw else {}
            fxs = orjson.loads(fraw) if fraw else {}
        except Exception:                 # the world part never stops the US board
            world = None
    rows, points, markets, notes, counts = W.combine(us, us_points, world, shares, fxs, region, now)
    return us, rows, points, markets, notes, counts


def _region(region: Optional[str]) -> str:
    return region if region in REGION_NAMES else "all"


def flow_body(us: Optional[dict], rows: List[dict], points: List[list], markets: List[dict], notes: List[str], counts: Dict[str, int],
              region: str, now: datetime) -> dict:
    """The answer of /api/lab/flow/global for one region (pure: the route and the tests build it the same way)."""
    from .world_flow import REGIONS
    if not rows:
        reason = ("The first US snapshot is taken in the next US session (every five minutes, about 20:00 to 02:30 IST, weekdays)." if region == "us" else
                  "No company of this region has been read yet; the world list is read every ten minutes while its markets are open.")
        return {"ready": False, "reason": reason, "region": region, "regions": counts}
    any_world = any(r["region"] != "us" for r in rows)
    reads = [datetime.fromisoformat(r["readAt"]) for r in rows if r.get("readAt")] + ([datetime.fromisoformat(us["takenAt"])] if us and region in ("us", "all") else [])
    taken = max(reads).astimezone(IST).isoformat(timespec="seconds") if reads else now.astimezone(IST).isoformat(timespec="seconds")
    trade_day = us["tradeDay"] if us and region in ("us", "all") else max((r["session"]["sessionDate"] or "") for r in rows) or None
    body = {"ready": True, "market": "us" if not any_world else "world", "currency": "USD", "region": region, "regionName": REGIONS.get(region, "All"),
            "regions": counts, "tradeDay": trade_day, "takenAt": taken,
            "live": any(m["state"] == "open" for m in markets), "markets": markets, "summary": summarize(rows), "stocks": rows,
            "notes": ([NOTE] if any(r["region"] == "us" for r in rows) else []) + notes, "lines": lines(points)}
    if us is None and region == "all":
        body["notes"].append("The US 500 joins after the first US snapshot (every five minutes in the US session, about 20:00 to 02:30 IST).")
    return body


def money_body(us: Optional[dict], rows: List[dict], points: List[list], markets: List[dict], notes: List[str], counts: Dict[str, int],
               region: str, now: datetime) -> dict:
    """The answer of /api/lab/flow/global/money for one region (pure)."""
    if not rows:
        return {"ready": False, "region": region, "regions": counts,
                "reason": "Money Flow needs two US snapshots; the first is taken in the next US session." if region == "us" else
                "Money Flow needs the 5-minute bars of this region's companies; none has been read yet."}
    sector_of = {s["symbol"]: s["sector"] for s in rows}
    m = money(points, sector_of, unit=MILLION)
    if m["steps"] < 1 or not m["stocks"]:
        return {"ready": False, "region": region, "regions": counts,
                "reason": "Money Flow needs two snapshots with traded volume; it fills in within the next few minutes of the session."}
    where = {r["symbol"]: r["session"] for r in rows}
    for st in m["stocks"]:                  # the sector lists hold the same rows
        s = where.get(st["symbol"])
        if s:
            st["market"], st["open"] = s["city"], s["state"] == "open"
    trade_day = us["tradeDay"] if us and region in ("us", "all") else max((r["session"]["sessionDate"] or "") for r in rows) or None
    return {"ready": True, "market": "us" if all(r["region"] == "us" for r in rows) else "world", "currency": "USD", "unit": "US$ million",
            "region": region, "regions": counts, "markets": markets, "notes": notes, "tradeDay": trade_day,
            "takenAt": (us or {}).get("takenAt") or now.astimezone(IST).isoformat(timespec="seconds"), **m}


@router.get("/api/lab/flow/global")
async def global_flow(request: Request, region: Optional[str] = None, ctx: Ctx = Depends(lab_ctx)):
    """The US 500 and the world's largest companies outside the US, for one region filter (`region`: all by default, us, europe, asia, me, americas)."""
    region = _region(region)
    now = datetime.now(timezone.utc)
    us, *parts = await _gather(request.app.state.store.redis, region, now)
    return _json(flow_body(us, *parts, region, now))


@router.get("/api/lab/flow/global/money")
async def global_money(request: Request, region: Optional[str] = None, ctx: Ctx = Depends(lab_ctx)):
    """Money Flow for the US and the world: the same tick rule as India, on the US 5-minute snapshots and each world company's 5-minute bars, in US$
    million (world companies at the day's exchange rate)."""
    region = _region(region)
    now = datetime.now(timezone.utc)
    us, *parts = await _gather(request.app.state.store.redis, region, now)
    return _json(money_body(us, *parts, region, now))
