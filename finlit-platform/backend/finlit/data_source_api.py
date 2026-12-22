"""Console > Data source (Part 13, 30 Nov 2026): administrators only (role admin, authenticator sign-in, Origin + CSRF on every change).

  GET  /api/admin/data-source               every dataset's mode and the source live now, the refused-key state, the switch log, the ready-to-switch
                                            summary (shadow nights), the worst differences, the jobs the platform will replace
  POST /api/admin/data-source/mode          one dataset: {dataset, mode, confirmNotReady}; FinLit Data or Frozen for a dataset that is not ready
                                            (fewer clean shadow nights than needed) answers 409 unless confirmNotReady is true (task #899)
  POST /api/admin/data-source/main          the main switch: {target: finedge | platform, includeNotReady}
  POST /api/admin/data-source/undo          {id}: back to the mode before that switch
  POST /api/admin/data-source/finedge-ok    FinEdge answers again: the safety net steps back
  POST /api/admin/data-source/compare       {symbol, statement, format: json | csv}: FinEdge and the platform side by side for one company
  POST /api/admin/data-source/reports       {symbol, statement}: queue the company report PDFs (Part 13R; the report-pdfs job makes them)
  GET  /api/admin/data-source/reports/{sym}       their status (queued, running, done, failed) and file names
  GET  /api/admin/data-source/reports/{sym}/zip   the latest PDFs (FinEdge, FinLit Data Platform, the comparison) and the comparison CSV, one zip

No key is ever in an answer: the platform key is shown only as set / not set."""
from __future__ import annotations

import json
import re
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field

from . import data_source as dsrc
from . import dataplatform as dp
from .auth.routes import NO_STORE, admin_ctx, ip_of, limit
from .auth.service import audit

router = APIRouter(prefix="/api/admin/data-source")
SYMBOL_RE = re.compile(r"^[A-Z0-9&\-_.]{1,32}$")


def _out(body: Any) -> Response:
    return Response(content=dp.redact_secrets(json.dumps(body, default=str)), media_type="application/json", headers=NO_STORE)


def _actor(ctx) -> str:
    return (ctx.email or ctx.user_id or "admin")[:120]


async def _state(request: Request) -> dict:
    store = request.app.state.store
    async with store.pool.acquire() as conn:
        st = await dsrc.load(conn)
        ready = await dsrc.readiness(conn)
        log = await dsrc.switch_log(conn)
        worst = await dsrc.worst_diffs(conn)
        from .flows import get_meta
        prio = await get_meta(conn, dsrc.META_PRIORITY) or {}
        srcs = await get_meta(conn, dsrc.META_SOURCES) or {}
    rows = st["rows"]
    summary = dp.summary_of({"modes": st["modes"], "refused": st["refused"]})
    for s in summary:
        r = rows.get(s["dataset"])
        s["changedBy"] = r["changed_by"] if r else None
        s["changedAt"] = r["changed_at"].isoformat(timespec="seconds") if r else None
    modes = {s["mode"] for s in summary}
    live = ("FinLit Data platform (safety net)" if st["refused"] and modes & {"finedge", "shadow"} and modes <= {"finedge", "shadow", "platform"} else
            "FinEdge" if modes == {"finedge"} else "FinLit Data platform" if modes == {"platform"} else "mixed")
    settings = request.app.state.settings
    from .jobs.registry import build_jobs
    import os
    jobs = {j.name: j.what for j in build_jobs(dict(os.environ))}
    return {"datasets": summary, "live": live, "refused": st["refused"], "platformKeySet": dp.platform_configured(settings),
            "platformUrl": settings.data_platform_base_url, "readyNights": dsrc.READY_NIGHTS, "readiness": ready, "log": log, "worstDiffs": worst,
            "replaces": [{"job": n, "what": jobs.get(n, "")} for n in dp.PLATFORM_REPLACES], "modes": list(dp.MODES),
            # for #899: the latest night's verdicts on the copied periods (data_source.priority_checks), None before the first
            "priority": ({"night": max(prio), "periods": prio[max(prio)]} if prio else None),
            # for #899: where the platform's answer for each dataset comes from (X-FDP-Source), the latest night (data_source.source_probe)
            "sources": ({"night": max(srcs), "datasets": srcs[max(srcs)]} if srcs else None)}


class ModeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dataset: str = Field(max_length=40)
    mode: Literal["finedge", "shadow", "platform", "frozen"]
    confirmNotReady: bool = False


# Task #899: the modes that take the dataset off FinEdge's live answers. Shadow still serves FinEdge (the platform is only compared in the
# background, and that is how a dataset becomes ready), so it needs no confirmation; FinEdge is the way back.
NEEDS_READY = ("platform", "frozen")


class MainIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target: Literal["finedge", "platform"]
    includeNotReady: bool = False


class UndoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: int = Field(ge=1)


class CompareIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    symbol: str = Field(min_length=1, max_length=32)
    statement: Literal["consolidated", "standalone"] = "consolidated"
    format: Literal["json", "csv"] = "json"


class ReportsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    symbol: str = Field(min_length=1, max_length=32)
    statement: Literal["both", "consolidated", "standalone"] = "both"


@router.get("")
async def state(request: Request, _ctx=Depends(admin_ctx)):
    return _out(await _state(request))


