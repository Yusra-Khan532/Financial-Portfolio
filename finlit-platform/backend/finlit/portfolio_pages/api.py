"""The four portfolio pages' own routes (task #929).

    GET  /api/me/portfolio-pages/{page}?part=first|rest     one answer a page (change 9). page: all | equity | mf | etf
             first   the money and the first table
             rest    scores, spread, risk, trends, what changed, the industries and New for you
             leaders equity only: a year of weekly closes of each laggard and of the first share of its peer group
             pf      one account (equity, mf, etf); horizon, risk, goal, benchmark: the portfolio score's choices (equity)
    GET  /api/me/whats-new?page=            New for you (change 5), each item with `read`
    POST /api/me/whats-new                  {page, ids: [...]} marks items read on the account

Every part is the answer of the route that has always given it (called here in the server, with this member's own context), so its plan rules, wording and
caches are unchanged; the shares and their quantities are read from the member's saved portfolio, never from the address. A part that fails is named
under `failed` with a plain reason and a page's other parts still come. Answers are private and never stored. Information only, not investment advice."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Dict, List, Literal, Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from .. import jsonx
from .. import sector_data as sd
from ..auth.entitlements import in_area
from ..auth.routes import Ctx, fail, limit, secure_ctx
from ..sector_api import opens_sectors
from . import industries, lists, press
from . import whatsnew as W

log = logging.getLogger("finlit.portfolio_pages")
router = APIRouter(prefix="/api/me")
Page = Literal["all", "equity", "mf", "etf"]
PF = r"^(all|[a-z0-9]{1,16})$"
NO_STORE = {"Cache-Control": "private, no-store", "Vary": "Cookie"}
NEED = {"all": (("mf", "eq"), "All my investments is part of the combined, Gold and Platinum plans.", "combined"),
        "equity": (("eq",), "Equity portfolio is part of the Equity Portfolio, combined, Gold and Platinum plans.", "equity"),
        "mf": (("mf",), "My mutual funds is part of the Mutual Fund + ETF, combined, Gold and Platinum plans.", "mfetf"),
        "etf": (("mf",), "ETF portfolio is part of the Mutual Fund + ETF, combined, Gold and Platinum plans.", "mfetf")}
SECTORS_LOCKED = {"locked": True, "why": "Your industries come from Sector Pulse, part of the Gold and Platinum plans.", "plan": "gold"}
LEADERS_MAX = 30         # laggards compared with their group's first share in one answer
WHY = "This part could not be loaded just now."
Part = Callable[[], Awaitable[Any]]


def check(ctx: Ctx, page: str) -> None:
    areas, why, plan = NEED[page]
    if not all(in_area(ctx, a) for a in areas):
        raise fail(403, "plan_required", why, plan=plan)


def reply(body: Any, status: int = 200) -> Response:
    return Response(jsonx.dumps(body), status_code=status, media_type="application/json", headers=NO_STORE)


def book_of(router_: Any) -> Any:
    """The GET /book handler a portfolio's router carries (mfportfolio/book.py and etfportfolio/book.py register it inside a function)."""
    return next(r.endpoint for r in router_.routes if getattr(r, "path", "").endswith("/book") and "GET" in r.methods)


async def _one(name: str, work: Part) -> Any:
    """(answer, None) or (None, why): one part's trouble stays its own."""
    try:
        return lists.body_of(await work()), None
    except HTTPException as e:
        d = e.detail if isinstance(e.detail, dict) else {}
        return None, {"status": d.get("status") or "error", "why": d.get("detail") or WHY, **({"plan": d["plan"]} if d.get("plan") else {})}
    except Exception as e:
        log.warning("portfolio page part %s failed: %s", name, type(e).__name__, exc_info=True)
        return None, {"status": "error", "why": WHY}


async def gather(parts: Dict[str, Part]) -> Dict[str, Any]:
    names = list(parts)
    got = await asyncio.gather(*(_one(n, parts[n]) for n in names))
    out: Dict[str, Any] = {"parts": {}, "failed": {}}
    for n, (body, why) in zip(names, got):
        if why is None and isinstance(body, dict) and body.get("status") == "rate_limited":
            body, why = None, {"status": "rate_limited", "why": body.get("detail") or WHY}
        if why is None:
            out["parts"][n] = body
        else:
            out["failed"][n] = why
    return out


