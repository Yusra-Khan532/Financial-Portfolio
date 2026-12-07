"""Stored daily history of every MCX commodity (task #460): the nightly job `commodity-history` and GET /api/commodity-prices/history.

The job (`python -m finlit.worker refresh-commodity-history`)
  * records every contract of Dhan's instrument file in commodity_contracts_seen (kept after expiry, so a past day can be tied to its contract);
  * for each commodity asks Dhan's historical endpoint (/charts/historical, segment MCX_COMM, instrument FUTCOM, expiry code 0: the near-month series)
    for its near-month contract: about three years on first sight, afterwards only the days since the last stored one (five days of overlap, so a
    corrected candle replaces the old one), one call per commodity with a pause between calls;
  * keeps only finished sessions (days before today in India), and writes each day with the contract it belongs to (`attribute`).

A day is tied to a contract only when it is certain: the contract nearest to expiry on that day (expiry after the day, as the live card's rule), and only
when a contract of the same commodity that expired on or before that day has been seen too, so no unseen contract could have been nearer. Days
before that are written as 'dhan:continuous' with no contract: Dhan's near-month series joins one contract to the next at each expiry, and the data says so.
A day whose contract differs from the stored day before it is marked `roll`.

Resumable and polite: the commodities not yet done today go first, the run stops starting calls at --max-minutes, and each commodity's state is in
commodity_history_state. The probe says there is work while a commodity with a listed contract has not been brought up to date in the current job day
(05:00 IST to 05:00 IST, so the first run of a day comes after MCX's late close).
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from .commodity_calc import dec, q
from .commodity_specs import BY_CODE, CARDS, display

log = logging.getLogger("finlit.commodity_history")
IST = ZoneInfo("Asia/Kolkata")
SEGMENT = "MCX_COMM"
HISTORY_DAYS = 3 * 365 + 5         # about three years on first sight
OVERLAP_DAYS = 5
CALL_GAP = 1.5                     # seconds between two history calls (Dhan's data API allows several a second; this job is never in a hurry)
SOURCE_CONTRACT, SOURCE_CONTINUOUS = "dhan:near-month", "dhan:continuous"
RANGES = {"1M": 31, "6M": 183, "1Y": 366, "3Y": HISTORY_DAYS}
VER_KEY = "cmdh:ver"               # bumped after every write: the saved API answers are keyed by it
CACHE_S = 1800


def job_day(now: datetime) -> date:
    """The job's day: 05:00 IST to 05:00 IST, so a run just after midnight still counts for the evening session that just closed."""
    return (now.astimezone(IST) - timedelta(hours=5)).date()


def attribute(day: date, seen: List[dict]) -> Optional[dict]:
    """The contract of one commodity that was nearest to expiry on `day` (expiry after the day), or None when that is not certain: no seen contract of
    the commodity expired on or before the day, so an earlier contract we never saw may have been the near month."""
    if not any(c["expiry"] <= day for c in seen):
        return None
    later = [c for c in seen if c["expiry"] > day]
    return min(later, key=lambda c: c["expiry"]) if later else None


def _pos(v: Any) -> Optional[Decimal]:
    x = dec(v)
    return x if x is not None and x > 0 else None


def _count(v: Any) -> Optional[int]:
    x = dec(v)
    return int(x) if x is not None and x >= 0 else None


def shape_rows(code: str, asked: dict, candles: List[dict], seen: List[dict], today: date) -> List[tuple]:
    """Rows to write from one Dhan answer for the contract `asked`: finished sessions only, each with its contract, or none (continuous) when the day
    is not certainly that contract's. The roll flag is set afterwards over the whole stored series (`rolls`)."""
    out: List[tuple] = []
    for c in sorted(candles, key=lambda r: r["day"]):
        close = dec(c.get("close"))
        if c["day"] >= today or close is None or close <= 0:
            continue
        att = attribute(c["day"], seen)
        mine = att is not None and att["security_id"] == asked["security_id"]
        contract = asked["display_name"] if mine else None
        out.append((code, c["day"], contract, asked["security_id"], _pos(c.get("open")), _pos(c.get("high")), _pos(c.get("low")), close,
                    _count(c.get("volume")), _count(c.get("oi")),
                    SOURCE_CONTRACT if contract else SOURCE_CONTINUOUS, False))
    return out


