"""Task #656 (F): the admin report of the nightly fund check (finlit/fundcheck.py).

GET /api/admin/fund-checks   administrators: the latest run (when, how many checked, counts by figure and rule), the limits in use, the last 14 runs'
                             counts, and the failures by scheme, figure, source value, site value and days stale. Filters: figure, rule, kind (mf/etf),
                             q (name, house or code), limit (default 200, at most 1,000), offset. Longest stale first.
POST /api/admin/fund-checks/premium/{symbol}     administrators (task #656 F2): mark an ETF's held premium to NAV as checked, with a note of what was
                             found (10 to 400 characters). The ETF page then shows the figure with "Checked by our team on <day>: <note>" while the
                             gap stays within the limit of the checked one (finlit/etf.py premium_gate). Logged in etf_premium_review_log.
DELETE /api/admin/fund-checks/premium/{symbol}   administrators: withdraw that check (the figure is held again while it is beyond the limit). Logged.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .auth.routes import NO_STORE, Ctx, admin_ctx, fail

router = APIRouter()

FIGURES = ("nav", "aum", "ter", "r1y", "r3y", "r5y", "ret_1y", "ret_3y", "ret_5y", "price", "premium", "index")
RULES = ("stale", "late", "mismatch", "missing", "review", "checked")
LABELS = {"nav": "NAV", "aum": "Fund size (AUM)", "ter": "Expense ratio", "r1y": "1-year return", "r3y": "3-year return", "r5y": "5-year return",
          "ret_1y": "1-year price return", "ret_3y": "3-year price return", "ret_5y": "5-year price return", "price": "ETF price", "premium": "Premium to NAV",
          "index": "Index tracked"}
WHEN_FAILS = {"nav": "Amber date on the site; listed here", "aum": "Last good value kept with its month; listed here",
              "ter": "Shown as — with “Not published yet”; listed here", "returns": "Cell hidden on the list; listed here",
              "price": "The price's own date shown in grey", "premium": "Held back until the team checks it, then shown with the team's note", "index": "Listed here"}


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


# ------------------------------------------------------------------------------------------------ task #656 (F2): the team's check of a wide premium

class PremiumCheck(BaseModel):
    note: str = Field(..., min_length=10, max_length=400)


async def _forget(app) -> None:
    """Every reader works the gate out again from the stored row: drop this process's ETF rows and the shared Redis copy (the next read reloads it
    from Postgres); other processes pick the change up within their two-minute copy."""
    from . import etf
    app.state.etf_cache = None
    try:
        await app.state.store.redis.delete(etf.ALL_KEY)
    except Exception:                                          # Redis is a cache here: the column in Postgres is what decides
        pass


@router.post("/api/admin/fund-checks/premium/{symbol}")
async def premium_check(request: Request, symbol: str, body: PremiumCheck, ctx: Ctx = Depends(admin_ctx)):
    from . import etf
    sym = symbol.strip().upper()
    if not etf.SYMBOL_RE.match(sym):
        raise fail(400, "bad_request", "Unknown ETF symbol.")
    note = " ".join(body.note.split())
    if len(note) < 10:
        raise fail(400, "bad_note", "Say in a few words what was checked (at least 10 characters).")
    pool = request.app.state.store.pool
    async with pool.acquire() as conn:
        lim = await etf.gate_limit(conn)
        r = await conn.fetchrow("SELECT symbol, nav_premium, nav_date FROM etf_funds WHERE symbol = $1 AND active", sym)
        if not r:
            raise fail(404, "unknown_etf", f"No ETF with the symbol {sym}.")
        p = r["nav_premium"]
        if p is None or abs(float(p)) <= lim:
            raise fail(409, "nothing_held", f"{sym}'s price and NAV are within {lim:g}% of each other: nothing is held, so there is nothing to check.")
        at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        rv = {"premium": round(float(p), 4), "navDate": r["nav_date"].isoformat() if r["nav_date"] else None, "note": note, "at": at}
        async with conn.transaction():
            await conn.execute("UPDATE etf_funds SET premium_review = $2::jsonb WHERE symbol = $1", sym, json.dumps(rv))
            await conn.execute("INSERT INTO etf_premium_review_log (symbol, action, premium, nav_date, note, by_email) VALUES ($1, 'checked', $2, $3, $4, $5)",
                               sym, float(p), r["nav_date"], note, ctx.email)
            await conn.execute("""UPDATE fund_check_findings SET rule = 'checked', note = $2 WHERE kind = 'etf' AND key = $1 AND figure = 'premium' AND rule = 'review'
                                  AND NOT EXISTS (SELECT 1 FROM fund_check_findings c WHERE c.kind = 'etf' AND c.key = $1 AND c.figure = 'premium' AND c.rule = 'checked')""",
                               sym, f"checked at {float(p):+.2f}%: shown with the team's note")
    await _forget(request.app)
    return JSONResponse({"symbol": sym, "premium": rv["premium"], "navDate": rv["navDate"], "note": note, "at": at, "shown": etf.checked_text(rv)}, headers=NO_STORE)


@router.delete("/api/admin/fund-checks/premium/{symbol}")
async def premium_uncheck(request: Request, symbol: str, ctx: Ctx = Depends(admin_ctx)):
    from . import etf
    sym = symbol.strip().upper()
    if not etf.SYMBOL_RE.match(sym):
        raise fail(400, "bad_request", "Unknown ETF symbol.")
    async with request.app.state.store.pool.acquire() as conn:
        r = await conn.fetchrow("SELECT premium_review FROM etf_funds WHERE symbol = $1", sym)
        if not r or r["premium_review"] is None:
            raise fail(404, "no_check", f"{sym} has no check to withdraw.")
        rv = _j(r["premium_review"]) or {}
        async with conn.transaction():
            await conn.execute("UPDATE etf_funds SET premium_review = NULL WHERE symbol = $1", sym)
            await conn.execute("INSERT INTO etf_premium_review_log (symbol, action, premium, nav_date, note, by_email) VALUES ($1, 'withdrawn', $2, $3, $4, $5)",
                               sym, rv.get("premium"), datetime.fromisoformat(rv["navDate"]).date() if rv.get("navDate") else None, rv.get("note"), ctx.email)
            await conn.execute("UPDATE fund_check_findings SET rule = 'review', note = 'check withdrawn: held back until the team checks it again' "
                               "WHERE kind = 'etf' AND key = $1 AND figure = 'premium' AND rule = 'checked'", sym)
    await _forget(request.app)
    return JSONResponse({"symbol": sym, "withdrawn": True}, headers=NO_STORE)
