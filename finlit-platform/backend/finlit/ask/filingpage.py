"""One page of a kept filing, opened from a figure of a FinLit AI answer (task #840, docs/finlit-ai/PLAN.md D7: "every figure opens the filing page
with the line highlighted").

    GET /api/filings/{id}/{page}  ->  {symbol, document, title, filed, page, pages, text, source}

`id` is the filing's short id (ask/figcheck.filing_id: the first 16 hex of its link's md5, indexed by migration 315), `page` counts from 1. The
text is the page as FinLit read it from the exchange's file (document_pages), the same text the answer's figure was found in; `source` is the
exchange's own file, opened at that page. Filings are public documents, so the answer is the same for every visitor (kept an hour)."""

from __future__ import annotations

import re

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

router = APIRouter()
_ID = re.compile(r"^[0-9a-f]{16}$")
NO_STORE = {"Cache-Control": "no-store"}


@router.get("/api/filings/{fid}/{page}")
async def filing_page(request: Request, fid: str, page: int):
    if not _ID.match(fid or "") or page < 1 or page > 2000:
        return JSONResponse({"status": "invalid"}, status_code=400, headers=NO_STORE)
    async with request.app.state.store.pool.acquire() as conn:
        r = await conn.fetchrow("SELECT link, symbol, kind, title, filed, jsonb_array_length(pages) AS n, pages -> ($2 - 1) AS text FROM document_pages "
                                "WHERE left(md5(link), 16) = $1 LIMIT 1", fid, page)
    if r is None:
        return JSONResponse({"status": "not_found", "detail": "FinLit no longer keeps this filing (filings are kept for about 8 quarters)."},
                            status_code=404, headers=NO_STORE)
    text = r["text"]
    if isinstance(text, str) and text.startswith('"'):
        import json
        text = json.loads(text)
    if text is None:
        return JSONResponse({"status": "no_page", "detail": f"This filing has {r['n']} pages.", "pages": r["n"]}, status_code=404, headers=NO_STORE)
    link = r["link"]
    return JSONResponse({"symbol": r["symbol"], "document": r["kind"], "title": r["title"], "filed": r["filed"].isoformat() if r["filed"] else None,
                         "page": page, "pages": r["n"], "text": text, "source": f"{link}#page={page}" if link.lower().startswith("https://") else None},
                        headers={"Cache-Control": "public, max-age=3600"})