def rolls(series: List[tuple]) -> Dict[date, bool]:
    """{day: roll} over one commodity's stored (day, contract) series, oldest first: a day is a roll when its contract is known and differs from the
    last earlier day whose contract is known. Days with no contract are never a roll (nothing is known to compare)."""
    out: Dict[date, bool] = {}
    prev = None
    for day, contract in series:
        out[day] = bool(contract and prev and contract != prev)
        if contract:
            prev = contract
    return out


UPSERT = ("INSERT INTO commodity_daily (code, day, contract, security_id, open, high, low, close, volume, oi, source, roll) "
          "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12) "
          "ON CONFLICT (code, day) DO UPDATE SET contract = EXCLUDED.contract, open = EXCLUDED.open, high = EXCLUDED.high, low = EXCLUDED.low, "
          "close = EXCLUDED.close, volume = EXCLUDED.volume, oi = EXCLUDED.oi, source = EXCLUDED.source, loaded_at = now() "
          "WHERE commodity_daily.security_id IS NOT DISTINCT FROM EXCLUDED.security_id")   # a stored day is corrected only from the same contract's series


async def record_contracts(conn) -> int:
    """Copy the instrument file's MCX contracts into commodity_contracts_seen (new ones only); returns how many the file holds."""
    n = await conn.fetchval("SELECT count(*) FROM dhan_commodity_contracts")
    await conn.execute("INSERT INTO commodity_contracts_seen (security_id, symbol, display_name, expiry) "
                       "SELECT security_id, symbol, display_name, expiry FROM dhan_commodity_contracts ON CONFLICT (security_id) DO NOTHING")
    return int(n or 0)


async def _bump(store) -> None:
    try:
        await store.redis.incr(VER_KEY)
    except Exception:
        log.warning("commodity history: cache stamp not bumped; saved answers expire on their own")


