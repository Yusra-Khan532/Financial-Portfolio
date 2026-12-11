"""Task #621, pack 03 (Seasonality and cycles): how each index, sector and theme has done month by month, which sectors tend to beat the market in
a month, and how leadership has turned from year to year. Describes the past; never a forecast.

Read from the daily closing levels FinLit already keeps for every index (finlit/indices.py, /api/indices/{code}/history: up to five years, one
saved copy per index). Nothing new is fetched from anywhere else.

    month move  = the month's last close / the month before's last close - 1      (in %)
    gap         = a sector's month move - the NIFTY 500's month move               (in percentage points)
    rel12       = a sector's 12-month move - the NIFTY 500's 12-month move          (points, compounded months)

Averages use full calendar years only (the years in which the NIFTY 500 has all twelve months); the current year is shown "so far" and left out.
Rankings leave out the broad-market indices and the BSE copies of NSE themes.

GET /api/markets/seasonality?codes=NIF50,NIFBAN   every index's months (all indices without codes), with the list for the picker
GET /api/markets/seasonality/rank?month=1          sectors and themes ranked by their average gap in that month, and the whole calendar
GET /api/markets/cycles                            each sector's rank by calendar year, and its 12-month line against the NIFTY 500
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Query, Request, Response

from . import indices
from .auth.routes import fail

log = logging.getLogger("finlit.seasonality")
router = APIRouter(prefix="/api/markets")

BENCH = "NIF500"
SOURCE = "NSE and BSE index closing levels"
KEY = "season:v1"
FRESH = 3 * 3600            # the computed answer is rebuilt behind the scenes after three hours (the month "so far" moves daily)
GROUPS = {"B": "Broad market", "S": "Sectors", "T": "Themes"}

# The pack's 68 indices (P1_DATA.season.list, 8 Dec 2026), with its grouping: broad market, sectors, themes.
CATALOG: List[Tuple[str, str, str]] = [
    ("NIF50", "Nifty 50", "B"), ("SNSXSENSEX", "BSE SENSEX", "B"), ("NIFBAN", "Nifty Bank", "S"), ("NIFMID100", "Nifty Midcap 100", "B"),
    ("NIFSMA100", "Nifty Smallcap 100", "B"), ("NIFIT", "Nifty IT", "S"), ("NIF100", "Nifty 100", "B"), ("NIF200", "Nifty 200", "B"),
    ("NIF500", "Nifty 500", "B"), ("NIFAUT", "Nifty Auto", "S"), ("NIFCAPMAR", "Nifty Capital Markets", "T"), ("NIFCHE", "Nifty Chemicals", "S"),
    ("NIFCOM", "Nifty Commodities", "T"), ("NIFCONDUR", "Nifty Consumer Durables", "S"), ("NIFCORHOU", "Nifty Core Housing", "S"),
    ("NIFCPS", "Nifty CPSE", "T"), ("NIFDIVOPP502", "Nifty Dividend Opportunities 50", "T"), ("NIFENE", "Nifty Energy", "S"),
    ("NIFFINSER", "Nifty Financial Services", "S"), ("NIFFINSEREXB", "Nifty Financial Services ex-Bank", "S"), ("NIFFMC", "Nifty FMCG", "S"),
    ("NIFHEAIND", "Nifty Healthcare", "S"), ("NIFHOU", "Nifty Housing", "S"), ("NIFINDCON", "Nifty India Consumption", "S"),
    ("NIFINDDEF", "Nifty India Defence", "S"), ("NIFINDDIG2", "Nifty India Digital", "S"), ("NIFINDINFLOG", "Nifty India Infrastructure & Logistics", "S"),
    ("NIFINDMAN", "Nifty India Manufacturing", "S"), ("NIFINDNEWAGE", "Nifty India New Age Consumption", "S"), ("NIFINDTOU", "Nifty India Tourism", "T"),
    ("NIFINF", "Nifty Infrastructure", "T"), ("NIFLAR250", "Nifty LargeMidcap 250", "B"), ("NIFMED", "Nifty Media", "S"), ("NIFMET", "Nifty Metal", "S"),
    ("NIFMIC250", "Nifty Microcap 250", "B"), ("NIFMID150", "Nifty Midcap 150", "B"), ("NIFMID50", "Nifty Midcap 50", "B"),
    ("NIFMIDFINSER", "Nifty MidSmall Financial Services", "S"), ("NIFMIDHEA", "Nifty MidSmall Healthcare", "S"),
    ("NIFMIDINDCON", "Nifty MidSmall India Consumption", "S"), ("NIFMIDITTEL", "Nifty MidSmall IT & Telecom", "S"), ("NIFMID400", "Nifty MidSmallcap 400", "B"),
    ("NIFMNC", "Nifty MNC", "T"), ("NIFNEX50", "Nifty Next 50", "B"), ("NIFOILGAS", "Nifty Oil & Gas", "S"), ("NIFPHA", "Nifty Pharma", "S"),
    ("NIFPRIBAN", "Nifty Private Bank", "S"), ("NIFPSE", "Nifty PSE", "T"), ("NIFPSUBAN", "Nifty PSU Bank", "S"), ("NIFREA", "Nifty Realty", "S"),
    ("NIFRUR", "Nifty Rural", "S"), ("NIFSERSEC", "Nifty Services Sector", "S"), ("NIFSMA250", "Nifty Smallcap 250", "B"), ("NIFSMA50", "Nifty Smallcap 50", "B"),
    ("NIFTOTMAR", "Nifty Total Market", "B"), ("NIFTRALOG", "Nifty Transportation & Logistics", "S"), ("NIFEQUWEI2", "Nifty 50 Equal Weight", "B"),
    ("NIFHEA2", "Nifty 500 Healthcare", "S"), ("NIFMULINDMAN", "Nifty 500 Multicap India Manufacturing 50:30:20", "S"), ("SNSXBSE500", "BSE 500", "B"),
    ("SNSXCAPMKT", "BSE Capital Markets", "T"), ("SNSXCOMDTY", "BSE Commodities", "T"), ("SNSXCPSE", "BSE CPSE", "T"), ("SNSXBSEDSI", "BSE Dividend Stability", "T"),
    ("SNSXINFRA", "BSE India Infrastructure", "T"), ("SNSXMIDCAP", "BSE MidCap", "B"), ("SNSXBSEPSU", "BSE PSU", "T"), ("SNSXSMLCAP", "BSE SmallCap", "B"),
]
BY_CODE = {c: (n, g) for c, n, g in CATALOG}


# ------------------------------------------------------------------------------------------------ the month maths (pure)
def month_closes(rows: List[Dict[str, Any]]) -> Dict[Tuple[int, int], Tuple[str, float]]:
    """The last close of each calendar month: (year, month) -> (its date, its level). Rows are {d: "YYYY-MM-DD", c: level}."""
    out: Dict[Tuple[int, int], Tuple[str, float]] = {}
    for r in sorted(rows or [], key=lambda r: r.get("d") or ""):
        d, c = str(r.get("d") or ""), r.get("c")
        if len(d) == 10 and isinstance(c, (int, float)) and c > 0:
            out[(int(d[:4]), int(d[5:7]))] = (d, float(c))
    return out


def month_moves(rows: List[Dict[str, Any]], as_of: str) -> Dict[str, Any]:
    """Each month's move in % (the month's last close over the month before's last close), oldest first. The month of `as_of` is the month "so
    far" (to its latest close), kept apart; a month without the month before's close has no move (the start of the history)."""
    closes = month_closes(rows)
    cur = (int(as_of[:4]), int(as_of[5:7]))
    months: List[Dict[str, Any]] = []
    so_far = None
    for (y, m) in sorted(closes):
        prev = (y, m - 1) if m > 1 else (y - 1, 12)
        if prev not in closes:
            continue
        pct = round((closes[(y, m)][1] / closes[prev][1] - 1) * 100, 2)
        if (y, m) == cur:
            so_far = {"y": y, "m": m, "pct": pct, "to": closes[(y, m)][0]}
        elif (y, m) < cur:
            months.append({"y": y, "m": m, "pct": pct})
    return {"months": months, "so_far": so_far}


