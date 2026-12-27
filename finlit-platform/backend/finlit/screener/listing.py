"""The nightly listing refresh: every listed company's price, market cap and 52-week range from the provider's market-wide quote list.

Why it exists: the screener used to be built only from stored full reports (a few hundred of the ~5,800 listed companies, the rest are loaded
when someone opens them). This keeps a light row for every listed company, so the screener lists all of them. It costs two provider calls (the
symbol list and the market-wide quote list) and one short database write, once a night; it never touches a company's report.

Only figures the provider sent are stored. A figure it did not send stays empty (the screener shows a dash); nothing is worked out from thin air. One
exception since task #935: a market value it did not send this time is the last share count it did send, with that count's day, at today's price.
"""

from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from .. import jsonx
from ..livequote import ACTIONS_KEY
from ..normalize import market
from . import trading

log = logging.getLogger("finlit.listing")
IST = timezone(timedelta(hours=5, minutes=30))
MIN_QUOTES = 1000          # a quote list shorter than this is a provider hiccup, never a market: keep the last good rows
MIN_SHARE = 0.5            # ...and so is one that covers under half of the symbols we list
STALE_TRADE_DAYS = 400    # last traded over a year ago: its price and 52-week range say nothing about today, so they are not shown
STALE_AFTER_HOURS = 6      # a refresh that ran this recently is not repeated (a restarted server must not hit the database and provider again)


def parse(payload: Any, universe: Dict[str, str]) -> List[dict]:
    """Quote list -> one clean record per listed company (only symbols in `universe`; values the provider did not send stay None)."""
    if not isinstance(payload, dict):
        return []
    out: List[dict] = []
    for sym in universe:
        raw = payload.get(sym)
        if not isinstance(raw, dict):
            continue
        q = market.quote({sym: raw}, sym)
        price = q.get("price")
        if price is None or price <= 0:    # no usable price: the company is not trading today; show no price rather than a stale or zero one
            price = None
        traded = q.get("asOf")
        when = datetime.fromisoformat(traded) if traded else None
        if when is not None and when.year < 2000:     # the provider's "never traded" placeholder (0001-01-01)
            when = None
        if when is not None and datetime.now(timezone.utc) - when > timedelta(days=STALE_TRADE_DAYS):
            continue
        out.append({
            "symbol": sym, "price": price, "change_pct": q.get("changePct") if price else None,
            "market_cap": q.get("marketCapCr") if (q.get("marketCapCr") or 0) > 0 else None,
            "high52": q.get("high52") if (q.get("high52") or 0) > 0 else None, "low52": q.get("low52") if (q.get("low52") or 0) > 0 else None,
            "volume": q.get("volume"), "traded_at": when,
        })
    return out


def metrics_of(r: dict) -> Dict[str, float]:
    """The screener figures a quote alone can give, worked out the way compute.py works them from a full report (same formulas, same names)."""
    out: Dict[str, float] = {}
    price, hi, lo = r.get("price"), r.get("high52"), r.get("low52")
    price = float(price) if price is not None else None
    hi = float(hi) if hi is not None else None
    lo = float(lo) if lo is not None else None
    for k in ("market_cap", "price"):
        if r.get(k) is not None:
            out[k] = float(r[k])
    if r.get("change_pct") is not None:
        out["ret_1d"] = float(r["change_pct"])
    if r.get("volume"):
        out["volume"] = float(r["volume"])
        if price is not None:
            out["turnover_cr"] = round(price * float(r["volume"]) / 1e7, 4)
    if hi:
        out["high_52w"] = hi
    if lo:
        out["low_52w"] = lo
    if hi and price is not None:
        out["pct_from_high"] = round((hi - price) / hi * 100, 4)
        out["near_high"] = 1.0 if out["pct_from_high"] <= 3 else 0.0
    if lo and price is not None:
        out["pct_from_low"] = round((price - lo) / lo * 100, 4)
        out["near_low"] = 1.0 if out["pct_from_low"] <= 3 else 0.0
    if hi is not None and lo is not None and hi > lo and price is not None:
        out["range_pos"] = round((price - lo) / (hi - lo) * 100, 4)
    return out


