"""Real-visitor page speed (Core Web Vitals), task #672 (launch pipeline L6, part 1; docs/launch-readiness/PROGRESS.md). It fills the gap Search
Console shows ("not enough data": no real-user field data) and measures search stage S6 (speed) on real visitors.

POST /api/vitals        the website measures, in the visitor's own browser and only with the browser's standard performance APIs (frontend
                        lib/vitals.ts: no outside script, no outside host, so the content security policy is unchanged), how fast ONE page load was:
                        LCP (largest picture or text drawn), INP (slowest response to a click or key), CLS (how much the layout jumped), FCP (first
                        text or picture) and TTFB (first byte from the server). One page load in five is measured (the page decides), and it sends
                        one small message when the page is hidden or closed. Answered 204, always; never an error the visitor sees.
GET  /api/admin/vitals  administrators: per page type the p75 of each measure (the value three in four page loads beat, as Google reads it) and the
                        share of page loads Google rates good, and day by day the p75 for all pages or one page type. Console > Visitors.

Nothing that identifies a person is kept, and no single measurement either: the page address becomes its TYPE (home, company, fund, glossary, ...)
before anything is written; no query, no member id, no IP address (used only in memory for the rate limit), no browser string, no cookie. Each
measure only adds one to a daily count for its value bucket (migration 283), so the table holds daily aggregates from the start and there are no
raw rows to clear; counts older than KEEP_DAYS are removed when the report is read. Like the visitor counter (finlit/visits.py, which needs no
cookie consent for the same reasons), crawlers, scripts, other sites and administrators are not counted. No background job is added."""
from __future__ import annotations

import math
import re
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from .auth.routes import NO_STORE, admin_ctx, ip_of, origin_allowed
from .auth.service import current
from .visits import BOT, MOBILE_BELOW, page_of

router = APIRouter(prefix="/api")
IST = ZoneInfo("Asia/Kolkata")
PER_MINUTE = 20             # per address: one message per page load, so far above a person; a script cannot fill the counts
ALL_PER_MINUTE = 600        # across all visitors: the most this adds to a busy server is a few small writes a second
KEEP_DAYS = 180            # daily counts older than this are removed when the report is read (the report offers up to 90 days)
SAMPLE = 5                  # the website measures one page load in SAMPLE (frontend lib/vitals.ts SAMPLE; a test keeps them equal)
STEP = 1.07                 # bucket width: each bucket's top is 7% above its bottom, so a p75 read from the counts is within 7% of the exact one

# Google's thresholds (web.dev/articles/vitals): good up to the first value, poor above the second. CLS is kept in thousandths (0.1 -> 100).
METRICS: Dict[str, Tuple[float, float, float]] = {      # name: (good up to, poor above, the largest value accepted)
    "lcp": (2500, 4000, 120_000),
    "inp": (200, 500, 60_000),
    "cls": (100, 250, 50_000),
    "fcp": (1800, 3000, 120_000),
    "ttfb": (800, 1800, 120_000),
}
# The page type a path belongs to: its first part, with these names (everything else keeps its first part; member pages are classified the same way).
RENAME = {"": "home", "stocks": "company", "funds": "fund", "companies": "company-directory"}
KIND = re.compile(r"^[a-z0-9-]{1,40}$")


class VitalsIn(BaseModel):
    path: str = Field(max_length=300)                       # the page that was loaded; only its type is kept
    w: int = Field(default=0, ge=0, le=20000)               # the viewport width in CSS pixels, to tell phone from desktop
    lcp: Optional[float] = Field(default=None, ge=0)
    inp: Optional[float] = Field(default=None, ge=0)
    cls: Optional[float] = Field(default=None, ge=0)        # as the browser gives it (0.05), stored in thousandths
    fcp: Optional[float] = Field(default=None, ge=0)
    ttfb: Optional[float] = Field(default=None, ge=0)


def kind_of(path: str) -> Optional[str]:
    """The page TYPE stored for a page load (home, company, fund, glossary, sectors, ...), None for an address the site does not have."""
    p = page_of(path)
    if p is None:
        return None
    head = p.strip("/").split("/", 1)[0].lower()
    kind = RENAME.get(head, head)
    return kind if KIND.match(kind) else None


def bucket_of(v: float) -> int:
    """0 for values under 1; then bucket b holds [STEP**(b-1), STEP**b)."""
    return 0 if v < 1 else 1 + int(math.floor(math.log(v) / math.log(STEP) + 1e-9))


def edges(b: int) -> Tuple[float, float]:
    return (0.0, 1.0) if b <= 0 else (STEP ** (b - 1), STEP ** b)


def rating_of(metric: str, v: float) -> str:
    good, poor, _ = METRICS[metric]
    return "good" if v <= good else "poor" if v > poor else "needs-improvement"


def readings(body: VitalsIn) -> List[Tuple[str, str, int]]:
    """(metric, rating, bucket) for every measure the page sent that is in range."""
    out = []
    for m, (_, _, top) in METRICS.items():
        v = getattr(body, m)
        if v is None or not math.isfinite(v):
            continue
        v = v * 1000 if m == "cls" else v
        if v > top:
            continue                                         # a clock jump or a page left open for days, not a measure of the page
        out.append((m, rating_of(m, v), bucket_of(v)))
    return out


def p75(rows: List[Tuple[int, int]]) -> Optional[float]:
    """The 75th percentile from (bucket, count) rows, read inside its bucket by straight-line interpolation. None when there is nothing."""
    total = sum(n for _, n in rows)
    if not total:
        return None
    want, seen = 0.75 * total, 0
    for b, n in sorted(rows):
        if seen + n >= want:
            lo, hi = edges(b)
            return lo + (hi - lo) * ((want - seen) / n)
        seen += n
    return edges(max(b for b, _ in rows))[1]