# ------------------------------------------------------------------------------------------------------------------ the parts of each page
async def equity_parts(request: Request, ctx: Ctx, part: str, pf: Optional[str], choice: Dict[str, str]) -> Dict[str, Part]:
    from ..diversification import api as div
    from ..leadership_api import leadership_list
    from ..myinvest.dividends import DivIn, dividends
    from ..portfolio_overview import OverviewIn, overview
    from ..portfolio_page import api as pp
    app = request.app
    qty = await lists.saved(app.state.store.pool, ctx.user_id, pf)
    syms = list(qty)[:pp.MAX_SYMBOLS]
    if not syms:
        return {}
    if part == "first":
        return {"overview": lambda: overview(request, OverviewIn(symbols=syms), ctx), "leadership": lambda: leadership_list(request, ",".join(syms)),
                "facts": lambda: _facts(div, app, syms)}
    if part == "leaders":
        return {"leaders": lambda: _leaders(request, syms)}
    # the figures by value only when every share has a quantity (the routes' own rule); a share without one is left at None
    return {"page": lambda: pp.page(request, pp.PageIn(symbols=syms), ctx),
            "risk": lambda: pp.risk_page(request, pp.RiskIn(symbols=syms, qty=[qty[s] for s in syms]), ctx),
            "trend": lambda: pp.trend_page(request, pp.PageIn(symbols=syms), ctx),
            "score": lambda: pp.score_page(request, pp.ScoreIn(items=[pp.ScoreItem(symbol=s, qty=qty[s]) for s in syms], **choice), ctx),   # type: ignore[arg-type]
            "changes": lambda: _changes(app, syms), "dividends": lambda: dividends(request, DivIn(symbols=syms), ctx),
            "industries": lambda: _industries(ctx, syms), "press": lambda: _press(request, syms), "whatsNew": lambda: whats_new(request, ctx, "equity")}


async def _facts(div: Any, app: Any, syms: List[str]) -> Dict[str, Any]:
    return await asyncio.to_thread(lists.facts, await div._prices(app, syms))


async def _leaders(request: Request, syms: List[str]) -> Dict[str, Any]:
    """Group leaders: each laggard against the share ranked first in its own peer group, a year of weekly closes, both from 100. A pair without a year of
    prices for both is left out. One read here instead of one call a share in the page."""
    from ..leadership_api import leadership, leadership_history, leadership_list
    marks = lists.body_of(await leadership_list(request, ",".join(syms)))
    if not marks.get("available"):
        return {"rows": []}
    behind = [s for s, r in marks["rows"].items() if (r or {}).get("label") == "laggard"][:LEADERS_MAX]
    gate = asyncio.Semaphore(4)

    async def one(work: Awaitable[Any]) -> Dict[str, Any]:
        async with gate:
            return lists.body_of(await work)
    groups = await asyncio.gather(*(one(leadership(request, s)) for s in behind))
    pairs = []
    for s, g in zip(behind, groups):
        top = next((p for p in g.get("peers") or [] if p["rank"] == 1), None)
        if top and top["symbol"] != s:
            pairs.append((s, top, g["peerGroup"]["name"]))
    need = list(dict.fromkeys(x for s, top, _ in pairs for x in (s, top["symbol"])))
    past = dict(zip(need, await asyncio.gather(*(one(leadership_history(request, s, "consolidated")) for s in need))))
    out = []
    for s, top, group in pairs:
        year = lists.year_of_two(past[s].get("series"), past[top["symbol"]].get("series"))
        if year:
            out.append({"s": s, "lead": top["symbol"], "leadName": top["name"] or top["symbol"], "group": group, **year})
    return {"rows": out}


async def _changes(app: Any, syms: List[str]) -> Dict[str, Any]:
    from ..discovery import changes as C
    return await C.changes(app.state.store, syms)


async def _press(request: Request, syms: List[str]) -> Dict[str, Any]:
    """In the news: press headlines that name these shares, while the Global Desk is open to the caller. Without them the page still has every filing."""
    from ..world.api import desk_for
    none = {"open": False, "days": press.DAYS, "rows": []}
    return await _quiet(press.press(request.app.state.store.pool, syms, await desk_for(request), datetime.now(timezone.utc)), none)


