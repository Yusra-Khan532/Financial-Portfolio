"""Task #892: mutual funds' share of one company, apart from DII, from its quarterly shareholding patterns.

    GET /api/ownership/mutual-funds/{symbol}

Public and the same for every visitor (Cache-Control public): each stored quarter's Mutual Funds % of (A+B+C2) from Table III of the company's
shareholding pattern (Institutions (Domestic) > Mutual Funds), with the filing's link, its quarter end, the filing date and the day FinLit read
it; the change from the quarter before when both are stored; and, beside it and under its own name, the domestic institutions (DII) total
from the company's stored Ownership section, which still counts mutual funds (nothing is moved out of DII).

When no mutual fund figure is stored the answer says so plainly, with the reader's state (for example the exchanges refusing FinLit's reader),
and shows DII only as DII: never a DII figure under a mutual fund label. Describes; never advises."""

from __future__ import annotations

import hashlib
import re
import time
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query, Request, Response

from .. import jsonx
from ..auth.routes import Ctx, admin_ctx
from . import job, switch

router = APIRouter()
admin = APIRouter(prefix="/api/admin/ownership")   # the first-run check while MF_HOLDINGS_SERVE is off (administrators only)
SYMBOL = re.compile(r"^[A-Z0-9&_.\-]{1,24}$")
CACHE = "public, max-age=300, stale-while-revalidate=1800"
LABEL = "Mutual funds (shareholding pattern Table III: Institutions (Domestic) > Mutual Funds)"
DII_LABEL = "Domestic institutions (DII: mutual funds, insurers, banks, pension funds and other domestic institutions together)"
COUNTED_IN = ("Mutual funds are part of domestic institutions: FinLit's DII figure keeps counting them. The mutual fund figure is the same "
              "filing's own Mutual Funds line, kept as its own series; it is not added to DII and not taken out of it.")
SOURCE = ("Each company's quarterly shareholding pattern filed with the exchanges under SEBI LODR Regulation 31 (Table III, Institutions "
          "(Domestic) > Mutual Funds), read by FinLit from the filing itself, each figure with its link, quarter end and read date; DII from the "
          "same patterns as stored in the company's Ownership section")
DESCRIBE = "Describes what the filings show; not a recommendation. Information only, not investment advice."


def missing_why(symbol: str, state: Dict[str, Any]) -> str:
    """The plain reason no mutual fund figure is stored for a company."""
    base = f"FinLit has not read a mutual fund figure from {symbol}'s shareholding patterns yet"
    st, why = state.get("state"), state.get("why")
    if st == "refused" and why:
        return f"{base}: the exchanges refused FinLit's reader on its last run ({why}); it asks again on a later night."
    if st == "waiting":
        return f"{base}: the reader has not run yet, or found no new shareholding-pattern filing."
    if why:
        return f"{base} (the reader's last run: {why})."
    return f"{base}: the reader reads each new shareholding-pattern filing overnight."


async def dii_series(conn, symbol: str) -> Optional[Dict[str, Any]]:
    """The DII total by quarter from the stored Ownership section (consolidated first), labelled as DII."""
    r = await conn.fetchrow("SELECT body FROM snapshots WHERE symbol = $1 AND section = 'ownership' ORDER BY (statement = 'consolidated') DESC LIMIT 1", symbol)
    if r is None:
        return None
    try:
        body = jsonx.loads(r["body"])
    except jsonx.JSONDecodeError:
        return None
    vals = ((body or {}).get("series") or {}).get("dii")
    periods = (body or {}).get("periods") or []
    if not vals or not periods:
        return None
    return {"label": DII_LABEL, "periods": periods[-8:], "values": vals[-8:]}


def change_of(pts) -> Optional[Dict[str, Any]]:
    """The newest quarter against the quarter right before it, in percentage points, when both are stored."""
    if len(pts) < 2:
        return None
    a, b = pts[1], pts[0]
    (ya, ma), (yb, mb) = (int(x) for x in a["periodEnd"][:7].split("-")), (int(x) for x in b["periodEnd"][:7].split("-"))
    if (yb * 12 + mb) - (ya * 12 + ma) != 3:
        return None
    return {"from": a["quarter"], "to": b["quarter"], "pts": round(b["value"] - a["value"], 2)}


