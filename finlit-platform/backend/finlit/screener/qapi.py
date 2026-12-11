"""Query builder endpoints: type a query, get the companies that match; keep queries as named baskets.

POST /api/screener/ql/validate   parse and check only: every problem with its position, the ratios found, and how we read the query
POST /api/screener/ql/run        the matching companies (columns = the ratios used + market cap + price), sortable and paged
POST /api/screener/ql/export     the same as a CSV file (Silver)
GET  /api/screener/ql/ratios     every ratio with its names, unit, plan, definition and an example
GET/POST/PUT/DELETE /api/screener/baskets...   the member's saved queries

The language and its errors are in ql.py; the evaluation (three-valued, missing data never matches) in qeval.py. The website only draws what it is sent.
"""

from __future__ import annotations

import asyncio
import csv
import io
import json
import re
import time
from datetime import date
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, Field

from ..auth.routes import NO_STORE, Ctx, fail, limit, read_limit, secure_ctx
from ..auth.service import current
from ..auth.routes import limits_for
from ..auth.entitlements import part_of
from .api import BASIC_ROWS, DEFAULT_COLUMNS
from .catalog import BY_KEY, CATALOG, GROUP_LABEL, allowed, offered
from .data import Table, get_table
from .qaliases import ALIAS, definition, display_names
from .ql import MAX_CHARS, MAX_CONDITIONS, Analysis, Problem, analyze, canonical, count_conditions, fmt_in, metrics_in, reading
from .qeval import data_warnings, run
from .. import p2a_flags
from . import qcompare
from . import basket_log as bl

router = APIRouter(prefix="/api/screener")
# Per visitor IP / per signed-in member. /ql/run is sent on Run, a sort or a page turn (not while typing: that is /ql/validate); the CSV per 10 minutes.
RUN_VISITOR, RUN_MEMBER = 30, 90
EXPORT_VISITOR, EXPORT_MEMBER, EXPORT_WINDOW = 10, 30, 600
UNIT_LABEL = {"Cr": "₹ crore", "Rs": "₹", "%": "%", "x": "times", "d": "days", "n": "count", "pts": "points", "flag": "yes / no"}
OPERATORS = [
    {"op": ">", "say": "greater than"}, {"op": ">=", "say": "at least"}, {"op": "<", "say": "less than"}, {"op": "<=", "say": "at most"},
    {"op": "=", "say": "equal to"}, {"op": "!=", "say": "not equal to"},
]
# Starter queries. Every one is checked against the real catalogue by the tests, so none can name a ratio we do not have.
EXAMPLES = [
    {"id": "large-profitable", "title": "Large and profitable", "about": "Big companies earning a good return on the owners' money.", "query": "Size = large\nROE > 15"},
    {"id": "quality", "title": "Quality compounders", "about": "High return on capital, steady growth, little debt.", "query": "ROCE > 20\nSales growth 5 years > 12\nDebt to equity < 0.5"},
    {"id": "low-debt-growth", "title": "Low debt, growing profit", "about": "Profit compounding for 5 years while borrowing little.", "query": "Debt to equity < 0.3\nProfit growth 5 years > 15\nInterest coverage > 5"},
    {"id": "value", "title": "Value", "about": "Priced low against earnings and book value, with a decent return.", "query": "P/E < 15 AND P/B < 2 AND ROE > 12"},
    {"id": "dividend", "title": "High dividend", "about": "Pays out a good yield without stretching its profit.", "query": "Dividend yield > 3\nDividend payout < 70\nDebt to equity < 1"},
    {"id": "own-history", "title": "Cheaper than its own past", "about": "P/E below its own 5-year average.", "query": "P/E < P/E 5 year average\nROE > 12"},
    {"id": "promoters", "title": "Promoters hold a lot", "about": "High promoter holding and a dividend paid.", "query": "Promoter holding > 60\nPays a dividend = yes"},
    {"id": "small-clean", "title": "Micro and clean", "about": "Micro caps (below ₹10,000 Cr) with low debt and a high return on capital.", "query": "Size = micro AND Debt to equity < 0.5 AND ROCE > 18"},   # task #262
    {"id": "either", "title": "Cheap or fast-growing", "about": "Shows OR with brackets: either a low P/E or fast sales growth, with low debt.", "query": "(P/E < 12 OR Sales growth 3 years > 25)\nDebt to equity < 1"},
]


def plan_of(ctx) -> str:
    return ctx.plan if ctx.authed else "basic"


async def compare_on(request: Request, ctx=None) -> bool:
    """Phase 2 pack 04: whether this caller gets the 11 new fields (the p2_compare switch is on, or the caller is an administrator)."""
    return await p2a_flags.shown(request, p2a_flags.COMPARE, ctx)


def _known(key: str, extra: bool) -> bool:
    """A column or sort key the caller may use: today's catalogue, plus the new fields while p2_compare is shown."""
    return key in BY_KEY and (extra or key not in qcompare.NEW_KEYS)


