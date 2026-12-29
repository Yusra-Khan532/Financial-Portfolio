"""Task #954: stored daily prices that are another share's. PREPARED: the commands that write wait for the owner's yes.

    python -m finlit.share_rows dry-run                 every row that would change, in a read-only transaction; prints the plan's code
    python -m finlit.share_rows apply --plan CODE       the repair, only while the plan is still the one the dry run printed
    python -m finlit.share_rows undo --run RUN          the way back
    python -m finlit.share_rows scan [--days 1150]      read-only: two symbols with the same traded volume on many days (a lead for a check, not a proof)

GATECH's candles hold GATECHDVR's rows on days from Nov 2023 to Feb 2024: the source serves them under GATECH's own id. The right rows are NSE's
(data/gatech_nse_2023_24.json). The rules:
  * A row is wrong only when its volume is what NSE has for the OTHER share that day and not what it has for this one. Nothing else is touched.
  * The source states older prices on today's shares, NSE's files as traded. The factor between them comes from the stored rows themselves, and every
    stored row of either share has to fit it to the paisa; otherwise nothing is changed.
  * A day this share did not trade on NSE has no right row: the wrong one goes. A day it traded that is not stored is only counted.
  * `loaded()` puts the same rule on what the nightly loader brings (candles.refresh), or its next full reload would bring the wrong rows back. It is quiet
    until the repair has run: only while the copies of a run stand (not undone) is a row replaced, so no stored row is ever written over without its copy.
Only `daily_candles` is written. The charts are built from it at the report's next rebuild; price_daily (500 days) does not reach back this far."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import logging
import pathlib
import uuid
from collections import defaultdict
from datetime import date, timedelta
from functools import lru_cache
from statistics import median
from typing import Any, Dict, Iterable, List, Mapping, Optional

log = logging.getLogger("finlit.share_rows")

FILES = {"GATECH": ("GATECHDVR", "gatech_nse_2023_24.json")}      # share -> (the share whose rows it holds, NSE's rows of both)
PRICES = ("open", "high", "low", "close")
MIN_FIT = 10            # stored rows that must be there to work the factor out
PAISA = 0.0101          # the source rounds to the paisa
SCAN_VOLUME, SCAN_DAYS = 1000, 5      # smaller volumes meet by chance; a chance pair does not come back on five days

# Made by the first `apply`, not by a migration: until then nothing exists.
COPIES = """CREATE TABLE IF NOT EXISTS share_row_copies (
    run uuid NOT NULL, symbol text NOT NULL, day date NOT NULL, was jsonb NOT NULL, now jsonb, copied_at timestamptz NOT NULL DEFAULT now(), undone_at timestamptz,
    PRIMARY KEY (run, symbol, day))"""


@lru_cache(maxsize=4)
def _file(name: str) -> Dict[str, Any]:
    return json.loads((pathlib.Path(__file__).parent / "data" / name).read_text())


def _iso(d: Any) -> str:
    return d.isoformat() if hasattr(d, "isoformat") else str(d)[:10]


def plan(symbol: str, rows: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    """What is wrong in one share's rows. {"rows": [{"day", "was", "now" (None: no trade that day)}], "k", "own", "unknown", "notStored", "why"}. Pure."""
    other, name = FILES[symbol]
    f = _file(name)
    own, theirs = f["days"][symbol], f["days"][other]
    here = {_iso(r["day"]): r for r in rows if f["from"] <= _iso(r["day"]) <= f["to"]}
    out: Dict[str, Any] = {"symbol": symbol, "other": other, "rows": [], "k": None, "own": 0, "unknown": [], "notStored": [d for d in own if d not in here], "why": None}
    wrong, fit = [], []
    for day, r in sorted(here.items()):
        mine, its = own.get(day), theirs.get(day)
        if mine and r.get("volume") == mine[4]:
            out["own"] += 1
            fit.append((day, r, mine))
        elif its and r.get("volume") == its[4]:
            wrong.append((day, r))
            fit.append((day, r, its))
        else:
            out["unknown"].append(day)
    if not wrong:
        return out
    # The dearer half of the rows says the factor best: a paisa is a large part of a price of one rupee.
    dear = sorted(fit, key=lambda x: -x[2][3])[:max(MIN_FIT, len(fit) // 2)]
    k = median(float(r["close"]) / nse[3] for _, r, nse in dear)
    off = [day for day, r, nse in fit if any(r.get(p) is None or abs(float(r[p]) - nse[i] * k) > PAISA for i, p in enumerate(PRICES))]
    if len(fit) < MIN_FIT or off:
        out["why"] = f"only {len(fit)} rows to work the factor out" if len(fit) < MIN_FIT else f"rows that do not fit one factor: {', '.join(off[:5])}"
        return out
    out["k"] = round(k, 4)
    for day, r in wrong:
        mine = own.get(day)
        out["rows"].append({"day": day, "was": {**{p: float(r[p]) for p in PRICES}, "volume": r["volume"]},
                            "now": {**{p: round(mine[i] * k + 1e-9, 2) for i, p in enumerate(PRICES)}, "volume": mine[4]} if mine else None})
    return out


def right(symbol: str, rows: List[dict]) -> List[dict]:
    """The loader's rows with another share's put right, where NSE's own file proves it; every other company's list comes back as it is. NSE's rows
    are in the repository: no request is made for any company. Never raises."""
    if symbol not in FILES:
        return rows
    try:
        p = plan(symbol, rows)
    except Exception:      # noqa: BLE001 - the nightly load goes on
        log.exception("daily candles of %s: the check for another share's rows failed", symbol)
        return rows
    if p["why"]:
        log.warning("daily candles of %s hold %s's rows, left as they came: %s", symbol, p["other"], p["why"])
    if p["unknown"]:
        log.warning("daily candles of %s: %d days match neither share in NSE's file, left as they came: %s", symbol, len(p["unknown"]), ", ".join(p["unknown"][:5]))
    fixed = {x["day"]: x["now"] for x in p["rows"]}
    return [r if _iso(r["day"]) not in fixed else {**r, **fixed[_iso(r["day"])]} for r in rows if fixed.get(_iso(r["day"]), r) is not None] if fixed else rows


async def loaded(store: Any, symbol: str, rows: List[dict]) -> List[dict]:
    """`right()` for the loader, once the repair of this share has run and was not undone. One small question, for GATECH alone. Never raises."""
    if symbol not in FILES:
        return rows
    try:
        async with store.pool.acquire() as conn:
            ran = await conn.fetchval("SELECT to_regclass('share_row_copies') IS NOT NULL") and await conn.fetchval(
                "SELECT EXISTS (SELECT 1 FROM share_row_copies WHERE symbol = $1 AND undone_at IS NULL)", symbol)
    except Exception:      # noqa: BLE001 - the nightly load goes on
        log.exception("daily candles of %s: whether its repair has run could not be read; its rows are taken as they came", symbol)
        return rows
    return right(symbol, rows) if ran else rows


def code_of(plans: List[Dict[str, Any]]) -> str:
    """What was approved is what runs."""
    return hashlib.sha256(json.dumps([[p["symbol"], p["rows"]] for p in plans], sort_keys=True).encode()).hexdigest()[:12]


ROWS = "SELECT day, open, high, low, close, volume FROM daily_candles WHERE symbol = $1 AND day BETWEEN $2 AND $3 ORDER BY day"
ROWS_LOCKED = "SELECT day, open, high, low, close, volume FROM daily_candles WHERE symbol = $1 AND day BETWEEN $2 AND $3 ORDER BY day FOR UPDATE"


async def _plans(conn: Any, lock: bool = False) -> List[Dict[str, Any]]:
    out = []
    for symbol, (_, name) in sorted(FILES.items()):
        f = _file(name)
        out.append(plan(symbol, [dict(r) for r in await conn.fetch(
            ROWS_LOCKED if lock else ROWS,
            symbol, date.fromisoformat(f["from"]), date.fromisoformat(f["to"]))]))
    return out


async def dry_run(conn: Any) -> Dict[str, Any]:
    async with conn.transaction(readonly=True):
        await conn.execute("SET LOCAL statement_timeout = '30s'")
        plans = await _plans(conn)
    return {"plan": code_of(plans), "changes": sum(len(p["rows"]) for p in plans), "removed": sum(1 for p in plans for r in p["rows"] if r["now"] is None), "shares": plans}


SUM = "SELECT count(*) AS n, md5(coalesce(string_agg(j, E'\\n' ORDER BY j), '')) AS md5 FROM ({}) s"


async def apply(conn: Any, code: str) -> Dict[str, Any]:
    """The repair in one transaction: copy, proof of the copy, change, proof of the change. Any difference undoes all of it."""
    run, out = uuid.uuid4(), []
    async with conn.transaction():
        await conn.execute("SET LOCAL lock_timeout = '5s'")
        await conn.execute("SET LOCAL statement_timeout = '60s'")
        plans = await _plans(conn, lock=True)
        if not any(p["rows"] for p in plans) or code_of(plans) != code:
            raise SystemExit("The rows are not the ones that were approved. Nothing was changed; run dry-run again.")
        await conn.execute(COPIES)
        for p in plans:
            if not p["rows"]:
                continue
            sym, days = p["symbol"], [date.fromisoformat(r["day"]) for r in p["rows"]]
            await conn.executemany("INSERT INTO share_row_copies (run, symbol, day, was, now) SELECT $1, d.symbol, d.day, to_jsonb(d), $4::jsonb FROM daily_candles d "
                                   "WHERE d.symbol = $2 AND d.day = $3", [(run, sym, day, None if r["now"] is None else json.dumps(r["now"])) for day, r in zip(days, p["rows"])])
            src = await conn.fetchrow(SUM.format("SELECT to_jsonb(d)::text AS j FROM daily_candles d WHERE d.symbol = $1 AND d.day = ANY($2::date[])"), sym, days)
            cop = await conn.fetchrow(SUM.format("SELECT was::text AS j FROM share_row_copies WHERE run = $1 AND symbol = $2"), run, sym)
            if tuple(src) != tuple(cop) or src["n"] != len(days):
                raise RuntimeError(f"the copy of {sym}'s rows is not the same as its source ({src['n']} rows, {cop['n']} copied); nothing was changed")
            await conn.executemany("UPDATE daily_candles SET open = $3, high = $4, low = $5, close = $6, volume = $7 WHERE symbol = $1 AND day = $2",
                                   [(sym, day, *(r["now"][x] for x in PRICES), r["now"]["volume"]) for day, r in zip(days, p["rows"]) if r["now"]])
            await conn.execute("DELETE FROM daily_candles WHERE symbol = $1 AND day = ANY($2::date[])", sym, [day for day, r in zip(days, p["rows"]) if r["now"] is None])
            out.append({"symbol": sym, "copied": cop["n"], "md5": cop["md5"], "changed": sum(1 for r in p["rows"] if r["now"]), "removed": sum(1 for r in p["rows"] if not r["now"])})
        left = await _plans(conn)
        if any(p["rows"] or p["why"] for p in left) or [p["own"] for p in left] != [p["own"] + sum(1 for r in p["rows"] if r["now"]) for p in plans]:
            raise RuntimeError("the rows are not right after the change; nothing was kept")
    return {"run": str(run), "shares": out}


async def undo(conn: Any, run: str) -> Dict[str, Any]:
    """Every row of a run back to its copy, where it is still as the repair left it. In one transaction; safe to run again. The loader's check
    goes quiet with it (`loaded`)."""
    back, changed = 0, 0
    async with conn.transaction():
        await conn.execute("SET LOCAL lock_timeout = '5s'")
        for c in await conn.fetch("SELECT symbol, day, was, now FROM share_row_copies WHERE run = $1 AND undone_at IS NULL ORDER BY symbol, day FOR UPDATE", uuid.UUID(run)):
            now = json.loads(c["now"]) if isinstance(c["now"], str) else c["now"]
            if now:
                await conn.execute("DELETE FROM daily_candles WHERE symbol = $1 AND day = $2 AND (open, high, low, close, volume) = ($3, $4, $5, $6, $7)",
                                   c["symbol"], c["day"], *(float(now[x]) for x in PRICES), now["volume"])
            ok = await conn.fetchval("INSERT INTO daily_candles SELECT r.* FROM share_row_copies c, jsonb_populate_record(NULL::daily_candles, c.was) r "
                                     "WHERE c.run = $1 AND c.symbol = $2 AND c.day = $3 ON CONFLICT DO NOTHING RETURNING 1", uuid.UUID(run), c["symbol"], c["day"])
            if ok:
                back += 1
                await conn.execute("UPDATE share_row_copies SET undone_at = now() WHERE run = $1 AND symbol = $2 AND day = $3", uuid.UUID(run), c["symbol"], c["day"])
            else:
                changed += 1
    return {"back": back, "changedSince": changed}


async def scan(conn: Any, days: int = 1150, pause: float = 0.05) -> List[Dict[str, Any]]:
    """Pairs of symbols with the same traded volume on SCAN_DAYS days or more. One small question per day through the day index, so nothing large is held."""
    pairs: Dict[tuple, List[str]] = defaultdict(list)
    for i in range(days + 1):
        day = date.today() - timedelta(days=days - i)
        if day.weekday() < 5:
            async with conn.transaction(readonly=True):
                await conn.execute("SET LOCAL statement_timeout = '10s'")
                for r in await conn.fetch("SELECT array_agg(symbol ORDER BY symbol) AS s FROM daily_candles WHERE day = $1 AND volume >= $2 GROUP BY volume HAVING count(*) > 1",
                                          day, SCAN_VOLUME):
                    for a, x in enumerate(r["s"]):
                        for y in r["s"][a + 1:]:
                            pairs[x, y].append(day.isoformat())
            await asyncio.sleep(pause)
    return [{"symbols": list(k), "days": len(v), "first": v[0], "last": v[-1]} for k, v in sorted(pairs.items(), key=lambda x: (-len(x[1]), x[0])) if len(v) >= SCAN_DAYS]


async def main(argv: Optional[List[str]] = None) -> None:
    p = argparse.ArgumentParser(description="Stored prices that are another share's (task #954). Writing waits for the owner's yes.")
    sub = p.add_subparsers(dest="do")
    sub.add_parser("dry-run")
    sub.add_parser("apply").add_argument("--plan", required=True)
    sub.add_parser("undo").add_argument("--run", required=True)
    sub.add_parser("scan").add_argument("--days", type=int, default=1150)
    a = p.parse_args(argv)
    from .config import Settings
    from .store import Store
    store = await Store.connect(Settings())
    try:
        async with store.pool.acquire() as conn:
            out = await (apply(conn, a.plan) if a.do == "apply" else undo(conn, a.run) if a.do == "undo" else scan(conn, a.days) if a.do == "scan" else dry_run(conn))
        print(json.dumps(out, indent=1))
    finally:
        await store.close()


if __name__ == "__main__":
    asyncio.run(main())
