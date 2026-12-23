"""Why companies are not built (22 Dec 2026, for #899, the coordinator: 896 of the top 2,500 had no stored report and only the server could say why).

GET /api/jobs/ingest, public and read-only like /api/jobs/status: counts and company symbols only, never a member's data.
  * failures7d: the nightly loader's failed and refused runs of the last 7 days, counted by reason (a scrubbed reason: jobs.causes.public_reason);
  * neverBuilt: the companies of the loader's top set (INGEST_LIMIT, else NEVER_BUILT_TOP) with no stored report (no summary or no financials
    section), most important first, each with its last run's status, reason and time, and its runs in the last 7 days;
  * unbuiltToKeep: how many companies up to prune's kept rank (worker.prune_keep, 2,500) have no stored report, inside and outside the top set;
  * lendersPending and financialsMissing: the store's own counts that ingest-all logs before and after each run."""
from __future__ import annotations

import asyncio
import json
import os
import re
import time
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Request
from fastapi.responses import Response

from .auth.routes import NO_STORE
from .jobs.causes import public_reason

router = APIRouter(prefix="/api")

DAYS = 7
NEVER_BUILT_TOP = 500          # the loader's top set when INGEST_LIMIT is unset (the server's value on 22 Dec 2026)
NEVER_BUILT_SHOWN = 100        # symbols listed at most (the count is always whole)
TOP_REASONS = 20
RUN_ROWS_MAX = 50000           # failed and refused runs read at most (newest first)
TIMEOUT_S = 20.0
CACHE_S = 120.0                # the public route answers from one read per statement at most every two minutes (it walks up to 2,500 companies)
_cache: Dict[str, tuple] = {}
# a check's key carries its period at the end (dividend_return_FY24, quarter_sum_Mar 2026): the reason counts the check, not each period
PERIOD_TAIL = re.compile(r"_(FY\d{2,4}|[A-Z][a-z]{2} \d{4}|\d{4}(-\d{2})?(-\d{2})?)$")


def reason_of(status: str, errors: Any) -> str:
    """One run's reason in plain words, fit for the public status. Pure: tested."""
    if isinstance(errors, str):
        try:
            errors = json.loads(errors)
        except ValueError:
            errors = {"error": errors}
    errors = errors if isinstance(errors, dict) else {}
    if status == "rejected":
        keys = sorted({PERIOD_TAIL.sub("", str(i.get("key"))) for i in errors.get("quality") or [] if isinstance(i, dict) and i.get("key")})
        return "refused by the accuracy checks: " + ", ".join(keys[:3]) + (f" and {len(keys) - 3} more" if len(keys) > 3 else "") if keys \
            else "refused by the accuracy checks"
    if status == "failed":
        text = public_reason(errors.get("error"), 120)
        return f"failed: {text}" if text else "failed: no reason recorded"
    return status


def _limits() -> tuple:
    from .worker import prune_keep
    try:
        top = int(os.getenv("INGEST_LIMIT") or 0) or NEVER_BUILT_TOP
    except ValueError:
        top = NEVER_BUILT_TOP
    return top, prune_keep(os.environ)


async def report(store, statement: str = "consolidated", top: Optional[int] = None, keep: Optional[int] = None) -> Dict[str, Any]:
    """The counts and lists above. `top` and `keep` default to the server's own settings."""
    t, k = _limits()
    top, keep = top or t, keep or k
    async with store.pool.acquire() as conn:
        runs = await conn.fetch("SELECT status, errors FROM ingest_runs WHERE statement = $1 AND status IN ('failed', 'rejected') "
                                "AND started_at > now() - make_interval(days => $2) ORDER BY id DESC LIMIT $3", statement, DAYS, RUN_ROWS_MAX)
        unbuilt = await conn.fetch(
            f"WITH ranked AS ({store.RANKED}) "  # nosec B608 - fixed SQL (code constants only)
            "SELECT r.symbol, r.rn, la.status, la.errors, la.started_at, coalesce(n.runs, 0) AS runs FROM ranked r "
            "LEFT JOIN LATERAL (SELECT status, errors, started_at FROM ingest_runs x WHERE x.symbol = r.symbol AND x.statement = $1 "
            "ORDER BY x.started_at DESC LIMIT 1) la ON true "
            "LEFT JOIN LATERAL (SELECT count(*) AS runs FROM ingest_runs y WHERE y.symbol = r.symbol AND y.statement = $1 "
            "AND y.started_at > now() - make_interval(days => $3)) n ON true "
            "WHERE r.rn <= $2 AND (NOT EXISTS (SELECT 1 FROM snapshots s WHERE s.symbol = r.symbol AND s.statement = $1 AND s.section = 'summary') "
            "OR NOT EXISTS (SELECT 1 FROM snapshots f WHERE f.symbol = r.symbol AND f.statement = $1 AND f.section = 'financials')) ORDER BY r.rn",
            statement, keep, DAYS)
    by = Counter(reason_of(r["status"], r["errors"]) for r in runs)
    in_top = [r for r in unbuilt if r["rn"] <= top]
    never: List[Dict[str, Any]] = [{"symbol": r["symbol"], "rank": int(r["rn"]), "lastStatus": r["status"],
                                    "lastReason": reason_of(r["status"], r["errors"]) if r["status"] else "never attempted",
                                    "lastAt": r["started_at"].isoformat(timespec="seconds") if r["started_at"] else None, "runs7d": int(r["runs"])}
                                   for r in in_top[:NEVER_BUILT_SHOWN]]
    return {"statement": statement, "days": DAYS, "topSet": top, "keepRank": keep,
            "failures7d": {"runs": len(runs), "byReason": [{"reason": k_, "runs": n} for k_, n in by.most_common(TOP_REASONS)],
                           "capped": len(runs) >= RUN_ROWS_MAX},
            "neverBuilt": {"count": len(in_top), "neverAttempted": sum(1 for r in in_top if not r["status"]), "shown": never},
            "unbuiltToKeep": {"count": len(unbuilt), "insideTopSet": len(in_top), "outsideTopSet": len(unbuilt) - len(in_top),
                              "outsideNeverAttempted": sum(1 for r in unbuilt if r["rn"] > top and not r["status"])},
            "lendersPending": await store.lender_rebuilds_pending(statement, top),
            "financialsMissing": await store.financials_missing(statement, top)}


@router.get("/jobs/ingest")
async def public_ingest(request: Request, statement: str = "consolidated"):
    """Counts and company symbols only (like /api/jobs/status): why the companies of the loader's set are not built."""
    if statement not in ("consolidated", "standalone"):
        return Response(content=json.dumps({"status": "invalid_statement"}), status_code=400, media_type="application/json", headers=NO_STORE)
    hit = _cache.get(statement)
    if hit and time.monotonic() - hit[0] < CACHE_S:
        body = hit[1]
    else:
        try:
            body = await asyncio.wait_for(report(request.app.state.store, statement), TIMEOUT_S)
            body["at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            _cache[statement] = (time.monotonic(), body)
        except (asyncio.TimeoutError, TimeoutError):
            body = {"status": "busy", "detail": "The counts took too long to read; try again in a minute."}
    return Response(content=json.dumps(body, default=str), media_type="application/json", headers=NO_STORE)
