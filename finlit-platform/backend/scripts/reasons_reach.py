"""Read-only count for ask/reasons (the coordinator, 27 Dec 2026): for one quarter, which of three named companies FinLit holds a call
transcript for, and for how many of the Nifty 100 ask/reasons finds at least one stated reason.

    DATABASE_URL=... python scripts/reasons_reach.py [--quarter 2026-09-30] [--check MARUTI,ITC,HDFCBANK] [--out reach.json]

Only SELECTs: one pool of 2 connections, one company at a time (a bounded read each, as reasons() makes in an answer); it writes nothing to the
database and prints no document text beyond each found reason's first 80 characters. Per company: the documents held for the quarter by kind,
the reasons found (topic, direction, against, kind, speaker), or why none.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from finlit.ask import reasons as R  # noqa: E402

TOPICS = ["sales", "costs", "operating profit", "other income", "bad loans"]
HELD_SQL = ("SELECT kind, count(DISTINCT link) AS docs FROM doc_passages WHERE symbol = $1 AND filed > $2 AND filed <= $3 AND kind = ANY($4) "
            "GROUP BY kind")
NIFTY100_SQL = "SELECT symbol FROM index_members WHERE index_code = 'NIFTY100' ORDER BY symbol"


async def one(pool, sym: str, qe: date) -> dict:
    async with pool.acquire() as conn:
        held = {r["kind"]: int(r["docs"]) for r in await conn.fetch(HELD_SQL, sym, qe, qe + timedelta(days=R.WINDOW_DAYS), list(R.KINDS))}
    got = await R.reasons(pool, sym, qe.isoformat(), TOPICS)
    return {"symbol": sym, "held": held, "found": len(got),
            "reasons": [{"topic": g["topic"], "direction": g["direction"], "against": g["against"], "kind": g["kind"], "filed": g["filed"],
                         "page": g["page"], **({"speaker": g["speaker"]} if g.get("speaker") else {}),
                         **({"scope": g["scope"]} if g.get("scope") else {}), "start": g["text"][:80]} for g in got],
            **({} if got else {"why": "no document held for the quarter" if not held else "documents held, no sentence passed every rule"})}


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quarter", default="2026-09-30")
    ap.add_argument("--check", default="MARUTI,ITC,HDFCBANK")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    import asyncpg
    qe = date.fromisoformat(a.quarter)
    pool = await asyncpg.create_pool(os.environ["DATABASE_URL"], min_size=1, max_size=2)
    try:
        checks = [await one(pool, s.strip().upper(), qe) for s in a.check.split(",") if s.strip()]
        async with pool.acquire() as conn:
            members = [r["symbol"] for r in await conn.fetch(NIFTY100_SQL)]
        rows = [await one(pool, s, qe) for s in members]
    finally:
        await pool.close()
    out = {"quarter": qe.isoformat(), "checks": checks, "nifty100": len(members),
           "with_a_reason": sum(1 for r in rows if r["found"]),
           "with_a_document": sum(1 for r in rows if r["held"]),
           "with_a_transcript": sum(1 for r in rows if r["held"].get("Call transcript")),
           "companies": rows}
    print(json.dumps({k: v for k, v in out.items() if k != "companies"}, indent=1))
    if a.out:
        with open(a.out, "w") as f:
            json.dump(out, f, indent=1)


if __name__ == "__main__":
    asyncio.run(main())
