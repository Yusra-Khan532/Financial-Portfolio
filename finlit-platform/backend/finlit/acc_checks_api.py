"""GET /api/stocks/{symbol}/checks: the three accounting checks of a company (Phase 2 pack 05, switch `p2_checks`; finlit/acc_checks.py).

The same plan as the section it sits in (company report section 10, Earnings quality and cash conversion): Gold and Platinum, and the showcase
companies for everyone. Worked out from the company's stored statements and closes (consolidated, else standalone), the same function the
screener's piotroski_f / beneish_m / altman_z come from. With the switch off it answers 404 to everyone but administrators, so the page stays
today's. Registered before the generic /api/stocks/{symbol}/{section} route.
"""

from __future__ import annotations

from . import jsonx
from fastapi import APIRouter, Request, Response

from . import acc_checks, p2a_flags
from .auth.entitlements import has, sees_all
from .auth.routes import SYMBOL, fail
from .auth.service import current

router = APIRouter()
PRIVATE = {"Cache-Control": "private, no-store", "Vary": "Cookie"}


@router.get("/api/stocks/{symbol}/checks")
async def checks(request: Request, symbol: str) -> Response:
    sym = symbol.strip().upper()
    if not SYMBOL.match(sym):
        raise fail(400, "invalid_symbol", "That is not a stock symbol.")
    ctx = await current(request)
    if not await p2a_flags.shown(request, p2a_flags.CHECKS, ctx):
        raise fail(404, "off", "Not available.")
    if sym not in (request.app.state.settings.showcase_symbols or []) and not sees_all(ctx) and not has(ctx.plan, "gold"):
        raise fail(403, "plan_required", "The accounting checks are part of the Gold and Platinum plans.", plan="gold")
    store = request.app.state.store
    for st in ("consolidated", "standalone"):
        s, f = await store.get_section(sym, st, "summary"), await store.get_section(sym, st, "financials")
        if not (s and f):
            continue
        sections = {"summary": jsonx.loads(s[0]), "financials": jsonx.loads(f[0])}
        p = await store.get_section(sym, st, "price")
        if p:
            sections["price"] = jsonx.loads(p[0])
        body = acc_checks.from_sections(sections)
        body["basis"] = st
        return Response(content=jsonx.dumps(body), media_type="application/json", headers=PRIVATE)
    raise fail(404, "not_ready", "This company's report is not stored yet.")
