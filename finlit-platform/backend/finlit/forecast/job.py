"""Nightly job `forecast-calibrate` (python -m finlit.worker forecast-calibrate; docs/JOBS.md, docs/forecast/API.md).

Reads every company's stored financials (the default statement: consolidated where stored, else standalone; banks and lenders marked in the stored
summary use total income as revenue, as on the Outlook page), sizes each company by market value from the screener table, runs the walk-forward test of
the models the forecast page shows (accuracy.py) and replaces the rows of forecast_calibration in ONE transaction. A run that fails, or that finds
nothing to measure, writes nothing: the previous rows stay. Database only, no provider calls, numpy only.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Dict, List, Optional, Tuple

import asyncpg

from .. import jsonx
from ..normalize.sanity import no_sales_section
from . import accuracy as A
from . import backtest as BT

log = logging.getLogger("finlit.forecast.job")
STAMP_KEY = "forecast:calibrated-at"   # Redis: when the table was last replaced; part of the API's cache key, so a new run is served at once
BATCH = 100          # companies read from Postgres at a time (each financials section is tens of KB; only the series are kept)

COLUMNS = ("kind", "freq", "h", "size", "q_lo", "q_hi", "level", "n", "coverage", "mdape", "beats_naive_pct", "range_checked", "companies",
           "window_from", "window_to", "scaled_from", "method", "spread_floor", "spread_typical", "model")
LEGACY_COLUMNS = COLUMNS[:-1]   # before migration 248 (the model column): rows read without it are of accuracy.LEGACY_SHOWN
INSERT = ("INSERT INTO forecast_calibration (" + ", ".join(COLUMNS) + ", computed_at) VALUES ("   # nosec B608 - fixed column names
          + ", ".join(f"${i}" for i in range(1, len(COLUMNS) + 2)) + ")")


def default_statements(rows) -> Dict[str, str]:
    """{symbol: statement}: consolidated where its financials are stored, else standalone."""
    out: Dict[str, str] = {}
    for r in rows:
        sts = set(r["sts"] or [])
        if "consolidated" in sts:
            out[r["symbol"]] = "consolidated"
        elif "standalone" in sts:
            out[r["symbol"]] = "standalone"
    return out


async def size_map(store) -> Dict[str, str]:
    """{symbol: Large | Mid | Small} by market value rank, from the screener table (the API sizes a company from the same table)."""
    from ..screener.data import get_table
    t = await get_table(store)
    return A.sebi_sizes(t.symbols, t.cols.get("market_cap") or [])


async def load_companies(pool, sizes: Dict[str, str]) -> Tuple[List[BT.CompanyData], dict]:
    async with pool.acquire() as conn:
        listed = await conn.fetch("SELECT symbol, array_agg(statement) AS sts FROM snapshots WHERE section = 'financials' GROUP BY symbol ORDER BY symbol")
    pick = default_statements(listed)
    by_st: Dict[str, List[str]] = {}
    for sym, st in pick.items():
        by_st.setdefault(st, []).append(sym)
    out: List[BT.CompanyData] = []
    unreadable = 0
    for st, syms in sorted(by_st.items()):
        for i in range(0, len(syms), BATCH):
            chunk = syms[i:i + BATCH]
            async with pool.acquire() as conn:
                rows = await conn.fetch(
                    "SELECT f.symbol, f.body, (SELECT n.body::jsonb #>> '{dataQuality,isBank}' FROM snapshots n WHERE n.symbol = f.symbol "
                    "AND n.statement = f.statement AND n.section = 'summary') AS is_bank "
                    "FROM snapshots f WHERE f.section = 'financials' AND f.statement = $1 AND f.symbol = ANY($2::text[])", st, chunk)
            for r in rows:
                try:
                    fin = no_sales_section(jsonx.loads(r["body"]))     # tasks #940 and #944: as the forecast itself reads it
                except Exception:
                    unreadable += 1
                    continue
                out.append(BT.from_financials(r["symbol"], fin, sizes.get(r["symbol"], "Unknown"), lender=r["is_bank"] == "true"))
    info = {"companies": len(out), "consolidated": len(by_st.get("consolidated", [])), "standalone": len(by_st.get("standalone", [])),
            "unreadable": unreadable, "sized": sum(1 for c in out if c.size in A.SIZES)}
    return out, info


def compute(companies: List[BT.CompanyData]) -> Tuple[List[A.CalRow], dict]:
    rows = A.scored_rows(companies)
    cal = A.calibrate(rows)
    return cal, {"scored": len(rows), "companiesScored": len({r.symbol for r in rows})}


async def write(pool, cal: List[A.CalRow], redis=None) -> int:
    """Replace every row in one transaction: readers see the old rows until it commits, and a failure leaves them as they were. Then the new stamp
    goes to Redis (when Redis does not answer, the API's 10-minute copies simply run out)."""
    vals = [tuple(getattr(r, k) for k in COLUMNS) for r in cal]
    async with pool.acquire() as conn:
        async with conn.transaction():
            now = await conn.fetchval("SELECT now()")
            await conn.execute("DELETE FROM forecast_calibration")
            await conn.executemany(INSERT, [v + (now,) for v in vals])
    if redis is not None:
        try:
            await redis.set(STAMP_KEY, str(now))
        except Exception:
            log.warning("forecast calibration stamp not written to Redis")
    return len(vals)


async def read(pool) -> Tuple[Dict[Tuple[str, str, int, str], A.CalRow], Optional[str]]:
    """The stored table as {(kind, freq, h, size): CalRow} and when it was computed (ISO, UTC), or ({}, None) before the first run."""
    cols = COLUMNS
    try:
        async with pool.acquire() as conn:
            try:
                rows = await conn.fetch(f"SELECT {', '.join(cols)}, computed_at FROM forecast_calibration")  # nosec B608 - fixed column names
            except asyncpg.UndefinedColumnError:   # migration 248 not applied yet: the rows are of the models shown before it
                cols = LEGACY_COLUMNS
                rows = await conn.fetch(f"SELECT {', '.join(cols)}, computed_at FROM forecast_calibration")  # nosec B608 - fixed column names
    except asyncpg.UndefinedTableError:
        return {}, None
    table = {(r["kind"], r["freq"], r["h"], r["size"]): A.CalRow(**{k: r[k] for k in cols}) for r in rows}
    at = max((r["computed_at"] for r in rows), default=None)
    return table, (at.isoformat().replace("+00:00", "Z") if at else None)


async def run(store) -> dict:
    t0 = time.monotonic()
    try:
        sizes = await size_map(store)
    except Exception as exc:   # no table: every company is measured in 'All' only; said in the result
        log.exception("screener table not read: sizes unknown")
        sizes, size_error = {}, type(exc).__name__
    else:
        size_error = None
    companies, info = await load_companies(store.pool, sizes)
    t1 = time.monotonic()
    cal, stats = await asyncio.to_thread(compute, companies)
    t2 = time.monotonic()
    res = {**info, **stats, "sizeError": size_error, "loadSeconds": round(t1 - t0, 1), "testSeconds": round(t2 - t1, 1)}
    if not cal and not stats["scored"]:
        return {**res, "status": "failed", "written": 0,
                "reason": "No forecast could be tested (no stored financials with enough history); the previous rows are kept."}
    if not cal:   # results exist, but fewer than MIN_ROWS in the latest three outcome years (a small database): nothing to measure a range on
        return {**res, "status": "ok", "written": 0,
                "reason": f"Fewer than {A.MIN_ROWS} results in the latest {A.WINDOW_YEARS} outcome years for any horizon, so no range was measured; "
                          "the previous rows are kept."}
    res["written"] = await write(store.pool, cal, getattr(store, "redis", None))
    res["seconds"] = round(time.monotonic() - t0, 1)
    res["status"] = "ok"
    return res
