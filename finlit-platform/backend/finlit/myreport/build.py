"""My investments report: one answer from the member's own saved lists (task #957).

  load(app, user_id, view, gold)  reads everything once, for all holdings together. No call per holding to a provider and none while a member waits:
                                  only stored prices, NAVs, files, scores and the saved copies of the index histories.
  assemble(d)                     the sums (plain Python, run in a worker thread): the blocks top, fix, full, own, did, tax, strong, price, risk, funds,
                                  month, all, dates. A block that fails is {"error": ...} and the others still come; a block the plan does not have is absent.

A figure another portfolio page shows is that page's own answer: myinvest.api.compute (what is held, look-through, sectors, sizes, moves with the index),
portfolio_page (the portfolio score and diversification), etfportfolio.calc (overlap), the leadership labels and the Prism ratings. Shares are valued at the
exchange's official close (`price_day`), so the report agrees with a broker's statement and not with the price of the moment.

view: "all" (shares, funds and ETFs), "eq" (shares) or "fd" (funds and ETFs). Describes what is held; never advice. Holdings are never logged.
"""
from __future__ import annotations

import asyncio
import logging
import math
import statistics
import weakref
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from . import against as ag
from . import sentences as say

log = logging.getLogger("finlit.myreport")
IST = timezone(timedelta(hours=5, minutes=30))
VERSION = 1                 # the shape of the answer; a stored copy keeps its own (copies.py)
VIEWS = ("all", "eq", "fd")
MIN_HOLDINGS = 5
MIN_COMPANIES = 50          # as candles.newest_session: a day with fewer companies is not a session
CANDLE_DAYS = 100           # enough for 60 trading days of traded value and a month back
TRADED_DAYS = 60
INSIDE_NAMES = 60           # companies held only through funds whose filings are read
FILINGS = 60
WRONG_PRICE = 5             # a buy price this many times off today's price is asked about
ERROR = "This part could not be worked out just now. The rest of the report is complete."
SIZES = ("Large", "Mid", "Small", "Micro")
PILLARS = ("prism_fundamental", "prism_valuation", "prism_quality", "prism_risk")
MAIN_KIND = {"order": 0, "mna": 1, "management": 2, "fundraise": 3}
KIND_WORDS = {"shares": "shares", "funds": "mutual funds", "etfs": "ETFs"}


def r(v: Optional[float], d: Optional[int] = None) -> Optional[float]:
    """A figure as the answer carries it. Small ones, percentages among them, keep four decimals: the page rounds them once more, and 19.348 cut to 19.35
    would read 19.4% beside a sentence that says 19.3%."""
    return None if v is None or not math.isfinite(v) else round(float(v), (2 if abs(v) >= 1000 else 4) if d is None else d)


def total(xs: Sequence[Optional[float]]) -> float:
    return sum(x for x in xs if x is not None)


def short(name: Optional[str], code: str = "") -> str:
    from ..seo import short_name
    return short_name(name or code) if name or code else ""


def whole(v: float) -> int:
    """The whole number the page prints (a half goes up)."""
    return math.floor(v + 0.5)


def band(score: float) -> str:
    """The word of a score out of 100, from the number that is printed."""
    n = whole(score)
    return "Strong" if n >= 80 else "Healthy" if n >= 65 else "Average" if n >= 50 else "Weak" if n >= 35 else "Poor"


def trend(v: float) -> str:
    return "up" if whole(v) >= 20 else "down" if whole(v) <= -20 else "sideways"


# ------------------------------------------------------------------------------------------------ what is read

async def price_day(store, upto: Optional[date] = None) -> Tuple[Optional[date], Optional[date]]:
    """(the newest day whose official closes are complete, the session before it), on or before `upto` when given (the month-end copy). Complete: eod-candles has loaded both exchanges' files for it
    (eod_bhav.DONE_KEY). The newest day without that mark is taken only once a later day began, so a half-loaded evening is never read."""
    from ..eod_bhav import DONE_KEY
    today = datetime.now(IST).date()
    async with store.pool.acquire() as conn:
        days = [x["day"] for x in await conn.fetch("SELECT day FROM daily_candles WHERE day BETWEEN $2 AND $3 GROUP BY day HAVING count(*) >= $1 ORDER BY day DESC LIMIT 4", MIN_COMPANIES,
                                                    (upto or today) - timedelta(days=20), upto or today)]
    for i, d in enumerate(days):
        try:
            done = all([await store.redis.get(DONE_KEY.format(day=d.isoformat(), exch=x)) for x in ("NSE", "BSE")])
        except Exception:
            done = False
        if done or i > 0 or d < today:
            return d, days[i + 1] if i + 1 < len(days) else None
    return None, None


async def closes(conn, symbols: List[str], day: date) -> Dict[str, Dict[str, Any]]:
    """{symbol: {price, day, prev, month, monthDay, traded, exch, gap}} from the official daily candles up to `day`, in one read. `prev` the close
    before, `month` the close of the last trading day one calendar month back, `traded` rupees traded a day on NSE over 60 sessions. `gap`: a one-day fall
    of over 40% in the stretch that no recorded split or bonus explains, so no change across it is shown."""
    from .. import candles
    rows = await conn.fetch("SELECT symbol, day, close, volume, exch FROM daily_candles WHERE symbol = ANY($1::text[]) AND day BETWEEN $2 AND $3 ORDER BY symbol, day",
                            symbols, day - timedelta(days=CANDLE_DAYS), day)
    by: Dict[str, List[dict]] = {}
    for x in rows:
        by.setdefault(x["symbol"], []).append(dict(x))
    back = month_back(day)
    out = {}
    for s, rs_ in by.items():
        rs_ = candles.adjust_rows(s, rs_)
        last = rs_[-1]
        if (day - last["day"]).days > 10 or not last["close"]:
            continue
        jump = [i for i in range(1, len(rs_)) if rs_[i - 1]["close"] and rs_[i]["close"] / rs_[i - 1]["close"] < candles.FALL_FLAG]
        jump_day = rs_[jump[-1]]["day"] if jump else None
        m = next((x for x in reversed(rs_) if x["day"] <= back), None)
        prev = rs_[-2] if len(rs_) > 1 else None
        nse = [x["close"] * x["volume"] for x in rs_ if x["exch"] == "NSE" and x["volume"] is not None][-TRADED_DAYS:]
        out[s] = {"price": float(last["close"]), "day": last["day"], "prev": float(prev["close"]) if prev and (jump_day is None or prev["day"] >= jump_day) else None,
                  "month": float(m["close"]) if m and (jump_day is None or m["day"] >= jump_day) else None, "monthDay": m["day"] if m else None,
                  "traded": sum(nse) / len(nse) if len(nse) >= 5 else None, "gap": jump_day is not None}
    return out


def month_back(d: date) -> date:
    """The same day one calendar month before (31 March: the last day of February)."""
    y, m = (d.year, d.month - 1) if d.month > 1 else (d.year - 1, 12)
    for k in range(4):
        try:
            return date(y, m, d.day - k)
        except ValueError:
            continue
    return d - timedelta(days=30)