async def _table(request: Request) -> Table:
    return await get_table(request.app.state.store)


def _json(body: Any, status: int = 200) -> Response:
    return Response(content=json.dumps(body, separators=(",", ":")), status_code=status, media_type="application/json", headers={**NO_STORE, "Vary": "Cookie"})


def _split(a: Analysis) -> Dict[str, Any]:
    return {"errors": [p.to_dict(a.text) for p in a.problems if p.severity == "error"], "warnings": [p.to_dict(a.text) for p in a.problems if p.severity != "error"]}


def _metric_info(key: str, plan: str) -> dict:
    m = BY_KEY[key]
    return {"key": key, "label": m.label, "unit": m.unit, "unitLabel": UNIT_LABEL[m.unit], "tier": m.tier, "locked": not allowed(plan, m.tier), "digits": m.digits}


def describe(a: Analysis, plan: str) -> dict:
    """What validate says about a query."""
    body: Dict[str, Any] = {"ok": a.ok, **_split(a), "limits": {"chars": MAX_CHARS, "conditions": MAX_CONDITIONS}, "plan": plan}
    if a.root is not None:
        body["metrics"] = [_metric_info(k, plan) for k in metrics_in(a.root)]
        body["conditions"] = count_conditions(a.root)
        if a.ok:
            body["reading"] = reading(a.root)
            body["canonical"] = canonical(a.root)
    else:
        body["metrics"], body["conditions"] = [], 0
    return body


class Sort(BaseModel):
    key: str = Field(default="market_cap", max_length=40)
    dir: Literal["asc", "desc"] = "desc"


class QueryIn(BaseModel):
    query: str = Field(default="", max_length=20000)


class RunIn(QueryIn):
    sort: Optional[Sort] = None
    columns: List[str] = Field(default_factory=list, max_length=40)
    recent: bool = False
    offset: int = Field(default=0, ge=0, le=10000)
    limit: int = Field(default=50, ge=1, le=100)


@router.post("/ql/validate")
async def validate(request: Request, body: QueryIn):
    ctx = await current(request)
    plan = plan_of(ctx)
    return _json(describe(analyze(body.query, plan, await compare_on(request, ctx)), plan))


def _problem(code: str, message: str) -> dict:
    return {"code": code, "severity": "error", "message": message, "start": 0, "end": 0, "line": 1, "col": 1, "text": "", "fixes": []}


def _prepare(t: Table, body: RunIn, plan: str, extra: bool = False):
    """(analysis, columns, sort key, descending, error list). Errors are returned, never raised: the page shows them next to the query."""
    a = analyze(body.query, plan, extra)
    errors = [p.to_dict(a.text) for p in a.problems if p.severity == "error"]
    warnings = [p.to_dict(a.text) for p in a.problems if p.severity != "error"]
    cols: List[str] = []
    if a.ok:
        cols = list(DEFAULT_COLUMNS) + [k for k in metrics_in(a.root) if k not in DEFAULT_COLUMNS]
    for k in body.columns:
        if not _known(k, extra):
            errors.append(_problem("unknown_column", f"We don't have a column called '{k}'."))
        elif BY_KEY[k].group == "model" and not offered(plan, "model"):   # task #283: the retired score is offered to no plan
            errors.append(_problem("plan_score", "That column is not offered: queries use the FinLit Prism score and its parts."))
        elif not allowed(plan, BY_KEY[k].tier):
            tier = part_of(BY_KEY[k].tier)
            errors.append({**_problem("plan_locked", f"The column {BY_KEY[k].label} is part of {tier}."), "plan": BY_KEY[k].tier})
        elif k not in cols:
            cols.append(k)
    sort = body.sort or Sort()
    if sort.key not in ("name", "symbol") and not _known(sort.key, extra):
        errors.append(_problem("unknown_sort", "We can't sort by that."))
    elif sort.key in BY_KEY and BY_KEY[sort.key].group == "model" and not offered(plan, "model"):
        errors.append(_problem("plan_score", "That sort is not offered: queries use the FinLit Prism score and its parts."))
    elif sort.key in BY_KEY and not allowed(plan, BY_KEY[sort.key].tier):
        errors.append({**_problem("plan_locked", f"Sorting by {BY_KEY[sort.key].label} is part of {part_of(BY_KEY[sort.key].tier)}."), "plan": BY_KEY[sort.key].tier})
    if body.recent and t.latest_quarter() is None:
        errors.append(_problem("recent_unavailable", "We can't tell which quarter is the latest yet, so 'only recent results' is off for now."))
    return a, cols, sort, errors, warnings