@router.post("/mode")
async def set_mode(body: ModeIn, request: Request, ctx=Depends(admin_ctx)):
    if body.dataset not in dp.DATASET_NAMES:
        raise HTTPException(status_code=422, detail="unknown dataset")
    if body.mode == "platform" and not dp.platform_configured(request.app.state.settings):
        raise HTTPException(status_code=422, detail="Set DATA_PLATFORM_API_KEY on the server first: without it the platform cannot be asked.")
    store = request.app.state.store
    if body.mode in NEEDS_READY and not body.confirmNotReady:
        async with store.pool.acquire() as conn:
            current = (await dsrc.load(conn))["modes"].get(body.dataset, "finedge")
            rd = next((x for x in await dsrc.readiness(conn) if x["dataset"] == body.dataset), None)
        if current != body.mode and not (rd and rd["ready"]):
            nights = f"{rd['cleanNights']} of {rd['needed']} clean nights" if rd else "no clean nights"
            label = rd["label"] if rd else body.dataset
            raise HTTPException(status_code=409, detail=f"{label} is not ready: {nights}. Confirm to switch it anyway (confirmNotReady).")
    await limit(request, "data_source", ctx.user_id or "admin", 60, 600)
    res = await dsrc.set_mode(store.pool, store.redis, _actor(ctx), body.dataset, body.mode)
    await audit(store.pool, ctx.user_id, "data_source_switch", f"{body.dataset}:{body.mode}{' +not-ready' if body.confirmNotReady else ''}", ip_of(request))
    return _out({**res, **await _state(request)})


@router.post("/main")
async def set_main(body: MainIn, request: Request, ctx=Depends(admin_ctx)):
    if body.target == "platform" and not dp.platform_configured(request.app.state.settings):
        raise HTTPException(status_code=422, detail="Set DATA_PLATFORM_API_KEY on the server first: without it the platform cannot be asked.")
    await limit(request, "data_source", ctx.user_id or "admin", 60, 600)
    store = request.app.state.store
    res = await dsrc.set_main(store.pool, store.redis, _actor(ctx), body.target, body.includeNotReady)
    await audit(store.pool, ctx.user_id, "data_source_main", f"{body.target}{' +not-ready' if body.includeNotReady else ''}", ip_of(request))
    return _out({**res, **await _state(request)})


@router.post("/undo")
async def undo(body: UndoIn, request: Request, ctx=Depends(admin_ctx)):
    await limit(request, "data_source", ctx.user_id or "admin", 60, 600)
    store = request.app.state.store
    try:
        res = await dsrc.undo(store.pool, store.redis, _actor(ctx), body.id, platform_ok=dp.platform_configured(request.app.state.settings))
    except PermissionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    await audit(store.pool, ctx.user_id, "data_source_undo", str(body.id), ip_of(request))
    return _out({**res, **await _state(request)})


@router.post("/finedge-ok")
async def finedge_ok(request: Request, ctx=Depends(admin_ctx)):
    await limit(request, "data_source", ctx.user_id or "admin", 60, 600)
    store = request.app.state.store
    await dsrc.clear_refused(store.pool, store.redis, _actor(ctx))
    await audit(store.pool, ctx.user_id, "data_source_finedge_ok", None, ip_of(request))
    return _out(await _state(request))


@router.post("/compare")
async def compare(body: CompareIn, request: Request, ctx=Depends(admin_ctx)):
    sym = body.symbol.strip().upper()
    if not SYMBOL_RE.match(sym):
        raise HTTPException(status_code=422, detail="unknown symbol")
    await limit(request, "data_source_compare", ctx.user_id or "admin", 20, 600)
    res = await dsrc.compare_company(request.app.state.settings, sym, body.statement)
    if body.format == "csv":
        text = dp.redact_secrets(dsrc.compare_csv(res))
        return Response(content=text, media_type="text/csv; charset=utf-8",
                        headers={**NO_STORE, "Content-Disposition": f'attachment; filename="finedge-vs-platform-{sym}.csv"'})
    return _out(res)


# ------------------------------------------------------------------------------------------------ Part 13R: the company report PDFs
def _report_symbol(symbol: str) -> str:
    sym = (symbol or "").strip().upper()
    if not SYMBOL_RE.match(sym):
        raise HTTPException(status_code=422, detail="unknown symbol")
    from . import report_job
    try:
        return report_job.safe_symbol(sym)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="unknown symbol") from exc


@router.post("/reports")
async def queue_reports(body: ReportsIn, request: Request, ctx=Depends(admin_ctx)):
    from . import report_job
    sym = _report_symbol(body.symbol)
    await limit(request, "data_source_reports", ctx.user_id or "admin", 20, 3600)
    try:
        st = await report_job.enqueue(request.app.state.store.pool, sym, body.statement, _actor(ctx))
    except OverflowError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    await audit(request.app.state.store.pool, ctx.user_id, "data_source_reports", f"{sym}:{body.statement}", ip_of(request))
    return _out({**st, "platformKeySet": dp.platform_configured(request.app.state.settings)})


@router.get("/reports/{symbol}")
async def report_status(symbol: str, request: Request, _ctx=Depends(admin_ctx)):
    from . import report_job
    sym = _report_symbol(symbol)
    return _out({**await report_job.status(request.app.state.store.pool, sym), "platformKeySet": dp.platform_configured(request.app.state.settings)})


@router.get("/reports/{symbol}/zip")
async def report_zip(symbol: str, request: Request, ctx=Depends(admin_ctx)):
    from . import report_job
    sym = _report_symbol(symbol)
    st = await report_job.status(request.app.state.store.pool, sym)
    import asyncio
    data = await asyncio.to_thread(report_job.zip_latest, sym, st)      # a few MB deflated: off the event loop
    if data is None:
        raise HTTPException(status_code=404, detail="No PDFs for this company yet: press Download PDFs and wait until they are made.")
    await audit(request.app.state.store.pool, ctx.user_id, "data_source_reports_download", sym, ip_of(request))
    name = f"{report_job._dir_name(sym)}-report-pdfs-{st.get('run')}.zip"
    return Response(content=data, media_type="application/zip", headers={**NO_STORE, "Content-Disposition": f'attachment; filename="{name}"'})
