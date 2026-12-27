"""Task #889 (UPGRADE-PLAN.md section 3 point 5): a company's revenue mix by segment and by geography, from its own results filings; the job
that reads them by rules (finlit/kpireg/segments.py) and the public route.

The table: the last five quarters (and the full years the filings print), each segment's revenue and share, each cell with its document, page,
date and the line it was copied from, or no value with the reason (never 0, never a guess):
- `due`: the quarter's results are not due yet;
- `no_document`: FinLit keeps no results filing of the company for the quarter;
- `not_read`: the filing is kept but not read for its segments yet;
- `not_found` (27 Dec 2026; was `not_printed`): the filing was read and FinLit found no segment table it reads (it may be printed in a form
  FinLit doesn't read yet; a company with one reportable segment prints none); `not_printed` stays only where the table read names the other
  kind (business, not geography);
- `segment_not_printed`: the quarter's table does not name this segment (a segment added, renamed or merged).
Shares are of the sum of the segments, so they add to 100; inter-segment revenue makes that sum differ from reported revenue, and the table says so.
"""
from __future__ import annotations

import json
import logging
import time
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

from fastapi import APIRouter, Request
from fastapi.responses import Response

from .. import jsonx
from . import geo_annual as GA
from . import registry as R
from . import segments as SG
from .service import SYMBOL, due_by, quarter_label, quarters, reports_on, src_of

log = logging.getLogger("finlit.kpireg.mix")

KINDS = ("business", "geography")
BASIS = ("Shares are of the sum of the segments the company prints, so they add to 100. Inter-segment revenue is taken off reported revenue, "
         "so that sum can differ from the company's revenue from operations.")
DISCLAIMER = ("Describes the company's financial health from its filings and prices; not a recommendation. Information only, not investment "
              "advice.")
TITLE = {"business": "Revenue by segment", "geography": "Revenue by geography"}


# ---------------------------------------------------------------------------------------------------- the table (pure)
def _doc(d: Dict[str, Any]) -> Dict[str, Any]:
    return {"kind": d.get("kind") or R.RESULTS, "filed": d["filed"].isoformat() if d.get("filed") else None, "link": d["link"],
            **({"title": d["title"]} if d.get("title") else {})}


def empty_reason(name: str, end: date, today: date, docs: Sequence[Dict[str, Any]], read: Dict[str, str]) -> Dict[str, Any]:
    """Why a quarter has no segment table, from the results filings FinLit keeps for it and whether they were read. Pure: tested."""
    q = quarter_label(end)
    if not docs:
        if today <= due_by(end):
            return {"reason": "due", "why": f"{name}'s results for {q} are due by {due_by(end):%d %b %Y}; not filed yet."}
        return {"reason": "no_document", "why": f"FinLit keeps no results filing of {name} for {q}."}
    done = [d for d in docs if d["link"] in read]
    if not done:
        d = max(docs, key=lambda x: x["filed"] or date.min)
        return {"reason": "not_read", "why": f"The results filing of {d['filed']:%d %b %Y} is kept but not read for its segments yet.",
                "document": _doc(d)}
    d = max(done, key=lambda x: x["filed"] or date.min)
    return {"reason": "not_found", "why": f"FinLit hasn't found a segment revenue table in the results filing of {d['filed']:%d %b %Y}; it may be "
                                          f"printed there in a form FinLit doesn't read yet (a company with one reportable segment prints none).",
            "document": _doc(d)}


def _cell(v: Dict[str, Any], name: str) -> Dict[str, Any]:
    kind_doc = v.get("kind_doc") or R.RESULTS                       # a results filing, or (geography, #889) the annual report
    src = src_of({"period_end": v["period_end"], "filed": v["filed"], "link": v["link"], "kind": kind_doc, "page": v["page"]}, name)
    return {"period": v["period"], "share": v["share"], "shareText": f"{v['share']:.1f}%", "revenue": v["revenue"], "unit": v["unit"],
            "revenueCr": v["revenue_cr"], "basis": v["basis"], "totalBasis": v["total_basis"], "checked": True,
            "document": {"kind": kind_doc, "filed": v["filed"].isoformat() if v.get("filed") else None, "page": v["page"], "link": v["link"]},
            "quote": v["quote"], "src": src}