def _execute(t: Table, body: RunIn, plan: str, extra: bool = False) -> Dict[str, Any]:
    started = time.perf_counter()
    a, cols, sort, errors, warnings = _prepare(t, body, plan, extra)
    if errors or not a.ok:
        return {"ok": False, "errors": errors, "warnings": warnings}
    res = run(t, a.root, body.recent)
    warnings += [p.to_dict(a.text) for p in data_warnings(t, a.root)]
    idx = t.sort(res.index, sort.key, sort.dir == "desc")
    total = len(idx)
    capped = plan == "basic" and total > BASIC_ROWS
    lim = min(body.limit, BASIC_ROWS) if plan == "basic" else body.limit
    off = 0 if plan == "basic" else body.offset
    out = {
        "ok": True, "total": total, "offset": off, "limit": lim, "capped": capped, "columns": cols, "sort": {"key": sort.key, "dir": sort.dir},
        "rows": [t.row(i, cols) for i in idx[off: off + lim]], "warnings": warnings, "reading": reading(a.root), "canonical": canonical(a.root),
        "universe": t.n, "withReport": t.n_full,
        "leftOut": {"total": len(res.unknown), "divisionByZero": res.divzero, "metrics": res.per_metric},
        "recent": res.recent, "updatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t.loaded)),
    }
    if extra and any(k in qcompare.YEARLY_KEYS for k in cols):   # Phase 2 pack 04: which year FY is for each company ("FY26"), shown under its symbol
        for r, i in zip(out["rows"], idx[off: off + lim]):
            y = t.p2_fy[i]
            r["fy"] = f"FY{int(y) % 100:02d}" if y == y else None
    out["took"] = round((time.perf_counter() - started) * 1000, 1)
    return out


@router.post("/ql/run")
async def run_query(request: Request, body: RunIn):
    ctx = await current(request)
    await read_limit(request, ctx, "ql_run", RUN_VISITOR, RUN_MEMBER)
    plan = plan_of(ctx)
    t = await _table(request)
    return _json(await asyncio.to_thread(_execute, t, body, plan, await compare_on(request, ctx)))


def _cell(v: Any) -> Any:
    return ("'" + v) if isinstance(v, str) and v[:1] in "=+-@" else v    # a company name must never run as a spreadsheet formula


@router.post("/ql/export")
async def export(request: Request, body: RunIn):
    ctx = await current(request)
    await read_limit(request, ctx, "ql_export", EXPORT_VISITOR, EXPORT_MEMBER, EXPORT_WINDOW)
    plan = plan_of(ctx)
    if not allowed(plan, "silver"):
        raise fail(403, "plan_required", "Downloading results is part of every paid plan.", plan="silver")
    t = await _table(request)
    a, cols, sort, errors, _ = _prepare(t, body, plan, await compare_on(request, ctx))
    if errors or not a.ok:
        raise fail(422, "invalid_query", "Fix the problems in the query first.", errors=errors)
    res = await asyncio.to_thread(run, t, a.root, body.recent)
    idx = t.sort(res.index, sort.key, sort.dir == "desc")
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Symbol", "Company", "Sector", "Size"] + [BY_KEY[c].label + (f" ({BY_KEY[c].unit})" if BY_KEY[c].unit not in ("flag", "n", "pts") else "") for c in cols])
    for i in idx[:10000]:
        r = t.row(i, cols)
        w.writerow([r["symbol"], _cell(r["name"]), r["sector"] or "", r["cap"] or ""] + ["" if r["v"][c] is None else r["v"][c] for c in cols])
    return Response(content="﻿" + buf.getvalue(), media_type="text/csv; charset=utf-8", headers={**NO_STORE, "Content-Disposition": 'attachment; filename="finlit-query.csv"'})


def _nice(x: float) -> str:
    if x == 0:
        return "0"
    mag = 10 ** (len(str(int(abs(x)))) - 1) if abs(x) >= 10 else (1 if abs(x) >= 1 else 0.1)
    step = mag / 2 if abs(x) >= 10 else mag
    return f"{round(x / step) * step:g}"


def _example(key: str, t: Table) -> str:
    m = BY_KEY[key]
    label = m.label
    if m.unit == "flag":
        return f"{label} = yes"
    st = t.stats.get(key)
    mid = st["p50"] if st else 10
    val = _nice(mid)
    op = "<" if m.better == "lower" else ">"
    return f"{label} {op} {val}{' Cr' if m.unit == 'Cr' else ''}"


_ratios_cache: Dict[Any, Any] = {}


