"""Global links' routes (Global Desk Part 18, docs/WORLD.md D113-D116, task #647). The assembly: finlit/world/links.py.

    GET /api/world/links/stock/{SYMBOL}   a company: the drivers that reach it (channel rules on its NSE sector, industry and basic industry; its
                                          own disclosed figures; Part 9's notes on it), the desk's stories of the last 7 days that name it or
                                          reach it, each with how; its disclosed figures; Part 17's heat and Part 14's sector statistics (Gold
                                          tier); company statistics (Platinum, behind the world_company_stats switch). Each part beyond the
                                          sector part is taken out for a plan that does not open it, and the answer says so (links.trim).
    GET /api/world/links/sector/{slug}    a Sector Pulse group (?show=sectors for NSE's 22 sectors), Gold tier like Sector Pulse (403 plan_required)
    GET /api/world/links/fund/{code}      a mutual fund scheme by its code, rolled up through its latest monthly portfolio; the Mutual Fund + ETF,
                                          Combined, Gold and Platinum plans (403 plan_required with plan "mfetf")
    GET /api/world/links/etf/{SYMBOL}     an ETF, the same way through its ISIN

Gated like every Global Desk route first (D71): 403 desk_closed while the world_desk switch is off, administrators always (their answer is
never stored by a browser). The routes the plan named (/api/stocks/{SYM}/global and the like) live under /api/world/* with the desk's other
routes (D114). Each view is computed on request and kept in Redis for CACHE_S under the tag job's, the clusterer's, the exposure review's and the
v2 cards' generations, the newest factor and analog snapshots, and the hour; it is computed once for every reader and only cut per reader.
Unknown names answer 404. No job and no table.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional, Set

from fastapi import APIRouter, Request, Response

from .. import jsonx
from ..auth.routes import fail
from ..auth.service import current
from . import cluster
from . import exposure as X
from . import flags
from . import impact as I
from . import impact_v2 as V
from . import links as L
from . import sector_heat as H
from .analogs_api import analog_line
from .api import desk_gate
from .betas_api import HELD, describe
from .channels_api import lib
from .exposure_api import GEN_KEY as EXPOSURE_GEN
from .offload import analogs as A
from .wording import check as wording_check

router = APIRouter(prefix="/api/world")

CACHE_S = 300
KEY = "world:links:v1"
HOURS = 168
BETA_WINDOW = 250
ANALOG_HORIZON = 5
DIRECT_MAX = 20
_MISSING = {"missing": True}


def clock() -> datetime:
    """The routes' time (the 7-day window moves with it); the tests set it."""
    return datetime.now(timezone.utc)


async def _ctx(request: Request) -> Any:
    try:
        return await current(request)
    except Exception:   # an unreadable session is a visitor
        return None


def _headers(who: str) -> Dict[str, str]:
    return {"Cache-Control": "private, max-age=60" if who == "everyone" else "private, no-store", "Vary": "Cookie"}


async def _gen(store) -> str:
    parts = []
    for k in (I.GEN_KEY, cluster.GEN_KEY, EXPOSURE_GEN, V.GEN_KEY):
        try:
            parts.append(str(int(await store.redis.get(k) or 0)))
        except Exception:
            parts.append("0")
    try:
        async with store.pool.acquire() as conn:
            fs = await conn.fetchval("SELECT snapshot_id FROM factor_beta_snapshots WHERE status = 'complete' ORDER BY as_of DESC, completed_at DESC LIMIT 1")
            an = await conn.fetchval("SELECT snapshot_id FROM analog_snapshots WHERE status = 'complete' ORDER BY as_of DESC, completed_at DESC LIMIT 1")
    except Exception:
        fs = an = None
    return ".".join(parts) + f":{fs or 'none'}:{an or 'none'}"


async def cached_view(request: Request, kind: str, key: str, now: datetime, build: Callable[[], Awaitable[Optional[Dict[str, Any]]]]) -> Optional[Dict[str, Any]]:
    """The full view from Redis, or built and kept for CACHE_S. A name FinLit does not know is kept too (as missing), so a bad address costs one
    build an hour."""
    store = request.app.state.store
    rkey = f"{KEY}:{await _gen(store)}:{kind}:{key}:{now:%Y%m%d%H}"
    try:
        cached = await store.redis.get(rkey)
    except Exception:
        cached = None
    if cached:
        v = jsonx.loads(cached)
        return None if v == _MISSING else v
    view = await build()
    for s in L.lines(view or {}):
        if wording_check(s, "sector_heat"):     # FinLit's own lines are fixed and tested; this only reports a slip (Part 16: the one checker)
            I.log.warning("world links: a line breaks the desk's wording rules: %s", s[:80])
    try:
        await store.redis.set(rkey, jsonx.dumps(view if view is not None else _MISSING), ex=CACHE_S)
    except Exception:   # nosec B110 - the copy is a convenience
        pass
    return view


