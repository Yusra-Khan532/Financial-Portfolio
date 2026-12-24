"""Answer cards for visitors and the Free plan (task #827, docs/finlit-ai/PLAN.md E1: "B3's no-model cards opened to visitors and the free plan
behind a Console switch, with daily and monthly limits; written answers stay on the paid plans").

    POST /api/ask/card   {"question", "symbol"?}  ->  {"card": {...} | null, "used", "limit", "left", "per", "resets"?, "note"?, "pages"?}

Off until the team switches it on: Console > Features, `ai_cards_open` (migration 314, default off). While it is off the route answers 404
"not_open" and the panel keeps its listed questions, exactly as before. Administrators can always try it.

Who and how many (the plan's recommended limits):
  - a visitor (not signed in): 3 cards a day (India time), counted by a hash of the address and browser, kept 2 days; the address itself is never
    stored. The visitor's Learn tier is the free one; company figures are read as a visitor sees them.
  - a member whose plan has no written answers (Free, Mutual Fund + ETF, Equity Portfolio): 30 cards a month, counted by account.
  - a member with written answers: their cards come through POST /api/ask; here they are served without a limit.
A question with no card is never counted and never a dead end: it gets the closest FinLit Learn sections for it (links, with the docs' dates), and
the note that written answers are part of the paid plans. Written answers stay paid: this route never calls a model.

Counted in the scorecard's served counters as "computed" and "card", and `open_card` for the cards given here."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import logging
import time
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from ..auth.routes import fail, ip_of, limit, origin_allowed
from ..auth.service import VIEW_AS_HEADER, cookie_name, current
from . import cards, quota, service
from .gateway import MemberGateway

log = logging.getLogger("finlit.ask.opencards")
router = APIRouter(prefix="/api/ask", tags=["ask"])
FLAG = "ai_cards_open"
VISITOR_PER_DAY = 3
FREE_PER_MONTH = 30
NO_STORE = {"Cache-Control": "no-store"}
WRITTEN = ("Written answers to your own questions are part of the combined plan, Gold and Platinum. Answer cards cover definitions, "
           "India's economy figures, a company's figures and comparisons, and the questions FinLit's Learn docs answer.")
# OWN-AI PR0: a member whose plan has written answers is never told they are a paid feature; FinLit AI answers their own question in the chat
IN_PLAN = "No answer card matches this question. Send it as your own question and FinLit AI answers it from FinLit's figures and documents."
_flag: Dict[str, Any] = {"at": 0.0, "on": False}


class CardIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=2, max_length=300)
    symbol: Optional[str] = Field(default=None, max_length=20, pattern=r"^[A-Za-z0-9&\-\.]{1,20}$")


async def is_open(request: Request) -> bool:
    """The Console switch, read at most every 20 seconds (a switch reaches visitors within a minute)."""
    if time.monotonic() - _flag["at"] > 20:
        try:
            async with request.app.state.store.pool.acquire() as conn:
                _flag["on"] = bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", FLAG))
        except Exception:
            _flag["on"] = False
        _flag["at"] = time.monotonic()
    return bool(_flag["on"])


def reset() -> None:
    _flag["at"] = 0.0


def visitor_key(request: Request, day: date) -> str:
    """A visitor's count key: a hash of the address and the browser with the day, so nothing personal is kept and yesterday's key says nothing about
    today's. Pure but for the request: tested."""
    raw = f"{ip_of(request)}|{request.headers.get('user-agent', '')[:200]}|{day.isoformat()}"
    salt = (getattr(request.app.state.settings, "secret_key", "") or "finlit").encode()
    return hmac.new(salt, raw.encode("utf-8"), hashlib.sha256).hexdigest()[:24]


def _today() -> date:
    return datetime.now(service.IST).date()


async def _count(redis: Any, key: str, ttl: int) -> int:
    try:
        return int(await redis.get(key) or 0)
    except Exception:
        return 0


async def _take(redis: Any, key: str, ttl: int) -> None:
    try:
        async with redis.pipeline(transaction=False) as p:
            p.incr(key)
            p.expire(key, ttl)
            await p.execute()
    except Exception:   # nosec B110 - a counter never breaks an answer
        pass


async def nearest(request: Request, question: str, plan: str) -> List[Dict[str, str]]:
    """The closest FinLit Learn sections for a question with no card (links only, this plan's tier): never a dead end."""
    try:
        from ..learn.search import search
        async with request.app.state.store.pool.acquire() as conn:
            got = await search(conn, question, plan, limit=6)
    except Exception:
        return []
    out: List[Dict[str, str]] = []
    for p in got:
        if p.get("link") and p["link"] not in [x["to"] for x in out]:
            out.append({"to": p["link"], "label": f"Learn: {p.get('doc')}"[:60]})
        if len(out) >= 3:
            break
    return out