def grid(months: List[Dict[str, Any]]) -> Dict[Tuple[int, int], float]:
    return {(x["y"], x["m"]): x["pct"] for x in months}


def full_years(months: List[Dict[str, Any]]) -> List[int]:
    """The calendar years with all twelve moves (for the benchmark: the years every average is taken over)."""
    g = grid(months)
    return sorted({y for (y, _m) in g if all((y, m) in g for m in range(1, 13))})


def compound(values: List[float]) -> float:
    p = 1.0
    for v in values:
        p *= 1 + v / 100
    return (p - 1) * 100


def month_stats(g: Dict[Tuple[int, int], float], years: List[int]) -> List[Dict[str, Any]]:
    """For each calendar month, over the full years only: the average, how many years ended higher, of how many, the worst and the best."""
    out = []
    for m in range(1, 13):
        vals = [g[(y, m)] for y in years if (y, m) in g]
        out.append({"m": m, "avg": round(sum(vals) / len(vals), 2) if vals else None, "up": sum(1 for v in vals if v > 0), "n": len(vals),
                    "min": min(vals) if vals else None, "max": max(vals) if vals else None})
    return out


def year_move(g: Dict[Tuple[int, int], float], y: int, so_far: Optional[Dict[str, Any]] = None) -> Optional[float]:
    """A full calendar year's move (all twelve months), or the current year so far (its months plus the month so far)."""
    vals = [g[(y, m)] for m in range(1, 13) if (y, m) in g]
    if so_far and so_far.get("y") == y:
        return round(compound(vals + [so_far["pct"]]), 2)
    return round(compound(vals), 2) if len(vals) == 12 else None


