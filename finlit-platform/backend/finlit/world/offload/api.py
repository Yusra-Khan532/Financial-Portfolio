"""The offload routes (docs/WORLD.md, Part 24). The runner side signs with OFFLOAD_SECRET (contract.py); without it both answer 503 and say so.

    GET  /api/world/offload/export/{task}?run=&exp=&sig=[&fmt=csv]   the task's inputs as a gzip file (JSON, or CSV); HMAC-signed, expiring
    POST /api/world/offload/results/{task}                          a run's results (or its failure); HMAC of the body and time, five-minute
                                                                    window, idempotent by run id, schema-checked, written in one transaction
Console > Data health > Offloaded work, administrators only (role, sign-in code, Origin and CSRF checked):
    GET  /api/world/admin/offload                                    every task: where it runs, the run ledger, the results held, the setup
    POST /api/world/admin/offload/{task}/dispatch                    send it to its runner now (outside the NIGHT window too); audit log
    POST /api/world/admin/offload/{task}/fallback                    run the reduced version on the server now; audit log
"""
from __future__ import annotations

import json
import logging
import time
import zlib
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse

from ...auth.routes import Ctx, admin_ctx, fail, ip_of
from ...auth.service import audit
from . import contract, dispatch, ledger
from .tasks import TASKS, export_csv

log = logging.getLogger("finlit.world.offload")
SLOW_EXPORT_S = 5.0     # an export slower than this in the web route is logged (the website's statement limit is 10 s)

router = APIRouter(prefix="/api/world")
NO_STORE = {"Cache-Control": "no-store"}
MAX_BODY = 8 * 1024 * 1024          # compressed, as sent (api.py lets a signed post this large through its body limit)
MAX_INFLATED = 64 * 1024 * 1024


def _no(code: int, detail: str) -> JSONResponse:
    return JSONResponse({"status": "refused", "detail": detail}, status_code=code, headers=NO_STORE)


def _key():
    return contract.secret()


@router.get("/offload/export/{task}")
async def export(task: str, request: Request, run: str = "", exp: str = "", sig: str = "", fmt: str = "json") -> Response:
    key = _key()
    if key is None:
        return _no(503, "offload is not set up on this server (OFFLOAD_SECRET)")
    spec = TASKS.get(task)
    if spec is None:
        return _no(404, "no such offload task")
    bad = contract.check_export(key, task, run, exp, sig)
    if bad:
        return _no(*bad)
    if fmt not in ("json", "csv"):
        return _no(400, "fmt must be json or csv")
    store = request.app.state.store
    t0 = time.monotonic()
    kept, not_used = await ledger.stored_export(store.redis, task, run) if spec.precompute else (None, None)
    if not_used:
        log.warning("offload export %s: %s; built here", spec.name, not_used)      # the registry's name, never the request's text
    async with store.pool.acquire() as conn:
        if kept is not None:                     # built ahead by the dispatching job (ledger.precompute_export, for #899): served as it is
            raw, inputs = kept
        else:
            meta = await ledger.export_meta(conn, spec, run)
            raw, counts = await spec.export(conn, meta=meta, **({"store": store} if spec.needs_store else {}))
            inputs = counts["symbols"]
        why = await ledger.record_export(conn, spec, run, inputs)
    took = time.monotonic() - t0
    if took > SLOW_EXPORT_S:
        # for #899: the website's statement limit (10 s) is the export's too; one that comes near it is said, so it is made faster or built ahead
        # (Task.precompute) before it fails
        log.warning("offload export %s took %.1f s in the web route (%s)", spec.name, took, "built ahead" if kept is not None else "built here")
    if why:
        return _no(409, why)
    body = export_csv(raw) if fmt == "csv" else raw
    name = f"{task}-{run}.{fmt}.gz"
    return Response(content=body, media_type="application/gzip", headers={**NO_STORE, "Content-Disposition": f'attachment; filename="{name}"',
                                                                         "X-Export-Seconds": f"{took:.2f}",
                                                                         "X-Export-Built": "ahead" if kept is not None else "here"})


def _inflate(body: bytes) -> bytes:
    d = zlib.decompressobj(16 + zlib.MAX_WBITS)
    out = d.decompress(body, MAX_INFLATED)
    if d.unconsumed_tail:
        raise ValueError("too large once decompressed")
    return out


@router.post("/offload/results/{task}")
async def results(task: str, request: Request) -> Response:
    key = _key()
    if key is None:
        return _no(503, "offload is not set up on this server (OFFLOAD_SECRET)")
    spec = TASKS.get(task)
    if spec is None:
        return _no(404, "no such offload task")
    run, ts, sig = request.headers.get(contract.H_RUN, ""), request.headers.get(contract.H_TIME, ""), request.headers.get(contract.H_SIG, "")
    late = contract.check_time(ts)
    if late:
        return _no(401, late)
    body = await request.body()
    if len(body) > MAX_BODY:
        return _no(413, "too large")
    if not contract.check_results(key, task, run, ts, sig, body):
        return _no(401, "the signature does not match")
    try:
        raw = _inflate(body) if request.headers.get("content-encoding", "").lower() == "gzip" or body[:2] == b"\x1f\x8b" else body
        payload = json.loads(raw)
    except (ValueError, zlib.error):
        return _no(400, "the body is not JSON (plain or gzip)")
    if not isinstance(payload, dict) or payload.get("task") != task or payload.get("runId") != run:
        return _no(400, "the body's task and runId must match the address and X-Offload-Run")
    store = request.app.state.store
    async with store.pool.acquire() as conn:
        code, answer = await ledger.apply(conn, spec, run, payload)
    return JSONResponse(answer, status_code=code, headers=NO_STORE)


# ------------------------------------------------------------------------------------------------ Console
@router.get("/admin/offload")
async def admin_offload(request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    view = await ledger.admin_view(request.app.state.store.pool, datetime.now(timezone.utc))
    return Response(content=json.dumps(view, default=str).encode(), media_type="application/json", headers=NO_STORE)


@router.post("/admin/offload/{task}/{action}")
async def admin_action(task: str, action: str, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    if task not in TASKS:
        raise fail(404, "not_found", "No such offload task.")
    if action not in ("dispatch", "fallback"):
        raise fail(404, "not_found", "No such action.")
    store = request.app.state.store
    t0 = time.monotonic()
    result = await dispatch.run(store, only=task, force=action)
    out = result["tasks"].get(task, {})
    await audit(store.pool, ctx.user_id, f"offload_{action}", task, ip_of(request), outcome=out.get("action"), runId=out.get("runId") or (out.get("fallback") or {}).get("runId"))
    return JSONResponse({**result, "seconds": round(time.monotonic() - t0, 2)}, headers=NO_STORE)