async def _industries(ctx: Ctx, syms: List[str]) -> Dict[str, Any]:
    if not opens_sectors(ctx):
        return SECTORS_LOCKED
    rel = sd.live_release()
    if rel is None:
        return {"rows": [], "none": syms, "week": None, "groups": 0, "why": "Sector Pulse has no reading right now."}
    return await asyncio.to_thread(industries.table, rel, syms)


async def mf_parts(request: Request, ctx: Ctx, part: str, pf: Optional[str]) -> Dict[str, Part]:
    from ..mfportfolio import api as mp
    if part == "first":
        return {"portfolio": lambda: mp.list_holdings(request, ctx, pf), "book": lambda: book_of(mp.router)(request, ctx)}
    spread = asyncio.ensure_future(_one("spread", lambda: mp.diversification(request, ctx, pf)))
    return {"spread": lambda: _again(spread), "risk": lambda: mp.fund_risk(request, ctx, pf), "changes": lambda: _inside_changes(request.app, spread),
            "whatsNew": lambda: whats_new(request, ctx, "mf", spread)}


async def etf_parts(request: Request, ctx: Ctx, part: str, pf: Optional[str]) -> Dict[str, Part]:
    from ..etfportfolio import api as ep
    if part == "first":
        return {"portfolio": lambda: ep.list_etfs(request, ctx, pf), "book": lambda: book_of(ep.router)(request, ctx)}
    inside = asyncio.ensure_future(_one("inside", lambda: ep.inside(request, ctx, pf)))
    return {"inside": lambda: _again(inside), "risk": lambda: ep.etf_risk(request, ctx, pf), "changes": lambda: _inside_changes(request.app, inside),
            "whatsNew": lambda: whats_new(request, ctx, "etf", inside)}


async def _again(job: "asyncio.Future[Any]") -> Any:
    """The part another one is already working out; its failure is this part's failure too."""
    body, why = await job
    if why is not None:
        raise HTTPException(503, {"status": why["status"], "detail": why["why"]})
    return body


async def _inside_changes(app: Any, look: "asyncio.Future[Any]") -> Dict[str, Any]:
    """What changed at the largest companies inside the funds or ETFs (Discover's filings), each with its part of the money."""
    from ..discovery.changes import MAX_SYMBOLS
    body = await _again(look)
    rows = W.inside_rows(body.get("lookThrough"))
    top = sorted(rows, key=lambda s: -rows[s]["value"])[:MAX_SYMBOLS]
    got = await _changes(app, top) if top else {"companies": [], "notPlaced": [], "days": 0, "events": []}
    return {**got, "part": {s: round(rows[s]["value"], 2) for s in top}, "of": len(rows)}


async def all_parts(request: Request, ctx: Ctx, part: str) -> Dict[str, Part]:
    from ..etfportfolio import api as ep
    from ..mfportfolio import api as mp
    from ..myinvest.api import Body, ShareIn, all_investments
    qty = await lists.saved(request.app.state.store.pool, ctx.user_id)
    if part == "first":
        return {"all": lambda: all_investments(request, Body(shares=[ShareIn(symbol=s, qty=q) for s, q in list(qty.items())[:500]]), ctx),
                "mfBook": lambda: book_of(mp.router)(request, ctx), "etfBook": lambda: book_of(ep.router)(request, ctx)}
    return {"industries": lambda: _industries(ctx, list(qty)), "press": lambda: _press(request, list(qty)), "whatsNew": lambda: whats_new(request, ctx, "all")}


@router.get("/portfolio-pages/{page}")
async def portfolio_page(request: Request, page: Page, part: Literal["first", "rest", "leaders"] = "first", pf: Optional[str] = Query(None, pattern=PF),
                         horizon: Literal["lt1", "1-3", "3-5", "gt5"] = "3-5", risk: Literal["low", "medium", "high"] = "medium",
                         goal: Literal["grow", "income", "protect"] = "grow", benchmark: Literal["NIF50", "NIF500", "NIFMID150", "NIFSMA250", "NIFMIC250"] = "NIF50",
                         ctx: Ctx = Depends(secure_ctx)) -> Response:
    check(ctx, page)
    await limit(request, "portfolio_pages", ctx.user_id, 60, 60, fail_open=True)
    if part == "leaders" and page != "equity":
        raise fail(422, "bad_part", "Group leaders are on the Equity portfolio only.")
    if page == "equity":
        parts = await equity_parts(request, ctx, part, pf, {"horizon": horizon, "risk": risk, "goal": goal, "benchmark": benchmark})
    elif page == "mf":
        parts = await mf_parts(request, ctx, part, pf)
    elif page == "etf":
        parts = await etf_parts(request, ctx, part, pf)
    else:
        parts = await all_parts(request, ctx, part)
    if part == "first":
        parts["kinds"] = lambda: lists.kinds(request.app.state.store.pool, ctx.user_id, {"eq": in_area(ctx, "eq"), "mf": in_area(ctx, "mf")})
    return reply({"page": page, "part": part, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **await gather(parts)})