@router.get("/ql/ratios")
async def ratios(request: Request):
    """Every ratio a query can use, for the 'Show all ratios' drawer, the autocomplete and the 'Add a condition' helper."""
    ctx = await current(request)
    plan = plan_of(ctx)
    extra = await compare_on(request, ctx)
    t = await _table(request)
    ck = (plan, t.loaded, extra)
    if ck not in _ratios_cache:
        _ratios_cache.clear()
        items = []
        for m in CATALOG:
            if m.group == "model":      # task #283: the retired score is no ratio a query can use, so it is never suggested
                continue
            items.append({**_metric_info(m.key, plan), "group": m.group, "groupLabel": GROUP_LABEL[m.group], "better": m.better, "names": display_names(m.key),
                          "definition": definition(m.key), "example": _example(m.key, t), "stats": ({k: t.stats[m.key][k] for k in ("min", "p10", "p50", "p90", "max")} if m.key in t.stats else None)})
        if extra:   # Phase 2 pack 04: the 11 new fields, as one "New fields" group with new: true
            for k in qcompare.NEW_KEYS:
                m = BY_KEY[k]
                items.append({**_metric_info(k, plan), "group": "p2new", "groupLabel": GROUP_LABEL["p2new"], "better": m.better, "names": qcompare.display_names(k),
                              "definition": m.say, "example": _example(k, t), "stats": ({x: t.stats[k][x] for x in ("min", "p10", "p50", "p90", "max")} if k in t.stats else None),
                              "new": True})
        q = t.latest_quarter()
        examples = []
        for ex in EXAMPLES:
            a = analyze(ex["query"], plan)
            need = max((BY_KEY[k].tier for k in metrics_in(a.root)), key=lambda x: ["basic", "silver", "gold"].index(x)) if a.root else "basic"
            examples.append({**ex, "plan": need, "locked": not allowed(plan, need)})
        _ratios_cache[ck] = {
            "ratios": items, "operators": OPERATORS, "examples": examples, "plan": plan, "aliases": len(qcompare.ALIAS_X if extra else ALIAS),
            "limits": {"chars": MAX_CHARS, "conditions": MAX_CONDITIONS, "rows": BASIC_ROWS if plan == "basic" else None, "export": allowed(plan, "silver")},
            "recentResults": {"available": q is not None, "quarterEnd": q, "companies": sum(1 for x in t.q_end if q is not None and x == q)},
            "total": t.n, "withReport": t.n_full, "defaultColumns": DEFAULT_COLUMNS,
        }
        if extra:
            _ratios_cache[ck]["p2Compare"] = True   # Phase 2 pack 04: the page shows Compare two figures
    return _json(_ratios_cache[ck])


# ------------------------------------------------------------------------------------------------------------------------------ baskets
UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
COUNT_BUDGET = 2.0      # seconds a basket list may spend counting; the rest show their last count, marked stale
_counts: Dict[Any, Any] = {}


class BasketIn(BaseModel):
    name: str = Field(max_length=200)
    query: str = Field(max_length=20000)
    note: Optional[str] = Field(default=None, max_length=300)
    columns: List[str] = Field(default_factory=list, max_length=12)
    sort: Optional[Sort] = None
    recent: bool = False


class BasketPatch(BaseModel):
    name: Optional[str] = Field(default=None, max_length=200)
    query: Optional[str] = Field(default=None, max_length=20000)
    note: Optional[str] = Field(default=None, max_length=300)
    columns: Optional[List[str]] = Field(default=None, max_length=12)
    sort: Optional[Sort] = None
    recent: Optional[bool] = None


class DuplicateIn(BaseModel):
    name: Optional[str] = Field(default=None, max_length=200)


def clean_name(name: str) -> str:
    name = " ".join(name.split())
    if not 1 <= len(name) <= 80:
        raise fail(422, "bad_name", "Give the basket a name of up to 80 characters.")
    return name


def _check_columns(cols: List[str], plan: str, extra: bool = False) -> List[str]:
    out: List[str] = []
    for k in cols:
        if not _known(k, extra):
            raise fail(422, "bad_column", f"We don't have a column called '{k}'.")
        if not allowed(plan, BY_KEY[k].tier):
            raise fail(403, "plan_required", f"The column {BY_KEY[k].label} is part of {part_of(BY_KEY[k].tier)}.", plan=BY_KEY[k].tier)
        if k not in out:
            out.append(k)
    return out


def _check_query(query: str, plan: str, extra: bool = False) -> None:
    a = analyze(query, plan, extra)
    if not a.ok:
        errs = [p.to_dict(a.text) for p in a.problems if p.severity == "error"]
        locked = [e for e in errs if e["code"] == "plan_locked"]
        raise fail(403 if locked and len(locked) == len(errs) else 422, "plan_required" if locked and len(locked) == len(errs) else "invalid_query",
                   (locked[0]["message"] if locked and len(locked) == len(errs) else "This query has problems. Fix them before saving it as a basket."), errors=errs,
                   **({"plan": locked[0]["plan"]} if locked and len(locked) == len(errs) else {}))


def _parse_json(v: Any, default: Any) -> Any:
    if v is None:
        return default
    return json.loads(v) if isinstance(v, str) else v


def _count_one(t: Table, plan: str, query: str, recent: bool, extra: bool = False) -> Dict[str, Any]:
    key = (t.loaded, plan, query, recent, extra)
    if key in _counts:
        return _counts[key]
    a = analyze(query, plan, extra)
    if not a.ok:
        locked = any(p.code == "plan_locked" for p in a.problems)
        out = {"status": "locked" if locked else "invalid", "count": None, "problems": len([p for p in a.problems if p.severity == "error"])}
    else:
        try:
            res = run(t, a.root, recent)
            out = {"status": "ok", "count": len(res.index), "leftOut": len(res.unknown)}
        except ValueError:
            out = {"status": "invalid", "count": None, "problems": 1}
    if len(_counts) > 2000:
        _counts.clear()
    _counts[key] = out
    return out