async def _heat(request: Request, now: datetime) -> Optional[Dict[str, Any]]:
    """Part 17's 7-day map from its own shared copy; None (no heat, no active driver) when it cannot be built."""
    from . import sector_heat_api as HA
    try:
        return await HA.cached_heat(request, L.WINDOW, now)
    except Exception:
        I.log.warning("world links: the 7-day sector heat could not be built", exc_info=True)
        return None


async def _cards(conn, ids: List[int]) -> Dict[int, Dict[str, Any]]:
    """Part 15: the newest v2 card of each story, as readers get it (published or approved only; impact_v2.reader_view)."""
    if not ids:
        return {}
    out: Dict[int, Dict[str, Any]] = {}
    try:
        rows = await conn.fetch("SELECT DISTINCT ON (story_id) id, story_id, status, output, reviewed_at, created_at, provider FROM impact_cards "
                                "WHERE story_id = ANY($1::bigint[]) ORDER BY story_id, created_at DESC, id DESC", ids)
    except Exception:   # before Part 15's table: no card lines
        return {}
    for r in rows:
        v = V.reader_view(dict(r))
        if v and v.get("state") == "card":
            out[int(r["story_id"])] = v
    return out


# ------------------------------------------------------------------------------------------------ Part 14's figures
async def _finlit_sector(conn, symbol: str) -> Optional[Dict[str, str]]:
    r = await conn.fetchrow("SELECT sm.sector_code, sm.name FROM company_sector_mapping csm JOIN sector_master sm ON sm.id = csm.sector_id "
                            "WHERE csm.symbol = $1 AND csm.is_primary AND csm.effective_to IS NULL LIMIT 1", symbol)
    return {"code": r["sector_code"], "name": r["name"]} if r else None


def _factors(drivers: List[Dict[str, Any]]) -> Dict[str, str]:
    """factor -> the first driver (library order) that reads it."""
    out: Dict[str, str] = {}
    for d in drivers:
        f = H.DRIVER_FACTOR.get(d["code"])
        if f and f not in out:
            out[f] = d["code"]
    return out


async def sector_stats(conn, sector: Optional[Dict[str, str]], drivers: List[Dict[str, Any]]) -> Dict[str, Any]:
    """14a co-movement and 14b analogs of the FinLit sector, for the factors of the drivers that reach the page (250 sessions; 5 sessions after)."""
    if not sector:
        return {"code": None, "name": None, "rows": [], "analogs": [],
                "why": "No FinLit sector holds this company or group yet, so FinLit's sector statistics cannot be read for it."}
    facs = _factors(drivers)
    if not facs:
        return {**sector, "rows": [], "analogs": [], "why": "None of the drivers that reach it has a market series in FinLit's factor statistics."}
    snap = await conn.fetchrow("SELECT snapshot_id, as_of FROM factor_beta_snapshots WHERE status = 'complete' ORDER BY as_of DESC, completed_at DESC LIMIT 1")
    rows = []
    if snap:
        for r in await conn.fetch("SELECT * FROM factor_betas WHERE snapshot_id = $1 AND entity_type = 'sector' AND entity = $2 AND win = $3 "
                                  "AND factor = ANY($4::text[]) ORDER BY factor", snap["snapshot_id"], sector["code"], BETA_WINDOW, list(facs)):
            r = dict(r)
            rows.append({"driver": facs[r["factor"]], "factor": r["factor"], "status": r["status"], "line": describe(r, sector["name"])})
    trig = [k for k, t in A.TRIGGERS.items() if t.factor in facs]
    an = await conn.fetchrow("SELECT snapshot_id, as_of FROM analog_snapshots WHERE status = 'complete' ORDER BY as_of DESC, completed_at DESC LIMIT 1")
    analogs = []
    if an and trig:
        for r in await conn.fetch("SELECT * FROM analog_stats WHERE snapshot_id = $1 AND entity_type = 'sector' AND entity = $2 AND horizon = $3 "
                                  "AND trigger = ANY($4::text[]) ORDER BY trigger", an["snapshot_id"], sector["code"], ANALOG_HORIZON, trig):
            r = dict(r)
            analogs.append({"driver": facs.get(A.TRIGGERS[r["trigger"]].factor), "trigger": r["trigger"], "status": r["status"],
                            "line": analog_line(r, sector["name"])})
    why = None
    if not rows and not analogs:
        why = ("No statistics yet: the first snapshot is computed on a weekday night (the impact-stats job)." if not snap and not an else
               "FinLit's newest snapshots hold no figure of this sector for these drivers' series.")
    return {**sector, "rows": rows, "analogs": analogs, "why": why, "asOf": snap["as_of"].isoformat() if snap else None}


