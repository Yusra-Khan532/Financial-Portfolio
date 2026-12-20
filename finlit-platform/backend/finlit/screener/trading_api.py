"""Task #789: the listings that no longer trade, for administrators (the daily check): each with its name, since when and why.
GET /api/admin/screener/not-trading. The listing refresh's own result (`stoppedTrading`) names the ones that crossed tonight."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from ..auth.routes import Ctx, admin_ctx
from . import trading

admin = APIRouter(prefix="/api/admin/screener")


@admin.get("/not-trading")
async def not_trading(request: Request, ctx: Ctx = Depends(admin_ctx)):
    pool = request.app.state.store.pool
    gone = await trading.not_trading(pool)
    names = {}
    if gone:
        async with pool.acquire() as conn:
            names = {r["symbol"]: r["name"] for r in await conn.fetch("SELECT symbol, name FROM companies WHERE symbol = ANY($1::text[])", list(gone))}
    rows = [{"symbol": s, "name": names.get(s), **v} for s, v in sorted(gone.items(), key=lambda kv: kv[1].get("since") or "")]
    return JSONResponse({"graceDays": trading.GRACE_DAYS, "count": len(rows), "rows": rows}, headers={"Cache-Control": "no-store"})
