"""Task #807 (FinLit AI plan A4, "one document per listed company"): every listed company with data gets its own document, built every night by
code from FinLit's public data, with no outside model (the owner's zero budget, docs/finlit-ai/NO-API.md).

Each document is the D5 company report (finlit/research.py: overview, quarterly and yearly results, the industry measures read from filings with
their page, the checked articles of the newest filings, FinLit's strengths and watch-outs), read **as a visitor** through the site's own routes
in this process, so it is the same for everyone and may be shared and cached; every line passes the advice check and every figure is traced to
what was read (B4), an untraced line left out. It holds exactly what the site's own routes give a visitor (a figure a plan keeps to its members
is not in it).

  job company-docs   (light, the quiet hours; resumable): the companies never built first, then the oldest, within --max-minutes
  GET /api/company-docs/{symbol}   the document (public, cached an hour)
  GET /api/company-docs            how many companies have one, and when the newest was built

Stored in company_docs (migration 271), one row per company, replaced by each rebuild.
"""
from __future__ import annotations

import json
import logging
import resource
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

log = logging.getLogger("finlit.company_docs")
JOB = "company-docs"
STALE_HOURS = 20                 # a document older than this is due again
router = APIRouter(prefix="/api/company-docs", tags=["learn"])
PUBLIC = {"Cache-Control": "public, max-age=3600"}


async def due(pool: Any, limit: int) -> List[str]:
    """The companies to build now: those with a company page (a built snapshot), never built first (the largest by market cap first, a
    code made only of digits last, so the companies members open most are covered in the first runs), then the oldest past STALE_HOURS."""
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT c.symbol FROM (SELECT DISTINCT symbol FROM snapshots) c LEFT JOIN company_docs d ON d.symbol = c.symbol "
            "LEFT JOIN (SELECT symbol, max(market_cap) AS mc FROM scores GROUP BY symbol) s ON s.symbol = c.symbol "
            "WHERE d.symbol IS NULL OR d.built_at < now() - make_interval(hours => $2) "
            "ORDER BY d.built_at NULLS FIRST, s.mc DESC NULLS LAST, (c.symbol ~ '^[0-9]+$'), c.symbol LIMIT $1", limit, STALE_HOURS)
    return [r["symbol"] for r in rows]


async def has_work(store: Any) -> bool:
    return bool(await due(store.pool, 1))


def private_visitor_app(settings: Any, store: Any) -> Any:
    """The site's own app in this process (never reachable from outside), with no sign-in: its reads are a visitor's."""
    from . import dataplatform
    from .api import create_app
    from .auth.mailer import ConsoleMailer
    from .security import RateLimiter
    app = create_app(settings, store=store)
    app.state.store, app.state.settings = store, settings
    app.state.limiter = RateLimiter(store.redis)
    app.state.mailer = ConsoleMailer(store.pool)
    dataplatform.set_pool(store.pool)
    return app


async def build_one(gw: Any, pool: Any, symbol: str) -> Optional[Dict[str, Any]]:
    """One company's document, or None when FinLit has no company page for it (nothing is kept then)."""
    from .research import ResearchIn, build
    rep = await build(gw, pool, ResearchIn(kind="company", symbols=[symbol]))
    if any(m.startswith(f"{symbol}: the company page") for m in rep.get("missing") or []):
        return None
    rep["title"] = rep["title"].replace(": research report", "")
    return rep


async def save(pool: Any, symbol: str, rep: Dict[str, Any]) -> None:
    a = rep.get("audit") or {}
    async with pool.acquire() as conn:
        await conn.execute("INSERT INTO company_docs (symbol, title, doc, figures, traced, built_at) VALUES ($1, $2, $3::jsonb, $4, $5, now()) "
                           "ON CONFLICT (symbol) DO UPDATE SET title = EXCLUDED.title, doc = EXCLUDED.doc, figures = EXCLUDED.figures, "
                           "traced = EXCLUDED.traced, built_at = now()", symbol, rep["title"], json.dumps(rep, default=str),
                           int(a.get("figures") or 0), int(a.get("found") or 0))


async def run(settings: Any, store: Any, max_minutes: float = 25.0, limit: int = 400, host: str = "localhost") -> Dict[str, Any]:
    """One run: up to `limit` companies, within `max_minutes`. Resumable: the next run continues with the oldest."""
    from .mcp.gateway import Gateway
    started = time.monotonic()
    deadline = started + max_minutes * 60
    todo = await due(store.pool, limit)
    app = private_visitor_app(settings, store)
    gw = Gateway(app, host, "company-docs")
    built = skipped = failed = 0
    figures = traced = 0
    try:
        for i, sym in enumerate(todo):
            if time.monotonic() > deadline:
                break
            try:
                rep = await build_one(gw, store.pool, sym)
            except Exception:
                log.warning("%s: %s failed", JOB, sym, exc_info=True)
                failed += 1
                continue
            if rep is None:
                skipped += 1
                continue
            await save(store.pool, sym, rep)
            built += 1
            figures += int(rep["audit"].get("figures") or 0)
            traced += int(rep["audit"].get("found") or 0)
            if (i + 1) % 50 == 0:
                print(f"{JOB}: {i + 1} of {len(todo)} read, {built} built", flush=True)
    finally:
        await gw.aclose()
    left = len(await due(store.pool, 100_000))
    return {"status": "ok" if not failed else "partial", "built": built, "skipped": skipped, "failed": failed, "left": left,
            "figures": figures, "traced": traced, "seconds": round(time.monotonic() - started, 1),
            "peakMb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 1)}


@router.get("")
async def coverage(request: Request) -> JSONResponse:
    async with request.app.state.store.pool.acquire() as conn:
        r = await conn.fetchrow("SELECT count(*) AS n, max(built_at) AS newest, sum(figures) AS figures, sum(traced) AS traced FROM company_docs")
    return JSONResponse({"companies": int(r["n"] or 0), "newest": r["newest"].isoformat() if r["newest"] else None,
                         "figures": int(r["figures"] or 0), "traced": int(r["traced"] or 0)}, headers=PUBLIC)


@router.get("/{symbol}")
async def one(request: Request, symbol: str) -> JSONResponse:
    sym = symbol.strip().upper()[:20]
    async with request.app.state.store.pool.acquire() as conn:
        r = await conn.fetchrow("SELECT symbol, title, doc, built_at FROM company_docs WHERE symbol = $1", sym)
    if not r:
        return JSONResponse({"status": "not_found", "detail": f"FinLit has no document for {sym} yet; it is built nightly for every listed company with data."},
                            status_code=404, headers={"Cache-Control": "public, max-age=300"})
    doc = r["doc"] if isinstance(r["doc"], dict) else json.loads(r["doc"])
    return JSONResponse({"symbol": r["symbol"], "title": r["title"], "builtAt": r["built_at"].isoformat(), "text": doc.get("text"),
                         "audit": doc.get("audit"), "sources": doc.get("sources"), "missing": doc.get("missing"), "disclaimer": doc.get("disclaimer"),
                         "builtWith": doc.get("builtWith")}, headers=PUBLIC)