async def last_refresh(store) -> Optional[datetime]:
    async with store.pool.acquire() as conn:
        return await conn.fetchval("SELECT max(updated_at) FROM listing_quotes")


# Task #935 (26 Dec 2026): each run started from the provider's market-wide quote list alone. When that list is an old one (FinLit's stored copy, once the
# provider ends), Dhan's price was judged against the OLD price: a share more than 25% away from it was refused, and its row went back to the old
# price and market value while its own page showed today's. The run now starts from the newest price FinLit holds, the row it wrote last included.
HELD_SQL = ("SELECT symbol, price::float8 AS price, change_pct::float8 AS change_pct, volume, traded_at, market_cap::float8 AS market_cap, shares_day, cap_hold "
            "FROM listing_quotes WHERE price > 0 AND traded_at IS NOT NULL")
# the company's own notices around the first price of a value held back: the exchange filings FinLit keeps (a few companies at a time)
NOTICES_SQL = "SELECT symbol, item_date, concat_ws(' ', title, summary) AS text FROM feed_items WHERE symbol = ANY($1::text[]) AND item_date BETWEEN $2 AND $3"


# the filings that name a bonus or a split: about a hundred a quarter, found by the (kind, item_date) index. A stored title is cut at 140 characters, and
# Choice International's record date fell behind the cut, so the dates its report read in the whole notice count too (REPORT_DAYS_SQL)
ACTIONS_SQL = ("SELECT symbol, item_date, concat_ws(' ', title, summary) AS text FROM feed_items WHERE kind = 'document' AND item_date >= $1 AND symbol IS NOT NULL "
               "AND concat_ws(' ', title, summary) ~* 'bonus|split|sub-? ?division|record date for the purpose of consolidation'")
REPORT_DAYS_SQL = ("SELECT DISTINCT ON (symbol) symbol, body::jsonb #> '{quote,actionDays}' AS days FROM snapshots WHERE symbol = ANY($1::text[]) AND section = 'summary' "
                   "ORDER BY symbol, (statement = 'consolidated') DESC")
NOTICE_DAYS = 90          # a record date is announced at most about two months ahead


def keep_newest(records: List[dict], held: Dict[str, dict]) -> int:
    """A row whose list quote is older than the price held (or has no time) keeps the held price, its day change, volume and time. The market value
    is the list's own, moved from the list's price to the held one: its share count is the list's, which may be newer than the row's. Returns how
    many rows kept the held price. Pure."""
    n = 0
    for r in records:
        h = held.get(r["symbol"])
        if not h or not h.get("price") or not h.get("traded_at") or (r["price"] and r["traded_at"] and r["traded_at"] >= h["traded_at"]):
            continue
        if r["market_cap"] and r["price"]:
            r["market_cap"] = round(r["market_cap"] * h["price"] / r["price"], 2)
        r.update(price=h["price"], change_pct=h.get("change_pct"), volume=h.get("volume"), traded_at=h["traded_at"])
        n += 1
    return n


def lay_closes(records: List[dict], closes: Dict[str, dict]) -> int:
    """Task #942: the exchange's official close takes the place of a last trade or midday price of the same day or an older one (officialclose.takes): price,
    day change, volume and time together. The market value follows in settle_counts, by its own rules. Pure."""
    from .. import officialclose
    n = 0
    for r in records:
        q, at = closes.get(r["symbol"]), r.get("traded_at")
        if not officialclose.takes(q, {"price": r["price"], "asOf": at.isoformat() if at else None}):
            continue
        if r["market_cap"] and r["price"]:
            r["market_cap"] = round(r["market_cap"] * q["price"] / r["price"], 2)      # type: ignore[index]
        r.update(price=q["price"], change_pct=q["changePct"], volume=q["volume"], traded_at=datetime.fromisoformat(q["asOf"]))      # type: ignore[index]
        n += 1
    return n


