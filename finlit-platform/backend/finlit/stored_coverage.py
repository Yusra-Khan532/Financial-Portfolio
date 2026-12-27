"""Stored coverage (21 Dec 2026, the owner's permanent fix after the missing-reports finding): how many of the companies the site promises to keep in
full have a stored report, measured by the jobs inside the database and shown on GET /api/jobs/status, so a gap can never again grow silently.

On 21 Dec 2026 484 of the top 2,500 companies by market cap had no stored report (RBL Bank, Metro Brands, Go Digit ...). The nightly prune had
dropped them because INGEST_LIMIT=500 on the server made it keep only the top 500. Nothing showed it: the pages said "busy" and every job was green.

What is measured (cheap SQL, no upstream call, a few primary-key look-ups per company):
- of the first 1,000 and the first 2,500 companies in the nightly order (Store.ranked_live: index members first, then market cap; since 27 Dec 2026 a
  company never built counts by its live market value unless the share-count check doubts it; the nightly refresh's order; prune keeps its own,
  Store.RANKED), how many have a stored report (its summary) and how many have its financials section as well;
- how many in the first 2,500 have no financials, with the 20 largest of them named;
- for lenders other than banks (task #858, #1845): how many stored reports are on the basis with operating profit struck after interest and how
  many still wait for that rebuild (the same test as Store.REBUILD), so the count is a live number, not a log line.

It is refreshed after every ingest-all and every prune run (worker.py), and on demand with `python -m finlit.worker stored-coverage`. The result is
kept in mf_meta (key KEY) so a Redis restart never loses it. The status page judges it against the thresholds in the environment at read time:
COVERAGE_MIN_TOP1000_PCT (default 98) and COVERAGE_MIN_TOP2500_PCT (default 95); below either, /api/jobs/status says healthy=false with the reason.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional

from .snapshot import LENDER_OP

log = logging.getLogger("finlit.stored_coverage")

KEY = "stored-coverage"
TOPS = (1000, 2500)
LARGEST = 20
STATEMENT = "consolidated"   # the basis the nightly refresh stores and every page reads first
DEFAULT_MIN = {1000: 98.0, 2500: 95.0}
ENV_MIN = {1000: "COVERAGE_MIN_TOP1000_PCT", 2500: "COVERAGE_MIN_TOP2500_PCT"}
STALE_HOURS = 48             # older than this, the figure is shown as old (the ingest job's own promise is 26 hours)
QUERY_S = 120.0

# a lender other than a bank, as Store.REBUILD tests it (s = the summary row, r = ranked): lenderOp is the basis stamp of #1845
LENDER = ("coalesce((s.body::jsonb -> 'iqInputs' ->> 'lender')::boolean, false) "
          "AND NOT EXISTS (SELECT 1 FROM company_classification c WHERE c.symbol = r.symbol AND c.industry = 'Banks')")


def thresholds(env: Mapping[str, str]) -> Dict[int, float]:
    """The minimum share (percent) of each top set that must have its report and financials stored; a bad value falls back to the default."""
    out: Dict[int, float] = {}
    for top, default in DEFAULT_MIN.items():
        try:
            out[top] = float(env.get(ENV_MIN[top]) or default)
        except (TypeError, ValueError):
            out[top] = default
    return out


async def measure(store: Any, now: Optional[datetime] = None) -> Dict[str, Any]:
    """The coverage figures, from the database only."""
    now = now or datetime.now(timezone.utc)
    top_max = max(TOPS)
    async with store.pool.acquire() as conn:
        # 27 Dec 2026 (for #899, (a1)): ranked as the nightly order ranks (Store.ranked_live): a company never built counts by its live market value, so
        # one that was never built is counted as missing in its place instead of falling outside the top sets unseen
        doubted, live = await store.doubted_caps(conn)
        rows = await conn.fetch(
            f"WITH ranked AS ({store.ranked_live('$3', '$4')}) "  # nosec B608 - fixed SQL (code constants only)
            "SELECT r.rn, r.symbol, co.name, r.live_size, "
            "EXISTS (SELECT 1 FROM snapshots s WHERE s.symbol = r.symbol AND s.statement = $1 AND s.section = 'summary') AS report, "
            "EXISTS (SELECT 1 FROM snapshots f WHERE f.symbol = r.symbol AND f.statement = $1 AND f.section = 'financials') AS fin "
            "FROM ranked r LEFT JOIN companies co ON co.symbol = r.symbol WHERE r.rn <= $2 ORDER BY r.rn",
            STATEMENT, top_max, doubted, live, timeout=QUERY_S)
        lend = await conn.fetchrow(
            f"WITH ranked AS ({store.RANKED}) "  # nosec B608 - fixed SQL (code constants only)
            f"SELECT count(*) FILTER (WHERE r.rn <= $2 AND coalesce((s.body::jsonb -> 'meta' ->> 'lenderOp')::int, 0) >= {LENDER_OP}) AS top_after, "
            f"count(*) FILTER (WHERE r.rn <= $2 AND coalesce((s.body::jsonb -> 'meta' ->> 'lenderOp')::int, 0) < {LENDER_OP}) AS top_pending, "
            f"count(*) FILTER (WHERE coalesce((s.body::jsonb -> 'meta' ->> 'lenderOp')::int, 0) >= {LENDER_OP}) AS all_after, "
            f"count(*) FILTER (WHERE coalesce((s.body::jsonb -> 'meta' ->> 'lenderOp')::int, 0) < {LENDER_OP}) AS all_pending "
            "FROM ranked r JOIN snapshots s ON s.symbol = r.symbol AND s.statement = $1 AND s.section = 'summary' "
            f"WHERE {LENDER}",
            STATEMENT, top_max, timeout=QUERY_S)
    tops: List[Dict[str, Any]] = []
    for top in TOPS:
        part = [r for r in rows if r["rn"] <= top]
        stored = sum(1 for r in part if r["report"] and r["fin"])
        tops.append({"top": top, "companies": len(part), "reports": sum(1 for r in part if r["report"]), "stored": stored,
                     "pct": round(100.0 * stored / len(part), 1) if part else None,
                     # (a1): ranked by their live market value (no scores row: never built), and how many of those have no stored report
                     "byLiveValue": sum(1 for r in part if r["live_size"]),
                     "byLiveValueMissing": sum(1 for r in part if r["live_size"] and not (r["report"] and r["fin"]))})
    missing = [r for r in rows if not (r["report"] and r["fin"])]
    return {
        "at": now.isoformat(timespec="seconds"), "statement": STATEMENT,
        "tops": tops,
        "missing": {"top": top_max, "count": len(missing),
                    "largest": [{"rank": r["rn"], "symbol": r["symbol"], "name": r["name"], "report": bool(r["report"]), "byLiveValue": bool(r["live_size"])}
                                for r in missing[:LARGEST]]},
        "liveValues": {"used": live, "doubted": len(doubted)},
        "lenders": {"top": top_max,
                    "afterInterest": {"top": int(lend["top_after"] or 0), "all": int(lend["all_after"] or 0)},
                    "pending": {"top": int(lend["top_pending"] or 0), "all": int(lend["all_pending"] or 0)}},
    }


async def refresh(store: Any, after: str, now: Optional[datetime] = None) -> Optional[Dict[str, Any]]:
    """Measure and keep the result (mf_meta KEY). Never raises: a failed measurement is logged and the last one stays (shown with its age)."""
    try:
        cov = {**await measure(store, now), "after": after}
        async with store.pool.acquire() as conn:
            await conn.execute("INSERT INTO mf_meta (key, value) VALUES ($1, $2::jsonb) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now()",
                               KEY, json.dumps(cov, default=str))
        log.info("stored coverage after %s: %s", after, "; ".join(f"top {t['top']}: {t['stored']} of {t['companies']}" for t in cov["tops"]))
        return cov
    except Exception:
        log.exception("stored coverage was not measured after %s", after)
        return None


async def load(store: Any) -> Optional[Dict[str, Any]]:
    """The last measurement, or None when there is none (or the database is unreadable)."""
    try:
        async with store.pool.acquire() as conn:
            raw = await conn.fetchval("SELECT value FROM mf_meta WHERE key = $1", KEY)
    except Exception:
        return None
    if raw is None:
        return None
    return json.loads(raw) if isinstance(raw, str) else dict(raw)


def judge(cov: Optional[Dict[str, Any]], env: Mapping[str, str], now: Optional[datetime] = None) -> Dict[str, Any]:
    """The measurement with each top set judged against the current thresholds: ok (True / False / None when not measured) and the reason."""
    if not cov:
        return {"at": None, "ok": None, "reason": None, "tops": [], "missing": None, "lenders": None,
                "note": "not measured yet: it is measured after the next ingest or prune run (python -m finlit.worker stored-coverage measures it now)"}
    now = now or datetime.now(timezone.utc)
    mins = thresholds(env)
    out = dict(cov)
    tops, short = [], []
    for t in cov.get("tops") or []:
        need = mins.get(int(t["top"]))
        ok = None if t.get("pct") is None or need is None else t["pct"] >= need
        tops.append({**t, "minPct": need, "ok": ok})
        if ok is False:
            short.append(f"top {t['top']:,}: {t['stored']:,} of {t['companies']:,} stored ({t['pct']}%, minimum {need:g}%)")
    out["tops"] = tops
    out["ok"] = False if short else (True if any(t["ok"] for t in tops) else None)
    out["reason"] = ("stored reports below the minimum: " + "; ".join(short)) if short else None
    try:
        age_h = (now - datetime.fromisoformat(str(cov["at"]))).total_seconds() / 3600
    except Exception:
        age_h = None
    out["ageHours"] = round(age_h, 1) if age_h is not None else None
    out["old"] = bool(age_h is not None and age_h > STALE_HOURS)
    out["note"] = ("of the first 1,000 and 2,500 companies in the store's order (index members first, then market cap: the set the nightly refresh "
                   "loads and the prune keeps), how many have their report and its financials stored; measured in the database after every ingest "
                   "and prune run; lenders: non-bank lenders whose stored report is on the after-interest basis (#1845) and those still waiting")
    return out