async def company_stats(conn, symbol: str, name: str, drivers: List[Dict[str, Any]]) -> Dict[str, Any]:
    """14a co-movement of the company's own price, and the company's own events of 14b's event studies (Platinum; flags.company_stats_shown)."""
    facs = _factors(drivers)
    snap = await conn.fetchrow("SELECT snapshot_id FROM factor_beta_snapshots WHERE status = 'complete' ORDER BY as_of DESC, completed_at DESC LIMIT 1")
    rows = []
    if snap and facs:
        for r in await conn.fetch("SELECT * FROM factor_betas WHERE snapshot_id = $1 AND entity_type = 'stock' AND entity = $2 AND win = $3 "
                                  "AND factor = ANY($4::text[]) ORDER BY factor", snap["snapshot_id"], symbol, BETA_WINDOW, list(facs)):
            r = dict(r)
            rows.append({"driver": facs[r["factor"]], "factor": r["factor"], "status": r["status"], "line": describe(r, name)})
    events = []
    an = await conn.fetchrow("SELECT snapshot_id FROM analog_snapshots WHERE status = 'complete' ORDER BY as_of DESC, completed_at DESC LIMIT 1")
    if an:
        for r in await conn.fetch("SELECT event_kind, day0, car_0_5, status FROM event_study_events WHERE snapshot_id = $1 AND entity_type = 'stock' "
                                  "AND entity = $2 ORDER BY day0 DESC LIMIT 6", an["snapshot_id"], symbol):
            k = A.EVENT_KINDS.get(r["event_kind"])
            if not k:
                continue
            day = f"{r['day0'].day} {r['day0']:%b %Y}" if r["day0"] else "a date not held"
            if r["car_0_5"] is None:
                line = f"{k.singular[:1].upper() + k.singular[1:]} on {day}: no figure ({r['status']})."
            else:
                line = (f"{k.singular[:1].upper() + k.singular[1:]} on {day}: {name}'s return less beta times the Nifty 500's, over day 0 and the 5 "
                        f"sessions after it, was {float(r['car_0_5']):+.2f}%.")
            events.append({"kind": r["event_kind"], "day0": r["day0"].isoformat() if r["day0"] else None, "line": line})
    why = None if (rows or events) else ("No snapshot holds this company: the statistics cover the 35 sectors and the 500 largest companies by "
                                         "market value." if snap else "No statistics yet: the first snapshot is computed on a weekday night.")
    return {"rows": rows, "events": events, "why": why}


# ------------------------------------------------------------------------------------------------ builds
async def build_stock(request: Request, symbol: str, now: datetime) -> Optional[Dict[str, Any]]:
    from . import stories_view
    store = request.app.state.store
    library = await lib(request)
    heat = await _heat(request, now)
    async with store.pool.acquire() as conn:
        name = await X.company_known(conn, symbol)
        if name is None:
            return None
        cls = await X.classification(conn, symbol)
        facts = [dict(r) for r in await conn.fetch(
            "SELECT * FROM company_exposure WHERE symbol = $1 AND status = 'verified' ORDER BY type, metric, fy DESC", symbol)]
        defaults = [dict(r) for r in await conn.fetch("SELECT * FROM company_exposure WHERE status = 'default'")]
        ids = [int(r["id"]) for r in await conn.fetch(
            "SELECT id FROM news_stories WHERE status IN ('open', 'closed') AND last_seen >= $1 AND $2 = ANY(entities) "
            "ORDER BY last_seen DESC, id DESC LIMIT $3", now - timedelta(hours=HOURS), f"co:{symbol}", DIRECT_MAX)]
        direct = await stories_view.collect(conn, now, cap=DIRECT_MAX, hours=HOURS, ids=ids) if ids else []
        for s in direct:
            s["href"] = f"/world/story/{int(s['id'])}"
        chosen, _ex = X.resolve_defaults(defaults, sector=cls["sector"], industry=cls["industry"], basic=cls["basic_industry"], excluded=X.excluded_names())
        have = {(f["type"], f["metric"]) for f in facts}
        newest: Dict[Any, Dict[str, Any]] = {}
        for f in facts:                     # the newest year of each figure (the exposure page keeps every year)
            newest.setdefault((f["type"], f["metric"]), f)
        view = L.assemble_stock(symbol, name, cls, library, heat, direct, [X.public_fact(f) for f in newest.values()],
                                [X.public_default(d) | {"companyFigure": (k in have)} for k, d in sorted(chosen.items())], now)
        await _finish(conn, view, symbol)
        sec = await _finlit_sector(conn, symbol)
        view["stats"] = {"caption": L.STATS_CAPTION, "sector": await sector_stats(conn, sec, view["drivers"]),
                         "company": await company_stats(conn, symbol, name, view["drivers"])}
    return view


