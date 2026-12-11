"""Console > Impact cards: the review queue and the controls of the impact engine v2 (Global Desk Part 15, docs/WORLD.md, task #643; D102, D104).
Administrators only; every change is in the audit log.

    GET  /api/world/admin/impact-cards               the queue (cards waiting for review, top-tier events first, oldest first), the latest cards
                                                     of every status, the day's spend and caps, the kill switch, the last runs, today's counts,
                                                     the gold-set figures (floors, CI's measured figures, the last nightly score)
    POST /api/world/admin/impact-cards/{id}/approve  a waiting card is shown to readers as "AI-assisted · reviewed"
    POST /api/world/admin/impact-cards/{id}/reject   a waiting card is never shown (readers keep the v1 card); the reason is required
    POST /api/world/admin/impact-cards/kill          the kill switch: on stops every AI call of the engine at once (the job carries on by rules)

Only a card waiting for review can be approved or rejected, once (the table's trigger holds this too). Describes; never advises.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from .. import jsonx
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from ..auth.routes import NO_STORE, Ctx, admin_ctx, fail, ip_of
from ..auth.service import audit
from . import classify as C
from . import classify_data as CD
from . import entity_data as ED
from . import gold
from . import impact_v2 as V2

router = APIRouter(prefix="/api/world")
QUEUE_MAX = 60
RECENT_MAX = 40
STATUS_LABEL = {"published": "Published (not reviewed)", "review": "Waiting for review", "approved": "Approved (reviewed)",
                "rejected": "Rejected", "insufficient": "Insufficient evidence", "lint_failed": "Stopped by the linter"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _reply(body: Any, status: int = 200) -> Response:
    return Response(content=jsonx.dumps(body), status_code=status, media_type="application/json", headers=NO_STORE)


def _who(ctx: Ctx) -> str:
    return str(ctx.name or ctx.email or ctx.user_id or "admin")[:80]


def _j(v: Any) -> Any:
    return jsonx.loads(v) if isinstance(v, (str, bytes)) else v


def _iso(v: Any) -> Optional[str]:
    return v.astimezone(timezone.utc).isoformat() if isinstance(v, datetime) else None


def card_json(r: Any) -> Dict[str, Any]:
    out = _j(r["output"]) or {}
    lint = _j(r["lint"]) or {}
    return {"id": r["id"], "storyId": r["story_id"], "storyVersion": r["story_version"], "title": r["title"], "status": r["status"],
            "statusLabel": STATUS_LABEL.get(r["status"], r["status"]), "topTier": r["top_tier"], "tier": r["tier"], "engine": r["engine_version"],
            "provider": r["provider"], "promptHash": r["prompt_hash"], "evidenceIds": list(r["evidence_ids"] or []), "reason": r["reason"],
            "lintOk": r["lint_ok"], "lintProblems": lint.get("problems") or [], "reviewer": r["reviewer"], "reviewedAt": _iso(r["reviewed_at"]),
            "reviewReason": r["review_reason"], "createdAt": _iso(r["created_at"]), "card": out, "href": f"/world/story/{r['story_id']}"}


_CARDS = """
SELECT c.*, s.title FROM impact_cards c JOIN news_stories s ON s.id = c.story_id
WHERE ($1::text IS NULL OR c.status = $1) ORDER BY {order} LIMIT $2
"""


async def board(store: Any, now: datetime) -> Dict[str, Any]:
    spend = await C.Spend(store.redis, now).used()
    async with store.pool.acquire() as conn:
        queue = [card_json(r) for r in await conn.fetch(_CARDS.format(order="c.top_tier DESC, c.created_at, c.id"), "review", QUEUE_MAX)]  # nosec B608 - fixed text
        recent = [card_json(r) for r in await conn.fetch(_CARDS.format(order="c.created_at DESC, c.id DESC"), None, RECENT_MAX)]  # nosec B608
        counts = {r["status"]: r["n"] for r in await conn.fetch(
            "SELECT status, count(*) AS n FROM impact_cards WHERE created_at >= $1 GROUP BY status", now - timedelta(days=1))}
        events = await conn.fetchrow(
            "SELECT count(*) AS n, count(*) FILTER (WHERE method = 'rules') AS rules, count(*) FILTER (WHERE method = 'router') AS router, "
            "count(*) FILTER (WHERE method = 'rules-only') AS rules_only, count(*) FILTER (WHERE gated) AS gated, count(*) FILTER (WHERE top_tier) AS top, "
            "coalesce(sum(cardinality(dropped)), 0) AS dropped FROM story_events WHERE classified_at >= $1", now - timedelta(days=1))
        runs = [{"runAt": _iso(r["run_at"]), "status": r["status"], "waiting": r["waiting"], "stories": r["stories"], "rules": r["by_rules"],
                 "router": r["by_router"], "rulesOnly": r["rules_only"], "dropped": r["dropped_ids"], "gated": r["gated"], "cards": _j(r["cards"]),
                 "calls": _j(r["calls"]), "ms": r["ms"]}
                for r in await conn.fetch("SELECT * FROM world_classify_runs ORDER BY run_at DESC, id DESC LIMIT 12")]
        last = await gold.latest(conn)
    live = {k: (last["metrics"] or {}).get(k) for k in ("events", "links", "cards")} if last else None
    return {"asOf": now.isoformat(timespec="seconds"), "engine": CD.VERSION, "queue": queue, "recent": recent, "counts24h": counts,
            "events24h": dict(events) if events else {}, "runs": runs, "spend": spend,
            "gate": {"relevance": CD.RELEVANCE_MIN, "sigma": CD.SIGMA_GATE, "sigmaTop": CD.SIGMA_TOP, "importanceTop": CD.TOP_IMPORTANCE,
                     "priorityTypes": sorted(C.PRIORITY)},
            "criteria": [c for _, c in V2.CRITERIA],
            "gold": {"floors": {k: gold.FLOORS[k] for k in ("events", "links", "cards")},
                     "measured": {k: gold.MEASURED[k] for k in ("events", "links", "cards")}, "live": live,
                     "liveAt": last["runAt"] if last else None},
            "types": {e["code"]: e["name"] for e in ED.EVENT_TYPES}}


@router.get("/admin/impact-cards")
async def admin_board(request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    return _reply(await board(request.app.state.store, _now()))


class ReviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(default="", max_length=600)


async def _review(request: Request, ctx: Ctx, card_id: int, status: str, reason: str) -> Response:
    store = request.app.state.store
    if status == "rejected" and len(reason.strip()) < 4:
        raise fail(422, "reason_required", "Say why the card is rejected (at least a few words).")
    async with store.pool.acquire() as conn:
        row = await conn.fetchrow("SELECT id, story_id, status FROM impact_cards WHERE id = $1", card_id)
        if row is None:
            raise fail(404, "not_found", "No such card.")
        if row["status"] != "review":
            raise fail(409, "not_waiting", f"This card is {STATUS_LABEL.get(row['status'], row['status']).lower()}: only a card waiting for review "
                                           "is approved or rejected, once.")
        await conn.execute("UPDATE impact_cards SET status = $2, reviewer = $3, reviewer_id = $4, reviewed_at = now(), review_reason = $5 "
                           "WHERE id = $1 AND status = 'review'", card_id, status, _who(ctx), ctx.user_id, reason.strip())
    await audit(store.pool, str(ctx.user_id), f"impact_card_{'approve' if status == 'approved' else 'reject'}", str(card_id), ip_of(request),
                story=row["story_id"], reason=reason.strip()[:200])
    try:
        await store.redis.incr(V2.GEN_KEY)
    except Exception:   # nosec B110 - the reader's copy expires within a minute anyway
        pass
    return _reply({"status": "ok", **(await board(store, _now()))})


@router.post("/admin/impact-cards/{card_id}/approve")
async def admin_approve(card_id: int, body: ReviewIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    return await _review(request, ctx, card_id, "approved", body.reason)


@router.post("/admin/impact-cards/{card_id}/reject")
async def admin_reject(card_id: int, body: ReviewIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    return await _review(request, ctx, card_id, "rejected", body.reason)


class KillIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    on: bool
    reason: str = Field(default="", max_length=300)


@router.post("/admin/impact-cards/kill")
async def admin_kill(body: KillIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    store = request.app.state.store
    try:
        await C.set_kill(store.redis, body.on)
    except Exception:
        raise fail(503, "redis_down", "Redis could not be written; while Redis is down no AI call is made anyway (the engine fails closed).")
    await audit(store.pool, str(ctx.user_id), "impact_engine_kill_on" if body.on else "impact_engine_kill_off", CD.VERSION, ip_of(request),
                reason=body.reason.strip()[:200])
    return _reply({"status": "ok", **(await board(store, _now()))})


__all__: List[str] = ["router", "board", "card_json"]
