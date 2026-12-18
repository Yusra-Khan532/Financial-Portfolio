"""Task #826 (A9): official alternate data, served from alt_point and alt_source.

    GET /api/alt-data                      every series: its latest month, month-on-month and year-on-year change, the last 13 months; and each
                                           family's state (ok, refused with the reason, ...)
    GET /api/alt-data/series/{key}         one series, up to 60 months, each with its official link and date
    GET /api/alt-data/industry/{doc_id}    the series that describe one Learn document: an industry (vehicles for autos, mutual fund flows for asset
                                           managers, UPI for payments and banks) or an economy document (task #842: B11, B19, B21, B25, B01)

Public: official figures, the same for every visitor (Cache-Control public). Describes what was published; never advises.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Path, Query, Request
from fastapi.responses import JSONResponse

from . import store
from .series import BY_KEY, for_doc

router = APIRouter()
HEADERS = {"Cache-Control": "public, max-age=600"}
NOTE = ("Official monthly figures, each from its publisher's own release with its link and date: GST collections (the GST Network), "
        "vehicle registrations (FADA's retail data, compiled from VAHAN), mutual fund flows (AMFI). Each release is checked by its own sums "
        "before it is kept. They describe the economy; they are not a recommendation. Information only, not investment advice.")


@router.get("/api/alt-data")
async def everything(request: Request) -> JSONResponse:
    """Public. Every series with its latest month and changes, and each family's state."""
    async with request.app.state.store.pool.acquire() as conn:
        body = {"series": await store.view(conn, store.all_keys(), 13), "families": await store.families(conn), "note": NOTE}
    return JSONResponse(body, headers=HEADERS)


@router.get("/api/alt-data/series/{key}")
async def one(request: Request, key: str = Path(..., pattern=r"^[a-z0-9_]{2,40}$"), months: int = Query(24, ge=1, le=60)) -> JSONResponse:
    """Public. One series' months, newest first."""
    if key not in BY_KEY:
        raise HTTPException(404, "no such series")
    async with request.app.state.store.pool.acquire() as conn:
        body = {"series": (await store.view(conn, [key], months))[0], "family": (await store.families(conn))[BY_KEY[key].family], "note": NOTE}
    return JSONResponse(body, headers=HEADERS)


@router.get("/api/alt-data/industry/{doc_id}")
async def industry(request: Request, doc_id: str = Path(..., pattern=r"^(A-[IB]-[a-z0-9\-]{3,160}|B\d{2})$")) -> JSONResponse:
    """Public. The series that describe one Learn document: an industry or sub-industry, or an economy document (B11 GST collections, B19 auto
    sales, B21 digital payments, B25 fund flows, B01 the hub); an empty list when none does."""
    async with request.app.state.store.pool.acquire() as conn:
        series = await store.for_industry(conn, doc_id) if for_doc(doc_id) else []
        fams = {s["family"] for s in series}
        families = {k: v for k, v in (await store.families(conn)).items() if k in fams} if fams else {}
    return JSONResponse({"docId": doc_id, "series": series, "families": families, "note": NOTE}, headers=HEADERS)