async def _finish(conn, view: Dict[str, Any], symbol: Optional[str]) -> None:
    cards = await _cards(conn, [int(s["id"]) for s in view.get("stories") or ()])
    L.attach_cards(view, cards, L.node_names(L.view_codes(view)), symbol)


def board(show: Optional[str]) -> Optional[Dict[str, Any]]:
    """Sector Pulse's board of the live release (the Industries view, or the Sectors view with show=sectors); the tests replace it."""
    from .. import sector_data as sd
    from ..sector_api import _base
    rel = _base(sd.live_release(), show)
    data = sd.read_json(rel / "sectors" / "_board.json") if rel else None
    return data if isinstance(data, dict) else None


_GROUP_FACTS = """
SELECT e.*, COALESCE(co.name, e.symbol) AS company
FROM company_exposure e
JOIN company_classification c ON c.symbol = e.symbol
LEFT JOIN companies co ON co.symbol = e.symbol
LEFT JOIN listing_quotes q ON q.symbol = e.symbol
WHERE e.status = 'verified'
  AND (regexp_replace(replace(lower(c.industry), ' and ', ' & '), '[^a-z0-9&]', '', 'g') = ANY($1::text[])
       OR regexp_replace(replace(lower(c.sector), ' and ', ' & '), '[^a-z0-9&]', '', 'g') = ANY($2::text[]))
ORDER BY q.market_cap DESC NULLS LAST, e.symbol, e.type, e.metric, e.fy DESC, e.id
LIMIT 200
"""


async def build_sector(request: Request, slug: str, show: Optional[str], now: datetime) -> Optional[Dict[str, Any]]:
    from .. import sector_data as sd
    data = board(show)
    if not data:
        return None
    slug = sd.resolve_slug(slug, sd.board_slugs(data))
    row = next((r for r in data.get("rows") or () if isinstance(r, dict) and r.get("slug") == slug), None)
    if row is None:
        return None
    store = request.app.state.store
    library = await lib(request)
    heat = await _heat(request, now)
    nodes = L.group_nodes(row)
    inds = [tx_key(n["name"]) for n in nodes if n["level"] == "industry"]
    secs = [tx_key(n["name"]) for n in nodes if n["level"] == "sector"]
    async with store.pool.acquire() as conn:
        facts: List[Dict[str, Any]] = []
        seen: Set[Any] = set()
        for r in await conn.fetch(_GROUP_FACTS, inds, secs):
            r = dict(r)
            k = (r["symbol"], r["type"], r["metric"])
            if k in seen:
                continue
            seen.add(k)
            facts.append({**X.public_fact(r), "symbol": r["symbol"], "company": r["company"], "href": f"/stocks/{r['symbol']}"})
        view = L.assemble_sector(slug, row, library, heat, facts, now)
        await _finish(conn, view, None)
        fin = None
        cache: Dict[Any, Any] = {}
        for n in nodes:
            fin = await V.sector_code(conn, n["level"], n["name"], cache)
            if fin:
                break
        view["stats"] = {"caption": L.STATS_CAPTION, "sector": await sector_stats(conn, fin, view["drivers"])}
    view["show"] = "sectors" if show == "sectors" else "industries"
    return view


def tx_key(name: str) -> str:
    from .. import taxonomy as tx
    return tx.key(name)


