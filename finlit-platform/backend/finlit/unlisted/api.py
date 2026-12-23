"""Public routes for the unlisted companies (FinLit AI plan A12b part 4, task #806). The same answer for every visitor and plan (no member data, no
plan-dependent part), so they are marked public and may be cached by Cloudflare.

    GET /api/unlisted/search?q=<name>     up to 10 unlisted companies whose name or alias matches (FinLit AI, the Learn search)
    GET /api/unlisted/company/<key>       one company: what it is, its ownership, its industry document, and its current reported figures, each
                                          with its period, unit, source, link, page and the exact words it was read from
    GET /api/unlisted/industry/<doc_id>   the unlisted companies of a sub-industry or industry document with their figures, and the industry's
                                          official totals (what the deep report fact builder reads)
    GET /api/unlisted/coverage            counts: companies, figures, documents, each source family's state and freshness (A8, the scorecard)

Every answer says what an unlisted company is not given: it has no share price, so FinLit shows no market value, P/E, P/B or return for it.
Describes the figures each source reported; never advice.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from . import store as S

router = APIRouter(prefix="/api/unlisted", tags=["unlisted"])
HEADERS = {"Cache-Control": "public, max-age=600"}
NOTE = ("An unlisted company: its shares do not trade on an exchange, so it has no share price, and FinLit shows no market value, P/E, P/B or "
        "return for it. Each figure is what the named source reported for the period shown; none is estimated. Information only, not investment "
        "advice.")
LIMIT = 10


def ownership_words(kinds: List[str]) -> str:
    return ", ".join(S.OWNERSHIP_WORDS.get(k, k) for k in kinds)


async def find(conn, q: str, limit: int = LIMIT) -> List[Dict[str, Any]]:
    """Unlisted companies (never one listed now) whose name or an alias matches `q`: the whole name first, then a name starting with it, then a
    word of the name starting with it, then an alias; at least 2 characters."""
    q = " ".join((q or "").split())[:80]
    if len(q) < 2 or await conn.fetchval("SELECT to_regclass('unlisted_company') IS NULL"):
        return []
    rows = await conn.fetch(
        "SELECT key, name, industry, basic_industry, doc_id, ownership, parent, what, aliases, cin FROM unlisted_company WHERE status = 'unlisted' AND "
        "(name ILIKE $1 OR name ILIKE $2 OR EXISTS (SELECT 1 FROM unnest(aliases) a WHERE a ILIKE $1 OR a ILIKE $2)) "
        "ORDER BY (lower(name) = lower($3)) DESC, (name ILIKE $1) DESC, (EXISTS (SELECT 1 FROM unnest(aliases) a WHERE lower(a) = lower($3))) DESC, "
        "name LIMIT $4", q.replace("%", "") + "%", "% " + q.replace("%", "") + "%", q, limit)
    return [{"key": r["key"], "name": r["name"], "industry": r["industry"], "subIndustry": r["basic_industry"], "docId": r["doc_id"],
             "ownership": list(r["ownership"]), "ownershipWords": ownership_words(list(r["ownership"])), "parent": r["parent"], "what": r["what"],
             "aliases": list(r["aliases"]), "cin": r["cin"], "listed": False} for r in rows]


async def company(conn, key: str) -> Dict[str, Any]:
    r = await conn.fetchrow("SELECT * FROM unlisted_company WHERE key = $1", key)
    if r is None:
        return {}
    figs = await conn.fetch("SELECT DISTINCT ON (measure, source_kind) * FROM unlisted_figure WHERE company = $1 AND superseded_at IS NULL "
                            "ORDER BY measure, source_kind, period_end DESC", key)
    out = {"key": r["key"], "name": r["name"], "cin": r["cin"], "industry": r["industry"], "subIndustry": r["basic_industry"], "docId": r["doc_id"],
           "industryDocId": S.industry_doc(r["doc_id"]), "ownership": list(r["ownership"]), "ownershipWords": ownership_words(list(r["ownership"])),
           "parent": r["parent"], "what": r["what"], "aliases": list(r["aliases"]), "status": r["status"], "listedSymbol": r["listed_symbol"],
           "basis": r["basis"], "figures": [S.figure_json(f) for f in sorted(figs, key=lambda f: (f["source_kind"], f["measure"]))]}
    if r["status"] == "listed":
        out["note"] = f"Listed now ({r['listed_symbol']}): its figures are on its company page, from its own filings."
    return out


def _json(body: Any) -> JSONResponse:
    return JSONResponse({**body, "note": body.get("note") or NOTE} if isinstance(body, dict) else body, headers=HEADERS)


@router.get("/search")
async def search(request: Request, q: str = ""):
    async with request.app.state.store.pool.acquire() as conn:
        return _json({"q": q[:80], "companies": await find(conn, q)})


@router.get("/company/{key}")
async def get_company(request: Request, key: str):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,80}", key or ""):
        raise HTTPException(404, "No such unlisted company")
    async with request.app.state.store.pool.acquire() as conn:
        if await conn.fetchval("SELECT to_regclass('unlisted_company') IS NULL"):
            raise HTTPException(404, "No such unlisted company")
        out = await company(conn, key)
    if not out:
        raise HTTPException(404, "No such unlisted company")
    return _json(out)


@router.get("/industry/{doc_id}")
async def get_industry(request: Request, doc_id: str):
    if not re.fullmatch(r"A-[BI]-[a-z0-9-]+(--[a-z0-9-]+){1,2}", doc_id or ""):
        raise HTTPException(404, "No such industry document")
    pool = request.app.state.store.pool
    return _json({"docId": doc_id, "companies": await S.figures_for_doc(pool, doc_id), "totals": await S.totals_for_doc(pool, doc_id)})


@router.get("/coverage")
async def get_coverage(request: Request):
    return _json(await S.coverage(request.app.state.store.pool))
