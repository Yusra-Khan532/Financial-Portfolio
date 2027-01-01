"""/api/ipo-docs (task #927): which IPO has which offer document, one IPO's documents, and the PDF itself, streamed from its source.

    GET  /api/ipo-docs                    every IPO with a readable document: {"docs": {"1929": "DR"}, "notPublic": [..]} (letters: CODE)
    GET  /api/ipo-docs/ipo/{ipo_id}       one IPO's documents, the newest first, with what the reader page needs
    GET  /api/ipo-docs/{doc_id}/file      the PDF, passed through from the saved link; parts (Range) passed through too
    GET  /api/ipo-docs/coverage           how many issues have a document, how each site answers our server, and the links waiting for a decision
    POST /api/ipo-docs/{doc_id}/decide    an administrator: this is the company's document (and which one), or it is not

The browser names a document by its number only, never by an address. The file is never kept: no disk, no database, no cache (Cache-Control: no-store),
a few kilobytes in memory at a time. Public, as the IPO pages are."""
from __future__ import annotations

import asyncio
import logging
import re
import time
from typing import Any, Awaitable, Callable, Dict, List, Optional

import anyio
from fastapi import APIRouter, Depends, HTTPException, Path, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, Field

from ..auth.routes import NO_STORE, Ctx, admin_ctx
from . import remote, rules

log = logging.getLogger("finlit.ipodocs")
router = APIRouter(prefix="/api/ipo-docs")
CODE = {"DRHP": "D", "UDRHP": "U", "DRAFT PROSPECTUS": "F", "RHP": "R", "PROSPECTUS": "P"}
LABEL = {"DRHP": "DRHP", "UDRHP": "UDRHP", "DRAFT PROSPECTUS": "Draft prospectus", "RHP": "RHP", "PROSPECTUS": "Prospectus"}
INDEX_TTL_S = 300
AT_ONCE = 24                # files being passed through at the same time, all visitors together: each holds one connection and one small buffer
WAIT_S = 10.0
_index: Dict[str, Any] = {"t": 0.0, "body": None}
_gate = asyncio.Semaphore(AT_ONCE)
_ONE_RANGE = re.compile(r"^bytes=(\d{1,12})-(\d{1,12})?$")

OK_SQL = "SELECT id, ipo_id, doc_type, found_by, filing_date, status FROM ipo_docs WHERE status IN ('ok', 'not_public')"


def drop_index() -> None:
    _index.update(t=0.0, body=None)


@router.get("")
async def index(request: Request) -> JSONResponse:
    """Public. Every IPO's readable documents as letters, the one its button opens first."""
    if _index["body"] is None or time.monotonic() - _index["t"] > INDEX_TTL_S:
        async with request.app.state.store.pool.acquire() as conn:
            rows = [dict(r) for r in await conn.fetch(OK_SQL)]
        types: Dict[int, set] = {}
        for r in rows:
            if r["status"] == "ok":
                types.setdefault(r["ipo_id"], set()).add(r["doc_type"])
        docs = {str(i): "".join(CODE[t] for t in rules.BUTTON_FIRST if t in have) for i, have in sorted(types.items())}
        hidden = sorted({r["ipo_id"] for r in rows if r["status"] == "not_public"} - set(types))
        _index.update(t=time.monotonic(), body={"docs": docs, "notPublic": hidden})
    return JSONResponse(_index["body"], headers={"Cache-Control": "public, max-age=300"})


@router.get("/ipo/{ipo_id}")
async def one(request: Request, ipo_id: int = Path(..., ge=1, le=10_000_000)) -> JSONResponse:
    """Public. One IPO's readable documents, the newest first."""
    async with request.app.state.store.pool.acquire() as conn:
        ipo = await conn.fetchrow("SELECT ig_id, name, board FROM ipo_gmp WHERE ig_id = $1", ipo_id)
        rows = [dict(r) for r in await conn.fetch("SELECT * FROM ipo_docs WHERE ipo_id = $1 AND status IN ('ok', 'not_public')", ipo_id)] if ipo else []
    if not ipo:
        raise HTTPException(status_code=404, detail="No IPO with that id")
    docs = [{"id": d["id"], "type": d["doc_type"], "label": LABEL[d["doc_type"]], "date": d["filing_date"].isoformat() if d["filing_date"] else None,
             "source": d["source_name"], "sourceUrl": d["source_url"], "bytes": d["bytes"], "ranges": bool(d["ranges"]), "pages": d["pages"],
             "firstParts": list(d["first_parts"] or []), "checked": d["last_checked"].isoformat() if d["last_checked"] else None} for d in rules.best(rows)]
    return JSONResponse({"id": ipo["ig_id"], "name": ipo["name"], "board": ipo["board"], "docs": docs, "part": remote.PART,
                         "notPublic": not docs and any(d["status"] == "not_public" for d in rows)}, headers={"Cache-Control": "public, max-age=300"})


