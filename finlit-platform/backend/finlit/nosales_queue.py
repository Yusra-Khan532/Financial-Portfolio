"""Task #940, once after its release and by hand (never on the schedule): the stored reports whose Revenue was the company's other income
(normalize/sanity.py rule 2b) are put on the low queue, so their margins, growth rates, key figures and screener values are worked out again. The
statements themselves are already right on every read. Only those reports, at the lowest priority the worker has (Store.enqueue_low: taken only when
no visitor and no refresh waits, at most Store.LOW_MAX at a time), and no version bump. A rebuilt report no longer shows the fault in its stored
bytes, so running the command again queues only what is left, and nothing once all are done.

    python -m finlit.worker queue-no-sales            counts and names only, nothing queued
    python -m finlit.worker queue-no-sales --go       queues up to --max of them (default 250), the largest companies first"""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

from . import jsonx
from .normalize.sanity import no_sales_columns

BATCH = 100


def shows_other_income(financials: Any) -> bool:
    """Does this stored section (its own bytes, no rule applied) show other income as Revenue in a year or a quarter? Pure: tested."""
    for part in ("yearly", "quarterly"):
        pl = ((financials or {}).get(part) or {}).get("pl") or {}
        revenue = (pl.get("rows") or {}).get("revenue") or []
        if any(i < len(revenue) and revenue[i] is not None for i, _ in no_sales_columns(pl)):
            return True
    return False


async def affected(store: Any) -> List[Tuple[str, str]]:
    """[(symbol, statement)] of those reports, the largest by market value first; read a hundred at a time."""
    out: List[Tuple[str, str]] = []
    async with store.pool.acquire() as conn:
        keys = await conn.fetch(
            "SELECT s.symbol, s.statement FROM snapshots s LEFT JOIN LATERAL (SELECT max(market_cap) AS mc FROM scores WHERE symbol = s.symbol) m ON true "
            "WHERE s.section = 'financials' ORDER BY m.mc DESC NULLS LAST, s.symbol, s.statement")
    for i in range(0, len(keys), BATCH):
        part = keys[i:i + BATCH]
        async with store.pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT s.symbol, s.statement, s.body FROM unnest($1::text[], $2::text[]) k(symbol, statement) JOIN snapshots s "
                "ON s.symbol = k.symbol AND s.statement = k.statement AND s.section = 'financials'",
                [k["symbol"] for k in part], [k["statement"] for k in part])
        hit = {(r["symbol"], r["statement"]) for r in rows if shows_other_income(jsonx.loads(r["body"]))}
        out += [(k["symbol"], k["statement"]) for k in part if (k["symbol"], k["statement"]) in hit]
    return out


async def run(store: Any, go: bool = False, most: int = 250) -> Dict[str, Any]:
    found = await affected(store)
    queued = 0
    if go:
        for sym, statement in found:
            if queued >= most:
                break
            queued += bool(await store.enqueue_low(sym, statement))
    return {"reports": len(found), "queued": queued, "left": len(found) - queued, "reportList": [f"{s}|{st}" for s, st in found]}