async def payload(conn, symbol: str, quarters: int = 12) -> Dict[str, Any]:
    on = switch.serving()
    pts = await job.points(conn, symbol, quarters) if on else []
    state = await job.source_state(conn)
    dii = await dii_series(conn, symbol)
    out: Dict[str, Any] = {"symbol": symbol, "unit": job.UNIT, "label": LABEL, "quarters": pts, "latest": pts[0] if pts else None,
                           "change": change_of(pts), "countedIn": COUNTED_IN, "dii": dii, "reader": state, "source": SOURCE,
                           "serving": on}
    notes = []
    if pts:
        out["asOf"] = f"shareholding pattern for the quarter ended {pts[0]['periodEnd']}, read by FinLit on {pts[0]['readAt'][:10]}"
    else:
        out["asOf"] = None
        out["missing"] = missing_why(symbol, state) if on else switch.NOT_CHECKED
        notes.append(out["missing"])
        if dii:
            notes.append("The DII figure beside it is domestic institutions together (mutual funds, insurers, banks, pension funds); it is not a "
                         "mutual fund figure and must be named DII.")
    notes.append(DESCRIBE)
    out["notes"] = notes
    return out


@router.get("/api/ownership/mutual-funds/{symbol}")
async def mutual_funds(request: Request, symbol: str) -> Response:
    started = time.perf_counter()
    sym = symbol.strip().upper()
    if not SYMBOL.match(sym):
        body = jsonx.dumps({"detail": "Not a company symbol."})
        return Response(content=body, media_type="application/json", status_code=400, headers={"Cache-Control": "no-store"})
    async with request.app.state.store.pool.acquire() as conn:
        out = await payload(conn, sym)
    body = jsonx.dumps(out)
    etag = '"' + hashlib.sha1(body).hexdigest()[:20] + '"'  # nosec B324 - cache validator, not security
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers={"ETag": etag, "Cache-Control": CACHE})
    return Response(content=body, media_type="application/json",
                    headers={"Cache-Control": CACHE, "ETag": etag, "Server-Timing": f"app;dur={(time.perf_counter() - started) * 1000:.2f}"})


@admin.get("/mutual-funds/check")
async def admin_check(request: Request, limit: int = Query(60, ge=1, le=500), ctx: Ctx = Depends(admin_ctx)) -> Response:
    """The first-run check (task #892): every stored Mutual Funds figure, newest read first, with the filing it came from, so the team compares
    each with its filing by hand before turning MF_HOLDINGS_SERVE on. Shown whatever the switch says; never cached."""
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT series, month, value, link, published, checked, read_at FROM alt_point WHERE series LIKE $1 "
                                "AND superseded_at IS NULL ORDER BY read_at DESC, series LIMIT $2", job.SERIES_PREFIX + "%", limit)
        total = await conn.fetchval("SELECT count(*) FROM alt_point WHERE series LIKE $1 AND superseded_at IS NULL", job.SERIES_PREFIX + "%")
        state = await job.source_state(conn)
    items = [{"symbol": r["series"][len(job.SERIES_PREFIX):], "quarter": job.quarter_label(r["month"]),
              "periodEnd": job.quarter_end_of(r["month"]).isoformat(), "value": round(float(r["value"]), 2), "link": r["link"],
              "filed": r["published"].isoformat() if r["published"] else None, "readAt": r["read_at"].isoformat(timespec="seconds"),
              "checked": r["checked"]} for r in rows]
    out = {"serving": switch.serving(), "switch": switch.ENV, "reader": state, "stored": total, "shown": len(items), "items": items,
           "how": ("Open each link, find Table III (Institutions (Domestic) > Mutual Funds) and compare its % of (A+B+C2) with value. Turn "
                   f"{switch.ENV}=on in the server's .env.aws only when every figure checked matches its filing.")}
    return Response(content=jsonx.dumps(out), media_type="application/json", headers={"Cache-Control": "no-store"})
