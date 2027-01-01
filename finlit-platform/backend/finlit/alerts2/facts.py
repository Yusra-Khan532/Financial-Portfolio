"""The figures the alert checks need, read for all names at once (never once for each member), from what FinLit already stores. A figure that is missing or too
old stays out; rules.py then says nothing for it and the run counts it.

market(...)   live figures of shares, ETFs and indices: one round of quotes for every name that has an alert (Dhan takes 1,000 names in one request), with the
              52-week high and low and the usual volume, which are worked out once a day and kept in Redis.
evening(...)  the day's close and averages, results, value, score, owners and funds, read only for the alerts that are set.
"""
from __future__ import annotations

import json
import logging
from datetime import date, datetime, time, timedelta
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from .. import livequote
from ..capmove import jumped
from ..finedge_capture import exchange_holidays
from ..indices import DHAN_INDEX
from . import text
from .instruments import Key

log = logging.getLogger("finlit.alerts2.facts")

OPEN, CLOSE = time(9, 15), time(15, 30)
BASE_KEY = "alerts2:base:{day}"              # {kind:code: the 52-week range, the usual volume, ...} of one day
CHUNK = 200                                   # names read at a time: a year of closes for each (the server has 2 GB)
ACTION_TYPES = ("split", "bonus", "rights")   # the days on which the price and the previous close are not of the same share
FILED_WITHIN = 21                             # days after a quarter's end in which its shareholding must be filed
RESULT_WITHIN = 45                            # and its results (the year's last quarter: 60)


def trading_day(d: date) -> bool:
    return d.weekday() < 5 and d not in exchange_holidays()


def in_session(now: datetime) -> bool:
    """Market hours of a trading day, and the 15 minutes after the close, so the closing price is checked too."""
    t = now.astimezone(text.IST)
    return trading_day(t.date()) and OPEN <= t.time() < time(15, 45)


def last_session(now: datetime) -> date:
    """The newest trading day whose closing figures should be in: today from 4 pm."""
    t = now.astimezone(text.IST)
    d = t.date() if t.hour >= 16 else t.date() - timedelta(days=1)
    while not trading_day(d):
        d -= timedelta(days=1)
    return d


def _when(v: Any) -> Optional[datetime]:
    try:
        t = datetime.fromisoformat(v) if v else None
    except (TypeError, ValueError):
        return None
    return t.replace(tzinfo=text.IST) if t and t.tzinfo is None else t


def _f(v: Any) -> Optional[float]:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v else None


