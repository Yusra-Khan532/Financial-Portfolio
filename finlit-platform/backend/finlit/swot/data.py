"""The inputs of the portfolio summary (task #551), read from the member's own holdings and FinLit's stored data. Every query filters on the member's
id; nothing here writes. Missing data stays None (the metrics say why); nothing is estimated.

  mf_inputs(app, user_id)   the member's mutual funds (open lots, first in, first out, every platform), each with its NAV, category ranks, costs,
                            falls, age, size, exit load, asset split, look-through holdings (stocks, sectors, sizes), benchmark closes and score history
  eq_inputs(app, user_id)   the member's shares (user_state.portfolio, open lots first in, first out), each with price, ratios, sector medians, results,
                            ownership, beta, traded value and results date; plus the Nifty 500's sector weights and the Nifty 50's profit growth
  fingerprint(app, user_id) a short hash of what the summary depends on (holdings, NAV date, the day), for the cache key

Information only, not investment advice.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
from calendar import monthrange
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple

log = logging.getLogger("finlit.swot")

N500_KEY = "swot:n500w:v1"
NIFTY_GROWTH_KEY = "swot:n50g:v1"
DAY = 24 * 3600



def quarter_end_iso(v: Any) -> Optional[str]:
    """A shareholding date as an ISO day (task #616 rework, 11 Dec 2026). The ownership store keeps the filing's quarter label ("Sep 2026"), which
    the summary read as an ISO date: date.fromisoformat("Sep 2026") failed and GET /api/me/portfolio-summary answered 500 for every member holding
    a company with a high or rising pledge. "Sep 2026" -> "2026-09-30"; an ISO day stays; anything unreadable is None (the line then says why)."""
    if v is None:
        return None
    s = str(v).strip()
    try:
        return date.fromisoformat(s[:10]).isoformat()
    except ValueError:
        pass
    from ..holdings_screen import quarter_key
    k = quarter_key(s)
    if not k:
        return None
    y, mo = k
    return date(y, mo, monthrange(y, mo)[1]).isoformat()

def _f(v: Any) -> Optional[float]:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x else None


def _iso(d: Any) -> Optional[str]:
    if d is None:
        return None
    return d.isoformat() if hasattr(d, "isoformat") else str(d)[:10]


def _ymd_num(v: Any) -> Optional[str]:
    """20260930.0 (the screener's number form of a date) -> '2026-09-30'."""
    if isinstance(v, str) and re.match(r"^\d{4}-\d{2}-\d{2}", v):
        return v[:10]
    x = _f(v)
    if x is None:
        return None
    s = str(int(x))
    return f"{s[:4]}-{s[4:6]}-{s[6:8]}" if len(s) == 8 else None


def median(xs: List[float]) -> Optional[float]:
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def pctile(x: float, xs: List[float]) -> Optional[float]:
    """Where x sits among xs, 0 (lowest) to 100 (highest); needs 4 peers."""
    xs = [v for v in xs if v is not None]
    if len(xs) < 4:
        return None
    below = sum(1 for v in xs if v < x)
    same = sum(1 for v in xs if v == x)
    return (below + max(same - 1, 0) / 2) / (len(xs) - 1) * 100 if len(xs) > 1 else None


# ============================================================================================== the day and the cache key

def today() -> date:
    from ..calendars import today_ist
    return today_ist()


async def fingerprint(app, user_id: str) -> str:
    """Changes when the member's holdings change, when a new NAV day is in use, and every day (prices, results and fund files move daily)."""
    from ..mfscreen.spec import NAV_IN_USE
    async with app.state.store.pool.acquire() as conn:
        mf = await conn.fetch("SELECT h.code, l.units, l.invested, l.bought_on, l.pf, l.side FROM mf_holdings h LEFT JOIN mf_holding_lots l ON l.holding_id = h.id "
                              "WHERE h.user_id = $1 ORDER BY h.code, l.bought_on NULLS LAST, l.id", user_id)
        pf = await conn.fetchval("SELECT portfolio FROM user_state WHERE user_id = $1", user_id)
        nav = await conn.fetchval(f"SELECT {NAV_IN_USE}")  # nosec B608 - a fixed SQL constant
    h = hashlib.sha256()
    h.update(json.dumps([[str(v) for v in r.values()] for r in mf]).encode())
    h.update((pf if isinstance(pf, str) else json.dumps(pf or {}, sort_keys=True, default=str)).encode())
    h.update(f"{_iso(nav)}|{today().isoformat()}".encode())
    return h.hexdigest()[:20]


async def counts(app, user_id: str) -> Dict[str, int]:
    """How many funds (with units still held) and shares (with a quantity) the member keeps: decides which views the summary card offers."""
    from ..mfportfolio.api import holdings_of
    async with app.state.store.pool.acquire() as conn:
        held = await holdings_of(conn, user_id)
        raw = await conn.fetchval("SELECT portfolio FROM user_state WHERE user_id = $1", user_id)
    state = (json.loads(raw) if isinstance(raw, str) else raw) or {}
    nf = len({h["code"] for h in held if any(l.get("units") is not None and float(l["units"]) > 0 for l in h["lots"])})
    return {"mf": nf, "eq": len(open_lots(state.get("holdings") or []))}


# ============================================================================================== index data

async def index_series(app, code: str, years: int = 5) -> Optional[Dict[str, List[Any]]]:
    """An index's daily closes, {d: [ordinal], c: [close]}, from the site's saved copy (indices._cached)."""
    from .. import indices
    try:
        raw = await indices._cached(app, f"idx:px:{code}", 6 * 3600, lambda: indices._fetch_levels(app, code))
    except Exception as e:
        log.info("swot: index %s not read: %s", code, type(e).__name__)
        return None
    rows = indices.shape_levels(raw, years)["rows"] if raw else []
    if not rows:
        return None
    return {"d": [date.fromisoformat(r["d"]).toordinal() for r in rows], "c": [float(r["c"]) for r in rows]}


async def _cached_json(redis, key: str, ttl: int, make):
    try:
        hit = await redis.get(key)
        if hit:
            return json.loads(hit)
    except Exception:
        hit = None
    val = await make()
    if val:
        try:
            await redis.set(key, json.dumps(val), ex=ttl)
        except Exception:
            pass
    return val


async def n500_weights(app) -> Dict[str, Any]:
    """Each NSE macro sector's share of the Nifty 500 by market value, from the index's members on file (FinLit's figure; the index itself weighs by
    free float). {"weights": {sector: %}, "asOf": date}."""
    async def make():
        async with app.state.store.pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT cc.macro_sector AS sector, sum(COALESCE(NULLIF(l.market_cap, 0), x.market_cap))::float8 AS mc
                   FROM index_members m JOIN company_classification cc ON cc.symbol = m.symbol
                   LEFT JOIN listing_quotes l ON l.symbol = m.symbol
                   LEFT JOIN LATERAL (SELECT market_cap FROM scores WHERE symbol = m.symbol AND market_cap IS NOT NULL ORDER BY updated_at DESC LIMIT 1) x ON true
                   WHERE m.index_code = 'NIFTY500' AND cc.macro_sector IS NOT NULL GROUP BY cc.macro_sector""")
        tot = sum(r["mc"] or 0 for r in rows)
        if not tot:
            return None
        return {"weights": {r["sector"]: round((r["mc"] or 0) / tot * 100, 2) for r in rows if r["mc"]}, "asOf": today().isoformat()}
    return await _cached_json(app.state.store.redis, N500_KEY, DAY, make) or {"weights": {}, "asOf": None}


async def nifty_profit_growth(app) -> Optional[float]:
    """The Nifty 50 companies' latest-quarter profit against the same quarter a year earlier, added up (FinLit's stored quarterly results)."""
    async def make():
        async with app.state.store.pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT DISTINCT ON (s.symbol) (s.metrics->>'q_net_profit')::float8 AS np, (s.metrics->>'q_profit_yoy')::float8 AS yoy
                   FROM index_members m JOIN scores s ON s.symbol = m.symbol AND s.model = 'v1'
                   WHERE m.index_code = 'NIFTY50' ORDER BY s.symbol, (s.statement = 'consolidated') DESC, s.updated_at DESC""")
        now = ago = 0.0
        n = 0
        for r in rows:
            if r["np"] is None or r["yoy"] is None or r["yoy"] <= -100:
                continue
            now += r["np"]
            ago += r["np"] / (1 + r["yoy"] / 100)
            n += 1
        if n < 25 or ago <= 0:
            return None
        return {"g": round((now / ago - 1) * 100, 2)}
    v = await _cached_json(app.state.store.redis, NIFTY_GROWTH_KEY, DAY, make)
    return v.get("g") if v else None


