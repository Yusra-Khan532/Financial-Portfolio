"""Read-only (22 Dec 2026, for #899, B3 in docs/finlit-ai/FINEDGE-AFTER-26-DEC.md): of the top 2,500 companies and those a live deep report cites,
how many lack a captured core part in the FinEdge capture (worker.CORE_PARTS: profile, quote, annual P&L and balance sheet, daily quotes, the pr
ratios; finedge_plan state 'ok' for either basis), split into complete, pending (still to be captured), FinEdge sent nothing, and not planned,
with how many of the incomplete have no stored report now. After 26 Dec a company with no captured core part never rebuilds.

Run on the server (the session is READ ONLY; prints counts and symbol lists, writes nothing):
    bash /opt/finlit/src/finlit-platform/deploy/aws/deploy.sh compose exec -T app python scripts/b3_core_capture.py
"""
import asyncio
import json
import os

import asyncpg

from finlit.store import Store
from finlit.learn import cited

CORE = {"profile": "company-profile", "quote": "quote", "pl_annual": "financials:pl:annual", "bs_annual": "financials:bs:annual",
        "daily_quotes": "daily-quotes", "ratios_pr": "ratios:pr"}
TOP = 2500

async def main(dsn: str = ""):
    conn = await asyncpg.connect(dsn or os.environ["DATABASE_URL"])
    try:
        await conn.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
        ranked = [r["symbol"] for r in await conn.fetch(f"WITH ranked AS ({Store.RANKED}) SELECT symbol FROM ranked WHERE rn <= $1 ORDER BY rn", TOP)]  # nosec B608 - a constant
        cite = set(await cited.live_cited(conn))
        want = sorted(set(ranked) | cite)
        rows = await conn.fetch("SELECT symbol, endpoint, bool_or(state = 'ok') AS ok, bool_or(state = 'pending') AS pending, count(*) AS n "
                                "FROM finedge_plan WHERE symbol = ANY($1::text[]) AND endpoint = ANY($2::text[]) GROUP BY symbol, endpoint",
                                want, list(CORE.values()))
        have = {(r["symbol"], r["endpoint"]): r for r in rows}
        stored = {r["symbol"] for r in await conn.fetch("SELECT DISTINCT symbol FROM snapshots WHERE section = 'summary' AND symbol = ANY($1::text[])", want)}
        out = {}
        for s in want:
            gaps = {}
            for part, ep in CORE.items():
                r = have.get((s, ep))
                if r is None:
                    gaps[part] = "not planned"
                elif not r["ok"]:
                    gaps[part] = "pending" if r["pending"] else "FinEdge sent nothing"
            kind = "complete" if not gaps else ("pending" if "pending" in gaps.values() else ("not planned" if "not planned" in gaps.values() else "FinEdge sent nothing"))
            out[s] = (kind, gaps)
        topset, citeset = set(ranked), cite
        for label, group in (("top 2,500", topset), ("cited by a live deep report", citeset), ("either", set(want))):
            counts = {}
            for s in group:
                counts[out[s][0]] = counts.get(out[s][0], 0) + 1
            print(label, len(group), json.dumps(counts, sort_keys=True))
            print("  of those not complete, with no stored report now:", sum(1 for s in group if out[s][0] != "complete" and s not in stored))
        for kind in ("pending", "not planned", "FinEdge sent nothing"):
            syms = sorted(s for s in want if out[s][0] == kind)
            print(kind, len(syms), ",".join(syms[:400]))
            if syms:
                parts = {}
                for s in syms:
                    for p in out[s][1]:
                        parts[p] = parts.get(p, 0) + 1
                print("  by part:", json.dumps(parts, sort_keys=True))
    finally:
        await conn.close()

if __name__ == "__main__":
    asyncio.run(main())
