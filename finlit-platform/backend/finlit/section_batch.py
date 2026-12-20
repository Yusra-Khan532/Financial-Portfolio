"""Several stored report sections of one company in one call (S6, workspace task #666).

    GET /api/batch/stocks/{symbol}/sections?names=financials,ownership,events[&statement=standalone]

The company page asked for six report sections one by one as soon as its summary arrived (financials, ownership, events, ratios, segments, peers),
among the 71 requests of its first view (/stocks/TCS, 18 Dec 2026); Google's renderer failed 17 side calls on that page the same day. The page
(frontend/src/lib/api.ts batchedSection) now asks for the sections it needs at the same moment in one call per group:

  * every part is answered exactly as its own address would answer it, by the same code (api.py serve_hit through app.state.section_if_stored):
    the same body, the plan's trimming, peers' scores, the retired-score removal;
  * a section that is not stored yet is not looked for here at all: its part says "missing" and the page asks its own address, which keeps the
    report-building path (queueing, the per-visitor caps, 202 and Retry-After) exactly as it was;
  * the answer may be kept and shared (public, as each public section) only when every part may; a part that follows the plan makes the whole
    answer private (as that part's own answer is), with Vary: Cookie. The page groups the sections so the public ones stay public;
  * its validator (ETag) is made from the parts' own validators, so an unchanged set answers 304.

Nothing is stored or changed by this call."""
from __future__ import annotations

import hashlib
import re
import time
from typing import List

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse, Response

from .background import etag_matches

router = APIRouter()

# The sections a company page asks for together (frontend/src/lib/api.ts BATCHED_SECTIONS); the stored report's own sections only.
BATCHABLE = ("events", "financials", "ownership", "peers", "ratios", "segments")
SYMBOL = re.compile(r"^[A-Z0-9&_.\-]{1,24}$")
CACHE_PUBLIC = "public, max-age=60, stale-while-revalidate=600"   # api.py CACHE_STOCK: what each public section answers with
CACHE_PRIVATE = "private, no-cache"                                # api.py CACHE_PRIVATE


def wanted(names: str) -> List[str]:
    """The asked sections, each once, in a fixed order (the same set is the same answer); empty when any name is not batchable."""
    got = sorted({n.strip() for n in names.split(",") if n.strip()})
    return got if got and all(n in BATCHABLE for n in got) else []


@router.get("/api/batch/stocks/{symbol}/sections")
async def sections(request: Request, symbol: str, names: str = Query(..., max_length=200), statement: str = Query("consolidated")):
    started = time.perf_counter()
    symbol = symbol.strip().upper()
    if not SYMBOL.match(symbol):
        return JSONResponse({"status": "invalid_symbol"}, status_code=400, headers={"Cache-Control": "no-store"})
    if statement not in ("consolidated", "standalone"):
        return JSONResponse({"status": "invalid_statement"}, status_code=400, headers={"Cache-Control": "no-store"})
    picked = wanted(names)
    if not picked:
        return JSONResponse({"status": "unknown_section", "sections": list(BATCHABLE)}, status_code=404, headers={"Cache-Control": "no-store"})
    one = request.app.state.section_if_stored
    # each part as its own address answers it; the batch's If-None-Match is the batch's, so the parts never see it (a part would answer 304)
    plain = Request({**request.scope, "headers": [(k, v) for k, v in request.scope["headers"] if k.lower() != b"if-none-match"]}, request.receive)
    chunks, tags, private, vary_cookie = [], [], False, False
    for name in picked:   # one after another: the same reads the separate calls made, never more at once on a small server
        part = await one(plain, symbol, statement, name)
        if part is None:
            chunks.append(b'"%s":{"status":"missing"}' % name.encode())
            tags.append(f"{name}:missing")
            continue
        body = bytes(part.body) if part.status_code == 200 else b"null"
        chunks.append(b'"%s":{"status":%d,"body":%s}' % (name.encode(), part.status_code, body))
        tags.append(f"{name}:{part.status_code}:{part.headers.get('etag', '')}:{len(body)}")
        private = private or not (part.headers.get("cache-control") or "").startswith("public")
        vary_cookie = vary_cookie or "cookie" in (part.headers.get("vary") or "").lower()
    etag = '"' + hashlib.sha1(f"{symbol}|{statement}|{'|'.join(tags)}".encode()).hexdigest()[:20] + '"'  # nosec B324 - cache validator, not security
    headers = {"ETag": etag, "Cache-Control": CACHE_PRIVATE if private else CACHE_PUBLIC, "Server-Timing": f"app;dur={(time.perf_counter() - started) * 1000:.2f}"}
    if vary_cookie:
        headers["Vary"] = "Cookie"
    if etag_matches(request.headers.get("if-none-match"), etag):
        return Response(status_code=304, headers=headers)
    return Response(content=b'{"sections":{' + b",".join(chunks) + b"}}", media_type="application/json", headers=headers)