COVER_SQL = """SELECT g.ig_id, g.board, g.name, coalesce(bool_or(d.status = 'ok'), false) AS held, coalesce(bool_or(d.status = 'ok' AND d.doc_type IN ('DRHP', 'UDRHP')), false) AS drhp,
    coalesce(bool_or(d.status = 'new'), false) AS waiting FROM ipo_gmp g LEFT JOIN ipo_docs d ON d.ipo_id = g.ig_id GROUP BY g.ig_id, g.board, g.name"""
SITES_SQL = """SELECT split_part(split_part(coalesce(nullif(source_url, ''), found_url), '/', 3), ':', 1) AS host, status, count(*) AS n, count(*) FILTER (WHERE ranges) AS parts,
    max(bytes) AS largest, max(reason) AS why FROM ipo_docs WHERE last_checked IS NOT NULL GROUP BY 1, 2 ORDER BY 3 DESC"""
REVIEW_SQL = """SELECT d.id, d.ipo_id, g.name, d.doc_type, d.source_url, d.source_name, d.reason FROM ipo_docs d JOIN ipo_gmp g ON g.ig_id = d.ipo_id
    WHERE d.status = 'review' ORDER BY g.open_date DESC NULLS LAST, d.id LIMIT 1000"""
_coverage: Dict[str, Any] = {"t": 0.0, "body": None}