def mix_table(name: str, values: Sequence[Dict[str, Any]], docs: Sequence[Dict[str, Any]], read: Dict[str, str], today: date) -> Dict[str, Any]:
    """One company's mix: per kind (business, geography), the five quarters and up to three full years, each segment a row of cells or reasons.
    `values`: company_segment_values rows; `docs`: its kept results filings; `read`: links read by the segment reader. Pure: tested."""
    newest = max([v["period_end"] for v in values if not v["annual"]] + [reports_on(d["filed"]) for d in docs if d.get("filed")], default=None)
    qs = quarters(today, newest)
    by_q: Dict[date, List[Dict[str, Any]]] = {}
    for d in docs:
        if d.get("filed"):
            by_q.setdefault(reports_on(d["filed"]), []).append(d)
    out: Dict[str, Any] = {}
    for kind in KINDS:
        rows = [v for v in values if v["kind"] == kind]
        # a company whose quarterly results print its geography keeps those names; the annual report's regions are for the companies whose
        # results print their segments by business (#889, geo_annual.py), a full year at a time
        if any((v.get("kind_doc") or R.RESULTS) != GA.KIND_DOC for v in rows):
            rows = [v for v in rows if (v.get("kind_doc") or R.RESULTS) != GA.KIND_DOC]
        annual_only = bool(rows) and all(v.get("kind_doc") == GA.KIND_DOC for v in rows)
        quarter_rows = {}
        for v in rows:
            if v["annual"] or v["period_end"] not in qs:
                continue
            k = (v["segment"].lower(), v["period_end"])
            if k not in quarter_rows or (v["filed"] or date.min) > (quarter_rows[k]["filed"] or date.min):   # the newest filing's figure
                quarter_rows[k] = v
        years = sorted({v["period_end"] for v in rows if v["annual"]}, reverse=True)[:3]
        year_rows = {}
        for v in rows:
            if v["annual"] and v["period_end"] in years:
                k = (v["segment"].lower(), v["period_end"])
                if k not in year_rows or (v["filed"] or date.min) > (year_rows[k]["filed"] or date.min):
                    year_rows[k] = v
        if not quarter_rows and not year_rows:
            continue
        names: Dict[str, str] = {}
        for (low, end), v in sorted(quarter_rows.items(), key=lambda kv: kv[0][1]):            # the newest spelling of a name wins
            names[low] = v["segment"]
        for (low, end), v in year_rows.items():
            names.setdefault(low, v["segment"])
        latest = qs[0] if any(e == qs[0] for _, e in quarter_rows) else max((e for _, e in quarter_rows), default=None)
        order = sorted(names, key=lambda low: -(quarter_rows.get((low, latest)) or {}).get("share", -1.0))
        seen_q = {e for _, e in quarter_rows}
        segs = []
        for low in order:
            cells = []
            for end in qs:
                v = quarter_rows.get((low, end))
                if v:
                    cells.append(_cell(v, name))
                elif annual_only:
                    cells.append({"period": quarter_label(end), "share": None, "reason": "annual_only",
                                  "why": f"{name}'s quarterly results print its segments by business; its revenue by geography is from its annual "
                                         f"report, a full year at a time."})
                elif end in seen_q:
                    cells.append({"period": quarter_label(end), "share": None, "reason": "segment_not_printed",
                                  "why": f"The {quarter_label(end)} segment table does not name {names[low]}: segments can be added, renamed or merged."})
                else:
                    cells.append({"period": quarter_label(end), "share": None, **empty_reason(name, end, today, by_q.get(end, []), read)})
            ycells = [(_cell(year_rows[(low, y)], name) if (low, y) in year_rows else
                       {"period": f"FY{y.year % 100:02d}", "share": None, "reason": "segment_not_printed",
                        "why": f"The FY{y.year % 100:02d} segment table does not name {names[low]}."}) for y in years]
            segs.append({"segment": names[low], "quarters": cells, "years": ycells})
        out[kind] = {"title": TITLE[kind], "quarters": [quarter_label(e) for e in qs], "years": [f"FY{y.year % 100:02d}" for y in years],
                     "segments": segs, "basis": BASIS, **({"source": "annual report"} if annual_only else {})}
    status = {}
    for kind in KINDS:
        if kind in out:
            continue
        if not out:
            status[kind] = empty_reason(name, qs[0], today, by_q.get(qs[0], []), read)
        elif kind == "geography":
            status[kind] = {"reason": "not_printed", "why": f"{name}'s quarterly results print its segments by business, not by geography; an "
                                                           f"annual report gives revenue by geography."}
        else:
            status[kind] = {"reason": "not_printed", "why": f"{name}'s quarterly results print its segments by geography, not by business."}
    return {"mix": out, "missing": status}


