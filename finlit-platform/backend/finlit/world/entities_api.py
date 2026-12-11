"""The Console's World names tab (Global Desk Part 2, docs/WORLD.md): the entity dictionary, its aliases and the log of names nothing matched.
Administrators only (role, sign-in code, Origin and CSRF checked); every change is kept in the audit log.

    GET  /api/world/admin/entities?q=&kind=          counts, and the entities matching q (name, id or any alias) with their aliases
    GET  /api/world/admin/aliases?status=&source=&q= aliases by status (the review queue: candidates from Wikidata and GDELT)
    POST /api/world/admin/entities/{id}/aliases      an editor's alias for an entity (audit world_alias_add)
    PUT  /api/world/admin/aliases/{id}               approve (active), reject, or send back to candidate (audit world_alias_review)
    GET  /api/world/admin/mentions?status=&q=        the unresolved-mention log, most seen first
    POST /api/world/admin/mentions/{id}/dismiss      not a name to link (audit world_mention_dismiss)
    POST /api/world/admin/mentions/{id}/link         it is this entity: the mention is linked and becomes an editor's alias (audit world_mention_link)
    POST /api/world/admin/entities/match             what the matcher links in a line of text (nothing is written)
    GET  /api/world/admin/taxonomy                   the world drivers and event types
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from .. import jsonx
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from ..auth.routes import Ctx, admin_ctx, fail, ip_of
from ..auth.service import audit
from . import entities as E
from . import matcher as M

router = APIRouter(prefix="/api/world/admin")

LIST_LIMIT = 60
ALIAS_LIMIT = 60
LANG_RE = r"^[a-z]{2,3}$"


def _json(body: Any) -> Response:
    return Response(content=jsonx.dumps(body, default=str), media_type="application/json", headers={"Cache-Control": "no-store"})


def _iso(d) -> Optional[str]:
    return d.isoformat() if d else None


def _alias(r: Dict[str, Any]) -> Dict[str, Any]:
    return {"id": r["id"], "entityId": r["entity_id"], "alias": r["alias"], "lang": r["lang"], "source": r["source"], "confidence": round(float(r["confidence"]), 3),
            "caseSensitive": r["case_sensitive"], "context": list(r["context"] or []), "avoid": list(r["avoid"] or []), "status": r["status"],
            "note": r["note"], "reviewedAt": _iso(r.get("reviewed_at")), **({"entityName": r["entity_name"]} if "entity_name" in r else {})}


def _entity(r: Dict[str, Any], aliases: List[Dict[str, Any]]) -> Dict[str, Any]:
    codes = r["codes"]
    codes = jsonx.loads(codes) if isinstance(codes, (str, bytes)) else (codes or {})
    return {"id": r["id"], "kind": r["kind"], "name": r["name"], "country": r["country"], "codes": codes, "drivers": list(r["drivers"] or []),
            "qid": r["qid"], "wikidataAt": _iso(r.get("wikidata_at")), "source": r["source"], "status": r["status"], "aliases": aliases}


async def _counts(conn) -> Dict[str, Any]:
    kinds = {r["kind"]: r["n"] for r in await conn.fetch("SELECT kind, count(*) AS n FROM entities WHERE status = 'active' GROUP BY kind")}
    aliases = {r["status"]: r["n"] for r in await conn.fetch("SELECT status, count(*) AS n FROM entity_aliases GROUP BY status")}
    mentions = {r["status"]: r["n"] for r in await conn.fetch("SELECT status, count(*) AS n FROM unresolved_mentions GROUP BY status")}
    meta = {r["key"]: {"value": r["value"], "at": _iso(r["updated_at"])} for r in await conn.fetch(
        "SELECT key, value, updated_at FROM world_meta WHERE key IN ('seed_version', 'refreshed_at')")}
    return {"kinds": kinds, "entities": sum(kinds.values()), "aliases": aliases, "mentions": mentions,
            "withQid": await conn.fetchval("SELECT count(*) FROM entities WHERE status = 'active' AND qid IS NOT NULL"),
            "drivers": await conn.fetchval("SELECT count(*) FROM world_drivers WHERE status = 'active'"),
            "eventTypes": await conn.fetchval("SELECT count(*) FROM event_types WHERE status = 'active'"),
            "seedVersion": (meta.get("seed_version") or {}).get("value"), "refreshedAt": (meta.get("refreshed_at") or {}).get("at")}


@router.get("/entities")
async def list_entities(request: Request, q: str = "", kind: str = "", ctx: Ctx = Depends(admin_ctx)) -> Response:
    store = request.app.state.store
    q = q.strip()[:80]
    key = E.norm(q) if q else ""
    async with store.pool.acquire() as conn:
        counts = await _counts(conn)
        rows = [dict(r) for r in await conn.fetch(
            """SELECT e.* FROM entities e
               WHERE e.status = 'active' AND ($2 = '' OR e.kind = $2)
                 AND ($1 = '' OR e.id ILIKE '%' || $1 || '%' OR e.name ILIKE '%' || $1 || '%'
                      OR EXISTS (SELECT 1 FROM entity_aliases a WHERE a.entity_id = e.id AND a.norm LIKE $3 || '%'))
               ORDER BY (lower(e.name) = lower($1)) DESC, (e.id ILIKE '%:' || $1) DESC, e.kind, e.name LIMIT $4""",
            q, kind.strip()[:20], key, LIST_LIMIT)]
        ids = [r["id"] for r in rows]
        arows = [dict(r) for r in await conn.fetch(
            "SELECT * FROM entity_aliases WHERE entity_id = ANY($1::text[]) ORDER BY entity_id, status, source, alias", ids)]
    by: Dict[str, List[Dict[str, Any]]] = {}
    for a in arows:
        lst = by.setdefault(a["entity_id"], [])
        if len(lst) < ALIAS_LIMIT:
            lst.append(_alias(a))
    return _json({"counts": counts, "entities": [_entity(r, by.get(r["id"], [])) for r in rows], "limit": LIST_LIMIT, "kinds": list(E.D.KINDS)})


@router.get("/aliases")
async def list_aliases(request: Request, status: str = "candidate", source: str = "", q: str = "", ctx: Ctx = Depends(admin_ctx)) -> Response:
    if status not in E.ALIAS_STATUSES:
        raise fail(400, "bad_status", "Status is active, candidate or rejected.")
    key = E.norm(q.strip()[:80]) if q.strip() else ""
    async with request.app.state.store.pool.acquire() as conn:
        rows = [dict(r) for r in await conn.fetch(
            """SELECT a.*, e.name AS entity_name FROM entity_aliases a JOIN entities e ON e.id = a.entity_id
               WHERE a.status = $1 AND ($2 = '' OR a.source = $2) AND ($3 = '' OR a.norm LIKE '%' || $3 || '%' OR e.name ILIKE '%' || $3 || '%')
               ORDER BY a.updated_at DESC, a.id DESC LIMIT 200""", status, source.strip()[:20], key)]
        total = await conn.fetchval("SELECT count(*) FROM entity_aliases WHERE status = $1", status)
    return _json({"aliases": [_alias(r) for r in rows], "total": total})


class AliasIn(BaseModel):
    alias: str = Field(..., min_length=1, max_length=120)
    lang: str = Field("en", pattern=LANG_RE)
    context: List[str] = Field(default_factory=list, max_length=20)
    avoid: List[str] = Field(default_factory=list, max_length=20)
    caseSensitive: Optional[bool] = None
    note: str = Field("", max_length=300)


def _words(xs: List[str]) -> List[str]:
    return [w.strip()[:60] for w in xs if w and w.strip()][:20]


@router.post("/entities/{eid}/aliases")
async def add_alias(eid: str, body: AliasIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    store = request.app.state.store
    text = " ".join(body.alias.split())
    key = E.norm(text)
    if not key or not E.alnum_len(text):
        raise fail(400, "bad_alias", "The alias has no letters or digits.")
    case = body.caseSensitive if body.caseSensitive is not None else E.alnum_len(text) <= 4
    async with store.pool.acquire() as conn:
        if not await conn.fetchval("SELECT 1 FROM entities WHERE id = $1", eid):
            raise fail(404, "not_found", "No such entity.")
        row = await conn.fetchrow(
            """INSERT INTO entity_aliases (entity_id, alias, norm, lang, source, confidence, case_sensitive, context, avoid, status, note, created_by,
                                           reviewed_by, reviewed_at, updated_at)
               VALUES ($1, $2, $3, $4, 'editor', 1.0, $5, $6, $7, 'active', $8, $9, $9, now(), now())
               ON CONFLICT (entity_id, norm, lang) DO UPDATE SET alias = EXCLUDED.alias, source = 'editor', confidence = 1.0,
                   case_sensitive = EXCLUDED.case_sensitive, context = EXCLUDED.context, avoid = EXCLUDED.avoid, status = 'active', note = EXCLUDED.note,
                   reviewed_by = EXCLUDED.reviewed_by, reviewed_at = now(), updated_at = now()
               RETURNING *""", eid, text, key, body.lang, case, _words(body.context), _words(body.avoid), body.note, ctx.user_id)
        others = [r["entity_id"] for r in await conn.fetch(
            "SELECT DISTINCT entity_id FROM entity_aliases WHERE norm = $1 AND status = 'active' AND entity_id <> $2", key, eid)]
    await audit(store.pool, ctx.user_id, "world_alias_add", eid, ip_of(request), alias=text, lang=body.lang, context=_words(body.context),
                avoid=_words(body.avoid), alias_id=row["id"])
    M.forget()
    return _json({"alias": _alias(dict(row)), "sharedWith": others})


class ReviewIn(BaseModel):
    status: str = Field(..., pattern="^(active|candidate|rejected)$")
    note: str = Field("", max_length=300)


@router.put("/aliases/{aid}")
async def review_alias(aid: int, body: ReviewIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    store = request.app.state.store
    async with store.pool.acquire() as conn:
        row = await conn.fetchrow(
            "UPDATE entity_aliases SET status = $2, note = CASE WHEN $3 = '' THEN note ELSE $3 END, reviewed_by = $4, reviewed_at = now(), updated_at = now() "
            "WHERE id = $1 RETURNING *", aid, body.status, body.note, ctx.user_id)
    if row is None:
        raise fail(404, "not_found", "No such alias.")
    await audit(store.pool, ctx.user_id, "world_alias_review", row["entity_id"], ip_of(request), alias_id=aid, alias=row["alias"], status=body.status,
                note=body.note)
    M.forget()
    return _json({"alias": _alias(dict(row))})


def _mention(r: Dict[str, Any]) -> Dict[str, Any]:
    return {"id": r["id"], "mention": r["mention"], "lang": r["lang"], "reason": r["reason"], "kindHint": r["kind_hint"], "count": r["count"],
            "extractors": list(r["extractors"] or []), "candidates": list(r["candidates"] or []), "example": r["example"], "sourceRef": r["source_ref"],
            "firstSeen": _iso(r["first_seen"]), "lastSeen": _iso(r["last_seen"]), "status": r["status"], "entityId": r["entity_id"], "note": r["note"]}


@router.get("/mentions")
async def list_mentions(request: Request, status: str = "open", q: str = "", ctx: Ctx = Depends(admin_ctx)) -> Response:
    if status not in ("open", "dismissed", "linked"):
        raise fail(400, "bad_status", "Status is open, dismissed or linked.")
    key = E.norm(q.strip()[:80]) if q.strip() else ""
    async with request.app.state.store.pool.acquire() as conn:
        rows = [dict(r) for r in await conn.fetch(
            "SELECT * FROM unresolved_mentions WHERE status = $1 AND ($2 = '' OR norm LIKE '%' || $2 || '%') ORDER BY count DESC, last_seen DESC LIMIT 200",
            status, key)]
        total = await conn.fetchval("SELECT count(*) FROM unresolved_mentions WHERE status = $1", status)
    return _json({"mentions": [_mention(r) for r in rows], "total": total})


class DismissIn(BaseModel):
    note: str = Field("", max_length=300)


@router.post("/mentions/{mid}/dismiss")
async def dismiss_mention(mid: int, body: DismissIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    store = request.app.state.store
    async with store.pool.acquire() as conn:
        row = await conn.fetchrow("UPDATE unresolved_mentions SET status = 'dismissed', decided_by = $2, decided_at = now(), note = $3 WHERE id = $1 RETURNING *",
                                  mid, ctx.user_id, body.note)
    if row is None:
        raise fail(404, "not_found", "No such mention.")
    await audit(store.pool, ctx.user_id, "world_mention_dismiss", row["mention"], ip_of(request), mention_id=mid, note=body.note)
    return _json({"mention": _mention(dict(row))})


class LinkIn(BaseModel):
    entityId: str = Field(..., min_length=3, max_length=80)
    addAlias: bool = True
    context: List[str] = Field(default_factory=list, max_length=20)
    note: str = Field("", max_length=300)


@router.post("/mentions/{mid}/link")
async def link_mention(mid: int, body: LinkIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    store = request.app.state.store
    async with store.pool.acquire() as conn:
        async with conn.transaction():
            if not await conn.fetchval("SELECT 1 FROM entities WHERE id = $1 AND status = 'active'", body.entityId):
                raise fail(404, "not_found", "No such entity.")
            row = await conn.fetchrow(
                "UPDATE unresolved_mentions SET status = 'linked', entity_id = $2, decided_by = $3, decided_at = now(), note = $4 WHERE id = $1 RETURNING *",
                mid, body.entityId, ctx.user_id, body.note)
            if row is None:
                raise fail(404, "not_found", "No such mention.")
            alias = None
            if body.addAlias:
                text = " ".join(row["mention"].split())
                if row["mention"].islower():            # GDELT writes names in lower case
                    text = text.title()
                key = E.norm(text)
                case = E.alnum_len(text) <= 4
                alias = await conn.fetchrow(
                    """INSERT INTO entity_aliases (entity_id, alias, norm, lang, source, confidence, case_sensitive, context, status, note, created_by,
                                                   reviewed_by, reviewed_at, updated_at)
                       VALUES ($1, $2, $3, $4, 'editor', 1.0, $5, $6, 'active', $7, $8, $8, now(), now())
                       ON CONFLICT (entity_id, norm, lang) DO UPDATE SET status = 'active', case_sensitive = entity_aliases.case_sensitive AND entity_aliases.alias = EXCLUDED.alias, reviewed_by = EXCLUDED.reviewed_by, reviewed_at = now(),
                           context = CASE WHEN cardinality(EXCLUDED.context) > 0 THEN EXCLUDED.context ELSE entity_aliases.context END, updated_at = now()
                       RETURNING *""", body.entityId, text, key, row["lang"], case, _words(body.context), f"from logged mention {mid}", ctx.user_id)
    await audit(store.pool, ctx.user_id, "world_mention_link", body.entityId, ip_of(request), mention_id=mid, mention=row["mention"],
                alias_id=alias["id"] if alias else None)
    M.forget()
    return _json({"mention": _mention(dict(row)), "alias": _alias(dict(alias)) if alias else None})


class MatchIn(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)


@router.post("/entities/match")
async def try_match(body: MatchIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    d = await M.load(request.app.state.store.pool)
    return _json(d.match(body.text).as_dict())


@router.get("/taxonomy")
async def taxonomy(request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    async with request.app.state.store.pool.acquire() as conn:
        drivers = [dict(r) for r in await conn.fetch("SELECT code, name, family, cadence, what, entities, terms FROM world_drivers WHERE status = 'active' ORDER BY sort")]
        events = [dict(r) for r in await conn.fetch("SELECT code, name, family, cameo, acled, drivers, priority FROM event_types WHERE status = 'active' ORDER BY sort")]
    return _json({"drivers": [{**d, "entities": list(d["entities"]), "terms": list(d["terms"])} for d in drivers],
                  "eventTypes": [{**e, "cameo": list(e["cameo"]), "acled": list(e["acled"]), "drivers": list(e["drivers"])} for e in events]})
