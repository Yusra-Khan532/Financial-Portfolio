"""Broker import, read-only (FinLit AI plan D14, task #816): a member links one broker account to bring in their holdings, nothing else.

The plan: "a member links one broker account to bring in holdings only (never orders, never trading permission), first one broker; the holdings
feed D1's exposure answers and D10's brief; consent and removal in one click; nothing stored beyond the holdings. Needs the broker's developer
account (for the team)."

The first broker is Upstox (decided 18 Dec 2026): its developer API is free (FinLit has no budget; Zerodha's Kite Connect is paid) and FinLit
already reads Upstox's market data. The flow, all under /api/me/broker:

    GET  /status                 whether the link is offered (the switch `broker_link` is on and the app's key and secret are set), and in words
                                 what is read and what never is
    POST /upstox/start           the member's consent: a one-use state (10 minutes, Redis, this member only) and the broker's sign-in address
    GET  /upstox/callback        the broker sends the member back with a one-use code: the state is checked (one use, the same member), the code
                                 is exchanged for an access token, the long-term holdings are read once, the token is dropped (never written
                                 anywhere), and the holdings wait 10 minutes for this member only; the browser goes to /holdings?broker=<nonce>
    GET  /import/<nonce>         the waiting holdings as CSV (ISIN, Instrument, Quantity, Average price), read once, then gone: the Equity
                                 portfolio page runs them through its usual import review, so the member sees and confirms every line before
                                 anything is added

Nothing is stored beyond the holdings the member adds to their own portfolio: no token, no account number, no broker data at rest. Removal is the
portfolio's own Remove (or Clear); the link holds nothing to revoke, and the broker's own app list shows FinLit's access, which ends with the
token's day. Every step is written to the audit log (who, when, how many lines; never a holding). Read-only: the only broker calls are the token
exchange and the holdings read; FinLit asks for no order, funds or trading scope.
"""
from __future__ import annotations

import csv
import io
import logging
import os
import re
import secrets
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Tuple
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response

from . import jsonx
from .auth.entitlements import in_area
from .auth.routes import Ctx, fail, ip_of, secure_ctx, user_ctx
from .auth.service import audit

log = logging.getLogger("finlit.brokerlink")
router = APIRouter(prefix="/api/me/broker", tags=["broker"])
FLAG = "broker_link"
AUTH_URL = "https://api.upstox.com/v2/login/authorization/dialog"
TOKEN_URL = "https://api.upstox.com/v2/login/authorization/token"
HOLDINGS_URL = "https://api.upstox.com/v2/portfolio/long-term-holdings"
DEFAULT_REDIRECT = "https://finlitventures.com/api/me/broker/upstox/callback"
STATE_S = 600
IMPORT_S = 600
TIMEOUT_S = 15.0
MAX_ROWS = 2000
PRIVATE = {"Cache-Control": "private, no-store"}
ISIN = re.compile(r"^IN[A-Z0-9]{9}\d$")
READS = ["Your long-term holdings: each share's ISIN, name, quantity and average buy price"]
NEVER = ["orders or trades", "funds, margins or bank details", "any permission to trade", "your broker password (you sign in on the broker's own page)"]


def settings() -> Dict[str, str]:
    """The app FinLit registered with the broker (the team's developer account): key and secret only from the server's settings, never the repo."""
    return {"key": os.getenv("BROKER_UPSTOX_API_KEY", "").strip(), "secret": os.getenv("BROKER_UPSTOX_API_SECRET", "").strip(),
            "redirect": os.getenv("BROKER_UPSTOX_REDIRECT", DEFAULT_REDIRECT).strip() or DEFAULT_REDIRECT}


async def offered(request: Request) -> Tuple[bool, str]:
    s = settings()
    async with request.app.state.store.pool.acquire() as conn:
        on = bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", FLAG))
    if not on:
        return False, "Linking a broker is being set up; until then, upload your broker's holdings file or CAS."
    if not (s["key"] and s["secret"]):
        return False, "Linking a broker is being set up (FinLit's app with the broker is not registered yet); upload your holdings file meanwhile."
    return True, ""


def _need_equity(ctx: Ctx) -> None:
    if not ctx.user_id:
        raise fail(401, "sign_in", "Sign in to link a broker.")
    if not in_area(ctx, "eq"):
        raise fail(403, "plan_required", "The Equity portfolio is part of the Equity Portfolio, combined, Gold and Platinum plans.", plan="equity")


def parse_holdings(payload: Any) -> Tuple[List[Dict[str, Any]], int]:
    """The broker's holdings answer -> (rows with isin, name, symbol, qty, avg; how many lines were left out). A line is kept only with a valid
    Indian ISIN and a quantity above zero; its average price only when it is a plain positive number. Pure: tested."""
    data = (payload or {}).get("data") if isinstance(payload, dict) else None
    if not isinstance(data, list):
        raise ValueError("the broker's answer has no holdings list")
    rows: List[Dict[str, Any]] = []
    skipped = 0
    for h in data[:MAX_ROWS]:
        if not isinstance(h, dict):
            skipped += 1
            continue
        isin = str(h.get("isin") or "").strip().upper()
        try:
            qty = Decimal(str(h.get("quantity") or 0)) + Decimal(str(h.get("t1_quantity") or 0))   # shares bought yesterday count as held
        except (InvalidOperation, ValueError):
            qty = Decimal(0)
        if not ISIN.match(isin) or qty <= 0:
            skipped += 1
            continue
        try:
            avg = Decimal(str(h.get("average_price")))
            avg = avg if avg > 0 else None
        except (InvalidOperation, ValueError, TypeError):
            avg = None
        rows.append({"isin": isin, "name": str(h.get("company_name") or h.get("trading_symbol") or "").strip()[:120],
                     "symbol": str(h.get("trading_symbol") or "").strip()[:40], "qty": qty, "avg": avg})
    return rows, skipped + max(0, len(data) - MAX_ROWS)