# ---------------------------------------------------------------------------------------------------- database
async def company_mix(conn: Any, symbol: str, today: Optional[date] = None) -> Dict[str, Any]:
    today = today or date.today()
    since = today - timedelta(days=3 * 366)
    name = await conn.fetchval("SELECT coalesce(name, symbol) FROM companies WHERE symbol = $1", symbol) or symbol
    values = [dict(r) for r in await conn.fetch(
        "SELECT kind, segment, period, period_end, annual, revenue, unit, revenue_cr, share, basis, total_basis, link, kind_doc, filed, page, quote "
        "FROM company_segment_values WHERE symbol = $1 AND period_end >= $2", symbol, since)]
    docs = [dict(r) for r in await conn.fetch(
        "SELECT link, kind, title, filed FROM document_pages WHERE symbol = $1 AND kind = $2 AND filed > $3", symbol, R.RESULTS, since)]
    links = [d["link"] for d in docs]
    read = {r["link"]: "rules" for r in await conn.fetch(
        "SELECT link FROM company_segment_reads WHERE link = ANY($1::text[]) AND status <> 'failed' AND reader = $2", links, SG.READER)}
    body = mix_table(name, values, docs, read, today)
    return {"symbol": symbol, "name": name, **body, "source": "The company's own quarterly results filings (SEBI Reg 33 segment information) "
            "and, for its revenue by geography when those print its segments by business, its annual report (Ind AS 108's geographical "
            "information), read by rules, no model.", "disclaimer": DISCLAIMER}


PENDING = ("FROM document_pages d LEFT JOIN company_segment_reads r ON r.link = d.link LEFT JOIN listing_quotes q ON q.symbol = d.symbol "
           "WHERE d.kind = $1 AND (r.link IS NULL OR r.reader IS DISTINCT FROM $2)")
# The reading order (the coordinator, 23 Dec 2026, #889): the latest results season first (filed in the last SEASON_DAYS), largest company
# first by market value (listing_quotes), so the companies members ask about are read in the first runs, not after thousands of smaller
# companies' newer filings; then every older filing, newest first, as before. Nothing is skipped: only the order changes.
SEASON_DAYS = 120
ORDER = (f"ORDER BY (d.filed >= current_date - {SEASON_DAYS}) DESC NULLS LAST, "
         f"(CASE WHEN d.filed >= current_date - {SEASON_DAYS} THEN q.market_cap END) DESC NULLS LAST, d.filed DESC NULLS LAST, d.link")


# the annual reports (#889, geo_annual.py): read for their geography note only, largest company first, the newest report of each first
ANNUAL_ORDER = "ORDER BY q.market_cap DESC NULLS LAST, d.filed DESC NULLS LAST, d.link"


