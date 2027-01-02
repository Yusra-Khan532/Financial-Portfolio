"""What a visitor may open without an account (task #961, fix 4; the founders' decision B).

One list in the database (open_access, migration 372) that a founder changes without a release: the companies whose full FinLit Prism report is open, and
whether Sector Pulse's all-sectors table is. Only those: a company on this list keeps the plan's locks on the rest of its company report, unlike the
showcase company (SHOWCASE_SYMBOLS), which is open in full and always counted as open here.

  GET /api/open-access          the open companies and the table's switch, for the lock cards and the home page (no score, no figure)
  GET /api/sectors/open         the all-sectors table: each NSE sector's state and three figures, with its date (404 while it is switched off)
  GET, PUT /api/admin/open-access   the list itself, administrators only

The list is read at most every READ_S seconds in a process. When it cannot be read, the last one read stands; with none, only the showcase company.
Describes, never advises.
"""
from __future__ import annotations

import logging
import re
import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from . import jsonx, sector_data as sd
from .auth.routes import NO_STORE, admin_ctx, audit, fail

log = logging.getLogger("finlit")
router = APIRouter(prefix="/api")

READ_S = 20.0
PRISM_MAX = 10                      # an open example list, never the whole market
PUBLIC_S = 300                      # seconds a browser may keep the two public answers
SYMBOL = re.compile(r"^[A-Z0-9][A-Z0-9&_-]{0,24}$")


async def read(app: Any) -> Dict[str, Any]:
    """{"prism": [{"symbol", "name"}, ...] in the founders' order, "sectorTable": bool}."""
    memo = getattr(app.state, "open_access", None)
    if memo and time.monotonic() - memo[0] < READ_S:
        return memo[1]
    first = [{"symbol": s, "name": s} for s in (app.state.settings.showcase_symbols or [])]
    try:
        rows = await app.state.store.pool.fetch("SELECT kind, key, label FROM open_access ORDER BY kind, position, key")
        prism = [{"symbol": r["key"], "name": r["label"] or r["key"]} for r in rows if r["kind"] == "prism"]
        have = {p["symbol"] for p in prism}
        out = {"prism": [p for p in first if p["symbol"] not in have] + prism, "sectorTable": any(r["kind"] == "sector_table" for r in rows)}
    except Exception as exc:  # noqa: BLE001
        log.warning("open access list not read: %s", type(exc).__name__)
        out = memo[1] if memo else {"prism": first, "sectorTable": False}
    app.state.open_access = (time.monotonic(), out)
    return out


async def prism_open(app: Any, symbol: str) -> bool:
    """Whether this company's full FinLit Prism report is open to everyone, signed in or not."""
    return symbol in (app.state.settings.showcase_symbols or []) or any(p["symbol"] == symbol for p in (await read(app))["prism"])


def _public(body: Any) -> Response:
    return Response(content=jsonx.dumps(body), media_type="application/json", headers={"Cache-Control": f"public, max-age={PUBLIC_S}"})


@router.get("/open-access")
async def open_access(request: Request) -> Response:
    return _public(await read(request.app))


def table_row(r: Dict[str, Any]) -> Dict[str, Any]:
    """One sector of the open table. Named fields only, so a part of the plan (standout stocks, the year's states, the industry pages) can never slip in."""
    b = r.get("breadth") or {}
    return {"name": r.get("name"), "stateCode": r.get("state_code"), "stocks": r.get("stocks_counted"), "rising": b.get("above_20"), "belowHigh": r.get("index_vs_52w_high")}


@router.get("/sectors/open")
async def sector_table(request: Request) -> Response:
    if not (await read(request.app))["sectorTable"]:
        raise fail(404, "not_open", "This table is not open at the moment.")
    rel = sd.live_release()
    board = await sd.aread_json(rel / sd.LEVELS_DIR / "sectors" / "_board.json") if rel else None
    rows = [table_row(r) for r in (board or {}).get("rows") or [] if isinstance(r, dict) and r.get("kind") == "sector"]
    if not rows:
        return Response(content=jsonx.dumps({"status": "not_loaded", "detail": "The sector readings are not loaded yet."}), status_code=503, media_type="application/json", headers=NO_STORE)
    return _public({"date": board.get("date"), "rows": rows})


class OpenIn(BaseModel):
    class Company(BaseModel):
        symbol: str = Field(max_length=25)
        name: str = Field(min_length=1, max_length=60)
    prism: List[Company] = Field(max_length=PRISM_MAX)
    sectorTable: bool


@router.get("/admin/open-access")
async def admin_read(request: Request, _ctx: Any = Depends(admin_ctx)) -> Response:
    return Response(content=jsonx.dumps(await read(request.app)), media_type="application/json", headers=NO_STORE)


@router.put("/admin/open-access")
async def admin_write(request: Request, body: OpenIn, ctx: Any = Depends(admin_ctx)) -> Response:
    """Replaces the list. Every process reads it again within READ_S seconds."""
    want = {c.symbol.strip().upper(): c.name.strip() for c in body.prism}
    bad = [s for s in want if not SYMBOL.match(s)]
    pool = request.app.state.store.pool
    if not bad and want:
        known = {r["symbol"] for r in await pool.fetch("SELECT symbol FROM companies WHERE symbol = ANY($1::text[])", list(want))}
        bad = [s for s in want if s not in known]
    if bad:
        raise fail(422, "unknown_symbol", f"Not a listed company's symbol: {', '.join(bad)}.")
    who: Optional[str] = ctx.email
    async with pool.acquire() as conn, conn.transaction():
        await conn.execute("DELETE FROM open_access")
        await conn.executemany("INSERT INTO open_access (kind, key, label, position, updated_by) VALUES ('prism', $1, $2, $3, $4)", [(s, n, i, who) for i, (s, n) in enumerate(want.items(), 1)])
        if body.sectorTable:
            await conn.execute("INSERT INTO open_access (kind, key, label, position, updated_by) VALUES ('sector_table', 'all', 'Sector Pulse, all sectors', 1, $1)", who)
    await audit(pool, ctx.user_id, "open_access", ", ".join(want) or "none")
    request.app.state.open_access = None
    return await admin_read(request, ctx)