def ranked(code: str, group: str) -> bool:
    """In the rankings: sectors and themes, not the broad market, and not the BSE copies of NSE themes."""
    return group != "B" and not code.startswith("SNSX")


def rank_month(data: Dict[str, Any], month: int) -> Dict[str, Any]:
    """Sectors and themes with every full year, ranked by their average gap against the NIFTY 500 in `month` (1-12), and the whole calendar."""
    years, bench = data["years"], grid(data["series"][BENCH]["months"])
    rows, cal = [], []
    for s in data["series"].values():
        if not ranked(s["code"], s["group"]):
            continue
        g = grid(s["months"])
        if not all(year_move(g, y) is not None for y in years):
            continue
        gaps = [round(g[(y, month)] - bench[(y, month)], 2) for y in years if (y, month) in g and (y, month) in bench]
        own = [g[(y, month)] for y in years if (y, month) in g]
        rows.append({"code": s["code"], "name": s["name"], "group": s["group"], "avg": round(sum(own) / len(own), 2) if own else None,
                     "gap_vs_nifty500": round(sum(gaps) / len(gaps), 2) if gaps else None, "years_ahead": sum(1 for v in gaps if v > 0), "years": len(gaps)})
        cal.append({"code": s["code"], "name": s["name"], "gaps": [
            (lambda gs: round(sum(gs) / len(gs), 2) if gs else None)([g[(y, m)] - bench[(y, m)] for y in years if (y, m) in g and (y, m) in bench])
            for m in range(1, 13)]})
    rows.sort(key=lambda r: (r["gap_vs_nifty500"] is None, -(r["gap_vs_nifty500"] or 0)))
    cal.sort(key=lambda r: r["name"])
    b = [bench[(y, month)] for y in years if (y, month) in bench]
    return {"month": month, "years": years, "nifty500_avg": round(sum(b) / len(b), 2) if b else None, "rows": rows, "calendar": cal,
            "as_of": data["as_of"], "source": SOURCE}


def rel12(g: Dict[Tuple[int, int], float], bench: Dict[Tuple[int, int], float]) -> List[Dict[str, Any]]:
    """For each month with twelve months of history (both series): the sector's 12-month move minus the NIFTY 500's, in points."""
    keys = sorted(set(g) & set(bench))
    out = []
    for i, (y, m) in enumerate(keys):
        window = []
        yy, mm = y, m
        for _ in range(12):
            window.append((yy, mm))
            yy, mm = (yy, mm - 1) if mm > 1 else (yy - 1, 12)
        if all(k in g and k in bench for k in window):
            out.append({"month": f"{y}-{m:02d}", "pts": round(compound([g[k] for k in window]) - compound([bench[k] for k in window]), 2)})
    return out


def cycles(data: Dict[str, Any]) -> Dict[str, Any]:
    """Each sector and theme with every full year: its rank by calendar-year move in each full year and the current year so far (1 = best), and its
    12-month line against the NIFTY 500."""
    years, cur = data["years"], int(data["as_of"][:4])
    ys = years + ([cur] if cur not in years else [])
    bench_s = data["series"][BENCH]
    bench = grid(bench_s["months"])
    rows = []
    for s in data["series"].values():
        if not ranked(s["code"], s["group"]):
            continue
        g = grid(s["months"])
        if not all(year_move(g, y) is not None for y in years):
            continue
        rows.append({"code": s["code"], "name": s["name"], "group": s["group"], "_g": g, "_sf": s.get("so_far"),
                     "moves": {y: year_move(g, y, s.get("so_far") if y == cur else None) for y in ys}, "rel12": rel12(g, bench)})
    for y in ys:
        have = sorted([r for r in rows if r["moves"].get(y) is not None], key=lambda r: -r["moves"][y])
        for i, r in enumerate(have):
            r.setdefault("year_ranks", {})[str(y)] = {"rank": i + 1, "pct": r["moves"][y], "of": len(have)}
    for r in rows:
        r.setdefault("year_ranks", {})
        for k in ("_g", "_sf", "moves"):
            r.pop(k, None)
    last = str(cur)
    rows.sort(key=lambda r: (r["year_ranks"].get(last) or {"rank": 999})["rank"])
    return {"years": [str(y) for y in ys], "current": str(cur), "nifty500": {str(y): year_move(bench, y, bench_s.get("so_far") if y == cur else None) for y in ys},
            "rows": rows, "as_of": data["as_of"], "source": SOURCE}