@router.get("/card/open")
async def cards_open(request: Request):
    """Whether the panel offers answer cards to this visitor or member: the Console switch (administrators always). A minute in the browser."""
    ctx = await current(request)
    from ..auth.entitlements import sees_all
    admin = bool(getattr(ctx, "user_id", None)) and (sees_all(ctx) or getattr(ctx, "role", None) == "admin")
    return JSONResponse({"open": admin or await is_open(request)}, headers={"Cache-Control": "private, max-age=60", "Vary": "Cookie"})


@router.post("/card")
async def open_card(request: Request, body: CardIn):
    ctx = await current(request)
    signed = bool(getattr(ctx, "user_id", None))
    if request.method == "POST" and not origin_allowed(request):
        raise fail(403, "bad_origin", "This request did not come from the FinLit website.")
    if signed:
        sent = request.headers.get("x-csrf-token", "")
        if not sent or not hmac.compare_digest(sent, ctx.csrf or ""):
            raise fail(403, "bad_csrf", "Your session needs to be refreshed. Reload the page and try again.")
    from ..auth.entitlements import sees_all
    admin = signed and (sees_all(ctx) or getattr(ctx, "role", None) == "admin")
    if not (await is_open(request) or admin):
        raise fail(404, "not_open", "Answer cards are not open on this plan yet. The listed questions answer at once.")
    store = request.app.state.store
    who = f"u:{ctx.user_id}" if signed else f"ip:{ip_of(request)}"
    await limit(request, "askcard:min", who, 10, 60)             # at most 10 a minute, whatever is left
    written = signed and quota.allowance(ctx, "question") > 0
    today = _today()
    if written or admin:
        key, cap, per, ttl, resets = None, 0, "none", 0, None
    elif signed:
        month = quota.month_of()
        key, cap, per, ttl, resets = f"ask:open:m:{month.isoformat()}:{ctx.user_id}", FREE_PER_MONTH, "month", 40 * 86400, quota.next_month(month)
    else:
        key, cap, per, ttl, resets = f"ask:open:v:{today.isoformat()}:{visitor_key(request, today)}", VISITOR_PER_DAY, "day", 2 * 86400, today + timedelta(days=1)
    used = await _count(store.redis, key, ttl) if key else 0
    status = {"used": used, "limit": cap, "left": max(cap - used, 0) if key else None, "per": per, **({"resets": resets.isoformat()} if resets else {})}
    if key and used >= cap:
        return JSONResponse({"card": None, **status, "code": "limit_used",
                             "note": (f"You have used today's {cap} answer cards; they renew tomorrow. " if per == "day" else
                                      f"You have used this month's {cap} answer cards; they renew on {resets.day} {resets.strftime('%b %Y')}. ") + WRITTEN},
                            headers=NO_STORE)
    from ..learn.access import doc_plan
    from ..learn.search import access_levels
    plan = doc_plan(ctx) if signed else "out"
    st = request.app.state.settings
    gw = MemberGateway(request.app, request.headers.get("host", "localhost"), ip_of(request), cookie_name=cookie_name(st),
                       cookie=request.cookies.get(cookie_name(st), "") if signed else "", csrf=(ctx.csrf or "") if signed else "",
                       origin=request.headers.get("origin") or f"{request.url.scheme}://{request.headers.get('host', 'localhost')}",
                       view_as=request.headers.get(VIEW_AS_HEADER) if signed else None)
    started = time.monotonic()
    question = body.question.strip()
    card = None
    if cards.enabled():
        try:
            from ..sector_api import opens_sectors   # B3 (23 Dec 2026): a visitor or Free member gets Sector Pulse's gate for breadth
            card = await asyncio.wait_for(cards.card_for(store, gw, question, access_levels(plan), (body.symbol or "").upper() or None,
                                                         sector_ok=opens_sectors(ctx) if signed else False), cards.LOOKUP_SECONDS)
        except asyncio.TimeoutError:
            card = None
        except Exception:
            log.warning("open card: the card failed", exc_info=True)
            card = None
    if card is None:
        return JSONResponse({"card": None, **status, "code": "no_card", "note": IN_PLAN if written or admin else WRITTEN, "pages": await nearest(request, question, plan)}, headers=NO_STORE)
    if key:
        await _take(store.redis, key, ttl)
        status.update(used=used + 1, left=max(cap - used - 1, 0))
    from .api import served
    await served(store, "computed", False, card=1, open_card=1, card_ms=int((time.monotonic() - started) * 1000))
    subj = card.get("subject") or {}
    out = {"kind": card["kind"], "text": card["text"], "pages": card.get("pages") or [], "subject": subj, "label": cards.LABEL,
           "disclaimer": service.disclaimer_for("company" if card["kind"] in ("figures", "compare") else subj.get("kind")),
           # the qualitative shape (24 Dec 2026, ASK_EXPLAIN on): the follow-up chips and the parts, when the card has them
           **({"followups": list(card["followups"])} if card.get("followups") else {}), **({"parts": card["parts"]} if card.get("parts") else {})}
    return JSONResponse({"card": out, **status}, headers=NO_STORE)
