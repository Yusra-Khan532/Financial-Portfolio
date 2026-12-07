"""The driver library's routes (Global Desk Part 9, docs/WORLD.md, task #580). The rule base itself: finlit/world/channels.py.

Public, behind the world_desk switch (members see them once the owner turns the switch on; administrators always do), cached in Redis for 10 minutes
and cleared at once by any edit:
    GET /api/world/drivers          every driver: what it is, its move, cadence, latest reading, how many channels and sectors it reaches, and the
                                    channel list, mechanisms and labels
    GET /api/world/drivers/{code}   one driver card: channels, the NSE sectors, industries and basic industries each touches with the direction and
                                    why, company notes, sources, related event types, last review
    GET /api/world/channels         the channels with their mechanism and how many rules use each
    GET /api/world/sectors          the reverse index: for each NSE sector, every driver rule that reaches it

Administrators only (role, sign-in code, Origin and CSRF checked); every change is a new immutable version (driver_rule_versions) and an audit event:
    GET  /api/world/admin/rules?driver=           cards, rules and company notes of every status, each with its publish problems
    POST /api/world/admin/rules/check             the sentence and the problems of a rule being written (nothing saved)
    POST /api/world/admin/rules                   add a rule (status active asks to publish it: refused while it has problems)
    PUT  /api/world/admin/rules/{id}              change a rule (or its status: active, draft, retired)
    POST /api/world/admin/company-rules           add a company note
    PUT  /api/world/admin/company-rules/{id}      change a company note
    PUT  /api/world/admin/drivers/{code}/card     change a driver card (move, note, sources, series)
    POST /api/world/admin/drivers/{code}/reviewed mark a driver card reviewed today
    GET  /api/world/admin/versions?kind=&ref=     every version of one rule, note or card
Describes; never advises. Information only, not investment advice.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import asyncpg
import orjson
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from ..auth.routes import Ctx, admin_ctx, fail, ip_of
from ..auth.service import audit, current
from . import channels as C
from .api import desk_on

router = APIRouter(prefix="/api/world")

CACHE_KEY = "world:library:v1"
CACHE_SECONDS = 600
HEADERS = {"Cache-Control": "private, max-age=60", "Vary": "Cookie"}
CLOSED = "The Global Desk is being prepared and is not open to members yet."


async def _gate(request: Request) -> None:
    """Members see the library once the world_desk switch is on; administrators always."""
    if await desk_on(request.app.state.store):
        return
    try:
        if (await current(request)).role == "admin":
            return
    except Exception:   # nosec B110 - an unreadable session is a visitor
        pass
    raise fail(403, "desk_closed", CLOSED)


async def lib(request: Request) -> Dict[str, Any]:
    store = request.app.state.store
    try:
        raw = await store.redis.get(CACHE_KEY)
    except Exception:
        raw = None
    if raw:
        return orjson.loads(raw)
    out = await C.library(store.pool)
    try:
        await store.redis.set(CACHE_KEY, orjson.dumps(out), ex=CACHE_SECONDS)
    except Exception:   # nosec B110 - the cache is a convenience
        pass
    return out


async def forget(store) -> None:
    try:
        await store.redis.delete(CACHE_KEY)
    except Exception:   # nosec B110 - the next build after the cache's expiry shows the change
        pass


def _reply(body: Any) -> Response:
    return Response(content=orjson.dumps(body), media_type="application/json", headers=HEADERS)


def _common(d: Dict[str, Any]) -> Dict[str, Any]:
    return {"labels": d["labels"], "reverseNote": d["reverseNote"], "disclaimer": d["disclaimer"], "asOf": d["asOf"]}


@router.get("/drivers")
async def drivers(request: Request) -> Response:
    await _gate(request)
    d = await lib(request)
    light = [{k: v for k, v in x.items() if k not in ("channels", "events", "sources")} | {"channelCodes": [c["code"] for c in x["channels"]]} for x in d["drivers"]]
    return _reply({"drivers": light, "channels": d["channels"], "mechanisms": d["mechanisms"], "counts": d["counts"], **_common(d)})


@router.get("/drivers/{code}")
async def driver(code: str, request: Request) -> Response:
    await _gate(request)
    d = await lib(request)
    one = next((x for x in d["drivers"] if x["code"] == code), None)
    if one is None:
        raise fail(404, "not_found", "No such driver in the library.")
    others = [{"code": x["code"], "name": x["name"], "familyLabel": x["familyLabel"]} for x in d["drivers"]]
    return _reply({"driver": one, "drivers": others, "channels": d["channels"], **_common(d)})


@router.get("/channels")
async def channels(request: Request) -> Response:
    await _gate(request)
    d = await lib(request)
    return _reply({"channels": d["channels"], "mechanisms": d["mechanisms"], **_common(d)})


@router.get("/sectors")
async def sectors(request: Request) -> Response:
    await _gate(request)
    d = await lib(request)
    return _reply({"sectors": d["sectors"], "counts": d["counts"], **_common(d)})


# ------------------------------------------------------------------------------------------------ the Console's Driver rules tab
class SourceIn(BaseModel):
    title: str = Field("", max_length=300)
    url: str = Field("", max_length=600)
    publisher: str = Field("", max_length=200)
    date: str = Field("", max_length=20)


class RuleIn(BaseModel):
    driver: str = Field(..., min_length=2, max_length=40)
    channel: str = Field(..., min_length=2, max_length=40)
    level: str = Field(..., pattern="^(sector|industry|basic_industry)$")
    code: str = Field(..., min_length=2, max_length=120)        # the NSE code, or the name at that level
    effect: str = Field(..., pattern="^(tailwind|headwind|mixed)$")
    tends: str = Field("", max_length=300)
    why: str = Field("", max_length=400)
    strength: str = Field("moderate", pattern="^(strong|moderate|weak)$")
    caveat: str = Field("", max_length=400)
    sources: List[SourceIn] = Field(default_factory=list, max_length=12)
    status: str = Field("active", pattern="^(active|draft|retired)$")
    reason: str = Field("", max_length=300)


class CompanyRuleIn(BaseModel):
    driver: str = Field(..., min_length=2, max_length=40)
    channel: str = Field(..., min_length=2, max_length=40)
    symbol: str = Field(..., min_length=1, max_length=30, pattern=r"^[A-Za-z0-9&][A-Za-z0-9&_.-]{0,29}$")
    effect: str = Field(..., pattern="^(tailwind|headwind|mixed)$")
    tends: str = Field("", max_length=300)
    why: str = Field("", max_length=400)
    basis: str = Field(..., pattern="^(exporter|importer|overseas|business)$")
    strength: str = Field("moderate", pattern="^(strong|moderate|weak)$")
    caveat: str = Field("", max_length=400)
    sources: List[SourceIn] = Field(default_factory=list, max_length=12)
    status: str = Field("active", pattern="^(active|draft|retired)$")
    reason: str = Field("", max_length=300)


class CheckIn(BaseModel):
    kind: str = Field("sector", pattern="^(sector|company)$")
    rule: Dict[str, Any]


class CardIn(BaseModel):
    move: str = Field(..., max_length=200)
    note: str = Field("", max_length=400)
    series: Optional[str] = Field(None, max_length=20)
    sources: List[SourceIn] = Field(default_factory=list, max_length=12)
    reason: str = Field("", max_length=300)


def _who(ctx: Ctx) -> str:
    return str(ctx.email or ctx.user_id or "admin")


def _src(sources: List[SourceIn]) -> List[Dict[str, str]]:
    return [{"title": C.clean(s.title), "url": s.url.strip(), "publisher": C.clean(s.publisher), "date": s.date.strip()}
            for s in sources if C.clean(s.title) or s.url.strip()]


async def _context(conn) -> Dict[str, Any]:
    moves = {r["code"]: r["move"] for r in await conn.fetch(
        "SELECT d.code, l.move FROM world_drivers d JOIN driver_library l ON l.driver = d.code WHERE d.status = 'active'")}
    chans = [r["code"] for r in await conn.fetch("SELECT code FROM world_channels WHERE status = 'active'")]
    return {"moves": moves, "channels": chans}


async def _company_name(conn, symbol: str) -> Optional[str]:
    name = await conn.fetchval("SELECT name FROM companies WHERE symbol = $1", symbol)
    if name:
        return name
    if await conn.fetchval("SELECT 1 FROM company_classification WHERE symbol = $1", symbol):
        return symbol
    return None


def _sector_values(body: RuleIn) -> Dict[str, Any]:
    node = C.find(body.level, body.code)
    return {"driver": body.driver.strip(), "channel": body.channel.strip(), "level": body.level, "nse_code": node["code"] if node else body.code.strip(),
            "effect": body.effect, "tends": C.clean(body.tends), "why": C.clean(body.why), "strength": body.strength, "caveat": C.clean(body.caveat),
            "sources": _src(body.sources)}


def _company_values(body: CompanyRuleIn) -> Dict[str, Any]:
    return {"driver": body.driver.strip(), "channel": body.channel.strip(), "symbol": body.symbol.strip().upper(), "effect": body.effect,
            "tends": C.clean(body.tends), "why": C.clean(body.why), "basis": body.basis, "strength": body.strength, "caveat": C.clean(body.caveat),
            "sources": _src(body.sources)}


def _admin_rule(r: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
    node = C.ns_get(r["nse_code"])
    move = ctx["moves"].get(r["driver"])
    v = {k: r[k] for k in C._RULE_FIELDS} | {"sources": C._sources(r["sources"])}
    return {"id": r["id"], **{k: v[k] for k in ("driver", "channel", "level", "effect", "tends", "why", "strength", "caveat", "sources")},
            "code": r["nse_code"], "name": node["name"] if node else None, "sector": node["sector"] if node else None, "status": r["status"],
            "version": r["version"], "origin": r["origin"], "edited": r["edited"], "updatedBy": r["updated_by"], "updatedAt": C._iso(r["updated_at"]),
            "line": C.rule_line(move, node["name"], r["tends"]) if move and node else None, "problems": C.problems(v, move, ctx["channels"])}


def _admin_company(r: Dict[str, Any], ctx: Dict[str, Any], name: Optional[str]) -> Dict[str, Any]:
    move = ctx["moves"].get(r["driver"])
    v = {k: r[k] for k in C._CO_FIELDS} | {"sources": C._sources(r["sources"])}
    return {"id": r["id"], **{k: v[k] for k in ("driver", "channel", "symbol", "effect", "tends", "why", "basis", "strength", "caveat", "sources")},
            "name": name, "status": r["status"], "version": r["version"], "origin": r["origin"], "edited": r["edited"], "updatedBy": r["updated_by"],
            "updatedAt": C._iso(r["updated_at"]), "line": C.company_line(move, name, r["tends"]) if move and name else None,
            "problems": C.problems(v, move, ctx["channels"], company=name, need_sources=True)}


@router.get("/admin/rules")
async def admin_rules(request: Request, driver: str = "", ctx: Ctx = Depends(admin_ctx)) -> Response:
    store = request.app.state.store
    async with store.pool.acquire() as conn:
        cx = await _context(conn)
        cards = [dict(r) for r in await conn.fetch(
            "SELECT d.code, d.name, d.family, d.what, l.* FROM world_drivers d LEFT JOIN driver_library l ON l.driver = d.code "
            "WHERE d.status = 'active' ORDER BY d.sort, d.code")]
        chans = [dict(r) for r in await conn.fetch("SELECT code, name, mechanism, line FROM world_channels WHERE status = 'active' ORDER BY sort")]
        rules = [dict(r) for r in await conn.fetch(
            "SELECT * FROM driver_sector_rules WHERE ($1 = '' OR driver = $1) ORDER BY driver, status, channel, id", driver.strip()[:40])]
        cos = [dict(r) for r in await conn.fetch(
            "SELECT * FROM driver_company_rules WHERE ($1 = '' OR driver = $1) ORDER BY driver, status, channel, id", driver.strip()[:40])]
        names = {r["symbol"]: r["name"] for r in await conn.fetch("SELECT symbol, name FROM companies WHERE symbol = ANY($1::text[])",
                                                                   sorted({c["symbol"] for c in cos}))}
        counts = {r["driver"]: dict(r) for r in await conn.fetch(
            "SELECT driver, count(*) FILTER (WHERE status = 'active') AS active, count(*) FILTER (WHERE status = 'draft') AS draft, "
            "count(*) FILTER (WHERE status = 'retired') AS retired FROM driver_sector_rules GROUP BY driver")}
    out_cards = []
    for c in cards:
        n = counts.get(c["code"]) or {}
        card = {"move": c["move"], "note": c["note"], "sources": C._sources(c["sources"])} if c.get("driver") else None
        out_cards.append({"code": c["code"], "name": c["name"], "familyLabel": C.FAMILY_LABEL.get(c["family"], c["family"]), "what": c["what"],
                          "move": c.get("move"), "note": c.get("note") or "", "series": c.get("series"), "sources": card["sources"] if card else [],
                          "version": c.get("version"), "edited": c.get("edited"), "reviewedBy": c.get("reviewed_by"), "reviewedAt": C._iso(c.get("reviewed_at")),
                          "problems": C.card_problems(card) if card else ["No library card yet: write its move and two dated sources."],
                          "rules": {"active": n.get("active", 0), "draft": n.get("draft", 0), "retired": n.get("retired", 0)}})
    from .. import global_markets as gm
    return Response(content=orjson.dumps({
        "drivers": out_cards, "channels": chans, "rules": [_admin_rule(r, cx) for r in rules],
        "companies": [_admin_company(r, cx, names.get(r["symbol"]) or (r["symbol"] if r["symbol"] else None)) for r in cos],
        "series": [{"key": s["key"], "label": s["label"]} for s in gm.SERIES],
        "targets": [{"code": n["code"], "level": n["level"], "name": n["name"], "sector": n["sector"], "industry": n["industry"]}
                    for n in sorted(C.nodes().values(), key=lambda n: (n["code"]))],
        "labels": {"effect": C.EFFECT_LABEL, "strength": C.STRENGTH_LABEL, "level": C.LEVEL_LABEL, "basis": C.BASIS_LABEL},
        "reviewDays": C.REVIEW_DAYS}, default=str), media_type="application/json", headers={"Cache-Control": "no-store"})


@router.post("/admin/rules/check")
async def admin_check(body: CheckIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    async with request.app.state.store.pool.acquire() as conn:
        cx = await _context(conn)
        try:
            if body.kind == "company":
                b = CompanyRuleIn(**{"effect": "mixed", "basis": "business", **body.rule})
                v = _company_values(b)
                name = await _company_name(conn, v["symbol"])
                move = cx["moves"].get(v["driver"])
                probs = C.problems(v, move, cx["channels"], company=name, need_sources=True)
                line = C.company_line(move, name, v["tends"]) if move and name else None
            else:
                b2 = RuleIn(**{"effect": "mixed", **body.rule})
                v = _sector_values(b2)
                node = C.ns_get(v["nse_code"])
                move = cx["moves"].get(v["driver"])
                probs = C.problems(v, move, cx["channels"])
                line = C.rule_line(move, node["name"], v["tends"]) if move and node else None
        except ValueError as e:
            raise fail(422, "bad_rule", str(e)[:300])
    return Response(content=orjson.dumps({"line": line, "problems": probs}), media_type="application/json", headers={"Cache-Control": "no-store"})


async def _save(request: Request, ctx: Ctx, kind: str, values: Dict[str, Any], status: str, reason: str, rid: Optional[int]) -> Dict[str, Any]:
    store = request.app.state.store
    table = "driver_sector_rules" if kind == "sector" else "driver_company_rules"
    fields = C._RULE_FIELDS if kind == "sector" else C._CO_FIELDS
    who = _who(ctx)
    async with store.pool.acquire() as conn:
        cx = await _context(conn)
        move = cx["moves"].get(values["driver"])
        if kind == "sector":
            probs = C.problems(values, move, cx["channels"])
            name = None
        else:
            name = await _company_name(conn, values["symbol"])
            probs = C.problems(values, move, cx["channels"], company=name, need_sources=True)
        if status == "active" and probs:
            raise fail(422, "not_publishable", "Not published: " + " ".join(probs), problems=probs)
        if move is None or values["channel"] not in cx["channels"]:
            raise fail(422, "bad_rule", "Choose one of the drivers and one of the channels.", problems=probs)
        if kind == "sector" and C.ns_get(values["nse_code"]) is None:
            raise fail(422, "bad_rule", "Choose an NSE sector, industry or basic industry that exists at that level.", problems=probs)
        vals = [orjson.dumps(values[f]).decode() if f == "sources" else values[f] for f in fields]
        cols = ", ".join(fields)
        try:
            async with conn.transaction():
                old = None
                if rid is None:
                    ph = ", ".join(f"${i}::jsonb" if f == "sources" else f"${i}" for i, f in enumerate(fields, 1))
                    n = len(fields)
                    row = await conn.fetchrow(
                        f"INSERT INTO {table} ({cols}, status, origin, edited, created_by, updated_by) "        # nosec B608 - fixed table and column names
                        f"VALUES ({ph}, ${n + 1}, 'editor', true, ${n + 2}, ${n + 2}) RETURNING *", *vals, status, who)
                else:
                    old = await conn.fetchrow(f"SELECT * FROM {table} WHERE id = $1 FOR UPDATE", rid)       # nosec B608
                    if old is None:
                        raise fail(404, "not_found", "No such rule.")
                    sets = ", ".join(f"{f} = ${i}::jsonb" if f == "sources" else f"{f} = ${i}" for i, f in enumerate(fields, 2))
                    n = len(fields) + 1
                    row = await conn.fetchrow(
                        f"UPDATE {table} SET {sets}, status = ${n + 1}, version = version + 1, edited = true, updated_by = ${n + 2}, "   # nosec B608
                        f"updated_at = now() WHERE id = $1 RETURNING *", rid, *vals, status, who)
                action = "add" if old is None else ("retire" if status == "retired" and old["status"] != "retired" else
                                                    "publish" if status == "active" and old["status"] != "active" else "edit")
                await C.write_version(conn, kind, str(row["id"]), row["version"], action, C.snapshot(dict(row), fields), who, reason)
        except asyncpg.UniqueViolationError:
            raise fail(409, "duplicate", "A rule for this driver, channel and target already exists: change that one instead.")
    target = values.get("nse_code") or values.get("symbol")
    await audit(store.pool, str(ctx.user_id), f"world_rule_{action}" if kind == "sector" else f"world_company_rule_{action}", f"{kind}#{row['id']}",
                ip_of(request), driver=values["driver"], channel=values["channel"], rule_target=target, status=status, version=row["version"], reason=reason)
    await forget(store)
    r = dict(row)
    return _admin_rule(r, cx) if kind == "sector" else _admin_company(r, cx, name)


@router.post("/admin/rules")
async def add_rule(body: RuleIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    return Response(content=orjson.dumps({"rule": await _save(request, ctx, "sector", _sector_values(body), body.status, body.reason, None)}),
                    media_type="application/json")


@router.put("/admin/rules/{rid}")
async def edit_rule(rid: int, body: RuleIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    return Response(content=orjson.dumps({"rule": await _save(request, ctx, "sector", _sector_values(body), body.status, body.reason, rid)}),
                    media_type="application/json")


@router.post("/admin/company-rules")
async def add_company_rule(body: CompanyRuleIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    return Response(content=orjson.dumps({"rule": await _save(request, ctx, "company", _company_values(body), body.status, body.reason, None)}),
                    media_type="application/json")


@router.put("/admin/company-rules/{rid}")
async def edit_company_rule(rid: int, body: CompanyRuleIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    return Response(content=orjson.dumps({"rule": await _save(request, ctx, "company", _company_values(body), body.status, body.reason, rid)}),
                    media_type="application/json")


@router.put("/admin/drivers/{code}/card")
async def edit_card(code: str, body: CardIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    from .. import global_markets as gm
    store = request.app.state.store
    card = {"move": C.clean(body.move), "note": C.clean(body.note), "sources": _src(body.sources)}
    probs = C.card_problems(card)
    series = (body.series or "").strip() or None
    if series and series not in {s["key"] for s in gm.SERIES}:
        probs.append("Choose a series from the world markets tracker, or none.")
    if probs:
        raise fail(422, "not_publishable", "Not saved: " + " ".join(probs), problems=probs)
    who = _who(ctx)
    async with store.pool.acquire() as conn:
        if not await conn.fetchval("SELECT 1 FROM world_drivers WHERE code = $1 AND status = 'active'", code):
            raise fail(404, "not_found", "No such driver.")
        async with conn.transaction():
            row = await conn.fetchrow(
                """INSERT INTO driver_library (driver, move, series, note, sources, origin, edited, reviewed_by, reviewed_at, updated_by)
                   VALUES ($1, $2, $3, $4, $5::jsonb, 'editor', true, $6, now(), $6)
                   ON CONFLICT (driver) DO UPDATE SET move = EXCLUDED.move, series = EXCLUDED.series, note = EXCLUDED.note, sources = EXCLUDED.sources,
                   edited = true, version = driver_library.version + 1, reviewed_by = EXCLUDED.reviewed_by, reviewed_at = now(), updated_by = EXCLUDED.updated_by,
                   updated_at = now() RETURNING *""", code, card["move"], series, card["note"], orjson.dumps(card["sources"]).decode(), who)
            await C.write_version(conn, "driver", code, row["version"], "edit", C.snapshot(dict(row), ("move", "series", "note", "sources")), who, body.reason)
    await audit(store.pool, str(ctx.user_id), "world_driver_card_edit", code, ip_of(request), version=row["version"], reason=body.reason)
    await forget(store)
    return Response(content=orjson.dumps({"driver": code, "version": row["version"], "reviewedAt": C._iso(row["reviewed_at"])}), media_type="application/json")


class ReviewedIn(BaseModel):
    note: str = Field("", max_length=300)


@router.post("/admin/drivers/{code}/reviewed")
async def mark_reviewed(code: str, body: ReviewedIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    store = request.app.state.store
    who = _who(ctx)
    async with store.pool.acquire() as conn:
        row = await conn.fetchrow("UPDATE driver_library SET reviewed_by = $2, reviewed_at = now() WHERE driver = $1 RETURNING *", code, who)
        if row is None:
            raise fail(404, "not_found", "No such driver card.")
        await C.write_version(conn, "driver", code, row["version"], "reviewed", C.snapshot(dict(row), ("move", "series", "note", "sources")), who, body.note)
    await audit(store.pool, str(ctx.user_id), "world_driver_reviewed", code, ip_of(request), note=body.note)
    await forget(store)
    return Response(content=orjson.dumps({"driver": code, "reviewedBy": who, "reviewedAt": C._iso(row["reviewed_at"])}), media_type="application/json")


@router.get("/admin/versions")
async def versions(request: Request, kind: str, ref: str, ctx: Ctx = Depends(admin_ctx)) -> Response:
    if kind not in ("sector", "company", "driver"):
        raise fail(400, "bad_kind", "kind is sector, company or driver.")
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM driver_rule_versions WHERE kind = $1 AND ref = $2 ORDER BY id DESC LIMIT 100", kind, ref[:60])
    out = [{"version": r["version"], "action": r["action"], "actor": r["actor"], "at": C._iso(r["at"]), "reason": r["reason"],
            "snapshot": orjson.loads(r["snapshot"]) if isinstance(r["snapshot"], (str, bytes)) else r["snapshot"]} for r in rows]
    return Response(content=orjson.dumps({"versions": out, "asOf": datetime.now(timezone.utc).isoformat()}), media_type="application/json",
                    headers={"Cache-Control": "no-store"})