# ------------------------------------------------------------------------------------------------------------------ New for you
def today_ist() -> Any:
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()


async def _index_moves(app: Any) -> Dict[str, Any]:
    """The last day's move of the large, mid and small indices: {name: (%, day)}."""
    from .. import indices
    out: Dict[str, Any] = {}
    for code, name in (("NIF50", "Nifty 50"), ("NIFMID150", "Nifty Midcap 150"), ("NIFSMA250", "Nifty Smallcap 250")):
        raw = await indices._cached(app, f"idx:px:{code}", 6 * 3600, lambda c=code: indices._fetch_levels(app, c), wait=False)
        rows = indices.shape_levels(raw, 1)["rows"] if raw else []
        if len(rows) >= 2 and rows[-2]["c"]:
            out[name] = ((rows[-1]["c"] / rows[-2]["c"] - 1) * 100, rows[-1]["d"])
    return out


async def _soon(pool: Any, syms: List[str], today: Any) -> List[Dict[str, Any]]:
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT symbol, min(item_date) AS day, (array_agg(period ORDER BY item_date))[1] AS period FROM feed_items WHERE kind = 'result' "
                                "AND symbol = ANY($1::text[]) AND item_date BETWEEN $2 AND $3 GROUP BY symbol ORDER BY 2, 1", syms, today, today + timedelta(days=W.SOON_DAYS))
    return [{"symbol": r["symbol"], "day": r["day"].isoformat(), "period": r["period"]} for r in rows]


async def _quiet(work: Awaitable[Any], none: Any = None) -> Any:
    """A source that cannot be read gives no item; the others still come."""
    try:
        return await work
    except Exception:
        log.warning("what's new: a source could not be read", exc_info=True)
        return none


async def _groups(rel: Any, syms: List[str]) -> List[Dict[str, Any]]:
    return (await asyncio.to_thread(industries.table, rel, syms))["rows"] if rel is not None and syms else []