def to_csv(rows: List[Dict[str, Any]]) -> str:
    """The rows in the layout of a broker's holdings export, which the Equity portfolio's import reads by ISIN (lib/holdingsFile.ts). Pure."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["ISIN", "Instrument", "Quantity", "Average price"])
    for r in rows:
        w.writerow([r["isin"], r["name"] or r["symbol"], format(r["qty"], "f"), "" if r["avg"] is None else format(r["avg"], "f")])
    return buf.getvalue()


@router.get("/status")
async def status(request: Request, ctx: Ctx = Depends(user_ctx)):
    ok, why = await offered(request)
    return Response(jsonx.dumps({"offered": ok, "why": why or None, "broker": {"id": "upstox", "name": "Upstox", "reads": READS, "never": NEVER},
                                 "stored": "Nothing from the broker is kept: the holdings you add go into your own Equity portfolio, which you can "
                                           "change or clear at any time."}),
                    media_type="application/json", headers=PRIVATE)


@router.post("/upstox/start")
async def start(request: Request, ctx: Ctx = Depends(secure_ctx)):
    _need_equity(ctx)
    ok, why = await offered(request)
    if not ok:
        raise fail(503, "not_offered", why)
    s = settings()
    state = secrets.token_urlsafe(24)
    await request.app.state.store.redis.set(f"broker:state:{state}", str(ctx.user_id), ex=STATE_S)
    await audit(request.app.state.store.pool, ctx.user_id, "broker_link_consent", "upstox", ip_of(request))
    url = AUTH_URL + "?" + urlencode({"response_type": "code", "client_id": s["key"], "redirect_uri": s["redirect"], "state": state})
    return Response(jsonx.dumps({"url": url}), media_type="application/json", headers=PRIVATE)


def _back(reason: str) -> RedirectResponse:
    return RedirectResponse(f"/holdings?broker_error={reason}", status_code=303, headers=PRIVATE)


async def _exchange(client: httpx.AsyncClient, code: str) -> str:
    s = settings()
    r = await client.post(TOKEN_URL, data={"code": code, "client_id": s["key"], "client_secret": s["secret"], "redirect_uri": s["redirect"],
                                           "grant_type": "authorization_code"},
                          headers={"Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"})
    r.raise_for_status()
    token = (r.json() or {}).get("access_token")
    if not token:
        raise ValueError("no access token in the broker's answer")
    return str(token)


async def _holdings(client: httpx.AsyncClient, token: str) -> Any:
    r = await client.get(HOLDINGS_URL, headers={"Accept": "application/json", "Authorization": f"Bearer {token}"})
    r.raise_for_status()
    return r.json()


@router.get("/upstox/callback")
async def callback(request: Request, code: str = "", state: str = "", error: str = ""):
    try:
        ctx = await user_ctx(request)                   # the broker's page sends the browser back here: a sign-in problem returns to the page
    except Exception:
        return _back("signed_out")
    redis = request.app.state.store.redis
    owner = await redis.getdel(f"broker:state:{state}") if re.fullmatch(r"[A-Za-z0-9_-]{20,64}", state or "") else None
    owner = owner.decode() if isinstance(owner, bytes) else owner
    if not owner or not ctx.user_id or owner != str(ctx.user_id):
        return _back("expired")                         # an unknown, used or another member's state: nothing is asked of the broker
    if error or not re.fullmatch(r"[A-Za-z0-9_\-.]{4,512}", code or ""):
        await audit(request.app.state.store.pool, ctx.user_id, "broker_link_declined", "upstox", ip_of(request))
        return _back("declined")
    ok, _why = await offered(request)
    if not ok:
        return _back("not_offered")
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_S) as client:
            token = await _exchange(client, code)
            payload = await _holdings(client, token)
            del token                                    # used once; never written anywhere
        rows, skipped = parse_holdings(payload)
    except (httpx.HTTPError, ValueError) as e:
        log.warning("broker link: the broker's answer could not be read (%s)", type(e).__name__)
        await audit(request.app.state.store.pool, ctx.user_id, "broker_link_failed", "upstox", ip_of(request), reason=type(e).__name__)
        return _back("broker")
    nonce = secrets.token_urlsafe(18)
    await redis.set(f"broker:import:{ctx.user_id}:{nonce}", jsonx.dumps({"csv": to_csv(rows), "lines": len(rows), "skipped": skipped}), ex=IMPORT_S)
    await audit(request.app.state.store.pool, ctx.user_id, "broker_link_read", "upstox", ip_of(request), lines=len(rows), skipped=skipped)
    return RedirectResponse(f"/holdings?broker={nonce}", status_code=303, headers=PRIVATE)


@router.get("/import/{nonce}")
async def take(request: Request, nonce: str, ctx: Ctx = Depends(user_ctx)):
    _need_equity(ctx)
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,40}", nonce or ""):
        raise fail(404, "gone", "This import has expired. Link the broker again.")
    raw = await request.app.state.store.redis.getdel(f"broker:import:{ctx.user_id}:{nonce}")
    if not raw:
        raise fail(404, "gone", "This import has expired or was already read. Link the broker again.")
    body = jsonx.loads(raw)
    return Response(jsonx.dumps({**body, "broker": "Upstox", "file": "Upstox holdings.csv"}), media_type="application/json", headers=PRIVATE)
