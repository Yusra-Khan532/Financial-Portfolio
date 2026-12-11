"""Task #616 (pack 05, Dividends): the dividends of the member's companies this financial year, and those announced.

POST /api/me/dividends {symbols} reads each company's stored corporate actions (the "events" section that the stock page's Dividends section uses,
built by normalize/events.corporate_actions from the exchange data) and returns, per company, the dividend actions whose ex-date falls between
1 April of this financial year and AHEAD days from today, with the amount per share as declared (and split/bonus adjusted, for reference). The dashboard
works out what the member received from their own dated buys and sales: the shares held before each ex-date (as bought, so in the units of that day)
times the amount as declared. Describes what was paid; never advice.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from fastapi import Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .. import jsonx
from ..auth.routes import Ctx, ip_of, secure_ctx
from .periods import NO_STORE, today_ist

log = logging.getLogger(__name__)
AHEAD = 120          # days ahead an announced ex-date is shown as "coming up"
DIVIDEND = ("interim_dividend", "final_dividend", "special_dividend")


class DivIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    symbols: List[str] = Field(default_factory=list, max_length=600)

    @field_validator("symbols")
    @classmethod
    def _syms(cls, v: List[str]) -> List[str]:
        from .api import SYMBOL
        out: List[str] = []
        for s in v:
            s = s.strip().upper()
            if not SYMBOL.match(s):
                raise ValueError("not a symbol")
            if s not in out:
                out.append(s)
        return out


def fy_start(today: date) -> date:
    """1 April of the Indian financial year that `today` falls in."""
    return date(today.year if today.month >= 4 else today.year - 1, 4, 1)


def fy_label(today: date) -> str:
    """"FY27" for 1 Apr 2026 to 31 Mar 2027."""
    return f"FY{(fy_start(today).year + 1) % 100:02d}"


def _day(v: Any) -> Optional[date]:
    try:
        return date.fromisoformat(str(v)[:10])
    except (TypeError, ValueError):
        return None


def _num(v: Any) -> Optional[float]:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f > 0 else None


def pick(actions: List[dict], start: date, end: date) -> Dict[str, Any]:
    """The dividend actions with an ex-date in [start, end], oldest first, each once."""
    divs: List[Dict[str, Any]] = []
    seen = set()
    for a in actions or []:
        if not isinstance(a, dict):
            continue
        d, kind = _day(a.get("date")), str(a.get("type") or "")
        if d is None or not (start <= d <= end):
            continue
        if kind not in DIVIDEND:
            continue
        amount, adj = _num(a.get("amount")), _num(a.get("adjustedAmount"))
        if amount is None and adj is None:
            continue
        key = (d, kind, amount or adj)
        if key in seen:
            continue
        seen.add(key)
        divs.append({"date": d.isoformat(), "type": kind, "amount": amount if amount is not None else adj, "adjusted": adj if adj is not None else amount})
    divs.sort(key=lambda x: x["date"])
    return {"dividends": divs}


async def company_actions(app, sym: str) -> Optional[List[dict]]:
    store = app.state.store
    for stmt in ("consolidated", "standalone"):
        hit = await store.get_section(sym, stmt, "events")
        if hit:
            body = jsonx.loads(hit[0]) or {}
            acts = body.get("actions")
            if isinstance(acts, list):
                return acts
    return None


async def dividends(request: Request, body: DivIn, ctx: Ctx = Depends(secure_ctx)) -> Response:
    app = request.app
    allowed, retry = await app.state.limiter.hit("me_dividends", ip_of(request), 30, 60, fail_open=False)
    if not allowed:
        return Response(jsonx.dumps({"status": "rate_limited", "detail": "Too many requests. Please wait and try again.", "retryAfter": retry}), status_code=429,
                        media_type="application/json", headers={"Retry-After": str(retry), "Cache-Control": "no-store"})
    today = today_ist()
    start, end = fy_start(today), today + timedelta(days=AHEAD)
    sem = asyncio.Semaphore(16)

    async def one(sym: str):
        async with sem:
            try:
                acts = await company_actions(app, sym)
            except Exception as exc:
                log.warning("me dividends: %s not read: %s", sym, type(exc).__name__)
                return sym, None
            return sym, None if acts is None else pick(acts, start, end)

    got = dict(await asyncio.gather(*(one(s) for s in body.symbols)))
    out = {"today": today.isoformat(), "fyStart": start.isoformat(), "fy": fy_label(today), "ahead": AHEAD,
           "companies": {s: v for s, v in got.items() if v is not None}, "missing": sorted(s for s, v in got.items() if v is None)}
    return Response(jsonx.dumps(out), media_type="application/json", headers=NO_STORE)