def _view(r, count: Optional[Dict[str, Any]] = None, stale: bool = False) -> Dict[str, Any]:
    out = {"id": str(r["id"]), "name": r["name"], "query": r["query"], "note": r["note"], "columns": _parse_json(r["columns"], []), "sort": _parse_json(r["sort"], None),
           "recent": r["recent"], "createdAt": r["created_at"].isoformat(), "updatedAt": r["updated_at"].isoformat(),
           "count": r["last_count"], "countedAt": r["counted_at"].isoformat() if r["counted_at"] else None, "status": "ok", "stale": True,
           "converted": _parse_json(r["converted"], None)}   # task #283 PR D: what the one-time conversion from the retired FinLit IQ changed ({on, was, text})
    if count is not None and not stale:
        out.update({"count": count["count"], "status": count["status"], "leftOut": count.get("leftOut"), "stale": False})
    return out


COLS = "id, name, query, note, columns, sort, recent, last_count, counted_at, created_at, updated_at, converted"


async def _owned(conn, ctx: Ctx, basket_id: str):
    if not UUID.match(basket_id):
        raise fail(404, "not_found", "That basket was not found.")
    row = await conn.fetchrow(f"SELECT {COLS} FROM query_baskets WHERE id = $1 AND user_id = $2", basket_id, ctx.user_id)  # nosec B608 - COLS is a fixed constant; every value is a bound parameter
    if not row:
        raise fail(404, "not_found", "That basket was not found.")
    return row


@router.get("/baskets")
async def list_baskets(request: Request, ctx: Ctx = Depends(secure_ctx)):
    t = await _table(request)
    extra = await compare_on(request, ctx)
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch(f"SELECT {COLS} FROM query_baskets WHERE user_id = $1 ORDER BY updated_at DESC", ctx.user_id)  # nosec B608 - COLS is a fixed constant; every value is a bound parameter
        started, out, fresh = time.perf_counter(), [], []
        for r in rows:
            over = time.perf_counter() - started > COUNT_BUDGET
            c = None if over else await asyncio.to_thread(_count_one, t, ctx.plan, r["query"], r["recent"], extra)
            v = _view(r, c, stale=over)
            if c and c["status"] == "ok" and c["count"] != r["last_count"]:
                fresh.append((r["id"], c["count"]))
            out.append(v)
        for bid, n in fresh:
            await conn.execute("UPDATE query_baskets SET last_count = $2, counted_at = now() WHERE id = $1", bid, n)
        await _add_log(conn, ctx, rows, out)
    return _json({"baskets": out, "max": limits_for(ctx.plan)["baskets"], "plan": ctx.plan})


@router.get("/baskets/{basket_id}")
async def get_basket(request: Request, basket_id: str, ctx: Ctx = Depends(secure_ctx)):
    t = await _table(request)
    async with request.app.state.store.pool.acquire() as conn:
        r = await _owned(conn, ctx, basket_id)
    return _json({"basket": _view(r, await asyncio.to_thread(_count_one, t, ctx.plan, r["query"], r["recent"], await compare_on(request, ctx)))})


async def _insert(conn, ctx: Ctx, name: str, query: str, note: Optional[str], columns: List[str], sort: Optional[dict], recent: bool):
    cap = limits_for(ctx.plan)["baskets"]
    async with conn.transaction():
        await conn.execute("SELECT pg_advisory_xact_lock(hashtext($1))", "query_baskets:" + str(ctx.user_id))     # two quick saves cannot pass the limit
        if await conn.fetchval("SELECT count(*) FROM query_baskets WHERE user_id = $1", ctx.user_id) >= cap:
            raise fail(403, "limit", f"Your plan keeps {cap} baskets. Delete one first, or upgrade for more.", max=cap)
        if await conn.fetchval("SELECT 1 FROM query_baskets WHERE user_id = $1 AND lower(name) = lower($2)", ctx.user_id, name):
            raise fail(409, "name_taken", f"You already have a basket called '{name}'. Pick another name.")
        return await conn.fetchrow(
            f"INSERT INTO query_baskets (user_id, name, query, note, columns, sort, recent) VALUES ($1, $2, $3, $4, $5::jsonb, $6::jsonb, $7) RETURNING {COLS}",  # nosec B608 - COLS is a fixed constant; every value is a bound parameter
            ctx.user_id, name, query, note, json.dumps(columns), json.dumps(sort) if sort else None, recent)