async def refresh(store, dhan, codes: Optional[List[str]] = None, days: int = HISTORY_DAYS, max_minutes: float = 12.0, now: Optional[datetime] = None,
                  gap: float = CALL_GAP) -> Dict[str, Any]:
    """Bring commodity_daily up to the last finished MCX session for every commodity (or `codes`). Never raises for one commodity: a failed call is
    counted and that commodity is first in line on the next run."""
    started = time.monotonic()
    now = now or datetime.now(timezone.utc)
    today, jd = now.astimezone(IST).date(), job_day(now)
    wanted = [c for c in CARDS if c["mcx"] and (codes is None or c["code"] in codes)]
    async with store.pool.acquire() as conn:
        listed = await record_contracts(conn)
        seen_rows = await conn.fetch("SELECT security_id, symbol, display_name, expiry FROM commodity_contracts_seen WHERE symbol = ANY($1::text[])",
                                     [c["mcx"] for c in wanted])
        live = await conn.fetch("SELECT security_id, symbol, display_name, expiry FROM dhan_commodity_contracts WHERE symbol = ANY($1::text[]) AND expiry > $2",
                                [c["mcx"] for c in wanted], today)
        state = {r["code"]: dict(r) for r in await conn.fetch("SELECT code, last_try, last_ok FROM commodity_history_state")}
        last = {r["code"]: r["day"] for r in await conn.fetch("SELECT code, max(day) AS day FROM commodity_daily GROUP BY code")}
    seen: Dict[str, List[dict]] = {}
    for r in seen_rows:
        seen.setdefault(r["symbol"], []).append(dict(r))
    near: Dict[str, dict] = {}
    for r in sorted(live, key=lambda r: r["expiry"]):
        near.setdefault(r["symbol"], dict(r))
    done_today = lambda code: bool(state.get(code, {}).get("last_ok")) and job_day(state[code]["last_ok"]) >= jd   # noqa: E731
    order = sorted(wanted, key=lambda c: (done_today(c["code"]), state.get(c["code"], {}).get("last_try") or datetime.min.replace(tzinfo=timezone.utc)))
    out: Dict[str, Any] = {"contractsInFile": listed, "asked": 0, "written": 0, "current": 0, "noContract": [], "empty": [], "failed": [], "left": 0, "codes": {}}
    for i, card in enumerate(order):
        code, sym = card["code"], card["mcx"]
        if codes is None and done_today(code):
            out["current"] += 1
            continue
        if time.monotonic() - started > max_minutes * 60:
            out["left"] = sum(1 for c in order[i:] if codes is not None or not done_today(c["code"]))
            break
        asked = near.get(sym)
        if asked is None:      # not in today's instrument file (MCX lists no contract for it now): nothing to ask, and not a failure
            out["noContract"].append(code)
            await _state(store, code, ok=True, rows=0, note="no contract in the instrument file", at=now)
            continue
        prev_day = last.get(code)
        start = prev_day - timedelta(days=OVERLAP_DAYS) if prev_day else today - timedelta(days=days)
        if out["asked"]:
            await asyncio.sleep(gap)
        out["asked"] += 1
        try:
            candles = await dhan.daily(asked["security_id"], SEGMENT, start, today + timedelta(days=1), instrument="FUTCOM", oi=True)
        except Exception as e:     # DhanError or a network fault: counted, retried on the next run (the probe still sees the commodity as not done)
            log.warning("commodity history: %s (%s) not loaded: %s", code, asked["display_name"], e)
            out["failed"].append(code)
            await _state(store, code, ok=False, rows=0, note=str(e)[:160], at=now)
            continue
        rows = shape_rows(code, asked, candles, seen.get(sym, []), today)
        rolled = 0
        if rows:
            async with store.pool.acquire() as conn:
                async with conn.transaction():
                    await conn.executemany(UPSERT, rows)
                    stored = await conn.fetch("SELECT day, contract, roll FROM commodity_daily WHERE code = $1 ORDER BY day", code)
                    flags = rolls([(r["day"], r["contract"]) for r in stored])
                    changed = [(code, r["day"], flags[r["day"]]) for r in stored if r["roll"] != flags[r["day"]]]
                    if changed:
                        await conn.executemany("UPDATE commodity_daily SET roll = $3 WHERE code = $1 AND day = $2", changed)
                    rolled = sum(1 for v in flags.values() if v)
        if not rows:
            out["empty"].append(code)
        out["written"] += len(rows)
        out["codes"][code] = {"contract": asked["display_name"], "rows": len(rows), "from": rows[0][1].isoformat() if rows else None,
                              "continuous": sum(1 for r in rows if r[10] == SOURCE_CONTINUOUS), "rollsStored": rolled}
        await _state(store, code, ok=True, rows=len(rows), note=None if rows else "Dhan returned no finished session", at=now)
    if out["written"]:
        await _bump(store)
    return out


async def _state(store, code: str, ok: bool, rows: int, note: Optional[str], at: datetime) -> None:
    """The run's own clock (refresh's `now`), not the database's: the job day it records is the one has_work and done_today compare with. With the database
    clock a run given another time (a test, a replay) was stamped with the real date, so from 8 Dec 2026 the test's "night 2" read as already done."""
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO commodity_history_state (code, last_try, last_ok, rows, note) VALUES ($1, $5::timestamptz, CASE WHEN $2 THEN $5::timestamptz END, $3, $4) "
                           "ON CONFLICT (code) DO UPDATE SET last_try = $5::timestamptz, last_ok = CASE WHEN $2 THEN $5::timestamptz ELSE commodity_history_state.last_ok END, "
                           "rows = $3, note = $4", code, ok, rows, note, at)


