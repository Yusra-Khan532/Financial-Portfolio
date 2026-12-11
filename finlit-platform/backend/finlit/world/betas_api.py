"""The factor statistics' read route (Global Desk Part 14a, docs/WORLD.md D65-D68, task #590), for the parts that show them later (17 and 18).

Behind the world_desk switch, like Part 9's desk routes (members get 403 desk_closed until the owner turns the switch on; administrators always see
them), cached in Redis for 10 minutes under the newest snapshot's id (a new snapshot is a new key):
    GET /api/world/betas                       the newest complete snapshot: its id, as-of date and scope, the factors (label, unit, source, session
                                               and publication lag, rhythm), the windows, the method, the sectors held and the counts
    GET /api/world/betas?entity=sector:<code>  one sector's figures from the newest complete snapshot that holds it
    GET /api/world/betas?entity=stock:<SYMBOL> one company's figures, the same way (a reduced snapshot holds only the 100 largest companies, so an
                                               older full snapshot answers for the rest, with its own date)
        optional &factor=<key> and &window=250|750
Every figure carries its sample period (first and last session), N, the snapshot it comes from and its as-of date; a figure with too few sessions
is "N too small" with its N and the number needed, never a number. The words describe past co-movement: never a forecast, never a cause.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional

from .. import jsonx
from fastapi import APIRouter, Request, Response

from ..auth.routes import fail
from ..auth.service import current
from . import flags
from .api import desk_on
from .offload import factors as F

router = APIRouter(prefix="/api/world")

CACHE_SECONDS = 600
HEADERS = {"Cache-Control": "private, max-age=60", "Vary": "Cookie"}
CLOSED = "The Global Desk is being prepared and is not open to members yet."
ENTITY = re.compile(r"^(sector):([a-z0-9_]{1,40})$|^(stock):([A-Z0-9][A-Z0-9&._-]{0,24})$")
CAPTION = "Past co-movement, not a forecast. Computed by FinLit."
DISCLAIMER = ("These figures describe how a sector's or a company's daily price moved together with a world series over the sample shown. They "
              "are not a forecast and do not say that one moves the other; the pattern can change. Information only, not investment advice.")
METHOD = (
    "Each figure compares the sector's or company's move over each Indian session with the world series' move over the same session: a series "
    "that closes after India (New York, London, the Federal Reserve's and EIA's daily figures) is taken from the day before, one that closes before "
    "India's close (Tokyo, Hong Kong, the FBIL rupee rate) from the same day; a session in which the series did not move (a holiday there) is left out.",
    "Beta is the slope of the sector's or company's move on the series' move (per cent per unit shown). Its standard error is Newey-West's, which "
    "allows for moves that run on for a few sessions; t is beta divided by it; R squared is the share of the sector's or company's day-to-day "
    "variation that went with the series.",
    "Sign stability: the sessions are cut into five equal blocks and the beta of each block is worked out; it is the share of blocks whose beta had "
    "the same sign as the whole window's.",
    "Only figures published by the snapshot's as-of date are used: each series counts from the day its publisher had released it.",
    "Sectors are FinLit's 35 sectors, each the equal-weighted average of its companies among the 1,000 largest by market value; a company's "
    "move of more than 35 log points in a session (a rise of about 42% or a fall of about 30%) is taken as a split or bonus and left out.",
)
NEEDED = "at least {need} needed for the {w}-session window"
# Part 16 (D106): company-level statistics wait for the owner's world_company_stats switch; sector figures do not.
HELD = ("Company-level statistics are not released yet: FinLit shows them once the FinLit team has checked them (the world_company_stats "
        "switch). Sector figures are shown.")


def _fmt_day(d: Optional[date]) -> str:
    return f"{d.day} {d:%b %Y}" if d else "—"


def _num(x: float, nd: int = 2) -> str:
    return f"{x:.{nd}f}"


def describe(r: Dict[str, Any], name: str) -> str:
    """One plain line for a figure, with its sample. Describes; never a cause, never a forecast."""
    f = F.FACTORS[r["factor"]]
    span = f"{r['n']} sessions from {_fmt_day(r['sample_start'])} to {_fmt_day(r['sample_end'])}" if r["n"] else "no session with both moves"
    if r["status"] != "ok":
        return f"N too small: {span}; {NEEDED.format(need=F.MIN_N[r['win']], w=r['win'])}."
    stab = (f"; the sign held in {round(r['sign_stability'] * r['sub_windows'])} of {r['sub_windows']} blocks"
            if r["sign_stability"] is not None and r["sub_windows"] else "")
    return (f"Over {span}, {name} moved on average {_num(r['beta'])}% with each {f.unit} on the same sessions "
            f"(standard error {_num(r['nw_se'])}, t {_num(r['t_stat'], 1)}, R squared {_num(r['r2'])}{stab}).")


def row_json(r: Dict[str, Any], name: str) -> Dict[str, Any]:
    f = F.FACTORS[r["factor"]]
    return {"factor": r["factor"], "label": f.label, "unit": f"% per {f.unit}", "window": r["win"], "status": r["status"],
            "beta": r["beta"], "nwSe": r["nw_se"], "t": r["t_stat"], "r2": r["r2"], "signStability": r["sign_stability"],
            "subWindows": r["sub_windows"], "nwLag": r["nw_lag"], "n": r["n"], "nNeeded": F.MIN_N[r["win"]],
            "sampleStart": r["sample_start"].isoformat() if r["sample_start"] else None,
            "sampleEnd": r["sample_end"].isoformat() if r["sample_end"] else None, "line": describe(r, name)}


async def _gate(request: Request) -> None:
    """Members see the figures once the world_desk switch is on; administrators always."""
    if await desk_on(request.app.state.store):
        return
    try:
        if (await current(request)).role == "admin":
            return
    except Exception:   # nosec B110 - an unreadable session is a visitor
        pass
    raise fail(403, "desk_closed", CLOSED)


def _snap_json(s: Dict[str, Any]) -> Dict[str, Any]:
    fm = s["factors"] if isinstance(s["factors"], dict) else jsonx.loads(s["factors"])
    return {"snapshotId": s["snapshot_id"], "asOf": s["as_of"].isoformat(), "scope": s["scope"], "methodVersion": s["method_version"],
            "computedAt": s["completed_at"].isoformat() if s["completed_at"] else None, "sectors": s["sectors"], "stocks": s["stocks"],
            "factors": [{"key": k, "label": F.FACTORS[k].label, "unit": f"% per {F.FACTORS[k].unit}", "source": (fm.get(k) or {}).get("source"),
                         "sessionLag": F.FACTORS[k].lag, "publicationLagDays": F.FACTORS[k].pub_lag, "rhythm": F.FACTORS[k].rhythm,
                         "observations": (fm.get(k) or {}).get("observations"), "first": (fm.get(k) or {}).get("first"),
                         "last": (fm.get(k) or {}).get("last")} for k in F.FACTORS]}


NEWEST = "SELECT * FROM factor_beta_snapshots WHERE status = 'complete' ORDER BY as_of DESC, completed_at DESC LIMIT 1"


async def overview(conn) -> Dict[str, Any]:
    s = await conn.fetchrow(NEWEST)
    base = {"windows": list(F.WINDOWS), "minN": {str(k): v for k, v in F.MIN_N.items()}, "method": list(METHOD), "caption": CAPTION,
            "disclaimer": DISCLAIMER}
    if s is None:
        return {"snapshot": None, "why": "No statistics yet: the first snapshot is computed on a weekday night (the impact-stats job).", **base}
    secs = [{"code": r["entity"], "name": r["name"] or r["entity"]} for r in await conn.fetch(
        "SELECT DISTINCT b.entity, sm.name FROM factor_betas b LEFT JOIN sector_master sm ON sm.sector_code = b.entity "
        "WHERE b.snapshot_id = $1 AND b.entity_type = 'sector' ORDER BY b.entity", s["snapshot_id"])]
    return {"snapshot": _snap_json(dict(s)), "sectorsHeld": secs, **base}


async def entity_view(conn, etype: str, entity: str, factor: Optional[str], window: Optional[int]) -> Dict[str, Any]:
    s = await conn.fetchrow("SELECT s.* FROM factor_beta_snapshots s WHERE s.status = 'complete' AND EXISTS (SELECT 1 FROM factor_betas b WHERE "
                            "b.snapshot_id = s.snapshot_id AND b.entity_type = $1 AND b.entity = $2) ORDER BY s.as_of DESC, s.completed_at DESC LIMIT 1",
                            etype, entity)
    name = entity
    if etype == "sector":
        name = await conn.fetchval("SELECT name FROM sector_master WHERE sector_code = $1", entity) or entity
    base = {"entity": {"type": etype, "code": entity, "name": name}, "caption": CAPTION, "disclaimer": DISCLAIMER, "method": list(METHOD)}
    if s is None:
        why = ("No snapshot holds this sector yet." if etype == "sector" else
               "No snapshot holds this company: the statistics cover the 35 sectors and the 500 largest companies by market value.")
        return {**base, "snapshot": None, "rows": [], "why": why}
    rows: List[Dict[str, Any]] = [dict(r) for r in await conn.fetch(
        "SELECT * FROM factor_betas WHERE snapshot_id = $1 AND entity_type = $2 AND entity = $3 AND ($4::text IS NULL OR factor = $4) "
        "AND ($5::int IS NULL OR win = $5) ORDER BY win, factor", s["snapshot_id"], etype, entity, factor, window)]
    order = {k: i for i, k in enumerate(F.FACTORS)}
    rows.sort(key=lambda r: (r["win"], order.get(r["factor"], 99)))
    return {**base, "snapshot": _snap_json(dict(s)), "rows": [row_json(r, name) for r in rows]}


@router.get("/betas")
async def betas(request: Request, entity: str = "", factor: str = "", window: int = 0) -> Response:
    await _gate(request)
    m = ENTITY.match(entity) if entity else None
    if entity and not m:
        raise fail(400, "bad_entity", "entity is sector:<code> or stock:<SYMBOL>.")
    if factor and factor not in F.FACTORS:
        raise fail(400, "bad_factor", "No such factor.")
    if window and window not in F.WINDOWS:
        raise fail(400, "bad_window", "window is 250 or 750.")
    etype, code = ((m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))) if m else ("", "")
    if etype == "stock" and not await flags.company_stats_shown(request):   # Part 16: before the shared cache, which may hold an admin's copy
        body = {"entity": {"type": etype, "code": code, "name": code}, "caption": CAPTION, "disclaimer": DISCLAIMER, "method": list(METHOD),
                "snapshot": None, "rows": [], "why": HELD, "companyStats": {"shown": False, "why": HELD}}
        return Response(content=jsonx.dumps(body), media_type="application/json", headers=HEADERS)
    store = request.app.state.store
    async with store.pool.acquire() as conn:
        newest = await conn.fetchval("SELECT snapshot_id FROM factor_beta_snapshots WHERE status = 'complete' ORDER BY as_of DESC, completed_at DESC LIMIT 1")
        key = f"world:betas:v1:{newest or 'none'}:{entity}:{factor}:{window}"
        try:
            raw = await store.redis.get(key)
        except Exception:
            raw = None
        if raw:
            return Response(content=raw, media_type="application/json", headers=HEADERS)
        if m:
            body = await entity_view(conn, etype, code, factor or None, window or None)
        else:
            body = await overview(conn)
    raw = jsonx.dumps(body)
    try:
        await store.redis.set(key, raw, ex=CACHE_SECONDS)
    except Exception:   # nosec B110 - the cache is a convenience
        pass
    return Response(content=raw, media_type="application/json", headers=HEADERS)
