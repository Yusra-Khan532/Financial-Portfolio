"""Status of the FinEdge capture (finedge_capture.py), read from the summary the job stores after every run (flows_meta finedge-capture:last).

  GET /api/admin/finedge-capture   administrators: the whole completeness report (per tier, endpoint and basis), failure reasons, history depth per
                                   endpoint, the weekly re-check and the last export's manifest.
  GET /api/jobs/finedge-capture    public and read-only, like /api/jobs/status: counts only (planned, ok, empty, failed, split, pending, bytes, time
                                   left, why the last run stopped), never an answer, a company's data or anything about the key.
"""
from __future__ import annotations

import json
from typing import Any, Dict

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response

from .auth.routes import NO_STORE, admin_ctx
from .finedge_capture import META_EXPORT, META_LAST, META_PLAN, META_RECHECK

router = APIRouter(prefix="/api")


def _out(body: Any) -> Response:
    return Response(content=json.dumps(body, default=str), media_type="application/json", headers=NO_STORE)


async def _metas(request: Request) -> Dict[str, Any]:
    from .flows import get_meta
    async with request.app.state.store.pool.acquire() as conn:
        return {k: await get_meta(conn, key) for k, key in (("last", META_LAST), ("plan", META_PLAN), ("recheck", META_RECHECK), ("export", META_EXPORT))}


@router.get("/admin/finedge-capture")
async def admin_status(request: Request, _ctx=Depends(admin_ctx)):
    return _out(await _metas(request))


@router.get("/jobs/finedge-capture")
async def public_status(request: Request):
    m = await _metas(request)
    last = m["last"] or {}
    rep = last.get("report") or {}
    rc, ex = m["recheck"] or {}, m["export"] or {}
    return _out({"at": last.get("at"), "stop": last.get("stop"), "lastRun": {k: (last.get("run") or {}).get(k) for k in ("calls", "ok", "empty", "failed", "split", "throttled")},
                 "totals": rep.get("totals"), "tiers": rep.get("tiers"), "storedBytes": rep.get("storedBytes"), "rawBytes": rep.get("rawBytes"),
                 "etaHours": rep.get("etaHours"), "plan": {k: (m["plan"] or {}).get(k) for k in ("at", "companies", "planned")},
                 "recheck": {k: rc.get(k) for k in ("at", "picked", "same", "changed")},
                 "export": {"created_at": ex.get("created_at"), "countsMatch": ex.get("countsMatch"),
                            "files": {t: {k: f.get(k) for k in ("lines", "expected", "bytes")} for t, f in (ex.get("files") or {}).items()}}})
