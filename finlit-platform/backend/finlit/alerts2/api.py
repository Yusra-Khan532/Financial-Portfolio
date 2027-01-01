"""The Alerts feature's addresses (task #958), all for the signed-in member only and only while the feature is open to them (flag.check):

  GET    /api/alerts/v2                        everything the Alerts page needs, in one call
  GET    /api/alerts/v2/catalog                alerts.json, for the form (public, the same for everyone)
  GET    /api/alerts/v2/names?q=&for=          "Pick one": shares, ETFs, indices and funds
  GET    /api/alerts/v2/one?kind=&code=        one name: its alerts ("Already set"), its last price, whether the member holds or watches it
  POST   /api/alerts/v2/rules                  add an alert
  PATCH  /api/alerts/v2/rules/{id}             value, frequency, place, on or off
  DELETE /api/alerts/v2/rules/{id}             kept 30 days, so Undo and Sent still work
  POST   /api/alerts/v2/rules/{id}/restore     undo a delete
  PATCH  /api/alerts/v2/automatic/{alert}      turn on or off, change frequency or place
  PATCH  /api/alerts/v2/settings               pause, quiet hours, weekly time
  GET    /api/alerts/v2/sent?unread=&cursor=   Sent alerts, 30 at a time
  POST   /api/alerts/v2/sent/read              {"ids": [...]} or {"all": true}
  POST   /api/alerts/v2/community/joined       the member tapped Join

The pack's addresses are /api/alerts/...; they stand under /v2 because GET /api/alerts is today's list, which other pages read. Errors have the site's shape
({"detail": {"status": code, "detail": text}}) with the pack's codes and HTTP statuses. The WhatsApp addresses are in contacts.py.
"""
from __future__ import annotations

from typing import Any, List, Literal, Optional, Union

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import jsonx, wake
from ..auth.routes import NO_STORE, SYMBOL, Ctx, fail, limit, secure_ctx
from . import catalog, flag, instruments, newskinds
from . import service as svc

router = APIRouter(prefix="/api/alerts/v2")
Kind = Literal["stock", "fund", "etf", "index"]


def answer(body: Any, status: int = 200) -> Response:
    return Response(jsonx.dumps(body), media_type="application/json", headers=NO_STORE, status_code=status)


class RuleIn(BaseModel):
    target: Literal["all_stocks", "all_funds", "one"]
    kind: Optional[Kind] = None
    code: Optional[str] = Field(default=None, max_length=32)
    alert: str = Field(max_length=40)
    value: Optional[Union[int, float, str]] = None
    frequency: str = Field(max_length=8)
    channel: str = Field(max_length=12)


class RulePatch(BaseModel):
    value: Optional[Union[int, float, str]] = None
    frequency: Optional[str] = Field(default=None, max_length=8)
    channel: Optional[str] = Field(default=None, max_length=12)
    on: Optional[bool] = None


class AutoPatch(BaseModel):
    frequency: Optional[str] = Field(default=None, max_length=8)
    channel: Optional[str] = Field(default=None, max_length=12)
    on: Optional[bool] = None


class SettingsPatch(BaseModel):
    quiet_from: Optional[str] = Field(default=None, max_length=5)
    quiet_to: Optional[str] = Field(default=None, max_length=5)
    weekly_at: Optional[str] = Field(default=None, max_length=8)
    pause: Optional[str] = Field(default=None, max_length=8)


class ReadIn(BaseModel):
    ids: Optional[List[str]] = Field(default=None, max_length=200)
    all: bool = False


def clean_code(kind: Optional[str], code: Optional[str]) -> Optional[str]:
    """A share, ETF or index code in capitals, or a fund's number; anything else is not a name."""
    c = (code or "").strip().upper()
    if kind is None or not (c.isascii() and c.isdigit() and len(c) < 10 if kind == "fund" else SYMBOL.match(c)):
        raise fail(404, "unknown_name", "We could not find that name.")
    return str(int(c)) if kind == "fund" else c


class Conn:
    """One database connection for the request, after the switch was checked."""

    def __init__(self, request: Request, ctx: Ctx):
        self.cm, self.ctx = request.app.state.store.pool.acquire(), ctx

    async def __aenter__(self) -> Any:
        conn = await self.cm.__aenter__()
        try:
            await flag.check(conn, self.ctx)
        except BaseException:
            await self.cm.__aexit__(None, None, None)
            raise
        return conn

    async def __aexit__(self, *exc: Any) -> None:
        await self.cm.__aexit__(*exc)


async def _write(request: Request, ctx: Ctx) -> None:
    await limit(request, "alertw", ctx.user_id, 60, 600)


@router.get("")
async def get_page(request: Request, ctx: Ctx = Depends(secure_ctx)):
    from . import copyold
    async with Conn(request, ctx) as conn:
        await copyold.copy(conn, [ctx.user_id])              # an old alert set since the last copy shows at once
        return answer(await svc.page(conn, request.app.state.store.redis, ctx))


@router.get("/catalog")
async def get_catalog() -> Response:
    return Response(jsonx.dumps({**catalog.DATA, "news": newskinds.KINDS, "news_left_out": newskinds.LEFT_OUT}), media_type="application/json", headers={"Cache-Control": "public, max-age=3600"})


