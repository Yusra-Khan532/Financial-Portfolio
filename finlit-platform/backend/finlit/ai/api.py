"""Console > AI quotas (Global Desk Part 23, docs/WORLD.md): the AI router's quota panel and provider table editor. Administrators only (role,
sign-in code, Origin and CSRF checked by admin_ctx).

    GET  /api/admin/ai-router                  every provider row with its state, calls used and left in its current day, the reserve, the
                                               per-minute count, the next reset, the last outcomes and canary score; the current order per task
                                               (with the provider in use now); the last canary runs; the card cache's size. Key NAMES only.
    PUT  /api/admin/ai-router/providers/{id}   edit a row: model id, caps, reset clock, data class, priority per task, on/off, note. Checked by
                                               providers.edit_problems (member data only where the kind allows it) and kept in the audit log
                                               (action ai_provider_edit, before and after).
    POST /api/admin/ai-router/canary           run the canary now (the same run as the daily ai-canary job, one minute at most); audited.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .. import jsonx
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from ..auth.routes import NO_STORE, Ctx, admin_ctx, fail, ip_of
from ..auth.service import audit
from . import canary, providers
from .quota import IST, Quota, RESERVE_SHARE

admin = APIRouter(prefix="/api/admin/ai-router")


def _iso(v: Optional[datetime]) -> Optional[str]:
    return v.astimezone(timezone.utc).isoformat() if v else None


def _reply(body: Any, status: int = 200) -> Response:
    return Response(content=jsonx.dumps(body, default=str), status_code=status, media_type="application/json", headers=NO_STORE)


def _row(r: Dict[str, Any], env, usage: Dict[str, Any]) -> Dict[str, Any]:
    k = providers.kind_of(r)
    state, detail = providers.readiness(r, env)
    if state == "ready" and usage.get("blocked"):
        state, detail = usage["blocked"]["outcome"], usage["blocked"]["detail"]
    elif state == "ready" and usage.get("cap") and usage.get("left") == 0:
        state, detail = "exhausted", "All of the day's calls used"
    elif state == "ready" and usage.get("cap") and usage.get("leftNow") == 0:
        state, detail = "reserve", "Only the brief's reserve is left"
    return {"id": r["id"], "provider": r["provider"], "providerLabel": k.label if k else r["provider"], "label": r["label"],
            "modelId": r["model_id"], "dailyCap": r["daily_cap"], "minuteCap": r["minute_cap"], "resetClock": r["reset_clock"],
            "dataClass": r["data_class"], "memberAllowed": bool(k and k.member_ok), "kindNote": k.why if k else "",
            "priorities": providers.priorities(r), "enabled": r["enabled"], "note": r["note"],
            "keyEnv": list(k.keys) if k else [], "keySet": providers.keys_set(k, env), "built": bool(k and k.style != "none"),
            "state": state, "stateDetail": detail, "usage": usage, "demoted": r["demoted"], "demotedReason": r["demoted_reason"],
            "canary": {"score": r["canary_score"], "prev": r["canary_prev"], "at": _iso(r["canary_at"])},
            "updatedBy": r["updated_by"], "updatedAt": _iso(r["updated_at"])}


async def state(store, env=None, now: Optional[datetime] = None) -> Dict[str, Any]:
    env = env if env is not None else providers.env_now()
    now = now or datetime.now(timezone.utc)
    rows = await providers.load(store.pool)
    q = Quota(getattr(store, "redis", None))
    brief_last = await q.brief_last()
    items = [_row(r, env, await q.usage(r, now, brief_last)) for r in rows]
    by_id = {i["id"]: i for i in items}
    tasks = []
    for t, label in providers.TASKS.items():
        member = t in providers.MEMBER_TASKS
        order = []
        for r in providers.order(rows, t):
            i = by_id[r["id"]]
            st = "public-only" if member and not providers.member_allowed(r) else i["state"]
            order.append({"id": r["id"], "label": r["label"], "priority": providers.priorities(r)[t], "state": st, "demoted": r["demoted"]})
        in_use = next((o["id"] for o in order if o["state"] == "ready"), None)
        tasks.append({"task": t, "label": label, "memberData": member, "order": order, "inUse": in_use})
    async with store.pool.acquire() as conn:
        runs = [dict(r) for r in await conn.fetch("SELECT run_at, provider_id, score, passed, total, demoted, note FROM ai_canary_runs ORDER BY run_at DESC, id DESC LIMIT 12")]
        cache = await conn.fetchrow("SELECT count(*) AS cards, count(*) FILTER (WHERE facts_only) AS facts_only FROM ai_cards")
    return {"asOf": now.isoformat(), "nowIst": now.astimezone(IST).strftime("%d %b %H:%M"), "providers": items, "tasks": tasks,
            "clocks": providers.CLOCKS, "taskLabels": providers.TASKS,
            "brief": {"lastRun": _iso(brief_last), "reserveShare": RESERVE_SHARE},
            "canary": {"runs": [{**r, "run_at": _iso(r["run_at"])} for r in runs], "lastRun": _iso(runs[0]["run_at"]) if runs else None},
            "cache": {"cards": cache["cards"], "factsOnly": cache["facts_only"]},
            "counts": {"providers": len(items), "ready": sum(1 for i in items if i["state"] == "ready"),
                       "keys": sorted({n for i in items for n in i["keyEnv"]})}}


@admin.get("")
async def get_state(request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    return _reply(await state(request.app.state.store))


class ProviderIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    modelId: Optional[str] = Field(default=None, max_length=120)
    dailyCap: Optional[int] = None
    minuteCap: Optional[int] = None
    resetClock: Optional[str] = None
    dataClass: Optional[str] = None
    priorities: Optional[Dict[str, int]] = None
    enabled: Optional[bool] = None
    note: Optional[str] = Field(default=None, max_length=300)
    reason: str = Field(default="", max_length=300)


COLUMNS = {"modelId": "model_id", "dailyCap": "daily_cap", "minuteCap": "minute_cap", "resetClock": "reset_clock", "dataClass": "data_class",
           "priorities": "priorities", "enabled": "enabled", "note": "note"}


@admin.put("/providers/{pid}")
async def edit_provider(pid: str, body: ProviderIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    store = request.app.state.store
    async with store.pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM ai_providers WHERE id = $1", pid)
    if row is None:
        raise fail(404, "not_found", "No such provider.")
    row = dict(row)
    given = {k: v for k, v in body.model_dump().items() if k in COLUMNS and v is not None}
    if "modelId" in given:
        given["modelId"] = given["modelId"].strip()
    bad = providers.edit_problems(row, given)
    if bad:
        return _reply({"status": "invalid", "detail": " ".join(bad)}, 422)
    before: Dict[str, Any] = {}
    after: Dict[str, Any] = {}
    sets: List[str] = []
    args: List[Any] = [pid]
    for k, v in given.items():
        col = COLUMNS[k]
        old = providers.priorities(row) if col == "priorities" else row[col]
        if old == v:
            continue
        before[k], after[k] = old, v
        args.append(jsonx.dumps(v).decode() if col == "priorities" else v)
        sets.append(f"{col} = ${len(args)}" + ("::jsonb" if col == "priorities" else ""))
    if sets:
        who = str(getattr(ctx, "email", None) or ctx.user_id)
        args.append(who)
        sql = f"UPDATE ai_providers SET {', '.join(sets)}, updated_by = ${len(args)}, updated_at = now() WHERE id = $1"   # nosec B608: columns from COLUMNS only
        async with store.pool.acquire() as conn:
            await conn.execute(sql, *args)
        await audit(store.pool, str(ctx.user_id), "ai_provider_edit", pid, ip_of(request), before=before, after=after, reason=body.reason)
    return _reply({"changed": sorted(after), **(await state(store))})


@admin.post("/canary")
async def run_canary(request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    store = request.app.state.store
    result = await canary.run(store, max_minutes=1.0)
    await audit(store.pool, str(ctx.user_id), "ai_canary_run", None, ip_of(request), status=result["status"], note=result.get("note", ""))
    return _reply({"result": result, **(await state(store))})