def _ok() -> Response:
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@router.post("/vitals", status_code=204)
async def vitals(request: Request, body: VitalsIn) -> Response:
    """Add one page load's measures to the day's counts. Always 204: measuring must never disturb the page."""
    try:
        if not origin_allowed(request) or BOT.search(request.headers.get("user-agent", "")):
            return _ok()
        lim = request.app.state.limiter
        allowed, _ = await lim.hit("vitals", ip_of(request), PER_MINUTE, 60, fail_open=True)
        if allowed:
            allowed, _ = await lim.hit("vitals-all", "all", ALL_PER_MINUTE, 60, fail_open=True)
        if not allowed:
            return _ok()
        kind = kind_of(body.path)
        rows = readings(body)
        if kind is None or not rows:
            return _ok()
        if (await current(request)).role == "admin":
            return _ok()                                     # the team's own pages would distort the numbers
        device = "mobile" if 0 < body.w < MOBILE_BELOW else "desktop"
        day = datetime.now(IST).date()
        async with request.app.state.store.pool.acquire() as conn:
            await conn.execute(
                "INSERT INTO web_vitals (day, kind, device, metric, rating, bucket, n) "
                "SELECT $1, $2, $3, m, r, b, 1 FROM unnest($4::text[], $5::text[], $6::smallint[]) AS t(m, r, b) "
                "ON CONFLICT (day, kind, device, metric, rating, bucket) DO UPDATE SET n = web_vitals.n + 1",
                day, kind, device, [m for m, _, _ in rows], [r for _, r, _ in rows], [b for _, _, b in rows])
    except Exception:   # nosec B110 - measuring must never turn a page load into an error
        pass
    return _ok()


def _shown(metric: str, v: Optional[float]) -> Optional[float]:
    if v is None:
        return None
    return round(v / 1000, 3) if metric == "cls" else round(v)


def summarise(rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """{metric: {p75, n, good, poor}} from rows of (metric, rating, bucket, n): p75 in ms (CLS as the browser shows it), shares in whole percent."""
    out: Dict[str, Dict[str, Any]] = {}
    for m in METRICS:
        mine = [r for r in rows if r["metric"] == m]
        n = sum(r["n"] for r in mine)
        if not n:
            continue
        by = {k: sum(r["n"] for r in mine if r["rating"] == k) for k in ("good", "poor")}
        hist: Dict[int, int] = {}
        for r in mine:
            hist[r["bucket"]] = hist.get(r["bucket"], 0) + r["n"]
        out[m] = {"p75": _shown(m, p75(list(hist.items()))), "rating": None, "n": n,
                  "good": round(100 * by["good"] / n), "poor": round(100 * by["poor"] / n)}
        out[m]["rating"] = rating_of(m, out[m]["p75"] * 1000 if m == "cls" else out[m]["p75"])
    return out


@router.get("/admin/vitals")
async def vitals_report(request: Request, days: int = Query(28, ge=1, le=KEEP_DAYS), kind: str = Query("", max_length=40),
                        device: str = Query("", pattern="^(|mobile|desktop)$"), ctx=Depends(admin_ctx)) -> JSONResponse:
    """Console > Visitors, "Page speed for real visitors": the last `days` India days, today included."""
    today = datetime.now(IST).date()
    start = today - timedelta(days=days - 1)
    dev = [device] if device else ["mobile", "desktop"]
    async with request.app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM web_vitals WHERE day < $1", today - timedelta(days=KEEP_DAYS))
        by_kind = await conn.fetch("SELECT kind, metric, rating, bucket, sum(n)::bigint AS n FROM web_vitals WHERE day >= $1 AND device = ANY($2::text[]) "
                                   "GROUP BY kind, metric, rating, bucket", start, dev)
        daily = await conn.fetch("SELECT day, metric, rating, bucket, sum(n)::bigint AS n FROM web_vitals WHERE day >= $1 AND device = ANY($2::text[]) "
                                 "AND ($3 = '' OR kind = $3) GROUP BY day, metric, rating, bucket", start, dev, kind)
        first = await conn.fetchval("SELECT min(day) FROM web_vitals")
    kinds: Dict[str, List[Dict[str, Any]]] = {}
    for r in by_kind:
        kinds.setdefault(r["kind"], []).append(dict(r))
    pages = sorted(({"kind": k, "loads": max(sum(r["n"] for r in rs if r["metric"] == m) for m in METRICS), "measures": summarise(rs)}
                    for k, rs in kinds.items()), key=lambda x: (-x["loads"], x["kind"]))
    by_day: Dict[Any, List[Dict[str, Any]]] = {}
    for r in daily:
        by_day.setdefault(r["day"], []).append(dict(r))
    rows = [{"day": d.isoformat(), "measures": summarise(by_day.get(d, []))} for d in (start + timedelta(days=i) for i in range(days))]
    allrows = [r for rs in kinds.values() for r in rs]
    body = {"from": start.isoformat(), "to": today.isoformat(), "days": days, "kind": kind, "device": device,
            "measuringSince": first.isoformat() if first else None, "sample": SAMPLE,
            "overall": summarise(allrows), "pages": pages, "daily": rows,
            "thresholds": {m: {"good": _shown(m, g), "poor": _shown(m, p)} for m, (g, p, _) in METRICS.items()},
            "how": f"Measured in visitors' own browsers on one page load in {SAMPLE}, with the browser's standard performance tools (no outside script). "
                   "p75 is the value three in four page loads beat, as Google's Core Web Vitals report reads it; it is read from daily counts, so it is "
                   "within about 7% of the exact figure. Only the page type, phone or desktop and the measures are kept: nothing identifies a person. "
                   "Crawlers, scripts and administrators are not measured."}
    return JSONResponse(body, headers=NO_STORE)
