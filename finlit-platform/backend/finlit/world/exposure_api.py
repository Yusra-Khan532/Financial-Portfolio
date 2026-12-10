"""Company exposure routes (Global Desk Part 13a, docs/WORLD.md D61-D64, task #589). The data layer itself: finlit/world/exposure.py.

For members once the desk is open (the world_desk switch on: signed in; administrators always), cached in Redis for 10 minutes and cleared by any review:
    GET /api/world/exposure/{symbol}   a company's verified facts (each with its report, page and quoted text) and the industry defaults that apply to it,
                                       each labelled as the FinLit team's judgement, never as a company fact

Administrators only (role, sign-in code, Origin and CSRF checked); every change is kept in company_exposure_changes and the audit log:
    GET  /api/world/admin/exposure?status=&symbol=   the review queue (pending by default): each figure with its quote, page, the quote check, the page
                                                     text around the quote, and the counts; the catalogue of types, metrics and units; the defaults
    GET  /api/world/admin/exposure/documents?symbol= the company's stored documents (annual reports first) to quote from
    GET  /api/world/admin/exposure/extraction        Part 13b's extraction status: last run, reports read, figures proposed / held / rejected /
                                                     accepted, the free calls used per provider, the queue and the next window
    POST /api/world/admin/exposure/check             the quote check of a figure being written (nothing saved)
    POST /api/world/admin/exposure                   add one figure from a stored report; it waits for review like any other
    POST /api/world/admin/exposure/{id}/accept       make a pending figure a company fact (its quote must be on the stored page)
    POST /api/world/admin/exposure/{id}/correct      change a pending figure, then accept it (a reason is needed)
    POST /api/world/admin/exposure/{id}/reject       reject a pending or accepted figure (a reason is needed)
    GET  /api/world/admin/exposure/{id}/changes      every change to one figure: who, when, before and after
Describes; never advises. Information only, not investment advice.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import orjson
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from ..auth.routes import Ctx, admin_ctx, fail, ip_of
from ..auth.service import audit, current
from . import exposure as X
from . import exposure_extract as XE
from .api import desk_on

router = APIRouter(prefix="/api/world")

GEN_KEY = "world:exposure:gen"
CACHE_SECONDS = 600
HEADERS = {"Cache-Control": "private, max-age=60", "Vary": "Cookie"}
NO_STORE = {"Cache-Control": "no-store"}
CLOSED = "The Global Desk is being prepared and is not open to members yet."
QUEUE_LIMIT = 50


async def _gate(request: Request) -> None:
    """Members (signed in) once the world_desk switch is on; administrators always (D64)."""
    try:
        ctx = await current(request)
    except Exception:   # an unreadable session is a visitor
        ctx = None
    if ctx is not None and ctx.authed and ctx.role == "admin":
        return
    if not await desk_on(request.app.state.store):
        raise fail(403, "desk_closed", CLOSED)
    if ctx is None or not ctx.authed:
        raise fail(401, "auth_required", "Sign in to see what companies disclose about their exposure.")


async def forget(store) -> None:
    try:
        await store.redis.incr(GEN_KEY)
    except Exception:   # nosec B110 - the cached copies expire after CACHE_SECONDS
        pass


@router.get("/exposure/{symbol}")
async def company_exposure(symbol: str, request: Request) -> Response:
    await _gate(request)
    store = request.app.state.store
    sym = symbol.strip().upper()
    if not X._SYMBOL.match(sym):
        raise fail(404, "not_found", "No such company.")
    try:
        gen = int(await store.redis.get(GEN_KEY) or 0)
        key = f"world:exposure:v1:{gen}:{sym}"
        raw = await store.redis.get(key)
    except Exception:
        key, raw = None, None
    if raw:
        return Response(content=raw if isinstance(raw, bytes) else str(raw).encode(), media_type="application/json", headers=HEADERS)
    view = await X.company_view(store.pool, sym)
    if view is None:
        raise fail(404, "not_found", "FinLit does not list this company.")
    body = orjson.dumps(view)
    if key:
        try:
            await store.redis.set(key, body, ex=CACHE_SECONDS)
        except Exception:   # nosec B110 - the cache is a convenience
            pass
    return Response(content=body, media_type="application/json", headers=HEADERS)


# ------------------------------------------------------------------------------------------------ Console > Company exposure
class FigureIn(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=30, pattern=r"^[A-Za-z0-9&][A-Za-z0-9&_.-]{0,29}$")
    fy: int = Field(..., ge=2000, le=2100)
    type: str = Field(..., max_length=40)
    metric: str = Field(..., max_length=48)
    value: Optional[float] = None
    value_text: Optional[str] = Field(None, max_length=X.TEXT_MAX)
    unit: str = Field(..., pattern="^(pct|inr_cr|inr_mn|inr_lakh|usd_mn|count|text)$")
    source_doc_url: str = Field(..., max_length=800)
    page: Optional[int] = Field(None, ge=1, le=5000)
    cited_text: Optional[str] = Field(None, max_length=X.QUOTE_MAX)
    note: str = Field("", max_length=X.NOTE_MAX)
    reason: str = Field("", max_length=300)


class CheckIn(BaseModel):
    source_doc_url: str = Field("", max_length=800)
    page: Optional[int] = Field(None, ge=1, le=5000)
    cited_text: Optional[str] = Field(None, max_length=X.QUOTE_MAX)
    value: Optional[float] = None
    unit: str = Field("pct", pattern="^(pct|inr_cr|inr_mn|inr_lakh|usd_mn|count|text)$")


class ReviewIn(BaseModel):
    reason: str = Field("", max_length=300)


class CorrectIn(BaseModel):
    reason: str = Field(..., max_length=300)
    fy: Optional[int] = Field(None, ge=2000, le=2100)
    type: Optional[str] = Field(None, max_length=40)
    metric: Optional[str] = Field(None, max_length=48)
    value: Optional[float] = None
    value_text: Optional[str] = Field(None, max_length=X.TEXT_MAX)
    unit: Optional[str] = Field(None, pattern="^(pct|inr_cr|inr_mn|inr_lakh|usd_mn|count|text)$")
    source_doc_url: Optional[str] = Field(None, max_length=800)
    page: Optional[int] = Field(None, ge=1, le=5000)
    cited_text: Optional[str] = Field(None, max_length=X.QUOTE_MAX)
    note: Optional[str] = Field(None, max_length=X.NOTE_MAX)


def _who(ctx: Ctx) -> str:
    return str(ctx.email or ctx.user_id or "admin")


def _admin_row(r: Dict[str, Any], names: Dict[str, str], context: Optional[Dict[str, str]], pages: Optional[int], changes: int,
               extraction: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    v = X._num(r["value"])
    return {"id": r["id"], "symbol": r["symbol"], "name": names.get(r["symbol"]) or r["symbol"], "fy": r["fy"], "fyLabel": X.fy_label(r["fy"]),
            "type": r["type"], "typeLabel": X.TYPES[r["type"]]["label"], "metric": r["metric"], "label": X.metric_label(r["type"], r["metric"]),
            "value": v, "valueText": r["value_text"], "unit": r["unit"], "shown": X.value_text(v, r["unit"], r["value_text"]), "line": X.fact_line(r),
            "source": {"url": r["source_doc_url"], "title": r["source_title"], "page": r["page"], "pages": pages, "quote": r["cited_text"]},
            "quoteCheck": r["quote_check"], "quoteLabel": X.QUOTE_LABEL.get(r["quote_check"], r["quote_check"]), "context": context,
            "figureInQuote": X.figure_in_quote(v, r["unit"], r["cited_text"]), "note": r["note"],
            "extractedBy": r["extracted_by"], "extractedAt": X._iso(r["extracted_at"]), "confidence": X._num(r["confidence"]),
            "verifiedBy": r["verified_by"], "verifiedAt": X._iso(r["verified_at"]), "status": r["status"], "statusLabel": X.STATUS_LABEL[r["status"]],
            "reason": r["reason"], "version": r["version"], "changes": changes, "extraction": extraction}


def _catalogue() -> Dict[str, Any]:
    return {"types": [{"type": k, "label": t["label"], "line": t["line"], "open": bool(t.get("open")), "openUnits": list(t.get("open") or ()),
                       "metrics": [{"metric": m, "label": lab, "units": list(units)} for m, (lab, units) in t["metrics"].items()]}
                      for k, t in X.TYPES.items()],
            "units": X.UNIT_LABEL, "statuses": X.STATUS_LABEL, "quote": X.QUOTE_LABEL}


async def _rows_out(conn, rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    syms = sorted({r["symbol"] for r in rows if r["symbol"]})
    names = {r["symbol"]: r["name"] for r in await conn.fetch("SELECT symbol, name FROM companies WHERE symbol = ANY($1::text[])", syms)}
    counts = {r["exposure_id"]: r["n"] for r in await conn.fetch(
        "SELECT exposure_id, count(*) AS n FROM company_exposure_changes WHERE exposure_id = ANY($1::bigint[]) GROUP BY 1", [r["id"] for r in rows])}
    extracted = await XE.item_info(conn, [r["id"] for r in rows if str(r.get("extracted_by") or "").startswith(XE.ACTOR_PREFIX)])
    out = []
    for r in rows:
        context, pages = None, None
        if r["source_doc_url"]:
            state, context, doc = await X.check_quote(conn, r["source_doc_url"], r["page"], r["cited_text"])
            pages = doc["pages"] if doc else None
            if r["status"] == "pending" and state != r["quote_check"]:      # the report was stored (or replaced) since: the queue shows today's check
                r = {**r, "quote_check": state}
        out.append(_admin_row(r, names, context, pages, counts.get(r["id"], 0), extracted.get(r["id"])))
    return out


@router.get("/admin/exposure")
async def admin_queue(request: Request, status: str = "pending", symbol: str = "", ctx: Ctx = Depends(admin_ctx)) -> Response:
    status = status if status in ("pending", "verified", "rejected", "superseded") else "pending"
    sym = symbol.strip().upper()[:30]
    async with request.app.state.store.pool.acquire() as conn:
        rows = [dict(r) for r in await conn.fetch(
            "SELECT * FROM company_exposure WHERE status = $1 AND ($2 = '' OR symbol = $2) ORDER BY "
            "CASE WHEN $1 = 'pending' THEN extracted_at END ASC, updated_at DESC, id DESC LIMIT $3", status, sym, QUEUE_LIMIT)]
        counts = {r["status"]: r["n"] for r in await conn.fetch(
            "SELECT status, count(*) AS n FROM company_exposure WHERE ($1 = '' OR symbol = $1 OR status = 'default') GROUP BY 1", sym)}
        companies = await conn.fetchval("SELECT count(DISTINCT symbol) FROM company_exposure WHERE status = 'verified'")
        defaults = [dict(r) for r in await conn.fetch(
            "SELECT level, level_name, type, metric, value, unit, note FROM company_exposure WHERE status = 'default' ORDER BY "
            "CASE level WHEN 'all' THEN 0 WHEN 'sector' THEN 1 WHEN 'industry' THEN 2 ELSE 3 END, level_name, type, metric")]
        out = await _rows_out(conn, rows)
    by_level: Dict[str, Dict[str, Any]] = {}
    for d in defaults:
        k = f"{d['level']}|{d['level_name']}"
        e = by_level.setdefault(k, {"level": d["level"], "levelLabel": X.LEVEL_LABEL.get(d["level"], d["level"]), "name": d["level_name"] or "All companies",
                                    "note": d["note"], "values": []})
        e["values"].append({"label": X.metric_label(d["type"], d["metric"]), "shown": X.value_text(X._num(d["value"]), d["unit"])})
    body = {"status": status, "symbol": sym, "rows": out, "limit": QUEUE_LIMIT,
            "counts": {s: counts.get(s, 0) for s in X.STATUSES}, "companies": companies or 0,
            "defaults": list(by_level.values()), "catalogue": _catalogue(),
            "labels": {"fact": X.FACT_LINE, "default": X.DEFAULT_LINE}}
    return Response(content=orjson.dumps(body), media_type="application/json", headers=NO_STORE)


@router.get("/admin/exposure/documents")
async def admin_documents(request: Request, symbol: str, ctx: Ctx = Depends(admin_ctx)) -> Response:
    sym = symbol.strip().upper()[:30]
    async with request.app.state.store.pool.acquire() as conn:
        name = await X.company_known(conn, sym) if X._SYMBOL.match(sym) else None
        rows = await conn.fetch(
            "SELECT link, kind, title, filed, jsonb_array_length(pages) AS pages FROM document_pages WHERE symbol = $1 AND link LIKE 'https://%' "
            "ORDER BY (kind = 'Annual report') DESC, filed DESC NULLS LAST, link LIMIT 40", sym)
    docs = [{"link": r["link"], "kind": r["kind"], "title": r["title"], "filed": X._iso(r["filed"]), "pages": r["pages"]} for r in rows]
    return Response(content=orjson.dumps({"symbol": sym, "name": name, "documents": docs}), media_type="application/json", headers=NO_STORE)


@router.get("/admin/exposure/extraction")
async def admin_extraction(request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    """The Extraction block (Part 13b): the last run, reports read, figures proposed, held, rejected and accepted, the free calls used, the queue."""
    body = await XE.status(request.app.state.store)
    return Response(content=orjson.dumps(body), media_type="application/json", headers=NO_STORE)


@router.post("/admin/exposure/check")
async def admin_check(body: CheckIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    async with request.app.state.store.pool.acquire() as conn:
        state, context, doc = await X.check_quote(conn, body.source_doc_url.strip() or None, body.page, body.cited_text)
    return Response(content=orjson.dumps({"quoteCheck": state, "quoteLabel": X.QUOTE_LABEL[state], "context": context,
                                          "pages": doc["pages"] if doc else None, "symbol": doc["symbol"] if doc else None,
                                          "figureInQuote": X.figure_in_quote(body.value, body.unit, body.cited_text)}),
                    media_type="application/json", headers=NO_STORE)


async def _after(request: Request, ctx: Ctx, action: str, row: Dict[str, Any], reason: str, touched: List[str]) -> Response:
    store = request.app.state.store
    await audit(store.pool, str(ctx.user_id), f"world_exposure_{action}", f"exposure#{row['id']}", ip_of(request), symbol=row["symbol"], fy=row["fy"],
                type=row["type"], metric=row["metric"], status=row["status"], version=row["version"], reason=reason)
    for sym in touched:
        await X.mark_stress_page(store.pool, sym)
    await forget(store)
    async with store.pool.acquire() as conn:
        out = (await _rows_out(conn, [row]))[0]
    return Response(content=orjson.dumps({"figure": out}), media_type="application/json", headers=NO_STORE)


@router.post("/admin/exposure")
async def admin_add(body: FigureIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    try:
        row = await X.propose(request.app.state.store.pool, body.model_dump(), "editor: " + _who(ctx))
    except ValueError as e:
        probs = e.args[0] if e.args and isinstance(e.args[0], list) else [str(e)]
        raise fail(422, "bad_figure", "Not saved: " + " ".join(probs), problems=probs)
    return await _after(request, ctx, "propose", row, body.reason, [])


async def _review(request: Request, ctx: Ctx, rid: int, action: str, reason: str, changes: Optional[Dict[str, Any]] = None) -> Response:
    try:
        row, prior = await X.review(request.app.state.store.pool, rid, action, _who(ctx), reason=reason, changes=changes)
    except X.ReviewError as e:
        raise fail(e.status, e.code, e.detail, problems=e.problems)
    if prior is not None:
        await audit(request.app.state.store.pool, str(ctx.user_id), "world_exposure_supersede", f"exposure#{prior['id']}", ip_of(request),
                    symbol=prior["symbol"], replaced_by=rid)
    was_fact = action == "reject" and row["status"] == "rejected"
    touched = [row["symbol"]] if (row["status"] == "verified" or was_fact) else []
    return await _after(request, ctx, action, row, reason, touched)


@router.post("/admin/exposure/{rid}/accept")
async def admin_accept(rid: int, body: ReviewIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    return await _review(request, ctx, rid, "accept", body.reason)


@router.post("/admin/exposure/{rid}/correct")
async def admin_correct(rid: int, body: CorrectIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    changes = {k: v for k, v in body.model_dump().items() if k != "reason" and v is not None}
    return await _review(request, ctx, rid, "correct", body.reason, changes)


@router.post("/admin/exposure/{rid}/reject")
async def admin_reject(rid: int, body: ReviewIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    return await _review(request, ctx, rid, "reject", body.reason)


@router.get("/admin/exposure/{rid}/changes")
async def admin_changes(rid: int, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT id, action, old, new, reason, actor, at FROM company_exposure_changes WHERE exposure_id = $1 ORDER BY id DESC", rid)
    out = [{"id": r["id"], "action": r["action"], "reason": r["reason"], "actor": r["actor"], "at": X._iso(r["at"]),
            "old": orjson.loads(r["old"]) if isinstance(r["old"], (str, bytes)) else r["old"],
            "new": orjson.loads(r["new"]) if isinstance(r["new"], (str, bytes)) else r["new"]} for r in rows]
    return Response(content=orjson.dumps({"id": rid, "changes": out}), media_type="application/json", headers=NO_STORE)
