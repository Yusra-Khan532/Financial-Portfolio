"""Status of the FinEdge capture (finedge_capture.py), read from the summary the job stores after every run (flows_meta finedge-capture:last).

  GET /api/admin/finedge-capture   administrators: the whole completeness report (per tier, endpoint and basis), failure reasons, history depth per
                                   endpoint, the weekly re-check and the last export's manifest.
  GET /api/jobs/finedge-export     public and read-only (13 Dec 2026; was 404, seen as 502 through Cloudflare): each tier's export (manifest, files,
                                   lines, expected, countsMatch), the partial exports, and the tiers half-way. Counts and file names only.
  GET /api/jobs/data-shadow        public and read-only (13 Dec 2026; was 404, seen as 502): each dataset's mode and its nightly comparison counts
                                   (clean nights, match rate, compared, failed). No difference values, no company data.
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
from .finedge_capture import (META_DAILY, META_EXPORT, META_EXPORT_PARTIAL_RUN, META_EXPORT_RUN, META_LAST, META_LIMIT, META_PLAN, META_RECHECK,
                              PARTIAL_FROM, daily_report)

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
                 # for #899: pending, finished in the last hour and the finish projected at that rate, as of the last run's end (finedge_capture.progress_line)
                 "progress": rep.get("progress"),
                 "verification": {k: (rep.get("verification") or {}).get(k) for k in ("planned", "pending", "ok", "empty", "failed", "split")} if rep.get("verification") else None,
                 "lastRun": {"seconds": last.get("seconds"), **{k: (last.get("run") or {}).get(k) for k in ("calls", "throttled", "pauses", "throttledRun", "failed", "split", "yielded", "skipped", "fromYear")},
                             "notFinEdgeHost": bool((last.get("run") or {}).get("skippedHost"))},   # the host itself stays on the admin page
                 "failedReasons": rep.get("failedReasons"),
                 "daily": daily_report(m.get("daily"))[:7],       # each IST day: real calls and throttles an hour (the morning report)
                 "dailyLimit": {k: (m.get("limit") or {}).get(k) for k in ("at", "status", "day")} if m.get("limit") else None, "lastAnswerAt": rep.get("lastAnswerAt"),
                 "recheck": {k: rc.get(k) for k in ("at", "picked", "same", "changed", "unanswered")},
                 "completeness": rep.get("completeness"),   # per endpoint: planned, captured, empty, failed (why), newest fetched_at; `complete`
                 "export": _export_view(ex)})


def _export_view(ex: Dict[str, Any]) -> Dict[str, Any]:
    return {"created_at": ex.get("created_at"), "countsMatch": ex.get("countsMatch"),
            "lines": sum(int(v.get("lines") or 0) for v in (ex.get("tiers") or {}).values()),
            "tiers": {k: {x: v.get(x) for x in ("created_at", "manifest", "files", "planFiles", "final", "lines", "expected", "countsMatch", "finedge_mode_left_at")}
                      for k, v in sorted((ex.get("tiers") or {}).items())},
            # 23 Dec 2026 (#899): a tier forced out while requests were still left to capture (manifest_tier<t>_..., partial: true, finished: false)
            "interim": {k: {x: v.get(x) for x in ("created_at", "manifest", "files", "planFiles", "lines", "expected", "countsMatch", "pendingAtExport", "leftToCapture")}
                        for k, v in sorted((ex.get("interim") or {}).items())},
            # a tier still being captured, exported as held (marked partial) so the platform can load it; the full export above supersedes it
            "partial": {k: {x: v.get(x) for x in ("created_at", "manifest", "files", "lines", "expected", "countsMatch", "pendingAtExport", "partial")}
                        for k, v in sorted((ex.get("partial") or {}).items())}}


def _half_way(run: Dict[str, Any]) -> Dict[str, Any]:
    return {k: {"stamp": v.get("stamp"), "parts": len(v.get("parts") or []), "lines": v.get("lines"), "expected": v.get("expected")}
            for k, v in sorted((run or {}).items()) if isinstance(v, dict)}


@router.get("/jobs/finedge-export")
async def export_status(request: Request):
    """The FinEdge capture export (finedge-export job): what is written, per tier, and what is half-way. Read from flows_meta only."""
    from .flows import get_meta
    async with request.app.state.store.pool.acquire() as conn:
        ex = await get_meta(conn, META_EXPORT) or {}
        run, prun, last = await get_meta(conn, META_EXPORT_RUN) or {}, await get_meta(conn, META_EXPORT_PARTIAL_RUN) or {}, await get_meta(conn, META_LAST) or {}
    tiers = ((last.get("report") or {}).get("tiers")) or {}
    return _out({**_export_view(ex), "inProgress": _half_way(run), "partialInProgress": _half_way(prun), "partialFrom": PARTIAL_FROM.isoformat(),
                 "captureLeft": {k: int(v.get("pending") or 0) for k, v in sorted(tiers.items())},
                 "rule": "each tier is exported once it has nothing left to capture; from partialFrom a tier still being captured is also exported as held, "
                         "marked partial (partial_manifest_tier<t>_<stamp>.json); the newest full export of each tier is kept"})


@router.get("/jobs/data-shadow")
async def shadow_status(request: Request):
    """The nightly shadow comparison (data-shadow job): each dataset's mode and its comparison counts. Never a difference value or a company."""
    import asyncpg
    from . import data_source
    async with request.app.state.store.pool.acquire() as conn:
        try:
            modes = {r["dataset"]: r["mode"] for r in await conn.fetch("SELECT dataset, mode FROM data_source_mode")}
            ready = await data_source.readiness(conn)
        except asyncpg.exceptions.UndefinedTableError:   # before migration 161
            modes, ready = {}, []
    datasets = [{"dataset": r["dataset"], "label": r["label"], "mode": modes.get(r["dataset"], "finedge"),
                 **{k: r.get(k) for k in ("cleanNights", "needed", "ready", "lastNight", "matchRate", "compared", "failed", "liveMatchRate")},
                 "nights": [{k: n.get(k) for k in ("night", "compared", "matched", "failed", "done", "clean")} for n in (r.get("nights") or [])]}
                for r in ready]
    return _out({"night": data_source.night_of().isoformat(), "shadow": sorted(d for d, m in modes.items() if m == "shadow"),
                 "datasets": datasets, "readyNights": data_source.READY_NIGHTS})