# ============================================================================================== mutual funds

async def mf_inputs(app, user_id: str, goal: Dict[str, Any]) -> Dict[str, Any]:
    from .. import mf, portfolios
    from ..mfportfolio import bench
    from ..mfportfolio.api import SCHEME_COLS, company_names, holdings_of, size_ranks
    from ..mfportfolio.risk import short_name
    from ..mfscreen.spec import NAV_IN_USE
    store = app.state.store
    async with store.pool.acquire() as conn:
        held = await holdings_of(conn, user_id)
        nav_day = await conn.fetchval(f"SELECT {NAV_IN_USE}")  # nosec B608 - a fixed SQL constant
        by: Dict[int, List[Dict[str, Any]]] = {}
        for h in held:
            for l in h["lots"]:
                if l.get("units") is not None and float(l["units"]) > 0:
                    by.setdefault(h["code"], []).append({"units": float(l["units"]), "invested": _f(l.get("invested")), "date": _iso(l.get("bought_on"))})
        codes = sorted(by)
        if not codes:
            return {"today": today().isoformat(), "goal": goal, "funds": [], "asOf": {"nav": _iso(nav_day)}, "n500": {}}
        schemes = {r["code"]: dict(r) for r in await conn.fetch(f"SELECT {SCHEME_COLS}, option_label FROM mf_schemes WHERE code = ANY($1::int[])", codes)}  # nosec B608 - fixed column list
        # the same fund's Growth option of the same plan carries the category figures (an IDCW option has no steady NAV line)
        grow: Dict[int, int] = {}
        for c, s in schemes.items():
            if s.get("option_class") == "Growth":
                grow[c] = c
            elif s.get("family"):
                g = await conn.fetchval("SELECT code FROM mf_schemes WHERE family = $1 AND plan = $2 AND option_class = 'Growth' AND active ORDER BY code LIMIT 1",
                                        s["family"], s["plan"])
                if g:
                    grow[c] = g
        gcodes = sorted(set(grow.values()))
        gs = {r["code"]: dict(r) for r in await conn.fetch(f"SELECT {SCHEME_COLS} FROM mf_schemes WHERE code = ANY($1::int[])", gcodes)} if gcodes else {}  # nosec B608
        screen = {r["x_code"]: dict(r) for r in await conn.fetch(
            "SELECT x_code, x_run, x_launch, x_age, x_rk3, x_rn3, x_rk5, x_rn5, x_consist, x_exit_pct, x_exit_days, x_eq_pct, x_debt_pct, x_cash_pct, x_other_pct, x_port_asof "
            "FROM mf_screen WHERE x_code = ANY($1::int[])", gcodes)} if gcodes else {}
        cats = sorted({s["category"] for s in schemes.values() if s.get("category")})
        peers = await conn.fetch("SELECT category, plan, ter::float8 AS ter, mdd3y_m::float8 AS fall FROM mf_schemes WHERE active AND option_class = 'Growth' AND category = ANY($1::text[])",
                                 cats) if cats else []
        fams = sorted({s["family"] for s in schemes.values() if s.get("family") and s.get("plan") == "Regular"})
        direct_ter = {r["family"]: _f(r["ter"]) for r in await conn.fetch(
            "SELECT DISTINCT ON (family) family, ter FROM mf_schemes WHERE family = ANY($1::text[]) AND plan = 'Direct' AND option_class = 'Growth' AND active AND ter IS NOT NULL "
            "ORDER BY family, code", fams)} if fams else {}
        hist = await conn.fetch(
            """SELECT h.code, h.final, h.run_date FROM mf_score_history h WHERE h.key = ANY($1::text[]) AND h.run_date >= $2 AND h.final IS NOT NULL
               ORDER BY h.code, h.run_date""", [f"mf:{c}" for c in gcodes], today() - timedelta(days=190)) if gcodes else []
    # category medians (same category and plan; Direct medians for the cost check)
    ters: Dict[Tuple[str, str], List[float]] = {}
    falls: Dict[Tuple[str, str], List[float]] = {}
    for r in peers:
        if r["ter"] is not None:
            ters.setdefault((r["category"], r["plan"]), []).append(r["ter"])
        if r["fall"] is not None:
            falls.setdefault((r["category"], r["plan"]), []).append(abs(r["fall"]))
    score_hist: Dict[int, List[Tuple[date, float]]] = {}
    for r in hist:
        score_hist.setdefault(r["code"], []).append((r["run_date"], float(r["final"])))
    # look-through files
    ports = {}
    for c in codes:
        g = grow.get(c, c)
        try:
            ports[c] = await portfolios.get_portfolio(store.pool, c) or (await portfolios.get_portfolio(store.pool, g) if g != c else None)
        except Exception as e:
            log.info("swot: portfolio file of %s not read: %s", c, type(e).__name__)
            ports[c] = None
    isins = sorted({h["isin"] for p in ports.values() if p for h in p.get("holdings") or [] if h.get("isin") and h.get("assetClass") == "equity"})
    async with store.pool.acquire() as conn:
        sizes = await size_ranks(conn, isins) if isins else {}
        names = await company_names(conn, isins) if isins else {}
    n500 = await n500_weights(app)
    series_cache: Dict[str, Optional[Dict[str, List[Any]]]] = {}
    funds = []
    hold_dates = []
    for c in codes:
        s = schemes.get(c)
        if s is None:
            continue
        g = grow.get(c)
        gsch = gs.get(g) or {}
        sc = screen.get(g) or {}
        tab, key, label = mf.classify(s["category"]) if s.get("category") else ("other", "other", "")
        port = ports.get(c) or {}
        split = (port.get("summary") or {}).get("assetSplit")
        if not split and sc.get("x_eq_pct") is not None:
            split = {"equity": sc["x_eq_pct"], "debt": sc.get("x_debt_pct") or 0, "cash": sc.get("x_cash_pct") or 0, "other": sc.get("x_other_pct") or 0}
        if not split and tab == "debt":
            split = {"equity": 0.0, "debt": 100.0, "cash": 0.0, "other": 0.0}     # SEBI: a debt fund holds no shares
        look = []
        for h in port.get("holdings") or []:
            if not h.get("pct"):
                continue
            isin = (h.get("isin") or "").upper()
            look.append({"key": h.get("stockSymbol") or isin or h.get("name"), "name": names.get(isin) or h.get("name"), "symbol": h.get("stockSymbol"),
                         "pct": float(h["pct"]), "assetClass": h.get("assetClass"), "macro": h.get("macroSector"), "size": sizes.get(h.get("isin") or "")})
        if port.get("asOf"):
            hold_dates.append(port["asOf"])
        b = bench.benchmark_for(tab, key, s["name"] or "", split)
        bseries, bwhy = None, None
        legs = [l for l in b["legs"] if l[0] not in ("DEBT", "GOLD")]
        if not b["compared"]:
            bwhy = b["why"]
        elif len(b["legs"]) != 1 or b.get("standIn"):
            bwhy = "Its benchmark is a blend or a stand-in on FinLit, so the fund is not set against a single index here."
        else:
            code = legs[0][0]
            if code not in series_cache:
                series_cache[code] = await index_series(app, code)
            bseries = series_cache[code]
            bwhy = None if bseries else "The index's closes are not available right now."
        nav = _f(s.get("nav"))
        units = sum(l["units"] for l in by[c])
        ter = _f(s.get("ter"))
        plan = s.get("plan")
        same = ters.get((s.get("category"), plan)) or []
        dmed = median(ters.get((s.get("category"), "Direct")) or [])
        hist_c = score_hist.get(g) or []
        drop = None
        if len(hist_c) >= 2:
            first, last = hist_c[0], hist_c[-1]
            if first[1] - last[1] > 0:
                drop = {"from": round(first[1], 1), "to": round(last[1], 1), "since": first[0].isoformat(), "at": last[0].isoformat()}
        age = _f(sc.get("x_age"))
        rk3 = {"rank": sc["x_rk3"], "of": sc["x_rn3"]} if sc.get("x_rk3") and sc.get("x_rn3") else None
        rk5 = {"rank": sc["x_rk5"], "of": sc["x_rn5"]} if sc.get("x_rk5") and sc.get("x_rn5") else None
        fall = _f(gsch.get("mdd3y_m"))
        tr = bench.tracked_index(s["name"]) if key == "index-funds" else None
        funds.append({
            "code": c, "name": short_name(s["name"] or ""), "full": s["name"], "amc": s.get("amc"), "plan": plan,
            "option": s.get("option_label") or s.get("option_class"), "ckey": key, "tab": tab, "category": label,
            "value": units * nav if nav is not None else None, "invested": sum(l["invested"] for l in by[c] if l["invested"] is not None) or None,
            "nav": nav, "navDate": _iso(s.get("nav_date")), "lots": by[c],
            "r3y": _f(gsch.get("r3y")), "r5y": _f(gsch.get("r5y")), "retDate": _iso(gsch.get("metrics_date")),
            "rank3": rk3, "rank5": rk5, "winRate": _f(sc.get("x_consist")),
            "ter": ter, "terDate": _iso(s.get("ter_date")), "terMedian": median(same), "terMedianDirect": dmed,
            "terPctile": pctile(ter, same) if ter is not None else None, "directTer": direct_ter.get(s.get("family")) if plan == "Regular" else ter,
            "fall3y": fall, "fallMedian": median(falls.get((s.get("category"), plan)) or []),
            "ageMonths": age * 12 if age is not None else None, "launch": _iso(sc.get("x_launch")),
            "aumCr": _f(s.get("aum_lakh")) / 100 if _f(s.get("aum_lakh")) is not None else None, "aumAsOf": _iso(s.get("aum_asof")),
            "exitPct": _f(sc.get("x_exit_pct")), "exitDays": sc.get("x_exit_days"),
            "split": split, "look": look, "bench": {"index": b["name"], "series": bseries} if bseries else None, "benchWhy": bwhy,
            "scoreDrop": drop, "tracks": tr[1] if tr else None,
        })
    distinct_names(funds)
    ret_d = max((f["retDate"] for f in funds if f.get("retDate")), default=None)
    ter_d = max((f["terDate"] for f in funds if f.get("terDate")), default=None)
    screen_d = max((_iso(v.get("x_run")) for v in screen.values() if v.get("x_run")), default=None)
    return {"today": today().isoformat(), "goal": goal, "funds": funds, "n500": n500["weights"], "n500AsOf": n500["asOf"],
            "asOf": {"nav": _iso(nav_day), "returns": ret_d, "holdings": min(hold_dates) if hold_dates else None, "ter": ter_d, "screen": screen_d}}