def annual_limit(limit: int) -> int:
    """Annual reports a run reads: a seventh of the results filings' limit (42 at the job's 300), at least 10. Pure."""
    return max(10, limit // 7)


async def has_work(store: Any) -> bool:
    async with store.pool.acquire() as conn:
        if await conn.fetchval(f"SELECT EXISTS (SELECT 1 {PENDING})", R.RESULTS, SG.READER):   # nosec B608 - a constant fragment
            return True
        return bool(await conn.fetchval(f"SELECT EXISTS (SELECT 1 {PENDING})", GA.KIND_DOC, GA.READER))   # nosec B608 - a constant fragment


async def run(store: Any, max_minutes: float = 10.0, limit: int = 300) -> Dict[str, Any]:
    """Read the kept results filings not read yet by this reader version, the latest season's largest companies first (ORDER): their segment
    revenue kept with page and line, every read
    recorded with what was not read and why. Database only; no network; no model."""
    started = time.monotonic()
    res: Dict[str, Any] = {"status": "ok", "reader": SG.READER, "read": 0, "withSegments": 0, "rows": 0, "byKind": {}, "dropped": {}}
    async with store.pool.acquire() as conn:
        todo = await conn.fetch(f"SELECT d.link, d.symbol, d.filed {PENDING} {ORDER} LIMIT $3",   # nosec B608 - constant
                                R.RESULTS, SG.READER, limit)
    res["pending"] = len(todo)
    for t in todo:
        if time.monotonic() - started > max_minutes * 60:
            res["status"] = "partial (time)"
            break
        async with store.pool.acquire() as conn:
            pages = await conn.fetchval("SELECT pages FROM document_pages WHERE link = $1", t["link"])
            if isinstance(pages, str):
                pages = json.loads(pages)
            try:
                rows, checks = SG.read(pages or [], t["filed"])
                status = "ok" if rows else "none"
            except Exception as exc:   # noqa: BLE001 - one bad file never stops the run; recorded
                rows, checks, status = [], {"error": f"{type(exc).__name__}"}, "failed"
            async with conn.transaction():
                await conn.execute("DELETE FROM company_segment_values WHERE link = $1", t["link"])
                for v in rows:
                    await conn.execute(
                        "INSERT INTO company_segment_values (symbol, kind, segment, period, period_end, annual, revenue, unit, revenue_cr, share, basis, "
                        "total_basis, link, kind_doc, filed, page, quote, reader) "
                        "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18)",
                        t["symbol"], v["kind"], v["segment"], v["period"], v["period_end"], v["annual"], v["revenue"], v["unit"], v["revenue_cr"],
                        v["share"], v["basis"], v["total_basis"], t["link"], R.RESULTS, t["filed"], v["page"], v["quote"], SG.READER)
                await conn.execute(
                    "INSERT INTO company_segment_reads (link, symbol, reader, status, checks, made_at) VALUES ($1, $2, $3, $4, $5::jsonb, now()) "
                    "ON CONFLICT (link) DO UPDATE SET reader = $3, status = $4, checks = $5::jsonb, made_at = now()",
                    t["link"], t["symbol"], SG.READER, status, json.dumps(checks))
        res["read"] += 1
        res["withSegments"] += 1 if rows else 0
        res["rows"] += len(rows)
        for v in rows:
            res["byKind"][v["kind"]] = res["byKind"].get(v["kind"], 0) + 1
        for k, n in checks.items():
            if isinstance(n, int):
                res["dropped"][k] = res["dropped"].get(k, 0) + n
    if res["status"] == "ok":
        res["annual"] = await run_annual(store, max(0.5, max_minutes - (time.monotonic() - started) / 60), annual_limit(limit))
    else:
        res["annual"] = {"status": "not run (time)", "read": 0, "rows": 0}
    res["seconds"] = round(time.monotonic() - started, 1)
    return res


async def run_annual(store: Any, max_minutes: float, limit: int) -> Dict[str, Any]:
    """Read the kept annual reports not read yet by geo_annual's version, largest company first: only the pages that look like the geography
    note leave the database (geo_annual.PAGES); each region kept with its page and line; every read recorded with what was not read and why."""
    started = time.monotonic()
    res: Dict[str, Any] = {"status": "ok", "reader": GA.READER, "read": 0, "withRegions": 0, "rows": 0, "dropped": {}}
    async with store.pool.acquire() as conn:
        todo = await conn.fetch(f"SELECT d.link, d.symbol, d.filed {PENDING} {ANNUAL_ORDER} LIMIT $3",   # nosec B608 - constant
                                GA.KIND_DOC, GA.READER, limit)
    res["pending"] = len(todo)
    for t in todo:
        if time.monotonic() - started > max_minutes * 60:
            res["status"] = "partial (time)"
            break
        async with store.pool.acquire() as conn:
            n = await conn.fetchval("SELECT jsonb_array_length(pages) FROM document_pages WHERE link = $1", t["link"]) or 0
            pages = [""] * n
            for r in await conn.fetch("SELECT p.ord::int AS ord, p.value FROM document_pages d, jsonb_array_elements_text(d.pages) "
                                      "WITH ORDINALITY AS p(value, ord) WHERE d.link = $1 AND p.value ~* $2", t["link"], GA.PAGES):
                pages[r["ord"] - 1] = r["value"]
            try:
                rows, checks = GA.read(pages, t["filed"])
                status = "ok" if rows else "none"
            except Exception as exc:   # noqa: BLE001 - one bad file never stops the run; recorded
                rows, checks, status = [], {"error": f"{type(exc).__name__}"}, "failed"
            async with conn.transaction():
                await conn.execute("DELETE FROM company_segment_values WHERE link = $1", t["link"])
                for v in rows:
                    await conn.execute(
                        "INSERT INTO company_segment_values (symbol, kind, segment, period, period_end, annual, revenue, unit, revenue_cr, share, basis, "
                        "total_basis, link, kind_doc, filed, page, quote, reader) "
                        "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18)",
                        t["symbol"], v["kind"], v["segment"], v["period"], v["period_end"], v["annual"], v["revenue"], v["unit"], v["revenue_cr"],
                        v["share"], v["basis"], v["total_basis"], t["link"], GA.KIND_DOC, t["filed"], v["page"], v["quote"], GA.READER)
                await conn.execute(
                    "INSERT INTO company_segment_reads (link, symbol, reader, status, checks, made_at) VALUES ($1, $2, $3, $4, $5::jsonb, now()) "
                    "ON CONFLICT (link) DO UPDATE SET reader = $3, status = $4, checks = $5::jsonb, made_at = now()",
                    t["link"], t["symbol"], GA.READER, status, json.dumps(checks))
        res["read"] += 1
        res["withRegions"] += 1 if rows else 0
        res["rows"] += len(rows)
        for k, c in checks.items():
            if isinstance(c, int):
                res["dropped"][k] = res["dropped"].get(k, 0) + c
    res["seconds"] = round(time.monotonic() - started, 1)
    return res


# ---------------------------------------------------------------------------------------------------- routes (public: the companies' own filings, the same for everyone)
router = APIRouter(prefix="/api/company-mix")
PUBLIC = {"Cache-Control": "public, max-age=600"}


def _resp(body: Any, status: int = 200) -> Response:
    return Response(jsonx.dumps(body, default=str), status_code=status, media_type="application/json", headers=PUBLIC)


@router.get("/reader")
async def mix_reader(request: Request) -> Response:
    """What the segment reader has read: filings by outcome, rows kept by kind, companies, the newest period, and the most common reasons a block
    was not read. Counts only; the same for everyone."""
    async def counts(conn: Any, reader: str) -> Dict[str, Any]:
        reads = await conn.fetch("SELECT status, count(*) AS n, max(made_at) AS at FROM company_segment_reads WHERE reader = $1 GROUP BY status", reader)
        vals = await conn.fetch("SELECT kind, count(*) AS n, count(DISTINCT symbol) AS companies, max(period_end) AS newest FROM company_segment_values "
                                "WHERE reader = $1 GROUP BY kind", reader)
        drops = await conn.fetch("SELECT key, sum(value::text::int) AS n FROM company_segment_reads, jsonb_each(checks) "
                                 "WHERE reader = $1 AND jsonb_typeof(value) = 'number' GROUP BY key ORDER BY n DESC LIMIT 20", reader)
        return {"reader": reader, "files": {r["status"]: r["n"] for r in reads}, "lastRead": max((r["at"] for r in reads), default=None),
                "rows": {r["kind"]: {"rows": r["n"], "companies": r["companies"], "newestPeriod": r["newest"]} for r in vals},
                "dropped": {r["key"]: int(r["n"]) for r in drops}}

    async with request.app.state.store.pool.acquire() as conn:
        results = await counts(conn, SG.READER)
        annual = await counts(conn, GA.READER)                          # the annual reports' geography notes (#889, geo_annual.py)
    return _resp({**results, "annualReports": annual})


@router.get("/{symbol}")
async def mix_company(request: Request, symbol: str) -> Response:
    """One company's revenue mix by segment and by geography: five quarters and the full years printed, each share with its document, page and
    date, or the reason it is blank."""
    sym = symbol.strip().upper()
    if not SYMBOL.match(sym):
        return _resp({"symbol": None, "why": "Not a company symbol."}, 400)
    async with request.app.state.store.pool.acquire() as conn:
        body = await company_mix(conn, sym)
    return _resp(body)
