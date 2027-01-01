"""My investments report's addresses (task #957), all for the signed-in member only:

  GET    /api/me/report                 the report from the member's own saved lists; ETag; private, no-store
  GET    /api/me/report?copy=2026-12    a month-end copy as it was, cut to the plan of today
  GET    /api/me/reports                the copies, newest first
  DELETE /api/me/reports                removes them: only from Clear portfolio, when the member said yes

No address takes a member, and the page sends no holdings. While the switch `my_report` is off only administrators get an answer.

The answer worked out is kept in Redis for at most three hours, for this member alone: the key holds the member, the view, the plan's rights, a keyed hash of
the saved lists, the price day, the date and the last copy, so any change makes a new answer; the text is encrypted with the server's key, because it holds
the member's quantities (the owner's rule of 13 Dec 2026 on kept portfolio answers). Without Redis it is worked out each time.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import re
from datetime import date, datetime
from typing import Any, List, Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response

from .. import jsonx
from ..auth import crypto
from ..auth.entitlements import in_area
from ..auth.routes import Ctx, fail, ip_of, secure_ctx, user_ctx
from ..myinvest.api import is_gold
from . import build, copies

log = logging.getLogger("finlit.myreport")
router = APIRouter(prefix="/api")
HEADERS = {"Cache-Control": "private, no-store", "Vary": "Cookie"}
KEEP_SECONDS = 3 * 3600          # filings of the same day show within this time
MONTH = re.compile(r"^20\d{2}-(0[1-9]|1[0-2])$")

LISTS_SQL = """
SELECT md5(concat_ws('|',
  (SELECT portfolio::text FROM user_state WHERE user_id = $1),
  (SELECT string_agg(concat_ws(',', h.code, h.folio, l.units, l.invested, l.bought_on, l.side, l.pf), ';' ORDER BY h.code, h.folio, l.pos, l.id)
     FROM mf_holdings h LEFT JOIN mf_holding_lots l ON l.holding_id = h.id WHERE h.user_id = $1),
  (SELECT string_agg(concat_ws(',', symbol, qty), ';' ORDER BY symbol) FROM etf_holdings WHERE user_id = $1),
  (SELECT string_agg(concat_ws(',', symbol, side, qty, price, bought_on, pf), ';' ORDER BY symbol, pos, id) FROM etf_lots WHERE user_id = $1),
  (SELECT max(s.nav_date)::text FROM mf_holdings h JOIN mf_schemes s ON s.code = h.code WHERE h.user_id = $1),
  (SELECT max(f.price_date)::text FROM etf_holdings e JOIN etf_funds f ON f.symbol = e.symbol WHERE e.user_id = $1)))"""


async def named(pool: Any, ctx: Ctx) -> List[str]:
    """["my_report"] in /api/auth/me when the report is open to this member (the switch, or an administrator), so the site knows whether to show the ways to it."""
    if not ctx.authed:
        return []
    if getattr(ctx, "role", None) == "admin":
        return [copies.FLAG]
    try:
        async with pool.acquire() as conn:
            return [copies.FLAG] if await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", copies.FLAG) else []
    except Exception:          # no table yet, or a database hiccup: signing in never waits on this
        return []


async def _open(request: Request, ctx: Ctx) -> None:
    """The switch, the plan and the limit, in that order."""
    async with request.app.state.store.pool.acquire() as conn:
        on = bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", copies.FLAG))
    if not on and getattr(ctx, "role", None) != "admin":
        raise fail(404, "not_found")
    if not (in_area(ctx, "eq") or in_area(ctx, "mf")):
        raise fail(403, "plan_required", "My investments report is part of the portfolio plans.", plan="combined")


def _answer(request: Request, body: bytes) -> Response:
    tag = '"' + hashlib.blake2b(body, digest_size=10).hexdigest() + '"'
    if request.headers.get("if-none-match") == tag:
        return Response(status_code=304, headers={**HEADERS, "ETag": tag})
    return Response(body, media_type="application/json", headers={**HEADERS, "ETag": tag})


async def _limited(request: Request, ctx: Ctx) -> Optional[Response]:
    ok, retry = await request.app.state.limiter.hit("me_report", f"{ip_of(request)}|{ctx.user_id}", 30, 60, fail_open=False)
    if ok:
        return None
    return Response(jsonx.dumps({"status": "rate_limited", "detail": "Too many requests. Please wait and try again.", "retryAfter": retry}), status_code=429, media_type="application/json",
                    headers={"Retry-After": str(retry), "Cache-Control": "no-store"})


def _opens(ctx: Ctx) -> str:
    """The view of a kept copy: by the plan alone. What is on the lists today says nothing about the month of the copy."""
    return build.view_of(in_area(ctx, "eq"), in_area(ctx, "mf"), True, True) or "eq"


def _shown(rows: Any) -> Any:
    return [{"month": r["month"], "asOf": r["asOf"]} for r in rows]


@router.get("/me/report")
async def report(request: Request, copy: Optional[str] = Query(default=None, max_length=7), ctx: Ctx = Depends(user_ctx)) -> Response:
    await _open(request, ctx)
    late = await _limited(request, ctx)
    if late:
        return late
    app, uid, gold = request.app, str(ctx.user_id), is_gold(ctx)
    async with app.state.store.pool.acquire() as conn:
        mine = await copies.listed(conn, uid, _opens(ctx))
        shares, funds = await build.has_kinds(conn, uid)
        view = build.view_of(in_area(ctx, "eq"), in_area(ctx, "mf"), shares, funds) or "eq"
        if copy is not None:
            if not MONTH.match(copy):
                raise fail(422, "invalid_month")
            a = await copies.read(conn, uid, date.fromisoformat(copy + "-01"), _opens(ctx), gold)
            if a is None:
                raise fail(404, "not_found", "There is no copy of that month.")
            a["copy"], a["copies"] = copy, _shown(mine)
            return _answer(request, jsonx.dumps(a))
        lists = await conn.fetchval(LISTS_SQL, uid)
    now = datetime.now(build.IST)
    day, _before = await build.price_day(app.state.store)
    last = mine[0] if mine else None
    secret = app.state.settings.secret_key
    mac = hmac.new(secret.encode(), "|".join(map(str, (lists, view, gold, day, now.date(), last and last["month"], build.VERSION))).encode(), hashlib.sha256).hexdigest()[:40]
    key = f"myreport:{uid}:{mac}"
    redis = app.state.store.redis
    try:
        hit = await redis.get(key)
        kept = crypto.decrypt_secret(secret, hit.decode() if isinstance(hit, bytes) else hit) if hit else None
    except Exception:
        kept = None
    if kept:
        return _answer(request, kept.encode())
    a = build.cut(await build.report(app, uid, view, gold), gold)
    copies.marks(a, last)
    a["copies"] = _shown(mine)
    a["firstCopy"] = None if mine else copies.month_end(now.date().replace(day=1)).isoformat()
    body = jsonx.dumps(a, option=jsonx.OPT_SERIALIZE_NUMPY)
    if not any(isinstance(v, dict) and "error" in v for v in a.values()):          # an answer with a failed part is asked again next time
        try:
            await redis.set(key, crypto.encrypt_secret(secret, body.decode()), ex=KEEP_SECONDS)
        except Exception:
            log.info("report: the answer could not be kept")
    return _answer(request, body)


@router.get("/me/reports")
async def reports(request: Request, ctx: Ctx = Depends(user_ctx)) -> Response:
    await _open(request, ctx)
    async with request.app.state.store.pool.acquire() as conn:
        return Response(jsonx.dumps(_shown(await copies.listed(conn, str(ctx.user_id), _opens(ctx)))), media_type="application/json", headers=HEADERS)


@router.delete("/me/reports")
async def remove_reports(request: Request, ctx: Ctx = Depends(secure_ctx)) -> Response:
    """Only at the member's own word (the question on Clear portfolio). A member can always remove their own copies, whatever the plan."""
    async with request.app.state.store.pool.acquire() as conn:
        n = await copies.remove(conn, str(ctx.user_id))
    return Response(jsonx.dumps({"status": "removed", "removed": n}), media_type="application/json", headers=HEADERS)
