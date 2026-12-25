"""Task #826 (A9): official alternate data, served from alt_point and alt_source.

    GET /api/alt-data                      every series: its latest month, month-on-month and year-on-year change, the last 13 months; and each
                                           family's state (ok, refused with the reason, ...)
    GET /api/alt-data/series/{key}         one series, up to 60 months, each with its official link and date
    GET /api/alt-data/industry/{doc_id}    the series that describe one Learn document (vehicles for autos, mutual fund flows for asset managers,
                                           UPI for payments and banks, CEA's power figures for the power sector, industry and sub-industries and
                                           the Utilities macro sector), or an economy document (task #842: B11, B19, B21, B25, B01); since
                                           task #893 also "makers": the listed makers' units and shares
                                           from FADA's maker-wise tables that describe the document
    GET /api/alt-data/company/{symbol}     task #893: one listed maker's series from FADA's maker-wise tables (retail units and market share by
                                           vehicle class, each with its month, link and date; a figure FADA does not give is marked "not given")

Public: official figures, the same for every visitor (Cache-Control public). Describes what was published; never advises.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Path, Query, Request
from fastapi.responses import JSONResponse

from . import store
from .series import BY_KEY, for_company, for_doc

router = APIRouter()
HEADERS = {"Cache-Control": "public, max-age=600"}
NOTE = ("Official monthly figures, each from its publisher's own release with its link and date: GST collections (the GST Network), "
        "vehicle registrations (FADA's retail data, compiled from VAHAN, with the listed makers' retail shares as FADA prints them), mutual fund flows (AMFI), power generation, installed capacity and peak "
        "demand (the Central Electricity Authority). Each release is checked by its own sums "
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
async def industry(request: Request, doc_id: str = Path(..., pattern=r"^(A-[IBSM]-[a-z0-9\-]{3,160}|B\d{2})$")) -> JSONResponse:
    """Public. The series that describe one Learn industry, sub-industry, sector or macro sector, or an economy document (task #842: B11 GST
    collections, B19 auto sales, B21 digital payments, B25 fund flows, B01 the hub); an empty list when none does. `families` holds each
    listed series' source and its state (UPI: refused, with the reason)."""
    async with request.app.state.store.pool.acquire() as conn:
        series = await store.for_industry(conn, doc_id) if for_doc(doc_id) else []
        makers = await store.for_industry_makers(conn, doc_id) if for_doc(doc_id, makers=True) else []
        fams = {s["family"] for s in series}
        families = {k: v for k, v in (await store.families(conn)).items() if k in fams} if fams else {}
    return JSONResponse({"docId": doc_id, "series": series, "makers": makers, "families": families, "note": NOTE}, headers=HEADERS)


@router.get("/api/alt-data/company/{symbol}")
async def company(request: Request, symbol: str = Path(..., pattern=r"^[A-Za-z0-9&\-_]{1,20}$"), months: int = Query(24, ge=1, le=60)) -> JSONResponse:
    """Public. Task #893: one listed maker's retail units and market share by vehicle class, from FADA's maker-wise tables (an empty list, with
    the reason, for a symbol FADA's tables do not name in FinLit's reviewed table)."""
    sym = symbol.upper()
    if not for_company(sym):
        return JSONResponse({"symbol": sym, "series": [], "why": "FADA's maker-wise tables do not name this company in FinLit's reviewed table "
                             "(finlit/altdata/makers.py)", "note": NOTE}, headers=HEADERS)
    async with request.app.state.store.pool.acquire() as conn:
        body = {"symbol": sym, "series": await store.for_company_view(conn, sym, months), "family": (await store.families(conn))["vehicles"],
                "note": NOTE}
    return JSONResponse(body, headers=HEADERS)