@router.post("/baskets")
async def create_basket(request: Request, body: BasketIn, ctx: Ctx = Depends(secure_ctx)):
    name = clean_name(body.name)
    extra = await compare_on(request, ctx)
    _check_query(body.query, ctx.plan, extra)
    cols = _check_columns(body.columns, ctx.plan, extra)
    t = await _table(request)
    async with request.app.state.store.pool.acquire() as conn:
        r = await _insert(conn, ctx, name, body.query, (body.note or "").strip() or None, cols, body.sort.model_dump() if body.sort else None, body.recent)
    return _json({"basket": _view(r, await asyncio.to_thread(_count_one, t, ctx.plan, r["query"], r["recent"], extra))}, 201)


@router.put("/baskets/{basket_id}")
async def update_basket(request: Request, basket_id: str, body: BasketPatch, ctx: Ctx = Depends(secure_ctx)):
    t = await _table(request)
    extra = await compare_on(request, ctx)
    async with request.app.state.store.pool.acquire() as conn:
        cur = await _owned(conn, ctx, basket_id)
        name = clean_name(body.name) if body.name is not None else cur["name"]
        query = body.query if body.query is not None else cur["query"]
        if body.query is not None:
            _check_query(query, ctx.plan, extra)
        cols = _check_columns(body.columns, ctx.plan, extra) if body.columns is not None else _parse_json(cur["columns"], [])
        note = ((body.note or "").strip() or None) if body.note is not None else cur["note"]
        sort = body.sort.model_dump() if body.sort else _parse_json(cur["sort"], None)
        recent = cur["recent"] if body.recent is None else body.recent
        if name.lower() != cur["name"].lower() and await conn.fetchval("SELECT 1 FROM query_baskets WHERE user_id = $1 AND lower(name) = lower($2)", ctx.user_id, name):
            raise fail(409, "name_taken", f"You already have a basket called '{name}'. Pick another name.")
        r = await conn.fetchrow(
            f"UPDATE query_baskets SET name = $3, query = $4, note = $5, columns = $6::jsonb, sort = $7::jsonb, recent = $8, updated_at = now() "  # nosec B608 - COLS is a fixed constant; every value is a bound parameter
            f"WHERE id = $1 AND user_id = $2 RETURNING {COLS}", basket_id, ctx.user_id, name, query, note, json.dumps(cols), json.dumps(sort) if sort else None, recent)
    return _json({"basket": _view(r, await asyncio.to_thread(_count_one, t, ctx.plan, r["query"], r["recent"], extra))})


@router.post("/baskets/{basket_id}/duplicate")
async def duplicate_basket(request: Request, basket_id: str, body: DuplicateIn, ctx: Ctx = Depends(secure_ctx)):
    t = await _table(request)
    async with request.app.state.store.pool.acquire() as conn:
        cur = await _owned(conn, ctx, basket_id)
        names = {r["lower"] for r in await conn.fetch("SELECT lower(name) FROM query_baskets WHERE user_id = $1", ctx.user_id)}
        if body.name:
            name = clean_name(body.name)
        else:
            base, n = f"Copy of {cur['name']}"[:76], 1
            name = base
            while name.lower() in names:
                n += 1
                name = f"{base} ({n})"
        r = await _insert(conn, ctx, name, cur["query"], cur["note"], _parse_json(cur["columns"], []), _parse_json(cur["sort"], None), cur["recent"])
    return _json({"basket": _view(r, await asyncio.to_thread(_count_one, t, ctx.plan, r["query"], r["recent"], await compare_on(request, ctx)))}, 201)


@router.delete("/baskets/{basket_id}")
async def delete_basket(request: Request, basket_id: str, ctx: Ctx = Depends(secure_ctx)):
    if not UUID.match(basket_id):
        raise fail(404, "not_found", "That basket was not found.")
    async with request.app.state.store.pool.acquire() as conn:
        done = await conn.execute("DELETE FROM query_baskets WHERE id = $1 AND user_id = $2", basket_id, ctx.user_id)
    if done.endswith(" 0"):
        raise fail(404, "not_found", "That basket was not found.")
    return {"status": "deleted"}


# ------------------------------------------------------------------------------------------------------------------------------ change log and alerts
# Task #621 part F (pack 02): additions only, under this router's own basket routes (the pack's contract wrote /api/baskets; the site's baskets live under
# /api/screener/baskets, so the new routes sit beside them). Every route is the member's own basket (_owned), so the plan gate is the saved-basket gate.
# The job that writes the log: finlit/screener/basket_log.py (docs/JOBS.md, basket-changes).
LOG_RUNS = 20            # runs (closes) a page of the Changes tab shows
DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


