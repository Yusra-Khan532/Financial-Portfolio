"""Task #616 (pack 01, Your money): each holding's change this week, this month and over a year, from the stored daily prices.

"This week" is the last close against the last close before this week's Monday; "This month" the last close against the last close before the 1st of
this month (both to date, by calendar, in India time); "1 year" the last close against the close a year earlier. The dashboard weighs them by value.
Shares from their stored daily 1-year chart (price-1Y) run to their latest quote, mutual funds from their stored daily NAVs, ETFs from their daily NSE closes. A figure that
cannot be worked out is None with the reason, so a blank always says why. Describes the past only.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from fastapi import Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .. import jsonx, livequote
from ..auth.routes import Ctx, ip_of, secure_ctx

log = logging.getLogger(__name__)
NO_STORE = {"Cache-Control": "private, no-store", "Vary": "Cookie"}
STALE_DAYS = 10      # a last price older than this (against today) is too old to call "this week"


class PeriodsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    shares: List[str] = Field(default_factory=list, max_length=500)
    funds: List[int] = Field(default_factory=list, max_length=200)
    etfs: List[str] = Field(default_factory=list, max_length=100)

    @field_validator("shares", "etfs")
    @classmethod
    def _syms(cls, v: List[str]) -> List[str]:
        from .api import SYMBOL
        out = []
        for s in v:
            s = s.strip().upper()
            if not SYMBOL.match(s):
                raise ValueError("not a symbol")
            if s not in out:
                out.append(s)
        return out


def _before(days: List[int], vals: List[float], cut: int) -> Optional[float]:
    """The last value on a day before `cut` (an ordinal), or None."""
    best = None
    for d, v in zip(days, vals):
        if d >= cut:
            break
        best = v
    return best


def changes(days: List[int], vals: List[float], today: date) -> Dict[str, Any]:
    """{"w", "m", "y": % change or None, "asOf": ISO date of the last value or None, "why": reason when none can be given}."""
    pairs = [(d, float(v)) for d, v in zip(days, vals) if v is not None and float(v) > 0]
    if len(pairs) < 2:
        return {"w": None, "m": None, "y": None, "asOf": None, "why": "No price history stored yet."}
    days, vals = [d for d, _ in pairs], [v for _, v in pairs]
    last_d, last = days[-1], vals[-1]
    out: Dict[str, Any] = {"asOf": date.fromordinal(last_d).isoformat(), "why": None}
    if today.toordinal() - last_d > STALE_DAYS:
        return {**out, "w": None, "m": None, "y": None, "why": f"The last stored price is of {date.fromordinal(last_d).isoformat()}."}
    monday = (today - timedelta(days=today.weekday())).toordinal()
    first = today.replace(day=1).toordinal()

    def pct(base: Optional[float]) -> Optional[float]:
        return None if not base else round((last / base - 1) * 100, 2)
    # this week / this month: the base is the last close before the period began; with no close since then, the change is 0 (nothing traded yet)
    out["w"] = pct(_before(days, vals, monday)) if last_d >= monday else 0.0 if _before(days, vals, monday) else None
    out["m"] = pct(_before(days, vals, first)) if last_d >= first else 0.0 if _before(days, vals, first) else None
    target = last_d - 365
    base = None
    for d, v in zip(days, vals):
        if d > target:
            break
        base = (d, v)
    out["y"] = pct(base[1]) if base and target - base[0] <= 10 else None
    if out["y"] is None and out["w"] is None and out["m"] is None:
        out["why"] = "Not enough stored prices."
    return out


def _iso_series(body: Optional[dict]) -> Tuple[List[int], List[float]]:
    from .api import _ord
    s = (body or {}).get("series") or {}
    pairs = [(_ord(t), c) for t, c in zip(s.get("t") or [], s.get("c") or [])]
    pairs = [(d, c) for d, c in pairs if d is not None and c is not None]
    return [d for d, _ in pairs], [c for _, c in pairs]


async def share_series(app, sym: str) -> Tuple[List[int], List[float]]:
    store = app.state.store
    for stmt in ("consolidated", "standalone"):
        hit = await store.get_section(sym, stmt, "price-1Y")
        if hit:
            days, vals = _iso_series(jsonx.loads(hit[0]))
            if days:
                return days, vals
    return [], []


def with_quote(days: List[int], vals: List[float], q: Optional[dict]) -> Tuple[List[int], List[float]]:
    """The stored daily closes run to the company's latest quote (task #616 rework, 11 Dec 2026). The stored 1-year charts are rebuilt company by company,
    so at night A to K held 11 Dec and the rest 10 Dec, and the week and month figures of one portfolio mixed two days. The latest quote is the price
    section 01 shows ("today"), the same moment for every company: a quote of a later day is added, one of the same day replaces that day's close. A
    quote that is older, unreadable, or implausible against the stored close (a wrong match) leaves the closes as they are."""
    from ..dhan import plausible
    from ..search import IST
    from .api import _ord
    if not q or not q.get("price") or not q.get("asOf") or not days:
        return days, vals
    try:
        on = _ord(datetime.fromisoformat(q["asOf"]).astimezone(IST).date().isoformat())
        price = float(q["price"])
    except (TypeError, ValueError):
        return days, vals
    if on is None or price <= 0 or on < days[-1] or not plausible(q, {"price": vals[-1]}):
        return days, vals
    if on == days[-1]:
        return days, vals[:-1] + [price]
    return days + [on], vals + [price]


def today_ist() -> date:
    from ..diversification import api as div
    return div.now_ist().date()


async def periods(request: Request, body: PeriodsIn, ctx: Ctx = Depends(secure_ctx)) -> Response:
    app = request.app
    allowed, retry = await app.state.limiter.hit("money_periods", ip_of(request), 30, 60, fail_open=False)
    if not allowed:
        return Response(jsonx.dumps({"status": "rate_limited", "detail": "Too many requests. Please wait and try again.", "retryAfter": retry}), status_code=429,
                        media_type="application/json", headers={"Retry-After": str(retry), "Cache-Control": "no-store"})
    today = today_ist()
    sem = asyncio.Semaphore(16)
    latest = await livequote.read(app.state.store.redis, body.shares) if body.shares else {}

    async def one_share(sym: str):
        async with sem:
            try:
                return sym, changes(*with_quote(*await share_series(app, sym), latest.get(sym)), today)
            except Exception as exc:
                log.warning("money periods: %s not read: %s", sym, type(exc).__name__)
                return sym, {"w": None, "m": None, "y": None, "asOf": None, "why": "The price history could not be read."}

    shares = dict(await asyncio.gather(*(one_share(s) for s in body.shares)))
    funds: Dict[str, Any] = {}
    if body.funds:
        from ..mfportfolio.api import SCHEME_COLS, nav_history
        async with app.state.store.pool.acquire() as conn:
            sql = f"SELECT {SCHEME_COLS} FROM mf_schemes WHERE code = ANY($1::int[])"  # nosec B608 - fixed column list; codes are bound
            rows = {r["code"]: dict(r) for r in await conn.fetch(sql, sorted(set(body.funds)))}
            for c in body.funds:
                if c not in rows:
                    funds[str(c)] = {"w": None, "m": None, "y": None, "asOf": None, "why": "Fund not found."}
                    continue
                funds[str(c)] = changes(*await nav_history(conn, rows[c]), today)
    etfs: Dict[str, Any] = {}
    if body.etfs:
        from ..etfportfolio import api as ep
        by = await ep.etf_rows(app)
        for s in body.etfs:
            if s not in by:
                etfs[s] = {"w": None, "m": None, "y": None, "asOf": None, "why": "Not an ETF on the NSE list."}
                continue
            d, v, why = await ep.closes_for(app, s, by[s])
            etfs[s] = changes(d, v, today) if d else {"w": None, "m": None, "y": None, "asOf": None, "why": why or "No price history."}
    return Response(jsonx.dumps({"today": today.isoformat(), "shares": shares, "funds": funds, "etfs": etfs}), media_type="application/json", headers=NO_STORE)