async def own_reports(store, mixed: Any) -> Dict[str, dict]:
    """Task #936: {share: what its stored report says of it}: the 52-week range (the year of its own candles) and the quote with its market value, so its
    page, the screener and the lists say the same; a share with no stored report has none. Only the few mixed shares are read."""
    out: Dict[str, dict] = {}
    for s in sorted(mixed):
        for statement in ("consolidated", "standalone"):
            try:
                hit = await store.get_section(s, statement, "summary")
                got = jsonx.loads(hit[0]) if hit else None
            except Exception:
                log.warning("the stored report of %s could not be read", s, exc_info=True)
                got = None
            if got:
                out[s] = {"range": got.get("range52") or {}, "quote": got.get("quote") or {}}
                break
    return out


def hold_mixed(records: List[dict], held: Dict[str, dict], mixed: Any, reports: Dict[str, dict]) -> int:
    """Task #936: a share the provider calls by another share's code takes nothing from the list, which can be the other share's: its price (with its day
    change, volume and time) is the one held, its 52-week range and its share count (value / price) are its stored report's. What neither has stays
    empty until the exchange's own quote or the next report build. Runs before anything reads the list's own figures. Pure."""
    n = 0
    for r in records:
        if r["symbol"] not in mixed:
            continue
        h, own = held.get(r["symbol"]) or {}, reports.get(r["symbol"]) or {}
        q, span, price = own.get("quote") or {}, own.get("range") or {}, h.get("price")
        cap = round(q["marketCapCr"] * price / q["price"], 2) if price and q.get("price") and q.get("marketCapCr") else None
        r.update(price=price, change_pct=h.get("change_pct"), volume=h.get("volume"), traded_at=h.get("traded_at"), market_cap=cap, high52=span.get("high"), low52=span.get("low"))
        n += 1
    return n


def _quote(r: Optional[dict]) -> dict:
    """A row in the shape of a stored report's quote (normalize/market, capmove)."""
    r = r or {}
    hold, day = r.get("cap_hold"), r.get("shares_day")
    return {"price": r.get("price"), "marketCapCr": r.get("market_cap") or None, "asOf": r["traded_at"].isoformat() if r.get("traded_at") else None,
            **({"sharesDay": day.isoformat()} if day else {}), **({"capHold": json.loads(hold) if isinstance(hold, str) else hold} if hold else {})}


def settle_counts(records: List[dict], lists: Dict[str, dict], held: Dict[str, dict], notices: Dict[str, List[dict]],
                  actions: Optional[Dict[str, List[str]]] = None) -> Dict[str, int]:
    """Task #935, C2: each row's market value is its final price x the newest share count, the provider list's (`lists`, the row as it came) or the
    row's own of the last run, by the same rules as a company's page: an older stored list never brings an older count back, a company the list has
    no market value for (BSE only, after the provider ends) keeps its last count, and over a bonus or split the value is held back. `actions` (_actions): the announced record
    dates, so a small bonus is held too, and the day's change over such a day is left out. Pure."""
    from .. import capmove, settled_shares
    out = {"heldCount": 0, "heldBack": 0}
    for r in records:
        sym, src, h = r["symbol"], _quote(lists.get(r["symbol"])), _quote(held.get(r["symbol"]))
        r["shares_day"], r["cap_hold"] = None, None
        days = (actions or {}).get(sym) or []
        if settled_shares.covers(sym):                # a count settled from a filing: its own rule, already on the list's price
            r["market_cap"] = (settled_shares.value(sym, r["price"]) or (None,))[0]
            if not settled_shares.high_fits(sym, r.get("high52"), r["price"]):
                r["high52"] = None
            _day_change(r, days)
            continue
        if not r["price"]:
            continue
        h = {**(capmove.with_notice(h, notices.get(sym)) or h), "actionDays": days}
        got = market.newest_count({"price": r["price"], "marketCapCr": None, "asOf": r["traded_at"].isoformat() if r["traded_at"] else None}, src, h if h.get("price") else None)
        r["market_cap"] = got.get("marketCapCr")
        r["shares_day"] = date.fromisoformat(got["sharesDay"]) if got.get("sharesDay") else None
        r["cap_hold"] = capmove.with_notice(got, notices.get(sym))["capHold"] if got.get("capHold") else None      # type: ignore[index]
        _day_change(r, days)
        out["heldBack"] += bool(r["cap_hold"])
        out["heldCount"] += bool(r["market_cap"] and not src["marketCapCr"])
    return out


