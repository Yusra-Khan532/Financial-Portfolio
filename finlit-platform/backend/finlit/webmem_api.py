"""Console: where the website process's memory lives (21 Dec 2026, memory headroom). Administrators only (with their authenticator code), read-only,
nothing a member sees changes. Figures and code names only: never a key, a value, a member or a path inside the data.

  GET  /api/admin/memory[?deep=1]        the process figures, /proc/self/smaps by kind, Python's small-object pools and the last trace
                                         (finlit/webmem.py); with deep=1 also the biggest holders measured exactly (webmem.deep_holders)
  POST /api/admin/memory/trace?seconds=  starts one time-limited tracemalloc window (10 to 300 s; 202 at once, the result shows on the GET when done;
                                         409 while one runs). Each start is written to the audit log.

Why a background window and not a long request: Cloudflare ends a request after 100 seconds, and the window is meant to run for minutes.
"""
from __future__ import annotations

import asyncio
import json
import logging

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response

from . import webmem
from .auth.routes import NO_STORE, Ctx, admin_ctx, ip_of
from .auth.service import audit

log = logging.getLogger("finlit.webmem_api")
router = APIRouter(prefix="/api/admin/memory")
_TASKS: set = set()      # the running window's task, kept referenced so it is not collected before it ends


def _json(body: dict, status: int = 200) -> Response:
    return Response(content=json.dumps(body), status_code=status, media_type="application/json", headers=NO_STORE)


@router.get("")
async def memory(request: Request, deep: bool = Query(False), ctx: Ctx = Depends(admin_ctx)):
    """?deep=1 also measures the biggest holders exactly (webmem.deep_holders): a few seconds of CPU at most, in a thread."""
    body = await asyncio.to_thread(webmem.memory)
    body["trace"] = dict(webmem.TRACE)
    if deep:
        body["deep"] = await asyncio.to_thread(webmem.deep_holders)
    return _json(body)


@router.post("/trace")
async def start_trace(request: Request, seconds: int = Query(60, ge=webmem.TRACE_MIN_S, le=webmem.TRACE_MAX_S), ctx: Ctx = Depends(admin_ctx)):
    if webmem.TRACE.get("state") == "running":
        return _json({"ok": False, "status": "running", "trace": dict(webmem.TRACE)}, 409)
    await audit(request.app.state.store.pool, ctx.user_id, "admin_memory_trace", f"seconds:{seconds}", ip_of(request))

    async def run() -> None:
        try:
            await webmem.trace(seconds)
        except Exception:   # noqa: BLE001     # the GET shows "stopped" with the error's type
            log.warning("memory trace failed", exc_info=True)

    task = asyncio.get_running_loop().create_task(run())
    _TASKS.add(task)
    task.add_done_callback(_TASKS.discard)
    await asyncio.sleep(0)                        # let the window mark itself running before answering
    return _json({"ok": True, "trace": dict(webmem.TRACE)}, 202)