async def has_work(store, now: Optional[datetime] = None) -> bool:
    """The job's probe: a commodity with a contract in the instrument file has not been brought up to date in the current job day."""
    jd = job_day(now or datetime.now(timezone.utc))
    syms = [c["mcx"] for c in CARDS if c["mcx"]]
    async with store.pool.acquire() as conn:
        listed = {r["symbol"] for r in await conn.fetch("SELECT DISTINCT symbol FROM dhan_commodity_contracts WHERE symbol = ANY($1::text[])", syms)}
        ok = {r["code"]: r["last_ok"] for r in await conn.fetch("SELECT code, last_ok FROM commodity_history_state")}
    for c in CARDS:
        if c["mcx"] in listed and (ok.get(c["code"]) is None or job_day(ok[c["code"]]) < jd):
            return True
    return False


# ------------------------------------------------------------------------------------------------------------------ the answer

def shape_history(card: Dict[str, Any], rows: List[dict], rng: str) -> Dict[str, Any]:
    """The history answer: candles in the displayed unit (text, already rounded), the contract and source of each day, and the roll days."""
    dp = card["dp"]
    t = lambda v: None if v is None else q(display(card, Decimal(v)), dp)   # noqa: E731
    candles = [{"day": r["day"].isoformat(), "open": t(r["open"]), "high": t(r["high"]), "low": t(r["low"]), "close": t(r["close"]),
                "volume": r["volume"], "oi": r["oi"], "contract": r["contract"], "source": r["source"], "roll": r["roll"]} for r in rows]
    rolls, prev = [], None
    for r in rows:
        if r["roll"]:
            rolls.append({"day": r["day"].isoformat(), "from": prev, "to": r["contract"]})
        if r["contract"]:
            prev = r["contract"]
    cont = sum(1 for r in rows if r["source"] == SOURCE_CONTINUOUS)
    notes = []
    if cont:
        notes.append(f"{cont} of {len(rows)} days come from Dhan's continuous near-month series, which joins one contract to the next at each expiry; "
                     "the contract behind those days is not recorded.")
    if rolls:
        notes.append("The contract changed on the days marked as a roll; prices before and after a roll are of different contracts.")
    return {"code": card["code"], "name": card["name"], "group": card["group"], "range": rng, "unit": f"₹ per {card['per']}", "quoteUnit": f"₹ {card['mcx_unit']}",
            "source": "MCX futures price (via Dhan)", "series": "near-month futures, daily", "candles": candles, "rolls": rolls, "continuousDays": cont,
            "from": candles[0]["day"] if candles else None, "to": candles[-1]["day"] if candles else None, "notes": notes}


async def read(store, code: str, rng: str, today: Optional[date] = None) -> Dict[str, Any]:
    """The stored candles of one commodity for one range, from the database or the saved copy (keyed by the job's write stamp)."""
    card = BY_CODE[code]
    try:
        ver = await store.redis.get(VER_KEY)
        ver = ver.decode() if isinstance(ver, bytes) else (ver or "0")
    except Exception:
        ver = None
    key = f"cmdh:{ver}:{code}:{rng}"
    if ver is not None:
        try:
            hit = await store.redis.get(key)
            if hit:
                return json.loads(hit)
        except Exception:   # nosec B110 - the database answers instead
            pass
    since = (today or datetime.now(IST).date()) - timedelta(days=RANGES[rng])
    async with store.pool.acquire() as conn:
        rows = [dict(r) for r in await conn.fetch("SELECT day, contract, open, high, low, close, volume, oi, source, roll FROM commodity_daily "
                                                  "WHERE code = $1 AND day >= $2 ORDER BY day", code, since)]
    body = shape_history(card, rows, rng)
    if ver is not None:
        try:
            await store.redis.set(key, json.dumps(body), ex=CACHE_S)
        except Exception:   # nosec B110 - a cache miss next time, nothing else
            pass
    return body