async def _add_log(conn, ctx: Ctx, rows: List[Any], out: List[Dict[str, Any]]) -> None:
    """Each basket's newest logged run (the change chip), its changes not seen yet and whether its alert is on."""
    ids = [r["id"] for r in rows]
    if not ids:
        return
    last = {r["basket_id"]: r for r in await conn.fetch(
        "SELECT DISTINCT ON (basket_id) basket_id, trade_date, kind, count, joined, left_n FROM basket_runs WHERE basket_id = ANY($1::uuid[]) "
        "ORDER BY basket_id, trade_date DESC", ids)}
    unseen: Dict[Any, Dict[str, int]] = {}      # task #616 (pack 12): split into joined and left, for the dashboard's "1 joined · 2 left since you last looked"
    for r in await conn.fetch(
            "SELECT c.basket_id, c.kind, count(*) AS n FROM basket_changes c LEFT JOIN basket_seen s ON s.basket_id = c.basket_id AND s.user_id = $2 "
            "WHERE c.basket_id = ANY($1::uuid[]) AND (s.seen_at IS NULL OR c.created_at > s.seen_at) GROUP BY c.basket_id, c.kind", ids, ctx.user_id):
        unseen.setdefault(r["basket_id"], {})[r["kind"]] = int(r["n"])
    alerts = {r["basket_id"]: r for r in await conn.fetch("SELECT basket_id, on_change, size_delta, drift_pts FROM basket_alerts WHERE basket_id = ANY($1::uuid[])", ids)}
    for r, v in zip(rows, out):
        lr = last.get(r["id"])
        v["lastRun"] = ({"d": lr["trade_date"].isoformat(), "kind": lr["kind"], "count": lr["count"], "joined": lr["joined"], "left": lr["left_n"],
                         "chip": bl.chip_text(lr["joined"], lr["left_n"], lr["trade_date"]) if lr["kind"] == "run" else None} if lr else None)
        u = unseen.get(r["id"], {})
        v["unseen_changes"] = sum(u.values())
        v["unseen_joined"], v["unseen_left"] = u.get("joined", 0), u.get("left", 0)
        a = alerts.get(r["id"])
        v["alertOn"] = bool(a and (a["on_change"] or a["size_delta"] is not None or a["drift_pts"] is not None))


@router.get("/baskets/{basket_id}/changes")
async def basket_changes(request: Request, basket_id: str, before: Optional[str] = None, limit_: int = Query(LOG_RUNS, alias="limit", ge=1, le=60),
                         ctx: Ctx = Depends(secure_ctx)):
    """The Changes tab: each logged run after a close (newest first) with the companies that joined and left at it, each left company with the rules it
    crossed and today's value. `before` (a date) pages back. `changes` is the same list flat, in the shape of the pack's contract."""
    bd = None
    if before is not None:
        try:
            bd = date.fromisoformat(before) if DAY_RE.match(before) else None
        except ValueError:
            bd = None
        if bd is None:
            raise fail(422, "bad_date", "Give the date as YYYY-MM-DD.")
    async with request.app.state.store.pool.acquire() as conn:
        b = await _owned(conn, ctx, basket_id)
        runs = await conn.fetch("SELECT trade_date, kind, count, joined, left_n FROM basket_runs WHERE basket_id = $1 AND ($2::date IS NULL OR trade_date < $2::date) "
                                "ORDER BY trade_date DESC LIMIT $3", b["id"], bd, limit_ + 1)
        more = len(runs) > limit_
        runs = runs[:limit_]
        days = [r["trade_date"] for r in runs]
        rows = await conn.fetch("SELECT trade_date, kind, symbol, isin, name, rules FROM basket_changes WHERE basket_id = $1 AND trade_date = ANY($2::date[]) "
                                "ORDER BY trade_date DESC, kind, name", b["id"], days) if days else []
        seen = await conn.fetchval("SELECT seen_at FROM basket_seen WHERE basket_id = $1 AND user_id = $2", b["id"], ctx.user_id)
        first = await conn.fetchrow("SELECT trade_date, count FROM basket_runs WHERE basket_id = $1 AND kind IN ('start', 'run', 'rules') ORDER BY trade_date LIMIT 1", b["id"])
    flat = []
    by_day: Dict[Any, Dict[str, List[dict]]] = {}
    for r in rows:
        rules = _parse_json(r["rules"], [])
        item = {"d": r["trade_date"].isoformat(), "kind": r["kind"], "isin": r["isin"], "symbol": r["symbol"], "name": r["name"],
                "rules": [{"text": x.get("text", "")} for x in rules if isinstance(x, dict)]}
        flat.append(item)
        by_day.setdefault(r["trade_date"], {"joined": [], "left": []})[r["kind"]].append(item)
    out_runs = [{"d": r["trade_date"].isoformat(), "kind": r["kind"], "count": r["count"], "joinedN": r["joined"], "leftN": r["left_n"],
                 "joined": by_day.get(r["trade_date"], {}).get("joined", []), "left": by_day.get(r["trade_date"], {}).get("left", [])} for r in runs]
    return _json({"runs": out_runs, "changes": flat, "more": more, "next": days[-1].isoformat() if more and days else None,
                  "savedOn": b["created_at"].isoformat(), "start": ({"d": first["trade_date"].isoformat(), "count": first["count"]} if first else None),
                  "seenAt": seen.isoformat() if seen else None, "keepMonths": 12})