async def build_fund(request: Request, kind: str, key: str, now: datetime) -> Optional[Dict[str, Any]]:
    from .. import portfolios
    store = request.app.state.store
    async with store.pool.acquire() as conn:
        if kind == "fund":
            row = await conn.fetchrow("SELECT code, name FROM mf_schemes WHERE code = $1", int(key))
            if row is None:
                return None
            name, pkey = row["name"], str(row["code"])
        else:
            row = await conn.fetchrow("SELECT isin, COALESCE(display_name, scheme_name, symbol) AS name FROM etf_funds WHERE symbol = $1", key)
            if row is None or not row["isin"]:
                return None
            name, pkey = row["name"], row["isin"]
    port = await portfolios.get_portfolio(store.pool, pkey)
    syms = sorted({h["stockSymbol"] for h in (port or {}).get("holdings") or () if h.get("stockSymbol")})
    basics: Dict[str, str] = {}
    types: Dict[str, Set[str]] = {}
    if syms:
        async with store.pool.acquire() as conn:
            basics = {r["symbol"]: r["basic_industry"] for r in await conn.fetch(
                "SELECT symbol, basic_industry FROM company_classification WHERE symbol = ANY($1::text[])", syms) if r["basic_industry"]}
            for r in await conn.fetch("SELECT DISTINCT symbol, type FROM company_exposure WHERE status = 'verified' AND symbol = ANY($1::text[])", syms):
                types.setdefault(r["symbol"], set()).add(r["type"])
    library = await lib(request)
    heat = await _heat(request, now)
    return L.assemble_fund(kind, key, name, port, basics, types, library, heat, now)


# ------------------------------------------------------------------------------------------------ the routes
def _reply(body: Dict[str, Any], who: str) -> Response:
    return Response(content=jsonx.dumps(body), media_type="application/json", headers=_headers(who))


@router.get("/links/stock/{symbol}")
async def stock_links(symbol: str, request: Request) -> Response:
    who = await desk_gate(request)
    sym = symbol.strip().upper()
    if not X._SYMBOL.match(sym):
        raise fail(404, "unknown_company", "FinLit does not list a company with this symbol.")
    now = clock()
    view = await cached_view(request, "stock", sym, now, lambda: build_stock(request, sym, now))
    if view is None:
        raise fail(404, "unknown_company", "FinLit does not list a company with this symbol.")
    level = L.link_level(await _ctx(request))
    shown = await flags.company_stats_shown(request)
    return _reply(L.trim(view, level, shown, HELD), who)


@router.get("/links/sector/{slug}")
async def sector_links(slug: str, request: Request, show: Optional[str] = None) -> Response:
    from .. import sector_data as sd
    who = await desk_gate(request)
    if not L.sector_open(await _ctx(request)):
        raise fail(403, "plan_required", L.SECTOR_PLAN, plan="gold")
    slug = slug.strip().lower()
    show = "sectors" if show == "sectors" else None
    if not sd.SLUG.match(slug):
        raise fail(404, "unknown_group", "There is no industry or sector group with this address.")
    now = clock()
    view = await cached_view(request, "sector", f"{show or 'industries'}:{slug}", now, lambda: build_sector(request, slug, show, now))
    if view is None:
        raise fail(404, "unknown_group", "There is no industry or sector group with this address, or Sector Pulse's data is not loaded yet.")
    return _reply(view, who)


async def _fund(request: Request, kind: str, key: str) -> Response:
    who = await desk_gate(request)
    if not L.fund_open(await _ctx(request)):
        raise fail(403, "plan_required", L.FUND_PLAN, plan="mfetf")
    now = clock()
    view = await cached_view(request, kind, key, now, lambda: build_fund(request, kind, key, now))
    if view is None:
        raise fail(404, "unknown_fund", "FinLit does not list a fund with this code." if kind == "fund" else "FinLit does not list an ETF with this symbol.")
    return _reply(view, who)


@router.get("/links/fund/{code}")
async def fund_links(code: str, request: Request) -> Response:
    if not code.isdigit() or len(code) > 9:
        await desk_gate(request)
        raise fail(404, "unknown_fund", "FinLit does not list a fund with this code.")
    return await _fund(request, "fund", str(int(code)))


@router.get("/links/etf/{symbol}")
async def etf_links(symbol: str, request: Request) -> Response:
    sym = symbol.strip().upper()
    if not X._SYMBOL.match(sym):
        await desk_gate(request)
        raise fail(404, "unknown_fund", "FinLit does not list an ETF with this symbol.")
    return await _fund(request, "etf", sym)