def _day_change(r: dict, days: List[str]) -> None:
    """The row's day change, left out over a bonus or split (capmove.no_change)."""
    from .. import capmove
    if r["change_pct"] is not None and capmove.no_change({"price": r["price"], "changePct": r["change_pct"], "asOf": r["traded_at"].isoformat() if r["traded_at"] else None,
                                                          "capHold": r.get("cap_hold")}, days):
        r["change_pct"] = None


async def _actions(conn, today: date) -> Dict[str, List[str]]:
    """{symbol: [record dates]} of the bonuses and splits announced, of the last weeks and to come (capmove.action_days)."""
    from .. import capmove
    told: Dict[str, List[dict]] = {}
    for r in await conn.fetch(ACTIONS_SQL, today - timedelta(days=capmove.ACTION_DAYS + NOTICE_DAYS)):
        told.setdefault(r["symbol"], []).append({"date": r["item_date"].isoformat(), "description": r["text"]})
    if not told:
        return {}
    read = {r["symbol"]: json.loads(r["days"]) if isinstance(r["days"], str) else r["days"] for r in await conn.fetch(REPORT_DAYS_SQL, sorted(told))}
    for s, a in told.items():         # a report built before a revised date still holds the first one: there the filings alone count
        if any("revised" in x["description"].lower() for x in a):
            read.pop(s, None)
    since = (today - timedelta(days=capmove.ACTION_DAYS)).isoformat()
    return {s: d for s, a in told.items() if (d := sorted({*capmove.action_days(a, today), *(x for x in read.get(s) or [] if x >= since)}))}


async def _notices(conn, held: Dict[str, dict]) -> Dict[str, List[dict]]:
    """The kept filings of the companies whose value is held back, around that day; a company with none kept is left out (then nothing is known)."""
    from .. import capmove
    since = {s: _quote(h)["capHold"]["since"] for s, h in held.items() if h.get("cap_hold")}
    if not since:
        return {}
    days = [date.fromisoformat(d) for d in since.values()]
    out: Dict[str, List[dict]] = {}
    for r in await conn.fetch(NOTICES_SQL, sorted(since), min(days) - timedelta(days=capmove.NOTICE_BEFORE), max(days) + timedelta(days=capmove.NOTICE_AFTER)):
        out.setdefault(r["symbol"], []).append({"date": r["item_date"].isoformat(), "description": r["text"]})
    return out


def fits(q: dict, r: dict) -> bool:
    """dhan.plausible against the newest price held: Dhan's previous close within 25% of that price, or of the close before it (its price less its
    day change), so a share that has moved more than 25% since this morning's close is not taken for a wrong match. Pure."""
    from ..dhan import plausible
    price, chg = r.get("price"), r.get("change_pct")
    if not price:
        return plausible(q, {})
    return plausible(q, {"price": price}) or (chg is not None and chg > -100 and plausible(q, {"price": price / (1 + chg / 100)}))


def _older(as_of: Optional[str], r: dict) -> bool:
    """Is a Dhan quote from an earlier day than the price held (or without a time, while the held one has one)? By the day, India time: two sources
    stamp the same close a few seconds apart, and there Dhan's change against the exchange's own previous close is the one wanted. Pure."""
    if r.get("traded_at") is None or not r.get("price"):
        return False
    try:
        return datetime.fromisoformat(as_of or "").astimezone(IST).date() < r["traded_at"].astimezone(IST).date()
    except (TypeError, ValueError):
        return True