async def index_growth(app, code: str) -> Optional[float]:
    """An index's companies' net profit in their last full year against the year before, added up: the same rule as the member's own list, so the two are
    alike (the portfolio summary's figure is one quarter against its year-ago quarter). Kept a day; the same for everyone."""
    from ..swot.data import DAY, _cached_json

    async def make():
        async with app.state.store.pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT DISTINCT ON (s.symbol) s.metrics->>'net_profit' AS np, s.metrics->>'profit_growth' AS g
                   FROM index_members m JOIN scores s ON s.symbol = m.symbol AND s.model = 'v1'
                   WHERE m.index_code = $1 ORDER BY s.symbol, (s.statement = 'consolidated') DESC, s.updated_at DESC""", code)
        now = ago = 0.0
        n = 0
        for x in rows:
            p = profit_pair(x["np"], x["g"])
            if p:
                now, ago, n = now + p[1], ago + p[0], n + 1
        return {"g": round((now / ago - 1) * 100, 2)} if n >= max(25, len(rows) // 2) and ago > 0 else None
    v = await _cached_json(app.state.store.redis, f"myreport:growth:{code}:v1", DAY, make)
    return v.get("g") if v else None


def _num(v: Any) -> Optional[float]:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def profit_pair(np_: Any, growth: Any) -> Optional[Tuple[float, float]]:
    """(net profit of the year before, of the last full year) in ₹ Cr from the stored profit and its growth; None when the year before had no profit
    (growth is then not defined)."""
    p, g = _num(np_), _num(growth)
    if p is None or g is None or g == -100 or p == 0:
        return None
    ago = p / (1 + g / 100)
    return (ago, p) if ago > 0 else None


async def index_value(app, code: str) -> Dict[str, Optional[float]]:
    """An index's latest P/E, P/B and dividend yield, from the site's saved history (indices.py)."""
    from .. import indices
    try:
        raw = await indices._cached(app, f"idx:val:{code}", 6 * 3600, lambda: indices._fetch_history(app, code))
        rows = indices.shape_history(raw, 1)["rows"] if raw else []
    except Exception as exc:
        log.info("report: valuation of %s not read: %s", code, type(exc).__name__)
        rows = []
    return {k: next((x[k] for x in reversed(rows) if x[k] is not None), None) for k in ("pe", "pb", "dy")}


async def holdings_rows(conn, user_id: str) -> List[Dict[str, Any]]:
    import json
    raw = await conn.fetchval("SELECT portfolio FROM user_state WHERE user_id = $1", user_id)
    state = (json.loads(raw) if isinstance(raw, (str, bytes)) else raw) or {}
    return [h for h in state.get("holdings") or [] if isinstance(h, dict)]


async def _safe(name: str, coro, default: Any) -> Any:
    try:
        return await coro
    except Exception as exc:              # one source down leaves its own part empty, never the report
        log.warning("report: %s not read: %s", name, type(exc).__name__)
        return default


async def load(app, user_id: str, view: str, gold: bool, upto: Optional[date] = None) -> Dict[str, Any]:
    """Everything the report reads for one member and one view. `upto`: the report as of that day (the month-end copy): the closes, the member's buys and
    sales and the tax year up to it."""
    import json
    from .. import prism_screen
    from ..diversification import api as div
    from ..myinvest import api as mi
    from ..myinvest import dividends as dv
    from ..portfolio_page import api as pp
    from ..swot.data import index_series
    store = app.state.store
    eq, fd = view != "fd", view != "eq"
    today = min(upto or date.max, datetime.now(IST).date())
    upto = today if upto else None
    day, before = await price_day(store, upto)
    async with store.pool.acquire() as conn:
        rows = await holdings_rows(conn, user_id) if eq else []
        if upto:
            rows = [x for x in rows if (ag.day_of(x.get("date")) or upto) <= upto]
        lots, sales = ag.walk(rows)
        # a share on the list with no quantity is counted, not valued
        named = {str(x.get("symbol") or "").upper() for x in rows if x.get("symbol")}
        had = {s for (s, _q) in ((str(x.get("symbol")).upper(), 0) for x in rows if x.get("owned") and ag.num(x.get("qty")))}
        no_qty = sorted(named - had)
        syms = sorted(lots)
        px = await closes(conn, syms, day) if syms and day else {}
    raw: Dict[str, Any] = {}
    body = mi.Body(shares=[mi.ShareIn(symbol=s, qty=sum(x["qty"] for x in lots[s])) for s in syms], mfPf=None if fd else "none", etfPf=None if fd else "none")
    inv = await mi.compute(app, user_id, body, gold, closes={s: (x["price"], x["day"].isoformat()) for s, x in px.items()}, keep=False, raw=raw)
    if fd and not gold and inv["funds"]:
        await _fund_scores(store, inv["funds"])
    fy = dv.fy_start(today)
    sold = sorted({x["symbol"] for x in sales})
    income = sorted(set(syms) | set(sold))
    n500, n50 = await asyncio.gather(_safe("Nifty 500", index_series(app, "NIF500"), None), _safe("Nifty 50", index_series(app, "NIF50"), None))
    out: Dict[str, Any] = {
        "view": view, "gold": gold, "today": today, "day": day, "before": before, "rows": rows, "lots": lots, "sales": sales, "noQty": no_qty, "px": px, "inv": inv, "raw": raw,
        "fy": fy, "n500": upto_day(n500, day), "n50": upto_day(n50, day),
        "metrics": {}, "cards": {}, "actions": {}, "names": {}, "score": None, "signals": [], "results": {}, "sectors": [], "values": {}, "growth": {}, "etf": {}, "mf": {}}
    async with store.pool.acquire() as conn:
        if income:
            for x in await conn.fetch("SELECT DISTINCT ON (symbol) symbol, name, metrics FROM scores WHERE model = 'v1' AND symbol = ANY($1::text[]) "
                                      "ORDER BY symbol, (statement = 'consolidated') DESC, updated_at DESC", income):
                m = x["metrics"]
                out["metrics"][x["symbol"]] = (json.loads(m) if isinstance(m, str) else m) or {}
                out["names"][x["symbol"]] = x["name"]
            for x in await conn.fetch("SELECT symbol, name FROM companies WHERE symbol = ANY($1::text[])", income):
                out["names"].setdefault(x["symbol"], x["name"])
        if fd and raw["funds"]:
            for x in await conn.fetch("SELECT code, amc, plan, r3y::float8 AS r3y, option_class FROM mf_schemes WHERE code = ANY($1::int[])", [f["code"] for f in raw["funds"]]):
                out["mf"][x["code"]] = dict(x)
        inside = [c for c in inv["companies"] if c["symbol"] and not c["abroad"] and c["direct"] <= 0][:INSIDE_NAMES] if fd else []
        out["inside"] = {c["symbol"]: c for c in inside}
        watch = syms + [c["symbol"] for c in inside]
        if watch and day:
            out["signals"] = [dict(x) for x in await conn.fetch(
                "SELECT symbol, item_date, event, title, link FROM discovery_signals WHERE symbol = ANY($1::text[]) AND item_date > $2 AND item_date <= $3 AND event = ANY($4::text[]) "
                "ORDER BY item_date DESC, symbol LIMIT 600", watch, month_back(day), day, list(SIGNAL_KINDS()))]
        if syms:
            out["results"] = {x["symbol"]: x["d"] for x in await conn.fetch(
                "SELECT symbol, min(item_date) AS d FROM feed_items WHERE kind = 'result' AND symbol = ANY($1::text[]) AND item_date > $2 AND item_date <= $3 GROUP BY symbol",
                syms, today, today + timedelta(days=45))}
    if fd and raw["etfs"]:
        from ..etfportfolio import api as ep
        by = await _safe("ETF figures", ep.etf_rows(app), {})
        from .. import etf as etfmod
        out["etf"] = {e["symbol"]: etfmod.row_view(by[e["symbol"]]) for e in raw["etfs"] if e["symbol"] in by}
    if eq and syms:
        if gold:
            out["cards"] = prism_screen.cards(await store.prism_cards(syms))
        sem = asyncio.Semaphore(16)

        async def acts(s: str):
            async with sem:
                return s, await _safe("company actions", dv.company_actions(app, s), None)
        out["actions"] = dict(await asyncio.gather(*(acts(s) for s in income)))
        out["values"] = dict(zip(("n50", "n500"), await asyncio.gather(index_value(app, "NIF50"), index_value(app, "NIF500"))))
        out["growth"] = dict(zip(("n50", "n500"), await asyncio.gather(_safe("Nifty 50 profits", index_growth(app, "NIFTY50"), None),
                                                                      _safe("Nifty 500 profits", index_growth(app, "NIFTY500"), None))))
        week = div.unfinished_week(div.now_ist())
        out["score"] = await _safe("portfolio score", _portfolio_score(pp, app, lots, week), None)
        out["sectors"] = await _safe("Sector Pulse", asyncio.to_thread(sector_changes, syms), []) if syms else []
    return out


async def _fund_scores(store, funds: List[Dict[str, Any]]) -> None:
    """The Mutual Fund Score and its parts belong to every plan with the funds (the MF portfolio page gives them to each); `compute` reads them for Gold only."""
    from ..mfportfolio.api import scores_for

    async def read() -> Dict[int, Dict[str, Any]]:
        async with store.pool.acquire() as conn:
            return await scores_for(conn, [f["code"] for f in funds])
    got = await _safe("Mutual Fund Scores", read(), {})
    for f in funds:
        s = got.get(f["code"]) or {}
        f.update(score=s.get("final"), label=s.get("label"), parts=s.get("parts"), scoreWhy=None if s.get("final") is not None else s.get("reason"))


def upto_day(index: Optional[Dict[str, List[Any]]], day: Optional[date]) -> Optional[ag.Series]:
    """The index's closes up to the report's day, so a day the shares do not have yet is never on one side only."""
    if not index or not index["d"]:
        return None
    n = ag.bisect.bisect_right(index["d"], day.toordinal()) if day else len(index["d"])
    return (index["d"][:n], index["c"][:n]) if n else None


def SIGNAL_KINDS() -> Tuple[str, ...]:
    from ..discovery.board import EVENTS
    return EVENTS


async def _portfolio_score(pp, app, lots: Dict[str, List[Dict[str, Any]]], week: str) -> Optional[Dict[str, Any]]:
    """The Equity portfolio page's own answer for these holdings: its score and its diversification by value. The total and its word are for every plan with
    shares (the pack's 01, "Who sees what"); the company scores behind it stay with Prism."""
    from .. import jsonx
    body, _ok = await pp._score_work(app, pp.ScoreIn(items=[{"symbol": s, "qty": sum(x["qty"] for x in ls)} for s, ls in lots.items()]), week)
    a = jsonx.loads(body)
    spread = (a.get("byValue") or {}).get("spread") or None
    return {"total": a.get("score"), "word": a.get("word"), "spread": spread}


def _rising_on(page: Any, day: Any) -> Optional[float]:
    """How many of every 100 of an industry's counted companies were rising on a day (Sector Pulse's own figure, from the industry's page)."""
    h = (page or {}).get("history") if isinstance(page, dict) else None
    if not isinstance(h, dict):
        return None
    return next((_num(v) for d, v in zip(h.get("dates") or [], h.get("above_20") or []) if str(d) == str(day)), None)


def sector_changes(symbols: Sequence[str]) -> List[Dict[str, Any]]:
    """The industries of the member's shares whose Sector Pulse word changed at the last weekly close, with how many of their companies are rising."""
    from .. import sector_data as sd
    from .. import sector_alerts as sa
    rel = sd.live_release()
    if rel is None:
        return []
    who: Dict[str, List[str]] = {}
    for s in symbols:
        for g in sa.groups_of(rel, "industries", [s]):
            who.setdefault(g, []).append(s)
    board = sd.read_json(rel / "sectors" / "_board.json")
    row = {x.get("slug"): x for x in (board or {}).get("rows") or [] if isinstance(x, dict)}
    half = {x["slug"]: _num(x.get("strength_pts")) for x in (sd.read_json(rel / "rotation" / "_map.json") or {}).get("rows") or [] if isinstance(x, dict) and x.get("slug")}
    half = {k: v for k, v in half.items() if v is not None}          # Sector Rotation's own six-month strength
    first = max(half, key=lambda k: half[k]) if half else None
    out = []
    for slug, mine in who.items():
        ev = next((e for e in sa.events(rel, "industries", slug) if e["kind"] == "state"), None)
        if ev:
            n = (row.get(slug) or {}).get("stocks_counted")
            up = _rising_on(sd.read_json(rel / "sectors" / f"{slug}.json"), ev["period"])
            out.append({"slug": slug, "name": sa.name_of(rel, "industries", slug), "from": ev["from"], "to": ev["to"], "week": ev["period"], "who": mine, "stocks": n,
                        "rising": round(up / 100 * n) if n and up is not None else None, "first": len(half) if slug == first else None})
    return out


# ------------------------------------------------------------------------------------------------ what is shown

class Report:
    """The figures several blocks share, worked out once from what load() read; each block is one method."""

    def __init__(self, d: Dict[str, Any]):
        self.d, self.view, self.gold = d, d["view"], d["gold"]
        self.eq, self.fd = self.view != "fd", self.view != "eq"
        self.inv, self.raw, self.today = d["inv"], d["raw"], d["today"]
        self.of = {"all": "everything", "eq": "your shares", "fd": "your money"}[self.view]
        self.day = d["day"] or max((date.fromisoformat(s["priceDate"]) for s in self.inv["shares"] + self.inv["etfs"] if s.get("priceDate")), default=self.today)
        self.end = self.day.toordinal()
        self.lots = d["lots"]
        self.price = {s["symbol"]: s["price"] for s in self.inv["shares"] if s["price"]}
        self.names = {s["symbol"]: short(s["name"], s["symbol"]) for s in self.inv["shares"]}
        for s, n in d["names"].items():
            self.names.setdefault(s, short(n, s))
        self.macro = {s["symbol"]: s["macro"] for s in self.inv["shares"]}
        self.industry = {s: (c or {}).get("industry") for s, c in (self.raw.get("classes") or {}).items()}
        self.shares = [self._share(s) for s in self.inv["shares"]]
        self.etfs = [self._etf(e) for e in self.inv["etfs"]]
        self.funds = [self._fund(f) for f in self.inv["funds"]]
        self.holdings = self.shares + self.etfs + self.funds
        self.value = total([h["v"] for h in self.holdings])
        self.n500, self.n50 = d["n500"], d["n50"]
        self.dated = ag.lots_for_twin(self.lots, self.price, self.n500, self.end) if self.n500 and self.lots else []
        self.cmp = ag.compare(self.dated, self.lots, self.end) if self.dated else None
        self.terms = ag.terms(self.lots, self.price, self.today)
        self.series = self._series()
        self.look = self._look()
        self.facts = self._facts()

    # ---- the rows
    def _share(self, s: Dict[str, Any]) -> Dict[str, Any]:
        sym = s["symbol"]
        c, m, card = self.d["px"].get(sym) or {}, self.d["metrics"].get(sym) or {}, self.d["cards"].get(sym) or {}
        ls = self.lots.get(sym) or []
        paid = sum(x["qty"] * x["price"] for x in ls) if ls and all(x["price"] for x in ls) else None
        v = s["qty"] * s["price"] if s["qty"] and s["price"] else None
        pair = profit_pair(m.get("net_profit"), m.get("profit_growth"))
        st, lt = card.get("prism_st_score"), card.get("prism_lt_score")
        pr = card.get("prism_final") if card.get("prism_label") and str(card.get("prism_label")).upper() != "NOT RATED" else None
        mcap = self._num_fact(sym, "mcap")
        return {"k": "Share", "s": sym, "n": self.names[sym], "z": s["size"], "mac": s["macro"], "ind": self.industry.get(sym), "q": s["qty"], "p": s["price"], "on": s["priceDate"],
                "close": bool(c), "v": v, "i": paid, "b": paid / s["qty"] if paid and s["qty"] else None, "g": v - paid if v is not None and paid else None,
                "prev": c.get("prev"), "m0": c.get("month"), "m1": (c["price"] / c["month"] - 1) * 100 if c.get("month") else None, "gap": c.get("gap"),
                "y1": s["chg1y"], "bh": _num(m.get("pct_from_high")), "pr": pr, "pil": [card.get(k) for k in PILLARS] if pr is not None else None, "st": st, "lt": lt,
                "lab": s["peer"] if s["peer"] in ("Leader", "In line", "Laggard") else None, "mc": mcap, "ttm": _num(m.get("ttm_net_profit")), "np": pair, "npYear": _num(m.get("net_profit")),
                "pe": _num(m.get("pe")), "pb": _num(m.get("pb")), "gr": _num(m.get("profit_growth")), "adv": c.get("traded"), "beta": s["beta"], "also": s.get("alsoIn")}

    def _num_fact(self, sym: str, key: str) -> Optional[float]:
        return _num(((self.raw.get("facts") or {}).get(sym) or {}).get(key))

    def _etf(self, e: Dict[str, Any]) -> Dict[str, Any]:
        x = self.d["etf"].get(e["symbol"]) or {}
        src = next((o for o in self.raw["etfs"] if o["symbol"] == e["symbol"]), {})
        v = e["qty"] * e["price"] if e["qty"] and e["price"] else None
        days, vals = src.get("days") or [], src.get("closes") or []
        m0 = ag.close_on((days, vals), month_back(self.day).toordinal())
        prev = vals[-2] if len(vals) > 1 and e.get("priceDate") and days[-1] == date.fromisoformat(e["priceDate"]).toordinal() else None
        kind = (src.get("category") or src.get("assetClass") or "").lower()
        ty = "Gold" if kind == "gold" else "Silver" if kind == "silver" else "Shares abroad" if kind == "international" else "Debt" if kind in ("debt", "liquid") else "Indian shares"
        paid = e.get("invested") or None
        return {"k": "ETF", "s": e["symbol"], "n": short(e["name"], e["symbol"]), "t": ty, "tr": e["tracks"], "q": e["qty"], "p": e["price"], "on": e["priceDate"], "v": v, "i": paid if v is not None else None,
                "b": paid / e["qty"] if paid and e["qty"] else None, "g": v - paid if v is not None and paid else None, "prev": prev, "m0": m0, "m1": (e["price"] / m0 - 1) * 100 if m0 and e["price"] else None,
                "y1": e["chg1y"], "y3": x.get("cagr3y"), "ter": e["ter"], "pv": None if ty == "Shares abroad" else e["premium"], "sw": x.get("vol1y"), "wf": x.get("mdd3y"),
                "adv": _num(x.get("avgTurnover")), "file": e["file"], "days": days, "vals": vals}

    def _fund(self, f: Dict[str, Any]) -> Dict[str, Any]:
        src = next((o for o in self.raw["funds"] if o["code"] == f["code"]), {})
        m = self.d["mf"].get(f["code"]) or {}
        v = f["units"] * f["nav"] if f["units"] and f["nav"] else None
        paid = f["invested"] if f["units"] else None
        days, vals = src.get("days") or [], src.get("closes") or []
        scale = f["nav"] / vals[-1] if vals and f["nav"] and m.get("option_class") == "Growth" else None      # an IDCW option's NAV falls with each payout
        m0 = ag.close_on((days, vals), month_back(self.day).toordinal()) if scale else None
        return {"k": "Fund", "c": f["code"], "n": f["short"], "h": " · ".join(x for x in (m.get("plan"), f["type"]) if x), "amc": m.get("amc"), "q": f["units"], "p": f["nav"], "on": f["navDate"], "v": v,
                "i": paid, "b": paid / f["units"] if paid else None, "g": v - paid if v is not None and paid else None, "prev": vals[-2] if scale and len(vals) > 1 else None,
                "m0": m0, "m1": (vals[-1] / m0 - 1) * 100 if m0 else None, "y1": f["chg1y"], "y3": _num(m.get("r3y")), "ter": f["ter"], "sc": f["score"], "pt": f["parts"], "why": f["scoreWhy"],
                "file": f["file"], "days": days, "vals": vals}

    # ---- series
    def _series(self) -> Dict[str, ag.Series]:
        """Each share's adjusted weekly closes (the portfolio pages' own), ended with the report day's close."""
        from ..myinvest.api import _days_closes
        out = {}
        for s in self.lots:
            days, vals = _days_closes((self.raw.get("prices") or {}).get(s))
            c = self.d["px"].get(s)
            keep = [i for i, x in enumerate(days) if x <= self.end]
            days, vals = [days[i] for i in keep], [vals[i] for i in keep]
            if c and (not days or c["day"].toordinal() > days[-1]):
                days, vals = days + [c["day"].toordinal()], vals + [c["price"]]
            if days:
                out[s] = (days, vals)
        return out

    def _look(self) -> Optional[Dict[str, Any]]:
        """Today's quantities at 52 weekly closes: each kind and everything, set to 100 a year ago, next to the two indices. A holding with under a year of
        prices is left out and named."""
        from ..mfportfolio import bench as mb
        if not self.n500:
            return None
        at = mb.fridays(min(self.end, self.n500[0][-1]))
        groups = {"sh": [(h, self.series.get(h["s"])) for h in self.shares], "etf": [(h, (h["days"], h["vals"])) for h in self.etfs], "mf": [(h, (h["days"], h["vals"])) for h in self.funds]}
        lines: Dict[str, List[Optional[float]]] = {}
        rows: Dict[str, List[Dict[str, Any]]] = {}
        out_names: List[str] = []
        for k, items in groups.items():
            sums = [0.0] * len(at)
            used = []
            for h, ser in items:
                if not h["q"] or not h["v"]:
                    continue
                w = mb.weekly(ser[0], ser[1], at) if ser and ser[0] else [None] * len(at)
                if w[0] is None or w[-1] is None or sum(1 for x in w if x is None) > 4:
                    out_names.append(h["n"])
                    continue
                last = w[0]
                units = h["v"] / ser[1][-1]                                 # a fund's Growth line, a share's adjusted closes: units on that footing
                filled = []
                for x in w:
                    last = x if x is not None else last
                    filled.append(last)
                sums = [a + units * b for a, b in zip(sums, filled)]
                used.append({"h": h, "w": h["v"], "ch": mb.changes(filled)})
            if used:
                lines[k], rows[k] = sums, used
        if not lines:
            return None
        lines["all"] = [sum(v[i] for v in list(lines.values())) for i in range(len(at))]
        rows["all"] = [x for k in ("sh", "etf", "mf") for x in rows.get(k) or []]
        for k, ser in (("n500", self.n500), ("n50", self.n50)):
            if ser:
                w = mb.weekly(ser[0], ser[1], at)
                if w[0] is not None and w[-1] is not None:
                    lines[k] = w
        figs = {k: self._line_figures(v) for k, v in lines.items()}
        return {"at": at, "lines": lines, "figs": figs, "rows": rows, "out": out_names}

    @staticmethod
    def _line_figures(v: Sequence[Optional[float]]) -> Dict[str, Optional[float]]:
        ch = [b / a - 1 for a, b in zip(v, v[1:]) if a and b]
        top, dd = None, 0.0
        for x in v:
            if x:
                top = x if top is None else max(top, x)
                dd = min(dd, x / top - 1)

        def back(n: int) -> Optional[float]:
            return (v[-1] / v[-1 - n] - 1) * 100 if len(v) > n and v[-1] and v[-1 - n] else None
        y, sw = back(52), statistics.stdev(ch) * math.sqrt(52) * 100 if len(ch) > 20 else None
        return {"y": y, "h": back(26), "q": back(13), "sw": sw, "dd": dd * 100, "rr": (y - say.SAFE) / sw if y is not None and sw else None}

    # ---- the figures the sentences read
    def _facts(self) -> Dict[str, Any]:
        inv, own = self.inv, [h for h in self.holdings if h["v"] is not None]
        priced = [h for h in own if h["i"]]
        f: Dict[str, Any] = {"view": self.view, "of": self.of, "who": "Your shares" if self.view == "eq" else "They"}
        if priced and self.value:
            sh = [h for h in self.shares if h["g"] is not None]
            f["result"] = {"cover": total([h["v"] for h in priced]) / self.value, "paid": total([h["i"] for h in priced]), "gain": total([h["g"] for h in priced]), "n": len(priced), "of": len(self.holdings),
                           "shares": len(self.shares), "up": sum(1 for h in sh if h["g"] > 0), "down": sum(1 for h in sh if h["g"] < 0)}
        if self.cmp and self.shares:
            sv = total([h["v"] for h in self.shares])
            f["against"] = {**{k: self.cmp[k] for k in ("n", "paid", "now", "twin", "beat", "days")}, "cover": self.cmp["now"] / sv if sv else 0}
        named = [s for s in inv["sectors"] if s["named"]]
        if named and self.eq:
            b = max(named, key=lambda s: s["all"])
            mine = [h for h in self.shares if h["mac"] == b["sector"]]
            ind: Dict[str, float] = {}
            for h in mine:
                if h["ind"]:
                    ind[h["ind"]] = ind.get(h["ind"], 0) + (h["v"] or 0)
            f["bet"] = {"sector": b["sector"], "pct": b["all"], "k": len(mine), "n": len(self.shares), "industries": [low(x) for x in sorted(ind, key=lambda x: -ind[x])[:3]] if len(ind) > 1 else []}
        cs = sorted((c for c in inv["companies"] if (c["all"] or 0) > 0), key=lambda c: -c["all"])
        f["companies"] = len(cs)
        f["top10"], f["top3"] = sum(c["all"] for c in cs[:10]), sum(c["all"] for c in cs[:3])
        if cs:
            f["largest"] = {"name": short(cs[0]["name"], cs[0]["symbol"] or ""), "pct": cs[0]["all"]}
        f["mix"] = {x["key"]: x["all"] for x in inv["madeOf"]["rows"]}
        beta = inv["risk"].get("beta")
        parts = {p["kind"]: p for p in inv["risk"].get("parts") or []}
        f["risk"] = {"beta": beta, "value": self.value or None, "shareRisk": None}
        if self.view == "all" and len(parts) > 1 and "shares" in parts and parts["shares"].get("riskShare") is not None:
            f["risk"]["shareRisk"] = parts["shares"]["riskShare"]
        f["price"] = self._as_one()
        f["strength"] = self._strength_counts()
        figs = (self.look or {}).get("figs") or {}
        if self.etfs:
            low_e = min((h for h in self.etfs if h["y1"] is not None and h["v"]), key=lambda h: h["y1"], default=None)
            f["etfYear"] = {"y": (figs.get("etf") or {}).get("y"), "ix": (figs.get("n500") or {}).get("y"), "low": low_e["n"] if low_e and low_e["y1"] < 0 else None}
        f["cost"] = self._cost()
        f["repeats"] = self._repeats()
        return f

    def _as_one(self) -> Optional[Dict[str, Any]]:
        """The list read as one company: my part of each company is value held / its market value. A company at a loss counts with its loss; one with no
        market value or no results is left out and named."""
        rows = [h for h in self.shares if h["v"] and h["mc"]]
        if not rows:
            return None

        def part(h: Dict[str, Any]) -> float:
            return h["v"] / 1e7 / h["mc"]                                   # both in ₹ Cr
        out: Dict[str, Any] = {"n": len(rows), "left": [h["n"] for h in self.shares if h["v"] and not h["mc"]]}
        q = [h for h in rows if h["ttm"] is not None]
        e = sum(part(h) * h["ttm"] for h in q)
        out["profit"] = {"ttm": e * 1e7 if q else None}
        out["loss"] = bool(q) and e <= 0
        out["pe"] = total([h["v"] for h in q]) / 1e7 / e if q and e > 0 else None
        out["noProfit"] = [h["n"] for h in rows if h["ttm"] is None]
        b = [h for h in rows if h["pb"] and h["pb"] > 0]
        out["pb"] = total([h["v"] for h in b]) / sum(h["v"] / h["pb"] for h in b) if b else None
        out["roe"] = out["pb"] / out["pe"] * 100 if out["pe"] and out["pb"] else None
        g = [h for h in rows if h["np"]]
        ago, now = sum(part(h) * h["np"][0] for h in g), sum(part(h) * h["np"][1] for h in g)
        out["growth"] = (now / ago - 1) * 100 if g and ago > 0 and not out["loss"] else None
        out["profit"].update(ago=ago * 1e7 if g else None, year=now * 1e7 if g else None, n=len(g))
        y = self._yearly()
        sv = total([h["v"] for h in self.shares])
        out["dy"] = y / sv * 100 if sv and y is not None else None
        ix, i5 = self.d["values"].get("n50") or {}, self.d["values"].get("n500") or {}
        out["ix"] = {"n50": {**ix, "roe": ix["pb"] / ix["pe"] * 100 if ix.get("pb") and ix.get("pe") else None, "growth": self.d["growth"].get("n50")},
                     "n500": {**i5, "roe": i5["pb"] / i5["pe"] * 100 if i5.get("pb") and i5.get("pe") else None, "growth": self.d["growth"].get("n500")}}
        out["ixPe"], out["ixGrowth"] = ix.get("pe"), self.d["growth"].get("n50")
        out["n"] = len(q)
        return out

    def _yearly(self) -> Optional[float]:
        """The past 12 months' dividends a share, at today's quantities (adjusted for a split since)."""
        t, any_ = 0.0, False
        for h in self.shares:
            d = self._year_div(h["s"])
            if d is not None and h["q"]:
                any_ = True
                t += d * h["q"]
        return t if any_ else None

    def _year_div(self, sym: str) -> Optional[float]:
        from ..myinvest.dividends import pick
        a = self.d["actions"].get(sym)
        return None if a is None else sum(x["adjusted"] or 0 for x in pick(a, self.today - timedelta(days=364), self.today)["dividends"])

    def _strength_counts(self) -> Optional[Dict[str, Any]]:
        if not self.shares:
            return None
        rated = [h for h in self.shares if h["pr"] is not None]
        lab = [h["lab"] for h in self.shares if h["lab"]]
        out = {"n": len(self.shares), "prism": self.gold, "rated": len(rated), "good": sum(1 for h in rated if whole(h["pr"]) >= 65), "weak": sum(1 for h in rated if whole(h["pr"]) < 50),
               "ahead": lab.count("Leader"), "line": lab.count("In line"), "behind": lab.count("Laggard"), "compared": len(lab)}
        one = self._as_one()
        out["growth"] = one["growth"] if one else None
        return out

    def _cost(self) -> Optional[Dict[str, Any]]:
        e = [h for h in self.etfs if h["v"] and h["ter"] is not None]
        m = [h for h in self.funds if h["v"] and h["ter"] is not None]
        if not e and not m:
            return None
        ce, cm = sum(h["v"] * h["ter"] / 100 for h in e), sum(h["v"] * h["ter"] / 100 for h in m)
        ve, vm = total([h["v"] for h in e]), total([h["v"] for h in m])
        top = max(e, key=lambda h: h["ter"], default=None)
        return {"rs": ce + cm, "etf": ce, "mf": cm, "pct": (ce + cm) / (ve + vm) * 100, "etfPct": ce / ve * 100 if ve else None, "mfPct": cm / vm * 100 if vm else None,
                "top": top["n"] if top and len(e) > 1 else None, "topPct": top["ter"] if top else None, "low": min((h["ter"] for h in e), default=None),
                "noCost": [h["n"] for h in self.etfs + self.funds if h["v"] and h["ter"] is None]}

    def _repeats(self) -> List[Dict[str, Any]]:
        """Where two repeat: the smaller weight of each company both hold, added up (the ETF page's own sum), for funds and ETFs alike; from 25%, three at most."""
        from ..etfportfolio.calc import overlap
        items = [{"symbol": f"e:{h['s']}", "n": h["n"], "holdings": next((o["holdings"] for o in self.raw["etfs"] if o["symbol"] == h["s"]), None)} for h in self.etfs if h["v"]]
        items += [{"symbol": f"f:{h['c']}", "n": h["n"], "holdings": next((o["holdings"] for o in self.raw["funds"] if o["code"] == h["c"]), None)} for h in self.funds if h["v"]]
        if len(items) < 2:
            return []
        nm = {x["symbol"]: x["n"] for x in items}
        ps = sorted((p for p in overlap(items)["pairs"] if p["pct"] >= 25), key=lambda p: -p["pct"])
        return [{"a": nm[p["a"]], "b": nm[p["b"]], "pct": p["pct"], "n": p["n"]} for p in ps[:3]]

    # ------------------------------------------------------------------------------------------ the blocks
    def top(self) -> Dict[str, Any]:
        res = self.facts.get("result")
        moved = [h for h in self.holdings if h["v"] is not None and h["prev"] and h["q"]]
        now = then = 0.0
        for h in moved:
            now += h["v"]
            then += h["v"] * h["prev"] / (h["vals"][-1] if h["k"] == "Fund" else h["p"])
        bk, dv = self._booked(), self._dividends()
        return {"value": r(self.value), "counts": {"shares": len(self.shares), "etfs": len(self.etfs), "funds": len(self.funds)},
                "invested": r(res["paid"]) if res else None, "on": [res["n"] if res else 0, len(self.holdings)], "gain": r(res["gain"]) if res else None,
                "gainPct": r(res["gain"] / res["paid"] * 100) if res and res["paid"] else None,
                "last": {"v": r(now - then), "p": r((now / then - 1) * 100) if then else None, "n": len(moved)} if moved else None,
                "dividends": r(dv["total"]) if self.eq else None, "booked": r(bk["total"]) if self.eq else None, "since": self.d["fy"].isoformat()}

    def fix(self) -> List[Dict[str, Any]]:
        """What would complete the report, in the pack's order; each says how many, what it leaves out and where to put it right."""
        out: List[Dict[str, Any]] = []

        def add(key: str, title: str, t: str, act: str, where: str, h: Optional[str] = None) -> None:
            out.append({"key": key, "title": title, "text": say.text(t, h), "act": act, "where": where})
        for ks, one, many, where in ((self.etfs, "ETF", "ETFs", "etf"), (self.funds, "mutual fund", "mutual funds", "mf"), (self.shares, "share", "shares", "eq")):
            no = [h for h in ks if h["v"] is not None and not h["i"]]
            if no:
                v = total([h["v"] for h in no])
                head = f"Your {len(no)} {many} have no buy price" if len(no) == len(ks) and len(no) > 1 else f"{say.count(len(no), one, many)} {'has' if len(no) == 1 else 'have'} no buy price"
                add("price", head, f"{say.rs(v)} is left out of your gain or loss.", "Add buy prices", where, "Left out of your gain or loss.")
        for h in self.holdings:
            if h["b"] and h["p"] and not (1 / WRONG_PRICE < h["b"] / h["p"] < WRONG_PRICE):
                add("check", f"{h['n']}: check the buy price", f"It says {say.rs(0)[:1]}{h['b']:,.2f} each, against ₹{h['p']:,.2f} now.", "Check the price", {"Share": "eq", "ETF": "etf", "Fund": "mf"}[h["k"]],
                    "It is far from today\u2019s price.")
        for ks, one, many, what, where in ((self.funds, "mutual fund", "mutual funds", "units", "mf"), (self.etfs, "ETF", "ETFs", "units", "etf")):
            no = [h for h in ks if not h["q"]]
            if no:
                add("qty", f"{say.count(len(no), one, many)} {'has' if len(no) == 1 else 'have'} no {what}", f"{'It is' if len(no) == 1 else 'They are'} on your list by name, so {'it counts' if len(no) == 1 else 'they count'} as zero.",
                    f"Add {what}", where)
        nq = self.d["noQty"]
        if nq:
            add("qty", f"{say.count(len(nq), 'share')} {'has' if len(nq) == 1 else 'have'} no quantity", f"{'It is' if len(nq) == 1 else 'They are'} on your list by name, so {'it counts' if len(nq) == 1 else 'they count'} as zero.",
                "Add quantities", "eq")
        nd = [s for s, ls in self.lots.items() if any(ag.day_of(x["date"]) is None for x in ls)]
        if nd:
            ns = [self.names.get(s, s) for s in nd]
            who = say.names(ns) if len(ns) <= 3 else f"{', '.join(ns[:2])} and {len(ns) - 2} more"
            add("date", f"{say.count(len(nd), 'share')} {'has' if len(nd) == 1 else 'have'} no buy date", f"{who} {'is' if len(nd) == 1 else 'are'} left out of the comparison and the tax table.", "Add dates", "eq")
        return out

    def full(self) -> Dict[str, Any]:
        parts = [say.count(len(x), a, b) for x, a, b in ((self.shares, "share", "shares"), (self.etfs, "ETF", "ETFs"), (self.funds, "mutual fund", "mutual funds")) if x]
        kinds = []
        for key, ks in (("shares", self.shares), ("funds", self.funds), ("etfs", self.etfs)):
            if not ks:
                continue
            v = total([h["v"] for h in ks])
            pr = [h for h in ks if h["g"] is not None]
            paid = total([h["i"] for h in pr])
            kinds.append({"kind": key, "held": len(ks), "withUnits": sum(1 for h in ks if h["q"]), "invested": r(paid) if pr else None, "on": len(pr), "v": r(v), "g": r(total([h["g"] for h in pr])) if pr else None,
                          "gp": r(total([h["g"] for h in pr]) / paid * 100) if paid else None, "of": r(v / self.value * 100) if self.value else None})
        up, down = [h for h in self.shares if (h["g"] or 0) > 0], [h for h in self.shares if h["g"] is not None and h["g"] <= 0]
        sides = [{"side": k, "n": len(x), "v": r(total([h["v"] for h in x])), "g": r(total([h["g"] for h in x])), "gp": r(total([h["g"] for h in x]) / total([h["i"] for h in x]) * 100) if x else None}
                 for k, x in (("above", up), ("below", down))]
        def rupees(pct: float) -> Optional[float]:      # from the unrounded part: 0.005% of a crore is ₹500, and the table beside the ring shows the exact amount
            return r(self.value * pct / 100) if self.value else None
        mix = [{"key": x["key"], "label": x["label"].replace(" yet", ""), "of": x["all"], "v": rupees(x["exact"])} for x in self.inv["madeOf"]["rows"] if x["all"] > 0]
        if self.view == "eq":
            ss = [s for s in self.inv["sectors"] if s["all"] > 0]
            mix = [{"key": "sector", "label": s["sector"], "of": s["all"], "v": rupees(s["exact"])} for s in ss[:5]] + ([{"key": "rest", "label": f"{len(ss) - 5} other sectors" if len(ss) > 6 else ss[5]["sector"], "of": r(sum(s["all"] for s in ss[5:])), "v": rupees(sum(s["exact"] for s in ss[5:]))}] if len(ss) > 5 else [])
        return {"covers": f"Covers {say.names(parts)}, in all your accounts.", "five": say.five(self.facts), "kinds": kinds, "sides": sides if self.view == "eq" else None, "mix": mix,
                "notLoaded": [short(x["name"]) for x in self.inv["madeOf"]["notLoaded"]], "scores": self._scores()}

    def _strength(self) -> Optional[Dict[str, Any]]:
        rated = [h for h in self.shares if h["pr"] is not None and h["v"]]
        if not rated:
            return None
        v = sum(h["pr"] * h["v"] for h in rated) / total([h["v"] for h in rated])
        bands = {b: 0 for b in ("Strong", "Healthy", "Average", "Weak", "Poor")}
        for h in rated:
            bands[band(h["pr"])] += 1
        return {"v": whole(v), "word": band(v), "bands": bands, "n": len(rated), "left": [h["n"] for h in self.shares if h["pr"] is None]}

    def _scores(self) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        sc = self.d["score"] or {}
        if self.eq and sc.get("total") is not None:            # in the report of everything it takes the place of Strength, for a plan without Prism (`cut`)
            out.append({"key": "portfolio", "v": sc["total"], "word": sc.get("word") or band(sc["total"])})
        st = self._strength() if self.gold and self.eq else None
        if st:
            out.append({"key": "strength", **st})
        if self.eq and sc.get("spread"):
            out.append({"key": "spread", "v": sc["spread"]["score"], "word": sc["spread"]["band"]})
        beta = self.inv["risk"].get("beta")
        if beta is not None:
            out.append({"key": "beta", "v": beta, "word": (self.inv["risk"].get("bandSays") or self.inv["risk"].get("band") or "").split(":")[0], "says": self.inv["risk"].get("bandSays"),
                        "band": self.inv["risk"].get("bandKey")})
        if self.fd:
            from ..mfportfolio.calc import list_score
            rated = [h for h in self.funds if h["sc"] is not None and h["v"]]
            if rated:                                          # the MF portfolio's own function, so the two pages show one figure
                v = list_score([{"key": h["c"], "value": h["v"], "followed": not h["q"], "score": h["sc"], "parts": h["pt"]} for h in self.funds])["value"]
                top = max(rated, key=lambda h: h["v"])
                out.append({"key": "funds", "v": whole(v), "word": band(v), "top": top["n"], "topPct": r(top["v"] / total([h["v"] for h in self.funds]) * 100, 0), "left": [h["n"] for h in self.funds if h["v"] and h["sc"] is None]})
        if self.fd and (self.facts.get("cost") or {}).get("etfPct") is not None:
            out.append({"key": "cost", "v": r(self.facts["cost"]["etfPct"]), "perLakh": r(self.facts["cost"]["etfPct"] * 1000, 0)})
        if self.view == "fd":
            bets = self._bets("etf")
            if bets:
                out.append({"key": "bets", "v": bets, "n": len(self.look["rows"]["etf"])})
        return out

    def _bets(self, kind: str) -> Optional[float]:
        """How many separate bets a kind adds up to: the shares' figure is the Equity portfolio's own; the ETFs' uses the same sum on their weekly moves."""
        if kind == "sh":
            return ((self.d["score"] or {}).get("spread") or {}).get("effective_stocks")
        rows = (self.look or {}).get("rows", {}).get(kind) or []
        if len(rows) < 3:
            return None
        import numpy as np
        from ..portfolio_page.metrics import effective_stocks_by_value
        x = np.array([y["ch"] for y in rows], dtype=float)
        ok = x.std(axis=1) > 0
        if ok.sum() < 3:
            return None
        return r(effective_stocks_by_value(np.corrcoef(x[ok]), np.array([y["w"] for y in rows], dtype=float)[ok]), 1)

    def own(self) -> Dict[str, Any]:
        inv = self.inv
        by = {h["s"]: h for h in self.shares}
        cs = []
        for c in sorted((c for c in inv["companies"] if (c["all"] or 0) > 0), key=lambda c: -c["all"])[:60]:
            h = by.get(c["symbol"] or "")
            cs.append({"s": None if c["abroad"] else c["symbol"], "n": short(c["name"], c["symbol"] or ""), "mac": c["macro"], "z": c["size"], "of": c["all"], "d": c["direct"], "o": r((c["funds"] or 0) + (c["etfs"] or 0), 3),
                       "v": r(c["all"] / 100 * self.value) if self.value else None, "via": [short(v) for v in c["via"]], "y1": r(h["y1"]) if h else None, "g": r(h["g"]) if h else None, "gp": gp(h), "pr": h["pr"] if h else c["score"] if self.gold else None, "lab": h["lab"] if h else None})
        outside = 100 - sum(s["all"] for s in inv["sectors"])
        sp = (self.d["score"] or {}).get("spread") or {}
        cards = inv["cards"]
        return {"line": say.own_line(self.facts), "sectors": [{"n": s["sector"], "of": s["all"], "d": s["direct"], "o": r(s["funds"] + s["etfs"])} for s in inv["sectors"] if s["all"] > 0],
                "sizes": [{"n": s["size"], "of": s["all"], "d": s["direct"], "o": r(s["funds"] + s["etfs"])} for s in inv["sizes"] if s["all"] > 0],
                "ways": [{"kind": k, "of": cards[k]["share"]} for k in ("shares", "etfs", "funds") if cards[k]["count"]] if self.view == "all" else None,
                "companies": cs, "total": self.facts["companies"], "direct": len(self.shares), "inside": sum(1 for c in inv["companies"] if (c["all"] or 0) > 0 and (c["direct"] or 0) <= 0),
                "top10": r(self.facts["top10"]), "outside": r(max(outside, 0)), "bets": self._bets("sh") if self.eq else self._bets("etf"), "largest": self.facts.get("largest"),
                "spread": {"v": sp.get("score"), "word": sp.get("band")} if self.view == "eq" and sp else None, "move": self._move_together(), "madeOf": [{"key": x["key"], "of": x["all"]} for x in inv["madeOf"]["rows"]]}

    def _move_together(self) -> Optional[Dict[str, Any]]:
        """The largest six shares' weekly moves against each other over the year (0 no link, 1.00 in step); same, diff: the average over every pair of
        shares of one sector, and of two sectors."""
        every = sorted((self.look or {}).get("rows", {}).get("sh") or [], key=lambda x: -x["w"])
        rows = every[:6]
        if self.view != "eq" or len(rows) < 3:
            return None
        from ..etfportfolio.calc import corr
        m = [[1.0 if i == j else r(corr(a["ch"], b["ch"])) for j, b in enumerate(rows)] for i, a in enumerate(rows)]
        pairs: Dict[bool, List[float]] = {True: [], False: []}
        for i, a in enumerate(every):
            for b in every[i + 1:]:
                c = corr(a["ch"], b["ch"]) if a["h"]["mac"] and b["h"]["mac"] else None
                if c is not None:
                    pairs[a["h"]["mac"] == b["h"]["mac"]].append(c)
        same, diff = (r(sum(x) / len(x)) if x else None for x in (pairs[True], pairs[False]))
        return {"n": [x["h"]["n"] for x in rows], "m": m, "same": same, "diff": diff, "left": [n for n in self.look["out"]]}

    def did(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {"line": say.did_line(self.facts), "look": self._look_block()}
        if self.eq:
            c = self.cmp
            dated50 = ag.lots_for_twin(self.lots, self.price, self.n50, self.end) if self.n50 and self.lots else []
            line = ag.week_by_week(self.dated, self.series, self.n500, self.end, self.price) if self.dated else []
            out.update(since={**{k: r(c[k]) for k in ("paid", "now", "twin")}, "n": c["n"], "of": len(self.shares), "beat": c["beat"], "months": round((c["days"] or 0) / 30.44),
                              "n50": r(ag.compare(dated50, self.lots, self.end)["twin"]) if len(dated50) == len(self.dated) else None,
                              "left": [h["n"] for h in self.shares if h["s"] not in c["each"]], "partial": [self.names[s] for s in c["partial"]]} if c else None,
                       weeks=[{"d": x["d"], "paid": r(x["paid"], 0), "now": r(x["now"], 0), "twin": r(x["twin"], 0)} for x in line], when=[{**x, **{k: r(x[k]) for k in ("paid", "now", "twin")}} for x in ag.by_when(self.dated, self.end)],
                       gap=say.gap_box(ag.gap_opened(line, self.end)), sectors=self._by_sector())
            ds = self._dividends()
            out["dividends"] = r(ds["total"])
        else:
            out["etfs"] = [{"n": h["n"], "s": h["s"], "g": r(h["v"] - h["v"] / (1 + h["y1"] / 100)), "p": r(h["y1"])} for h in sorted((h for h in self.etfs if h["v"] and h["y1"] is not None), key=lambda h: -h["y1"])]
        nd = [h for h in self.etfs + self.funds if h["v"]]
        out["undated"] = {"v": r(total([h["v"] for h in nd])), "etfs": sum(1 for h in nd if h["k"] == "ETF"), "funds": sum(1 for h in nd if h["k"] == "Fund")} if nd else None
        return out

    def _by_sector(self) -> List[Dict[str, Any]]:
        by: Dict[str, List[Dict[str, Any]]] = {}
        for h in self.shares:
            if h["v"]:
                by.setdefault(h["mac"], []).append(h)
        out = []
        for k, hs in by.items():
            p = [h for h in hs if h["g"] is not None]
            i = total([h["i"] for h in p])
            out.append({"n": k, "k": len(hs), "v": r(total([h["v"] for h in hs])), "g": r(total([h["g"] for h in p])) if p else None, "gp": r(total([h["g"] for h in p]) / i * 100) if i else None})
        return sorted(out, key=lambda x: -x["v"])

    def _look_block(self) -> Optional[Dict[str, Any]]:
        if not self.look:
            return None
        k = {"all": "all", "eq": "sh", "fd": "etf" if "etf" in self.look["lines"] else "mf"}[self.view]
        want = [x for x in ("all", "sh", "etf", "mf") if x in self.look["lines"]] if self.view == "all" else [k]
        lines = {x: [r(v / self.look["lines"][x][0] * 100, 1) if v else None for v in self.look["lines"][x]] for x in want + ["n500", "n50"] if x in self.look["lines"]}
        f, i5 = self.look["figs"][k], self.look["figs"].get("n500") or {}
        c = self.cmp
        own = (c["now"] / c["paid"] - 1) * 100 if c and c["paid"] else None
        who = {"all": "These holdings", "eq": "These shares", "fd": "These ETFs" if k == "etf" else "These funds"}[self.view]
        return {"dates": [date.fromordinal(x).isoformat() for x in self.look["at"]], "lines": lines, "figs": {x: {a: r(b, 1) for a, b in self.look["figs"][x].items() if a in ("y", "h", "q")} for x in lines}, "left": self.look["out"],
                "box": say.look_box(who, f["y"], i5.get("y"), f["q"], i5.get("q"), own if self.eq else None, self._dearer() if self.eq else None)}

    def _dearer(self) -> Optional[Dict[str, Any]]:
        """The buys of the past six months, at what they cost against the same shares' price a year ago (the report's reason a one-year look is not the
        member's own result)."""
        cost = then = 0.0
        first = None
        for x in self.dated:
            if self.end - x["day"] > 190:
                continue
            p = ag.close_on(self.series.get(x["s"]), self.end - 365)
            if p:
                cost += x["paid"]
                then += p * x["qty"]
                first = min(first or x["day"], x["day"])
        return {"pct": (cost / then - 1) * 100, "month": say.MONTHS[date.fromordinal(first).month - 1]} if then and first else None

    def _booked(self) -> Dict[str, Any]:
        b = ag.booked(self.d["sales"], self.d["fy"])
        for x in b["rows"]:
            x["n"] = self.names.get(x["s"], x["s"])
        return b

    def _dividends(self) -> Dict[str, Any]:
        """Each dividend since 1 April on the shares held at the end of the day before its ex-date, before tax."""
        from ..myinvest.dividends import pick
        rows, days = [], {}
        for s, a in self.d["actions"].items():
            for x in pick(a or [], self.d["fy"], self.today)["dividends"]:
                ex = date.fromisoformat(x["date"])
                if ex not in days:
                    days[ex] = ag.held_before(self.d["rows"], ex)
                q = days[ex].get(s)
                if q:
                    rows.append({"s": s, "n": self.names.get(s, s), "d": x["date"], "per": x["amount"], "q": q, "v": x["amount"] * q})
        rows.sort(key=lambda x: x["d"], reverse=True)
        return {"rows": rows, "total": sum(x["v"] for x in rows), "companies": len({x["s"] for x in rows})}

    def tax(self) -> Dict[str, Any]:
        b, d = self._booked(), self._dividends()
        ts = [t["short"] for t in self.terms.values()]
        yr = self._yearly()
        sv = total([h["v"] for h in self.shares])
        y = yr / sv * 100 if yr is not None and sv else None
        nx = [{**x, "n": self.names.get(x["s"], x["s"])} for x in ag.turning(self.lots, self.today)]
        left = sorted(s for s, t in self.terms.items() if t["left"])
        dv = sorted(({"s": h["s"], "n": h["n"], "v": r(self._year_div(h["s"]) * h["q"])} for h in self.shares if h["q"] and self._year_div(h["s"])), key=lambda x: -x["v"])
        ix = (self.d["values"].get("n50") or {}).get("dy")
        return {"line": say.tax_line(b["n"], b["total"], d["total"], d["companies"], b["n"] == 0 or any(x["g"] is not None for x in b["rows"]), any((x["g"] or 0) < 0 for x in b["rows"])),
                "sold": {"short": r(b["short"]), "long": r(b["long"]), "n": b["n"], "won": b["won"], "noTerm": b["noTerm"]},
                "held": {"short": r(total(ts)), "long": r(total([t["long"] for t in self.terms.values()])), "left": [self.names.get(s, s) for s in left]},
                "sales": [{k: (r(v) if isinstance(v, float) else v) for k, v in x.items()} for x in b["rows"]], "paid": [{**x, "v": r(x["v"])} for x in d["rows"]], "paidTotal": r(d["total"]), "companies": d["companies"],
                "next": say.turning_box(nx), "turning": nx, "yearly": {"total": r(yr), "y": r(y), "n50": ix, "rows": dv}, "yearlyBox": say.yearly_box(yr, y, ix)}

    def strong(self) -> Dict[str, Any]:
        s = self.facts["strength"] or {}
        rows = [h for h in self.shares if h["gr"] is not None]
        out: Dict[str, Any] = {"line": say.strong_line(self.facts), "n": len(self.shares), "peers": {k: s.get(k) for k in ("ahead", "line", "behind", "compared")},
                               "growth": r(s.get("growth")), "ixGrowth": self.d["growth"].get("n50"), "rose": sum(1 for h in rows if h["gr"] > 0), "doubled": sum(1 for h in rows if h["gr"] >= 100), "withProfit": len(rows)}
        if self.gold:
            out["linePlain"] = say.strong_line({"strength": {**s, "prism": False}})             # the line of a plan without Prism (cut)
            st = self._strength()
            tr = [h for h in self.shares if h["lt"] is not None and h["st"] is not None]
            grid: Dict[str, int] = {}
            for h in tr:
                k = f"{trend(h['lt'])}|{trend(h['st'])}"
                grid[k] = grid.get(k, 0) + 1
            out["prism"] = {"strength": st, "long": {k: sum(1 for h in tr if trend(h["lt"]) == k) for k in ("up", "sideways", "down")}, "grid": grid, "trended": len(tr), "under": self._under()}
        return out

    def _under(self) -> Optional[Dict[str, Any]]:
        """Every company the member owns a part of, directly or inside a fund or ETF, by Prism Fundamental band: the part of the share money in each."""
        u = (self.inv.get("health") or {}).get("underneath") if self.view == "all" else None
        if not u:
            return None
        return {"n": sum(b["count"] for b in u["bands"]) + u["notRated"]["count"], "bands": {b["label"]: b["share"] for b in u["bands"]}, "left": u["notRated"]["share"]}

    def price_(self) -> Dict[str, Any]:
        p = self.facts["price"]
        if not p:
            return {"line": None, "rows": [], "why": "The market values of your companies are not on file yet."}
        ix, i5 = p["ix"]["n50"], p["ix"]["n500"]
        rows = [{"key": k, "you": r(p[k]), "n50": r(ix.get(k)), "n500": r(i5.get(k)), "plain": say.plain(k, p[k], ix.get(k))} for k in ("pe", "pb", "dy", "roe", "growth") if not (k == "growth" and p["loss"])]
        if p["loss"]:
            rows[0]["plain"] = "They made a loss together"
        pes = [h for h in self.shares if h["v"] and h["pe"] and h["pe"] > 0]
        m = i5.get("pe")
        grid: Dict[str, float] = {}
        if m and self.value:
            sv = total([h["v"] for h in self.shares])
            for h in pes:
                if h["z"] in SIZES:
                    k = f"{h['z']}|{0 if h['pe'] < m * 0.8 else 2 if h['pe'] > m * 1.2 else 1}"
                    grid[k] = grid.get(k, 0) + h["v"] / sv * 100
        return {"line": say.price_line(self.facts), "rows": rows, "loss": p["loss"], "profit": {k: r(v) if isinstance(v, float) else v for k, v in p["profit"].items()}, "left": p["left"] + p["noProfit"],
                "above": sum(1 for h in pes if ix.get("pe") and h["pe"] > ix["pe"]), "of": len(pes), "limits": [r(m * 0.8), r(m * 1.2)] if m else None, "grid": {k: r(v, 1) for k, v in grid.items()}}

    def risk(self) -> Dict[str, Any]:
        inv = self.inv["risk"]
        beta = inv.get("beta")
        worst = abs((inv.get("bench") or {}).get("worstFall") or 0) or None
        falls = sorted({5.0, 10.0, 15.0, 20.0, 30.0} | ({round(worst, 1)} if worst else set()))
        rows = [{"index": f, "worst": worst is not None and f == round(worst, 1), "pct": r(min(f * beta, 100), 1), "v": r(self.value * min(f * beta, 100) / 100) if self.value else None,
                 "back": r((1 / (1 - f * beta / 100) - 1) * 100, 1) if f * beta < 100 else None, "full": f in (15.0, 20.0) and f != round(worst or 0, 1)} for f in falls] if beta is not None and beta > 0 else []
        figs = (self.look or {}).get("figs") or {}
        ks = {"all": ("sh", "etf", "mf", "all"), "eq": ("sh",), "fd": ("etf", "mf", "all")}[self.view]
        kb = {"sh": "shares", "etf": "etfs", "mf": "funds"}
        parts = {p["kind"]: p for p in inv.get("parts") or []}
        kinds = [{"key": k, "beta": beta if k == "all" else (inv["kinds"].get(kb[k]) or {}).get("beta"), "money": 100.0 if k == "all" else (parts.get(kb[k]) or {}).get("money"),
                  "risk": 100.0 if k == "all" else (parts.get(kb[k]) or {}).get("riskShare"), **{a: r(b, 2 if a == "rr" else 1) for a, b in figs[k].items()}} for k in ks if k in figs]
        kinds += [{"key": k, "beta": 1.0 if k == "n500" else None, **{a: r(b, 2 if a == "rr" else 1) for a, b in figs[k].items()}} for k in ("n500", "n50") if k in figs]
        sells = sorted(({"n": h["n"], "k": h["z"] if h["k"] == "Share" else "ETF", "v": r(h["v"]), "tv": h["adv"] / 1e7, "part": h["v"] / h["adv"] * 100, "days": max(1, math.ceil(h["v"] / h["adv"] * 10 - 1e-9))}
                        for h in self.shares + self.etfs if h["v"] and h["adv"]), key=lambda x: -x["part"])
        asked = sum(1 for h in self.shares + self.etfs if h["v"])
        what = "shares and ETFs" if self.shares and self.etfs else "shares" if self.shares else "ETFs"
        f = figs.get({"all": "all", "eq": "sh", "fd": "etf"}[self.view]) or {}
        who = {"all": "these holdings", "eq": "these shares", "fd": "these ETFs"}[self.view]
        return {"line": say.risk_line(self.facts), "beta": beta, "why": inv.get("why"), "falls": rows, "kinds": kinds, "movers": self._movers(),
                "sell": [{**x, "tv": r(x["tv"]), "part": r(x["part"], 3)} for x in sells], "sellBox": say.sell_box(sells, what if asked > 1 else what[:-1], asked, bool([h for h in self.funds if h["v"]])),
                "reward": say.reward_box(who, f.get("y"), f.get("sw"), [(figs.get(k) or {}).get("y") for k in ("n500", "n50")])}

    def _movers(self) -> Optional[Dict[str, Any]]:
        """Each share's part of the share list's ups and downs over the year's weekly moves; they add up to 100%."""
        from ..mfportfolio import bench as mb
        k = "sh" if self.eq else "etf"
        rows = (self.look or {}).get("rows", {}).get(k) or []
        if len(rows) < 2:
            return None
        sh = mb.risk_share([x["w"] for x in rows], [x["ch"] for x in rows])
        tw = sum(x["w"] for x in rows)
        out = sorted(({"n": x["h"]["n"], "s": x["h"]["s"], "risk": r(v), "money": r(x["w"] / tw * 100), "bh": r(x["h"].get("bh"), 1)} for x, v in zip(rows, sh) if v is not None), key=lambda x: -x["risk"])
        ok = {h["n"] for h in (self.shares if self.eq else self.etfs)}
        return {"rows": out, "of": k, "left": [n for n in self.look["out"] if n in ok]} if out else None

    def funds_(self) -> Dict[str, Any]:
        c = self.facts["cost"] or {}
        es = [h for h in self.etfs if h["v"]]
        no_file = [h for h in es if not h["file"] and h["t"] == "Indian shares"]
        pairs = []
        rows = {x["h"]["s"]: x for x in (self.look or {}).get("rows", {}).get("etf") or []}
        from ..etfportfolio.calc import corr
        for i, a in enumerate(no_file):
            for b in no_file[i + 1:]:
                if a["s"] in rows and b["s"] in rows:
                    v = corr(rows[a["s"]]["ch"], rows[b["s"]]["ch"])
                    if v is not None:
                        pairs.append({"a": a["n"], "b": b["n"], "corr": v})

        def together(k: str) -> Optional[float]:
            hs = [h for h in es if h.get(k) is not None]
            if not hs or len(hs) < len(es):
                return None
            if k == "y3":
                g = sum(h["v"] for h in hs) / sum(h["v"] / (1 + h[k] / 100) ** 3 for h in hs)
                return (g ** (1 / 3) - 1) * 100
            return (sum(h["v"] for h in hs) / sum(h["v"] / (1 + h[k] / 100) for h in hs) - 1) * 100
        return {"line": say.funds_line(c.get("rs"), c.get("topPct"), c.get("low")), "cost": {k: r(c.get(k)) for k in ("rs", "etf", "mf", "etfPct", "mfPct", "topPct", "low")} | {"left": c.get("noCost") or [], "top": c.get("top")},
                "etfs": [{**{k: h[k] for k in ("s", "n", "t", "tr", "file", "on")}, **{k: r(h[k]) for k in ("v", "m1", "y1", "y3", "ter", "pv", "sw", "wf")}, "cost": r(h["v"] * h["ter"] / 100) if h["ter"] is not None else None} for h in sorted(es, key=lambda h: -h["v"])],
                "together": {k: r(together(k), 1) for k in ("m1", "y1", "y3")}, "funds": [{**{k: h[k] for k in ("c", "n", "h", "file", "on", "why")}, "sc": h["sc"], "pt": h["pt"],
                 **{k: r(h[k]) for k in ("v", "y1", "y3", "ter")}, "cost": r(h["v"] * h["ter"] / 100) if h["v"] and h["ter"] is not None else None} for h in sorted(self.funds, key=lambda h: -(h["v"] or 0))],
                "repeats": self.facts["repeats"], "alike": say.alike_box(sorted(pairs, key=lambda p: -p["corr"])),
                "like": {"v": v, "n": len(rows)} if (v := self._bets("etf")) else None}

    def month(self) -> Dict[str, Any]:
        rows = []
        for h in self.holdings:
            if h["v"] is None or h["m1"] is None:
                continue
            rows.append({"n": h["n"], "k": h["k"], "t": h.get("t"), "s": h.get("s"), "v": h["v"] - h["v"] / (1 + h["m1"] / 100), "p": h["m1"], "now": h["v"]})
        rows.sort(key=lambda x: -x["v"])
        back = month_back(self.day)
        ch = sum(x["v"] for x in rows) if rows else None
        now = sum(x["now"] for x in rows)
        by: Dict[str, float] = {}
        for x in rows:
            key = "gold and silver" if x.get("t") in ("Gold", "Silver") else "shares" if x["k"] == "Share" else "ETFs" if x["k"] == "ETF" else "mutual funds"
            by[key] = by.get(key, 0) + x["v"]
        mostly = next((k for k, v in sorted(by.items(), key=lambda kv: -abs(kv[1])) if ch and v / ch >= 0.5), None) if len(by) > 1 else None
        i0, i1 = ag.close_on(self.n500, back.toordinal()), ag.close_on(self.n500, self.end)
        start = date.fromordinal(self.n500[0][ag.bisect.bisect_right(self.n500[0], back.toordinal()) - 1]) if self.n500 and i0 else back
        m = {"from": start.isoformat(), "to": self.day.isoformat(), "change": ch, "pct": ch / (now - ch) * 100 if ch is not None and now - ch else 0, "mostly": mostly, "ix": (i1 / i0 - 1) * 100 if i0 and i1 else None}
        return {"line": say.month_line(m) if rows else None, "from": m["from"], "to": m["to"], "change": r(ch), "pct": r(m["pct"]), "ix": r(m["ix"]), "rows": [{k: (r(v) if isinstance(v, float) else v) for k, v in x.items() if k != "now"} for x in rows],
                "by": {k: r(v) for k, v in by.items()}, "left": [h["n"] for h in self.holdings if h["v"] is not None and h["m1"] is None], **self._announced(), "industries": self._industries(), "coming": self._coming()}

    def _announced(self) -> Dict[str, Any]:
        """The filings of the held companies in the month: every one counted, the main ones marked (orders, mergers, management and fund raising first, then
        by part of the money, one per company before a second)."""
        from ..discovery.board import GROUPS, clean_title, safe_link
        of = {c["symbol"]: c["all"] or 0 for c in self.inv["companies"] if c["symbol"]}
        via = {s: [short(v) for v in c["via"]] for s, c in self.d["inside"].items()}
        rows = []
        for x in self.d["signals"]:
            s = x["symbol"]
            nm = self.names.get(s) or short((self.d["inside"].get(s) or {}).get("name"), s)
            rows.append({"d": x["item_date"].isoformat(), "s": s, "n": nm, "e": x["event"], "kind": GROUPS[x["event"]], "t2": clean_title(x["title"], 110), "link": x["link"] if safe_link(x["link"]) else None, "via": via.get(s)})
        seen: Dict[str, int] = {}
        for x in sorted(rows, key=lambda x: (MAIN_KIND.get(x["e"], 9), -of.get(x["s"], 0), x["d"])):
            x["rank"] = (seen.get(x["s"], 0), MAIN_KIND.get(x["e"], 9), -of.get(x["s"], 0))
            seen[x["s"]] = seen.get(x["s"], 0) + 1
        for i, x in enumerate(sorted(rows, key=lambda x: x["rank"])):
            x["main"] = i
        for x in rows:
            x.pop("rank", None)
        return {"said": {"n": len(rows), "companies": len({x["s"] for x in rows}), "orders": sum(1 for x in rows if x["e"] == "order"), "rows": sorted(rows, key=lambda x: x["main"])[:FILINGS]}}

    def _industries(self) -> List[Dict[str, Any]]:
        of = {h["s"]: (h["v"] or 0) / self.value * 100 if self.value else 0 for h in self.shares}
        return sorted(({"n": x["name"], "slug": x["slug"], "from": x["from"], "to": x["to"], "week": x["week"], "who": [self.names.get(s, s) for s in x["who"]], "of": r(sum(of.get(s, 0) for s in x["who"]), 1), "stocks": x["stocks"], "rising": x.get("rising"), "first": x.get("first")}
                       for x in self.d["sectors"]), key=lambda x: -x["of"])

    def _coming(self) -> List[Dict[str, Any]]:
        """Four at most, soonest first: the next month-end copy, the fund files, the largest companies' results, lots turning long term."""
        t = self.today
        nxt = date(t.year + (t.month == 12), t.month % 12 + 1, 1)
        out = [{"d": (nxt - timedelta(days=1)).isoformat(), "key": "copy", "text": "The month-end copy of this report is kept."}]
        if self.fd and (self.funds or self.etfs):
            files = date(t.year, t.month, 10) if t.day <= 10 else date(nxt.year, nxt.month, 10)
            end = files.replace(day=1) - timedelta(days=1)
            out.append({"d": files.isoformat(), "key": "files", "by": True, "text": f"Fund houses publish what they held on {say.day(end)}."})
        big = [h["s"] for h in sorted(self.shares, key=lambda h: -(h["v"] or 0))[:3]]
        for s in big:
            if s in self.d["results"]:
                out.append({"d": self.d["results"][s].isoformat(), "key": "result", "text": f"{self.names[s]} is due to report its quarterly results."})
        nx = ag.turning(self.lots, t)
        if nx:
            k = len(nx)
            out.append({"d": nx[0]["on"], "key": "long", "text": f"{self.names.get(nx[0]['s'], nx[0]['s'])} passes 12 months" + (f", the first of {say.word(k)} to turn long term." if k > 1 else " and turns long term.")})
        return sorted(out, key=lambda x: x["d"])[:4]

    def all_(self) -> Dict[str, Any]:
        rows = []
        for h in self.holdings:
            x = {k: h.get(k) for k in ("k", "s", "c", "n", "z", "mac", "ind", "t", "h", "on", "lab", "q")}
            x.update({k: r(h.get(k)) for k in ("p", "b", "i", "v", "g", "m1", "y1", "y3", "bh", "sw", "wf", "ter", "pe", "pb", "gr")})
            x["gp"], x["of"] = gp(h), r(h["v"] / self.value * 100, 3) if h["v"] is not None and self.value else None
            if h["k"] == "Share":
                t = self.terms.get(h["s"]) or {}
                e = (self.cmp or {}).get("each", {}).get(h["s"])
                yd = self._year_div(h["s"])
                x.update(ix=r(e["ix"]) if e else None, ixPaid=r(e["paid"]) if e else None, fr=t.get("first"), ts=r(t.get("short")), tl=r(t.get("long")), dv=r(yd * h["q"]) if yd and h["q"] else None, dy=r(yd / h["p"] * 100) if yd and h["p"] else None, also=h["also"])
                if self.gold:
                    x.update(pr=h["pr"], pil=h["pil"], st=h["st"], lt=h["lt"])
            elif h["k"] == "Fund":
                x["sc"] = h["sc"]
            rows.append({k: v for k, v in x.items() if v is not None})
        rows.sort(key=lambda x: -(x.get("v") or 0))
        return {"line": self._dates_line(), "rows": rows, "total": {"v": r(self.value), "i": r((self.facts.get("result") or {}).get("paid")), "g": r((self.facts.get("result") or {}).get("gain"))}}

    def _dates(self) -> Dict[str, Optional[str]]:
        f = self.inv["sources"]
        return {"shares": max((h["on"] for h in self.shares if h["on"]), default=None), "etfs": max((h["on"] for h in self.etfs if h["on"]), default=None), "funds": f["navsTo"], "files": f["filesFrom"], "filesTo": f["filesTo"]}

    def _dates_line(self) -> Dict[str, str]:
        d = self._dates()
        nav = max((x for x in (d["funds"], d["etfs"]) if x), default=None)
        s = [f"Shares at the close of {say.day(d['shares'])}" if d["shares"] else "", (f"{'funds and ETFs' if d['shares'] else 'Funds and ETFs'} at {say.day(nav)}" if d["funds"] == d["etfs"] or not d["funds"] or not d["etfs"] else
             f"{'ETFs' } at {say.day(d['etfs'])}, funds at {say.day(d['funds'])}") if nav else ""]
        if self.view == "eq":
            return say.text(f"At the close of {say.day(d['shares'])}." if d["shares"] else "No price yet.")
        if self.view == "fd" and nav and (d["funds"] == d["etfs"] or not d["funds"] or not d["etfs"]):
            return say.text(f"At the prices of {say.day(nav)}.")
        return say.text(", ".join(x for x in s if x) + ".")

    def dates(self) -> Dict[str, Any]:
        d = self._dates()
        w = self.look["at"][-1] if self.look else None
        old = [h["n"] for h in self.shares if not h["close"]]
        return {**d, "today": self.today.isoformat(), "month": month_back(self.day).isoformat(), "week": date.fromordinal(w).isoformat() if w else None, "index": date.fromordinal(self.n500[0][-1]).isoformat() if self.n500 else None, "notClose": old}


def low(industry: str) -> str:
    """An industry inside a sentence: "electrical equipment", but "IT software"."""
    return " ".join(w if w.isupper() or w == "&" else w[:1].lower() + w[1:] for w in industry.split()).replace(" & ", " and ")


def gp(h: Optional[Dict[str, Any]]) -> Optional[float]:
    return r(h["g"] / h["i"] * 100) if h and h["g"] is not None and h["i"] else None


def blocks_for(view: str) -> Tuple[Tuple[str, str], ...]:
    """(block, method), in the report's order; the shares-only blocks are absent from a funds report and the other way round."""
    eq = view != "fd"
    out = [("top", "top"), ("fix", "fix"), ("full", "full"), ("own", "own"), ("did", "did")]
    if eq:
        out += [("tax", "tax"), ("strong", "strong"), ("price", "price_")]
    out.append(("risk", "risk"))
    if view != "eq":
        out.append(("funds", "funds_"))
    return tuple(out + [("month", "month"), ("all", "all_"), ("dates", "dates")])


def assemble(d: Dict[str, Any]) -> Dict[str, Any]:
    """The whole answer. Runs in a worker thread (numpy)."""
    rep = Report(d)
    held = sum(1 for h in rep.holdings if h["v"] is not None)
    out: Dict[str, Any] = {"version": VERSION, "view": d["view"], "prism": d["gold"], "ready": held >= MIN_HOLDINGS, "held": held, "needs": MIN_HOLDINGS}
    if not out["ready"]:
        # one to four holdings: the page shows what can already be read of them, and says what is missing for the rest
        for name, few in (("dates", rep.dates), ("fix", rep.fix)) + ((("top", rep.top), ("all", rep.all_)) if held else ()):
            try:
                out[name] = few()
            except Exception as exc:
                log.error("report block %s failed: %s", name, type(exc).__name__, exc_info=False)
                out[name] = [] if name == "fix" else {"error": ERROR}
        return out
    for name, method in blocks_for(d["view"]):
        fn: Callable[[], Any] = getattr(rep, method)
        try:
            out[name] = fn()
        except Exception as exc:                           # one block's fault is that block's own; the type and block are logged, never a holding
            log.error("report block %s failed: %s", name, type(exc).__name__, exc_info=False)
            out[name] = {"error": ERROR}
    return out


PRISM_SCORES = ("strength",)                # the Prism Fundamental of the shares; the portfolio score and the Mutual Fund Score come with their own plans (01_spec)
PRISM_ROW = ("pr", "pil", "st", "lt")


def cut(a: Dict[str, Any], gold: bool) -> Dict[str, Any]:
    """An answer made with every right, cut to a plan: without Prism Fundamental and its trends unless the plan has them. (Which view a plan
    opens is `view_of`.) The report of everything shows Strength with Prism and the portfolio score without it, never both. Changes `a` itself."""
    def ok(name: str) -> bool:
        return isinstance(a.get(name), dict) and "error" not in a[name]
    if gold or not a.get("prism"):
        if isinstance(a.get("strong"), dict):
            a["strong"].pop("linePlain", None)
        if a.get("prism") and a.get("view") == "all" and ok("full"):
            a["full"]["scores"] = [x for x in a["full"]["scores"] if x["key"] != "portfolio"]
        return a
    a["prism"] = False
    if ok("full"):
        a["full"]["scores"] = [x for x in a["full"]["scores"] if x["key"] not in PRISM_SCORES]
    if ok("own"):
        for c in a["own"]["companies"]:
            c["pr"] = None
    if ok("strong"):
        a["strong"].pop("prism", None)
        a["strong"]["line"] = a["strong"].pop("linePlain", None)
    if ok("all"):
        for x in a["all"]["rows"]:
            for k in PRISM_ROW:
                x.pop(k, None)
    return a


def view_of(eq: bool, mf: bool, shares: bool, funds: bool) -> Optional[str]:
    """The view a member gets: by the plan's areas and by what is on the lists. None: the plan opens no part."""
    if not eq and not mf:
        return None
    if eq and mf:
        return "all" if shares and funds else "fd" if funds else "eq"
    return "eq" if eq else "fd"


async def has_kinds(conn, user_id: str) -> Tuple[bool, bool]:
    """(any share on the list, any fund or ETF on the list)."""
    r = await conn.fetchrow(
        """SELECT COALESCE((SELECT jsonb_typeof(portfolio->'holdings') = 'array' AND jsonb_array_length(portfolio->'holdings') > 0 FROM user_state WHERE user_id = $1), false) AS sh,
                  EXISTS (SELECT 1 FROM mf_holdings WHERE user_id = $1) OR EXISTS (SELECT 1 FROM etf_holdings WHERE user_id = $1) AS fd""", user_id)
    return bool(r["sh"]), bool(r["fd"])


_heavy: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore]" = weakref.WeakKeyDictionary()


def _two() -> asyncio.Semaphore:
    """Two reports are worked out at a time (the site runs one web process); a third waits."""
    loop = asyncio.get_running_loop()
    if loop not in _heavy:
        _heavy[loop] = asyncio.Semaphore(2)
    return _heavy[loop]


async def report(app, user_id: str, view: str, gold: bool, upto: Optional[date] = None) -> Dict[str, Any]:
    async with _two():
        d = await load(app, user_id, view, gold, upto)
        return await asyncio.to_thread(assemble, d)