def build(histories: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    """Every index's months from its daily closes. `as_of` is the NIFTY 500's latest close (the month so far is that month)."""
    if not histories.get(BENCH):
        raise ValueError("no NIFTY 500 history")
    as_of = histories[BENCH][-1]["d"]
    series = {}
    for code, name, group in CATALOG:
        rows = histories.get(code) or []
        if not rows:
            continue
        mv = month_moves(rows, as_of)
        if not mv["months"]:
            continue
        first = mv["months"][0]
        series[code] = {"code": code, "name": name, "group": group, "first_month": f"{first['y']}-{first['m']:02d}", **mv}
    years = full_years(series[BENCH]["months"])
    return {"as_of": as_of, "years": years, "series": series}


# ------------------------------------------------------------------------------------------------ reading the saved closes
async def _history(app, code: str) -> List[Dict[str, Any]]:
    raw = await indices._cached(app, f"idx:px:{code}", 3600 if indices.market_open() else 6 * 3600, lambda: indices._fetch_levels(app, code))
    return indices.shape_levels(raw, indices.HISTORY_YEARS)["rows"] if raw is not None else []


async def _compute(app) -> Dict[str, Any]:
    gate = asyncio.Semaphore(6)

    async def one(code: str):
        async with gate:
            try:
                return code, await _history(app, code)
            except Exception as e:                  # one index failing leaves it out; the others still show
                log.warning("seasonality: no history for %s (%s)", code, type(e).__name__)
                return code, []
    got = dict(await asyncio.gather(*(one(c) for c, _n, _g in CATALOG)))
    return build(got)


async def dataset(app) -> Optional[Dict[str, Any]]:
    """The computed months of every index, saved for everyone; rebuilt behind the scenes after FRESH seconds."""
    redis = app.state.store.redis
    try:
        raw = await redis.get(KEY)
    except Exception:
        raw = None
    if raw:
        hit = json.loads(raw)
        if time.time() - hit["t"] > FRESH:
            from .background import spawn
            spawn(_rebuild(app))
        return hit["v"]
    return await _rebuild(app)


async def _rebuild(app) -> Optional[Dict[str, Any]]:
    redis = app.state.store.redis
    try:
        if not await redis.set(KEY + ":lock", "1", nx=True, ex=120):
            for _ in range(60):                      # another request is building it: wait for that copy
                await asyncio.sleep(1)
                raw = await redis.get(KEY)
                if raw:
                    return json.loads(raw)["v"]
            return None
    except Exception:
        pass
    try:
        v = await _compute(app)
    except Exception as e:
        log.warning("seasonality: not built (%s)", e)
        return None
    try:
        await redis.set(KEY, json.dumps({"t": time.time(), "v": v}), ex=7 * 24 * 3600)
        await redis.delete(KEY + ":lock")
    except Exception:
        pass
    return v


async def _need(request: Request) -> Dict[str, Any]:
    data = await dataset(request.app)
    if not data:
        raise fail(503, "not_ready", "The month-by-month history is being prepared. Please try again in a minute.")
    return data


def _reply(body: Dict[str, Any]) -> Response:
    return Response(json.dumps(body), media_type="application/json", headers={"Cache-Control": "public, max-age=600"})


# ------------------------------------------------------------------------------------------------ the endpoints (public, like index prices)
@router.get("/seasonality")
async def seasonality(request: Request, codes: str = Query("", max_length=400)) -> Response:
    data = await _need(request)
    want = [c.strip().upper() for c in codes.split(",") if c.strip()] if codes else list(data["series"])
    if any(c not in BY_CODE for c in want):
        raise fail(400, "bad_request", "Unknown index.")
    out = []
    for c in want:
        s = data["series"].get(c)
        if s:
            g = grid(s["months"])
            out.append({**s, "stats": month_stats(g, data["years"]), "year_moves": {str(y): year_move(g, y, s.get("so_far") if y == int(data["as_of"][:4]) else None)
                                                                                 for y in sorted({x["y"] for x in s["months"]} | ({s["so_far"]["y"]} if s.get("so_far") else set()))}})
    lst = [{"code": s["code"], "name": s["name"], "group": s["group"], "first_month": s["first_month"],
            "full_years": sum(1 for y in data["years"] if year_move(grid(s["months"]), y) is not None)} for s in data["series"].values()]
    return _reply({"indices": out, "list": lst, "years": data["years"], "as_of": data["as_of"], "source": SOURCE, "groups": GROUPS})


@router.get("/seasonality/rank")
async def seasonality_rank(request: Request, month: int = Query(..., ge=1, le=12)) -> Response:
    return _reply(rank_month(await _need(request), month))


@router.get("/cycles")
async def market_cycles(request: Request) -> Response:
    return _reply(cycles(await _need(request)))
