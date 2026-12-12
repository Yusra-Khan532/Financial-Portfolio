"""Task #655: the red flags as data (no page shows them yet; the task is backend only).

GET /api/mf/{code}/red-flags       one fund's flags from the latest nightly run: each with its ID, level, the fund's own value, the data date and a plain
                                   sentence, Critical first; the rules it is too young for ("Not enough history"); and the rules FinLit cannot work out,
                                   with the missing data field. No threshold and no rule logic is sent.
GET /api/admin/mf-red-flags        administrators: the latest run's counts per category, the 5-year back-test, the threshold table and the data gaps.
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response

from ..auth.routes import NO_STORE, Ctx, admin_ctx
from . import catalog

router = APIRouter()

NOT_RUN = "The red flags have not been worked out for this fund yet: they are worked out once a night from the stored NAVs, portfolios, assets and costs."


def _j(v: Any) -> Any:
    return json.loads(v) if isinstance(v, str) else v


def not_worked_out() -> list:
    return [{"id": g["id"], "title": g["title"], "missing": g["missing"]} for g in catalog.gaps() if g["state"] == "data"]


async def flags_for_code(conn, code: int) -> Optional[Dict[str, Any]]:
    s = await conn.fetchrow("SELECT code, name, family FROM mf_schemes WHERE code = $1", code)
    if s is None:
        return None
    r = await conn.fetchrow("SELECT code, ckey, flags, not_enough, n_red, n_amber, n_watch, n_critical, computed_at FROM mf_red_flags WHERE fkey = $1",
                            s["family"]) if s["family"] else None
    out: Dict[str, Any] = {"code": code, "name": s["name"], "notWorkedOut": not_worked_out(),
                           "source": "FinLit's own reading of AMFI NAVs, AMFI month-end AUM, fund-house portfolio disclosures and TER filings"}
    if r is None:
        return {**out, "flags": [], "notEnough": [], "unavailable": NOT_RUN}
    return {**out, "readFrom": r["code"], "category": r["ckey"], "computedAt": r["computed_at"].isoformat(timespec="seconds"),
            "counts": {"critical": r["n_critical"], "red": r["n_red"], "amber": r["n_amber"], "watch": r["n_watch"]},
            "flags": _j(r["flags"]) or [], "notEnough": _j(r["not_enough"]) or []}


@router.get("/api/mf/{code}/red-flags")
async def red_flags_route(request: Request, code: str) -> Response:
    from ..mf import _by_isin, cached_json, fail
    moved = await _by_isin(request, code, "/red-flags")
    if moved is not None:
        return moved
    try:
        c = int(code)
    except ValueError:
        raise fail(404, "not_found", "No mutual fund scheme has this code.")
    if not 0 < c < 10**7:
        raise fail(404, "not_found", "No mutual fund scheme has this code.")

    async def build():
        async with request.app.state.store.pool.acquire() as conn:
            got = await flags_for_code(conn, c)
        if got is None:
            raise fail(404, "not_found", "No mutual fund scheme has this code.")
        return got
    return await cached_json(request, "redflags", str(c), build)


async def admin_report(pool) -> Dict[str, Any]:
    from ..mf import _meta
    async with pool.acquire() as conn:
        run = await _meta(conn, "mfflags:run")
        bt = await _meta(conn, "mfflags:backtest")
        job = await _meta(conn, "run:refresh-mf-flags")
        n = await conn.fetchrow("SELECT count(*) AS funds, sum(n_critical) AS critical, sum(n_red) AS red, sum(n_amber) AS amber, sum(n_watch) AS watch, "
                                "max(computed_at) AS at FROM mf_red_flags")
        th = await conn.fetch("SELECT flag_id, asset_class, level, param, value, note FROM mf_flag_thresholds ORDER BY flag_id, asset_class, level, param")
        hist = await conn.fetch("SELECT kind, count(*) AS n, min(day) AS since FROM mf_flag_history GROUP BY kind ORDER BY kind")
    order = catalog.ORDER
    return {"job": job, "latest": run, "backtest": bt,
            "table": {"funds": n["funds"], "critical": n["critical"], "red": n["red"], "amber": n["amber"], "watch": n["watch"],
                      "at": n["at"].isoformat(timespec="seconds") if n["at"] else None},
            "rules": [{"id": r.id, "section": r.section, "title": r.title, "applies": r.applies, "cadence": r.cadence, "state": r.state,
                       "critical": r.id in catalog.CRITICAL_AT_RED} for r in catalog.RULES],
            "gaps": catalog.gaps(),
            "thresholds": sorted([dict(r) for r in th], key=lambda r: (order.get(r["flag_id"], -1), r["asset_class"], r["level"], r["param"])),
            "recorded": [{"kind": r["kind"], "rows": r["n"], "since": r["since"].isoformat()} for r in hist]}


@router.get("/api/admin/mf-red-flags")
async def admin_route(request: Request, ctx: Ctx = Depends(admin_ctx)):
    return JSONResponse(json.loads(json.dumps(await admin_report(request.app.state.store.pool), default=str)), headers=NO_STORE)
