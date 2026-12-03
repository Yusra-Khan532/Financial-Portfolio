"""Status of the FinEdge capture (finedge_capture.py), read from the summary the job stores after every run (flows_meta finedge-capture:last).

  GET /api/admin/finedge-capture   administrators: the whole completeness report (per tier, endpoint and basis), failure reasons, history depth per
                                   endpoint, the weekly re-check and the last export's manifest.
  GET /api/jobs/finedge-capture    public and read-only, like /api/jobs/status: each tier export's file names and counts, and counts (planned, ok, empty, failed, split, pending, bytes, time
                                   left, the last run's calls and throttles) and FinEdge's own refusal texts behind failures (the key hidden), never
                                   an answer, a company's data or anything about the key.
"""
from __future__ import annotations

import json
from typing import Any, Dict

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response

from .auth.routes import NO_STORE, admin_ctx
from .finedge_capture import META_DAILY, META_EXPORT, META_LAST, META_LIMIT, META_PLAN, META_RECHECK, daily_report

router = APIRouter(prefix="/api")


def _out(body: Any) -> Response:
    return Response(content=json.dumps(body, default=str), media_type="application/json", headers=NO_STORE)


async def _metas(request: Request) -> Dict[str, Any]:
    from .flows import get_meta
    async with request.app.state.store.pool.acquire() as conn:
        return {k: await get_meta(conn, key) for k, key in (("last", META_LAST), ("plan", META_PLAN), ("recheck", META_RECHECK), ("export", META_EXPORT),
                                                            ("daily", META_DAILY), ("limit", META_LIMIT))}


@router.get("/admin/finedge-capture")
async def admin_status(request: Request, _ctx=Depends(admin_ctx)):
    return _out(await _metas(request))


@router.get("/jobs/finedge-capture")
async def public_status(request: Request):
    """Counts only (like /api/jobs/status): how far the capture is, how much is stored, whether the re-check matched and the export's counts."""
    m = await _metas(request)
    last = m["last"] or {}
    rep = last.get("report") or {}
    rc, ex = m["recheck"] or {}, m["export"] or {}
    totals = rep.get("totals") or {}
    state = "blocked" if (last.get("run") or {}).get("key_refused") else "done" if totals and not totals.get("pending") else "running" if totals else "not started"
    return _out({"at": last.get("at"), "state": state, "calls": (last.get("run") or {}).get("calls"), "totals": totals, "tiers": rep.get("tiers"),
                 "storedBytes": rep.get("storedBytes"), "etaHours": rep.get("etaHours"), "etaPlannedHours": rep.get("etaPlannedHours"),
                 "observedPerHour": rep.get("observedPerHour"),
                 "verification": {k: (rep.get("verification") or {}).get(k) for k in ("planned", "pending", "ok", "empty", "failed", "split")} if rep.get("verification") else None,
                 "lastRun": {"seconds": last.get("seconds"), **{k: (last.get("run") or {}).get(k) for k in ("calls", "throttled", "pauses", "throttledRun", "failed", "split", "yielded", "skipped")},
                             "notFinEdgeHost": bool((last.get("run") or {}).get("skippedHost"))},   # the host itself stays on the admin page
                 "failedReasons": rep.get("failedReasons"),
                 "daily": daily_report(m.get("daily"))[:7],       # each IST day: real calls and throttles an hour (the morning report)
                 "dailyLimit": {k: (m.get("limit") or {}).get(k) for k in ("at", "status", "day")} if m.get("limit") else None, "lastAnswerAt": rep.get("lastAnswerAt"),
                 "recheck": {k: rc.get(k) for k in ("at", "picked", "same", "changed", "unanswered")},
                 "export": {"created_at": ex.get("created_at"), "countsMatch": ex.get("countsMatch"),
                            "lines": sum(int(v.get("lines") or 0) for v in (ex.get("tiers") or {}).values()),
                            "tiers": {k: {x: v.get(x) for x in ("created_at", "manifest", "files", "lines", "expected", "countsMatch", "finedge_mode_left_at")}
                                      for k, v in sorted((ex.get("tiers") or {}).items())}}})