def _ymd(v: Any) -> Optional[date]:
    """The quarter's end as the scores keep it: the number 20260930."""
    n = _f(_js(v)) if v is not None else None
    try:
        return date(int(n) // 10000, int(n) // 100 % 100, int(n) % 100) if n else None
    except ValueError:
        return None


def _js(v: Any) -> Any:
    return json.loads(v) if isinstance(v, (str, bytes)) else v


# ------------------------------------------------------------------------------------------------------------------ market hours

async def dhan_ids(store: Any, keys: Iterable[Key]) -> Dict[Key, Tuple[str, str]]:
    from .. import dhan
    keys = set(keys)
    out: Dict[Key, Tuple[str, str]] = {("index", c): ("IDX_I", DHAN_INDEX[c][0]) for k, c in keys if k == "index" and c in DHAN_INDEX}
    out.update({("stock", s): v for s, v in (await dhan.security_map(store, sorted(c for k, c in keys if k == "stock"))).items()})
    etfs = sorted(c for k, c in keys if k == "etf")
    if etfs:
        async with store.pool.acquire() as conn:
            for r in await conn.fetch("SELECT DISTINCT ON (e.symbol) e.symbol, d.security_id FROM etf_funds e JOIN dhan_instruments d ON d.isin = e.isin AND d.exch = 'NSE' "
                                      "WHERE e.symbol = ANY($1::text[]) ORDER BY e.symbol, (d.series = 'EQ') DESC", etfs):
                out[("etf", r["symbol"])] = ("NSE_EQ", r["security_id"])
    return out


async def quotes(store: Any, client: Any, keys: Sequence[Key], now: datetime) -> Dict[Key, Dict[str, Any]]:
    """The newest quote of each name. Asked from Dhan when it is set up; a share then falls back to the price the whole site shares (livequote)."""
    out: Dict[Key, Dict[str, Any]] = {}
    shares = [c for k, c in keys if k == "stock"]
    if client is not None and getattr(client, "configured", True):
        try:
            from .. import dhan
            ids = await dhan_ids(store, keys)
            raw = await client.quotes(sorted(set(ids.values())))
            for key, sid in ids.items():
                q = dhan.to_quote(raw.get(sid) or {})
                if q:
                    out[key] = q
            await livequote.save(store.redis, {c: q for (k, c), q in out.items() if k == "stock"})
        except Exception:                 # one failed round: the shared prices below, and the next round in 5 minutes
            log.warning("no quotes from Dhan this round", exc_info=True)
    for s, q in (await livequote.read(store.redis, shares)).items():
        if livequote.newer(q, out.get(("stock", s))):
            out[("stock", s)] = q
    today = now.astimezone(text.IST).date()
    newest = max((t for t in (_when(q.get("asOf")) for q in out.values()) if t), default=None)
    for (k, _), q in out.items():
        if k != "stock" and not q.get("asOf") and newest and newest.date() == today:       # Dhan gives most indices no trade time: theirs is the market's
            q["asOf"] = newest.isoformat()
    return out


YEAR_SQL = """
SELECT symbol, max(high) AS high52, min(low) AS low52, min(day) AS first, (array_agg(close ORDER BY day DESC))[1] AS close, max(day) AS last,
       avg(volume) FILTER (WHERE n <= 20) AS volume20, count(volume) FILTER (WHERE n <= 20) AS volumes
FROM (SELECT symbol, day, close, coalesce(high, close) AS high, coalesce(low, close) AS low, nullif(volume, 0) AS volume, row_number() OVER (PARTITION BY symbol ORDER BY day DESC) AS n
      FROM daily_candles WHERE symbol = ANY($1::text[]) AND day < $2::date AND day >= $2::date - 365) x GROUP BY symbol
"""
# on a day a split, a bonus or rights take effect
ACTION_SQL = """
SELECT DISTINCT symbol FROM snapshots WHERE section = 'events' AND symbol = ANY($1::text[])
  AND jsonb_path_exists(body::jsonb, '$.actions[*] ? (@.date == $d && (@.type == "split" || @.type == "bonus" || @.type == "rights"))', jsonb_build_object('d', $2::text))
"""


def _year(days: Sequence[date], highs: Sequence[Any], lows: Sequence[Any], volumes: Sequence[Any], today: date) -> Dict[str, Any]:
    rows = [(h, l, v, d) for d, h, l, v in zip(days, highs, lows, volumes) if today - timedelta(days=365) <= d < today and h and l]
    vols = [v for _, _, v, _ in rows[-20:] if v]
    return {"high52": max(r[0] for r in rows), "low52": min(r[1] for r in rows), "first": rows[0][3].isoformat(),
            "volume20": sum(vols) / len(vols) if len(vols) >= 15 else None} if rows else {}


async def base(conn: Any, redis: Any, keys: Iterable[Key], today: date) -> Dict[Key, Dict[str, Any]]:
    """What does not change during a day: the range of the last 52 weeks before today, the average volume of 20 days, fixed bands, splits of today."""
    keys = list(dict.fromkeys(keys))
    name = BASE_KEY.format(day=today.isoformat())
    out: Dict[Key, Dict[str, Any]] = {}
    if not keys:
        return out
    try:
        for k, raw in zip(keys, await redis.hmget(name, [f"{k}:{c}" for k, c in keys])):
            if raw:
                out[k] = json.loads(raw)
    except Exception:
        log.warning("the day's figures could not be read from Redis")
    left = [k for k in keys if k not in out]
    for i in range(0, len(left), CHUNK):
        part = left[i:i + CHUNK]
        new: Dict[Key, Dict[str, Any]] = {k: {} for k in part}
        shares, etfs, idx = ([c for k, c in part if k == kind] for kind in ("stock", "etf", "index"))
        if shares:
            for r in await conn.fetch(YEAR_SQL, shares, today):
                new[("stock", r["symbol"])] = {"high52": r["high52"], "low52": r["low52"], "first": r["first"].isoformat(),
                                               "volume20": float(r["volume20"]) if r["volume20"] and r["volumes"] >= 15 else None, "band": True}
            for r in await conn.fetch("SELECT DISTINCT symbol FROM dhan_instruments WHERE symbol = ANY($1::text[]) AND fno", shares):
                new[("stock", r["symbol"])]["band"] = False                 # a share with futures has no fixed band
            for r in await conn.fetch(ACTION_SQL, shares, today.isoformat()):
                new[("stock", r["symbol"])]["action"] = True
        if etfs:
            for r in await conn.fetch("SELECT h.symbol, h.dates, h.highs, h.lows, h.volumes, e.break_date FROM etf_history h JOIN etf_funds e USING (symbol) WHERE h.symbol = ANY($1::text[])", etfs):
                if not r["break_date"] or r["break_date"] < today - timedelta(days=365):          # a split the stored prices do not have: no range
                    n = -400
                    new[("etf", r["symbol"])] = _year(r["dates"][n:], (r["highs"] or [])[n:], (r["lows"] or [])[n:], (r["volumes"] or [])[n:], today)
        if idx:
            for r in await conn.fetch("SELECT code, max(coalesce(h, c)) AS high52, min(coalesce(l, c)) AS low52, min(d) AS first FROM index_levels WHERE code = ANY($1::text[]) "
                                      "AND d < $2::date AND d >= $2::date - 365 GROUP BY code", idx, today):
                new[("index", r["code"])] = {"high52": r["high52"], "low52": r["low52"], "first": r["first"].isoformat()}
        for v in new.values():                       # listed for less than a year: there is no 52-week range yet
            if v.get("first", "9") > (today - timedelta(days=345)).isoformat():
                v["high52"] = v["low52"] = None
        out.update(new)
        try:
            await redis.hset(name, mapping={f"{k}:{c}": json.dumps(v) for (k, c), v in new.items()})
            await redis.expire(name, 20 * 3600)
        except Exception:
            log.warning("the day's figures were not kept in Redis")
    return out


def join_market(q: Dict[str, Any], b: Dict[str, Any], now: datetime, max_age: float) -> Optional[Dict[str, Any]]:
    """One name's live figures, or None when the price is too old. After the close, the age is counted to 3:30 pm."""
    at = _when(q.get("asOf"))
    end = min(now, now.astimezone(text.IST).replace(hour=CLOSE.hour, minute=CLOSE.minute, second=0, microsecond=0))
    if at is None or at.astimezone(text.IST).date() != now.astimezone(text.IST).date() or (end - at).total_seconds() > max_age * 60:
        return None
    prev, p = _f(q.get("previousClose")), _f(q.get("price"))
    return {"price": p, "prev": prev, "high": _f(q.get("high")), "low": _f(q.get("low")), "volume": _f(q.get("volume")), "upper": _f(q.get("upperCircuit")),
            "lower": _f(q.get("lowerCircuit")), "at": at, "high52": b.get("high52"), "low52": b.get("low52"), "volume20": b.get("volume20"), "band": bool(b.get("band")),
            "split": bool(b.get("action")) or jumped(prev, p)}


async def market(store: Any, client: Any, keys: Sequence[Key], now: datetime, max_age: float) -> Tuple[Dict[Key, Dict[str, Any]], Dict[str, int]]:
    """({name: figures}, {"names", "no_price", "old_price"}): what was left out is counted."""
    got = await quotes(store, client, keys, now)
    async with store.pool.acquire() as conn:
        day = await base(conn, store.redis, keys, now.astimezone(text.IST).date())
    out: Dict[Key, Dict[str, Any]] = {}
    count = {"names": len(keys), "no_price": 0, "old_price": 0}
    for k in keys:
        q = got.get(k)
        f = join_market(q, day.get(k) or {}, now, max_age) if q and q.get("price") else None
        if f:
            out[k] = f
        else:
            count["old_price" if q and q.get("price") else "no_price"] += 1
    return out, count


# ------------------------------------------------------------------------------------------------------------------ evening

PRICES = frozenset({"price_move_week", "rsi_above", "rsi_below", "dma_50_cross", "dma_200_cross"})
RESULTS = frozenset({"profit_up", "profit_down", "sales_up"})
VALUE = frozenset({"pe_below", "dividend_yield_above"})
OWNERS = frozenset({"promoter_sell", "fii_buy", "fii_sell"})
NAVS = frozenset({"nav_fall_week", "nav_rise_week"})
FUND_SCORE = frozenset({"fund_score_fall", "fund_score_below"})

CLOSES_SQL = "SELECT symbol, array_agg(close ORDER BY day) AS c, max(day) AS last FROM daily_candles WHERE symbol = ANY($1::text[]) AND day > $2 AND day <= $3 GROUP BY symbol"


def quarter_end(label: Any) -> Optional[date]:
    """"Sep 2026" -> 30 September 2026."""
    from ..superinvestors_tracked import period_key
    y, m = period_key(str(label or ""))
    return (date(y + m // 12, m % 12 + 1, 1) - timedelta(days=1)) if y else None


def neighbours(a: Any, b: Any) -> bool:
    """Two filings of one quarter after the other (a filing out of turn in between is no quarter's change)."""
    x, y = quarter_end(a), quarter_end(b)
    return bool(x and y and 80 <= (y - x).days <= 100)


def _closes(c: List[float], last: date) -> Dict[str, Any]:
    return {"closes": c, "day": last, "broken": any(jumped(a, b) for a, b in zip(c[-6:], c[-5:]))}


async def _prices(conn: Any, part: List[Key], out: Dict[Key, Dict[str, Any]], now: datetime) -> None:
    """Closes up to the last trading day. A name whose newest close is of an earlier day is left out: that figure is old."""
    day = last_session(now)
    frm = day - timedelta(days=420)
    shares, etfs, idx = ([c for k, c in part if k == kind] for kind in ("stock", "etf", "index"))
    if shares:
        for r in await conn.fetch(CLOSES_SQL, shares, frm, day):
            if r["last"] == day:
                out[("stock", r["symbol"])].update(_closes(list(r["c"]), day))
    if etfs:
        for r in await conn.fetch("SELECT symbol, dates[greatest(1, cardinality(dates) - 9):] AS d, closes[greatest(1, cardinality(closes) - 9):] AS c FROM etf_history WHERE symbol = ANY($1::text[])", etfs):
            if r["d"] and r["d"][-1] == day:
                out[("etf", r["symbol"])].update(_closes(list(r["c"]), day))
    if idx:
        for r in await conn.fetch("SELECT code, array_agg(c ORDER BY d) AS c, max(d) AS last FROM index_levels WHERE code = ANY($1::text[]) AND d > $2::date - 20 AND d <= $2::date AND c IS NOT NULL GROUP BY code", idx, day):
            if r["last"] == day:
                out[("index", r["code"])].update(_closes(list(r["c"]), day))


async def _scores(conn: Any, syms: List[str], out: Dict[Key, Dict[str, Any]], now: datetime) -> None:
    """The last quarter's results against the same quarter of last year, the P/E and the dividend yield, as the company page shows them."""
    ends: Dict[str, date] = {}
    for r in await conn.fetch("SELECT DISTINCT ON (symbol) symbol, pe, dividend_yield, metrics->'q_period_end' AS q_end, metrics->'q_net_profit' AS np, metrics->'q_revenue' AS rev, "
                              "metrics->'q_profit_yoy' AS pg, metrics->'q_sales_yoy' AS sg, metrics->'ttm_net_profit' AS ttm FROM scores WHERE symbol = ANY($1::text[]) "
                              "ORDER BY symbol, (model = 'v1') DESC, (statement = 'consolidated') DESC, updated_at DESC", syms):
        f = out[("stock", r["symbol"])]
        ttm = _f(_js(r["ttm"]))
        f.update({"pe": float(r["pe"]) if r["pe"] is not None and (ttm is None or ttm > 0) else None, "yield": float(r["dividend_yield"]) if r["dividend_yield"] is not None else None})
        end = _ymd(r["q_end"])
        if not end:
            continue
        ends[r["symbol"]] = end
        f.update({"quarter": end, "profit": _f(_js(r["np"])), "sales": _f(_js(r["rev"])), "profit_yoy": _f(_js(r["pg"])), "sales_yoy": _f(_js(r["sg"])),
                  "result_on": end + timedelta(days=RESULT_WITHIN)})
    if ends:
        today = now.astimezone(text.IST).date()
        for r in await conn.fetch("SELECT e.symbol, min(f.item_date) AS d FROM unnest($1::text[], $2::date[]) AS e(symbol, q) JOIN feed_items f ON f.kind = 'result' AND f.symbol = e.symbol "
                                  "AND f.item_date > e.q AND f.item_date <= $3 GROUP BY e.symbol", list(ends), list(ends.values()), today):
            out[("stock", r["symbol"])]["result_on"] = r["d"]


async def _prism(conn: Any, syms: List[str], out: Dict[Key, Dict[str, Any]]) -> None:
    """The fundamental score of the last two days it was worked out in full, by the same version of the score and on the same accounts."""
    for r in await conn.fetch("""
        SELECT symbol, array_agg(p_fundamental ORDER BY day DESC) AS p, array_agg(model_version ORDER BY day DESC) AS v, max(day) AS day FROM (
          SELECT h.symbol, h.day, h.p_fundamental, h.model_version, row_number() OVER (PARTITION BY h.symbol ORDER BY h.day DESC) AS n FROM prism_history h
          JOIN (SELECT symbol, CASE WHEN bool_or(statement = 'consolidated') THEN 'consolidated' ELSE 'standalone' END AS s FROM prism_reports WHERE symbol = ANY($1::text[]) GROUP BY symbol) b
            ON b.symbol = h.symbol AND b.s = h.statement WHERE h.p_fundamental IS NOT NULL) x WHERE n <= 2 GROUP BY symbol""", syms):
        if len(r["p"]) == 2 and r["v"][0] == r["v"][1]:
            out[("stock", r["symbol"])].update({"prism": round(r["p"][0]), "prism_was": round(r["p"][1]), "prism_day": r["day"]})


async def _owners(conn: Any, syms: List[str], out: Dict[Key, Dict[str, Any]]) -> None:
    for r in await conn.fetch("SELECT DISTINCT ON (symbol) symbol, body FROM snapshots WHERE section = 'ownership' AND symbol = ANY($1::text[]) ORDER BY symbol, (statement = 'consolidated') DESC", syms):
        b = _js(r["body"]) or {}
        p, s = b.get("periods") or [], b.get("series") or {}
        if len(p) < 2 or not neighbours(p[-2], p[-1]):
            continue
        f = out[("stock", r["symbol"])]
        f["holders_of"] = quarter_end(p[-1])
        f["holders_on"] = f["holders_of"] + timedelta(days=FILED_WITHIN)
        for bucket in ("promoters", "fii", "dii"):
            v = s.get(bucket) or []
            if len(v) == len(p):
                f[bucket], f[bucket + "_was"] = _f(v[-1]), _f(v[-2])


def pledge_of(extra: Any) -> Dict[str, Any]:
    st = (extra or {}).get("structure") or {}
    p, v = st.get("periods") or [], st.get("promoter_pledged_percent") or []
    if len(p) < 2 or len(v) != len(p) or _f(v[-1]) is None or _f(v[-2]) is None or not neighbours(p[-2], p[-1]):
        return {}
    return {"pledge": _f(v[-1]), "pledge_was": _f(v[-2]), "pledge_of": quarter_end(p[-1]), "pledge_on": quarter_end(p[-1]) + timedelta(days=FILED_WITHIN)}


def investor_moves(symbol: str, extra: Any, as_of: Any) -> List[Dict[str, Any]]:
    """What the tracked investors did in the newest shareholding filing, against the one before it."""
    from .. import superinvestors as si, superinvestors_tracked as tracked
    stakes = si.stakes_by_name([{"symbol": symbol, "as_of": as_of, "holders": (extra or {}).get("holders")}])
    out = []
    for inv in tracked.load_config():
        now = was = 0.0
        q = before = None
        for fn in inv["filed_names"]:
            s = (stakes.get(fn["key"]) or {}).get(symbol)
            qs = (s or {}).get("quarters") or []
            if len(qs) < 2 or not neighbours(qs[1][0], qs[0][0]) or any(v is not None and not 0 <= v <= 100 for _, v in qs[:2]):
                continue
            q, before = qs[0][0], qs[1][0]
            now, was = now + (qs[0][1] or 0), was + (qs[1][1] or 0)
        end = quarter_end(q)
        if not end or not before or max(now, was) < tracked.MIN_STAKE:
            continue
        did = tracked.status_of(round(now, 4), round(was, 4))
        if did == "unchanged":
            continue
        say = {"new": f"new holder with {text.pct(now, 2)}", "exited": f"no longer named, {text.pct(was, 2)} before"}.get(did, f"{text.pct(was, 2)} to {text.pct(now, 2)}")
        out.append({"who": inv["name"], "text": f"{inv['name']}: {say}", "on": end + timedelta(days=FILED_WITHIN), "of": end, "ref": f"si:{inv['key']}:{end}", "source": "filing"})
    return out


async def _filings(conn: Any, syms: List[str], out: Dict[Key, Dict[str, Any]], investors: bool) -> None:
    for r in await conn.fetch("SELECT DISTINCT ON (symbol) symbol, as_of, CASE WHEN $2 THEN extra ELSE extra - 'holders' END AS extra FROM ownership_insights WHERE symbol = ANY($1::text[]) "
                              "AND premium_state = 'ok' AND extra IS NOT NULL ORDER BY symbol, (statement = 'consolidated') DESC", syms, investors):
        f, extra = out[("stock", r["symbol"])], _js(r["extra"])
        f.update(pledge_of(extra))
        if investors:
            f["moves"] = investor_moves(r["symbol"], extra, r["as_of"])


async def _deals(conn: Any, syms: List[str], out: Dict[Key, Dict[str, Any]], today: date) -> None:
    """Bulk and block deals of the tracked investors; a block that is also in the bulk list is one deal."""
    from .. import superinvestors_tracked as tracked
    who = {k: v["name"] for k, v in tracked.by_filed_name(tracked.load_config()).items()}
    from ..deals import client_key
    for inv in tracked.load_config():
        for fn in inv["filed_names"]:
            k = client_key(fn.get("as_filed") or "")
            if k:
                who[k] = inv["name"]
    for s in syms:
        if ("stock", s) in out:
            out[("stock", s)].setdefault("moves", [])
    for r in await conn.fetch("SELECT symbol, client_key, side, sum(qty) AS qty, max(price) AS price, day FROM market_deals WHERE symbol = ANY($1::text[]) AND day > $2::date - 10 AND side IS NOT NULL "
                              "AND client_key = ANY($3::text[]) AND NOT (kind = 'bulk' AND also_block) GROUP BY symbol, client_key, side, day ORDER BY day DESC", syms, today, list(who)):
        side = "bought" if str(r["side"]).lower().startswith("b") else "sold"
        name = who[r["client_key"]]
        out[("stock", r["symbol"])]["moves"].insert(0, {"who": name, "text": f"{name} {side} {text.number(r['qty'], 0)} shares at {text.price(r['price'])}", "on": r["day"], "of": r["day"],
                                                        "ref": f"deal:{r['client_key']}:{side}:{r['day']}", "source": "deal"})


async def _insiders(conn: Any, syms: List[str], out: Dict[Key, Dict[str, Any]], today: date) -> None:
    for s in syms:
        out[("stock", s)]["trades"] = []
    for r in await conn.fetch("SELECT id, symbol, person, how, shares, value_rs, coalesce(filed, intimated, read_at::date) AS day, trade_to FROM insider_trade WHERE symbol = ANY($1::text[]) "
                              "AND how IN ('purchase', 'sale') AND mode = 'on market' AND coalesce(filed, intimated, read_at::date) BETWEEN $2::date - 10 AND $2::date AND coalesce(shares, 0) > 0 "
                              "ORDER BY day DESC, id DESC", syms, today):
        did = "bought" if r["how"] == "purchase" else "sold"
        who = " ".join(str(r["person"] or "An insider").split())[:80]
        worth = f" worth {text.crore(float(r['value_rs']) / 1e7)}" if r["value_rs"] and r["value_rs"] >= 1e5 else ""
        out[("stock", r["symbol"])]["trades"].append({"who": who, "text": f"{who} {did} {text.number(r['shares'], 0)} shares{worth}", "on": r["day"], "of": r["day"], "ref": f"insider:{r['id']}"})


async def _navs(conn: Any, codes: List[int], out: Dict[Key, Dict[str, Any]], now: datetime) -> None:
    """The NAVs of the last days. A fund whose newest NAV is more than 5 days old (10 for one that invests abroad would still be old) is left out."""
    from ..mf import unpack_series
    oldest = last_session(now) - timedelta(days=5)
    for r in await conn.fetch("SELECT h.code, h.d0, h.blob, s.nav, s.nav_date FROM mf_history h JOIN mf_schemes s USING (code) WHERE h.code = ANY($1::int[])", codes):
        days, navs = unpack_series(bytes(r["blob"]), r["d0"].toordinal())
        if r["nav_date"] and r["nav"] and days and r["nav_date"].toordinal() > days[-1]:
            days, navs = days + [r["nav_date"].toordinal()], navs + [r["nav"]]
        if len(navs) >= 6 and days[-1] >= oldest.toordinal() and days[-1] - days[-6] <= 12 and not any(jumped(a, b) for a, b in zip(navs[-6:], navs[-5:])):
            out[("fund", str(r["code"]))].update({"navs": navs[-6:], "nav_day": date.fromordinal(days[-1])})


async def _fund_scores(conn: Any, codes: List[int], out: Dict[Key, Dict[str, Any]], today: date) -> None:
    """The whole-number score of the last two weeks it was worked out, one week after the other."""
    for r in await conn.fetch("SELECT code, array_agg(final ORDER BY week DESC) AS f, array_agg(week ORDER BY week DESC) AS w FROM (SELECT code, final, week, row_number() OVER "
                              "(PARTITION BY code ORDER BY week DESC) AS n FROM mf_score_history WHERE code = ANY($1::int[]) AND final IS NOT NULL AND week > $2::date - 40) x WHERE n <= 2 GROUP BY code", codes, today):
        if len(r["f"]) == 2 and (r["w"][0] - r["w"][1]).days <= 15 and (today - r["w"][0]).days <= 14:
            out[("fund", str(r["code"]))].update({"score": round(r["f"][0]), "score_was": round(r["f"][1]), "score_week": r["w"][0]})


async def _fund_sizes(conn: Any, codes: List[int], out: Dict[Key, Dict[str, Any]], today: date) -> None:
    for r in await conn.fetch("SELECT s.code, a.m, a.v, a.at FROM mf_schemes s JOIN LATERAL (SELECT array_agg(month ORDER BY month DESC) AS m, array_agg(aum_crore ORDER BY month DESC) AS v, max(fetched_at) AS at "
                              "FROM (SELECT * FROM mf_aum_month WHERE fkey = s.family AND aum_crore > 0 ORDER BY month DESC LIMIT 2) y) a ON true WHERE s.code = ANY($1::int[])", codes):
        m = r["m"] or []
        if len(m) == 2 and (m[0] - m[1]).days <= 31 and (today - m[0]).days <= 75:
            out[("fund", str(r["code"]))].update({"size": r["v"][0], "size_was": r["v"][1], "size_month": m[0], "size_on": r["at"].astimezone(text.IST).date()})


async def _fund_costs(conn: Any, codes: List[int], out: Dict[Key, Dict[str, Any]], today: date) -> None:
    """The expense ratio of the member's own plan against the last different figure. The history holds the direct plan's ratio, so a regular plan is compared
    only through its own two figures; without them it is left out."""
    for r in await conn.fetch("SELECT s.code, h.v, h.d FROM mf_schemes s JOIN LATERAL (SELECT array_agg(value ORDER BY day DESC) AS v, array_agg(day ORDER BY day DESC) AS d FROM (SELECT value, day FROM mf_flag_history "
                              "WHERE fkey = s.family AND kind = 'ter_direct' ORDER BY day DESC LIMIT 2) y) h ON true WHERE s.code = ANY($1::int[]) AND lower(s.plan) = 'direct'", codes):
        v = [_f(_js(x)) for x in r["v"] or []]
        if len(v) == 2 and v[0] is not None and v[1] is not None and (today - r["d"][0]).days <= 45:
            out[("fund", str(r["code"]))].update({"ter": v[0], "ter_was": v[1], "ter_on": r["d"][0]})


async def evening(conn: Any, keys: Iterable[Key], alerts: Set[str], now: datetime) -> Dict[Key, Dict[str, Any]]:
    """{name: figures} for the alerts that are set. One kind of figure that cannot be read leaves only its own alerts out."""
    keys = list(dict.fromkeys(keys))
    out: Dict[Key, Dict[str, Any]] = {k: {} for k in keys}
    today = now.astimezone(text.IST).date()
    for i in range(0, len(keys), CHUNK):
        part = keys[i:i + CHUNK]
        syms, codes = [c for k, c in part if k == "stock"], [int(c) for k, c in part if k == "fund" and c.isdigit()]
        steps: List[Tuple[str, Any]] = []
        if alerts & PRICES:
            steps.append(("prices", lambda p=part: _prices(conn, p, out, now)))
        if syms and alerts & (RESULTS | VALUE):
            steps.append(("results", lambda s=syms: _scores(conn, s, out, now)))
        if syms and "prism_below" in alerts:
            steps.append(("prism", lambda s=syms: _prism(conn, s, out)))
        if syms and alerts & OWNERS:
            steps.append(("owners", lambda s=syms: _owners(conn, s, out)))
        if syms and alerts & {"pledge_up", "superinvestor_trade"}:
            steps.append(("filings", lambda s=syms: _filings(conn, s, out, "superinvestor_trade" in alerts)))
        if syms and "superinvestor_trade" in alerts:
            steps.append(("deals", lambda s=syms: _deals(conn, s, out, today)))
        if syms and "insider_trade" in alerts:
            steps.append(("insiders", lambda s=syms: _insiders(conn, s, out, today)))
        if codes and alerts & NAVS:
            steps.append(("navs", lambda c=codes: _navs(conn, c, out, now)))
        if codes and alerts & FUND_SCORE:
            steps.append(("fund scores", lambda c=codes: _fund_scores(conn, c, out, today)))
        if codes and "fund_size_fall" in alerts:
            steps.append(("fund sizes", lambda c=codes: _fund_sizes(conn, c, out, today)))
        if codes and "expense_ratio_up" in alerts:
            steps.append(("fund costs", lambda c=codes: _fund_costs(conn, c, out, today)))
        for what, step in steps:
            try:
                await step()
            except Exception:
                log.exception("the figures for the alerts could not be read: %s", what)
    return out