async def dhan_overlay(records: List[dict], store, dhan_client, mixed: Any = ()) -> int:
    """Where Dhan answers, its exchange quote replaces the provider's price, day change and volume (the day change is against the exchange's own previous
    close, which is what other sites show); market cap moves with the price. A company Dhan does not match or answers implausibly
    for (against the newest price held: fits), or whose quote is older than that price, keeps what it has."""
    from .. import dhan
    if dhan_client is None or not dhan_client.configured or not records:
        return 0
    try:
        ids = await dhan.security_map(store, [r["symbol"] for r in records])
        raw = await dhan_client.quotes(sorted(set(ids.values())))
    except Exception:
        log.exception("Dhan quotes unavailable for the listing; the provider's figures are kept")
        return 0
    n = 0
    for r in records:
        q = dhan.to_quote(raw.get(ids.get(r["symbol"])) or {}) if r["symbol"] in ids else {}
        if not q or not q.get("price") or q.get("changePct") is None or _older(q.get("asOf"), r) or (r["symbol"] not in mixed and not fits(q, r)):
            continue
        if r["market_cap"] and r["price"]:
            r["market_cap"] = round(r["market_cap"] * q["price"] / r["price"], 2)
        r["price"], r["change_pct"] = q["price"], q["changePct"]
        if q.get("volume"):
            r["volume"] = q["volume"]
        if q.get("asOf"):
            try:
                r["traded_at"] = datetime.fromisoformat(q["asOf"])
            except ValueError:
                pass
        n += 1
    return n


async def at_close(store, closes: Dict[str, dict]) -> int:
    """Task #942: the stored rows brought to the official closes, between two listing runs: the same steps as a run, from the row itself. Returns how many moved."""
    from ..store import mixed_shares
    async with store.pool.acquire() as conn:
        held = {h["symbol"]: dict(h) for h in await conn.fetch(HELD_SQL)}
        records = [dict(h) for h in held.values()]
        before = {r["symbol"]: (r["price"], r["traded_at"]) for r in records}
        lay_closes(records, closes)
        records = [r for r in records if (r["price"], r["traded_at"]) != before[r["symbol"]]]
        if not records:
            return 0
        notices = await _notices(conn, held)
        actions = await _actions(conn, datetime.now(IST).date())
    mixed = await mixed_shares(store)
    own = {r["symbol"]: (r["market_cap"], r["shares_day"]) for r in records if r["symbol"] in mixed}      # its row may rest on the other share's price: no step to judge
    settle_counts(records, {}, {s: h for s, h in held.items() if s not in mixed}, notices, actions)
    for r in records:
        if r["symbol"] in own and r["market_cap"] is None:
            r["market_cap"], r["shares_day"] = own[r["symbol"]]
    async with store.pool.acquire() as conn:
        await conn.executemany("UPDATE listing_quotes SET price = $2, change_pct = $3, market_cap = $4, volume = $5, traded_at = $6, shares_day = $7, cap_hold = $8::jsonb, "
                               "updated_at = now() WHERE symbol = $1",
                               [(r["symbol"], r["price"], r["change_pct"], r["market_cap"], r["volume"], r["traded_at"], r["shares_day"],
                                 json.dumps(r["cap_hold"]) if r["cap_hold"] else None) for r in records])
    return len(records)


