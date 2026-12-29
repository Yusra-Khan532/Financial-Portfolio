"""Task #884: official trade-policy notices, served from trade_notice and trade_source.

    GET /api/trade-policy                      the notices, newest first (filters: family, industry = a Learn doc id, since = yyyy-mm-dd; limit),
                                               each with its number, date of issue, title as published and official link; each family's state;
                                               `refused`: the families that could not be read and why
    GET /api/trade-policy/industry/{doc_id}    the notices whose title names an HS chapter that maps to one Learn industry (an industry also
                                               takes its sub-industries' notices)

Public: official notices, the same for every visitor (Cache-Control public). Describes what was notified and when; never advises.
"""

from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Path, Query, Request
from fastapi.responses import JSONResponse

from . import store
from .families import FAMILIES

router = APIRouter()
HEADERS = {"Cache-Control": "public, max-age=600"}
NOTE = ("Official trade-policy notices as published by the Directorate General of Foreign Trade (notifications, public notices, trade notices), "
        "each with its number, date of issue, title and the link to the official document. The HS chapters and industries are those the title "
        "itself names; a chapter FinLit cannot map with certainty is left unmapped. They describe what was notified and when; they are not a "
        "recommendation. Information only, not investment advice.")
DOC = r"^A-[IB]-[a-z0-9\-]{3,160}$"
FAMILY = "^(" + "|".join(FAMILIES) + ")$"


async def _body(request: Request, family: Optional[str], doc_id: Optional[str], since: Optional[date], limit: int) -> dict:
    async with request.app.state.store.pool.acquire() as conn:
        items, total = await store.notices(conn, family, doc_id, since, limit)
        fams = await store.families(conn)
    return {"items": items, "total": total, "families": fams, "refused": store.refused(fams), "notReadYet": store.not_read(), "note": NOTE}


@router.get("/api/trade-policy")
async def everything(request: Request, family: Optional[str] = Query(None, pattern=FAMILY), industry: Optional[str] = Query(None, pattern=DOC),
                     since: Optional[date] = Query(None), limit: int = Query(50, ge=1, le=200)) -> JSONResponse:
    """Public. The notices newest first, each family's state and the refused families."""
    body = await _body(request, family, industry, since, limit)
    return JSONResponse({"filters": {"family": family, "industry": industry, "since": since.isoformat() if since else None}, **body}, headers=HEADERS)


@router.get("/api/trade-policy/industry/{doc_id}")
async def industry(request: Request, doc_id: str = Path(..., pattern=DOC), since: Optional[date] = Query(None),
                   limit: int = Query(50, ge=1, le=200)) -> JSONResponse:
    """Public. The notices that name one Learn industry's goods (an empty list when none does)."""
    body = await _body(request, None, doc_id, since, limit)
    return JSONResponse({"docId": doc_id, **body}, headers=HEADERS)