def distinct_names(funds: List[Dict[str, Any]]) -> None:
    """Two holdings with the same short name (the Direct and Regular plans of one fund, or two options) are told apart by their plan, then their
    option, then their scheme code, so a sentence never reads "Alpha Bluechip and Alpha Bluechip"."""
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for f in funds:
        groups.setdefault(f["name"], []).append(f)
    for name, fs in groups.items():
        if len(fs) < 2:
            continue
        for key in ("plan", "option", "code"):
            vals = [str(f.get(key) or "") for f in fs]
            if all(vals) and len(set(vals)) == len(vals):
                break
        for f in fs:
            f["name"] = f"{name} ({f.get(key) or f.get('code')})"


# ============================================================================================== stocks

def open_lots(rows: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """user_state.portfolio rows -> what is left of each buy per share, first in, first out within each portfolio (frontend lib/ledger.ts, the same
    rule): buys and sales in date order (buys first on a date, a row without a date last); a sale larger than what was held then is left out."""
    groups: Dict[Tuple[str, str], List[Tuple[int, int, Dict[str, Any]]]] = {}
    for i, r in enumerate(rows):
        if not r.get("owned") or not r.get("qty") or float(r["qty"]) <= 0:
            continue
        k = (str(r.get("symbol") or "").upper(), r.get("pf") or "main")
        groups.setdefault(k, []).append((1 if r.get("side") == "sell" else 0, i, r))
    out: Dict[str, List[Dict[str, Any]]] = {}
    for (sym, _pf), evs in groups.items():
        evs.sort(key=lambda e: (e[2].get("date") or "9999-12-31", e[0], e[1]))
        open_: List[Dict[str, Any]] = []
        for side, _i, r in evs:
            q = float(r["qty"])
            if side == 0:
                p = _f(r.get("price"))
                open_.append({"qty": q, "price": p if p and p > 0 else None, "date": r.get("date")})
                continue
            held = sum(o["qty"] for o in open_)
            if q > held + 1e-9:
                continue
            while q > 1e-9 and open_:
                u = min(open_[0]["qty"], q)
                open_[0]["qty"] -= u
                q -= u
                if open_[0]["qty"] <= 1e-9:
                    open_.pop(0)
        if open_:
            out.setdefault(sym, []).extend(open_)
    return out


def weekly_beta(stock: Dict[str, Any], bench: Dict[int, float], end: int) -> Optional[float]:
    """Beta of weekly returns against the Nifty 50 over the last 2 years (at least 60 weeks in common)."""
    t, c = stock.get("t") or [], stock.get("c") or []
    pts = []
    for ti, ci in zip(t, c):
        try:
            d = date.fromisoformat(str(ti)[:10]).toordinal()
        except ValueError:
            continue
        if d >= end - 730 and ci:
            pts.append((d, float(ci)))
    if len(pts) < 61:
        return None
    bd = sorted(bench)
    import bisect

    def bclose(d):
        i = bisect.bisect_right(bd, d) - 1
        return bench[bd[i]] if i >= 0 and d - bd[i] <= 5 else None
    xs, ys = [], []
    for (d0, c0), (d1, c1) in zip(pts, pts[1:]):
        b0, b1 = bclose(d0), bclose(d1)
        if b0 and b1 and c0 > 0:
            ys.append(c1 / c0 - 1)
            xs.append(b1 / b0 - 1)
    if len(xs) < 60:
        return None
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    var = sum((x - mx) ** 2 for x in xs)
    if var <= 0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / var


_PLEDGE_AGO = re.compile(r"from ([\d.]+)% a year ago")


async def eq_inputs(app, user_id: str, goal: Dict[str, Any]) -> Dict[str, Any]:
    from ..diversification import api as div
    from ..myinvest.api import _quotes
    from ..sizes import size_of
    store = app.state.store
    async with store.pool.acquire() as conn:
        raw = await conn.fetchval("SELECT portfolio FROM user_state WHERE user_id = $1", user_id)
    state = (json.loads(raw) if isinstance(raw, str) else raw) or {}
    lots = open_lots(state.get("holdings") or [])
    symbols = sorted(lots)
    base = {"today": today().isoformat(), "goal": goal, "stocks": [], "asOf": {}, "n500": {}, "niftyProfitGrowth": None, "n500Series": None}
    if not symbols:
        return base
    facts = {f["symbol"]: f for f in await store.diversification_facts(symbols)}
    classes = await store.classifications(symbols)
    quotes = await _quotes(store, symbols)
    on_finlit = await _roce_on_finlit(store)   # one ROCE basis for the company and its sector median: the screener's (screener/data.py)
    async with store.pool.acquire() as conn:
        rows = {r["symbol"]: r for r in await conn.fetch(
            """SELECT DISTINCT ON (symbol) symbol, name, metrics, updated_at FROM scores WHERE model = 'v1' AND symbol = ANY($1::text[])
               ORDER BY symbol, (statement = 'consolidated') DESC, updated_at DESC""", symbols)}
        secs = sorted({(classes.get(s) or {}).get("macro_sector") for s in symbols} - {None})
        meds = {r["sector"]: r for r in await conn.fetch(
            """SELECT cc.macro_sector AS sector,
                      percentile_cont(0.5) WITHIN GROUP (ORDER BY (s.metrics->>'roe_3y')::float8) AS roe,
                      percentile_cont(0.5) WITHIN GROUP (ORDER BY (CASE WHEN $2::boolean
                          THEN (CASE WHEN (s.metrics->>'roce_finlit')::float8 = 1 THEN (s.metrics->>'roce_3y')::float8 END)
                          ELSE COALESCE((s.metrics->>'roce_3y_provider')::float8, CASE WHEN (s.metrics->>'roce_finlit')::float8 = 1 THEN NULL
                                        ELSE (s.metrics->>'roce_3y')::float8 END) END)) AS roce,
                      percentile_cont(0.5) WITHIN GROUP (ORDER BY (s.metrics->>'ret_1y_total')::float8) AS ret1y,
                      count(*) AS n
               FROM scores s JOIN company_classification cc ON cc.symbol = s.symbol
               WHERE s.model = 'v1' AND s.statement = 'consolidated' AND cc.macro_sector = ANY($1::text[]) GROUP BY cc.macro_sector""", secs, on_finlit)} if secs else {}
        own = {r["symbol"]: r for r in await conn.fetch(
            "SELECT DISTINCT ON (symbol) symbol, as_of, body FROM ownership_insights WHERE symbol = ANY($1::text[]) ORDER BY symbol, (statement = 'consolidated') DESC",
            symbols)}
        res = {r["symbol"]: r["d"] for r in await conn.fetch(
            "SELECT symbol, min(item_date) AS d FROM feed_items WHERE kind = 'result' AND symbol = ANY($1::text[]) AND item_date BETWEEN $2 AND $3 GROUP BY symbol",
            symbols, today(), today() + timedelta(days=30))}
    prices = await div._prices(app, symbols)
    n50 = await div._index(app) or []
    bench = {date.fromisoformat(r["d"]).toordinal(): float(r["c"]) for r in n50}
    end = max(bench) if bench else today().toordinal()
    n500, growth, n500s = await asyncio.gather(n500_weights(app), nifty_profit_growth(app), index_series(app, "NIF500"))
    stocks = []
    price_dates, res_dates, own_dates = [], [], []
    for sym in symbols:
        f = facts.get(sym) or {}
        q = quotes.get(sym) or {}
        mrow = rows.get(sym)
        m = mrow["metrics"] if mrow else None
        m = (json.loads(m) if isinstance(m, str) else m) or {}
        cls = classes.get(sym) or {}
        sector = cls.get("macro_sector")
        md = meds.get(sector) if sector else None
        price = _f(q.get("price"))
        if price is None and prices.get(sym, {}).get("c"):
            price = float(prices[sym]["c"][-1])
        qty = sum(l["qty"] for l in lots[sym])
        mcap = _f(f.get("mcap"))
        pledge, rise, p_asof, body = None, False, None, None
        if sym in own:
            body = own[sym]["body"]
            body = json.loads(body) if isinstance(body, str) else body
            pledge = _f(((body or {}).get("facts") or {}).get("promoter_pledged_pct"))
            p_asof = quarter_end_iso((body or {}).get("as_of") or own[sym]["as_of"])
            for sg in (body or {}).get("signals") or []:
                if sg.get("id") == "P7":
                    mm = _PLEDGE_AGO.search(sg.get("text") or "")
                    rise = bool(mm and pledge is not None and pledge > float(mm.group(1)))
        if q.get("asOf"):
            price_dates.append(str(q["asOf"])[:10])
        qp = _ymd_num(m.get("q_period_end"))
        if qp:
            res_dates.append(qp)
        if p_asof:
            own_dates.append(str(p_asof)[:10])
        avgvol = _f(m.get("avg_volume_20d"))
        stocks.append({
            "symbol": sym, "name": f.get("name") or (mrow["name"] if mrow else None) or sym, "sector": sector, "size": size_of(mcap) if mcap else None,
            "qty": qty, "price": price, "priceAsOf": str(q.get("asOf"))[:10] if q.get("asOf") else None,
            "value": qty * price if price is not None else None, "invested": None, "lots": lots[sym],
            "roe3": _f(m.get("roe_3y")), "roce3": _roce3(m, on_finlit), "sectorRoe": _f(md["roe"]) if md and md["n"] >= 5 else None,
            "sectorRoce": _f(md["roce"]) if md and md["n"] >= 5 else None, "de": _f(m.get("debt_to_equity")), "ic": _f(m.get("interest_coverage")),
            "isBank": bool(_f(m.get("is_bank"))), "cfoPat": _f(m.get("cfo_to_pat")), "qUp": _f(m.get("q_profit_up")), "qPeriod": qp,
            "qProfitYoy": _f(m.get("q_profit_yoy")), "ttmProfit": _f(m.get("ttm_net_profit")), "pe": _f(m.get("pe")), "peMedian": _f(m.get("pe_median_5y")),
            "ret1y": _f(m.get("ret_1y_total")), "sectorRet1y": _f(md["ret1y"]) if md and md["n"] >= 5 else None, "divTtm": _f(m.get("div_ttm")),
            "beta": weekly_beta(prices.get(sym) or {}, bench, end) if bench else None, "pledge": pledge, "pledgeRise": rise, "pledgeAsOf": str(p_asof)[:10] if p_asof else None,
            "promoterChg": _f(m.get("own_promoters_chg_1y")), "avgTraded": avgvol * price if avgvol and price else None,
            "resultsDate": _iso(res.get(sym)), "mcapCr": mcap,
        })
    base.update(stocks=stocks, n500=n500["weights"], niftyProfitGrowth=growth, n500Series=n500s,
                asOf={"price": max(price_dates) if price_dates else None, "results": max(res_dates) if res_dates else None,
                      "ownership": max(own_dates) if own_dates else None})
    return base


def _roce3(m: Dict[str, Any], on_finlit: bool) -> Optional[float]:
    """The company's 3-year ROCE on the screener's one basis (27 Dec 2026): FinLit's own once the column has switched, the provider's before."""
    fin = _f(m.get("roce_finlit")) == 1.0
    if on_finlit:
        return _f(m.get("roce_3y")) if fin else None
    return _f(m.get("roce_3y_provider")) if fin else _f(m.get("roce_3y"))


async def _roce_on_finlit(store) -> bool:
    try:
        from ..screener import data as screener_data
        return (await screener_data.get_table(store)).roce_basis == "finlit"
    except Exception:   # the table could not be read: the provider's basis, as before the change-over
        return False