async def items_for(app: Any, user_id: str, page: str, sectors: bool, areas: Dict[str, bool], look: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """The items of one page for one member. `look`: the page's look-through answer (mf, etf). `sectors`: the plan opens Sector Pulse."""
    from .. import global_markets
    from ..etfportfolio.api import etf_rows, held_of, index_keys
    from ..etfportfolio.calc import track_of
    store, today = app.state.store, today_ist()
    rel = sd.live_release() if sectors else None
    got: Dict[str, Any] = {}
    etfs: List[Dict[str, Any]] = []
    funds: List[Dict[str, Any]] = []
    if page in ("etf", "all") and areas.get("mf"):
        async with store.pool.acquire() as conn:
            mine = [h for h in await held_of(conn, user_id) if h.get("qty")]
        by, idx = (await etf_rows(app), await index_keys(app)) if mine else ({}, {})
        for h in mine:
            r = by.get(h["symbol"])
            if r is None:
                continue
            k = idx.get(h["symbol"]) or (None, None)
            t = track_of(r.get("category"), None, k[0], k[1], None)
            etfs.append({"s": h["symbol"], "n": r.get("display_name") or h["symbol"], "tracks": t.get("label"), "value": float(h["qty"]) * float(r["price"]) if r.get("price") else None})
    if page in ("mf", "all") and areas.get("mf"):
        funds = await lists.funds(store.pool, user_id)
    if page in ("equity", "all"):
        qty = await lists.saved(store.pool, user_id)
        rows, total = await lists.shares(store, qty)
        of = "of your shares"
        if page == "all":
            values = [r["value"] for r in [*rows.values(), *etfs, *funds]]
            total, of = (sum(values) if values and all(v is not None for v in values) else None), "of everything"
        syms = list(rows)
        groups, filed, soon = await asyncio.gather(_quiet(_groups(rel, syms), []), _quiet(_changes(app, syms), {}) if syms else asyncio.sleep(0, {}),
                                                   _quiet(_soon(store.pool, syms, today), []) if syms else asyncio.sleep(0, []))
        got.update(industries=W.industry_items(groups, rows, total, of), news=W.filing_item(filed.get("companies") or [], rows, total, of, today),
                   money=W.money_item(list(rows.values())), soon=W.soon_item(soon, rows, total, of))
        if page == "all" and etfs:
            world = await _quiet(global_markets.data(app), {})
            got["world_us"] = W.world_item((world or {}).get("rows") or [], etfs, total, of, "us")
    else:
        noun, inside = ("ETF", "ETFs") if page == "etf" else ("fund", "funds")
        own = etfs if page == "etf" else funds
        of = "of your ETFs" if page == "etf" else "of your fund money"
        total = sum(r["value"] for r in own) if own and all(r["value"] is not None for r in own) else None
        if not own:
            return []
        rows = W.inside_rows((look or {}).get("lookThrough"))
        top = sorted(rows, key=lambda s: -rows[s]["value"])[:300]
        groups, filed, moves = await asyncio.gather(_quiet(_groups(rel, top), []), _quiet(_changes(app, top), {}) if top else asyncio.sleep(0, {}), _quiet(_index_moves(app), {}))
        small = [r for r in own if W.FOLLOWS_SMALL.search(f"{r.get('tracks') or ''} {r['n']}")]
        got.update(industries=W.industry_items(groups, rows, 100.0, of, inside), news=W.filing_item(filed.get("companies") or [], rows, 100.0, of, today, inside),
                   size=W.size_item(moves or {}, small, total, of, noun))
        if page == "etf":
            world = (await _quiet(global_markets.data(app), {}) or {}).get("rows") or []
            got.update(world_us=W.world_item(world, own, total, of, "us"), world_hk=W.world_item(world, own, total, of, "hk"))
    return W.order(page, got)


async def whats_new(request: Request, ctx: Ctx, page: str, look: Optional["asyncio.Future[Any]"] = None) -> Dict[str, Any]:
    app = request.app
    body = None
    if page in ("mf", "etf"):
        if look is None:
            from ..etfportfolio import api as ep
            from ..mfportfolio import api as mp
            body, _why = await _one("look", lambda: mp.diversification(request, ctx, None) if page == "mf" else ep.inside(request, ctx, None))
        else:
            body, _why = await look
    items = await items_for(app, ctx.user_id, page, opens_sectors(ctx), {"mf": in_area(ctx, "mf"), "eq": in_area(ctx, "eq")}, body)
    async with app.state.store.pool.acquire() as conn:
        read = {r["item"] for r in await conn.fetch("SELECT item FROM whats_new_read WHERE user_id = $1 AND item = ANY($2::text[])", ctx.user_id, [i["id"] for i in items])}
        prefs = await conn.fetchval("SELECT prefs ->> 'portfolioNotes' FROM user_state WHERE user_id = $1", ctx.user_id)
    return {"page": page, "items": [{**i, "read": i["id"] in read} for i in items], "tell": prefs}


@router.get("/whats-new")
async def get_whats_new(request: Request, page: Page, ctx: Ctx = Depends(secure_ctx)) -> Response:
    check(ctx, page)
    await limit(request, "whats_new", ctx.user_id, 40, 60, fail_open=True)
    return reply(await whats_new(request, ctx, page))


class ReadIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    page: Page
    ids: List[str] = Field(min_length=1, max_length=40)


@router.post("/whats-new")
async def mark_read(request: Request, body: ReadIn, ctx: Ctx = Depends(secure_ctx)) -> Response:
    """Got it: marks items read. An id of another shape than the items' own is refused."""
    check(ctx, body.page)
    await limit(request, "whats_new_read", ctx.user_id, 60, 60)
    if any(not W.ID.fullmatch(i) for i in body.ids):
        raise fail(422, "bad_item")
    async with request.app.state.store.pool.acquire() as conn:
        await conn.executemany("INSERT INTO whats_new_read (user_id, item) VALUES ($1, $2) ON CONFLICT DO NOTHING", [(ctx.user_id, i) for i in dict.fromkeys(body.ids)])
        await conn.execute("DELETE FROM whats_new_read WHERE user_id = $1 AND read_at < now() - make_interval(days => $2)", ctx.user_id, W.KEEP_DAYS)
    return reply({"status": "saved"})
