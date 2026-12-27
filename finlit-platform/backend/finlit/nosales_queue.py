"""Tasks #940 and #944, once after their release and by hand (never on the schedule): the stored reports whose Revenue was the company's other income
(normalize/sanity.py rule 2b), or the second source's total income (rule 2c, task #944), are put on the low queue, so their margins, growth rates, key figures and screener values are worked out again. The
statements themselves are already right on every read. Only those reports, at the lowest priority the worker has (Store.enqueue_low: taken only when
no visitor and no refresh waits, at most Store.LOW_MAX at a time), and no version bump. A rebuilt report no longer shows the fault in its stored
bytes, so running the command again queues only what is left, and nothing once all are done.

    python -m finlit.worker queue-no-sales            counts and names only, nothing queued
    python -m finlit.worker queue-no-sales --go       queues up to --max of them (default 250), those whose newest period is wrong first, then by market value"""
from __future__ import annotations

import asyncio
import time
from typing import Any, Dict, List, Tuple

from . import jsonx
from .normalize.sanity import no_sales_columns, total_only_columns

BATCH = 100
PAUSE_S, LIMIT_S = 0.2, 300.0     # between batches; the whole reading, after which nothing is queued and the output says how far it came
clock = time.monotonic


def shows_other_income(financials: Any) -> bool:
    """Does this stored section (its own bytes, no rule applied) show other income, or the second source's total
    income, as Revenue in a year or a quarter? Pure: tested."""
    for part in ("yearly", "quarterly"):
        pl = ((financials or {}).get(part) or {}).get("pl") or {}
        revenue = (pl.get("rows") or {}).get("revenue") or []
        if any(i < len(revenue) and revenue[i] is not None for i, _ in no_sales_columns(pl)) or total_only_columns(pl):
            return True
    return False


def latest_wrong(financials: Any) -> bool:
    """Is the newest year or quarter among the figures that are wrong? Pure: tested."""
    for part in ("yearly", "quarterly"):
        pl = ((financials or {}).get(part) or {}).get("pl") or {}
        last = len(pl.get("periods") or []) - 1
        revenue = (pl.get("rows") or {}).get("revenue") or []
        if last in total_only_columns(pl) or any(i == last and i < len(revenue) and revenue[i] is not None for i, _ in no_sales_columns(pl)):
            return True
    return False


async def affected(store: Any) -> Tuple[List[Tuple[str, str, bool]], int, int]:
    """([(symbol, statement, newest period wrong)], reports read, reports stored) of those reports: the ones whose newest period is wrong first, then by market value; read a hundred
    at a time."""
    out: List[Tuple[str, str, bool]] = []
    async with store.pool.acquire() as conn:
        keys = await conn.fetch(
            "SELECT s.symbol, s.statement FROM snapshots s LEFT JOIN LATERAL (SELECT max(market_cap) AS mc FROM scores WHERE symbol = s.symbol) m ON true "
            "WHERE s.section = 'financials' ORDER BY m.mc DESC NULLS LAST, s.symbol, s.statement")
    started, read = clock(), 0
    for i in range(0, len(keys), BATCH):          # by key, a hundred named rows a time: each report is unpacked once
        if i:
            await asyncio.sleep(PAUSE_S)
        if clock() - started > LIMIT_S:
            break
        part = keys[i:i + BATCH]
        async with store.pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT s.symbol, s.statement, s.body FROM unnest($1::text[], $2::text[]) k(symbol, statement) JOIN snapshots s "
                "ON s.symbol = k.symbol AND s.statement = k.statement AND s.section = 'financials'",
                [k["symbol"] for k in part], [k["statement"] for k in part])
        hit = {}
        for r in rows:
            fin = jsonx.loads(r["body"])
            if shows_other_income(fin):
                hit[(r["symbol"], r["statement"])] = latest_wrong(fin)
        out += [(*k, hit[k]) for k in ((x["symbol"], x["statement"]) for x in part) if k in hit]
        read += len(part)
    return sorted(out, key=lambda x: not x[2]), read, len(keys)     # stable: by market value inside each half


async def past_builds(store: Any) -> Dict[str, Any]:
    """What a build of one report took on this server in the last 14 days: how many, seconds (middle and the slowest tenth), requests to the provider."""
    async with store.pool.acquire() as conn:
        r = await conn.fetchrow(
            "SELECT count(*) AS n, percentile_cont(0.5) WITHIN GROUP (ORDER BY duration_ms) AS mid, percentile_cont(0.9) WITHIN GROUP (ORDER BY duration_ms) AS slow, "
            "percentile_cont(0.5) WITHIN GROUP (ORDER BY calls) AS calls FROM ingest_runs WHERE status IN ('ok', 'warnings') AND started_at > now() - interval '14 days'")
    return {"builds": int(r["n"] or 0), "secondsMiddle": round((r["mid"] or 0) / 1000, 1), "secondsSlowTenth": round((r["slow"] or 0) / 1000, 1),
            "requestsMiddle": r["calls"]}


async def run(store: Any, go: bool = False, most: int = 250) -> Dict[str, Any]:
    found, read, stored = await affected(store)
    queued = 0
    if go and read == stored:                     # never from half a list: the order would be wrong
        for sym, statement, _ in found:
            if queued >= most:
                break
            queued += bool(await store.enqueue_low(sym, statement))
    return {**({"stoppedEarly": f"stopped early, {read} of {stored} read, nothing queued"} if read < stored else {}), "reports": len(found), "newestPeriodWrong": sum(x[2] for x in found), "queued": queued, "left": len(found) - queued,
            "pastBuilds": await past_builds(store), "reportList": [f"{s}|{st}" for s, st, _ in found]}