@router.get("/coverage")
async def coverage(request: Request) -> JSONResponse:
    """Public facts only: counts, how each site answers our server, and the links whose document is not certain (an administrator decides those)."""
    if _coverage["body"] is None or time.monotonic() - _coverage["t"] > 60:
        async with request.app.state.store.pool.acquire() as conn:
            issues = [dict(r) for r in await conn.fetch(COVER_SQL)]
            sites = [dict(r) for r in await conn.fetch(SITES_SQL)]
            review = [dict(r) for r in await conn.fetch(REVIEW_SQL)]

        def count(rows: List[dict]) -> Dict[str, int]:
            return {"issues": len(rows), "withDocument": sum(r["held"] for r in rows), "withDrhp": sum(r["drhp"] for r in rows),
                    "waiting": sum(r["waiting"] and not r["held"] for r in rows), "without": sum(not r["held"] and not r["waiting"] for r in rows)}
        _coverage.update(t=time.monotonic(), body={
            "all": count(issues), "mainboard": count([r for r in issues if r["board"] != "sme"]), "sme": count([r for r in issues if r["board"] == "sme"]),
            "sites": [{"site": s["host"], "status": s["status"], "links": s["n"], "sendsParts": s["parts"], "largestBytes": s["largest"],
                       "why": s["why"] if s["status"] != "ok" else None} for s in sites],
            "review": [{"id": r["id"], "ipo": r["ipo_id"], "name": r["name"], "type": r["doc_type"], "link": r["source_url"], "source": r["source_name"], "why": r["reason"]} for r in review]})
    return JSONResponse(_coverage["body"], headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex"})


class Decision(BaseModel):
    yes: bool
    type: Optional[str] = Field(None, pattern="^(DRHP|UDRHP|RHP|DRAFT PROSPECTUS|PROSPECTUS)$")


@router.post("/{doc_id}/decide")
async def decide(request: Request, body: Decision, doc_id: int = Path(..., ge=1), ctx: Ctx = Depends(admin_ctx)) -> JSONResponse:
    """An administrator has read a link of the review list. Yes: it is opened and checked in the next run and then offered; no: it never is."""
    async with request.app.state.store.pool.acquire() as conn:
        d = await conn.fetchrow("SELECT id, source_url, ipo_id FROM ipo_docs WHERE id = $1 AND status = 'review'", doc_id)
        if not d:
            raise HTTPException(status_code=404, detail="That link is not waiting for a decision.")
        site = await conn.fetchval("SELECT detail #>> '{company,website}' FROM ipo_gmp WHERE ig_id = $1", d["ipo_id"])
        if body.yes and not rules.allowed(d["source_url"] or "", site):
            raise HTTPException(status_code=409, detail="This site is not on the approved list, so its document cannot be opened inside FinLit.")
        if body.yes:
            await conn.execute("UPDATE ipo_docs SET accepted = true, status = 'new', reason = NULL, doc_type = coalesce($2, doc_type), next_check = now() WHERE id = $1", doc_id, body.type)
        else:
            await conn.execute("UPDATE ipo_docs SET status = 'rejected', reason = 'an administrator: not this company''s document' WHERE id = $1", doc_id)
    drop_index()
    _coverage["body"] = None
    return JSONResponse({"status": "ok"}, headers=NO_STORE)


# ------------------------------------------------------------------------------------------------ the file
def _http(app: Any) -> Any:
    """One client for the process: its connections to SEBI are kept open between parts, which saves a handshake per part."""
    if getattr(app.state, "ipo_docs_http", None) is None:
        app.state.ipo_docs_http = remote.client()
    return app.state.ipo_docs_http


def _fail(status: int, code: str, detail: str, retry: Optional[int] = None) -> JSONResponse:
    return JSONResponse({"status": code, "detail": detail}, status_code=status, headers={**NO_STORE, **({"Retry-After": str(retry)} if retry else {})})


class Passing(StreamingResponse):
    """A PDF on its way through. Whatever happens, a reader who leaves included, the source's connection is closed and the place at the gate given back."""

    def __init__(self, content: Any, close: Callable[[], Awaitable[None]], **kw: Any):
        super().__init__(content, media_type="application/pdf", **kw)
        self._close = close

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            with anyio.CancelScope(shield=True):
                await self._close()


async def _again(pool: Any, doc_id: int, why: str) -> None:
    """A reader could not open it: the next run of the job checks it again."""
    try:
        async with pool.acquire() as conn:
            await conn.execute("UPDATE ipo_docs SET next_check = now(), reason = $2 WHERE id = $1 AND status = 'ok' AND (next_check > now() OR reason IS NULL)", doc_id, why[:200])
    except Exception:
        log.warning("ipo document %s could not be marked for a check", doc_id)


@router.get("/{doc_id}/file")
async def file(request: Request, doc_id: int = Path(..., ge=1, le=1_000_000_000)) -> Response:
    """Public. The PDF behind a document's number, passed on as it arrives. 206 for one part when the source sends parts, 200 for the whole file.
    How often one address may ask is the site's own limit, in a count of its own (api.RateLimitMiddleware)."""
    st = request.app.state
    async with st.store.pool.acquire() as conn:
        d = await conn.fetchrow("""SELECT d.id, d.source_url, d.bytes, d.ranges, g.detail #>> '{company,website}' AS site FROM ipo_docs d
            JOIN ipo_gmp g ON g.ig_id = d.ipo_id WHERE d.id = $1 AND d.status = 'ok'""", doc_id)
    if not d or not d["source_url"]:
        return _fail(404, "not_found", "FinLit holds no readable document with that number.")
    want = request.headers.get("range")
    m = _ONE_RANGE.match(want.strip()) if want and d["ranges"] else None       # several ranges at once, or a source without parts: the whole file
    if m and (d["bytes"] and int(m.group(1)) >= d["bytes"] or m.group(2) and int(m.group(2)) < int(m.group(1))):
        return Response(status_code=416, headers={**NO_STORE, "Content-Range": f"bytes */{d['bytes'] or '*'}"})
    try:
        await asyncio.wait_for(_gate.acquire(), WAIT_S)
    except asyncio.TimeoutError:
        return _fail(503, "busy", "Many documents are being opened just now. Please try again in a moment.", 5)
    opened = remote.ask(_http(request.app), d["source_url"], d["site"], m.group(0) if m else None)
    entered = False
    try:
        r = await opened.__aenter__()
        entered = True
        size = remote.total(r)
        if size is not None and size > remote.MAX_BYTES:
            raise remote.NotThere("the file is too large")
        body = r.aiter_raw(65536)
        first = await anext(body, b"")
        if (not m or m.group(1) == "0") and b"%PDF-" not in first[:1024] or "html" in r.headers.get("content-type", ""):
            raise remote.NotThere("the source no longer sends a PDF")
    except BaseException as e:
        if entered:
            await opened.__aexit__(None, None, None)
        _gate.release()
        if isinstance(e, remote.Refused):
            code, why = "refused", str(e)
        elif isinstance(e, remote.NotThere):
            code, why = "not_pdf", str(e)
        elif isinstance(e, Exception):
            code, why = "no_answer", str(e) or type(e).__name__
        else:
            raise
        await _again(st.store.pool, doc_id, why)
        return _fail(502, code, "This document could not be opened here right now.")

    async def through():
        sent = len(first)
        if first:
            yield first
        async for chunk in body:
            sent += len(chunk)
            if sent > remote.MAX_BYTES:
                break
            yield chunk

    async def close() -> None:
        try:
            await opened.__aexit__(None, None, None)
        finally:
            _gate.release()

    headers = {"Cache-Control": "no-store, no-transform", "Content-Encoding": "identity", "X-Robots-Tag": "noindex", "Content-Disposition": "inline",
               "X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'none'; sandbox"}
    for k in ("content-range", "content-length"):
        if r.headers.get(k):
            headers[k.title()] = r.headers[k]
    if d["ranges"]:
        headers["Accept-Ranges"] = "bytes"
    return Passing(through(), close, status_code=206 if r.status_code == 206 else 200, headers=headers)