@router.post("/baskets/{basket_id}/seen")
async def basket_seen(request: Request, basket_id: str, ctx: Ctx = Depends(secure_ctx)):
    """The member opened the Changes tab: its changes so far no longer count as unseen."""
    async with request.app.state.store.pool.acquire() as conn:
        b = await _owned(conn, ctx, basket_id)
        await conn.execute("INSERT INTO basket_seen (basket_id, user_id, seen_at) VALUES ($1, $2, now()) ON CONFLICT (basket_id, user_id) DO UPDATE SET seen_at = now()",
                           b["id"], ctx.user_id)
    return _json({"status": "ok", "unseen_changes": 0})


class BasketAlertIn(BaseModel):
    on_change: bool
    where_to: Literal["bell_email", "bell"] = "bell_email"
    size_delta: Optional[int] = Field(default=None, ge=1, le=10000)
    drift_pts: Optional[float] = Field(default=None, gt=0, le=100)


async def _alert_room(conn, ctx: Ctx, basket_id: Any) -> Dict[str, int]:
    """The plan's alert allowance as the Alerts page counts it (alerts not finished) plus Sector Pulse groups and the other baskets' alerts."""
    from .. import alertengine as eng
    from ..sector_alerts import groups_alerted
    cap = eng.ALERT_LIMITS[ctx.plan]
    alerts_n = int(await conn.fetchval("SELECT count(*) FROM alerts WHERE user_id = $1 AND status <> 'done'", ctx.user_id))
    sector_n = groups_alerted(await conn.fetchval("SELECT prefs FROM user_state WHERE user_id = $1", ctx.user_id))
    other = await bl.alert_slots_used(conn, ctx.user_id, basket_id)
    return {"limit": cap, "used": alerts_n + sector_n + other}


def _alert_view(a: Any, room: Dict[str, int]) -> Dict[str, Any]:
    from .. import mailpolicy
    return {"on_change": bool(a["on_change"]) if a else False, "where_to": a["where_to"] if a else "bell_email",
            "size_delta": a["size_delta"] if a else None, "drift_pts": float(a["drift_pts"]) if a and a["drift_pts"] is not None else None,
            "last_sent": a["last_sent"].isoformat() if a and a["last_sent"] else None, "limit": room["limit"], "used": room["used"],
            "emails": mailpolicy.ALERT_EMAILS}


@router.get("/baskets/{basket_id}/alerts")
async def get_basket_alert(request: Request, basket_id: str, ctx: Ctx = Depends(secure_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        b = await _owned(conn, ctx, basket_id)
        a = await conn.fetchrow("SELECT * FROM basket_alerts WHERE basket_id = $1", b["id"])
        room = await _alert_room(conn, ctx, b["id"])
    return _json(_alert_view(a, room))


@router.put("/baskets/{basket_id}/alerts")
async def put_basket_alert(request: Request, basket_id: str, body: BasketAlertIn, ctx: Ctx = Depends(secure_ctx)):
    """Switch the basket's alert on or off. On counts as one of the plan's alerts: with none left, 409 {"reason": "allowance_used"}. The allowance is
    "alerts at a time" (alertengine.ALERT_LIMITS), so it frees when an alert is removed rather than on a date: `resets` is null."""
    await limit(request, "alertw", ctx.user_id, 60, 600)
    on = body.on_change or body.size_delta is not None or body.drift_pts is not None
    async with request.app.state.store.pool.acquire() as conn:
        b = await _owned(conn, ctx, basket_id)
        async with conn.transaction():
            await conn.execute("SELECT pg_advisory_xact_lock(hashtext($1))", "alerts:" + str(ctx.user_id))     # two quick switches cannot pass the allowance
            cur = await conn.fetchrow("SELECT * FROM basket_alerts WHERE basket_id = $1", b["id"])
            room = await _alert_room(conn, ctx, b["id"])
            if on and room["used"] >= room["limit"]:
                raise fail(409, "allowance_used", f"Your plan includes {room['limit']} alerts at a time, and they are all in use. Remove one on the Alerts page first.",
                           reason="allowance_used", resets=None, limit=room["limit"], used=room["used"])
            drift_reset = cur is None or body.drift_pts is None or cur["drift_pts"] is None
            a = await conn.fetchrow(
                "INSERT INTO basket_alerts (basket_id, user_id, on_change, where_to, size_delta, drift_pts) VALUES ($1, $2, $3, $4, $5, $6) "
                "ON CONFLICT (basket_id) DO UPDATE SET on_change = $3, where_to = $4, size_delta = $5, drift_pts = $6, updated_at = now(), "
                "drift_from = CASE WHEN $7 THEN NULL ELSE basket_alerts.drift_from END, drift_base = CASE WHEN $7 THEN NULL ELSE basket_alerts.drift_base END "
                "RETURNING *", b["id"], ctx.user_id, body.on_change, body.where_to, body.size_delta, body.drift_pts, drift_reset)
    return _json(_alert_view(a, {"limit": room["limit"], "used": room["used"] + (1 if on else 0)}))