async def refresh_listing(client, store, force: bool = False, dhan_client=None) -> Dict[str, Any]:
    """Refresh the symbol list and every company's quote. Safe to run twice; refuses to replace good rows with a short or empty answer."""
    if not force:
        last = await last_refresh(store)
        if last is not None and (datetime.now(last.tzinfo) - last).total_seconds() < STALE_AFTER_HOURS * 3600:
            return {"skipped": "refreshed recently", "at": last.isoformat()}
    from ..worker import refresh_universe     # the symbol list first, so a newly listed company appears the same night
    await refresh_universe(client, store)
    async with store.pool.acquire() as conn:
        universe = {r["symbol"]: r["name"] for r in await conn.fetch("SELECT symbol, name FROM companies")}
    payload = await client.get("/quote", {}, timeout=90)   # with no symbol the provider answers with the whole market in one go
    records = parse(payload, universe)
    if len(records) < MIN_QUOTES or len(records) < MIN_SHARE * len(universe):
        log.warning("listing refresh refused: the provider sent %d quotes for %d listed companies; keeping the last good rows", len(records), len(universe))
        return {"refused": True, "quotes": len(records), "listed": len(universe)}
    async with store.pool.acquire() as conn:
        held = {h["symbol"]: dict(h) for h in await conn.fetch(HELD_SQL)}
        notices = await _notices(conn, held)
        try:
            actions = await _actions(conn, datetime.now(IST).date())
        except Exception:        # the prices are stored all the same
            log.exception("the record dates of bonuses and splits could not be read; this run goes without them")
            actions = {}
    from ..store import mixed_shares
    mixed = await mixed_shares(store)
    reports = await own_reports(store, mixed)
    hold_mixed(records, held, mixed, reports)      # task #936, first: nothing after it sees the list's figures for these shares
    lists = {r["symbol"]: {k: r[k] for k in ("price", "market_cap", "traded_at")} for r in records}
    kept = keep_newest(records, held)
    from_dhan = await dhan_overlay(records, store, dhan_client, mixed)
    from .. import officialclose
    at_close = lay_closes(records, await officialclose.load_safe(store))
    # a mixed share's count is its stored report's (hold_mixed): its row of the last run may rest on the other share's price, a step that is no bonus
    counts = settle_counts(records, lists, {s: h for s, h in held.items() if s not in mixed}, notices, actions)
    for r in records:
        if r["symbol"] in mixed:
            day = ((reports.get(r["symbol"]) or {}).get("quote") or {}).get("sharesDay")
            r["shares_day"] = date.fromisoformat(day) if day and r["market_cap"] else None
    rows = [(r["symbol"], r["price"], r["change_pct"], r["market_cap"], r["high52"], r["low52"], r["volume"], r["traded_at"], r["shares_day"],
             json.dumps(r["cap_hold"]) if r["cap_hold"] else None) for r in records]
    async with store.pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute("CREATE TEMP TABLE _lq (LIKE listing_quotes INCLUDING DEFAULTS) ON COMMIT DROP")
            await conn.copy_records_to_table("_lq", records=rows, columns=["symbol", "price", "change_pct", "market_cap", "high52", "low52", "volume", "traded_at", "shares_day", "cap_hold"])
            await conn.execute(
                "INSERT INTO listing_quotes (symbol, price, change_pct, market_cap, high52, low52, volume, traded_at, shares_day, cap_hold, updated_at) "
                "SELECT symbol, price, change_pct, market_cap, high52, low52, volume, traded_at, shares_day, cap_hold, now() FROM _lq "
                "ON CONFLICT (symbol) DO UPDATE SET price = EXCLUDED.price, change_pct = EXCLUDED.change_pct, market_cap = EXCLUDED.market_cap, "
                "high52 = EXCLUDED.high52, low52 = EXCLUDED.low52, volume = EXCLUDED.volume, traded_at = EXCLUDED.traded_at, "
                "shares_day = EXCLUDED.shares_day, cap_hold = EXCLUDED.cap_hold, updated_at = now()")
            await conn.execute("DELETE FROM listing_quotes WHERE updated_at < now()")   # not in tonight's list: no price rather than an old one
            # task #789: who was in tonight's list and who was not; a company missing for weeks no longer trades (screener/trading.py)
            stopped = await trading.record(conn)
            # a newer price than the stored all-time high raises it (the long history is only re-read every 90 days); one short UPDATE, no history scan
            await conn.execute("UPDATE price_history_long h SET ath = l.price, ath_date = (now() AT TIME ZONE 'Asia/Kolkata')::date FROM listing_quotes l "
                               "WHERE l.symbol = h.symbol AND h.ath IS NOT NULL AND l.price > h.ath")
    if actions:
        try:        # for the latest prices every page reads (livequote.read)
            await store.redis.set(ACTIONS_KEY, json.dumps(actions), ex=7 * 86400)
        except Exception:
            log.exception("the record dates were not shared")
    with_price = sum(1 for r in records if r["price"] is not None)
    log.info("listing refreshed: %d listed, %d quoted, %d with a price", len(universe), len(records), with_price)
    return {"listed": len(universe), "quoted": len(records), "withPrice": with_price, "fromDhan": from_dhan, "keptNewer": kept, "officialClose": at_close, **counts, "stoppedTrading": stopped}
