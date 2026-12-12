"""Task #656 (F): the admin report of the nightly fund check (finlit/fundcheck.py).

GET /api/admin/fund-checks   administrators: the latest run (when, how many checked, counts by figure and rule), the limits in use, the last 14 runs'
                             counts, and the failures by scheme, figure, source value, site value and days stale. Filters: figure, rule, kind (mf/etf),
                             q (name, house or code), limit (default 200, at most 1,000), offset. Longest stale first.
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from .auth.routes import NO_STORE, Ctx, admin_ctx

router = APIRouter()

FIGURES = ("nav", "aum", "ter", "r1y", "r3y", "r5y", "ret_1y", "ret_3y", "ret_5y", "price", "premium", "index")
RULES = ("stale", "late", "mismatch", "missing", "review")
LABELS = {"nav": "NAV", "aum": "Fund size (AUM)", "ter": "Expense ratio", "r1y": "1-year return", "r3y": "3-year return", "r5y": "5-year return",
          "ret_1y": "1-year price return", "ret_3y": "3-year price return", "ret_5y": "5-year price return", "price": "ETF price", "premium": "Premium to NAV",
          "index": "Index tracked"}
WHEN_FAILS = {"nav": "Amber date on the site; listed here", "aum": "Last good value kept with its month; listed here",
              "ter": "Shown as — with “Not published yet”; listed here", "returns": "Cell hidden on the list; listed here",
              "price": "The price's own date shown in grey", "premium": "To be reviewed before it is shown", "index": "Listed here"}


def _j(v: Any) -> Any:
    return json.loads(v) if isinstance(v, str) else v


def _iso(d) -> Optional[str]:
    return d.isoformat() if d else None


async def report(pool, figure: Optional[str] = None, rule: Optional[str] = None, kind: Optional[str] = None, q: Optional[str] = None,
                 limit: int = 200, offset: int = 0) -> Dict[str, Any]:
    from .mf import _meta
    where, args = [], []
    for col, v, allowed in (("figure", figure, FIGURES), ("rule", rule, RULES), ("kind", kind, ("mf", "etf"))):
        if v and v in allowed:
            args.append(v)
            where.append(f"{col} = ${len(args)}")
    if q and q.strip():
        args.append(f"%{q.strip()[:80]}%")
        where.append(f"(name ILIKE ${len(args)} OR house ILIKE ${len(args)} OR key ILIKE ${len(args)})")
    w = ("WHERE " + " AND ".join(where)) if where else ""
    async with pool.acquire() as conn:
        run = await _meta(conn, "fundcheck:run")
        job = await _meta(conn, "run:check-funds")
        limits = [dict(r) for r in await conn.fetch("SELECT param, value, unit, note FROM fund_check_limits ORDER BY param")]
        runs = await conn.fetch("SELECT run_at, counts, checked, seconds FROM fund_check_runs ORDER BY run_at DESC LIMIT 14")
        total = await conn.fetchval(f"SELECT count(*) FROM fund_check_findings {w}", *args)  # nosec B608 - fixed columns; values are bound
        rows = await conn.fetch(f"SELECT kind, key, figure, rule, name, house, source, source_value, site_value, source_date, site_date, days_stale, note, "  # nosec B608 - fixed columns; values are bound
                                f"first_seen, checked_at FROM fund_check_findings {w} ORDER BY days_stale DESC NULLS LAST, figure, rule, name "
                                f"LIMIT {int(limit)} OFFSET {int(offset)}", *args)
        houses = await conn.fetch("SELECT house, count(*) AS n FROM fund_check_findings WHERE house IS NOT NULL GROUP BY house ORDER BY n DESC LIMIT 15")
    return {"job": job, "latest": run, "limits": limits, "labels": LABELS, "whenFails": WHEN_FAILS,
            "runs": [{"at": r["run_at"].isoformat(timespec="seconds"), "counts": _j(r["counts"]), "checked": _j(r["checked"]), "seconds": r["seconds"]} for r in runs],
            "byHouse": [{"house": r["house"], "count": r["n"]} for r in houses],
            "total": total, "limit": limit, "offset": offset,
            "rows": [{"kind": r["kind"], "key": r["key"], "figure": r["figure"], "rule": r["rule"], "name": r["name"], "house": r["house"], "source": r["source"],
                      "sourceValue": r["source_value"], "siteValue": r["site_value"], "sourceDate": _iso(r["source_date"]), "siteDate": _iso(r["site_date"]),
                      "daysStale": r["days_stale"], "note": r["note"], "firstSeen": _iso(r["first_seen"]),
                      "link": f"/etfs/{r['key']}" if r["kind"] == "etf" else f"/funds/{r['key']}"} for r in rows]}


@router.get("/api/admin/fund-checks")
async def admin_route(request: Request, ctx: Ctx = Depends(admin_ctx), figure: Optional[str] = None, rule: Optional[str] = None,
                      kind: Optional[str] = None, q: Optional[str] = Query(None, max_length=80), limit: int = Query(200, ge=1, le=1000),
                      offset: int = Query(0, ge=0, le=1_000_000)):
    body = await report(request.app.state.store.pool, figure, rule, kind, q, limit, offset)
    return JSONResponse(json.loads(json.dumps(body, default=str)), headers=NO_STORE)