@router.get("/names")
async def get_names(request: Request, q: str = Query(max_length=80), only: Optional[Kind] = Query(None), ctx: Ctx = Depends(secure_ctx)):
    await limit(request, "alertnames", ctx.user_id, 120, 60)
    async with Conn(request, ctx) as conn:
        found = await instruments.search(conn, q, [only] if only else list(catalog.KINDS))
        prices = await instruments.last_prices(conn, request.app.state.store.redis, [(x["kind"], x["code"]) for x in found])
    return answer({"names": [{**x, "price": prices.get((x["kind"], x["code"]))} for x in found]})


@router.get("/one")
async def get_one(request: Request, kind: Kind = Query(), code: str = Query(max_length=32), ctx: Ctx = Depends(secure_ctx)):
    c = clean_code(kind, code)
    async with Conn(request, ctx) as conn:
        known = await instruments.find(conn, [(kind, c)])
        if (kind, c) not in known:
            raise fail(404, "unknown_name", "We could not find that name.")
        price = (await instruments.last_prices(conn, request.app.state.store.redis, [(kind, c)])).get((kind, c))
        mine = (await instruments.mine(conn, [ctx.user_id]))[str(ctx.user_id)]
        rows = await conn.fetch("SELECT * FROM alert_rules WHERE user_id = $1 AND deleted_at IS NULL AND kind = $2 AND code = $3 ORDER BY id DESC", ctx.user_id, kind, c)
    in_lists = c in {"stock": mine.stocks, "etf": mine.etfs, "fund": mine.funds, "index": []}[kind]
    return answer({"kind": kind, "code": c, "name": known[(kind, c)]["name"], "price": price, "in_lists": in_lists, "rules": [svc.rule_json(r, known) for r in rows]})


@router.post("/rules")
async def add_rule(request: Request, body: RuleIn, ctx: Ctx = Depends(secure_ctx)):
    await _write(request, ctx)
    fields = body.model_dump()
    if body.target == "one":
        fields["code"] = clean_code(body.kind, body.code)
    async with Conn(request, ctx) as conn:
        out = await svc.add(conn, request.app.state.store.redis, ctx, fields)
    await wake.set_alerts_flag(request.app.state.store.redis, True)          # an alert exists: the market-hours run must look
    return answer(out, 201)


@router.patch("/rules/{rid}")
async def change_rule(request: Request, rid: str, body: RulePatch, ctx: Ctx = Depends(secure_ctx)):
    await _write(request, ctx)
    fields = body.model_dump(exclude_unset=True)
    if not fields:
        raise fail(400, "nothing_to_change")
    async with Conn(request, ctx) as conn:
        out = await svc.change(conn, request.app.state.store.redis, ctx, svc.rule_id(rid), fields)
    if out["status"] == "on":
        await wake.set_alerts_flag(request.app.state.store.redis, True)
    return answer(out)


@router.delete("/rules/{rid}")
async def delete_rule(request: Request, rid: str, ctx: Ctx = Depends(secure_ctx)):
    await _write(request, ctx)
    async with Conn(request, ctx) as conn:
        await svc.delete(conn, ctx, svc.rule_id(rid))
    return answer({"status": "deleted"})


@router.post("/rules/{rid}/restore")
async def restore_rule(request: Request, rid: str, ctx: Ctx = Depends(secure_ctx)):
    await _write(request, ctx)
    async with Conn(request, ctx) as conn:
        return answer(await svc.restore(conn, ctx, svc.rule_id(rid)))


@router.patch("/automatic/{alert}")
async def change_auto(request: Request, alert: str, body: AutoPatch, ctx: Ctx = Depends(secure_ctx)):
    await _write(request, ctx)
    fields = body.model_dump(exclude_unset=True)
    if not fields:
        raise fail(400, "nothing_to_change")
    async with Conn(request, ctx) as conn:
        return answer(await svc.change_automatic(conn, ctx, alert, fields))


@router.patch("/settings")
async def change_settings(request: Request, body: SettingsPatch, ctx: Ctx = Depends(secure_ctx)):
    await _write(request, ctx)
    fields = body.model_dump(exclude_unset=True)
    if not fields:
        raise fail(400, "nothing_to_change")
    async with Conn(request, ctx) as conn:
        return answer(await svc.change_settings(conn, ctx, fields))


@router.get("/sent")
async def get_sent(request: Request, unread: bool = False, cursor: Optional[str] = Query(None, max_length=60), one: Optional[str] = Query(None, alias="id", max_length=24), ctx: Ctx = Depends(secure_ctx)):
    async with Conn(request, ctx) as conn:
        return answer(await svc.sent(conn, ctx, unread, cursor, one))


@router.post("/sent/read")
async def read_sent(request: Request, body: ReadIn, ctx: Ctx = Depends(secure_ctx)):
    if not body.all and not body.ids:
        raise fail(400, "nothing_to_change")
    async with Conn(request, ctx) as conn:
        return answer({"unread": await svc.read(conn, ctx, None if body.all else body.ids)})


@router.post("/community/joined")
async def community_joined(request: Request, ctx: Ctx = Depends(secure_ctx)):
    async with Conn(request, ctx) as conn:
        await svc.joined(conn, ctx)
    return answer({"tapped_join": True})
